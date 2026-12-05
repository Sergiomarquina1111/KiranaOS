"""Shop-scoped inventory velocity, stockout forecast, dead-stock, and ONDC quote tools."""

from __future__ import annotations

from typing import Any

from app.core.tenancy import ShopStore
from app.services.reorder import compute_reorder_plan
from app.services.velocity import compute_dead_stock, compute_inventory_velocity


def get_inventory_velocity(store: ShopStore, limit: int = 15, days: int = 30) -> dict[str, Any]:
    return compute_inventory_velocity(store, limit=limit, days=days)


def get_stockout_forecast(store: ShopStore, horizon_days: int = 7) -> dict[str, Any]:
    plan = compute_reorder_plan(store, horizon_days=horizon_days)
    return {
        "horizon_days": plan["horizon_days"],
        "at_risk_count": plan["at_risk_count"],
        "items": plan["items"][:15],
    }


def get_dead_stock_capital(store: ShopStore, inactive_days: int = 21) -> dict[str, Any]:
    res = compute_dead_stock(store, inactive_days=inactive_days)
    return {
        "inactive_days": res["inactive_days"],
        "dead_sku_count": res["dead_sku_count"],
        "total_dead_stock_capital": res["total_dead_stock_capital"],
        "items": res["items"][:15],
    }


def get_ondc_quotes(store: ShopStore, skus: list[str] | None = None) -> dict[str, Any]:
    products = store.list_products()
    target_set = set(skus) if skus else None
    if not target_set:
        forecast = get_stockout_forecast(store, horizon_days=7)
        target_set = {it["sku"] for it in forecast["items"][:8]}

    comparisons = []
    total_potential_savings = 0.0
    for p in products:
        sku = p.get("sku") or p["id"]
        if target_set and sku not in target_set:
            continue
        quotes = list(p.get("supplier_quotes", []))
        if not quotes:
            continue
        quotes_sorted = sorted(quotes, key=lambda q: float(q["price"]))
        best = quotes_sorted[0]
        worst = quotes_sorted[-1]
        savings = round(float(worst["price"]) - float(best["price"]), 2)
        total_potential_savings = round(total_potential_savings + savings, 2)
        comparisons.append({
            "sku": sku,
            "name": p["name"],
            "best_supplier": best["supplier"],
            "best_price": float(best["price"]),
            "is_ondc": bool(best.get("is_ondc", False)),
            "worst_price": float(worst["price"]),
            "unit_savings": savings,
            "quotes": quotes_sorted,
        })

    return {
        "sku_count": len(comparisons),
        "unit_savings_sum": total_potential_savings,
        "comparisons": comparisons[:12],
    }
