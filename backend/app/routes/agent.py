from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.auth import current_user
from app.core.tenancy import ShopStore, get_shop_store
from app.services.agent.copilot import run_agent_chat
from app.services.agent.guardrails import confirm_and_execute_action
from app.services.stock_agent import plan_reorders

router = APIRouter(prefix="/agent", tags=["agent"], dependencies=[Depends(current_user)])


class AgentChatIn(BaseModel):
    question: str = Field(min_length=1, max_length=800)
    mode: Literal["auto", "deterministic", "cascade", "deterministic_only", "llm_only"] = "cascade"
    allow_llm_rephrase: bool = False


class ActionConfirmIn(BaseModel):
    confirmation_token: str = Field(min_length=1)


@router.get("/reorder-plan")
def reorder_plan(store: ShopStore = Depends(get_shop_store)):
    products = store.list_products()
    return {"shop_id": store.uid, "actions": plan_reorders(products)}


@router.post("/chat")
def agent_chat(payload: AgentChatIn, store: ShopStore = Depends(get_shop_store)):
    is_det = payload.mode in {"deterministic", "deterministic_only"}
    planner_mode = "cascade" if payload.mode == "auto" else ("deterministic_only" if is_det else payload.mode)
    return run_agent_chat(
        store=store,
        question=payload.question,
        force_deterministic=is_det,
        planner_mode=planner_mode,
        allow_llm_rephrase=payload.allow_llm_rephrase,
    )


@router.get("/runs")
def list_agent_runs(limit: int = 20, store: ShopStore = Depends(get_shop_store)):
    safe_limit = max(1, min(limit, 50))
    return {"shop_id": store.uid, "runs": store.list_agent_runs(limit=safe_limit)}


@router.get("/runs/{run_id}")
def get_agent_run(run_id: str, store: ShopStore = Depends(get_shop_store)):
    run = store.get_agent_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Agent run not found for this shop")
    return run


@router.post("/actions/{action_id}/confirm")
def confirm_agent_action(
    action_id: str,
    payload: ActionConfirmIn,
    store: ShopStore = Depends(get_shop_store),
):
    return confirm_and_execute_action(
        store=store,
        action_id=action_id,
        confirmation_token=payload.confirmation_token,
    )


@router.get("/purchase-orders")
def list_purchase_orders(limit: int = 20, store: ShopStore = Depends(get_shop_store)):
    safe_limit = max(1, min(limit, 50))
    return {"shop_id": store.uid, "purchase_orders": store.list_purchase_orders(limit=safe_limit)}
