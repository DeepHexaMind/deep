"""
One-time script: correct products whose stored category doesn't match their name.
Run from the project root:  python scripts/fix_categories.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.db import SessionLocal
from backend.models import Product
from backend.services.cagr import _infer_category

def main():
    session = SessionLocal()
    try:
        products = session.query(Product).all()
        fixed = 0
        for p in products:
            inferred = _infer_category(p.name or "", p.category or "")
            if inferred != p.category:
                print(f"  FIXING  '{p.name}': '{p.category}' -> '{inferred}'")
                p.category = inferred
                fixed += 1
            else:
                print(f"  ok      '{p.name}': '{p.category}'")
        if fixed:
            session.commit()
            print(f"\nFixed {fixed} product(s).")
        else:
            print("\nAll categories look correct.")
    finally:
        session.close()

if __name__ == "__main__":
    main()
