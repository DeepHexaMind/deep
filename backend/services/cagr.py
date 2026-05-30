# backend/services/cagr.py
# Uses BLIP (image captioning) to generate product descriptions from the actual image.
# Falls back to template if BLIP fails or image is missing.

import hashlib
import threading
from pathlib import Path
from PIL import Image

_blip_processor = None
_blip_model = None
_blip_loaded = False
_blip_failed = False
_blip_lock = threading.Lock()


def _load_blip():
    global _blip_processor, _blip_model, _blip_loaded, _blip_failed
    if _blip_loaded or _blip_failed:
        return
    with _blip_lock:
        # Re-check inside lock — another thread may have finished while we waited
        if _blip_loaded or _blip_failed:
            return
        try:
            from transformers import BlipProcessor, BlipForConditionalGeneration
            print("[BLIP] Loading model (first time only, ~1 minute)...")
            _blip_processor = BlipProcessor.from_pretrained("Salesforce/blip-image-captioning-base")
            _blip_model = BlipForConditionalGeneration.from_pretrained(
                "Salesforce/blip-image-captioning-base"
            )
            _blip_model.eval()
            _blip_loaded = True
            print("[BLIP] Model ready.")
        except Exception as e:
            print(f"[BLIP] Failed to load: {e}")
            _blip_failed = True


def _blip_caption(image_path: str) -> str:
    """Get a raw image caption from BLIP."""
    _load_blip()
    if _blip_failed or not _blip_loaded:
        return ""
    try:
        import torch
        img = Image.open(image_path).convert("RGB")
        inputs = _blip_processor(img, return_tensors="pt")
        with torch.no_grad():
            out = _blip_model.generate(**inputs, max_new_tokens=80)
        caption = _blip_processor.decode(out[0], skip_special_tokens=True)
        return caption.strip()
    except Exception as e:
        print(f"[BLIP] Caption error: {e}")
        return ""


_NAME_CATEGORY_HINTS = {
    "jeans": "bottoms", "denim": "bottoms", "trousers": "bottoms",
    "pants": "bottoms", "shorts": "bottoms", "leggings": "bottoms", "skirt": "bottoms",
    "shirt": "tops", "tee": "tops", "blouse": "tops", "sweater": "tops",
    "hoodie": "tops", "tank": "tops", "polo": "tops",
    "dress": "dresses", "gown": "dresses", "maxi": "dresses",
    "jacket": "outerwear", "coat": "outerwear", "blazer": "outerwear",
    "sneaker": "shoes", "boot": "shoes", "heel": "shoes", "sandal": "shoes",
    "bag": "bags", "tote": "bags", "backpack": "bags", "purse": "bags",
    "watch": "accessories", "belt": "accessories", "scarf": "accessories",
    "ring": "jewelry", "necklace": "jewelry", "bracelet": "jewelry", "earring": "jewelry",
    "sunglasses": "glasses", "eyewear": "glasses",
}


def _infer_category(name: str, category: str) -> str:
    """Override a potentially wrong category using keywords in the product name."""
    name_lower = name.lower()
    for keyword, cat in _NAME_CATEGORY_HINTS.items():
        if keyword in name_lower:
            return cat
    return category


def _build_ecommerce_description(
    caption: str,
    name: str,
    category: str,
    tags: list,
) -> str:
    """Turn a raw BLIP caption into a polished ecommerce description."""
    category = _infer_category(name, category)
    tag_words = [t.strip().lower() for t in (tags or []) if t.strip()]
    colour = next((t for t in tag_words if t not in (
        "men", "women", "boys", "girls", "unisex",
        "casual", "formal", "sports", "ethnic", "party",
        "travel", "summer", "winter", "fall", "spring"
    )), "")
    usage = next((t for t in tag_words if t in (
        "casual", "formal", "sports", "ethnic", "party", "travel"
    )), "everyday")
    season = next((t for t in tag_words if t in (
        "summer", "winter", "fall", "spring"
    )), "")

    season_note = {
        "summer": "Lightweight and breathable — a natural choice for warm-weather styling.",
        "winter": "Warm and cosy, crafted to keep you comfortable through cold-weather dressing.",
        "fall":   "A seasonal essential that transitions effortlessly through changing weather.",
        "spring": "Fresh, light and ready for the new season.",
    }.get(season, "")

    colour_str = f"{colour} " if colour else ""

    if caption:
        visual = caption[0].upper() + caption[1:]
        if not visual.endswith("."):
            visual += "."
    else:
        visual = ""

    detail = {
        "tops": (
            f"The {name} is a {colour_str}top crafted for {usage} wear. "
            f"Its relaxed yet tailored silhouette pairs effortlessly with jeans, trousers, or skirts, "
            f"making it a go-to layering piece. Soft, breathable fabric keeps you comfortable from morning to evening."
        ),
        "bottoms": (
            f"The {name} are {colour_str}bottoms built for {usage} wear. "
            f"With a flattering cut and flexible waistband, they move with you through every part of the day. "
            f"Versatile enough to dress up with a blazer or keep casual with a simple tee — "
            f"a wardrobe staple that never goes out of style."
        ),
        "dresses": (
            f"The {name} is a {colour_str}dress that flatters every silhouette. "
            f"Designed for {usage} day-to-night dressing, its fluid lines and thoughtful cut make it "
            f"effortless to wear and easy to style. Pair with heels for an elevated look or sneakers for a relaxed vibe."
        ),
        "outerwear": (
            f"The {name} is a {colour_str}outerwear piece built for {usage} days. "
            f"A refined cut and quality construction keep you warm without sacrificing style. "
            f"Works over anything — from a simple tee to a full evening outfit."
        ),
        "shoes": (
            f"The {name} are {colour_str}shoes engineered for {usage} comfort without compromising on style. "
            f"Cushioned insole, durable outsole and a clean finish make them an all-day companion — "
            f"whether you're commuting, working or heading out."
        ),
        "accessories": (
            f"The {name} is a {colour_str}accessory that instantly elevates any {usage} look. "
            f"Minimal, versatile, and built to last — it works with everything in your wardrobe."
        ),
        "glasses": (
            f"The {name} are {colour_str}frames that combine lightweight comfort with a refined aesthetic. "
            f"Designed for {usage} wear, they feature durable hinges and UV-protective lenses — "
            f"stylish from the first wear."
        ),
        "bags": (
            f"The {name} is a {colour_str}bag that balances practicality and style for {usage} use. "
            f"Spacious enough for daily essentials, with structured compartments to keep everything organised. "
            f"A versatile carry that works from desk to weekend."
        ),
        "jewelry": (
            f"The {name} is a {colour_str}jewelry piece that adds instant elegance to any {usage} outfit. "
            f"Crafted with attention to detail, it catches the light beautifully and pairs well with "
            f"both minimalist and layered styling."
        ),
    }.get(category.lower(), (
        f"The {name} is a {colour_str}product designed for {usage} use. "
        f"Quality craftsmanship and thoughtful design make it a reliable choice for everyday life."
    ))

    parts = [p for p in [visual, detail, season_note] if p]
    return " ".join(parts)


# ── Template fallback (no BLIP, no image) ─────────────────────────────────────

_TEMPLATES = {
    "tops": [
        (
            "The {name} is a versatile {colour}top designed for {usage} wear. "
            "Its relaxed silhouette pairs effortlessly with jeans, trousers, or skirts. "
            "Soft, breathable fabric keeps you comfortable and looking sharp all day long."
        ),
        (
            "Elevate your wardrobe with the {name} — a {colour}top built for {usage} wear and everyday comfort. "
            "The clean cut and quality fabric make it easy to layer or wear on its own, "
            "transitioning seamlessly from casual mornings to social evenings."
        ),
    ],
    "bottoms": [
        (
            "The {name} are {colour}bottoms built for {usage} comfort without sacrificing style. "
            "A flattering cut and flexible construction make them easy to dress up with a blazer "
            "or keep casual with a simple tee — a true wardrobe staple for any occasion."
        ),
        (
            "Introducing the {name} — {colour}bottoms that deliver a clean silhouette for {usage} wear. "
            "Designed with a comfortable fit and durable fabric, they hold their shape all day "
            "and pair with virtually anything in your wardrobe."
        ),
    ],
    "dresses": [
        (
            "The {name} is a {colour}dress that flatters every figure. "
            "Designed for {usage} day-to-night dressing, its fluid lines and thoughtful cut make it "
            "effortless to style — pair with heels for a polished look or sneakers for a relaxed vibe."
        ),
        (
            "Make a statement in the {name} — a {colour}dress crafted for {usage} occasions. "
            "The structured yet comfortable fit moves with you through every moment, "
            "while the refined finish keeps you looking put-together from morning to evening."
        ),
    ],
    "outerwear": [
        (
            "The {name} is a {colour}outerwear piece built for {usage} days. "
            "A refined cut, quality lining, and durable construction keep you warm without sacrificing style. "
            "Works over anything from a simple tee to a full evening outfit."
        ),
        (
            "Your go-to layer for cooler days — the {name}. "
            "This {colour}jacket combines practical warmth with a polished silhouette, "
            "making it a versatile addition to any {usage} wardrobe."
        ),
    ],
    "shoes": [
        (
            "The {name} are {colour}shoes engineered for {usage} comfort without compromising style. "
            "A cushioned insole, durable outsole, and clean finish make them an all-day companion — "
            "whether you're commuting, at the office, or heading out for the evening."
        ),
        (
            "Step out in the {name} — {colour}footwear designed for versatility and long-lasting comfort. "
            "The refined silhouette complements both casual and smart-casual outfits, "
            "making them one of the most flexible pairs in your collection."
        ),
    ],
    "accessories": [
        (
            "The {name} is a {colour}accessory that instantly elevates any {usage} look. "
            "Minimal in design, maximum in impact — it works with everything in your wardrobe "
            "and adds a polished finishing touch to both simple and layered outfits."
        ),
        (
            "Complete your look with the {name} — a {colour}accessory built for effortless {usage} styling. "
            "Lightweight, durable, and versatile enough to complement any outfit from casual to formal."
        ),
    ],
    "glasses": [
        (
            "The {name} are {colour}frames crafted for {usage} wear. "
            "Lightweight construction and durable hinges ensure all-day comfort, "
            "while the refined silhouette adds an effortlessly stylish edge to any outfit."
        ),
        (
            "Elevate your look with the {name} — {colour}eyewear designed for comfort and everyday elegance. "
            "UV-protective lenses and a slim profile make them a practical and stylish choice "
            "for both indoor and outdoor wear."
        ),
    ],
    "bags": [
        (
            "The {name} is a {colour}bag that balances practicality and style for {usage} use. "
            "Spacious enough for daily essentials, with structured compartments to keep everything organised. "
            "A versatile carry that works from the office to the weekend."
        ),
        (
            "Carry everything you need in the {name} — a versatile {colour}bag built for {usage} life. "
            "Quality hardware, durable stitching, and thoughtful pockets make it "
            "as functional as it is stylish."
        ),
    ],
    "jewelry": [
        (
            "The {name} is a {colour}jewelry piece that adds instant elegance to any {usage} outfit. "
            "Crafted with attention to detail, it catches the light beautifully "
            "and pairs well with both minimalist and layered styling."
        ),
        (
            "Make a statement with the {name} — {colour}jewelry designed for effortless {usage} styling. "
            "A timeless piece that works as a standalone accent or layered with complementary jewellery."
        ),
    ],
}
_DEFAULT_TEMPLATES = [
    (
        "The {name} is a {colour}product designed for {usage} use. "
        "Quality craftsmanship and a thoughtful design make it a reliable and stylish choice "
        "for everyday life — built to last and easy to incorporate into any routine."
    ),
    (
        "Introducing the {name} — a versatile {colour}product that works across multiple occasions. "
        "Durable materials and a refined finish ensure it stands up to daily use "
        "while maintaining a clean, modern aesthetic."
    ),
]


def _template_description(name: str, category: str, tags: list) -> str:
    category = _infer_category(name, category)
    tag_words = [t.strip().lower() for t in (tags or []) if t.strip()]
    colour = next((t for t in tag_words if t not in (
        "men", "women", "boys", "girls", "unisex",
        "casual", "formal", "sports", "ethnic", "party",
        "travel", "summer", "winter", "fall", "spring"
    )), "")
    usage = next((t for t in tag_words if t in (
        "casual", "formal", "sports", "ethnic", "party", "travel"
    )), "everyday")

    colour_str = f"{colour} " if colour else ""
    templates = _TEMPLATES.get(category.lower(), _DEFAULT_TEMPLATES)
    idx = int(hashlib.md5(name.encode()).hexdigest(), 16) % len(templates)
    return templates[idx].format(name=name, colour=colour_str, usage=usage)


# ── Public API ─────────────────────────────────────────────────────────────────

def generate_description(
    image_path: str,
    name: str = "",
    category: str = "",
    tags: list = None,
) -> str:
    """
    Generate a product description.
    1. Try BLIP (reads the actual image visually).
    2. Fall back to template if BLIP unavailable or image missing.
    """
    if image_path and Path(image_path).exists():
        caption = _blip_caption(image_path)
        if caption:
            return _build_ecommerce_description(caption, name, category, tags or [])

    return _template_description(name or Path(image_path).stem, category, tags or [])
