"""Inventory velocity (EWMA, DOS, stockout ETA), ABC Pareto segmentation, and dead stock."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any, Literal

from app.core.tenancy import ShopStore, _parse_dt

VelocityClass = Literal["fast", "medium", "intermittent"]


def build_daily_sku_series(
    sales: list[dict[str, Any]],
    now: datetime,
    days: int = 30,
) -> tuple[dict[str, list[float]], list[date], dict[str, date]]:
    """Aggregate chronological oldest->newest daily units per SKU plus last sale date."""
    end_day = now.date()
    start_day = (now - timedelta(days=days - 1)).date()
    dates = [start_day + timedelta(days=i) for i in range(days)]

    qty_series: dict[str, list[float]] = {}
    last_sale_date: dict[str, date] = {}

    for sale in sales:
        dt = _parse_dt(sale["ts"]).date()
        if dt > end_day:
            continue
        day_idx = (dt - start_day).days
        for it in sale.get("items", []):
            sku = it.get("sku")
            if not sku:
                continue
            qty = float(it.get("qty", 0))
            if qty <= 0:
                continue
            if dt > last_sale_date.get(sku, date.min):
                last_sale_date[sku] = dt
            if 0 <= day_idx < days:
                if sku not in qty_series:
                    qty_series[sku] = [0.0] * days
                qty_series[sku][day_idx] += qty

    return qty_series, dates, last_sale_date


def compute_ewma(daily_counts: list[float], alpha: float = 0.25) -> float:
    if not daily_counts:
        return 0.0
    ewma = float(daily_counts[0])
    for val in daily_counts[1:]:
        ewma = alpha * float(val) + (1.0 - alpha) * ewma
    return round(ewma, 3)


def classify_velocity_tier(daily_counts: list[float]) -> VelocityClass:
    """Classify SKU into fast / medium / intermittent from observed demand density."""
    if not daily_counts:
        return "intermittent"
    n = len(daily_counts)
    mean_daily = sum(daily_counts) / n
    zero_frac = sum(1 for v in daily_counts if v <= 0.0) / n
    if mean_daily >= 1.5 and zero_frac <= 0.25:
        return "fast"
    if zero_frac > 0.45 or mean_daily < 0.4:
        return "intermittent"
    return "medium"


def compute_inventory_velocity(
    store: ShopStore,
    limit: int = 100,
    days: int = 30,
    now: datetime | None = None,
) -> dict[str, Any]:
    ref_now = now or datetime.now(timezone.utc)
    since = ref_now - timedelta(days=max(days, 90))
    products = store.list_products()
    sales = store.list_sales(limit=15000, since=since)
    qty_map, _, last_sale_map = build_daily_sku_series(sales, now=ref_now, days=days)

    rows: list[dict[str, Any]] = []
    total_revenue = 0.0
    for p in products:
        sku = p.get("sku") or p["id"]
        daily = qty_map.get(sku, [0.0] * days)
        units_sold = int(round(sum(daily)))
        ewma = compute_ewma(daily)
        stock = int(p.get("stock", 0))
        price = float(p.get("price", 0))
        cost = float(p.get("cost", 0) or price * 0.8)
        rev = round(units_sold * price, 2)
        total_revenue += rev

        dos = round(stock / ewma, 1) if ewma > 0.05 else (999.0 if stock > 0 else 0.0)
        if ewma > 0.05:
            eta_dt = ref_now.date() + timedelta(days=int(round(dos)))
            stockout_eta = eta_dt.isoformat()
        elif stock == 0:
            stockout_eta = ref_now.date().isoformat()
        else:
            stockout_eta = None

        last_dt = last_sale_map.get(sku)
        days_since_sale = (ref_now.date() - last_dt).days if last_dt else None

        rows.append({
            "sku": sku,
            "name": p["name"],
            "category": p.get("category", "General"),
            "stock": stock,
            "reorder_level": int(p.get("reorder_level", 5)),
            "price": price,
            "cost": cost,
            "units_sold_30d": units_sold,
            "revenue_30d": rev,
            "ewma_daily_velocity": ewma,
            "velocity_class": classify_velocity_tier(daily),
            "days_of_stock": dos,
            "stockout_eta": stockout_eta,
            "days_since_last_sale": days_since_sale,
            "supplier_quotes": p.get("supplier_quotes", []),
        })

    # ABC Pareto assignment sorted by revenue descending
    rows.sort(key=lambda r: r["revenue_30d"], reverse=True)
    cum_rev = 0.0
    abc_counts = {"A": 0, "B": 0, "C": 0}
    for r in rows:
        share = (r["revenue_30d"] / total_revenue) if total_revenue > 0 else 0.0
        prev_cum = (cum_rev / total_revenue) if total_revenue > 0 else 1.0
        cum_rev += r["revenue_30d"]
        if r["revenue_30d"] <= 0:
            abc = "C"
        elif prev_cum < 0.80:
            abc = "A"
        elif prev_cum < 0.95:
            abc = "B"
        else:
            abc = "C"
        abc_counts[abc] += 1
        r["revenue_share"] = round(share, 4)
        r["cumulative_revenue_share"] = round((cum_rev / total_revenue) if total_revenue > 0 else 0.0, 4)
        r["abc_class"] = abc

    # Default API/tool sort by EWMA velocity descending
    rows.sort(key=lambda r: (r["ewma_daily_velocity"], r["revenue_30d"]), reverse=True)
    return {
        "total_skus": len(products),
        "window_days": days,
        "total_revenue": round(total_revenue, 2),
        "abc_counts": abc_counts,
        "items": rows[:limit],
    }


def compute_dead_stock(
    store: ShopStore,
    inactive_days: int = 21,
    now: datetime | None = None,
) -> dict[str, Any]:
    ref_now = now or datetime.now(timezone.utc)
    products = store.list_products()
    # Read generous history so days_since_last_sale is accurate
    sales = store.list_sales(limit=15000, since=ref_now - timedelta(days=max(inactive_days, 120)))
    qty_map, _, last_sale_map = build_daily_sku_series(sales, now=ref_now, days=inactive_days)

    dead_items = []
    total_locked = 0.0
    total_inventory_cost = 0.0

    for p in products:
        sku = p.get("sku") or p["id"]
        stock = int(p.get("stock", 0))
        cost = float(p.get("cost", 0) or p.get("price", 0) * 0.8)
        total_inventory_cost += max(0, stock) * cost

        recent_units = int(round(sum(qty_map.get(sku, []))))
        last_dt = last_sale_map.get(sku)
        days_since = (ref_now.date() - last_dt).days if last_dt else None

        # Dead stock: stocked units with no sale in inactive_days
        if stock > 0 and recent_units == 0:
            locked = round(stock * cost, 2)
            total_locked = round(total_locked + locked, 2)
            dead_items.append({
                "sku": sku,
                "name": p["name"],
                "stock": stock,
                "units_sold_recent": recent_units,
                "days_since_last_sale": days_since,
                "unit_cost": cost,
                "unit_price": float(p.get("price", 0)),
                "capital_locked": locked,
            })

    dead_items.sort(key=lambda d: d["capital_locked"], reverse=True)
    return {
        "inactive_days": inactive_days,
        "dead_sku_count": len(dead_items),
        "total_dead_stock_capital": total_locked,
        "total_inventory_cost": round(total_inventory_cost, 2),
        "items": dead_items,
    }
