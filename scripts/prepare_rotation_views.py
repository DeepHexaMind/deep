"""
Takes a folder of product images and creates 4 rotation-style views per image:
- view_1: full image (front)
- view_2: top half zoomed (detail)
- view_3: slightly brightened + contrast (side simulation)
- view_4: bottom half zoomed (detail)

Usage:
    python scripts/prepare_rotation_views.py --input path/to/images --output static/dataset/rotation

Example:
    python scripts/prepare_rotation_views.py --input C:/Downloads/fashion-small/images --output static/dataset/rotation
"""

import argparse
from pathlib import Path
from PIL import Image, ImageEnhance
import shutil

def make_views(src: Path, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    img = Image.open(src).convert("RGB")
    w, h = img.size

    # View 1: full image
    img.save(out_dir / "view_1.jpg", "JPEG", quality=90)

    # View 2: top 60% zoomed to full size
    top = img.crop((0, 0, w, int(h * 0.6))).resize((w, h), Image.LANCZOS)
    top.save(out_dir / "view_2.jpg", "JPEG", quality=90)

    # View 3: slight brightness + contrast boost (simulates different lighting angle)
    enhanced = ImageEnhance.Brightness(img).enhance(1.1)
    enhanced = ImageEnhance.Contrast(enhanced).enhance(1.1)
    enhanced.save(out_dir / "view_3.jpg", "JPEG", quality=90)

    # View 4: bottom 60% zoomed to full size
    bottom = img.crop((0, int(h * 0.4), w, h)).resize((w, h), Image.LANCZOS)
    bottom.save(out_dir / "view_4.jpg", "JPEG", quality=90)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="Folder with source images")
    parser.add_argument("--output", default="static/dataset/rotation", help="Output folder")
    parser.add_argument("--limit", type=int, default=50, help="Max products to process")
    args = parser.parse_args()

    src_dir = Path(args.input)
    out_base = Path(args.output)

    images = list(src_dir.glob("*.jpg")) + list(src_dir.glob("*.png")) + list(src_dir.glob("*.jpeg"))
    images = images[:args.limit]

    print(f"Processing {len(images)} images → {out_base}/")

    for i, img_path in enumerate(images):
        product_dir = out_base / img_path.stem
        make_views(img_path, product_dir)
        print(f"  [{i+1}/{len(images)}] {img_path.name} → {product_dir.name}/view_1..4.jpg")

    print(f"\nDone! {len(images)} products with 4 views each.")
    print(f"Output: {out_base.resolve()}")
    print("\nTo upload: select all 4 view_*.jpg files for one product in the admin.")


if __name__ == "__main__":
    main()
