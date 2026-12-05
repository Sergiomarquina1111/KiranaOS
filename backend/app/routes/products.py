from fastapi import APIRouter, Depends, HTTPException

from app.core.tenancy import ShopStore, get_shop_store
from app.models import ProductIn

router = APIRouter(prefix="/products", tags=["products"])


@router.get("")
def list_products(store: ShopStore = Depends(get_shop_store)):
    return store.list_products()


@router.get("/{sku_or_barcode}")
def get_product(sku_or_barcode: str, store: ShopStore = Depends(get_shop_store)):
    product = store.get_product(sku_or_barcode)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@router.post("", status_code=201)
def add_or_update_product(product: ProductIn, store: ShopStore = Depends(get_shop_store)):
    """Creates a product, or updates it if the SKU already exists."""
    return store.upsert_product(product)
