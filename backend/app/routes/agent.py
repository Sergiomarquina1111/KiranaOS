from fastapi import APIRouter, Depends

from app.auth import current_user
from app.firebase_client import get_db
from app.services.stock_agent import plan_reorders

router = APIRouter(prefix="/agent", tags=["agent"], dependencies=[Depends(current_user)])


@router.get("/reorder-plan")
def reorder_plan():
    products = [{"id": d.id, **d.to_dict()} for d in get_db().collection("products").stream()]
    return {"actions": plan_reorders(products)}
