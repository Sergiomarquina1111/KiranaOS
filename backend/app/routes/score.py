from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.core.tenancy import ShopStore, get_shop_store
from app.services.score import (
    build_lender_summary,
    compute_dukaan_score,
    optimize_counterfactual,
    simulate_actions,
)

router = APIRouter(prefix="/score", tags=["score"])


class ScoreSimulateIn(BaseModel):
    actions: list[dict[str, Any]] | None = None
    target_gain: int = Field(default=40, ge=1, le=500)


@router.get("")
def get_score(store: ShopStore = Depends(get_shop_store)):
    return compute_dukaan_score(store)


@router.post("/simulate")
def post_simulate_score(payload: ScoreSimulateIn, store: ShopStore = Depends(get_shop_store)):
    if payload.actions is not None and len(payload.actions) > 0:
        return {"shop_id": store.uid, **simulate_actions(store, actions=payload.actions)}
    return {"shop_id": store.uid, **optimize_counterfactual(store, target_gain=payload.target_gain)}


@router.get("/lender-summary")
def get_lender_summary(store: ShopStore = Depends(get_shop_store)):
    return build_lender_summary(store)
