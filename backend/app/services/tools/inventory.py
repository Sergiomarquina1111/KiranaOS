"""Shop-scoped inventory velocity, stockout forecast, dead-stock, and ONDC quote tools."""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Any

from app.core.tenancy import ShopStore, _parse_dt


def _daily_qty_series(sales: list[dict[str, Any]], now: datetime, days: int = 30) -> dict[str, list[int]]:
    series: dict[str, list[int]] = {}
    start_day = (now - timedelta(days=days - 1)).date()
    for sale in sales:
        dt = _parse_dt(sale["ts"]).date()
        day_idx = (dt - start_day).days
        if 0 <= day_idx < days:
            for it in sale.get("items", []):
                sku = it.get("sku")
                if not sku:
                    continue
                if sku not in series:
                    series[sku] = [0] * days
                series[sku][day_idx] += int(it.get("qty", 0))
    return series


def _compute_ewma(daily_counts: list[int], alpha: float = 0.25) -> float:
    if not daily_counts:
        return 0.0
    ewma = float(daily_counts[0])
    for val in daily_counts[1:]:
        ewma = alpha * float(val) + (1.0 - alpha) * ewma
    return round(ewma, 3)


def get_inventory_velocity(store: ShopStore, limit: int = 15, days: int = 30) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    since = now - timedelta(days=days)
    products = store.list_products()
    sales = store.list_sales(limit=5000, since=since)
    daily_map = _daily_qty_series(sales, now=now, days=days)

    rows = []
    for p in products:
        sku = p.get("sku") or p["id"]
        daily = daily_map.get(sku, [0] * days)
        sold_30d = sum(daily)
        ewma = _compute_ewma(daily)
        stock = int(p.get("stock", 0))
        cost = float(p.get("cost", 0) or p.get("price", 0) * 0.8)
        price = float(p.get("price", 0))
        dos = round(stock / ewma, 1) if ewma > 0.05 else (999.0 if stock > 0 else 0.0)
        rows.append({
            "sku": sku,
            "name": p["name"],
            "category": p.get("category", "General"),
            "stock": stock,
            "reorder_level": int(p.get("reorder_level", 5)),
            "price": price,
            "cost": cost,
            "units_sold_30d": sold_30d,
            "ewma_daily_velocity": ewma,
            "days_of_stock": dos,
        })

    rows.sort(key=lambda r: r["ewma_daily_velocity"], reverse=True)
    return {
        "total_skus": len(products),
        "window_days": days,
        "items": rows[:limit],
    }


def get_stockout_forecast(store: ShopStore, horizon_days: int = 7) -> dict[str, Any]:
    vel = get_inventory_velocity(store, limit=200, days=30)
    at_risk = []
    for item in vel["items"]:
        stock = item["stock"]
        ewma = item["ewma_daily_velocity"]
        dos = item["days_of_stock"]
        reorder_level = item["reorder_level"]
        if (ewma > 0.1 and dos <= horizon_days) or stock <= reorder_level:
            suggested_qty = max(math.ceil(ewma * 7) + reorder_level - stock, max(reorder_level, 1))
            urgency = "critical" if (stock == 0 or dos <= 2.0) else "soon"
            at_risk.append({
                **item,
                "urgency": urgency,
                "suggested_reorder_qty": suggested_qty,
            })

    at_risk.sort(key=lambda r: (r["urgency"] != "critical", r["days_of_stock"], r["stock"]))
    return {
        "horizon_days": horizon_days,
        "at_risk_count": len(at_risk),
        "items": at_risk[:15],
    }


def get_dead_stock_capital(store: ShopStore, inactive_days: int = 21) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    since = now - timedelta(days=inactive_days)
    products = store.list_products()
    sales = store.list_sales(limit=5000, since=since)

    sold_recent: dict[str, int] = {}
    for sale in sales:
        for it in sale.get("items", []):
            sku = it.get("sku")
            if sku:
                sold_recent[sku] = sold_recent.get(sku, 0) + int(it.get("qty", 0))

    dead_items = []
    total_locked = 0.0
    for p in products:
        sku = p.get("sku") or p["id"]
        stock = int(p.get("stock", 0))
        units_recent = sold_recent.get(sku, 0)
        if stock > 0 and units_recent <= 1:
            cost = float(p.get("cost", 0) or p.get("price", 0) * 0.8)
            locked = round(stock * cost, 2)
            total_locked = round(total_locked + locked, 2)
            dead_items.append({
                "sku": sku,
                "name": p["name"],
                "stock": stock,
                "units_sold_recent": units_recent,
                "unit_cost": cost,
                "unit_price": float(p.get("price", 0)),
                "capital_locked": locked,
            })

    dead_items.sort(key=lambda d: d["capital_locked"], reverse=True)
    return {
        "inactive_days": inactive_days,
        "dead_sku_count": len(dead_items),
        "total_dead_stock_capital": total_locked,
        "items": dead_items[:15],
    }


def get_ondc_quotes(store: ShopStore, skus: list[str] | None = None) -> dict[str, Any]:
    products = store.list_products()
    target_set = set(skus) if skus else None
    if not target_set:
        # Default to low-stock / at-risk items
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
