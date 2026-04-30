"""
Downloads real fashion photos from Unsplash (free, no API key required)
and saves them organized by category into static/dataset/deepfashion/

Usage:
    python scripts/download_fashion_images.py

Output folder structure:
    static/dataset/deepfashion/
        tops/         (10 images)
        bottoms/      (10 images)
        dresses/      (10 images)
        outerwear/    (10 images)
        shoes/        (10 images)
        accessories/  (10 images)
"""

import time
import urllib.request
import urllib.error
from pathlib import Path

# Unsplash Source API — free, no key, returns a random photo for the query.
# We fix the seed (via /user/ or just repeated calls) to get varied images.
# Format: https://source.unsplash.com/WxHxe?{query}
# We use different sizes as a seed trick to get different photos per slot.

CATEGORIES = {
    "tops": [
        "white+dress+shirt+fashion",
        "navy+striped+top+fashion",
        "black+turtleneck+sweater",
        "floral+blouse+fashion",
        "graphic+tshirt+street+style",
        "linen+shirt+fashion",
        "crop+top+fashion",
        "silk+blouse+fashion",
        "knit+sweater+fashion",
        "polo+shirt+fashion",
    ],
    "bottoms": [
        "slim+jeans+fashion",
        "pleated+trousers+fashion",
        "floral+midi+skirt",
        "cargo+pants+fashion",
        "leather+mini+skirt+fashion",
        "wide+leg+linen+trousers",
        "high+waist+jeans+fashion",
        "pencil+skirt+fashion",
        "culottes+fashion",
        "shorts+fashion+street",
    ],
    "dresses": [
        "little+black+dress+fashion",
        "floral+wrap+maxi+dress",
        "sundress+summer+fashion",
        "velvet+evening+gown+fashion",
        "denim+shirt+dress+fashion",
        "striped+knit+dress+fashion",
        "bodycon+dress+fashion",
        "shirt+dress+fashion",
        "slip+dress+fashion",
        "cocktail+dress+fashion",
    ],
    "outerwear": [
        "camel+wool+coat+fashion",
        "leather+biker+jacket+fashion",
        "puffer+jacket+fashion",
        "denim+jacket+fashion",
        "trench+coat+fashion",
        "navy+blazer+fashion",
        "fur+coat+fashion",
        "windbreaker+jacket+fashion",
        "bomber+jacket+fashion",
        "cape+coat+fashion",
    ],
    "shoes": [
        "white+sneakers+fashion",
        "ankle+boots+black+fashion",
        "stiletto+heels+fashion",
        "chelsea+boots+suede+fashion",
        "strappy+sandals+fashion",
        "loafers+leather+fashion",
        "platform+shoes+fashion",
        "mules+shoes+fashion",
        "ballet+flats+fashion",
        "knee+high+boots+fashion",
    ],
    "accessories": [
        "silk+scarf+fashion",
        "leather+belt+fashion",
        "oversized+sunglasses+fashion",
        "canvas+tote+bag+fashion",
        "gold+chain+necklace+fashion",
        "wool+beanie+hat+fashion",
        "leather+handbag+fashion",
        "statement+earrings+fashion",
        "watch+fashion+accessory",
        "baseball+cap+fashion",
    ],
}

OUT_BASE = Path("static/dataset/deepfashion")
SIZES = [
    "400x500", "401x501", "402x502", "403x503", "404x504",
    "405x505", "406x506", "407x507", "408x508", "409x509",
]

def download_image(url: str, dest: Path, retries: int = 3) -> bool:
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = resp.read()
            if len(data) < 5000:  # skip tiny/error responses
                return False
            dest.write_bytes(data)
            return True
        except Exception as e:
            if attempt < retries - 1:
                time.sleep(1)
            else:
                print(f"    ✗ Failed: {e}")
    return False


def main():
    total = sum(len(v) for v in CATEGORIES.values())
    print(f"Downloading {total} fashion images to {OUT_BASE}/")
    print("This may take a minute...\n")

    downloaded = 0
    skipped = 0

    for category, queries in CATEGORIES.items():
        cat_dir = OUT_BASE / category
        cat_dir.mkdir(parents=True, exist_ok=True)
        print(f"[{category}]")

        for i, query in enumerate(queries):
            dest = cat_dir / f"{i+1:02d}.jpg"
            if dest.exists():
                print(f"  {i+1:02d}. already exists, skipping")
                skipped += 1
                continue

            size = SIZES[i % len(SIZES)]
            url = f"https://source.unsplash.com/{size}/?{query}"
            print(f"  {i+1:02d}. {query.replace('+', ' ')} ... ", end="", flush=True)

            if download_image(url, dest):
                print("✓")
                downloaded += 1
            else:
                print("✗ skipped")
                skipped += 1

            time.sleep(0.4)  # be polite to Unsplash
        print()

    print(f"Done! {downloaded} downloaded, {skipped} skipped/existed")
    print(f"\nImages saved to: {OUT_BASE.resolve()}")
    print("\nFolder structure:")
    for cat in CATEGORIES:
        count = len(list((OUT_BASE / cat).glob("*.jpg")))
        print(f"  {OUT_BASE}/{cat}/  ({count} images)")


if __name__ == "__main__":
    main()
