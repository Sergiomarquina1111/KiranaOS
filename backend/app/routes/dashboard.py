from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from app.core.tenancy import ShopStore, get_shop_store
from app.services.stock_agent import plan_reorders

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary")
def summary(store: ShopStore = Depends(get_shop_store)):
    start_of_day = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    todays_sales = store.list_sales(limit=500, since=start_of_day)
    products = store.list_products()
    customers = store.list_customers()

    return {
        "shop_id": store.uid,
        "sales_today_count": len(todays_sales),
        "sales_today_total": round(sum(float(s.get("total", 0)) for s in todays_sales), 2),
        "udhaar_outstanding": round(sum(float(c.get("balance", 0)) for c in customers), 2),
        "overdue_customers_count": sum(1 for c in customers if c.get("is_overdue")),
        "low_stock_count": len(plan_reorders(products)),
        "product_count": len(products),
    }
