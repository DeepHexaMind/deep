# tests/test_db.py
import pytest
from backend.db import SessionLocal
from backend.models import Product


def _db_available() -> bool:
    try:
        db = SessionLocal()
        db.execute(__import__("sqlalchemy").text("SELECT 1"))
        db.close()
        return True
    except Exception:
        return False


@pytest.mark.skipif(not _db_available(), reason="PostgreSQL not reachable (start Docker Desktop + docker compose up db)")
def test_create_product():
    db = SessionLocal()
    try:
        p = Product(name="Test Shirt", price=29.99, category="tops", tags=["cotton"])
        db.add(p)
        db.flush()
        assert p.id is not None
        assert p.status == "draft"
        assert p.image_urls == [] or p.image_urls is None or isinstance(p.image_urls, list)
    finally:
        db.rollback()
        db.close()
