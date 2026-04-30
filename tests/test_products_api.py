# tests/test_products_api.py
import sys
import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient


def _make_app():
    """Import app with DB and service patches active."""
    for mod in list(sys.modules.keys()):
        if mod.startswith("backend.main") or mod.startswith("backend.routes.products"):
            del sys.modules[mod]
    with patch("backend.db.engine"), \
         patch("backend.routes.products.cagr"), \
         patch("backend.routes.products.tts"), \
         patch("backend.routes.products.similarity"):
        from backend.main import app
        return app


@pytest.fixture
def app():
    return _make_app()


@pytest.fixture
def client(app):
    return TestClient(app)


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_list_products_returns_list(app):
    from backend.db import get_db

    mock_db = MagicMock()
    mock_db.query.return_value.filter.return_value.offset.return_value.limit.return_value.all.return_value = []

    def override():
        yield mock_db

    app.dependency_overrides[get_db] = override
    try:
        r = TestClient(app).get("/api/products")
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 200
    assert r.json() == []


def test_list_categories_returns_list(app):
    from backend.db import get_db

    mock_db = MagicMock()
    mock_db.query.return_value.filter.return_value.group_by.return_value.all.return_value = []

    def override():
        yield mock_db

    app.dependency_overrides[get_db] = override
    try:
        r = TestClient(app).get("/api/products/categories")
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 200
    assert r.json() == []


def test_get_product_not_found(app):
    from backend.db import get_db

    mock_db = MagicMock()
    mock_db.get.return_value = None

    def override():
        yield mock_db

    app.dependency_overrides[get_db] = override
    try:
        r = TestClient(app).get("/api/products/00000000-0000-0000-0000-000000000001")
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 404
