from fastapi import APIRouter, Depends

from app.core.tenancy import ShopStore, get_shop_store
from app.models import CheckoutIn, CheckoutItemIn, PaymentIn, SaleIn

router = APIRouter(prefix="/sales", tags=["sales"])


@router.post("/checkout")
def checkout_sale(payload: CheckoutIn, store: ShopStore = Depends(get_shop_store)):
    return store.checkout(payload)


@router.post("/scan")
def record_scanned_sale(sale: SaleIn, store: ShopStore = Depends(get_shop_store)):
    """Backward-compatible single-barcode scan endpoint backed by atomic multi-item checkout."""
    result = store.checkout(
        CheckoutIn(
            items=[CheckoutItemIn(sku=sale.barcode, qty=sale.qty)],
            payment=PaymentIn(mode=sale.payment),
            customer_id=sale.customer_id,
            idempotency_key=sale.idempotency_key,
        )
    )
    first_item = result["items"][0]
    updated = store.get_product(first_item["sku"]) or {}
    return {
        **result,
        "product": first_item["name"],
        "qty": first_item["qty"],
        "stock_left": updated.get("stock", 0),
    }


@router.post("/scan")
def record_scanned_sale(sale: SaleIn):
    db = get_db()
    return _record_sale(db.transaction(), db, sale)


@router.get("/recent")
def recent_sales(limit: int = 20, store: ShopStore = Depends(get_shop_store)):
    return store.list_sales(limit=limit)
