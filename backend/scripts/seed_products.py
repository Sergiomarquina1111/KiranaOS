"""
Loads sample products into Firestore so the app has something to scan.
Run once from the backend folder:  .venv\Scripts\python.exe scripts\seed_products.py
Replace the barcodes with the real ones from your shop's products.
"""
import pathlib
import sys
from datetime import datetime, timezone

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from app.firebase_client import get_db  # noqa: E402

SAMPLE_PRODUCTS = [
    {"barcode": "8901058000011", "name": "Tata Salt 1kg", "price": 28, "stock": 40, "reorder_level": 10},
    {"barcode": "8901030865278", "name": "Parle-G Biscuits", "price": 10, "stock": 3, "reorder_level": 12},
    {"barcode": "8901063010010", "name": "Amul Butter 100g", "price": 58, "stock": 0, "reorder_level": 5},
    {"barcode": "8901491101806", "name": "Maggi Noodles 70g", "price": 14, "stock": 60, "reorder_level": 20},
    {"barcode": "8901725181046", "name": "Surf Excel 500g", "price": 65, "stock": 8, "reorder_level": 6},
    {"barcode": "036000291452", "name": "Test Product", "price": 45, "stock": 20, "reorder_level": 5},
    {"barcode": "0036000291452", "name": "Test Product", "price": 45, "stock": 20, "reorder_level": 5},
    {"barcode": "2124512405400", "name": "Test Product 2", "price": 30, "stock": 10, "reorder_level": 3}
]

if __name__ == "__main__":
    db = get_db()
    now = datetime.now(timezone.utc)
    for p in SAMPLE_PRODUCTS:
        barcode = p.pop("barcode")
        db.collection("products").document(barcode).set({**p, "unit": "pc", "updated_at": now}, merge=True)
        print(f"Saved {p['name']}")
    print("Done. Check the Firestore Data tab in the Firebase console.")
