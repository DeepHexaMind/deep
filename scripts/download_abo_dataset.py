"""
Downloads a small subset of the Amazon Berkeley Objects (ABO) dataset.
Run from feature-fashionai/:
    python scripts/download_abo_dataset.py --limit 20
"""

import argparse
import csv
import gzip
import json
import shutil
import time
from pathlib import Path
from urllib.request import urlretrieve, urlopen, Request
from urllib.error import URLError

LISTINGS_URL = "https://amazon-berkeley-objects.s3.amazonaws.com/listings/metadata/listings_0.json.gz"
IMAGES_URL   = "https://amazon-berkeley-objects.s3.amazonaws.com/images/metadata/images.csv.gz"
IMAGE_BASE   = "https://amazon-berkeley-objects.s3.amazonaws.com/images/small"
OUT_BASE     = Path("./static/dataset/abo")
CACHE_DIR    = Path("./static/dataset/_cache")

CATEGORY_MAP = {
    "SHIRT": "tops", "BLOUSE": "tops", "SWEATER": "tops", "JACKET": "outerwear",
    "COAT": "outerwear", "PANTS": "bottoms", "JEANS": "bottoms", "SKIRT": "bottoms",
    "DRESS": "dresses", "SHOES": "shoes", "BOOTS": "shoes", "SNEAKERS": "shoes",
    "WATCH": "accessories", "BAG": "accessories", "PURSE": "accessories",
    "CHAIR": "furniture", "TABLE": "furniture", "SOFA": "furniture",
    "LAMP": "home", "VASE": "home", "PILLOW": "home",
    "HEADPHONE": "electronics", "SPEAKER": "electronics", "CAMERA": "electronics",
    "MUG": "kitchen", "BOWL": "kitchen", "CUP": "kitchen",
}


def get_text(field, lang="en_US"):
    if not field:
        return ""
    for item in field:
        if isinstance(item, dict) and item.get("language_tag", "") == lang:
            return item.get("value", "")
    if field and isinstance(field[0], dict):
        return field[0].get("value", "")
    return ""


def infer_category(item_type: str) -> str:
    upper = (item_type or "").upper()
    for key, cat in CATEGORY_MAP.items():
        if key in upper:
            return cat
    return "home"


def infer_price(category: str) -> float:
    return {"furniture": 149.99, "electronics": 89.99, "kitchen": 34.99,
            "home": 44.99, "tops": 39.99, "bottoms": 49.99, "shoes": 69.99,
            "accessories": 29.99, "outerwear": 79.99, "dresses": 64.99}.get(category, 39.99)


def build_description(name, category, brand, color, material):
    parts = []
    if brand:
        parts.append(f"By {brand}.")
    color_str = f"{color.lower()} " if color else ""
    mat_str   = f" crafted from {material.lower()}" if material else ""
    parts.append(f"The {name} is a {color_str}{category}{mat_str}.")
    parts.append({
        "furniture": "Perfect for living spaces, combining form and function.",
        "electronics": "Designed for performance and everyday reliability.",
        "kitchen": "A kitchen essential built for daily use.",
        "home": "A stylish home accent that elevates any room.",
        "tops": "Pairs effortlessly with jeans or trousers.",
        "bottoms": "Easy to dress up or down for any occasion.",
        "shoes": "Versatile footwear for any look.",
        "accessories": "The finishing touch for any outfit or space.",
        "outerwear": "Stay warm without sacrificing style.",
        "dresses": "A timeless silhouette for day-to-night occasions.",
    }.get(category, "A quality product designed to last."))
    return " ".join(parts)


def download_file(url, dest, label=""):
    dest = Path(dest)
    if dest.exists():
        return True
    print(f"  Downloading {label or dest.name}...")
    try:
        urlretrieve(url, dest)
        return True
    except URLError as e:
        print(f"  ERROR: {e}")
        return False


def download_image(url, dest):
    try:
        req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urlopen(req, timeout=15) as r, open(dest, "wb") as f:
            shutil.copyfileobj(r, f)
        return Path(dest).stat().st_size > 2000
    except Exception:
        return False


def load_image_index(cache_dir):
    """Returns dict: image_id -> path (e.g. '0a/abcd1234.jpg')"""
    gz = cache_dir / "images.csv.gz"
    if not download_file(IMAGES_URL, gz, "images index (~40MB)"):
        return {}
    index = {}
    with gzip.open(gz, "rt", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            image_id = row.get("image_id", "").strip()
            path     = row.get("path", "").strip()
            if image_id and path:
                index[image_id] = path
    print(f"  Image index loaded: {len(index):,} entries")
    return index


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit",     type=int, default=20)
    parser.add_argument("--min-views", type=int, default=4)
    args = parser.parse_args()

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    OUT_BASE.mkdir(parents=True, exist_ok=True)

    # Step 1 — image index
    print("Step 1/3 — Loading image index...")
    image_index = load_image_index(CACHE_DIR)
    if not image_index:
        print("Failed to load image index. Check your internet connection.")
        return

    # Step 2 — listings metadata
    print("Step 2/3 — Loading product metadata...")
    listings_gz = CACHE_DIR / "listings_0.json.gz"
    if not download_file(LISTINGS_URL, listings_gz, "product metadata (~80MB)"):
        return

    candidates = []
    with gzip.open(listings_gz, "rt", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue

            all_ids = []
            if item.get("main_image_id"):
                all_ids.append(item["main_image_id"])
            all_ids += item.get("other_image_id", [])

            # Filter: must have enough images AND all must be in the index
            valid_ids = [i for i in all_ids if i in image_index]
            if len(valid_ids) < args.min_views:
                continue

            name = get_text(item.get("item_name", []))
            if not name:
                continue

            item_type = get_text(item.get("item_type_name", []))
            category  = infer_category(item_type)

            candidates.append({
                "id":        item.get("item_id", ""),
                "name":      name[:100],
                "category":  category,
                "brand":     get_text(item.get("brand", [])),
                "color":     get_text(item.get("color", [])),
                "material":  get_text(item.get("material", [])),
                "price":     infer_price(category),
                "image_ids": valid_ids[:6],
            })

            if len(candidates) >= args.limit * 3:
                break

    print(f"  Found {len(candidates)} valid products")

    # Step 3 — download images
    print(f"Step 3/3 — Downloading {args.limit} products...")
    downloaded = 0
    for product in candidates:
        if downloaded >= args.limit:
            break

        pid     = product["id"]
        out_dir = OUT_BASE / pid

        if out_dir.exists() and len(list(out_dir.glob("view_*.jpg"))) >= args.min_views:
            downloaded += 1
            continue

        out_dir.mkdir(parents=True, exist_ok=True)
        ok_count = 0

        for i, img_id in enumerate(product["image_ids"]):
            img_path = image_index.get(img_id, "")
            if not img_path:
                continue
            url  = f"{IMAGE_BASE}/{img_path}"
            dest = out_dir / f"view_{i+1}.jpg"
            if download_image(url, dest):
                ok_count += 1
            time.sleep(0.05)

        if ok_count < args.min_views:
            shutil.rmtree(out_dir, ignore_errors=True)
            continue

        desc = build_description(
            product["name"], product["category"],
            product["brand"], product["color"], product["material"]
        )
        tags = [t for t in [product["brand"], product["color"], product["material"]] if t]
        with open(out_dir / "meta.json", "w", encoding="utf-8") as f:
            json.dump({
                "id":          pid,
                "name":        product["name"],
                "category":    product["category"],
                "price":       product["price"],
                "tags":        tags,
                "description": desc,
            }, f, ensure_ascii=False, indent=2)

        downloaded += 1
        print(f"  [{downloaded}/{args.limit}] {product['name'][:55]} ({ok_count} views)")

    print(f"\nDone! {downloaded} products in {OUT_BASE.resolve()}")
    print("In the admin -> Add Product -> pick all view_*.jpg from any folder.")


if __name__ == "__main__":
    main()
