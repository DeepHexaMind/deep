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


_checkpoint_available: bool | None = None


def _checkpoint_exists() -> bool:
    global _checkpoint_available
    if _checkpoint_available is not None:
        return _checkpoint_available
    checkpoint_path = os.getenv("CAGR_CHECKPOINT", "./backend/models/cagr_checkpoint/cagr_best.pth")
    vocab_path      = os.getenv("CAGR_VOCAB",       "./backend/models/cagr_checkpoint/vocab.pkl")
    _checkpoint_available = Path(checkpoint_path).exists() and Path(vocab_path).exists()
    return _checkpoint_available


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


_CATEGORY_TEMPLATES = {
    "tops": [
        "{name} — a versatile top crafted for everyday style. {tag_sentence} Pairs effortlessly with jeans, trousers or skirts for a polished look.",
        "Elevate your wardrobe with the {name}. {tag_sentence} A must-have staple that transitions seamlessly from casual to smart-casual.",
    ],
    "bottoms": [
        "{name} — designed for comfort and style. {tag_sentence} Easy to dress up or down, making it an essential piece for any wardrobe.",
        "The {name} delivers a flattering silhouette with everyday wearability. {tag_sentence} Perfect for work, weekends and everything in between.",
    ],
    "dresses": [
        "{name} — a statement piece that turns heads. {tag_sentence} Designed to flatter every figure, ideal for day-to-night occasions.",
        "Make an impression in the {name}. {tag_sentence} A timeless silhouette that works as well at brunch as it does at dinner.",
    ],
    "outerwear": [
        "{name} — a layering essential for every season. {tag_sentence} Combines warmth with refined style for a look that stays sharp all day.",
        "The {name} is your go-to outer layer for cooler days. {tag_sentence} Tailored to complement any outfit underneath.",
    ],
    "shoes": [
        "{name} — crafted for comfort without compromising style. {tag_sentence} Versatile enough to complete both casual and dressed-up looks.",
        "Step out in confidence with the {name}. {tag_sentence} A wardrobe staple that pairs with virtually any outfit.",
    ],
    "accessories": [
        "{name} — the finishing touch your outfit needs. {tag_sentence} A carefully crafted accent piece that elevates any look instantly.",
        "Complete your look with the {name}. {tag_sentence} Minimal, elegant and endlessly versatile.",
    ],
}

_DEFAULT_TEMPLATES = [
    "{name} — a standout fashion piece with a modern edge. {tag_sentence} Designed for those who appreciate quality and style.",
    "Introducing the {name}. {tag_sentence} A versatile addition to any wardrobe that works across multiple occasions.",
]


def _placeholder_description(image_path: str, name: str = "", category: str = "", tags: list = None) -> str:
    import random, hashlib
    tags = tags or []
    tag_words = [t.strip() for t in tags if t.strip()]

    if tag_words:
        if len(tag_words) == 1:
            tag_sentence = f"Made with {tag_words[0]} quality in mind."
        elif len(tag_words) == 2:
            tag_sentence = f"Features a {tag_words[0]} feel with {tag_words[1]} styling."
        else:
            tag_sentence = f"Featuring {tag_words[0]}, {tag_words[1]} and {tag_words[2]} qualities."
    else:
        tag_sentence = "Crafted with attention to detail and quality materials."

    templates = _CATEGORY_TEMPLATES.get(category.lower(), _DEFAULT_TEMPLATES)
    # Pick template deterministically based on product name so it's stable
    idx = int(hashlib.md5((name or image_path).encode()).hexdigest(), 16) % len(templates)
    template = templates[idx]

    return template.format(
        name=name or Path(image_path).stem.replace("_", " ").title(),
        tag_sentence=tag_sentence,
    )


def generate_description(image_path: str, name: str = "", category: str = "", tags: list = None) -> str:
    """Generate an ecommerce description using CAGR model, or a template if not trained yet."""
    if not _checkpoint_exists():
        return _placeholder_description(image_path, name=name, category=category, tags=tags)
    _load()
    img = Image.open(image_path).convert("RGB")
    img_t = _VAL_TRANSFORM(img).unsqueeze(0).to(_DEVICE)
    goal_idx = torch.tensor([_cfg.GOALS.index("ecommerce")], device=_DEVICE)
    ids = _model.generate(img_t, goal_idx)[0]
    return _vocab.decode(ids)
