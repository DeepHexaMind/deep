# tests/test_db.py
from backend.db import SessionLocal
from backend.models import Product

def test_create_product():
    db = SessionLocal()
    p = Product(name="Test Shirt", price=29.99, category="tops", tags=["cotton"])
    db.add(p)
    db.commit()
    db.refresh(p)
    assert p.id is not None
    assert p.status == "draft"
    db.delete(p)
    db.commit()
    db.close()
