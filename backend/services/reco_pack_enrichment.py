"""
RecoPack enrichment — occasion / dress-code & colour palette.

These are lightweight substitutes for full multi-label classifiers and
learned colour rankers: they use token/phrase signals on catalogue text
plus k-means dominant colours on the hero image.  They plug into
``reco_pack_model`` so RecoPack can reason about *dress-code coherence*
and *palette harmony* at scale without manual tagging only.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

import numpy as np
from PIL import Image

from backend.models import Product

# Same static layout as ``backend.routes.products``
STATIC_DIR = os.getenv(
    "STATIC_DIR",
    str(Path(__file__).resolve().parent.parent.parent / "static"),
)

BUCKETS: tuple[str, ...] = (
    "sport",
    "beach",
    "casual",
    "smart-casual",
    "formal",
    "evening",
)

# Whole-tag matches (lowercase) that should outweigh generic words like "everyday"
# in descriptions when scoring dress-code.
EVENING_FORMAL_MERCH_TAGS: frozenset[str] = frozenset({
    "evening",
    "cocktail",
    "gala",
    "formal-night",
    "satin",
    "sequin",
    "black-tie",
    "formal",
    "tailored",
    "professional",
    "business",
    "office",
})

# Anchor formality on 0 = very relaxed … 1 = black-tie
FORMALITY_ANCHOR: dict[str, float] = {
    "sport": 0.08,
    "beach": 0.12,
    "casual": 0.28,
    "smart-casual": 0.52,
    "formal": 0.78,
    "evening": 0.94,
}

# (bucket, phrase or regex, weight).  Longer / more specific phrases first where order matters.
OCCASION_SIGNALS: tuple[tuple[str, str, float], ...] = (
    ("evening", r"\b(black[-\s]?tie|red[-\s]?carpet|gala|ballgown|ball gown)\b", 3.0),
    ("evening", r"\b(cocktail dress|evening gown|after[-\s]?five)\b", 2.5),
    ("evening", r"\b(evening wear|soirée|soiree|sequin|satin gown)\b", 2.2),
    ("evening", r"\b(evening|cocktail|gala)\b", 1.4),
    ("formal", r"\b(wedding guest|mother of the bride|ceremony)\b", 2.2),
    ("formal", r"\b(boardroom|nine[-\s]?to[-\s]?five|9[-\s]?to[-\s]?5)\b", 1.6),
    ("formal", r"\b(business suit|pantsuit|tailored suit|blazer suit)\b", 2.0),
    ("formal", r"\b(office wear|workwear|professional|business formal)\b", 1.6),
    ("formal", r"\b(formal|tailored|structured blazer|pencil skirt)\b", 1.2),
    ("smart-casual", r"\b(smart casual|business casual|chic casual|polished)\b", 2.0),
    ("smart-casual", r"\b(day[-\s]?to[-\s]?night|elevated basics|minimal chic)\b", 1.5),
    ("smart-casual", r"\b(elegant|chic|minimalist|refined)\b", 0.9),
    ("casual", r"\b(weekend|everyday|off[-\s]?duty|streetwear|lounge)\b", 1.2),
    ("casual", r"\b(casual|relaxed|comfy|denim|jeans|tee|t[-\s]?shirt)\b", 1.0),
    ("sport", r"\b(gym|workout|running|yoga|athleisure|training|hiit)\b", 1.8),
    ("sport", r"\b(sport|active|athletic|performance fabric|moisture wicking)\b", 1.2),
    ("beach", r"\b(resort wear|swim cover|cover[-\s]?up|poolside)\b", 2.0),
    ("beach", r"\b(beach|vacation|resort|swim|bikini|swimsuit)\b", 1.3),
)

_COMPILED: list[tuple[str, re.Pattern[str], float]] = [
    (bucket, re.compile(pat, re.I), w) for bucket, pat, w in OCCASION_SIGNALS
]

_PALETTE_CACHE: dict[str, list[tuple[int, int, int]]] = {}


def _static_path_from_url(url: str | None) -> Path | None:
    if not url or not isinstance(url, str):
        return None
    u = url.strip()
    if not u.startswith("/static/"):
        return None
    rel = u[len("/static/") :].lstrip("/")
    p = Path(STATIC_DIR) / rel
    return p if p.is_file() else None


def _gather_text(product: Product) -> str:
    parts: list[str] = []
    if product.name:
        parts.append(product.name)
    if product.description:
        parts.append(product.description)
    for t in product.tags or []:
        if isinstance(t, str) and not t.lower().startswith("color:"):
            parts.append(t.replace("_", " ").replace("-", " "))
    return " ".join(parts)


def _softmax(scores: dict[str, float], temperature: float = 1.15) -> dict[str, float]:
    if not scores:
        return {}
    keys = list(scores.keys())
    arr = np.array([max(0.0, scores[k]) for k in keys], dtype="float64")
    if arr.sum() < 1e-9:
        return {}
    arr = arr / temperature
    arr = arr - arr.max()
    ex = np.exp(arr)
    s = ex / (ex.sum() + 1e-9)
    return {k: float(s[i]) for i, k in enumerate(keys)}


@dataclass
class OccasionProfile:
    """Multi-label dress-code view of one product."""

    raw_scores: dict[str, float] = field(default_factory=dict)
    probs: dict[str, float] = field(default_factory=dict)
    primary: str | None = None
    formality: float | None = None
    top_labels: list[str] = field(default_factory=list)


def infer_occasion_profile(product: Product) -> OccasionProfile:
    text = _gather_text(product).lower()
    raw: dict[str, float] = {b: 0.0 for b in BUCKETS}
    for bucket, rx, w in _COMPILED:
        if rx.search(text):
            raw[bucket] = raw.get(bucket, 0.0) + w
    # Tag-only hints from legacy merchandising vocab (subset of OCCASION_TAGS in reco_pack_model)
    tag_blob = " ".join(
        (t or "").strip().lower()
        for t in (product.tags or [])
        if isinstance(t, str) and not t.startswith("color:")
    )
    for bucket, rx, w in _COMPILED:
        if rx.search(tag_blob):
            raw[bucket] = raw.get(bucket, 0.0) + w * 0.35

    # Trust explicit merchandising tags over casual marketing phrases ("everyday",
    # "all-day wear", …) so evening shoes + evening dresses stay compatible.
    merch_evening = sum(
        1
        for t in (product.tags or [])
        if isinstance(t, str)
        and not t.lower().startswith("color:")
        and t.strip().lower() in EVENING_FORMAL_MERCH_TAGS
    )
    if merch_evening:
        raw["evening"] = raw.get("evening", 0.0) + 3.2 * merch_evening
        raw["formal"] = raw.get("formal", 0.0) + 1.1 * merch_evening
        if raw.get("casual", 0) > 0 and raw.get("evening", 0) >= raw.get("casual", 0) * 0.55:
            raw["casual"] = raw.get("casual", 0) * 0.32

    probs = _softmax(raw)
    total_raw = sum(raw.values())
    primary: str | None = None
    if probs and total_raw > 1e-9:
        primary = max(probs, key=probs.get)

    formality: float | None = None
    if probs and total_raw > 1e-9:
        formality = float(
            sum(probs[b] * FORMALITY_ANCHOR[b] for b in BUCKETS if b in probs)
        )

    top_labels = (
        [b for b, p in sorted(probs.items(), key=lambda kv: -kv[1])[:3] if p >= 0.18]
        if probs and total_raw > 1e-9
        else []
    )

    return OccasionProfile(
        raw_scores=raw,
        probs=probs,
        primary=primary,
        formality=formality,
        top_labels=top_labels or ([primary] if primary else []),
    )


def occasion_vector_overlap(seed: OccasionProfile, item: OccasionProfile) -> float:
    """Symmetric overlap in 0..1 on softmax occasion vectors."""
    if not seed.probs or not item.probs:
        return 0.35
    acc = 0.0
    for b in BUCKETS:
        acc += min(seed.probs.get(b, 0.0), item.probs.get(b, 0.0))
    # acc in [0,1] already if distributions normalized — max sum min is ~1 for identical
    return float(np.clip(acc * 1.8, 0.0, 1.0))


def _kmeans_rgb(pixels: np.ndarray, k: int, seed: int = 0) -> np.ndarray:
    """pixels: (N,3) uint8 → (k,3) float centroids."""
    n = pixels.shape[0]
    if n == 0:
        return np.zeros((k, 3), dtype="float32")
    rng = np.random.default_rng(seed)
    k = min(k, n)
    idx = rng.choice(n, size=k, replace=False)
    centroids = pixels[idx].astype("float32")
    for _ in range(10):
        d2 = ((pixels.astype("float32")[:, None, :] - centroids[None, :, :]) ** 2).sum(axis=2)
        labels = d2.argmin(axis=1)
        new_c = []
        for j in range(k):
            mask = labels == j
            if mask.any():
                new_c.append(pixels[mask].mean(axis=0))
            else:
                new_c.append(centroids[j])
        new_c = np.array(new_c, dtype="float32")
        if np.allclose(new_c, centroids, atol=1e-2):
            break
        centroids = new_c
    return centroids


def extract_dominant_palette(product: Product, k: int = 4) -> list[tuple[int, int, int]]:
    """
    k-means on downsampled hero image.  Cached per product id.
    Returns up to ``k`` RGB tuples sorted by estimated mass (desc).
    """
    urls = product.image_urls or []
    if not urls:
        return []
    cache_key = f"{product.id}:{urls[0]}"
    if cache_key in _PALETTE_CACHE:
        return _PALETTE_CACHE[cache_key]

    path = _static_path_from_url(urls[0])
    if path is None:
        _PALETTE_CACHE[cache_key] = []
        return []

    try:
        img = Image.open(path).convert("RGB")
        img = img.resize((72, 72), Image.Resampling.LANCZOS)
        arr = np.asarray(img, dtype="uint8").reshape(-1, 3)
        step = max(1, len(arr) // 2500)
        sample = arr[::step]
        centroids = _kmeans_rgb(sample, k=min(k, len(sample)), seed=hash(cache_key) % (2**31))
        # mass = count nearest pixels
        d2 = ((sample.astype("float32")[:, None, :] - centroids[None, :, :]) ** 2).sum(axis=2)
        labels = d2.argmin(axis=1)
        masses = [(j, (labels == j).sum()) for j in range(len(centroids))]
        masses.sort(key=lambda t: -t[1])
        ordered = [tuple(int(round(x)) for x in centroids[j]) for j, _ in masses]
        out = ordered[:k]
    except OSError:
        out = []

    _PALETTE_CACHE[cache_key] = out
    return out


def _rgb_dist(a: Iterable[int], b: Iterable[int]) -> float:
    return float(np.sqrt(sum((int(x) - int(y)) ** 2 for x, y in zip(a, b))))


def _saturation(rgb: tuple[int, int, int]) -> float:
    r, g, b = [x / 255.0 for x in rgb]
    mx, mn = max(r, g, b), min(r, g, b)
    return (mx - mn) / (mx + 1e-6)


def palette_harmony_score(
    seed_palette: list[tuple[int, int, int]],
    item_palette: list[tuple[int, int, int]],
) -> float | None:
    """
    Mean min ΔRGB between seed swatches and item swatches, mapped to 0..1.
    Low saturation swatches are treated as near-neutrals (easier harmony).
    Returns None if either side is empty.
    """
    if not seed_palette or not item_palette:
        return None
    dists = []
    for s in seed_palette:
        dmin = min(_rgb_dist(s, i) for i in item_palette)
        sat = _saturation(s)
        # neutrals forgive larger distances
        adj = dmin / (1.0 + 2.2 * (1.0 - sat))
        dists.append(adj)
    mean_d = float(np.mean(dists))
    # map: 0 dist → 1.0 ; ~120+ → ~0.25
    score = 1.05 * np.exp(-mean_d / 72.0)
    return float(np.clip(score, 0.18, 1.0))


def blend_color_signals(tag_score: float, palette_score: float | None) -> float:
    if palette_score is None:
        return tag_score
    return float(np.clip(0.55 * tag_score + 0.45 * palette_score, 0.0, 1.0))
