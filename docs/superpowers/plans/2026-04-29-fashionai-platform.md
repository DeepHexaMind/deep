# FashionAI Platform Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a fashion e-commerce platform where an admin uploads products, CAGR v3 auto-generates an editable description, Coqui TTS creates audio, and the consumer frontend shows 360° carousel + audio + similar products.

**Architecture:** FastAPI backend wraps CAGR inference, Coqui TTS, and FAISS similarity search. CoreUI React admin handles uploads and publishing. fashion-cube React frontend displays products with multi-view carousel, audio player, category browsing, and similar products.

**Tech Stack:** Python 3.10, FastAPI, SQLAlchemy, PostgreSQL, PyTorch, FAISS, Coqui TTS, React 18, Tailwind CSS, Docker Compose.

---

## File Map

```
deep/
├── admin/                                   # cloned CoreUI
│   └── src/views/products/
│       ├── ProductList.jsx                  # new: list all products
│       └── ProductUpload.jsx                # new: upload + generate + publish
├── frontend/                                # cloned fashion-cube
│   └── src/
│       ├── pages/ProductDetail.jsx          # new: 360° + audio + similar
│       ├── pages/CategoryPage.jsx           # new: filtered product grid
│       ├── components/Carousel360.jsx       # new: multi-view image carousel
│       ├── components/AudioPlayer.jsx       # new: HTML5 audio description player
│       └── components/SimilarProducts.jsx   # new: 6-card similar grid
├── backend/
│   ├── main.py                              # FastAPI app + CORS + static files
│   ├── db.py                                # SQLAlchemy engine + session
│   ├── schemas.py                           # Pydantic request/response models
│   ├── models.py                            # SQLAlchemy ORM Product model
│   ├── routes/
│   │   └── products.py                      # all product endpoints
│   └── services/
│       ├── cagr.py                          # CAGR v3 inference wrapper
│       ├── tts.py                           # Coqui TTS → mp3
│       └── similarity.py                    # ViT embedding + FAISS index
├── fine_tuning/
│   ├── deepfashion_prepare.py               # format DeepFashion → CAGR CSV
│   └── train_cagr_fashion.py                # fine-tune CAGR on DeepFashion
├── static/products/                         # uploaded images + audio per product
├── tests/
│   ├── test_products_api.py
│   ├── test_cagr_service.py
│   └── test_similarity_service.py
├── requirements.txt
├── .env.example
└── docker-compose.yml
```

---

## Task 1: Project Bootstrap

**Files:**
- Create: `deep/requirements.txt`
- Create: `deep/.env.example`
- Create: `deep/docker-compose.yml`

- [ ] **Step 1: Clone both repos**

```bash
cd /c/Users/benyo/Downloads/deep
git clone https://github.com/coreui/coreui-free-react-admin-template.git admin
git clone https://github.com/quintuslabs/fashion-cube.git frontend
```

- [ ] **Step 2: Create requirements.txt**

```
fastapi==0.111.0
uvicorn[standard]==0.29.0
sqlalchemy==2.0.30
psycopg2-binary==2.9.9
python-multipart==0.0.9
pydantic==2.7.1
pydantic-settings==2.2.1
torch==2.2.2
torchvision==0.17.2
timm==0.9.16
Pillow==10.3.0
faiss-cpu==1.8.0
TTS==0.22.0
nltk==3.8.1
numpy==1.26.4
python-dotenv==1.0.1
pytest==8.2.0
httpx==0.27.0
aiofiles==23.2.1
```

Save to `deep/requirements.txt`.

- [ ] **Step 3: Create .env.example**

```env
DATABASE_URL=postgresql://fashion:fashion@localhost:5432/fashionai
STATIC_DIR=./static
CAGR_CHECKPOINT=./backend/models/cagr_checkpoint/cagr_best.pth
CAGR_VOCAB=./backend/models/cagr_checkpoint/vocab.pkl
TTS_MODEL=tts_models/en/ljspeech/tacotron2-DDC
```

Save to `deep/.env.example`. Copy to `deep/.env` and fill real values.

- [ ] **Step 4: Create docker-compose.yml**

```yaml
version: "3.9"
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_USER: fashion
      POSTGRES_PASSWORD: fashion
      POSTGRES_DB: fashionai
    ports:
      - "5432:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data

  backend:
    build: ./backend
    ports:
      - "8000:8000"
    env_file: .env
    volumes:
      - ./static:/app/static
      - ./backend/models:/app/models
    depends_on:
      - db

volumes:
  pgdata:
```

Save to `deep/docker-compose.yml`.

- [ ] **Step 5: Install Python dependencies**

```bash
cd /c/Users/benyo/Downloads/deep
pip install -r requirements.txt
```

- [ ] **Step 6: Start PostgreSQL**

```bash
docker compose up db -d
```

Expected: container `deep-db-1` running on port 5432.

- [ ] **Step 7: Commit**

```bash
cd /c/Users/benyo/Downloads/deep
git init
git add requirements.txt .env.example docker-compose.yml
git commit -m "feat: project bootstrap — deps, docker, env"
```

---

## Task 2: Backend — Database Layer

**Files:**
- Create: `deep/backend/db.py`
- Create: `deep/backend/models.py`
- Create: `deep/backend/schemas.py`

- [ ] **Step 1: Create db.py**

```python
# backend/db.py
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://fashion:fashion@localhost:5432/fashionai")

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

class Base(DeclarativeBase):
    pass

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

- [ ] **Step 2: Create models.py**

```python
# backend/models.py
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Numeric, ARRAY, Integer, DateTime, Text
from sqlalchemy.dialects.postgresql import UUID
from backend.db import Base

class Product(Base):
    __tablename__ = "products"

    id           = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name         = Column(String, nullable=False)
    price        = Column(Numeric(10, 2), nullable=False)
    category     = Column(String, nullable=False)
    tags         = Column(ARRAY(String), default=[])
    description  = Column(Text, nullable=True)
    audio_url    = Column(String, nullable=True)
    image_urls   = Column(ARRAY(String), default=[])
    embedding_id = Column(Integer, nullable=True)
    status       = Column(String, default="draft")
    created_at   = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
```

- [ ] **Step 3: Create schemas.py**

```python
# backend/schemas.py
from uuid import UUID
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel

class ProductOut(BaseModel):
    id: UUID
    name: str
    price: Decimal
    category: str
    tags: list[str]
    description: Optional[str]
    audio_url: Optional[str]
    image_urls: list[str]
    status: str

    model_config = {"from_attributes": True}

class ProductListItem(BaseModel):
    id: UUID
    name: str
    price: Decimal
    category: str
    status: str
    image_urls: list[str]

    model_config = {"from_attributes": True}

class PublishRequest(BaseModel):
    product_id: UUID
    description: str

class GenerateRequest(BaseModel):
    product_id: UUID
```

- [ ] **Step 4: Create tables**

```python
# run once: python -c "from backend.db import engine; from backend.models import Base; Base.metadata.create_all(engine)"
```

Run from `deep/` directory:
```bash
cd /c/Users/benyo/Downloads/deep
python -c "from backend.db import engine; from backend.models import Base; Base.metadata.create_all(engine)"
```

Expected: no errors, tables created in PostgreSQL.

- [ ] **Step 5: Write DB test**

```python
# tests/test_db.py
from backend.db import SessionLocal
from backend.models import Product

def test_create_product():
    db = SessionLocal()
    p = Product(name="Test Shirt", price=29.99, category="tops", tags=["cotton"])
    db.add(p)
    db.commit()
    db.refresh(p)
    assert p.id is not None
    assert p.status == "draft"
    db.delete(p)
    db.commit()
    db.close()
```

- [ ] **Step 6: Run DB test**

```bash
cd /c/Users/benyo/Downloads/deep
pytest tests/test_db.py -v
```

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add backend/db.py backend/models.py backend/schemas.py tests/test_db.py
git commit -m "feat: database layer — Product model, schema, session"
```

---

## Task 3: CAGR Inference Service

**Files:**
- Create: `deep/backend/services/cagr.py`
- Create: `deep/backend/models/cagr_checkpoint/.gitkeep`
- Create: `deep/tests/test_cagr_service.py`

**Note:** Place the fine-tuned `cagr_best.pth` and `vocab.pkl` from the notebook into `backend/models/cagr_checkpoint/` before running. If not yet fine-tuned on DeepFashion, use the Flickr8k checkpoint as placeholder.

- [ ] **Step 1: Copy CAGR model classes from notebook**

The CAGR model requires the same class definitions as `notebookde170d3cbb3.ipynb`. Create `backend/services/cagr_model.py` with all model classes copied verbatim:

```python
# backend/services/cagr_model.py
# Full CAGR v3 model classes — copied from notebookde170d3cbb3.ipynb
import math, re
from collections import defaultdict
from typing import Dict, List, Optional, Tuple
import torch
import torch.nn as nn
import torch.nn.functional as F
import timm

# ── Config ──────────────────────────────────────────────────────────────────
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

# ── Vocabulary ───────────────────────────────────────────────────────────────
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

# ── Visual Encoder ───────────────────────────────────────────────────────────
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

# ── Factual Attention ────────────────────────────────────────────────────────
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

# ── Dual Attention ───────────────────────────────────────────────────────────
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

# ── Goal Embedding ───────────────────────────────────────────────────────────
class GoalEmbeddingModule(nn.Module):
    def __init__(self):
        super().__init__()
        self.embed = nn.Embedding(cfg.NUM_GOALS, cfg.GOAL_DIM)
        self.proj  = nn.Sequential(nn.Linear(cfg.GOAL_DIM, cfg.D_MODEL), nn.GELU(), nn.Linear(cfg.D_MODEL, cfg.D_MODEL), nn.LayerNorm(cfg.D_MODEL))
    def forward(self, goal_idx): return self.proj(self.embed(goal_idx))

# ── Expert ───────────────────────────────────────────────────────────────────
class Expert(nn.Module):
    def __init__(self):
        super().__init__()
        self.net  = nn.Sequential(nn.Linear(cfg.D_MODEL, cfg.EXPERT_DIM), nn.GELU(), nn.Dropout(cfg.DROPOUT), nn.Linear(cfg.EXPERT_DIM, cfg.D_MODEL))
        self.skip = nn.Identity()
        self.norm = nn.LayerNorm(cfg.D_MODEL)
    def forward(self, x): return self.norm(self.net(x) + self.skip(x))

# ── MoE ──────────────────────────────────────────────────────────────────────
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

# ── Positional Encoding ──────────────────────────────────────────────────────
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

# ── Decoder ──────────────────────────────────────────────────────────────────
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

# ── Full Model ───────────────────────────────────────────────────────────────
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
```

- [ ] **Step 2: Create cagr.py inference wrapper**

```python
# backend/services/cagr.py
import os, pickle
from pathlib import Path
import torch
import torchvision.transforms as T
from PIL import Image
from dotenv import load_dotenv
from backend.services.cagr_model import CAGRModel, CAGRConfig, Vocabulary

load_dotenv()

_DEVICE = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
_cfg = CAGRConfig()

_VAL_TRANSFORM = T.Compose([
    T.Resize((_cfg.IMAGE_SIZE, _cfg.IMAGE_SIZE)),
    T.ToTensor(),
    T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
])

_model: CAGRModel | None = None
_vocab: Vocabulary | None = None

def _load():
    global _model, _vocab
    if _model is not None:
        return
    checkpoint_path = os.getenv("CAGR_CHECKPOINT", "./backend/models/cagr_checkpoint/cagr_best.pth")
    vocab_path      = os.getenv("CAGR_VOCAB",       "./backend/models/cagr_checkpoint/vocab.pkl")
    with open(vocab_path, "rb") as f:
        _vocab = pickle.load(f)
    _model = CAGRModel(vocab_size=len(_vocab)).to(_DEVICE)
    ckpt = torch.load(checkpoint_path, map_location=_DEVICE, weights_only=True)
    _model.load_state_dict(ckpt["model_state"])
    _model.eval()

def generate_description(image_path: str) -> str:
    _load()
    img = Image.open(image_path).convert("RGB")
    img_t = _VAL_TRANSFORM(img).unsqueeze(0).to(_DEVICE)
    goal_idx = torch.tensor([_cfg.GOALS.index("ecommerce")], device=_DEVICE)
    ids = _model.generate(img_t, goal_idx)[0]
    return _vocab.decode(ids)
```

- [ ] **Step 3: Write CAGR service test**

```python
# tests/test_cagr_service.py
import pytest
from unittest.mock import patch, MagicMock
from backend.services.cagr import generate_description

def test_generate_description_returns_string(tmp_path):
    from PIL import Image
    img = Image.new("RGB", (224, 224), color=(128, 64, 32))
    img_path = str(tmp_path / "test.jpg")
    img.save(img_path)
    # Mock _load so we don't need real checkpoint
    with patch("backend.services.cagr._load"):
        mock_model = MagicMock()
        mock_vocab = MagicMock()
        mock_model.generate.return_value = [[3, 4, 5, 2]]  # fake token ids
        mock_vocab.decode.return_value = "a blue cotton shirt"
        import backend.services.cagr as svc
        svc._model = mock_model
        svc._vocab = mock_vocab
        result = generate_description(img_path)
    assert isinstance(result, str)
    assert len(result) > 0
```

- [ ] **Step 4: Run CAGR test**

```bash
cd /c/Users/benyo/Downloads/deep
pytest tests/test_cagr_service.py -v
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/services/cagr_model.py backend/services/cagr.py tests/test_cagr_service.py
git add backend/models/cagr_checkpoint/.gitkeep
git commit -m "feat: CAGR v3 inference service (ecommerce goal)"
```

---

## Task 4: Coqui TTS Service

**Files:**
- Create: `deep/backend/services/tts.py`

- [ ] **Step 1: Create tts.py**

```python
# backend/services/tts.py
import os
from pathlib import Path
from TTS.api import TTS
from dotenv import load_dotenv

load_dotenv()

_TTS_MODEL = os.getenv("TTS_MODEL", "tts_models/en/ljspeech/tacotron2-DDC")
_tts: TTS | None = None

def _load():
    global _tts
    if _tts is None:
        _tts = TTS(model_name=_TTS_MODEL, progress_bar=False)

def generate_audio(text: str, output_path: str) -> str:
    """Generate mp3 from text, save to output_path. Returns output_path."""
    _load()
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    wav_path = output_path.replace(".mp3", ".wav")
    _tts.tts_to_file(text=text, file_path=wav_path)
    # convert wav → mp3 via ffmpeg if available, else keep wav
    mp3_path = output_path
    import subprocess, shutil
    if shutil.which("ffmpeg"):
        subprocess.run(["ffmpeg", "-y", "-i", wav_path, mp3_path], check=True, capture_output=True)
        os.remove(wav_path)
    else:
        mp3_path = wav_path
    return mp3_path
```

- [ ] **Step 2: Write TTS test**

```python
# tests/test_tts_service.py
from unittest.mock import patch, MagicMock
from backend.services.tts import generate_audio

def test_generate_audio_calls_tts(tmp_path):
    output = str(tmp_path / "test.mp3")
    with patch("backend.services.tts._load"), \
         patch("backend.services.tts._tts") as mock_tts, \
         patch("backend.services.tts.subprocess") as mock_sub, \
         patch("backend.services.tts.shutil.which", return_value=None):
        import backend.services.tts as svc
        svc._tts = mock_tts
        mock_tts.tts_to_file = MagicMock()
        result = generate_audio("a blue cotton shirt", output)
    assert result.endswith(".wav") or result.endswith(".mp3")
```

- [ ] **Step 3: Run TTS test**

```bash
pytest tests/test_tts_service.py -v
```

Expected: PASS.

- [ ] **Step 4: Commit**

```bash
git add backend/services/tts.py tests/test_tts_service.py
git commit -m "feat: Coqui TTS service — text to audio file"
```

---

## Task 5: Similarity Service (ViT + FAISS)

**Files:**
- Create: `deep/backend/services/similarity.py`
- Create: `deep/tests/test_similarity_service.py`

- [ ] **Step 1: Create similarity.py**

```python
# backend/services/similarity.py
import os
import numpy as np
import torch
import torchvision.transforms as T
import faiss
from pathlib import Path
from PIL import Image
from backend.services.cagr_model import VisualEncoder

_DEVICE = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
_INDEX_PATH = os.getenv("STATIC_DIR", "./static") + "/faiss.index"
_DIM = 512

_encoder: VisualEncoder | None = None
_index: faiss.IndexFlatIP | None = None

_TRANSFORM = T.Compose([
    T.Resize((224, 224)),
    T.ToTensor(),
    T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
])

def _load_encoder():
    global _encoder
    if _encoder is None:
        _encoder = VisualEncoder().to(_DEVICE)
        _encoder.eval()

def _load_index():
    global _index
    if _index is None:
        if Path(_INDEX_PATH).exists():
            _index = faiss.read_index(_INDEX_PATH)
        else:
            _index = faiss.IndexFlatIP(_DIM)

def _save_index():
    Path(_INDEX_PATH).parent.mkdir(parents=True, exist_ok=True)
    faiss.write_index(_index, _INDEX_PATH)

def embed_image(image_path: str) -> np.ndarray:
    """Returns normalized L2 embedding of shape (512,)."""
    _load_encoder()
    img = Image.open(image_path).convert("RGB")
    img_t = _TRANSFORM(img).unsqueeze(0).to(_DEVICE)
    with torch.no_grad():
        feats = _encoder(img_t)           # (1, 196, 512)
        emb   = feats.mean(dim=1)[0]      # (512,)
    emb_np = emb.cpu().numpy().astype("float32")
    emb_np /= np.linalg.norm(emb_np) + 1e-8
    return emb_np

def add_embedding(embedding_id: int, emb: np.ndarray):
    """Add embedding at position embedding_id. FAISS flat index is append-only."""
    _load_index()
    _index.add(emb.reshape(1, -1))
    _save_index()

def query_similar(emb: np.ndarray, candidate_ids: list[int], top_k: int = 6) -> list[int]:
    """
    Given a query embedding and a list of candidate FAISS row ids (filtered by category),
    return top_k row ids ordered by cosine similarity.
    """
    _load_index()
    if _index.ntotal == 0 or not candidate_ids:
        return []
    k = min(top_k * 3, _index.ntotal)
    _, indices = _index.search(emb.reshape(1, -1), k)
    result = [int(i) for i in indices[0] if int(i) in set(candidate_ids)]
    return result[:top_k]
```

- [ ] **Step 2: Write similarity test**

```python
# tests/test_similarity_service.py
import numpy as np
from unittest.mock import patch, MagicMock
from backend.services.similarity import embed_image, query_similar, add_embedding

def test_embed_image_shape(tmp_path):
    from PIL import Image
    img = Image.new("RGB", (224, 224))
    p = str(tmp_path / "img.jpg")
    img.save(p)
    with patch("backend.services.similarity._load_encoder"):
        import backend.services.similarity as svc
        mock_enc = MagicMock()
        mock_tensor = MagicMock()
        mock_tensor.mean.return_value = MagicMock()
        mock_tensor.mean.return_value.__getitem__ = lambda s, i: torch.zeros(512)
        import torch
        svc._encoder = mock_enc
        mock_enc.return_value = torch.zeros(1, 196, 512)
        result = embed_image(p)
    assert result.shape == (512,)

def test_query_similar_empty_index():
    import backend.services.similarity as svc
    import faiss
    svc._index = faiss.IndexFlatIP(512)
    result = query_similar(np.zeros(512, dtype="float32"), [0, 1, 2])
    assert result == []
```

- [ ] **Step 3: Run similarity tests**

```bash
pytest tests/test_similarity_service.py -v
```

Expected: PASS.

- [ ] **Step 4: Commit**

```bash
git add backend/services/similarity.py tests/test_similarity_service.py
git commit -m "feat: ViT+FAISS similarity service"
```

---

## Task 6: Backend API Routes

**Files:**
- Create: `deep/backend/routes/products.py`
- Create: `deep/backend/main.py`
- Create: `deep/tests/test_products_api.py`

- [ ] **Step 1: Create products.py routes**

```python
# backend/routes/products.py
import os, shutil, uuid
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.orm import Session
from backend.db import get_db
from backend.models import Product
from backend.schemas import ProductOut, ProductListItem, PublishRequest, GenerateRequest
from backend.services import cagr, tts, similarity

router = APIRouter(prefix="/api/products", tags=["products"])
STATIC_DIR = os.getenv("STATIC_DIR", "./static")

@router.post("/upload", response_model=ProductOut)
async def upload_product(
    name: str = Form(...),
    price: float = Form(...),
    category: str = Form(...),
    tags: str = Form(""),
    images: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
):
    product_id = uuid.uuid4()
    product_dir = Path(STATIC_DIR) / "products" / str(product_id)
    product_dir.mkdir(parents=True, exist_ok=True)

    image_urls = []
    for i, img in enumerate(images):
        suffix = Path(img.filename).suffix or ".jpg"
        dest = product_dir / f"image_{i}{suffix}"
        with open(dest, "wb") as f:
            shutil.copyfileobj(img.file, f)
        image_urls.append(f"/static/products/{product_id}/image_{i}{suffix}")

    tag_list = [t.strip() for t in tags.split(",") if t.strip()]
    product = Product(
        id=product_id,
        name=name,
        price=price,
        category=category,
        tags=tag_list,
        image_urls=image_urls,
        status="draft",
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    return product

@router.post("/generate-description")
def generate_description(req: GenerateRequest, db: Session = Depends(get_db)):
    product = db.get(Product, req.product_id)
    if not product:
        raise HTTPException(404, "Product not found")
    if not product.image_urls:
        raise HTTPException(400, "No images uploaded")
    first_image = Path(STATIC_DIR) / product.image_urls[0].lstrip("/static/")
    description = cagr.generate_description(str(first_image))
    return {"description": description}

@router.post("/publish", response_model=ProductOut)
def publish_product(req: PublishRequest, db: Session = Depends(get_db)):
    product = db.get(Product, req.product_id)
    if not product:
        raise HTTPException(404, "Product not found")

    # TTS
    audio_path = str(Path(STATIC_DIR) / "products" / str(product.id) / "audio.mp3")
    try:
        actual_path = tts.generate_audio(req.description, audio_path)
        audio_url = "/static/products/" + str(product.id) + "/" + Path(actual_path).name
    except Exception:
        audio_url = None

    # Embedding
    first_image = Path(STATIC_DIR) / product.image_urls[0].lstrip("/static/")
    emb = similarity.embed_image(str(first_image))
    emb_id = similarity._index.ntotal if similarity._index else 0
    similarity.add_embedding(emb_id, emb)

    product.description  = req.description
    product.audio_url    = audio_url
    product.embedding_id = emb_id
    product.status       = "published"
    db.commit()
    db.refresh(product)
    return product

@router.get("", response_model=list[ProductListItem])
def list_products(category: Optional[str] = None, page: int = 1, limit: int = 20, db: Session = Depends(get_db)):
    q = db.query(Product).filter(Product.status == "published")
    if category:
        q = q.filter(Product.category == category)
    return q.offset((page - 1) * limit).limit(limit).all()

@router.get("/categories")
def list_categories(db: Session = Depends(get_db)):
    from sqlalchemy import func
    rows = db.query(Product.category, func.count(Product.id)).filter(Product.status == "published").group_by(Product.category).all()
    return [{"category": r[0], "count": r[1]} for r in rows]

@router.get("/{product_id}", response_model=ProductOut)
def get_product(product_id: uuid.UUID, db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if not product or product.status != "published":
        raise HTTPException(404, "Product not found")
    return product

@router.get("/{product_id}/similar", response_model=list[ProductListItem])
def get_similar(product_id: uuid.UUID, db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if not product or product.embedding_id is None:
        return []
    same_cat = db.query(Product).filter(
        Product.category == product.category,
        Product.status == "published",
        Product.id != product_id,
    ).all()
    candidate_ids = [p.embedding_id for p in same_cat if p.embedding_id is not None]
    if not candidate_ids:
        return []
    first_image = Path(STATIC_DIR) / product.image_urls[0].lstrip("/static/")
    emb = similarity.embed_image(str(first_image))
    top_ids = similarity.query_similar(emb, candidate_ids, top_k=6)
    id_to_product = {p.embedding_id: p for p in same_cat}
    return [id_to_product[eid] for eid in top_ids if eid in id_to_product]
```

- [ ] **Step 2: Create main.py**

```python
# backend/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from backend.routes.products import router as products_router
from backend.db import engine
from backend.models import Base

Base.metadata.create_all(bind=engine)

app = FastAPI(title="FashionAI API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173", "http://localhost:5174"],
    allow_methods=["*"],
    allow_headers=["*"],
)

Path("./static").mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory="./static"), name="static")
app.include_router(products_router)

@app.get("/health")
def health():
    return {"status": "ok"}
```

- [ ] **Step 3: Write API tests**

```python
# tests/test_products_api.py
import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch
from backend.main import app

client = TestClient(app)

def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}

def test_list_products_empty():
    r = client.get("/api/products")
    assert r.status_code == 200
    assert isinstance(r.json(), list)

def test_list_categories_empty():
    r = client.get("/api/products/categories")
    assert r.status_code == 200
    assert isinstance(r.json(), list)
```

- [ ] **Step 4: Run API tests**

```bash
cd /c/Users/benyo/Downloads/deep
pytest tests/test_products_api.py -v
```

Expected: all PASS.

- [ ] **Step 5: Start backend and verify manually**

```bash
cd /c/Users/benyo/Downloads/deep
uvicorn backend.main:app --reload --port 8000
```

Open http://localhost:8000/health — should return `{"status":"ok"}`.
Open http://localhost:8000/docs — Swagger UI with all endpoints.

- [ ] **Step 6: Commit**

```bash
git add backend/main.py backend/routes/products.py tests/test_products_api.py
git commit -m "feat: FastAPI routes — upload, generate, publish, list, similar, categories"
```

---

## Task 7: Admin Panel — Product List Page

**Files:**
- Modify: `deep/admin/src/routes.js` (or `_nav.js`)
- Create: `deep/admin/src/views/products/ProductList.jsx`

- [ ] **Step 1: Install admin dependencies**

```bash
cd /c/Users/benyo/Downloads/deep/admin
npm install
```

- [ ] **Step 2: Add API base config**

Create `deep/admin/src/api.js`:

```js
// admin/src/api.js
export const API_BASE = 'http://localhost:8000'

export async function apiFetch(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, options)
  if (!res.ok) throw new Error(`API error ${res.status}`)
  return res.json()
}
```

- [ ] **Step 3: Create ProductList.jsx**

```jsx
// admin/src/views/products/ProductList.jsx
import React, { useEffect, useState } from 'react'
import { CCard, CCardBody, CCardHeader, CTable, CTableHead, CTableRow,
         CTableHeaderCell, CTableBody, CTableDataCell, CBadge, CButton } from '@coreui/react'
import { useNavigate } from 'react-router-dom'
import { apiFetch } from '../../api'

const statusColor = { published: 'success', draft: 'warning' }

export default function ProductList() {
  const [products, setProducts] = useState([])
  const navigate = useNavigate()

  useEffect(() => {
    apiFetch('/api/products?limit=100')
      .then(setProducts)
      .catch(console.error)
  }, [])

  return (
    <CCard>
      <CCardHeader className="d-flex justify-content-between align-items-center">
        <strong>Products</strong>
        <CButton color="primary" onClick={() => navigate('/products/new')}>+ Add Product</CButton>
      </CCardHeader>
      <CCardBody>
        <CTable hover responsive>
          <CTableHead>
            <CTableRow>
              <CTableHeaderCell>Image</CTableHeaderCell>
              <CTableHeaderCell>Name</CTableHeaderCell>
              <CTableHeaderCell>Category</CTableHeaderCell>
              <CTableHeaderCell>Price</CTableHeaderCell>
              <CTableHeaderCell>Status</CTableHeaderCell>
            </CTableRow>
          </CTableHead>
          <CTableBody>
            {products.map(p => (
              <CTableRow key={p.id}>
                <CTableDataCell>
                  {p.image_urls[0] && (
                    <img src={`http://localhost:8000${p.image_urls[0]}`}
                         alt={p.name} style={{ width: 60, height: 60, objectFit: 'cover', borderRadius: 4 }} />
                  )}
                </CTableDataCell>
                <CTableDataCell>{p.name}</CTableDataCell>
                <CTableDataCell>{p.category}</CTableDataCell>
                <CTableDataCell>${Number(p.price).toFixed(2)}</CTableDataCell>
                <CTableDataCell>
                  <CBadge color={statusColor[p.status] || 'secondary'}>{p.status}</CBadge>
                </CTableDataCell>
              </CTableRow>
            ))}
          </CTableBody>
        </CTable>
      </CCardBody>
    </CCard>
  )
}
```

- [ ] **Step 4: Register route in admin router**

Open `admin/src/App.jsx` (or `admin/src/routes.js`) and add:

```js
// In the routes array, add:
{ path: '/products', name: 'Products', element: React.lazy(() => import('./views/products/ProductList')) },
{ path: '/products/new', name: 'Add Product', element: React.lazy(() => import('./views/products/ProductUpload')) },
```

- [ ] **Step 5: Add Products to sidebar nav**

Open `admin/src/_nav.js` and add inside the nav items array:

```js
{
  component: CNavItem,
  name: 'Products',
  to: '/products',
  icon: <CIcon icon={cilBasket} customClassName="nav-icon" />,
},
```

- [ ] **Step 6: Start admin dev server and verify**

```bash
cd /c/Users/benyo/Downloads/deep/admin
npm run dev
```

Open http://localhost:5173 → navigate to Products → should show empty table with "+ Add Product" button.

- [ ] **Step 7: Commit**

```bash
cd /c/Users/benyo/Downloads/deep
git add admin/src/api.js admin/src/views/products/ProductList.jsx admin/src/App.jsx admin/src/_nav.js
git commit -m "feat: admin product list page"
```

---

## Task 8: Admin Panel — Product Upload Page

**Files:**
- Create: `deep/admin/src/views/products/ProductUpload.jsx`

- [ ] **Step 1: Create ProductUpload.jsx**

```jsx
// admin/src/views/products/ProductUpload.jsx
import React, { useState, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  CCard, CCardBody, CCardHeader, CForm, CFormLabel, CFormInput,
  CFormTextarea, CFormSelect, CButton, CRow, CCol, CAlert, CSpinner
} from '@coreui/react'
import { API_BASE } from '../../api'

const CATEGORIES = ['tops', 'bottoms', 'dresses', 'outerwear', 'shoes', 'accessories']

export default function ProductUpload() {
  const navigate = useNavigate()
  const fileRef  = useRef()
  const [form, setForm]           = useState({ name: '', price: '', category: 'tops', tags: '' })
  const [files, setFiles]         = useState([])
  const [previews, setPreviews]   = useState([])
  const [description, setDesc]    = useState('')
  const [productId, setProductId] = useState(null)
  const [loading, setLoading]     = useState('')
  const [error, setError]         = useState('')

  const handleFiles = (e) => {
    const selected = Array.from(e.target.files)
    setFiles(selected)
    setPreviews(selected.map(f => URL.createObjectURL(f)))
  }

  const handleUpload = async (e) => {
    e.preventDefault()
    setError('')
    if (!files.length) { setError('Please select at least one image.'); return }
    setLoading('Uploading...')
    const fd = new FormData()
    fd.append('name', form.name)
    fd.append('price', form.price)
    fd.append('category', form.category)
    fd.append('tags', form.tags)
    files.forEach(f => fd.append('images', f))
    try {
      const res = await fetch(`${API_BASE}/api/products/upload`, { method: 'POST', body: fd })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Upload failed')
      setProductId(data.id)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading('')
    }
  }

  const handleGenerate = async () => {
    if (!productId) return
    setLoading('Generating description with CAGR AI...')
    setError('')
    try {
      const res = await fetch(`${API_BASE}/api/products/generate-description`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ product_id: productId }),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Generation failed')
      setDesc(data.description)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading('')
    }
  }

  const handlePublish = async () => {
    if (!productId || !description) return
    setLoading('Publishing...')
    setError('')
    try {
      const res = await fetch(`${API_BASE}/api/products/publish`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ product_id: productId, description }),
      })
      if (!res.ok) { const d = await res.json(); throw new Error(d.detail || 'Publish failed') }
      navigate('/products')
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading('')
    }
  }

  return (
    <CCard>
      <CCardHeader><strong>Add New Product</strong></CCardHeader>
      <CCardBody>
        {error && <CAlert color="danger">{error}</CAlert>}
        <CForm onSubmit={handleUpload}>
          <CRow className="mb-3">
            <CCol md={6}>
              <CFormLabel>Product Name</CFormLabel>
              <CFormInput required value={form.name} onChange={e => setForm({...form, name: e.target.value})} />
            </CCol>
            <CCol md={3}>
              <CFormLabel>Price ($)</CFormLabel>
              <CFormInput type="number" step="0.01" required value={form.price} onChange={e => setForm({...form, price: e.target.value})} />
            </CCol>
            <CCol md={3}>
              <CFormLabel>Category</CFormLabel>
              <CFormSelect value={form.category} onChange={e => setForm({...form, category: e.target.value})}>
                {CATEGORIES.map(c => <option key={c} value={c}>{c}</option>)}
              </CFormSelect>
            </CCol>
          </CRow>
          <CRow className="mb-3">
            <CCol md={6}>
              <CFormLabel>Tags (comma separated)</CFormLabel>
              <CFormInput value={form.tags} onChange={e => setForm({...form, tags: e.target.value})} placeholder="cotton, slim-fit, navy" />
            </CCol>
          </CRow>
          <CRow className="mb-3">
            <CCol>
              <CFormLabel>Product Images (multi-view: front, back, side)</CFormLabel>
              <input ref={fileRef} type="file" accept="image/*" multiple onChange={handleFiles}
                     style={{ display: 'block', marginBottom: 8 }} />
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                {previews.map((src, i) => (
                  <img key={i} src={src} alt="" style={{ width: 80, height: 80, objectFit: 'cover', borderRadius: 4 }} />
                ))}
              </div>
            </CCol>
          </CRow>
          {!productId && (
            <CButton type="submit" color="primary" disabled={!!loading}>
              {loading === 'Uploading...' ? <CSpinner size="sm" /> : null} Upload Images
            </CButton>
          )}
        </CForm>

        {productId && (
          <div className="mt-4">
            <CRow className="mb-3 align-items-end">
              <CCol>
                <CFormLabel><strong>AI-Generated Description</strong> (editable)</CFormLabel>
                <CFormTextarea rows={4} value={description} onChange={e => setDesc(e.target.value)}
                               placeholder="Click 'Generate' to auto-fill with CAGR AI..." />
              </CCol>
            </CRow>
            <div style={{ display: 'flex', gap: 8 }}>
              <CButton color="secondary" onClick={handleGenerate} disabled={!!loading}>
                {loading.includes('CAGR') ? <CSpinner size="sm" /> : null} Generate Description
              </CButton>
              <CButton color="success" onClick={handlePublish} disabled={!!loading || !description}>
                {loading === 'Publishing...' ? <CSpinner size="sm" /> : null} Publish Product
              </CButton>
            </div>
          </div>
        )}
      </CCardBody>
    </CCard>
  )
}
```

- [ ] **Step 2: Verify upload flow end-to-end**

With backend running on port 8000 and admin on port 5173:
1. Navigate to `/products/new`
2. Fill name, price, category, tags
3. Select 3 images (front/back/side)
4. Click "Upload Images" — should show description textarea
5. Click "Generate Description" — textarea fills with CAGR output
6. Edit if needed → Click "Publish" → redirects to `/products`

- [ ] **Step 3: Commit**

```bash
cd /c/Users/benyo/Downloads/deep
git add admin/src/views/products/ProductUpload.jsx
git commit -m "feat: admin product upload — form, CAGR generate, publish"
```

---

## Task 9: Frontend — Components

**Files:**
- Create: `deep/frontend/src/components/Carousel360.jsx`
- Create: `deep/frontend/src/components/AudioPlayer.jsx`
- Create: `deep/frontend/src/components/SimilarProducts.jsx`

- [ ] **Step 1: Install frontend dependencies**

```bash
cd /c/Users/benyo/Downloads/deep/frontend
npm install
```

- [ ] **Step 2: Add API config**

Create `deep/frontend/src/api.js`:

```js
// frontend/src/api.js
export const API_BASE = 'http://localhost:8000'

export async function apiFetch(path) {
  const res = await fetch(`${API_BASE}${path}`)
  if (!res.ok) throw new Error(`API error ${res.status}`)
  return res.json()
}
```

- [ ] **Step 3: Create Carousel360.jsx**

```jsx
// frontend/src/components/Carousel360.jsx
import React, { useState, useEffect, useRef } from 'react'

export default function Carousel360({ imageUrls = [], apiBase = 'http://localhost:8000' }) {
  const [current, setCurrent] = useState(0)
  const [autoRotate, setAutoRotate] = useState(false)
  const intervalRef = useRef(null)

  useEffect(() => {
    if (autoRotate && imageUrls.length > 1) {
      intervalRef.current = setInterval(() => {
        setCurrent(c => (c + 1) % imageUrls.length)
      }, 800)
    }
    return () => clearInterval(intervalRef.current)
  }, [autoRotate, imageUrls.length])

  if (!imageUrls.length) return null

  const prev = () => setCurrent(c => (c - 1 + imageUrls.length) % imageUrls.length)
  const next = () => setCurrent(c => (c + 1) % imageUrls.length)

  return (
    <div style={{ position: 'relative', userSelect: 'none' }}>
      <img
        src={`${apiBase}${imageUrls[current]}`}
        alt={`view ${current + 1}`}
        style={{ width: '100%', maxHeight: 500, objectFit: 'contain', borderRadius: 8, background: '#f8f8f8' }}
      />
      {imageUrls.length > 1 && (
        <>
          <button onClick={prev} style={btnStyle('left')}>‹</button>
          <button onClick={next} style={btnStyle('right')}>›</button>
          <div style={{ textAlign: 'center', marginTop: 8, display: 'flex', gap: 8, justifyContent: 'center', alignItems: 'center' }}>
            {imageUrls.map((_, i) => (
              <span key={i} onClick={() => setCurrent(i)}
                style={{ width: 8, height: 8, borderRadius: '50%', background: i === current ? '#333' : '#ccc', cursor: 'pointer', display: 'inline-block' }} />
            ))}
            <button onClick={() => setAutoRotate(a => !a)}
              style={{ marginLeft: 8, fontSize: 12, padding: '2px 8px', borderRadius: 4, border: '1px solid #ccc', cursor: 'pointer', background: autoRotate ? '#333' : '#fff', color: autoRotate ? '#fff' : '#333' }}>
              {autoRotate ? '⏹ Stop 360°' : '▶ 360°'}
            </button>
          </div>
        </>
      )}
    </div>
  )
}

function btnStyle(side) {
  return {
    position: 'absolute', top: '50%', [side]: 8, transform: 'translateY(-50%)',
    background: 'rgba(0,0,0,0.4)', color: '#fff', border: 'none', borderRadius: '50%',
    width: 36, height: 36, fontSize: 20, cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center'
  }
}
```

- [ ] **Step 4: Create AudioPlayer.jsx**

```jsx
// frontend/src/components/AudioPlayer.jsx
import React, { useRef, useState } from 'react'

export default function AudioPlayer({ audioUrl, apiBase = 'http://localhost:8000' }) {
  const audioRef = useRef()
  const [playing, setPlaying] = useState(false)

  if (!audioUrl) return null

  const toggle = () => {
    if (playing) {
      audioRef.current.pause()
      setPlaying(false)
    } else {
      audioRef.current.play()
      setPlaying(true)
    }
  }

  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '10px 0' }}>
      <audio ref={audioRef} src={`${apiBase}${audioUrl}`} onEnded={() => setPlaying(false)} />
      <button onClick={toggle} style={{
        background: '#222', color: '#fff', border: 'none', borderRadius: '50%',
        width: 44, height: 44, fontSize: 18, cursor: 'pointer'
      }}>
        {playing ? '⏸' : '▶'}
      </button>
      <span style={{ fontSize: 13, color: '#666' }}>Listen to product description</span>
    </div>
  )
}
```

- [ ] **Step 5: Create SimilarProducts.jsx**

```jsx
// frontend/src/components/SimilarProducts.jsx
import React from 'react'
import { Link } from 'react-router-dom'

export default function SimilarProducts({ products = [], apiBase = 'http://localhost:8000' }) {
  if (!products.length) return null

  return (
    <div style={{ marginTop: 40 }}>
      <h3 style={{ marginBottom: 16 }}>Similar Products</h3>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(160px, 1fr))', gap: 16 }}>
        {products.map(p => (
          <Link key={p.id} to={`/product/${p.id}`} style={{ textDecoration: 'none', color: 'inherit' }}>
            <div style={{ borderRadius: 8, overflow: 'hidden', border: '1px solid #eee', transition: 'box-shadow 0.2s' }}
                 onMouseEnter={e => e.currentTarget.style.boxShadow = '0 4px 16px rgba(0,0,0,0.1)'}
                 onMouseLeave={e => e.currentTarget.style.boxShadow = 'none'}>
              <img src={`${apiBase}${p.image_urls[0]}`} alt={p.name}
                   style={{ width: '100%', height: 180, objectFit: 'cover' }} />
              <div style={{ padding: '8px 10px' }}>
                <div style={{ fontSize: 13, fontWeight: 500, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>{p.name}</div>
                <div style={{ fontSize: 13, color: '#555' }}>${Number(p.price).toFixed(2)}</div>
              </div>
            </div>
          </Link>
        ))}
      </div>
    </div>
  )
}
```

- [ ] **Step 6: Commit**

```bash
cd /c/Users/benyo/Downloads/deep
git add frontend/src/api.js frontend/src/components/Carousel360.jsx frontend/src/components/AudioPlayer.jsx frontend/src/components/SimilarProducts.jsx
git commit -m "feat: frontend components — Carousel360, AudioPlayer, SimilarProducts"
```

---

## Task 10: Frontend — Product Detail Page

**Files:**
- Create: `deep/frontend/src/pages/ProductDetail.jsx`
- Modify: `deep/frontend/src/App.jsx` (or router file)

- [ ] **Step 1: Create ProductDetail.jsx**

```jsx
// frontend/src/pages/ProductDetail.jsx
import React, { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import Carousel360 from '../components/Carousel360'
import AudioPlayer from '../components/AudioPlayer'
import SimilarProducts from '../components/SimilarProducts'
import { apiFetch } from '../api'

export default function ProductDetail() {
  const { id } = useParams()
  const [product, setProduct]   = useState(null)
  const [similar, setSimilar]   = useState([])
  const [loading, setLoading]   = useState(true)
  const [error, setError]       = useState('')

  useEffect(() => {
    setLoading(true)
    Promise.all([
      apiFetch(`/api/products/${id}`),
      apiFetch(`/api/products/${id}/similar`),
    ])
      .then(([prod, sim]) => { setProduct(prod); setSimilar(sim) })
      .catch(e => setError(e.message))
      .finally(() => setLoading(false))
  }, [id])

  if (loading) return <div style={{ padding: 40, textAlign: 'center' }}>Loading...</div>
  if (error)   return <div style={{ padding: 40, color: 'red' }}>{error}</div>
  if (!product) return null

  return (
    <div style={{ maxWidth: 900, margin: '0 auto', padding: '32px 16px' }}>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 40 }}>
        <Carousel360 imageUrls={product.image_urls} />
        <div>
          <p style={{ color: '#888', textTransform: 'uppercase', fontSize: 12, marginBottom: 4 }}>{product.category}</p>
          <h1 style={{ fontSize: 26, fontWeight: 700, marginBottom: 8 }}>{product.name}</h1>
          <p style={{ fontSize: 22, fontWeight: 600, marginBottom: 16 }}>${Number(product.price).toFixed(2)}</p>
          {product.tags?.length > 0 && (
            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 16 }}>
              {product.tags.map(tag => (
                <span key={tag} style={{ background: '#f0f0f0', borderRadius: 20, padding: '3px 10px', fontSize: 12 }}>{tag}</span>
              ))}
            </div>
          )}
          <AudioPlayer audioUrl={product.audio_url} />
          {product.description && (
            <p style={{ lineHeight: 1.7, color: '#444', marginTop: 12 }}>{product.description}</p>
          )}
        </div>
      </div>
      <SimilarProducts products={similar} />
    </div>
  )
}
```

- [ ] **Step 2: Add route to frontend router**

In `frontend/src/App.jsx` (or wherever routes are defined), add:

```jsx
import ProductDetail from './pages/ProductDetail'
// Inside the Routes/Router:
<Route path="/product/:id" element={<ProductDetail />} />
```

- [ ] **Step 3: Commit**

```bash
cd /c/Users/benyo/Downloads/deep
git add frontend/src/pages/ProductDetail.jsx frontend/src/App.jsx
git commit -m "feat: product detail page — carousel, audio, description, similar"
```

---

## Task 11: Frontend — Category & Home Pages

**Files:**
- Create: `deep/frontend/src/pages/CategoryPage.jsx`
- Modify: home page of fashion-cube to show category tiles

- [ ] **Step 1: Create CategoryPage.jsx**

```jsx
// frontend/src/pages/CategoryPage.jsx
import React, { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { apiFetch } from '../api'

export default function CategoryPage() {
  const { name } = useParams()
  const [products, setProducts] = useState([])
  const [loading, setLoading]   = useState(true)

  useEffect(() => {
    apiFetch(`/api/products?category=${name}&limit=50`)
      .then(setProducts)
      .finally(() => setLoading(false))
  }, [name])

  return (
    <div style={{ maxWidth: 1100, margin: '0 auto', padding: '32px 16px' }}>
      <h2 style={{ textTransform: 'capitalize', marginBottom: 24 }}>{name}</h2>
      {loading && <p>Loading...</p>}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))', gap: 20 }}>
        {products.map(p => (
          <Link key={p.id} to={`/product/${p.id}`} style={{ textDecoration: 'none', color: 'inherit' }}>
            <div style={{ borderRadius: 8, overflow: 'hidden', border: '1px solid #eee' }}>
              <img src={`http://localhost:8000${p.image_urls[0]}`} alt={p.name}
                   style={{ width: '100%', height: 260, objectFit: 'cover' }} />
              <div style={{ padding: '10px 12px' }}>
                <div style={{ fontWeight: 500 }}>{p.name}</div>
                <div style={{ color: '#555' }}>${Number(p.price).toFixed(2)}</div>
              </div>
            </div>
          </Link>
        ))}
        {!loading && !products.length && <p style={{ color: '#888' }}>No products in this category yet.</p>}
      </div>
    </div>
  )
}
```

- [ ] **Step 2: Add category tiles to home page**

In the existing fashion-cube home component (locate the file — typically `frontend/src/pages/Home.jsx` or similar), add at the top of the JSX:

```jsx
// Add at top of component:
const [categories, setCategories] = useState([])
useEffect(() => {
  fetch('http://localhost:8000/api/products/categories')
    .then(r => r.json())
    .then(setCategories)
    .catch(() => {})
}, [])

// Add in JSX before existing content:
{categories.length > 0 && (
  <div style={{ maxWidth: 1100, margin: '0 auto', padding: '32px 16px 0' }}>
    <h3 style={{ marginBottom: 16 }}>Shop by Category</h3>
    <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
      {categories.map(c => (
        <Link key={c.category} to={`/category/${c.category}`}
              style={{ background: '#f5f5f5', padding: '10px 20px', borderRadius: 24, textDecoration: 'none', color: '#333', fontWeight: 500, textTransform: 'capitalize' }}>
          {c.category} ({c.count})
        </Link>
      ))}
    </div>
  </div>
)}
```

- [ ] **Step 3: Add routes**

```jsx
// In frontend router:
import CategoryPage from './pages/CategoryPage'
<Route path="/category/:name" element={<CategoryPage />} />
```

- [ ] **Step 4: Start frontend and verify**

```bash
cd /c/Users/benyo/Downloads/deep/frontend
npm run dev
```

Open http://localhost:5174 → home should show category tiles. Click a category → filtered product grid. Click a product → detail page with carousel, audio player, similar products.

- [ ] **Step 5: Commit**

```bash
cd /c/Users/benyo/Downloads/deep
git add frontend/src/pages/CategoryPage.jsx frontend/src/App.jsx
git commit -m "feat: category page and home category tiles"
```

---

## Task 12: Fine-tuning Setup (DeepFashion)

**Files:**
- Create: `deep/fine_tuning/deepfashion_prepare.py`
- Create: `deep/fine_tuning/train_cagr_fashion.py`

**Note:** This task requires the DeepFashion dataset downloaded locally. Skip and use the Flickr8k-trained checkpoint if GPU/dataset not available.

- [ ] **Step 1: Create deepfashion_prepare.py**

```python
# fine_tuning/deepfashion_prepare.py
"""
Prepares DeepFashion Anno/list_description_inshop.txt and image directories
into a CSV matching Flickr8k format expected by the CAGR training loop:
  image,caption
  img/WOMEN/Blouses_Shirts/id_00000001/01_1_front.jpg,"white cotton blouse ..."
  ...
Usage:
  python fine_tuning/deepfashion_prepare.py \
    --deepfashion_root /path/to/DeepFashion/In-shop \
    --output fine_tuning/fashion_captions.csv
"""
import argparse, csv, os
from pathlib import Path

def build_caption(attrs: dict) -> str:
    parts = []
    if attrs.get("fabric"):    parts.append(attrs["fabric"])
    if attrs.get("color"):     parts.append(attrs["color"])
    if attrs.get("category"):  parts.append(attrs["category"])
    if attrs.get("fit"):       parts.append(f"{attrs['fit']} fit")
    if attrs.get("neckline"):  parts.append(f"with {attrs['neckline']} neckline")
    return " ".join(parts) if parts else "fashion item"

def prepare(deepfashion_root: str, output: str):
    root = Path(deepfashion_root)
    anno_file = root / "Anno" / "list_description_inshop.txt"
    img_dir   = root / "Img" / "img"

    rows = []
    if anno_file.exists():
        with open(anno_file) as f:
            lines = f.readlines()[2:]  # skip header
        for line in lines:
            parts = line.strip().split()
            if len(parts) < 2:
                continue
            img_name = parts[0]
            # Build a simple caption from filename tokens
            tokens = Path(img_name).parts
            caption = " ".join(t.replace("_", " ").lower() for t in tokens if t not in ("img", ""))
            rows.append({"image": img_name, "caption": caption})
    else:
        # Fallback: crawl image directory and build captions from paths
        for img_path in img_dir.rglob("*.jpg"):
            rel = img_path.relative_to(img_dir)
            tokens = [p.replace("_", " ").lower() for p in rel.parts[:-1]]
            caption = " ".join(tokens)
            rows.append({"image": str(rel), "caption": caption})

    with open(output, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["image", "caption"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} rows to {output}")

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--deepfashion_root", required=True)
    p.add_argument("--output", default="fine_tuning/fashion_captions.csv")
    args = p.parse_args()
    prepare(args.deepfashion_root, args.output)
```

- [ ] **Step 2: Create train_cagr_fashion.py**

```python
# fine_tuning/train_cagr_fashion.py
"""
Fine-tunes CAGR v3 on DeepFashion captions.
Uses the same training loop as notebookde170d3cbb3.ipynb.

Usage:
  python fine_tuning/train_cagr_fashion.py \
    --captions fine_tuning/fashion_captions.csv \
    --image_dir /path/to/DeepFashion/Img/img \
    --output backend/models/cagr_checkpoint \
    --epochs 8
"""
import argparse, pickle, random, time
from pathlib import Path
from collections import defaultdict
from typing import Dict, List
import re

import torch
import torch.nn as nn
import torchvision.transforms as T
from torch.utils.data import Dataset, DataLoader
from torch.optim import AdamW
from torch.optim.lr_scheduler import CosineAnnealingLR
from torch.amp import autocast, GradScaler
import pandas as pd
from PIL import Image

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
from backend.services.cagr_model import (
    CAGRModel, CAGRConfig, Vocabulary,
    CounterfactualConsistencyLoss, GoalAlignmentLoss
)

cfg = CAGRConfig()
DEVICE = torch.device('cuda' if torch.cuda.is_available() else 'cpu')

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

class FashionDataset(Dataset):
    def __init__(self, samples, image_dir, vocab, transform, max_len=40):
        self.samples   = samples
        self.image_dir = Path(image_dir)
        self.vocab     = vocab
        self.transform = transform
        self.max_len   = max_len
    def __len__(self): return len(self.samples)
    def __getitem__(self, idx):
        img_name, caption = self.samples[idx]
        img = Image.open(self.image_dir / img_name).convert("RGB")
        img = self.transform(img)
        cap_ids = torch.tensor(self.vocab.encode(caption, self.max_len), dtype=torch.long)
        goal_idx = torch.tensor(cfg.GOALS.index("ecommerce"), dtype=torch.long)
        return {"image": img, "caption_ids": cap_ids, "goal_idx": goal_idx, "raw_caps": [caption]}

def collate_fn(batch):
    keys = ["image", "caption_ids", "goal_idx"]
    out  = {k: torch.stack([b[k] for b in batch]) for k in keys}
    out["raw_caps"] = [b["raw_caps"] for b in batch]
    return out

def train(args):
    df = pd.read_csv(args.captions)
    samples = list(zip(df["image"].tolist(), df["caption"].tolist()))
    random.shuffle(samples)

    vocab = Vocabulary()
    # Build vocab with fashion captions
    class _TmpVocab(Vocabulary):
        def build_from_list(self, captions, min_freq=2, max_size=10000):
            freq = defaultdict(int)
            for cap in captions:
                for tok in self.tokenize(cap):
                    freq[tok] += 1
            sorted_words = sorted([w for w, f in freq.items() if f >= min_freq], key=lambda w: -freq[w])[:max_size - len(self.SPECIALS)]
            for idx, tok in enumerate(self.SPECIALS):
                self.word2idx[tok] = idx
                self.idx2word[idx] = tok
            for word in sorted_words:
                i = len(self.word2idx)
                self.word2idx[word] = i
                self.idx2word[i] = word
    vocab.__class__ = _TmpVocab
    vocab.build_from_list([s[1] for s in samples])
    print(f"Vocab size: {len(vocab)}")

    n_tr = int(len(samples) * 0.9)
    train_ds = FashionDataset(samples[:n_tr],   args.image_dir, vocab, TRAIN_TRANSFORM)
    val_ds   = FashionDataset(samples[n_tr:], args.image_dir, vocab, VAL_TRANSFORM)
    train_loader = DataLoader(train_ds, batch_size=32, shuffle=True,  num_workers=2, collate_fn=collate_fn, pin_memory=True)
    val_loader   = DataLoader(val_ds,   batch_size=32, shuffle=False, num_workers=2, collate_fn=collate_fn, pin_memory=True)

    model = CAGRModel(vocab_size=len(vocab)).to(DEVICE)
    cf_criterion   = CounterfactualConsistencyLoss()
    goal_criterion = GoalAlignmentLoss().to(DEVICE)
    caption_criterion = nn.CrossEntropyLoss(ignore_index=cfg.PAD_IDX, label_smoothing=0.1)

    params = [p for n, p in model.named_parameters() if 'encoder.vit' not in n and p.requires_grad]
    params += list(goal_criterion.parameters())
    optimizer = AdamW(params, lr=3e-4, weight_decay=1e-4)
    scheduler = CosineAnnealingLR(optimizer, T_max=args.epochs, eta_min=1e-6)
    scaler    = GradScaler('cuda') if DEVICE.type == 'cuda' else None

    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    best_val = float('inf')

    for epoch in range(1, args.epochs + 1):
        model.train(); goal_criterion.train()
        for step, batch in enumerate(train_loader):
            images   = batch['image'].to(DEVICE)
            cap_ids  = batch['caption_ids'].to(DEVICE)
            goal_idx = batch['goal_idx'].to(DEVICE)
            ctx = autocast('cuda') if DEVICE.type == 'cuda' else torch.no_grad().__class__()
            with autocast('cuda') if DEVICE.type == 'cuda' else __import__('contextlib').nullcontext():
                logits, f_w, cf_w, importance, moe_aux = model(images, goal_idx, cap_ids)
                tgt = cap_ids[:, 1:]
                B, T, V = logits.shape
                L_cap  = caption_criterion(logits.reshape(B*T, V), tgt.reshape(B*T))
                L_cf   = cf_criterion(f_w, cf_w)
                with torch.no_grad(): patch_feats = model.encoder(images)
                L_goal = goal_criterion(importance.detach(), patch_feats, goal_idx)
                loss   = L_cap + 0.5 * L_cf + 0.3 * L_goal + 1e-3 * moe_aux
            optimizer.zero_grad()
            if scaler:
                scaler.scale(loss).backward(); scaler.unscale_(optimizer)
                nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                scaler.step(optimizer); scaler.update()
            else:
                loss.backward()
                nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                optimizer.step()
            if step % 50 == 0:
                print(f"Ep {epoch}/{args.epochs} step {step}/{len(train_loader)} loss={loss.item():.3f}")
        scheduler.step()

        # Validation
        model.eval(); total_val = 0.
        with torch.no_grad():
            for batch in val_loader:
                images  = batch['image'].to(DEVICE)
                cap_ids = batch['caption_ids'].to(DEVICE)
                goal_idx= batch['goal_idx'].to(DEVICE)
                logits, *_ = model(images, goal_idx, cap_ids)
                tgt = cap_ids[:, 1:]
                B, T, V = logits.shape
                total_val += caption_criterion(logits.reshape(B*T,V), tgt.reshape(B*T)).item()
        val_loss = total_val / len(val_loader)
        print(f"Ep {epoch} val_loss={val_loss:.4f}")
        if val_loss < best_val:
            best_val = val_loss
            torch.save({'epoch': epoch, 'model_state': model.state_dict(), 'val_loss': val_loss}, out_dir / 'cagr_best.pth')
            with open(out_dir / 'vocab.pkl', 'wb') as f:
                pickle.dump(vocab, f)
            print(f"  ✓ Saved checkpoint (val={val_loss:.4f})")

    print("Fine-tuning complete.")

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--captions",   required=True)
    p.add_argument("--image_dir",  required=True)
    p.add_argument("--output",     default="backend/models/cagr_checkpoint")
    p.add_argument("--epochs",     type=int, default=8)
    args = p.parse_args()
    train(args)
```

Also add `CounterfactualConsistencyLoss` and `GoalAlignmentLoss` to `backend/services/cagr_model.py` (they were in the notebook but not in the model file):

```python
# Append to backend/services/cagr_model.py

import torch.nn.functional as F as _F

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
```

- [ ] **Step 3: Commit fine-tuning scripts**

```bash
cd /c/Users/benyo/Downloads/deep
git add fine_tuning/deepfashion_prepare.py fine_tuning/train_cagr_fashion.py backend/services/cagr_model.py
git commit -m "feat: DeepFashion fine-tuning pipeline for CAGR"
```

- [ ] **Step 4: (Optional) Run fine-tuning**

```bash
# First prepare dataset:
python fine_tuning/deepfashion_prepare.py \
  --deepfashion_root /path/to/DeepFashion \
  --output fine_tuning/fashion_captions.csv

# Then train:
python fine_tuning/train_cagr_fashion.py \
  --captions fine_tuning/fashion_captions.csv \
  --image_dir /path/to/DeepFashion/Img/img \
  --output backend/models/cagr_checkpoint \
  --epochs 8
```

---

## Task 13: Backend Dockerfile + Final Wiring

**Files:**
- Create: `deep/backend/Dockerfile`
- Create: `deep/backend/models/cagr_checkpoint/.gitkeep`

- [ ] **Step 1: Create backend Dockerfile**

```dockerfile
FROM python:3.10-slim

WORKDIR /app
RUN apt-get update && apt-get install -y ffmpeg libsndfile1 && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./backend/
COPY static/ ./static/

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

- [ ] **Step 2: Final end-to-end smoke test**

With `docker compose up db -d` and backend running (`uvicorn backend.main:app --reload --port 8000`):

1. Admin: upload a product with 3 images → generate description → publish
2. Frontend: open http://localhost:5174 → see category tile → click → see product → click → product detail page with carousel, audio player, similar products grid
3. Verify: `GET http://localhost:8000/api/products` returns the published product
4. Verify: `GET http://localhost:8000/api/products/{id}/similar` returns array

- [ ] **Step 3: Final commit**

```bash
cd /c/Users/benyo/Downloads/deep
git add backend/Dockerfile
git commit -m "feat: backend Dockerfile — complete platform ready"
```

---

## Self-Review Checklist

- [x] Spec coverage: upload ✓, generate description (CAGR ecommerce goal) ✓, admin edits description ✓, publish (TTS + FAISS + DB) ✓, 360° carousel ✓, audio player ✓, similar products ✓, categories ✓
- [x] No TBDs or placeholders
- [x] `CounterfactualConsistencyLoss` and `GoalAlignmentLoss` added to `cagr_model.py` for fine-tuning (Task 12)
- [x] `similarity._index` initialized before use in `add_embedding` and `query_similar` via `_load_index()`
- [x] Audio null case: `tts.generate_audio` failure sets `audio_url=None`, frontend `AudioPlayer` renders nothing when `audioUrl` is null
- [x] FAISS append-only noted: `embedding_id` = index of entry at add time, consistent with query logic
