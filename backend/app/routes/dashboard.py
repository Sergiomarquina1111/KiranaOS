from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from google.cloud import firestore as gcf

from app.auth import current_user
from app.firebase_client import get_db
from app.services.stock_agent import plan_reorders

router = APIRouter(prefix="/dashboard", tags=["dashboard"], dependencies=[Depends(current_user)])


@router.get("/summary")
def summary():
    db = get_db()
    start_of_day = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)

    todays_sales = list(
        db.collection("sales").where(filter=gcf.FieldFilter("created_at", ">=", start_of_day)).stream()
    )
    products = [{"id": d.id, **d.to_dict()} for d in db.collection("products").stream()]
    customers = [d.to_dict() for d in db.collection("udhaar").stream()]

    return {
        "sales_today_count": len(todays_sales),
        "sales_today_total": round(sum(s.to_dict()["total"] for s in todays_sales), 2),
        "udhaar_outstanding": round(sum(c.get("balance", 0) for c in customers), 2),
        "low_stock_count": len(plan_reorders(products)),
        "product_count": len(products),
    }
