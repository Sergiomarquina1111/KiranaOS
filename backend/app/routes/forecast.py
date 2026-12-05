from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.core.tenancy import ShopStore, get_shop_store
from app.services.forecast import forecast_sku

router = APIRouter(prefix="/forecast", tags=["forecast"])


@router.get("/{sku}")
def get_sku_forecast(
    sku: str,
    horizon_days: int = 7,
    history_days: int = 60,
    store: ShopStore = Depends(get_shop_store),
):
    safe_horizon = max(1, min(horizon_days, 30))
    safe_history = max(14, min(history_days, 180))
    res = forecast_sku(store, sku=sku, horizon_days=safe_horizon, history_days=safe_history)
    if res is None:
        raise HTTPException(status_code=404, detail=f"SKU '{sku}' not found in shop inventory")
    return {"shop_id": store.uid, **res}
