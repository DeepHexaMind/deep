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
        "{name} — a {colour}{article} built for {usage} days. {season_note} Pairs effortlessly with jeans, trousers or skirts for a complete look.",
        "Elevate your wardrobe with the {name}, a {colour}{article} designed for {usage} styling. {season_note} A must-have staple that transitions seamlessly from morning to evening.",
        "The {name} brings {colour} energy to your {usage} wardrobe. {season_note} Crafted for comfort and everyday versatility.",
    ],
    "bottoms": [
        "{name} — {colour}{article} built for {usage} comfort. {season_note} Easy to dress up or down, a true wardrobe essential.",
        "The {name} delivers a clean silhouette in {colour}. {season_note} Designed for {usage} wear with a flattering fit for every figure.",
        "Go-to {colour}{article} for {usage} days — the {name}. {season_note} Comfortable fit with a polished finish that lasts all day.",
    ],
    "dresses": [
        "{name} — a {colour}{article} that turns heads. {season_note} Perfect for {usage} occasions with a silhouette that flatters every figure.",
        "Make a statement in the {name}, a {colour}{article} for {usage} events. {season_note} Timeless style that works effortlessly from day to night.",
        "The {name} is a {colour}{article} designed for {usage} elegance. {season_note} A piece that transitions seamlessly from casual gatherings to special occasions.",
    ],
    "outerwear": [
        "{name} — a {colour}{article} that layers with ease. {season_note} Combines warmth with refined style for {usage} outings.",
        "The {name} is your go-to {colour}{article} for cooler days. {season_note} A refined outer layer that complements any outfit underneath.",
        "Stay sharp in the {name}, a {colour}{article} for {usage} wear. {season_note} Stylish protection against the elements without sacrificing style.",
    ],
    "shoes": [
        "{name} — {colour}{article} crafted for {usage} comfort. {season_note} Versatile enough to complete both casual and dressed-up looks.",
        "Step out in the {name}, a {colour}{article} for {usage} occasions. {season_note} Designed for all-day wear without compromising on style.",
        "The {name} brings {colour}{article} styling to your {usage} wardrobe. {season_note} A go-to pair that works with virtually any outfit.",
    ],
    "accessories": [
        "{name} — a {colour}{article} that finishes any outfit. {season_note} A carefully crafted accent piece for {usage} styling.",
        "Complete your look with the {name}, a {colour}{article} for {usage} occasions. {season_note} Minimal, elegant and endlessly versatile.",
        "The {name} is a {colour}{article} that elevates your {usage} ensemble. {season_note} Quality craftsmanship with a modern edge.",
    ],
}

_DEFAULT_TEMPLATES = [
    "{name} — a {colour}{article} for {usage} wear. {season_note} A standout piece designed for those who appreciate quality and style.",
    "Introducing the {name}, a {colour}{article} built for {usage} occasions. {season_note} A versatile addition to any wardrobe.",
    "The {name} is a {colour}{article} that blends style and function. {season_note} Perfect for {usage} days and beyond.",
]

_SEASON_NOTES = {
    "summer": "Lightweight and breathable for warm-weather styling.",
    "winter": "Warm and cosy, built for cold-weather dressing.",
    "fall":   "A seasonal essential for transitional weather.",
    "spring": "Fresh and light — ideal for the new season.",
}


def _placeholder_description(image_path: str, name: str = "", category: str = "", tags: list = None) -> str:
    import hashlib
    tags = tags or []
    tag_words = [t.strip().lower() for t in tags if t.strip()]

    # Extract useful attributes from tags
    colour = next((t for t in tag_words if t not in ("men", "women", "boys", "girls", "unisex", "casual", "formal", "sports", "ethnic", "party", "travel", "summer", "winter", "fall", "spring")), "")
    usage  = next((t for t in tag_words if t in ("casual", "formal", "sports", "ethnic", "party", "travel")), "everyday")
    season = next((t for t in tag_words if t in ("summer", "winter", "fall", "spring")), "")
    article = category.rstrip("s") if category else "item"

    colour_str = f"{colour} " if colour else ""
    season_note = _SEASON_NOTES.get(season, "A season-ready piece for any wardrobe.")

    templates = _CATEGORY_TEMPLATES.get(category.lower(), _DEFAULT_TEMPLATES)
    idx = int(hashlib.md5((name or image_path).encode()).hexdigest(), 16) % len(templates)
    template = templates[idx]

    return template.format(
        name=name or Path(image_path).stem.replace("_", " ").title(),
        colour=colour_str,
        article=article,
        usage=usage,
        season_note=season_note,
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
