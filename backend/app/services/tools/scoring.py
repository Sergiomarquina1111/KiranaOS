"""Dukaan Score and counterfactual simulator tools (Phase 4 quantitative implementation)."""

from __future__ import annotations

from typing import Any

from app.core.tenancy import ShopStore
from app.services.score import compute_dukaan_score, optimize_counterfactual, simulate_actions


def get_score_breakdown(store: ShopStore) -> dict[str, Any]:
    """Stable scorecard interface returning reconciled 300-900 factor breakdown."""
    return compute_dukaan_score(store)


def simulate_score(store: ShopStore, actions: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Run explicit what-if actions or counterfactual optimizer (+40 default target gain)."""
    if actions:
        sim = simulate_actions(store, actions=actions)
        recs = [
            {
                "action": a.get("type", "custom"),
                "detail": a.get("label") or f"{a.get('type', 'action')} step",
                "estimated_delta": sim["delta"],
            }
            for a in actions[:3]
        ]
        return {
            **sim,
            "recommendations": recs if sim["feasible"] else [],
        }

    opt = optimize_counterfactual(store, target_gain=40)
    recs = [
        {
            "action": a["type"],
            "detail": a.get("label", a["type"]),
            "estimated_delta": a["step_gain"],
            "cost_rs": a["step_cost_rs"],
        }
        for a in opt["selected_actions"]
    ]
    return {
        "feasible": opt["feasible"],
        "target_gain": opt["target_gain"],
        "current_score": opt["current_score"],
        "projected_score": opt["projected_score"],
        "delta": opt["achieved_gain"],
        "total_cost_rs": opt["total_cost_rs"],
        "simulated_actions": opt["selected_actions"],
        "recommendations": recs,
        "reason": opt.get("reason"),
    }
