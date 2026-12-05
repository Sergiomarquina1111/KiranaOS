from fastapi import APIRouter, Depends

from app.core.tenancy import ShopStore, get_shop_store
from app.services.stock_agent import plan_reorders

router = APIRouter(prefix="/agent", tags=["agent"])


@router.get("/reorder-plan")
def reorder_plan(store: ShopStore = Depends(get_shop_store)):
    products = store.list_products()
    return {"shop_id": store.uid, "actions": plan_reorders(products)}
