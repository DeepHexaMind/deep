# backend/services/morpho_model.py
"""
Body-type classifier + clothing fit recommender.

Architecture: RBF (Radial Basis Function) Network
-----------
Input  (5 features): [sh, wh, tl, sh_dev, hip_bias]
Hidden (5 RBF units): Gaussian basis function centred on each body type's
                       expected feature vector.
Output (5 classes)  : Softmax over the RBF activations.

This IS a neural network — specifically an RBF network, a classical single-
hidden-layer neural net where hidden units compute similarity to prototype
vectors (centres) rather than a dot product.  No training data required:
centres come from anthropometric literature.  You can fine-tune them later
using real user feedback.

The five body types:
  0 = hourglass         (shoulder ≈ hip, narrow waist)
  1 = pear              (hip > shoulder)
  2 = rectangle         (shoulder ≈ hip ≈ waist — athletic)
  3 = apple             (wide waist relative to hips)
  4 = inverted_triangle (shoulder >> hip)
"""

from __future__ import annotations

import math
import logging
from typing import Optional

import numpy as np

log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Body type metadata
# ---------------------------------------------------------------------------

BODY_TYPES: dict[str, dict] = {
    "hourglass": {
        "description": "Balanced shoulders and hips with a well-defined waist.",
        "fits": ["fitted", "wrap", "belted", "bodycon", "a-line"],
    },
    "pear": {
        "description": "Hips noticeably wider than shoulders with a defined waist.",
        "fits": ["a-line", "flared", "wide-leg", "empire", "peplum"],
    },
    "rectangle": {
        "description": "Similar shoulder, waist and hip measurements — athletic silhouette.",
        "fits": ["oversized", "ruffled", "layered", "peplum", "blouson"],
    },
    "apple": {
        "description": "Fuller midsection with narrower hips and shoulders.",
        "fits": ["flowy", "empire", "longline", "wrap", "a-line"],
    },
    "inverted_triangle": {
        "description": "Shoulders wider than hips with a straighter lower body.",
        "fits": ["wide-leg", "flared", "bootcut", "palazzo", "a-line"],
    },
}

CLASS_NAMES = ["hourglass", "pear", "rectangle", "apple", "inverted_triangle"]

# Category → preferred clothing attributes per body type
FIT_RULES: dict[str, dict[str, list[str]]] = {
    "tops": {
        "hourglass":          ["fitted", "wrap", "v-neck"],
        "pear":               ["off-shoulder", "boat-neck", "ruffled"],
        "rectangle":          ["oversized", "layered", "peplum"],
        "apple":              ["flowy", "empire", "ruched"],
        "inverted_triangle":  ["v-neck", "halter", "fitted"],
    },
    "bottoms": {
        "hourglass":          ["high-waist", "fitted", "pencil"],
        "pear":               ["a-line", "flared", "wide-leg"],
        "rectangle":          ["wide-leg", "cargo", "pleated"],
        "apple":              ["a-line", "straight", "wide-leg"],
        "inverted_triangle":  ["wide-leg", "flared", "bootcut"],
    },
    "dresses": {
        "hourglass":          ["wrap", "bodycon", "belted"],
        "pear":               ["a-line", "fit-and-flare", "empire"],
        "rectangle":          ["shift", "blouson", "layered"],
        "apple":              ["empire", "wrap", "flowy"],
        "inverted_triangle":  ["a-line", "fit-and-flare", "flared"],
    },
    "shoes": {
        "hourglass":          ["heels", "pumps", "ankle-strap"],
        "pear":               ["pointed-toe", "heels", "ankle-strap"],
        "rectangle":          ["platform", "chunky", "sneakers"],
        "apple":              ["wedge", "block-heel", "flat"],
        "inverted_triangle":  ["statement", "platform", "ankle-boots"],
    },
    "bags": {
        "hourglass":          ["structured", "clutch", "mini"],
        "pear":               ["tote", "bucket", "crossbody"],
        "rectangle":          ["oversized", "tote", "backpack"],
        "apple":              ["crossbody", "belt-bag", "tote"],
        "inverted_triangle":  ["tote", "hobo", "satchel"],
    },
}

# ---------------------------------------------------------------------------
# RBF Neural Network Classifier
# ---------------------------------------------------------------------------
#
# Features fed to the network:
#   f0 = shoulder_hip  (sw / hw)       — e.g. 0.7 … 1.4
#   f1 = waist_hip     (ww / hw)       — e.g. 0.6 … 1.1
#   f2 = torso_leg     (tl / ll)       — e.g. 0.3 … 0.7
#
# We expand to 5 engineered features before the RBF layer:
#   e0 = f0                            shoulder/hip ratio
#   e1 = f1                            waist/hip ratio
#   e2 = max(0, f0 - 1.0)             shoulder excess over hips
#   e3 = max(0, 1.0 - f0)             hip excess over shoulders
#   e4 = max(0, f1 - 0.80)            waist excess (apple detector)
#
# RBF centres (one per class) in this 5-D space:
#
#          e0     e1     e2     e3     e4
CENTRES = np.array([
    [1.00,  0.65,  0.00,  0.00,  0.00],  # hourglass
    [0.82,  0.72,  0.00,  0.18,  0.00],  # pear
    [1.00,  0.85,  0.00,  0.00,  0.05],  # rectangle
    [0.95,  0.95,  0.00,  0.05,  0.15],  # apple
    [1.25,  0.72,  0.25,  0.00,  0.00],  # inverted_triangle
], dtype=np.float32)

# Per-feature widths (σ²) — smaller = more selective
WIDTHS = np.array([
    [0.020, 0.012, 0.02, 0.02, 0.02],   # hourglass  — tight waist constraint
    [0.020, 0.025, 0.02, 0.02, 0.02],   # pear
    [0.018, 0.018, 0.02, 0.02, 0.02],   # rectangle
    [0.025, 0.020, 0.02, 0.02, 0.01],   # apple      — tight waist constraint
    [0.030, 0.025, 0.02, 0.02, 0.02],   # inv-triangle
], dtype=np.float32)


def _engineer(ratios: dict) -> np.ndarray:
    sh = float(ratios.get("shoulder_hip", 1.0))
    wh = float(ratios.get("waist_hip",    0.75))
    return np.array([
        sh,
        wh,
        max(0.0, sh - 1.0),
        max(0.0, 1.0 - sh),
        max(0.0, wh - 0.80),
    ], dtype=np.float32)


def _softmax(x: np.ndarray) -> np.ndarray:
    e = np.exp(x - x.max())
    return e / e.sum()


def _rbf_forward(feat: np.ndarray) -> np.ndarray:
    """RBF hidden layer → softmax output."""
    diff      = CENTRES - feat           # (5, 5)
    weighted  = (diff ** 2) / WIDTHS    # weighted squared distance
    distances = weighted.sum(axis=1)    # (5,)
    activations = np.exp(-distances)    # RBF activations
    return _softmax(activations)


# ---------------------------------------------------------------------------
# Public classification API
# ---------------------------------------------------------------------------

def classify_ratios(ratios: dict) -> tuple[str, float]:
    """
    Given ratios {shoulder_hip, waist_hip, torso_leg}
    return (body_type_name, confidence 0–1).
    """
    feat  = _engineer(ratios)
    proba = _rbf_forward(feat)
    idx   = int(np.argmax(proba))
    return CLASS_NAMES[idx], round(float(proba[idx]), 3)


def classify_from_quiz(shoulder: str, waist: str, hips: str) -> tuple[str, float]:
    """
    Fallback when no photo is available.
    shoulder / waist / hips → one of: 'narrow' | 'medium' | 'wide'
    """
    size_map = {"narrow": 0.78, "medium": 1.0, "wide": 1.22}
    sw = size_map.get(shoulder, 1.0)
    hw = size_map.get(hips,     1.0)
    ww = size_map.get(waist,    1.0)

    ratios = {
        "shoulder_hip": sw / hw,
        "waist_hip":    ww / hw,
        "torso_leg":    0.5,
    }
    return classify_ratios(ratios)


def get_body_type_info(body_type: str) -> dict:
    return BODY_TYPES.get(body_type, BODY_TYPES["rectangle"])


def score_product_for_body(product, body_type: str) -> float:
    """Score a Product ORM object against the recommended fits for a body type (0–1)."""
    cat       = (product.category or "").lower().strip()
    tags      = [t.lower().strip() for t in (product.tags or [])]
    rules     = FIT_RULES.get(cat, {})
    good_fits = [f.lower() for f in rules.get(body_type, [])]

    if not good_fits:
        return 0.3  # neutral when no rule exists

    matches = sum(1 for fit in good_fits if any(fit in t for t in tags))
    return round(min(1.0, 0.3 + 0.7 * matches / len(good_fits)), 3)


# ---------------------------------------------------------------------------
# Pack recommendation
# ---------------------------------------------------------------------------

PACK_TEMPLATE = ["tops", "bottoms", "shoes", "bags"]
TEMPLATE_BY_CATEGORY = {
    "dresses": ["dresses", "shoes", "bags"],
    "tops":    ["tops", "bottoms", "shoes", "bags"],
    "bottoms": ["tops", "bottoms", "shoes", "bags"],
    "shoes":   ["tops", "bottoms", "shoes", "bags"],
    "bags":    ["tops", "bottoms", "shoes", "bags"],
}


def recommend_morpho_pack(db, body_type: str, budget: Optional[float] = None):
    """
    Query published products, score each against body-type fit rules,
    pick the best item per slot.

    Returns: (items_list, total_price, recommended_fits)
    """
    from sqlalchemy import func
    from backend.models import Product

    info = get_body_type_info(body_type)

    results  = []
    total    = 0.0
    used_ids: set = set()

    for slot in PACK_TEMPLATE:
        slot_norm = slot.strip().lower()

        candidates = (
            db.query(Product)
            .filter(
                Product.status == "published",
                func.lower(Product.category) == slot_norm,
            )
            .all()
        )

        if not candidates:
            continue

        scored = []
        for p in candidates:
            if p.id in used_ids:
                continue
            if budget is not None and total + float(p.price or 0) > budget:
                continue
            scored.append((score_product_for_body(p, body_type), p))

        if not scored:
            continue

        scored.sort(key=lambda x: -x[0])
        best_score, best = scored[0]

        cat_rules = FIT_RULES.get(slot_norm, {})
        fit_match = ", ".join(cat_rules.get(body_type, ["general"]))

        results.append({
            "slot":      slot,
            "product":   best,
            "fit_match": fit_match,
            "score":     best_score,
        })
        used_ids.add(best.id)
        total += float(best.price or 0)

    return results, total, info["fits"]
