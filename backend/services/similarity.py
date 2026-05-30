# backend/services/similarity.py
import os
import numpy as np
import torch
import torchvision.transforms as T
import faiss
from pathlib import Path
from PIL import Image
from backend.services.cagr_model import VisualEncoder

_DEVICE = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
_DIM = 512

_encoder: VisualEncoder | None = None
_index: faiss.IndexFlatIP | None = None
_index_path: str | None = None

_TRANSFORM = T.Compose([
    T.Resize((224, 224)),
    T.ToTensor(),
    T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
])


def _get_index_path() -> str:
    static_dir = os.getenv("STATIC_DIR", "./static")
    return str(Path(static_dir) / "faiss.index")


def _load_encoder():
    global _encoder
    if _encoder is None:
        _encoder = VisualEncoder().to(_DEVICE)
        _encoder.eval()


def _load_index():
    global _index
    if _index is not None:
        return
    path = _get_index_path()
    if Path(path).exists():
        _index = faiss.read_index(path)
    else:
        _index = faiss.IndexFlatIP(_DIM)


def _save_index():
    path = _get_index_path()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    faiss.write_index(_index, path)


def embed_image(image_path: str) -> np.ndarray:
    """Return normalized L2 embedding of shape (512,) for the given image."""
    _load_encoder()
    img = Image.open(image_path).convert("RGB")
    img_t = _TRANSFORM(img).unsqueeze(0).to(_DEVICE)
    with torch.no_grad():
        feats = _encoder(img_t)       # (1, 196, 512)
        emb = feats.mean(dim=1)[0]    # (512,)
    emb_np = emb.cpu().numpy().astype("float32")
    norm = np.linalg.norm(emb_np)
    if norm > 1e-8:
        emb_np /= norm
    return emb_np


def add_embedding(emb: np.ndarray) -> int:
    """Add embedding to FAISS index, save index, return the row id (index position)."""
    _load_index()
    row_id = _index.ntotal
    _index.add(emb.reshape(1, -1))
    _save_index()
    return row_id


def query_similar(emb: np.ndarray, candidate_ids: list[int], top_k: int = 6) -> list[int]:
    """
    Query FAISS for top_k matches among candidate_ids.
    Returns list of row ids ordered by cosine similarity (highest first).
    Searches ALL index rows so no same-category candidate is ever skipped.
    """
    _load_index()
    if _index.ntotal == 0 or not candidate_ids:
        return []
    candidate_set = set(candidate_ids)
    # Search the entire index so no candidate is missed due to a capped k
    k = _index.ntotal
    scores, indices = _index.search(emb.reshape(1, -1), k)
    result = [
        int(i)
        for score, i in zip(scores[0], indices[0])
        if int(i) in candidate_set
    ]
    return result[:top_k]
