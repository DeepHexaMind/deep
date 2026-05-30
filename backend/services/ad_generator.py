import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFont

_FONT_CANDIDATES = [
    # Windows
    "C:/Windows/Fonts/arial.ttf",
    "C:/Windows/Fonts/segoeui.ttf",
    "C:/Windows/Fonts/calibri.ttf",
    # macOS
    "/System/Library/Fonts/Helvetica.ttc",
    "/Library/Fonts/Arial.ttf",
    # Linux
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
]


def _load_font(size: int):
    for path in _FONT_CANDIDATES:
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> list[str]:
    words = text.split()
    if not words:
        return []
    lines = []
    current = words[0]
    for word in words[1:]:
        trial = f"{current} {word}"
        box = draw.textbbox((0, 0), trial, font=font)
        if (box[2] - box[0]) <= max_width:
            current = trial
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def generate_advertisement_image(
    product_id: str,
    product_image_path: Path,
    title: str,
    description: str,
    static_dir: str,
) -> str:
    """
    Generates a structured square ad (1280x1280) using the real product image.
    No pretrained model required.
    """
    product_dir = Path(static_dir) / "products" / str(product_id)
    product_dir.mkdir(parents=True, exist_ok=True)
    out_path = product_dir / "advertisement.png"

    product_img = Image.open(product_image_path).convert("RGB")

    # Background: blurred/zoomed version of the product for a premium look
    bg = product_img.resize((1280, 1280), Image.Resampling.LANCZOS)
    bg = ImageEnhance.Color(bg).enhance(1.1)
    bg = ImageEnhance.Contrast(bg).enhance(1.1)

    overlay = Image.new("RGBA", (1280, 1280), (0, 0, 0, 0))
    o = ImageDraw.Draw(overlay)
    o.rectangle((0, 0, 1280, 1280), fill=(0, 0, 0, 40))
    o.rectangle((0, 860, 1280, 1280), fill=(10, 12, 22, 205))
    o.rounded_rectangle((60, 60, 380, 140), radius=22, fill=(255, 255, 255, 235))
    o.rounded_rectangle((900, 60, 1220, 140), radius=22, fill=(255, 94, 24, 240))

    canvas = Image.alpha_composite(bg.convert("RGBA"), overlay)
    draw = ImageDraw.Draw(canvas)

    font_brand = _load_font(34)
    font_title = _load_font(76)
    font_desc = _load_font(34)
    font_cta = _load_font(40)

    draw.text((90, 86), "OVERFITTED", fill=(15, 15, 15), font=font_brand)
    draw.text((930, 86), "NEW DROP", fill=(255, 255, 255), font=font_brand)

    # Product focus card
    card = Image.new("RGBA", (420, 420), (255, 255, 255, 235))
    card_draw = ImageDraw.Draw(card)
    card_draw.rounded_rectangle((0, 0, 420, 420), radius=32, fill=(255, 255, 255, 235))
    thumb = product_img.copy()
    thumb.thumbnail((360, 360), Image.Resampling.LANCZOS)
    card.paste(thumb, ((420 - thumb.width) // 2, (420 - thumb.height) // 2))
    canvas.paste(card, (800, 360), card)

    title_text = textwrap.shorten((title or "New Collection").upper(), width=28, placeholder="...")
    draw.text((70, 900), title_text, fill=(255, 255, 255), font=font_title)

    desc = (description or "").strip()
    desc = textwrap.shorten(desc, width=220, placeholder="...")
    lines = _wrap_text(draw, desc, font_desc, max_width=1120)
    y = 1015
    for line in lines[:3]:
        draw.text((70, y), line, fill=(225, 228, 238), font=font_desc)
        y += 46

    draw.text((980, 1188), "SHOP NOW", fill=(255, 255, 255), font=font_cta)

    canvas.convert("RGB").save(out_path, "PNG")
    return str(out_path)

