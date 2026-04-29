# backend/services/cagr_model.py
import math, re
from collections import defaultdict
from typing import Dict, List, Optional, Tuple
import torch
import torch.nn as nn
import torch.nn.functional as F
import timm

class CAGRConfig:
    ENCODER_NAME   = 'vit_base_patch16_224'
    IMAGE_SIZE     = 224
    PATCH_SIZE     = 16
    NUM_PATCHES    = (224 // 16) ** 2   # 196
    ENCODER_DIM    = 768
    ATTN_DIM       = 512
    TOP_K_MASK     = 10
    GOALS          = ['general', 'accessibility', 'ecommerce', 'safety']
    NUM_GOALS      = 4
    GOAL_DIM       = 128
    EXPERT_NAMES   = ['object', 'attribute', 'spatial', 'risk']
    NUM_EXPERTS    = 4
    TOP_K_EXPERTS  = 2
    EXPERT_DIM     = 256
    D_MODEL        = 512
    NHEAD          = 8
    NUM_DEC_LAYERS = 4
    DIM_FEEDFORWARD= 2048
    DROPOUT        = 0.1
    MAX_SEQ_LEN    = 40
    VOCAB_SIZE     = 10000
    PAD_IDX = 0; SOS_IDX = 1; EOS_IDX = 2; UNK_IDX = 3

cfg = CAGRConfig()

class Vocabulary:
    SPECIALS = ['<PAD>', '<SOS>', '<EOS>', '<UNK>']
    def __init__(self):
        self.word2idx: Dict[str, int] = {}
        self.idx2word: Dict[int, str] = {}
    @staticmethod
    def tokenize(text: str) -> List[str]:
        text = text.lower().strip()
        text = re.sub(r"[^a-z0-9'\s]", '', text)
        return text.split()
    def decode(self, ids: List[int], skip_special: bool = True) -> str:
        words = []
        for i in ids:
            w = self.idx2word.get(i, '<UNK>')
            if skip_special and w in self.SPECIALS:
                if w == '<EOS>': break
                continue
            words.append(w)
        return ' '.join(words)
    def __len__(self): return len(self.word2idx)

class VisualEncoder(nn.Module):
    def __init__(self):
        super().__init__()
        self.vit = timm.create_model(cfg.ENCODER_NAME, pretrained=False, num_classes=0, global_pool='')
        for p in self.vit.parameters():
            p.requires_grad = False
        self.proj = nn.Sequential(nn.LayerNorm(768), nn.Linear(768, cfg.D_MODEL))
    def forward(self, x):
        with torch.no_grad():
            feats = self.vit.forward_features(x)
        return self.proj(feats[:, 1:, :])

class FactualAttention(nn.Module):
    def __init__(self, feat_dim, attn_dim):
        super().__init__()
        self.W_feat  = nn.Linear(feat_dim, attn_dim, bias=False)
        self.W_query = nn.Linear(feat_dim, attn_dim, bias=False)
        self.v       = nn.Linear(attn_dim, 1, bias=False)
        self.norm    = nn.LayerNorm(feat_dim)
    def forward(self, feats, query=None):
        energy = self.W_feat(feats)
        if query is not None:
            energy = energy + self.W_query(query).unsqueeze(1)
        weights = torch.softmax(self.v(torch.tanh(energy)).squeeze(-1), dim=-1)
        context = (weights.unsqueeze(-1) * feats).sum(dim=1)
        return self.norm(context), weights

class DualAttentionModule(nn.Module):
    def __init__(self):
        super().__init__()
        self.top_k = cfg.TOP_K_MASK
        self.factual_attn        = FactualAttention(cfg.D_MODEL, cfg.ATTN_DIM)
        self.counterfactual_attn = FactualAttention(cfg.D_MODEL, cfg.ATTN_DIM)
        self.fuse = nn.Sequential(nn.Linear(cfg.D_MODEL*2, cfg.D_MODEL), nn.ReLU(), nn.LayerNorm(cfg.D_MODEL))
    def forward(self, feats, goal_vec=None):
        B, P, D = feats.shape
        f_ctx, f_w = self.factual_attn(feats, goal_vec)
        k = min(self.top_k, P)
        _, top_idx = f_w.topk(k, dim=1)
        mask = torch.ones(B, P, device=feats.device)
        mask.scatter_(1, top_idx, 0.)
        cf_ctx, cf_w = self.counterfactual_attn(feats * mask.unsqueeze(-1), goal_vec)
        importance = (f_w - cf_w).abs()
        importance = importance / (importance.sum(dim=1, keepdim=True) + 1e-8)
        imp_ctx = (importance.unsqueeze(-1) * feats).sum(dim=1)
        fused = self.fuse(torch.cat([f_ctx, imp_ctx], dim=-1))
        return fused, f_w, cf_w, importance

class GoalEmbeddingModule(nn.Module):
    def __init__(self):
        super().__init__()
        self.embed = nn.Embedding(cfg.NUM_GOALS, cfg.GOAL_DIM)
        self.proj  = nn.Sequential(nn.Linear(cfg.GOAL_DIM, cfg.D_MODEL), nn.GELU(), nn.Linear(cfg.D_MODEL, cfg.D_MODEL), nn.LayerNorm(cfg.D_MODEL))
    def forward(self, goal_idx): return self.proj(self.embed(goal_idx))

class Expert(nn.Module):
    def __init__(self):
        super().__init__()
        self.net  = nn.Sequential(nn.Linear(cfg.D_MODEL, cfg.EXPERT_DIM), nn.GELU(), nn.Dropout(cfg.DROPOUT), nn.Linear(cfg.EXPERT_DIM, cfg.D_MODEL))
        self.skip = nn.Identity()
        self.norm = nn.LayerNorm(cfg.D_MODEL)
    def forward(self, x): return self.norm(self.net(x) + self.skip(x))

class MixtureOfExpertsRouter(nn.Module):
    def __init__(self):
        super().__init__()
        self.num_experts = cfg.NUM_EXPERTS
        self.top_k       = cfg.TOP_K_EXPERTS
        self.gate    = nn.Sequential(nn.Linear(cfg.D_MODEL*2, cfg.D_MODEL), nn.GELU(), nn.Linear(cfg.D_MODEL, cfg.NUM_EXPERTS))
        self.experts = nn.ModuleList([Expert() for _ in range(cfg.NUM_EXPERTS)])
        self.out_norm= nn.LayerNorm(cfg.D_MODEL)
    def forward(self, vis_ctx, goal_vec):
        gate_probs = torch.softmax(self.gate(torch.cat([vis_ctx, goal_vec], -1)), -1)
        topk_vals, topk_idx = gate_probs.topk(self.top_k, dim=-1)
        topk_vals = topk_vals / (topk_vals.sum(-1, keepdim=True) + 1e-8)
        expert_outs = torch.stack([e(vis_ctx) for e in self.experts], dim=1)
        idx_exp = topk_idx.unsqueeze(-1).expand(-1, -1, expert_outs.size(-1))
        output = (topk_vals.unsqueeze(-1) * expert_outs.gather(1, idx_exp)).sum(dim=1)
        return self.out_norm(output), torch.tensor(0.0)

class PositionalEncoding(nn.Module):
    def __init__(self):
        super().__init__()
        self.dropout = nn.Dropout(cfg.DROPOUT)
        pe  = torch.zeros(512, cfg.D_MODEL)
        pos = torch.arange(512).unsqueeze(1).float()
        div = torch.exp(torch.arange(0, cfg.D_MODEL, 2).float() * (-math.log(10000.0) / cfg.D_MODEL))
        pe[:, 0::2] = torch.sin(pos * div)
        pe[:, 1::2] = torch.cos(pos * div)
        self.register_buffer('pe', pe.unsqueeze(0))
    def forward(self, x): return self.dropout(x + self.pe[:, :x.size(1)])

class CAGRTransformerDecoder(nn.Module):
    def __init__(self, vocab_size):
        super().__init__()
        self.tok_emb = nn.Embedding(vocab_size, cfg.D_MODEL, padding_idx=cfg.PAD_IDX)
        self.pos_enc = PositionalEncoding()
        dec_layer    = nn.TransformerDecoderLayer(d_model=cfg.D_MODEL, nhead=cfg.NHEAD, dim_feedforward=cfg.DIM_FEEDFORWARD, dropout=cfg.DROPOUT, batch_first=True, norm_first=True)
        self.transformer = nn.TransformerDecoder(dec_layer, num_layers=cfg.NUM_DEC_LAYERS)
        self.out_proj    = nn.Linear(cfg.D_MODEL, vocab_size)
    def forward(self, tgt_ids, memory, tgt_mask=None, tgt_key_padding_mask=None):
        T   = tgt_ids.size(1)
        emb = self.pos_enc(self.tok_emb(tgt_ids))
        if tgt_mask is None:
            tgt_mask = torch.triu(torch.ones(T, T, dtype=torch.bool, device=tgt_ids.device), diagonal=1)
        out = self.transformer(emb, memory, tgt_mask=tgt_mask, tgt_key_padding_mask=tgt_key_padding_mask)
        return self.out_proj(out)

class CAGRModel(nn.Module):
    def __init__(self, vocab_size):
        super().__init__()
        self.encoder    = VisualEncoder()
        self.goal_emb   = GoalEmbeddingModule()
        self.dual_attn  = DualAttentionModule()
        self.moe_router = MixtureOfExpertsRouter()
        self.decoder    = CAGRTransformerDecoder(vocab_size)
    def build_memory(self, patch_feats, goal_vec, expert_out):
        return torch.cat([goal_vec.unsqueeze(1), expert_out.unsqueeze(1), patch_feats], dim=1)
    @torch.no_grad()
    def generate(self, images, goal_idx, max_len=cfg.MAX_SEQ_LEN):
        B           = images.size(0)
        patch_feats = self.encoder(images)
        goal_vec    = self.goal_emb(goal_idx)
        vis_ctx, *_ = self.dual_attn(patch_feats, goal_vec)
        expert_out, _ = self.moe_router(vis_ctx, goal_vec)
        memory      = self.build_memory(patch_feats, goal_vec, expert_out)
        generated   = torch.full((B, 1), cfg.SOS_IDX, dtype=torch.long, device=images.device)
        done        = torch.zeros(B, dtype=torch.bool, device=images.device)
        for _ in range(max_len - 1):
            logits   = self.decoder(generated, memory)
            next_tok = logits[:, -1].argmax(-1, keepdim=True)
            generated = torch.cat([generated, next_tok], dim=1)
            done |= next_tok.squeeze(1).eq(cfg.EOS_IDX)
            if done.all(): break
        return generated[:, 1:].cpu().tolist()


# Loss classes needed for fine-tuning
class CounterfactualConsistencyLoss(nn.Module):
    def forward(self, f_w, cf_w):
        return (1.0 - F.cosine_similarity(f_w, cf_w, dim=-1)).mean()

class GoalAlignmentLoss(nn.Module):
    def __init__(self):
        super().__init__()
        self.probe = nn.Linear(cfg.D_MODEL, cfg.NUM_GOALS)
    def forward(self, importance, patch_feats, goal_idx):
        pooled = (importance.unsqueeze(-1) * patch_feats).sum(dim=1)
        return F.cross_entropy(self.probe(pooled.detach()), goal_idx)
