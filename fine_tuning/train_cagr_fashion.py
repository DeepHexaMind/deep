# fine_tuning/train_cagr_fashion.py
"""
Fine-tunes CAGR v3 on DeepFashion captions using the same training loop
as notebookde170d3cbb3.ipynb.

Usage:
  python fine_tuning/train_cagr_fashion.py \
    --captions fine_tuning/fashion_captions.csv \
    --image_dir /path/to/DeepFashion/Img/img \
    --output backend/models/cagr_checkpoint \
    --epochs 8
"""
import argparse
import pickle
import random
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd
import torch
import torch.nn as nn
import torchvision.transforms as T
from PIL import Image
from torch.optim import AdamW
from torch.optim.lr_scheduler import CosineAnnealingLR
from torch.utils.data import DataLoader, Dataset

sys.path.insert(0, str(Path(__file__).parent.parent))
from backend.services.cagr_model import (  # noqa: E402
    CAGRConfig, CAGRModel, CounterfactualConsistencyLoss, GoalAlignmentLoss, Vocabulary,
)

cfg = CAGRConfig()
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

TRAIN_TRANSFORM = T.Compose([
    T.Resize((cfg.IMAGE_SIZE, cfg.IMAGE_SIZE)),
    T.RandomHorizontalFlip(),
    T.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.1),
    T.ToTensor(),
    T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
])
VAL_TRANSFORM = T.Compose([
    T.Resize((cfg.IMAGE_SIZE, cfg.IMAGE_SIZE)),
    T.ToTensor(),
    T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
])


class FashionVocabulary(Vocabulary):
    def build_from_captions(self, captions: list[str], min_freq: int = 2) -> None:
        freq: dict[str, int] = defaultdict(int)
        for cap in captions:
            for tok in self.tokenize(cap):
                freq[tok] += 1
        sorted_words = sorted(
            [w for w, f in freq.items() if f >= min_freq],
            key=lambda w: -freq[w],
        )[: cfg.VOCAB_SIZE - len(self.SPECIALS)]
        for idx, tok in enumerate(self.SPECIALS):
            self.word2idx[tok] = idx
            self.idx2word[idx] = tok
        for word in sorted_words:
            i = len(self.word2idx)
            self.word2idx[word] = i
            self.idx2word[i] = word

    def encode(self, text: str, max_len: int = 40) -> list[int]:
        tokens = self.tokenize(text)[: max_len - 2]
        ids = (
            [cfg.SOS_IDX]
            + [self.word2idx.get(t, cfg.UNK_IDX) for t in tokens]
            + [cfg.EOS_IDX]
        )
        ids += [cfg.PAD_IDX] * (max_len - len(ids))
        return ids[:max_len]


class FashionDataset(Dataset):
    def __init__(self, samples: list[tuple[str, str]], image_dir: str, vocab: FashionVocabulary, transform: T.Compose):
        self.samples = samples
        self.image_dir = Path(image_dir)
        self.vocab = vocab
        self.transform = transform

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int) -> dict:
        img_name, caption = self.samples[idx]
        img = Image.open(self.image_dir / img_name).convert("RGB")
        img_t = self.transform(img)
        cap_ids = torch.tensor(self.vocab.encode(caption), dtype=torch.long)
        goal_idx = torch.tensor(cfg.GOALS.index("ecommerce"), dtype=torch.long)
        return {"image": img_t, "caption_ids": cap_ids, "goal_idx": goal_idx, "raw_caps": [caption]}


def collate_fn(batch: list[dict]) -> dict:
    keys = ["image", "caption_ids", "goal_idx"]
    out = {k: torch.stack([b[k] for b in batch]) for k in keys}
    out["raw_caps"] = [b["raw_caps"] for b in batch]
    return out


def train(args: argparse.Namespace) -> None:
    df = pd.read_csv(args.captions)
    samples = list(zip(df["image"].tolist(), df["caption"].tolist()))
    random.shuffle(samples)

    vocab = FashionVocabulary()
    vocab.build_from_captions([s[1] for s in samples])
    print(f"Vocabulary size: {len(vocab)}")

    n_tr = int(len(samples) * 0.9)
    train_ds = FashionDataset(samples[:n_tr], args.image_dir, vocab, TRAIN_TRANSFORM)
    val_ds = FashionDataset(samples[n_tr:], args.image_dir, vocab, VAL_TRANSFORM)
    train_loader = DataLoader(train_ds, batch_size=32, shuffle=True, num_workers=2, collate_fn=collate_fn, pin_memory=True)
    val_loader = DataLoader(val_ds, batch_size=32, shuffle=False, num_workers=2, collate_fn=collate_fn, pin_memory=True)

    model = CAGRModel(vocab_size=len(vocab)).to(DEVICE)
    cf_criterion = CounterfactualConsistencyLoss()
    goal_criterion = GoalAlignmentLoss().to(DEVICE)
    caption_criterion = nn.CrossEntropyLoss(ignore_index=cfg.PAD_IDX, label_smoothing=0.1)

    trainable_params = [p for n, p in model.named_parameters() if "encoder.vit" not in n and p.requires_grad]
    trainable_params += list(goal_criterion.parameters())
    optimizer = AdamW(trainable_params, lr=3e-4, weight_decay=1e-4)
    scheduler = CosineAnnealingLR(optimizer, T_max=args.epochs, eta_min=1e-6)

    use_amp = DEVICE.type == "cuda"
    scaler = torch.amp.GradScaler("cuda") if use_amp else None

    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    best_val = float("inf")

    for epoch in range(1, args.epochs + 1):
        model.train()
        goal_criterion.train()
        for step, batch in enumerate(train_loader):
            images = batch["image"].to(DEVICE)
            cap_ids = batch["caption_ids"].to(DEVICE)
            goal_idx = batch["goal_idx"].to(DEVICE)

            ctx = torch.amp.autocast("cuda") if use_amp else __import__("contextlib").nullcontext()
            with ctx:
                logits, f_w, cf_w, importance, moe_aux = model(images, goal_idx, cap_ids)
                tgt = cap_ids[:, 1:]
                B, T, V = logits.shape
                L_cap = caption_criterion(logits.reshape(B * T, V), tgt.reshape(B * T))
                L_cf = cf_criterion(f_w, cf_w)
                with torch.no_grad():
                    patch_feats = model.encoder(images)
                L_goal = goal_criterion(importance.detach(), patch_feats, goal_idx)
                loss = L_cap + 0.5 * L_cf + 0.3 * L_goal + 1e-3 * moe_aux

            optimizer.zero_grad()
            if scaler:
                scaler.scale(loss).backward()
                scaler.unscale_(optimizer)
                nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                scaler.step(optimizer)
                scaler.update()
            else:
                loss.backward()
                nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                optimizer.step()

            if step % 50 == 0:
                print(f"Ep {epoch}/{args.epochs} step {step}/{len(train_loader)} loss={loss.item():.3f}")

        scheduler.step()

        model.eval()
        total_val = 0.0
        with torch.no_grad():
            for batch in val_loader:
                images = batch["image"].to(DEVICE)
                cap_ids = batch["caption_ids"].to(DEVICE)
                goal_idx = batch["goal_idx"].to(DEVICE)
                logits, *_ = model(images, goal_idx, cap_ids)
                tgt = cap_ids[:, 1:]
                B, T, V = logits.shape
                total_val += caption_criterion(logits.reshape(B * T, V), tgt.reshape(B * T)).item()

        val_loss = total_val / max(len(val_loader), 1)
        print(f"Epoch {epoch} val_loss={val_loss:.4f}")

        if val_loss < best_val:
            best_val = val_loss
            torch.save({"epoch": epoch, "model_state": model.state_dict(), "val_loss": val_loss}, out_dir / "cagr_best.pth")
            with open(out_dir / "vocab.pkl", "wb") as f:
                pickle.dump(vocab, f)
            print(f"  Saved checkpoint (val={val_loss:.4f})")

    print("Fine-tuning complete.")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--captions", required=True)
    p.add_argument("--image_dir", required=True)
    p.add_argument("--output", default="backend/models/cagr_checkpoint")
    p.add_argument("--epochs", type=int, default=8)
    args = p.parse_args()
    train(args)
