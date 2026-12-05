from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.auth import current_user
from app.firebase_client import get_db
from app.services.llm import ModelNotReady
from app.services.stock_agent import plan_reorders
from app.services.voice_agent import confirm_plan, plan_command

router = APIRouter(prefix="/agent", tags=["agent"], dependencies=[Depends(current_user)])


class CommandIn(BaseModel):
    text: str = Field(min_length=1, max_length=500)


class ConfirmIn(BaseModel):
    plan_id: str
    payment: Literal["cash", "upi"] = "cash"


def _load_products(db) -> list[dict]:
    return [{"id": d.id, **d.to_dict()} for d in db.collection("products").stream()]


@router.post("/command")
def voice_command(body: CommandIn):
    """Understands one English sentence. Sales are returned for confirmation, not saved yet."""
    db = get_db()
    try:
        return plan_command(body.text, _load_products(db))
    except ModelNotReady as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.post("/confirm")
def voice_confirm(body: ConfirmIn):
    """Saves a sale the shopkeeper has confirmed on screen."""
    return confirm_plan(body.plan_id, body.payment, get_db())


@router.get("/reorder-plan")
def reorder_plan():
    products = _load_products(get_db())
    return {"actions": plan_reorders(products)}
