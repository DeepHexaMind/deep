# backend/services/cagr.py
import os
import pickle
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
    """Load CAGR model once and generate an ecommerce description for the given image."""
    _load()
    img = Image.open(image_path).convert("RGB")
    img_t = _VAL_TRANSFORM(img).unsqueeze(0).to(_DEVICE)
    goal_idx = torch.tensor([_cfg.GOALS.index("ecommerce")], device=_DEVICE)
    ids = _model.generate(img_t, goal_idx)[0]
    return _vocab.decode(ids)
