from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from app.auth import current_user
from app.firebase_client import get_db
from app.models import CustomerIn

router = APIRouter(prefix="/udhaar", tags=["udhaar"], dependencies=[Depends(current_user)])


@router.get("")
def list_customers():
    return [{"id": d.id, **d.to_dict()} for d in get_db().collection("udhaar").stream()]


@router.post("", status_code=201)
def add_customer(customer: CustomerIn):
    now = datetime.now(timezone.utc)
    data = {**customer.model_dump(), "balance": 0, "created_at": now, "updated_at": now}
    ref = get_db().collection("udhaar").document()
    ref.set(data)
    return {"id": ref.id, **data}
