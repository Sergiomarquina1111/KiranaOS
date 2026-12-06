from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.tenancy import ShopStore, get_shop_store
from app.services.reorder import compute_reorder_plan
from app.services.velocity import compute_dead_stock, compute_inventory_velocity

router = APIRouter(prefix="/inventory", tags=["inventory"])


@router.get("/velocity")
def inventory_velocity(
    limit: int = 60,
    days: int = 30,
    inactive_days: int = 21,
    store: ShopStore = Depends(get_shop_store),
):
    safe_limit = max(1, min(limit, 200))
    safe_days = max(1, min(days, 180))
    vel = compute_inventory_velocity(store, limit=safe_limit, days=safe_days)
    dead = compute_dead_stock(store, inactive_days=max(7, min(inactive_days, 120)))
    reorder = compute_reorder_plan(store, horizon_days=7)
    return {
        "shop_id": store.uid,
        **vel,
        "dead_stock": dead,
        "reorder_recommendations": reorder["items"][:20],
    }
