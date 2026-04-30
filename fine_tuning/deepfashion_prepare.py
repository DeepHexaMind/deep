# fine_tuning/deepfashion_prepare.py
"""
Prepares DeepFashion dataset for CAGR fine-tuning.

Usage:
  python fine_tuning/deepfashion_prepare.py \
    --deepfashion_root /path/to/DeepFashion/In-shop \
    --output fine_tuning/fashion_captions.csv
"""
import argparse
import csv
from pathlib import Path


def prepare(deepfashion_root: str, output: str) -> None:
    root = Path(deepfashion_root)
    anno_file = root / "Anno" / "list_description_inshop.txt"
    img_dir = root / "Img" / "img"

    rows = []

    if anno_file.exists():
        with open(anno_file) as f:
            lines = f.readlines()[2:]  # skip count and header lines
        for line in lines:
            parts = line.strip().split()
            if len(parts) < 1:
                continue
            img_name = parts[0]
            # Build caption from path tokens (category/style/etc)
            tokens = [p.replace("_", " ").lower() for p in Path(img_name).parts if p not in ("img", "")]
            caption = " ".join(tokens)
            rows.append({"image": img_name, "caption": caption})
    else:
        # Fallback: crawl image directory and build captions from paths
        if img_dir.exists():
            for img_path in sorted(img_dir.rglob("*.jpg")):
                rel = img_path.relative_to(img_dir)
                tokens = [p.replace("_", " ").lower() for p in rel.parts[:-1]]
                caption = " ".join(tokens)
                rows.append({"image": str(rel), "caption": caption})

    if not rows:
        print(f"Warning: no images found under {deepfashion_root}")

    Path(output).parent.mkdir(parents=True, exist_ok=True)
    with open(output, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["image", "caption"])
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {len(rows)} rows to {output}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--deepfashion_root", required=True, help="Path to DeepFashion In-shop root")
    p.add_argument("--output", default="fine_tuning/fashion_captions.csv")
    args = p.parse_args()
    prepare(args.deepfashion_root, args.output)
