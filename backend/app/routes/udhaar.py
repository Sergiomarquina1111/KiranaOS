from fastapi import APIRouter, Depends, HTTPException

from app.core.tenancy import ShopStore, get_shop_store
from app.models import CustomerIn, SettlementIn

router = APIRouter(prefix="/udhaar", tags=["udhaar"])


@router.get("")
def list_customers(store: ShopStore = Depends(get_shop_store)):
    return store.list_customers()


@router.post("", status_code=201)
def add_customer(customer: CustomerIn, store: ShopStore = Depends(get_shop_store)):
    return store.create_customer(customer)


@router.get("/{customer_id}")
def get_customer(customer_id: str, store: ShopStore = Depends(get_shop_store)):
    customer = store.get_customer(customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return customer


@router.post("/{customer_id}/settle")
def settle_customer(
    customer_id: str,
    payload: SettlementIn,
    store: ShopStore = Depends(get_shop_store),
):
    return store.settle_customer(customer_id, payload)
