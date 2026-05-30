"""
Product compatibility graph.

A lightweight stand-in for a Graph Neural Network at the scale of a
typical catalogue.  Each product is a node and edges are weighted by:

    edge_weight = α · visual_sim(ViT/FAISS)  +  β · tag_overlap(Jaccard)

The graph is used by the RecoPack engine to:

* Re-rank candidates so we don't pick two near-duplicate items in
  the same look (diversity guarantee).
* Surface "frequently styled together" suggestions on product pages.

The graph is computed lazily, cached in-memory, and re-built when the
number of published products changes.
"""

from __future__ import annotations

from dataclasses import dataclass
from threading import Lock

import numpy as np
from sqlalchemy.orm import Session

from backend.models import Product
from backend.services import similarity


ALPHA_VISUAL = 0.7
BETA_TAGS    = 0.3
TOP_K        = 8


@dataclass
class _Graph:
    ids: list[str]
    id_to_idx: dict[str, int]
    weights: np.ndarray              # (N, N) compatibility scores in [0,1]
    embeddings: np.ndarray            # (N, D) ViT vectors


_LOCK = Lock()
_GRAPH: _Graph | None = None
_LAST_SIZE: int = -1


def _tag_jaccard(a: list[str] | None, b: list[str] | None) -> float:
    sa = {t.strip().lower() for t in (a or []) if t and t.strip()}
    sb = {t.strip().lower() for t in (b or []) if t and t.strip()}
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def _row(emb_id: int | None) -> np.ndarray | None:
    if emb_id is None:
        return None
    similarity._load_index()
    idx = similarity._index
    if idx is None or emb_id < 0 or emb_id >= idx.ntotal:
        return None
    v = np.array(idx.reconstruct(int(emb_id)), dtype="float32")
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-8 else v


def _build(db: Session) -> _Graph | None:
    products = (
        db.query(Product)
        .filter(Product.status == "published", Product.embedding_id.isnot(None))
        .all()
    )
    if not products:
        return None

    ids: list[str] = []
    embeddings: list[np.ndarray] = []
    tag_lists: list[list[str]] = []

    for p in products:
        vec = _row(p.embedding_id)
        if vec is None:
            continue
        ids.append(p.id)
        embeddings.append(vec)
        tag_lists.append(p.tags or [])

    if not ids:
        return None

    E = np.vstack(embeddings).astype("float32")
    visual = E @ E.T                         # cosine similarity
    visual = (visual + 1.0) / 2.0            # map to [0,1]

    N = len(ids)
    tag = np.zeros((N, N), dtype="float32")
    for i in range(N):
        for j in range(i + 1, N):
            t = _tag_jaccard(tag_lists[i], tag_lists[j])
            tag[i, j] = tag[j, i] = t

    weights = ALPHA_VISUAL * visual + BETA_TAGS * tag
    np.fill_diagonal(weights, 0.0)

    return _Graph(
        ids=ids,
        id_to_idx={pid: i for i, pid in enumerate(ids)},
        weights=weights,
        embeddings=E,
    )


def _need_rebuild(db: Session) -> bool:
    global _LAST_SIZE
    cnt = (
        db.query(Product)
        .filter(Product.status == "published", Product.embedding_id.isnot(None))
        .count()
    )
    return cnt != _LAST_SIZE


def get_graph(db: Session) -> _Graph | None:
    global _GRAPH, _LAST_SIZE
    with _LOCK:
        if _GRAPH is None or _need_rebuild(db):
            _GRAPH = _build(db)
            _LAST_SIZE = 0 if _GRAPH is None else len(_GRAPH.ids)
        return _GRAPH


def most_compatible(db: Session, product_id: str, top_k: int = TOP_K) -> list[tuple[str, float]]:
    """
    Return the `top_k` products most compatible with `product_id`,
    sorted by descending compatibility weight.
    """
    g = get_graph(db)
    if g is None or product_id not in g.id_to_idx:
        return []
    idx = g.id_to_idx[product_id]
    row = g.weights[idx]
    order = np.argsort(-row)
    out: list[tuple[str, float]] = []
    for j in order:
        if j == idx:
            continue
        out.append((g.ids[j], float(row[j])))
        if len(out) >= top_k:
            break
    return out


def diversity_penalty(db: Session, candidate_id: str, picked_ids: list[str]) -> float:
    """
    Returns a 0..1 penalty: how redundant `candidate_id` is given the
    products already in the pack.  1 = perfect duplicate, 0 = unique.
    The RecoPack engine subtracts this from the candidate score so we
    never pick two near-identical items.
    """
    if not picked_ids:
        return 0.0
    g = get_graph(db)
    if g is None or candidate_id not in g.id_to_idx:
        return 0.0
    ci = g.id_to_idx[candidate_id]
    sims = [g.weights[ci, g.id_to_idx[p]] for p in picked_ids if p in g.id_to_idx]
    if not sims:
        return 0.0
    return float(max(sims))
