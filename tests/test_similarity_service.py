# tests/test_similarity_service.py
import numpy as np
import faiss
import pytest
from unittest.mock import patch, MagicMock
import torch


def _make_test_image(tmp_path, name="img.jpg"):
    from PIL import Image
    img = Image.new("RGB", (224, 224), color=(100, 150, 200))
    path = str(tmp_path / name)
    img.save(path)
    return path


def test_embed_image_shape_and_normalized(tmp_path):
    path = _make_test_image(tmp_path)
    import backend.services.similarity as svc

    mock_encoder = MagicMock()
    mock_encoder.return_value = torch.zeros(1, 196, 512)

    with patch.object(svc, "_load_encoder"):
        svc._encoder = mock_encoder
        result = svc.embed_image(path)

    assert result.shape == (512,)
    assert result.dtype == np.float32
    norm = np.linalg.norm(result)
    assert norm < 1e-6  # zero vector stays zero (norm guard)


def test_add_embedding_returns_row_id(tmp_path):
    import backend.services.similarity as svc

    svc._index = faiss.IndexFlatIP(512)
    svc._index_path = str(tmp_path / "faiss.index")

    with patch.object(svc, "_save_index"):
        emb = np.random.rand(512).astype("float32")
        emb /= np.linalg.norm(emb)
        row_id = svc.add_embedding(emb)

    assert row_id == 0
    assert svc._index.ntotal == 1


def test_add_embedding_increments_row_id(tmp_path):
    import backend.services.similarity as svc

    svc._index = faiss.IndexFlatIP(512)

    with patch.object(svc, "_save_index"):
        emb1 = np.random.rand(512).astype("float32")
        emb2 = np.random.rand(512).astype("float32")
        id1 = svc.add_embedding(emb1)
        id2 = svc.add_embedding(emb2)

    assert id1 == 0
    assert id2 == 1


def test_query_similar_empty_index():
    import backend.services.similarity as svc

    svc._index = faiss.IndexFlatIP(512)
    emb = np.zeros(512, dtype="float32")
    result = svc.query_similar(emb, [0, 1, 2])
    assert result == []


def test_query_similar_filters_by_candidate_ids():
    import backend.services.similarity as svc

    index = faiss.IndexFlatIP(512)
    # Add 3 vectors
    for _ in range(3):
        v = np.random.rand(512).astype("float32")
        v /= np.linalg.norm(v)
        index.add(v.reshape(1, -1))
    svc._index = index

    # Only allow candidate id=1
    emb = np.random.rand(512).astype("float32")
    emb /= np.linalg.norm(emb)
    result = svc.query_similar(emb, [1], top_k=6)
    assert all(r == 1 for r in result)
    assert len(result) <= 1
