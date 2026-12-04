from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from firebase_admin import firestore
from google.cloud import firestore as gcf

from app.auth import current_user
from app.firebase_client import get_db
from app.models import SaleIn

router = APIRouter(prefix="/sales", tags=["sales"], dependencies=[Depends(current_user)])


@firestore.transactional
def _record_sale(transaction, db, sale: SaleIn):
    """
    Runs as one all-or-nothing transaction: reduce stock, save the sale,
    and (for udhaar) add to the customer's balance. Firestore requires
    every read to happen before any write, so the reads come first.
    """
    now = datetime.now(timezone.utc)

    product_ref = db.collection("products").document(sale.barcode)
    product_snap = product_ref.get(transaction=transaction)
    if not product_snap.exists:
        raise HTTPException(status_code=404, detail="Product not found. Add it in Inventory first.")
    product = product_snap.to_dict()

    if product["stock"] < sale.qty:
        raise HTTPException(status_code=409, detail=f"Only {product['stock']} left in stock")

    total = round(product["price"] * sale.qty, 2)

    customer_ref = None
    new_balance = None
    if sale.payment == "udhaar":
        if not sale.customer_id:
            raise HTTPException(status_code=400, detail="Choose a customer for udhaar sales")
        customer_ref = db.collection("udhaar").document(sale.customer_id)
        customer_snap = customer_ref.get(transaction=transaction)
        if not customer_snap.exists:
            raise HTTPException(status_code=404, detail="Customer not found")
        new_balance = round(customer_snap.to_dict().get("balance", 0) + total, 2)

    # Writes start here, after all reads.
    new_stock = product["stock"] - sale.qty
    transaction.update(product_ref, {"stock": new_stock, "updated_at": now})

    sale_ref = db.collection("sales").document()
    transaction.set(sale_ref, {
        "barcode": sale.barcode,
        "product_name": product["name"],
        "qty": sale.qty,
        "unit_price": product["price"],
        "total": total,
        "payment": sale.payment,
        "customer_id": sale.customer_id,
        "created_at": now,
    })

    if customer_ref is not None:
        transaction.update(customer_ref, {"balance": new_balance, "updated_at": now})

    return {
        "sale_id": sale_ref.id,
        "product": product["name"],
        "qty": sale.qty,
        "total": total,
        "stock_left": new_stock,
    }


@router.post("/scan")
def record_scanned_sale(sale: SaleIn):
    db = get_db()
    print("Scanned barcode:", repr(sale.barcode))
    return _record_sale(db.transaction(), db, sale)


@router.get("/recent")
def recent_sales(limit: int = 20):
    db = get_db()
    query = (
        db.collection("sales")
        .order_by("created_at", direction=gcf.Query.DESCENDING)
        .limit(limit)
    )
    return [{"id": d.id, **d.to_dict()} for d in query.stream()]
