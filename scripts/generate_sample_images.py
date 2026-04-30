"""
Run this once to generate sample product images in static/dataset/.
Each product gets a styled placeholder image with its name and category.

Usage:
    python scripts/generate_sample_images.py
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import json

DATASET = [
    # (filename_slug, name, category, color_bg, color_text)
    # TOPS
    ("tops_white_oxford", "Classic White Oxford Shirt", "tops", (245,245,245), (40,40,40)),
    ("tops_breton", "Navy Striped Breton Top", "tops", (30,60,120), (255,255,255)),
    ("tops_turtleneck", "Black Ribbed Turtleneck", "tops", (30,30,30), (255,255,255)),
    ("tops_floral_blouse", "Floral Print Blouse", "tops", (255,180,200), (80,20,40)),
    ("tops_graphic_tee", "Oversized Graphic Tee", "tops", (200,220,255), (20,20,80)),
    ("tops_linen_shirt", "Linen Button-Down Shirt", "tops", (240,230,200), (60,50,20)),
    # BOTTOMS
    ("bottoms_dark_jeans", "Slim Fit Dark Wash Jeans", "bottoms", (30,40,80), (255,255,255)),
    ("bottoms_trousers", "High-Waist Pleated Trousers", "bottoms", (80,80,80), (255,255,255)),
    ("bottoms_midi_skirt", "Floral Midi Skirt", "bottoms", (255,200,210), (80,20,40)),
    ("bottoms_cargo", "Cargo Pants Khaki", "bottoms", (160,150,100), (40,30,10)),
    ("bottoms_leather_skirt", "Black Leather Mini Skirt", "bottoms", (20,20,20), (255,255,255)),
    ("bottoms_linen_trousers", "Wide Leg Linen Trousers", "bottoms", (230,220,200), (60,50,20)),
    # DRESSES
    ("dresses_lbd", "Little Black Dress", "dresses", (15,15,15), (255,255,255)),
    ("dresses_maxi_wrap", "Floral Wrap Maxi Dress", "dresses", (255,220,180), (80,40,10)),
    ("dresses_sundress", "Off-Shoulder Sundress", "dresses", (180,230,255), (20,60,100)),
    ("dresses_velvet_gown", "Velvet Evening Gown", "dresses", (60,0,80), (255,200,255)),
    ("dresses_denim", "Denim Shirt Dress", "dresses", (100,130,180), (255,255,255)),
    ("dresses_knit", "Striped Knit Dress", "dresses", (240,240,240), (30,30,30)),
    # OUTERWEAR
    ("outerwear_camel_coat", "Camel Wool Overcoat", "outerwear", (200,160,90), (40,20,0)),
    ("outerwear_leather_jacket", "Black Leather Biker Jacket", "outerwear", (20,20,20), (255,255,255)),
    ("outerwear_puffer", "Puffer Quilted Jacket", "outerwear", (180,20,20), (255,255,255)),
    ("outerwear_denim_jacket", "Denim Trucker Jacket", "outerwear", (90,110,160), (255,255,255)),
    ("outerwear_trench", "Trench Coat Beige", "outerwear", (210,190,150), (50,40,20)),
    ("outerwear_blazer", "Blazer Navy Double-Breasted", "outerwear", (20,30,80), (255,255,255)),
    # SHOES
    ("shoes_white_sneakers", "White Leather Sneakers", "shoes", (250,250,250), (50,50,50)),
    ("shoes_ankle_boots", "Classic Ankle Boots Black", "shoes", (25,25,25), (255,255,255)),
    ("shoes_stilettos", "Pointed Toe Stilettos", "shoes", (180,20,60), (255,255,255)),
    ("shoes_chelsea", "Suede Chelsea Boots", "shoes", (120,90,60), (255,255,255)),
    ("shoes_sandals", "Strappy Sandals Gold", "shoes", (200,170,80), (60,40,0)),
    ("shoes_loafers", "Loafers Cognac Leather", "shoes", (140,80,40), (255,255,255)),
    # ACCESSORIES
    ("acc_silk_scarf", "Silk Scarf Floral", "accessories", (255,200,220), (80,20,40)),
    ("acc_belt", "Leather Belt Brown", "accessories", (120,70,30), (255,255,255)),
    ("acc_sunglasses", "Oversized Sunglasses", "accessories", (20,20,20), (255,255,255)),
    ("acc_tote", "Canvas Tote Bag", "accessories", (240,235,210), (50,45,20)),
    ("acc_necklace", "Gold Chain Necklace", "accessories", (212,175,55), (60,40,0)),
    ("acc_beanie", "Wool Beanie Hat", "accessories", (60,80,120), (255,255,255)),
]

OUT_DIR = Path("static/dataset")
OUT_DIR.mkdir(parents=True, exist_ok=True)

manifest = []

def make_image(slug, name, category, bg, fg):
    w, h = 400, 500
    img = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(img)

    # Category band at top
    band_colors = {
        "tops": (70, 130, 180), "bottoms": (60, 100, 160),
        "dresses": (180, 60, 100), "outerwear": (80, 80, 80),
        "shoes": (100, 140, 60), "accessories": (160, 120, 40),
    }
    band = band_colors.get(category, (100, 100, 100))
    draw.rectangle([0, 0, w, 50], fill=band)

    # Category label
    try:
        font_big = ImageFont.truetype("arial.ttf", 22)
        font_small = ImageFont.truetype("arial.ttf", 16)
        font_cat = ImageFont.truetype("arial.ttf", 18)
    except Exception:
        font_big = ImageFont.load_default()
        font_small = font_big
        font_cat = font_big

    draw.text((w // 2, 25), category.upper(), font=font_cat, fill=(255, 255, 255), anchor="mm")

    # Clothing silhouette (simple geometric shape per category)
    cx, cy = w // 2, h // 2
    shape_color = tuple(max(0, c - 40) for c in bg) if sum(bg) > 300 else tuple(min(255, c + 60) for c in bg)

    if category == "tops":
        draw.polygon([(cx-60,cy-80),(cx+60,cy-80),(cx+80,cy-40),(cx+70,cy+60),(cx-70,cy+60),(cx-80,cy-40)], fill=shape_color)
        draw.polygon([(cx-80,cy-40),(cx-120,cy-70),(cx-100,cy-20),(cx-70,cy+20)], fill=shape_color)
        draw.polygon([(cx+80,cy-40),(cx+120,cy-70),(cx+100,cy-20),(cx+70,cy+20)], fill=shape_color)
    elif category == "bottoms":
        draw.rectangle([cx-70, cy-80, cx+70, cy+80], fill=shape_color)
        draw.line([cx, cy-80, cx, cy+80], fill=bg, width=6)
    elif category == "dresses":
        draw.polygon([(cx-40,cy-100),(cx+40,cy-100),(cx+80,cy+100),(cx-80,cy+100)], fill=shape_color)
        draw.ellipse([cx-30, cy-130, cx+30, cy-100], fill=shape_color)
    elif category == "outerwear":
        draw.polygon([(cx-70,cy-90),(cx+70,cy-90),(cx+90,cy-40),(cx+80,cy+80),(cx-80,cy+80),(cx-90,cy-40)], fill=shape_color)
        draw.polygon([(cx-90,cy-40),(cx-140,cy-70),(cx-110,cy-10),(cx-80,cy+30)], fill=shape_color)
        draw.polygon([(cx+90,cy-40),(cx+140,cy-70),(cx+110,cy-10),(cx+80,cy+30)], fill=shape_color)
    elif category == "shoes":
        draw.ellipse([cx-80, cy-30, cx+80, cy+50], fill=shape_color)
        draw.rectangle([cx-60, cy-80, cx+20, cy+20], fill=shape_color)
    elif category == "accessories":
        draw.rectangle([cx-70, cy-50, cx+70, cy+50], fill=shape_color)
        draw.rectangle([cx-60, cy-40, cx+60, cy+40], fill=bg)

    # Product name (wrapped)
    words = name.split()
    lines, line = [], []
    for w_word in words:
        test = " ".join(line + [w_word])
        bbox = draw.textbbox((0, 0), test, font=font_big)
        if bbox[2] - bbox[0] > w - 40 and line:
            lines.append(" ".join(line))
            line = [w_word]
        else:
            line.append(w_word)
    if line:
        lines.append(" ".join(line))

    y_text = h - 30 - len(lines) * 28
    for ln in lines:
        draw.text((w // 2, y_text), ln, font=font_big, fill=fg, anchor="mm")
        y_text += 28

    path = OUT_DIR / f"{slug}.jpg"
    img.save(path, "JPEG", quality=90)
    return str(path).replace("\\", "/")


print("Generating sample product images...")
for slug, name, category, bg, fg in DATASET:
    path = make_image(slug, name, category, bg, fg)
    manifest.append({"slug": slug, "name": name, "category": category, "image_path": f"/static/dataset/{slug}.jpg"})
    print(f"  ✓ {name}")

# Save manifest for the API
with open("static/dataset/manifest.json", "w") as f:
    json.dump(manifest, f, indent=2)

print(f"\nDone! {len(DATASET)} images saved to static/dataset/")
print("Manifest saved to static/dataset/manifest.json")
