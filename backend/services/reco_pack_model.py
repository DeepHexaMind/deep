"""
RecoPack multi-criteria scoring engine.

Combines several deep-learning + heuristic signals into one ranking
score per candidate product:

    score = w1 · style_sim         (ViT user embedding · item embedding)
          + w2 · visual_coherence  (FAISS seed embedding · item embedding)
          + w3 · pack_compat       (tag overlap with already-picked items)
          + w4 · morpho_fit        (RBF body-type FIT_RULES match)
          + w5 · color_harmony     (color:* tags + hero-image palette match)

Dress-code / occasion uses ``reco_pack_enrichment`` multi-label signals
(name, description, tags, regex families) blended with the legacy
occasion ladder for filtering and weighting.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import numpy as np
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.models import Product
from backend.services import similarity
from backend.services import morpho_model
from backend.services import compat_graph
from backend.services.reco_pack_enrichment import (
    FORMALITY_ANCHOR,
    OccasionProfile,
    blend_color_signals,
    extract_dominant_palette,
    infer_occasion_profile,
    occasion_vector_overlap,
    palette_harmony_score,
)
# ---------------------------------------------------------------------------
# Templates & event weighting
# ---------------------------------------------------------------------------

DEFAULT_TEMPLATE = ["tops", "bottoms", "shoes", "bags"]
EVENT_WEIGHTS = {"view": 1.0, "cart": 2.0, "purchase": 3.0, "like": 1.5}

TEMPLATE_BY_CATEGORY = {
    "dresses":   ["dresses", "shoes", "bags", "jewelry"],
    "tops":      ["tops", "bottoms", "shoes", "bags"],
    "bottoms":   ["tops", "bottoms", "shoes", "bags"],
    "shoes":     ["tops", "bottoms", "shoes", "bags"],
    "bags":      ["tops", "bottoms", "shoes", "bags"],
    "jewelry":   ["tops", "bottoms", "shoes", "bags", "jewelry"],
    "outerwear": ["outerwear", "tops", "bottoms", "shoes", "bags"],
}

# When the hero product is footwear but clearly dressy, prefer the same silhouette
# story as a dress seed (gown + bag + jewel) instead of tops/bottoms many catalogues
# do not stock for “evening”.
SHOE_DRESSY_PRIMARIES = frozenset({"evening", "formal", "smart-casual"})


def _resolve_pack_slots(
    template: list[str] | None,
    seed_product: Product | None,
    seed_category: str,
    seed_profile: OccasionProfile,
) -> list[str]:
    if template:
        return list(template)
    if not seed_product:
        return list(DEFAULT_TEMPLATE)
    if seed_category == "shoes" and (seed_profile.primary in SHOE_DRESSY_PRIMARIES):
        return ["dresses", "bags", "jewelry"]
    return list(TEMPLATE_BY_CATEGORY.get(seed_category, DEFAULT_TEMPLATE))

# ---------------------------------------------------------------------------
# Occasion / formality detection
# ---------------------------------------------------------------------------
#
# We infer formality from the product tags. Each tag is mapped to an
# "occasion bucket"; a product's bucket = the strongest tag it owns.
#
# Two products are *compatible* if their buckets are equal OR adjacent
# in the formality ladder.

OCCASION_TAGS: dict[str, set[str]] = {
    "evening":      {"evening", "cocktail", "gala", "formal-night", "satin",
                     "sequin", "black-tie"},
    "formal":       {"formal", "business", "office", "professional",
                     "tailored", "suit", "blazer"},
    "smart-casual": {"smart", "smart-casual", "elegant", "chic",
                     "minimalist", "polished"},
    "casual":       {"casual", "everyday", "weekend", "relaxed",
                     "comfy", "denim", "jeans", "knit"},
    "sport":        {"sport", "active", "athletic", "gym", "running",
                     "workout", "yoga"},
    "beach":        {"beach", "resort", "summer", "vacation", "swim"},
}

# Ladder index used to compute occasion distance
OCCASION_LADDER = ["sport", "casual", "smart-casual", "formal", "evening"]


def _infer_occasion_from_tags_only(tags: list[str] | None) -> str | None:
    """Legacy tag-bucket vote — used only as a fallback when text is empty."""
    if not tags:
        return None
    norm = {t.strip().lower() for t in tags if t}
    counts = {bucket: len(norm & vocab) for bucket, vocab in OCCASION_TAGS.items()}
    best = max(counts.items(), key=lambda kv: kv[1])
    if best[1] == 0:
        return None
    return best[0]


def _finalize_occasion_profile(product: Product, prof: OccasionProfile) -> OccasionProfile:
    """If text signals are silent, fall back to legacy tag-bucket primary."""
    if prof.primary is not None:
        return prof
    fb = _infer_occasion_from_tags_only(product.tags or [])
    if not fb:
        return prof
    fa = FORMALITY_ANCHOR.get(fb)
    return OccasionProfile(
        raw_scores=dict(prof.raw_scores),
        probs={fb: 1.0},
        primary=fb,
        formality=float(fa) if fa is not None else None,
        top_labels=[fb],
    )


def _hard_occasion_clash(seed: OccasionProfile, item: OccasionProfile) -> bool:
    if not seed.probs or not item.probs:
        return False
    risky = [
        ("evening", "sport"),
        ("evening", "beach"),
        ("formal", "sport"),
        ("sport", "evening"),
        ("beach", "evening"),
        ("sport", "formal"),
    ]
    for a, b in risky:
        if seed.probs.get(a, 0) > 0.28 and item.probs.get(b, 0) > 0.26:
            return True
        if seed.probs.get(b, 0) > 0.28 and item.probs.get(a, 0) > 0.26:
            return True
    return False


def _occasion_compatibility_blended(seed: OccasionProfile, item: OccasionProfile) -> float:
    """
    Combines ladder compatibility on primaries with soft vector overlap
    on the multi-label occasion distribution.
    """
    if _hard_occasion_clash(seed, item):
        return 0.0
    base = _occasion_compatibility(seed.primary, item.primary)
    overlap = occasion_vector_overlap(seed, item)
    if seed.primary is None and item.primary is None:
        return float(np.clip(0.48 + 0.44 * overlap, 0.0, 1.0))
    if base <= OCCASION_DISQUALIFY_THRESHOLD:
        return base
    blended = base * (0.58 + 0.42 * overlap)
    return float(np.clip(blended, 0.0, 1.0))


def _occasion_compatibility(seed_occ: str | None, item_occ: str | None) -> float:
    """
    Returns:
        1.0  exact match (or any side unknown — give benefit of the doubt)
        0.6  one step apart on the ladder
        0.0  two+ steps apart or a hard-mismatch (sport vs evening etc.)
    """
    if seed_occ is None or item_occ is None:
        return 0.7  # unknown → mildly compatible, never disqualifying
    if seed_occ == item_occ:
        return 1.0
    # Hard mismatch: beach <-> evening or formal
    if {seed_occ, item_occ} in ({"beach", "evening"}, {"beach", "formal"},
                                {"sport", "evening"}, {"sport", "formal"}):
        return 0.0
    if seed_occ in OCCASION_LADDER and item_occ in OCCASION_LADDER:
        d = abs(OCCASION_LADDER.index(seed_occ) - OCCASION_LADDER.index(item_occ))
        if d >= 4:
            return 0.0
        raw = max(0.0, 1.0 - d * 0.4)
        # Gown + heels often carry "everyday comfort" copy → casual nudges while tags
        # say evening; allow that pair without opening sport ↔ evening.
        if d == 3 and {seed_occ, item_occ} == {"evening", "casual"}:
            return 0.32
        return raw
    return 0.4


# ---------------------------------------------------------------------------
# Color harmony
# ---------------------------------------------------------------------------

NEUTRALS = {"black", "white", "ivory", "cream", "beige", "tan", "grey",
            "gray", "charcoal", "navy", "stone", "nude"}

# Simple complementary buckets — works well for the common cases
COMPATIBLE_COLOR_PAIRS = {
    frozenset({"black", "gold"}), frozenset({"black", "silver"}),
    frozenset({"black", "white"}), frozenset({"black", "red"}),
    frozenset({"white", "blue"}), frozenset({"white", "denim"}),
    frozenset({"beige", "brown"}), frozenset({"beige", "white"}),
    frozenset({"beige", "olive"}), frozenset({"navy", "white"}),
    frozenset({"navy", "beige"}), frozenset({"camel", "white"}),
    frozenset({"camel", "black"}), frozenset({"olive", "cream"}),
}


def _extract_colors(tags: list[str] | None) -> set[str]:
    if not tags:
        return set()
    return {
        t.split(":", 1)[1].strip().lower()
        for t in tags
        if isinstance(t, str) and t.lower().startswith("color:")
    }


def _color_harmony(seed_tags, item_tags) -> float:
    a, b = _extract_colors(seed_tags), _extract_colors(item_tags)
    if not a or not b:
        return 0.5  # neutral when unknown
    if a & b:
        return 1.0   # share at least one color → monochrome look
    # Any color paired with a neutral → safe
    if (a & NEUTRALS) or (b & NEUTRALS):
        return 0.75
    # Known complementary combinations
    for ca in a:
        for cb in b:
            if frozenset({ca, cb}) in COMPATIBLE_COLOR_PAIRS:
                return 0.9
    return 0.3


# ---------------------------------------------------------------------------
# Embedding helpers (ViT 512-D via FAISS)
# ---------------------------------------------------------------------------

@dataclass
class ScoredProduct:
    product: Product
    score: float
    reason: str
    reason_tags: list[str]   # short structured badges for the UI


def _safe_norm(v: np.ndarray) -> np.ndarray:
    norm = float(np.linalg.norm(v))
    if norm <= 1e-8:
        return v
    return v / norm


def _embedding_from_row_id(row_id: int) -> np.ndarray | None:
    similarity._load_index()
    idx = similarity._index
    if idx is None or row_id < 0 or row_id >= idx.ntotal:
        return None
    vec = np.array(idx.reconstruct(int(row_id)), dtype="float32")
    return _safe_norm(vec)


def _product_vector(product: Product) -> np.ndarray | None:
    if product.embedding_id is None:
        return None
    return _embedding_from_row_id(product.embedding_id)


def build_user_style_vector(db: Session, events: list[dict]) -> np.ndarray | None:
    """Weighted average of viewed/carted product ViT embeddings."""
    if not events:
        return None

    weighted: list[tuple[np.ndarray, float]] = []
    for ev in events:
        pid = ev.get("product_id")
        if not pid:
            continue
        product = db.get(Product, pid)
        if not product:
            continue
        vec = _product_vector(product)
        if vec is None:
            continue
        w = EVENT_WEIGHTS.get(str(ev.get("event_type", "view")).lower(), 1.0)
        weighted.append((vec, float(w)))

    if not weighted:
        return None

    acc = np.zeros_like(weighted[0][0], dtype="float32")
    total = 0.0
    for vec, weight in weighted:
        acc += vec * weight
        total += weight
    if total <= 1e-8:
        return None
    return _safe_norm(acc / total)


# ---------------------------------------------------------------------------
# Tag overlap (Jaccard, color-aware)
# ---------------------------------------------------------------------------

def _tag_overlap(a: Iterable[str], b: Iterable[str]) -> float:
    sa = {
        x.strip().lower() for x in a
        if x and x.strip() and not x.strip().lower().startswith("color:")
    }
    sb = {
        x.strip().lower() for x in b
        if x and x.strip() and not x.strip().lower().startswith("color:")
    }
    if not sa or not sb:
        return 0.0
    return len(sa.intersection(sb)) / len(sa.union(sb))


# ---------------------------------------------------------------------------
# Score weights — easy to tune in one place
# ---------------------------------------------------------------------------

W_STYLE      = 0.35   # user history (ViT cosine)
W_COHERENCE  = 0.25   # FAISS seed→item
W_PACK_COMPAT = 0.15  # internal pack consistency
W_MORPHO     = 0.15   # RBF body type fit
W_COLOR      = 0.10   # color harmony

OCCASION_DISQUALIFY_THRESHOLD = 0.25


# ---------------------------------------------------------------------------
# Per-candidate scoring
# ---------------------------------------------------------------------------

def _score_candidate(
    candidate: Product,
    *,
    user_vec: np.ndarray | None,
    seed_vec: np.ndarray | None,
    seed_product: Product | None,
    seed_profile: OccasionProfile,
    seed_palette: list[tuple[int, int, int]],
    item_profile: OccasionProfile,
    item_palette: list[tuple[int, int, int]],
    selected: list[Product],
    body_type: str | None,
) -> ScoredProduct | None:

    # Need a visual embedding to do anything meaningful
    item_vec = _product_vector(candidate)
    if item_vec is None:
        return None

    # 0) Disqualify on occasion mismatch (multi-label + ladder blend)
    occ_score = _occasion_compatibility_blended(seed_profile, item_profile)
    if occ_score < OCCASION_DISQUALIFY_THRESHOLD:
        return None

    breakdown: dict[str, float] = {}
    tags: list[str] = []

    # 1) Style similarity from the user's navigation history
    if user_vec is not None:
        style_sim = float(np.clip(np.dot(user_vec, item_vec), -1.0, 1.0))
        style_sim = (style_sim + 1.0) / 2.0   # map [-1,1] → [0,1]
        breakdown["style"] = style_sim
        if style_sim > 0.65:
            tags.append("matches your style")

    # 2) Visual coherence with the seed product
    if seed_vec is not None:
        coh = float(np.clip(np.dot(seed_vec, item_vec), -1.0, 1.0))
        coh = (coh + 1.0) / 2.0
        breakdown["coherence"] = coh
        if coh > 0.7:
            tags.append("visually coherent")

    # 3) Internal pack compatibility (tag overlap with picks so far)
    if selected:
        compat = float(np.mean([
            _tag_overlap(s.tags or [], candidate.tags or [])
            for s in selected
        ]))
        breakdown["pack"] = compat
        if compat > 0.2:
            tags.append("fits the look")

    # 4) Morpho fit — only if user took the quiz / photo
    if body_type:
        morpho_fit = float(morpho_model.score_product_for_body(candidate, body_type))
        breakdown["morpho"] = morpho_fit
        if morpho_fit > 0.65:
            tags.append(f"flatters {body_type}")

    # 5) Color harmony — merchandising tags + image palette
    if seed_product is not None:
        tag_ch = _color_harmony(seed_product.tags or [], candidate.tags or [])
        pal_score = (
            palette_harmony_score(seed_palette, item_palette)
            if seed_palette and item_palette
            else None
        )
        ch = blend_color_signals(tag_ch, pal_score)
        breakdown["color"] = ch
        if pal_score is not None and pal_score >= 0.72:
            tags.append("palette harmony")
        elif ch >= 0.88:
            tags.append("color harmony")

    # 6) Dress-code overlap (multi-label)
    if seed_profile.top_labels and item_profile.top_labels:
        if set(seed_profile.top_labels) & set(item_profile.top_labels):
            tags.append("dress-code match")

    breakdown["occasion"] = occ_score
    if occ_score >= 0.92 and seed_profile.primary:
        tags.append(f"{seed_profile.primary} ready")

    # Weighted sum (skips missing components gracefully)
    score = (
        W_STYLE       * breakdown.get("style",     0.0)
      + W_COHERENCE   * breakdown.get("coherence", 0.0)
      + W_PACK_COMPAT * breakdown.get("pack",      0.0)
      + W_MORPHO      * breakdown.get("morpho",    0.0)
      + W_COLOR       * breakdown.get("color",     0.0)
    ) * occ_score   # occasion downweights the whole thing if mid-compat

    if not tags:
        tags = ["category match"]
    reason = " · ".join(tags)
    return ScoredProduct(
        product=candidate,
        score=float(score),
        reason=reason,
        reason_tags=tags,
    )


# ---------------------------------------------------------------------------
# Pack construction
# ---------------------------------------------------------------------------

def recommend_pack(
    db: Session,
    user_vec: np.ndarray | None,
    template: list[str] | None = None,
    seed_product_id: str | None = None,
    budget: float | None = None,
    body_type: str | None = None,
) -> dict:

    seed_product = db.get(Product, seed_product_id) if seed_product_id else None
    seed_category = (seed_product.category or "").strip().lower() if seed_product else ""

    seed_vec = _product_vector(seed_product) if seed_product is not None else None

    profile_cache: dict[str, OccasionProfile] = {}
    palette_cache: dict[str, list[tuple[int, int, int]]] = {}

    def occ_of(p: Product) -> OccasionProfile:
        if p.id not in profile_cache:
            profile_cache[p.id] = _finalize_occasion_profile(
                p, infer_occasion_profile(p)
            )
        return profile_cache[p.id]

    def pal_of(p: Product) -> list[tuple[int, int, int]]:
        if p.id not in palette_cache:
            palette_cache[p.id] = extract_dominant_palette(p)
        return palette_cache[p.id]

    seed_profile = occ_of(seed_product) if seed_product else OccasionProfile()
    seed_palette = pal_of(seed_product) if seed_product else []
    seed_occasion = seed_profile.primary
    seed_formality = seed_profile.formality
    seed_occasion_labels = list(seed_profile.top_labels)

    slots = _resolve_pack_slots(template, seed_product, seed_category, seed_profile)

    # Slots already satisfied by the seed product itself — never count as missing.
    seed_satisfied: set[str] = {seed_category} if seed_category else set()

    used_ids: set[str] = set()
    selected: list[Product] = []
    picks: list[dict] = []
    total_price = 0.0

    for slot in slots:
        slot_norm = str(slot).strip().lower()

        # The seed product already occupies its own category slot — skip it
        # so we never recommend a second dress/top/etc. alongside the one
        # the user is currently viewing.
        if seed_product is not None and slot_norm == seed_category:
            continue

        candidates = (
            db.query(Product)
            .filter(
                Product.status == "published",
                func.lower(Product.category) == slot_norm,
            )
            .all()
        )

        def _score_batch() -> list[ScoredProduct]:
            out: list[ScoredProduct] = []
            for c in candidates:
                if c.id in used_ids:
                    continue
                if seed_product is not None and c.id == seed_product.id:
                    continue
                if budget is not None and total_price + float(c.price) > budget:
                    continue
                ip = occ_of(c)
                ipl = pal_of(c)
                s = _score_candidate(
                    c,
                    user_vec=user_vec,
                    seed_vec=seed_vec,
                    seed_product=seed_product,
                    seed_profile=seed_profile,
                    seed_palette=seed_palette,
                    item_profile=ip,
                    item_palette=ipl,
                    selected=selected,
                    body_type=body_type,
                )
                if s is None:
                    continue
                if selected:
                    pen = compat_graph.diversity_penalty(
                        db, s.product.id, [p.id for p in selected]
                    )
                    if pen > 0.85:
                        s.score -= 0.5 * pen
                out.append(s)
            return out

        # Strict occasion filter — never relax it.
        # If no candidate survives (catalogue too small or wrong occasion),
        # the slot is simply omitted from the pack with a missing_slots note.
        scored: list[ScoredProduct] = _score_batch()

        if not scored:
            continue
        best = max(scored, key=lambda x: x.score)
        used_ids.add(best.product.id)
        selected.append(best.product)
        price = float(best.product.price)
        total_price += price
        picks.append({
            "slot":        slot,
            "score":       round(best.score, 4),
            "reason":      best.reason,
            "reason_tags": best.reason_tags,
            "product":     best.product,
        })

    filled_slots = {p["slot"] for p in picks}
    # A slot is only "missing" if it wasn't filled AND is not satisfied by the seed itself.
    missing_slots = [
        s for s in slots
        if s not in filled_slots and s not in seed_satisfied
    ]

    return {
        "template":         slots,
        "total_price":      round(total_price, 2),
        "items":            picks,
        "has_style_signal": user_vec is not None,
        "seed_occasion":    seed_occasion,
        "seed_occasion_labels": seed_occasion_labels,
        "seed_formality":   seed_formality,
        "body_type":        body_type,
        "missing_slots":    missing_slots,
    }
