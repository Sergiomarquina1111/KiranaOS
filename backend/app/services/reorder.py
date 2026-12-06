"""Reorder sizing using lead-time demand forecast + safety stock (z * error std), ranked by urgency * margin."""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Any

from app.core.tenancy import ShopStore
from app.services.forecast import forecast_croston_sba, forecast_ewma, forecast_holt_winters
from app.services.velocity import build_daily_sku_series, compute_inventory_velocity

Z_BY_ABC = {"A": 1.65, "B": 1.28, "C": 1.00}


def compute_reorder_plan(
    store: ShopStore,
    horizon_days: int = 7,
    now: datetime | None = None,
) -> dict[str, Any]:
    ref_now = now or datetime.now(timezone.utc)
    vel = compute_inventory_velocity(store, limit=200, days=30, now=ref_now)
    sales = store.list_sales(limit=15000, since=ref_now - timedelta(days=61))

    qty_map, _, _ = build_daily_sku_series(sales, now=ref_now, days=60)

    recommendations: list[dict[str, Any]] = []
    for item in vel["items"]:
        sku = item["sku"]
        stock = item["stock"]
        ewma = item["ewma_daily_velocity"]
        dos = item["days_of_stock"]
        reorder_level = item["reorder_level"]
        abc = item["abc_class"]
        v_class = item["velocity_class"]
        quotes = item.get("supplier_quotes") or []

        best_quote = min(quotes, key=lambda q: q["price"]) if quotes else {"supplier": "Local Distributor", "price": item["cost"], "lead_time_days": 2}
        lead_time = max(1, int(best_quote.get("lead_time_days", 2)))

        hist = qty_map.get(sku, [0.0] * 60)
        if v_class == "fast":
            preds = forecast_holt_winters(hist, horizon=max(horizon_days, lead_time))
        elif v_class == "intermittent":
            preds = forecast_croston_sba(hist, horizon=max(horizon_days, lead_time))
        else:
            preds = forecast_ewma(hist, horizon=max(horizon_days, lead_time))

        # Estimate residual error std strictly from trailing series
        mean_h = sum(hist[-30:]) / 30.0
        err_std = math.sqrt(sum((x - mean_h) ** 2 for x in hist[-30:]) / 30.0)
        z = Z_BY_ABC.get(abc, 1.28)
        safety_stock = round(z * err_std * math.sqrt(lead_time), 2)

        lead_demand = sum(preds[:lead_time])
        cycle_demand = sum(preds[:horizon_days])
        reorder_point = round(lead_demand + safety_stock, 2)

        if (ewma > 0.05 and dos <= horizon_days) or stock <= max(reorder_level, int(math.ceil(reorder_point))):
            # Skip strictly stagnant dead SKUs unless below explicit manual reorder_level and active
            if ewma <= 0.02 and stock > reorder_level:
                continue
            target_level = max(int(math.ceil(cycle_demand + safety_stock)), reorder_level)
            suggested_qty = max(target_level - stock, max(reorder_level, 1))
            unit_margin = max(float(item["price"]) - float(best_quote["price"]), 1.0)
            urgency_score = min(10.0, 7.0 / max(dos, 0.25))
            priority_score = round(urgency_score * unit_margin, 2)
            urgency_label = "critical" if (stock == 0 or dos <= 2.0) else "soon"

            recommendations.append({
                **item,
                "urgency": urgency_label,
                "lead_time_days": lead_time,
                "safety_stock": safety_stock,
                "reorder_point": reorder_point,
                "suggested_reorder_qty": int(suggested_qty),
                "best_supplier": best_quote["supplier"],
                "best_unit_price": float(best_quote["price"]),
                "unit_margin": round(unit_margin, 2),
                "priority_score": priority_score,
            })

    recommendations.sort(key=lambda r: (r["urgency"] != "critical", -r["priority_score"], r["days_of_stock"]))
    return {
        "horizon_days": horizon_days,
        "at_risk_count": len(recommendations),
        "items": recommendations,
    }
