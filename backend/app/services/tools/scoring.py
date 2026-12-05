"""Dukaan Score tool interface (Phase 3 placeholder; Phase 4 replaces internals cleanly)."""

from __future__ import annotations

from typing import Any

from app.core.tenancy import ShopStore
from app.services.tools.inventory import get_dead_stock_capital, get_inventory_velocity
from app.services.tools.udhaar import get_udhaar_aging


def get_score_breakdown(store: ShopStore) -> dict[str, Any]:
    """Stable scorecard interface (300-900); Phase 4 replaces with full quantitative model."""
    vel = get_inventory_velocity(store, limit=100, days=30)
    aging = get_udhaar_aging(store)
    dead = get_dead_stock_capital(store, inactive_days=21)

    total_skus = max(1, vel["total_skus"])
    active_skus = sum(1 for i in vel["items"] if i["units_sold_30d"] > 0)
    turnover_ratio = min(1.0, active_skus / total_skus)

    total_udhaar = max(1.0, aging["total_outstanding"])
    overdue_ratio = aging["overdue_30_plus_amount"] / total_udhaar if aging["total_outstanding"] > 0 else 0.0
    recovery_health = max(0.0, 1.0 - overdue_ratio)

    dead_ratio = min(1.0, dead["dead_sku_count"] / total_skus)
    dead_health = max(0.0, 1.0 - dead_ratio * 2.0)

    digital_consistency = min(1.0, len(store.list_sales(limit=200)) / 120.0)

    weighted = (
        0.30 * turnover_ratio
        + 0.30 * recovery_health
        + 0.20 * dead_health
        + 0.20 * digital_consistency
    )
    score = int(round(300 + 600 * weighted))
    band = "Good" if score >= 700 else ("Fair" if score >= 580 else "Needs Attention")

    return {
        "score": score,
        "min_score": 300,
        "max_score": 900,
        "band": band,
        "disclaimer": "Transparent synthetic scorecard (Phase 3 placeholder; full model in Phase 4)",
        "factors": [
            {
                "name": "Inventory turnover",
                "score": round(turnover_ratio * 180, 1),
                "max_points": 180,
                "ratio": round(turnover_ratio, 3),
                "reason_code": "ACTIVE_SKU_VELOCITY",
                "detail": f"{active_skus} of {total_skus} SKUs sold in last 30 days",
            },
            {
                "name": "Udhaar recovery health",
                "score": round(recovery_health * 180, 1),
                "max_points": 180,
                "ratio": round(recovery_health, 3),
                "reason_code": "OVERDUE_30_PLUS_SHARE",
                "detail": f"Rs {aging['overdue_30_plus_amount']:.0f} overdue 30+ days out of Rs {aging['total_outstanding']:.0f}",
            },
            {
                "name": "Dead stock efficiency",
                "score": round(dead_health * 120, 1),
                "max_points": 120,
                "ratio": round(dead_health, 3),
                "reason_code": "CAPITAL_LOCKUP_RATIO",
                "detail": f"Rs {dead['total_dead_stock_capital']:.0f} locked in {dead['dead_sku_count']} stagnant SKUs",
            },
            {
                "name": "Digital POS logging",
                "score": round(digital_consistency * 120, 1),
                "max_points": 120,
                "ratio": round(digital_consistency, 3),
                "reason_code": "POS_TXN_COVERAGE",
                "detail": f"{len(store.list_sales(limit=200))} logged sales tracked",
            },
        ],
    }


def simulate_score(store: ShopStore, actions: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Counterfactual score simulator placeholder; Phase 4 adds exact search optimizer."""
    current = get_score_breakdown(store)
    aging = get_udhaar_aging(store)
    dead = get_dead_stock_capital(store, inactive_days=21)

    recs = []
    projected_gain = 0
    if aging["overdue_30_plus_amount"] > 0:
        collect_target = round(aging["overdue_30_plus_amount"] * 0.6, 0)
        gain = 32
        projected_gain += gain
        recs.append({
            "action": "recover_overdue_udhaar",
            "detail": f"Recover Rs {collect_target:.0f} from 30+ day overdue Udhaar accounts",
            "estimated_delta": gain,
        })
    if dead["total_dead_stock_capital"] > 0:
        clear_target = round(dead["total_dead_stock_capital"] * 0.5, 0)
        gain = 18
        projected_gain += gain
        recs.append({
            "action": "clear_dead_stock",
            "detail": f"Clear Rs {clear_target:.0f} of stagnant inventory via bundle discounts",
            "estimated_delta": gain,
        })

    if actions:
        projected_gain = min(150, max(projected_gain, 15 * len(actions)))

    projected = min(900, current["score"] + projected_gain)
    return {
        "current_score": current["score"],
        "projected_score": projected,
        "delta": projected - current["score"],
        "simulated_actions": actions or [],
        "recommendations": recs,
    }
