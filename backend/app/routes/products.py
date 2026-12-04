from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from app.auth import current_user
from app.firebase_client import get_db
from app.models import ProductIn

router = APIRouter(prefix="/products", tags=["products"], dependencies=[Depends(current_user)])


@router.get("")
def list_products():
    db = get_db()
    return [{"id": d.id, **d.to_dict()} for d in db.collection("products").stream()]


@router.get("/{barcode}")
def get_product(barcode: str):
    snap = get_db().collection("products").document(barcode).get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Product not found")
    return {"id": snap.id, **snap.to_dict()}


@router.post("", status_code=201)
def add_or_update_product(product: ProductIn):
    """Creates a product, or updates it if the barcode already exists."""
    data = product.model_dump(exclude={"barcode"})
    data["updated_at"] = datetime.now(timezone.utc)
    get_db().collection("products").document(product.barcode).set(data, merge=True)
    return {"id": product.barcode, **data}
