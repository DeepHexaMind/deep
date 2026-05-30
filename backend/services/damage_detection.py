# backend/services/damage_detection.py
import cv2
import numpy as np
from typing import Tuple
from PIL import Image
from dotenv import load_dotenv

load_dotenv()


def detect_damage(image_path: str) -> Tuple[bool, float]:
    try:
        img = cv2.imread(image_path)
        if img is None:
            return False, 0.0

        img = cv2.resize(img, (512, 512))
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        # Isolate the garment (remove white background)
        garment_mask = _extract_garment_mask(img)
        garment_pixels = np.sum(garment_mask > 0)

        # If almost nothing detected as garment, skip (bad photo)
        if garment_pixels < 512 * 512 * 0.05:
            return False, 0.0

        tear_score   = _detect_tears_and_holes(gray, garment_mask)
        stain_score  = _detect_stains(img, garment_mask)
        rough_score  = _detect_edge_roughness(garment_mask)

        combined = tear_score * 0.5 + stain_score * 0.3 + rough_score * 0.2

        print(
            f"[damage] tear={tear_score:.3f}  stain={stain_score:.3f}  "
            f"rough={rough_score:.3f}  combined={combined:.3f}"
        )

        # Require BOTH a high combined score AND at least two signals individually
        # elevated — a single high signal is almost always a false positive on
        # product photos (shadows, curved hems, coloured backgrounds).
        signals_elevated = sum([
            tear_score  > 0.55,
            stain_score > 0.55,
            rough_score > 0.55,
        ])
        is_damaged = combined > 0.75 and signals_elevated >= 2
        return is_damaged, combined

    except Exception as e:
        print(f"[damage] error: {e}")
        return False, 0.0


# ── garment segmentation ──────────────────────────────────────────────────────

def _extract_garment_mask(img_bgr: np.ndarray) -> np.ndarray:
    """
    Return binary mask (0/255) of the garment region.
    Works for both plain-white studio shots AND lifestyle/model photos by
    combining edge-based flood-fill with a GrabCut-style centre crop assumption.
    """
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape

    # ── attempt 1: white-background flood-fill (studio shots) ──────────────
    bg_threshold = 215  # slightly lower than before to catch off-white BGs
    _, thresh = cv2.threshold(gray, bg_threshold, 255, cv2.THRESH_BINARY)

    bg_mask = np.zeros((h + 2, w + 2), dtype=np.uint8)
    flood = thresh.copy()
    seed_points = (
        [(col, row) for col in range(0, w, 4) for row in [0, h - 1]] +
        [(col, row) for row in range(0, h, 4) for col in [0, w - 1]]
    )
    for col, row in seed_points:
        if flood[row, col] == 255 and bg_mask[row + 1, col + 1] == 0:
            cv2.floodFill(flood, bg_mask, (col, row), 128,
                          loDiff=20, upDiff=20,
                          flags=cv2.FLOODFILL_MASK_ONLY | (128 << 8))

    flood_bg   = (bg_mask[1:-1, 1:-1] == 128).astype(np.uint8) * 255
    bright_bg  = (gray > bg_threshold).astype(np.uint8) * 255
    background = cv2.bitwise_or(flood_bg, bright_bg)
    garment    = cv2.bitwise_not(background)

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    garment = cv2.morphologyEx(garment, cv2.MORPH_CLOSE, kernel, iterations=4)
    garment = cv2.morphologyEx(garment, cv2.MORPH_OPEN,  kernel, iterations=1)

    # Keep only the largest connected region
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(garment, connectivity=8)
    if num_labels > 1:
        largest = 1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])
        garment = np.where(labels == largest, 255, 0).astype(np.uint8)

    garment_pixels = np.sum(garment > 0)

    # ── attempt 2: centre-crop fallback for non-white backgrounds ──────────
    # If the white-BG approach found almost nothing or covers >90% of the image
    # (meaning it failed to separate garment from BG), fall back to using the
    # central 60% of the image as a proxy garment region.
    total = h * w
    if garment_pixels < total * 0.08 or garment_pixels > total * 0.90:
        fallback = np.zeros_like(gray)
        margin_y = int(h * 0.12)
        margin_x = int(w * 0.08)
        fallback[margin_y:h - margin_y, margin_x:w - margin_x] = 255
        garment = fallback

    return garment


# ── signal 1: tears and holes ─────────────────────────────────────────────────

def _detect_tears_and_holes(gray: np.ndarray, garment_mask: np.ndarray) -> float:
    """
    Tears and holes appear as dark irregular patches INSIDE the garment.
    Strategy: within the garment area, find dark connected regions that are
    small enough to be holes (not the whole garment) and irregular in shape.
    """
    garment_area = np.sum(garment_mask > 0)
    if garment_area == 0:
        return 0.0

    # Mask the garment pixels only
    garment_gray = cv2.bitwise_and(gray, gray, mask=garment_mask)

    # Compute median brightness of garment pixels
    garment_pixels = garment_gray[garment_mask > 0]
    median_brightness = float(np.median(garment_pixels))

    # Dark threshold: only flag pixels drastically darker than the garment median.
    # Multiplier lowered from 0.45 → 0.28 so that normal folds/shadows (which sit
    # at ~55-70% of the median) are NOT flagged.  True holes go near 0.
    dark_thresh = max(median_brightness * 0.28, 18)
    dark_map = np.zeros_like(gray, dtype=np.uint8)
    dark_map[(garment_gray < dark_thresh) & (garment_mask > 0)] = 255

    # Stronger cleanup — removes seams, buttons, small shadows
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    dark_map = cv2.morphologyEx(dark_map, cv2.MORPH_OPEN, kernel, iterations=3)

    # Analyze dark regions
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(dark_map, connectivity=8)
    if num_labels <= 1:
        return 0.0

    damage_count = 0
    for i in range(1, num_labels):
        area = stats[i, cv2.CC_STAT_AREA]
        # Minimum area raised to 200px; max stays at 40% of garment
        if area < 200 or area > garment_area * 0.4:
            continue

        component = (labels == i).astype(np.uint8) * 255
        contours, _ = cv2.findContours(component, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            continue
        cnt = contours[0]
        perimeter = cv2.arcLength(cnt, True)
        if perimeter == 0:
            continue
        circularity = 4 * np.pi * area / (perimeter ** 2)
        aspect = stats[i, cv2.CC_STAT_WIDTH] / max(stats[i, cv2.CC_STAT_HEIGHT], 1)
        elongation = max(aspect, 1.0 / aspect)

        # Tightened: BOTH low circularity AND high elongation must be true
        # (a fold is elongated but not that irregular; a tear is both)
        if circularity < 0.35 and elongation > 3.0:
            damage_count += 1

    dark_area = np.sum(dark_map > 0)
    area_ratio = dark_area / garment_area
    # Require at least 2 suspicious regions before giving a non-zero count score
    count_score = min(max(damage_count - 1, 0) / 3.0, 1.0)
    area_score = min(area_ratio / 0.12, 1.0)

    return max(count_score, area_score)


# ── signal 2: stains ─────────────────────────────────────────────────────────

def _detect_stains(img_bgr: np.ndarray, garment_mask: np.ndarray) -> float:
    """
    Stains appear as local color anomalies — patches whose hue/saturation
    differs significantly from the overall garment color.
    """
    garment_area = np.sum(garment_mask > 0)
    if garment_area == 0:
        return 0.0

    hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV).astype(np.float32)
    h_ch, s_ch, v_ch = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]

    # Compute garment medians
    med_s = float(np.median(s_ch[garment_mask > 0]))
    med_v = float(np.median(v_ch[garment_mask > 0]))

    # Saturation anomaly: patches with saturation >> median (coloured stains on plain fabric)
    # or value anomaly: unexpectedly dark patches (dark stains)
    sat_anomaly = np.zeros_like(garment_mask)
    val_anomaly = np.zeros_like(garment_mask)

    # Raised thresholds: colorful garments / prints were triggering sat_anomaly.
    # +70 saturation gap (was +40) and -80 value gap (was -60) to only catch
    # genuinely anomalous patches on otherwise uniform fabric.
    sat_threshold = med_s + 70
    val_threshold = med_v - 80

    sat_anomaly[(s_ch > sat_threshold) & (garment_mask > 0)] = 255
    val_anomaly[(v_ch < val_threshold) & (v_ch > 25) & (garment_mask > 0)] = 255

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    sat_anomaly = cv2.morphologyEx(sat_anomaly, cv2.MORPH_OPEN, kernel, iterations=2)
    val_anomaly = cv2.morphologyEx(val_anomaly, cv2.MORPH_OPEN, kernel, iterations=2)

    combined = cv2.bitwise_or(sat_anomaly, val_anomaly)
    anomaly_area = np.sum(combined > 0)
    ratio = anomaly_area / garment_area

    # Minimum stain footprint raised from 2% → 4% to ignore tiny patches
    if ratio < 0.04:
        return 0.0
    return min(ratio / 0.25, 1.0)


# ── signal 3: edge roughness ──────────────────────────────────────────────────

def _detect_edge_roughness(garment_mask: np.ndarray) -> float:
    """
    Fraying and tears create rough, jagged garment boundaries.
    Compare actual perimeter to convex-hull perimeter — large difference = rough edge.
    """
    contours, _ = cv2.findContours(garment_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return 0.0

    cnt = max(contours, key=cv2.contourArea)
    perimeter = cv2.arcLength(cnt, False)
    hull = cv2.convexHull(cnt)
    hull_perimeter = cv2.arcLength(hull, True)

    if hull_perimeter == 0:
        return 0.0

    # Roughness ratio: how much longer the actual edge is vs the convex hull.
    # Dresses, skirts, ruffles naturally have roughness 0.4–0.7 due to curved hems.
    # Baseline raised from 0.3 → 0.55 so only truly jagged/frayed edges score > 0.
    roughness = (perimeter - hull_perimeter) / hull_perimeter
    return min(max(roughness - 0.55, 0.0) / 0.6, 1.0)


# ── public API ────────────────────────────────────────────────────────────────

# Damage detection only applies to soft clothing — hard/rigid items have
# lens holes, buckles, clasps etc. that look like damage but aren't.
_CLOTHING_CATEGORIES = {'tops', 'bottoms', 'dresses', 'outerwear'}


def check_image_quality(image_path: str, product_name: str = "", category: str = "") -> Tuple[bool, str]:
    print(f"[damage] check_image_quality called — category='{category}', path={image_path}")
    if category.lower() not in _CLOTHING_CATEGORIES:
        print(f"[damage] skipping — '{category}' not in clothing categories")
        return True, "Vérification ignorée pour cette catégorie"

    is_damaged, confidence = detect_damage(image_path)

    if is_damaged:
        return False, (
            f"⚠️ Dommage détecté sur l'image du produit ({confidence*100:.1f}% de confiance). "
            f"Veuillez télécharger des images d'articles en bon état, sans déchirures, taches ou dommages."
        )

    return True, "Vérification de la qualité de l'image réussie"
