# backend/services/color_variant.py
#
# Recolors white-background clothing images using LAB color space.
# Strategy:
#   1. Flood-fill from image corners to isolate the white background.
#   2. Keep the L (lightness) channel — preserves all fabric texture and shadows.
#   3. Replace A and B channels (color) with target color values.
#   4. Blend softly at garment edges for a natural result.

import cv2
import numpy as np
from pathlib import Path

# Target LAB color values (A, B channels; 0-255 OpenCV range, neutral = 128)
# L channel is ALWAYS preserved from the original to keep texture/shadows.
_COLOR_LAB = {
    'red':    (175, 145),
    'orange': (158, 175),
    'yellow': (128, 200),
    'green':  ( 80, 148),
    'cyan':   ( 90, 100),
    'blue':   (110,  85),
    'navy':   (115,  90),
    'purple': (155,  90),
    'pink':   (168, 128),
    'brown':  (148, 150),
    'beige':  (132, 142),
}

# Neutral colors: only the L channel is changed, A/B are desaturated to 128
_NEUTRAL_L = {
    'black': 30,
    'gray':  110,
    'grey':  110,
    'white': 230,
}


def generate_color_variant(source_path: str, color: str, output_path: str) -> str:
    """
    Recolor a white-background clothing image to the target color.
    Saves result to output_path and returns it.
    """
    color_key = color.strip().lower()

    img_bgr = cv2.imread(source_path)
    if img_bgr is None:
        raise FileNotFoundError(f"Image not found: {source_path}")

    # Resize for consistency (preserved aspect feel, square canvas)
    img_bgr = cv2.resize(img_bgr, (512, 512), interpolation=cv2.INTER_AREA)

    # Build precise clothing mask by removing white background
    clothing_mask = _extract_clothing_mask(img_bgr)

    if color_key in _NEUTRAL_L:
        result = _apply_neutral(img_bgr, _NEUTRAL_L[color_key], clothing_mask)
    elif color_key in _COLOR_LAB:
        result = _apply_lab_color(img_bgr, _COLOR_LAB[color_key], clothing_mask)
    else:
        result = img_bgr  # Unknown color — return original unchanged

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(output_path, result)
    return output_path


def _extract_clothing_mask(img_bgr: np.ndarray) -> np.ndarray:
    """
    Returns a soft mask (0-255) covering only the clothing pixels.

    Works on white/near-white background product shots:
      1. Lower threshold (220) + flood-fill from all edges catches JPEG-compressed backgrounds.
      2. Hard exclusion of all high-brightness pixels as a safety net.
      3. Morphological cleanup + soft edge blur.
    """
    h, w = img_bgr.shape[:2]
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)

    # ── 1. Threshold at 220 — catches off-white/JPEG-compressed backgrounds ──
    _, thresh = cv2.threshold(gray, 220, 255, cv2.THRESH_BINARY)

    # ── 2. Flood-fill from ALL edge pixels (not just corners) ─────────────
    bg_mask = np.zeros((h + 2, w + 2), dtype=np.uint8)
    flood = thresh.copy()

    edge_seeds = (
        [(0, x) for x in range(w)] +          # top row
        [(h - 1, x) for x in range(w)] +       # bottom row
        [(y, 0) for y in range(h)] +            # left col
        [(y, w - 1) for y in range(h)]          # right col
    )
    for (row, col) in edge_seeds:
        if flood[row, col] == 255 and bg_mask[row + 1, col + 1] == 0:
            cv2.floodFill(flood, bg_mask, (col, row), 128,
                          loDiff=15, upDiff=15,
                          flags=cv2.FLOODFILL_MASK_ONLY | (128 << 8))

    flood_bg = (bg_mask[1:-1, 1:-1] == 128).astype(np.uint8) * 255

    # ── 3. Safety net: also exclude ANY near-white pixel (brightness > 220) ──
    # This catches background areas not connected to the edges (e.g. gaps inside collar)
    bright_bg = (gray > 220).astype(np.uint8) * 255

    # Combine both background sources
    background = cv2.bitwise_or(flood_bg, bright_bg)

    # ── 4. Clothing = everything not background ───────────────────────────
    clothing = cv2.bitwise_not(background)

    # ── 5. Morphological cleanup ──────────────────────────────────────────
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    clothing = cv2.morphologyEx(clothing, cv2.MORPH_CLOSE, kernel, iterations=3)
    clothing = cv2.morphologyEx(clothing, cv2.MORPH_OPEN,  kernel, iterations=1)

    # ── 6. Keep only the largest connected region (the garment itself) ────
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(clothing, connectivity=8)
    if num_labels > 1:
        largest = 1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])
        clothing = np.where(labels == largest, 255, 0).astype(np.uint8)

    # ── 7. Soft edge blur for natural blending ────────────────────────────
    clothing = cv2.GaussianBlur(clothing, (11, 11), 0)

    return clothing


def _fabric_blend_weight(L: np.ndarray) -> np.ndarray:
    """
    Returns a per-pixel blend weight (0-1) based on lightness.

    Real fabric behaviour:
      - Highlights (high L) → color fades toward white, low weight
      - Shadows (low L)     → color fades toward black, low weight
      - Mid-tones           → full color, weight = 1.0

    Bell curve centered at L=140 (slightly bright mid-tone for clothing).
    """
    center = 140.0
    sigma  = 75.0
    weight = np.exp(-((L - center) ** 2) / (2 * sigma ** 2))
    return weight.astype(np.float32)


def _apply_lab_color(img_bgr: np.ndarray, target_ab: tuple, mask: np.ndarray) -> np.ndarray:
    """
    Recolor garment in LAB space with lightness-aware blending.

    - L channel is always preserved (fabric texture, folds, shadows).
    - A/B channels are blended toward the target color, but the strength
      is modulated by a lightness bell-curve: highlights stay light,
      shadows stay dark — just like real dyed fabric.
    """
    lab = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)

    # Garment mask (0-1)
    m = mask.astype(np.float32) / 255.0

    # Lightness-aware weight — reduces color in highlights and deep shadows
    fabric_w = _fabric_blend_weight(lab[:, :, 0])

    # Final blend = mask × fabric_weight
    blend = m * fabric_w

    target_a, target_b = float(target_ab[0]), float(target_ab[1])

    lab[:, :, 1] = lab[:, :, 1] * (1 - blend) + target_a * blend
    lab[:, :, 2] = lab[:, :, 2] * (1 - blend) + target_b * blend

    # Slight contrast boost on the garment to make fabric texture pop
    L_mean = np.mean(lab[:, :, 0][mask > 128])
    lab[:, :, 0] = np.where(
        mask > 128,
        np.clip((lab[:, :, 0] - L_mean) * 1.08 + L_mean, 0, 255),
        lab[:, :, 0]
    )

    result = cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)
    return result


def _apply_neutral(img_bgr: np.ndarray, target_l: int, mask: np.ndarray) -> np.ndarray:
    """
    Black / gray / white: desaturate A+B and shift L with lightness-aware blending.
    """
    lab = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)

    m = mask.astype(np.float32) / 255.0
    fabric_w = _fabric_blend_weight(lab[:, :, 0])
    blend = m * fabric_w

    # Desaturate
    lab[:, :, 1] = lab[:, :, 1] * (1 - blend) + 128.0 * blend
    lab[:, :, 2] = lab[:, :, 2] * (1 - blend) + 128.0 * blend

    # Shift lightness
    lab[:, :, 0] = np.where(
        mask > 128,
        lab[:, :, 0] * (1 - m) + float(target_l) * m,
        lab[:, :, 0]
    )

    # Contrast boost to keep fabric texture visible
    L_mean = np.mean(lab[:, :, 0][mask > 128])
    lab[:, :, 0] = np.where(
        mask > 128,
        np.clip((lab[:, :, 0] - L_mean) * 1.1 + L_mean, 0, 255),
        lab[:, :, 0]
    )

    result = cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)
    return result
