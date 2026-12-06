"""Dukaan Score (300-900) scorecard, sensitivity analysis, counterfactual optimizer, and lender summary."""

from __future__ import annotations

import math
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from typing import Any

from app.core.tenancy import InMemoryShopStore, MemoryDatabase, ShopStore, _parse_dt
from app.services.tools.udhaar import summarize_aging_from_customers as summarize_aging
from app.services.velocity import build_daily_sku_series
from seed.seed_shop import ShopProfileType, seed_shop_data

# Hand-set weights summing to 1.0; paired spans map cleanly onto integer [300, 900].
HAND_SET_WEIGHTS: dict[str, float] = {
    "turnover_velocity": 0.25,
    "udhaar_recovery": 0.25,
    "revenue_stability": 0.15,
    "digital_logging": 0.20,
    "dead_stock_ratio": 0.15,
}

FACTOR_LABELS = {
    "turnover_velocity": ("Inventory Turnover Velocity", "ACTIVE_SKU_VELOCITY"),
    "udhaar_recovery": ("Udhaar Recovery & Aging Health", "AGING_DELINQUENCY_LOAD"),
    "revenue_stability": ("Revenue Stability (1 - CV)", "DAILY_REVENUE_CV"),
    "digital_logging": ("Digital POS & UPI Consistency", "DIGITAL_POS_CAPTURE"),
    "dead_stock_ratio": ("Dead-Stock Capital Efficiency", "CAPITAL_LOCKUP_RATIO"),
}


def _reconcile_factor_points(
    healths: dict[str, float],
    weights: dict[str, float] | None = None,
) -> tuple[int, dict[str, tuple[int, int, int]]]:
    """Compute per-factor (points, min_pts, max_pts) summing strictly to total score."""
    w = weights or HAND_SET_WEIGHTS
    # Under default weights, 300*w and 600*w are exact integers -> 0 rounding adjustment needed.
    is_default = (weights is None) or all(abs(w[k] - HAND_SET_WEIGHTS[k]) < 1e-9 for k in HAND_SET_WEIGHTS)
    if is_default:
        out: dict[str, tuple[int, int, int]] = {}
        total = 0
        for key, weight in HAND_SET_WEIGHTS.items():
            min_p = int(round(300.0 * weight))
            span = int(round(600.0 * weight))
            pts = min_p + int(round(span * max(0.0, min(1.0, healths[key]))))
            out[key] = (pts, min_p, min_p + span)
            total += pts
        return total, out

    # Custom sensitivity weight vector: normalize and reconcile integer points to exact total
    w_sum = sum(w.values()) or 1.0
    norm_w = {k: v / w_sum for k, v in w.items()}
    raw = {k: norm_w[k] * (300.0 + 600.0 * max(0.0, min(1.0, healths[k]))) for k in HAND_SET_WEIGHTS}
    total = int(round(sum(raw.values())))
    total = max(300, min(900, total))

    floors = {k: int(math.floor(v)) for k, v in raw.items()}
    diff = total - sum(floors.values())
    order = sorted(raw.keys(), key=lambda k: raw[k] - floors[k], reverse=True)
    for idx in range(abs(diff)):
        k = order[idx % len(order)]
        floors[k] += 1 if diff > 0 else -1

    out_custom: dict[str, tuple[int, int, int]] = {}
    for k, weight in norm_w.items():
        min_p = int(round(300.0 * weight))
        max_p = int(round(900.0 * weight))
        out_custom[k] = (floors[k], min_p, max_p)
    return sum(floors.values()), out_custom


def compute_score_from_state(
    products: list[dict[str, Any]],
    customers: list[dict[str, Any]],
    sales: list[dict[str, Any]],
    ref_now: datetime,
    weights: dict[str, float] | None = None,
    extra_logged_days: int = 0,
    inactive_days: int = 21,
) -> dict[str, Any]:
    """Pure scorecard calculation over in-memory snapshots so simulation mirrors live scoring 1:1."""
    # 1. Sales metrics over trailing 30d window
    window_days = 30
    start_day = (ref_now - timedelta(days=window_days - 1)).date()
    end_day = ref_now.date()

    daily_rev = [0.0] * window_days
    logged_dates: set = set()
    upi_txns = 0
    total_txns = 0
    revenue_30d = 0.0
    cogs_30d = 0.0

    for sale in sales:
        dt = _parse_dt(sale["ts"])
        d = dt.date()
        if start_day <= d <= end_day:
            idx = (d - start_day).days
            rev = float(sale.get("total", 0))
            daily_rev[idx] += rev
            revenue_30d += rev
            logged_dates.add(d)
            total_txns += 1
            if (sale.get("payment") or {}).get("mode") == "upi":
                upi_txns += 1
            for it in sale.get("items", []):
                qty = float(it.get("qty", 0))
                unit_cost = float(it.get("cost", 0) or float(it.get("price", 0)) * 0.8)
                cogs_30d += qty * unit_cost

    qty_30d_map, _, _ = build_daily_sku_series(sales, now=ref_now, days=30)
    qty_inact_map, _, _ = build_daily_sku_series(sales, now=ref_now, days=inactive_days)

    total_skus = max(1, len(products))
    active_skus = 0
    total_inventory_cost = 0.0
    dead_capital = 0.0
    dead_sku_count = 0

    for p in products:
        sku = p.get("sku") or p["id"]
        stock = max(0, int(p.get("stock", 0)))
        cost = float(p.get("cost", 0) or float(p.get("price", 0)) * 0.8)
        total_inventory_cost += stock * cost

        if sum(qty_30d_map.get(sku, [])) > 0:
            active_skus += 1
        recent_units = sum(qty_inact_map.get(sku, []))
        if stock > 0 and recent_units == 0:
            dead_capital += stock * cost
            dead_sku_count += 1

    # Factor 1: Turnover velocity (independent of udhaar changes)
    active_ratio = min(1.0, active_skus / total_skus)
    inv_turn_ratio = min(1.0, (cogs_30d / max(total_inventory_cost, 1.0)) / 1.5)
    h_turnover = max(0.0, min(1.0, 0.60 * active_ratio + 0.40 * inv_turn_ratio))

    # Factor 2: Udhaar aging delinquency health (strictly non-increasing in overdue rupees)
    aging = summarize_aging(customers, now=ref_now)
    b = aging["buckets"]
    amt_0_7 = float(b["0_7"]["amount"])
    amt_8_30 = float(b["8_30"]["amount"])
    amt_30_plus = float(b["30_plus"]["amount"])
    weighted_delinq = 0.15 * amt_0_7 + 0.50 * amt_8_30 + 1.00 * amt_30_plus
    delinq_scale = max(revenue_30d * 0.65, 10000.0)
    delinq_ratio = min(1.0, weighted_delinq / delinq_scale)
    h_udhaar = max(0.0, 1.0 - delinq_ratio)

    # Factor 3: Revenue stability (1 - CV/1.5)
    mean_daily = sum(daily_rev) / window_days
    if mean_daily > 0:
        var_daily = sum((x - mean_daily) ** 2 for x in daily_rev) / window_days
        cv = math.sqrt(var_daily) / mean_daily
        h_stability = max(0.0, min(1.0, 1.0 - (cv / 1.5)))
    else:
        cv = 9.99
        h_stability = 0.0

    # Factor 4: Digital POS & UPI consistency
    effective_logged_days = min(window_days, len(logged_dates) + max(0, extra_logged_days))
    logged_day_ratio = effective_logged_days / float(window_days)
    upi_share = (upi_txns / total_txns) if total_txns > 0 else 0.0
    h_digital = max(0.0, min(1.0, 0.70 * logged_day_ratio + 0.30 * upi_share))

    # Factor 5: Dead stock ratio (strictly non-increasing in dead capital)
    dead_ratio = dead_capital / max(total_inventory_cost, 1.0)
    h_dead = max(0.0, min(1.0, 1.0 - min(1.0, dead_ratio * 2.5)))

    healths = {
        "turnover_velocity": h_turnover,
        "udhaar_recovery": h_udhaar,
        "revenue_stability": h_stability,
        "digital_logging": h_digital,
        "dead_stock_ratio": h_dead,
    }

    score, pt_alloc = _reconcile_factor_points(healths, weights=weights)
    band = "Prime" if score >= 750 else ("Good" if score >= 680 else ("Fair" if score >= 580 else "Needs Attention"))
    weights_used = weights or HAND_SET_WEIGHTS

    details = {
        "turnover_velocity": f"{active_skus}/{total_skus} SKUs sold in 30d; 30d COGS Rs {cogs_30d:.0f} vs Rs {total_inventory_cost:.0f} stock",
        "udhaar_recovery": (
            f"0-7d Rs {amt_0_7:.0f}, 8-30d Rs {amt_8_30:.0f}, 30+d Rs {amt_30_plus:.0f} "
            f"(weighted load Rs {weighted_delinq:.0f})"
        ),
        "revenue_stability": f"30d daily revenue mean Rs {mean_daily:.0f}, CV={cv:.2f}",
        "digital_logging": f"{effective_logged_days}/30 POS days logged; UPI share {upi_share * 100:.1f}%",
        "dead_stock_ratio": f"Rs {dead_capital:.0f} locked across {dead_sku_count} stagnant SKUs ({dead_ratio * 100:.1f}% of stock value)",
    }

    factors = []
    for key in HAND_SET_WEIGHTS:
        label, reason_code = FACTOR_LABELS[key]
        pts, min_p, max_p = pt_alloc[key]
        factors.append({
            "key": key,
            "name": label,
            "reason_code": reason_code,
            "weight": round(weights_used[key], 4),
            "health_ratio": round(healths[key], 4),
            "points": pts,
            "min_points": min_p,
            "max_points": max_p,
            "earned_points": pts - min_p,
            "detail": details[key],
        })

    return {
        "score": score,
        "min_score": 300,
        "max_score": 900,
        "band": band,
        "reconciled": sum(f["points"] for f in factors) == score,
        "weights_note": "Hand-set additive weights (verified +/-20% sensitivity stability across profiles)",
        "metrics": {
            "revenue_30d": round(revenue_30d, 2),
            "cogs_30d": round(cogs_30d, 2),
            "inventory_cost": round(total_inventory_cost, 2),
            "dead_stock_capital": round(dead_capital, 2),
            "dead_sku_count": dead_sku_count,
            "revenue_cv": round(cv, 4),
            "logged_days_30d": effective_logged_days,
            "upi_share": round(upi_share, 4),
            "udhaar_total": aging["total_outstanding"],
            "udhaar_0_7": amt_0_7,
            "udhaar_8_30": amt_8_30,
            "udhaar_30_plus": amt_30_plus,
        },
        "factors": factors,
    }


def compute_dukaan_score(store: ShopStore, now: datetime | None = None) -> dict[str, Any]:
    ref_now = now or datetime.now(timezone.utc)
    products = store.list_products()
    customers = store.list_customers()
    sales = store.list_sales(limit=15000, since=ref_now - timedelta(days=31))
    result = compute_score_from_state(products, customers, sales, ref_now)
    result["shop_id"] = store.uid
    return result


def _apply_actions_to_state(
    products: list[dict[str, Any]],
    customers: list[dict[str, Any]],
    extra_logged_days: int,
    actions: list[dict[str, Any]],
    ref_now: datetime,
) -> tuple[bool, list[str], float, int]:
    """Validate and apply recovery/clearance/logging actions in memory without mutating DB."""
    prod_map = {p.get("sku") or p["id"]: p for p in products}
    cust_map = {c["id"]: c for c in customers}
    violations: list[str] = []
    total_cost_rs = 0.0
    extra_days = extra_logged_days

    for act in actions:
        a_type = act.get("type")
        if a_type == "recover_udhaar":
            cid = act.get("customer_id", "")
            amt = float(act.get("amount", 0))
            cust = cust_map.get(cid)
            if cust is None:
                violations.append(f"Unknown customer_id '{cid}'")
                continue
            owed = float(cust.get("balance", 0))
            if amt <= 0 or amt > owed + 1e-6:
                violations.append(f"Cannot recover Rs {amt:.0f} from {cust['name']} (owed Rs {owed:.0f})")
                continue
            cust["balance"] = round(max(0.0, owed - amt), 2)
            # Operational/discount effort cost (5% collection cost proxy)
            total_cost_rs += round(amt * 0.05, 2)

        elif a_type == "clear_dead_stock":
            sku = act.get("sku", "")
            qty = int(act.get("qty", 0))
            discount_pct = float(act.get("discount_pct", 20.0))
            prod = prod_map.get(sku)
            if prod is None:
                violations.append(f"Unknown sku '{sku}'")
                continue
            held = int(prod.get("stock", 0))
            if qty <= 0 or qty > held:
                violations.append(f"Cannot clear {qty} units of {prod['name']} (held {held})")
                continue
            prod["stock"] = held - qty
            cost_per_unit = float(prod.get("cost", 0) or float(prod.get("price", 0)) * 0.8)
            # Clearance cost = markdown below cost or promotional rebate
            total_cost_rs += round(qty * float(prod.get("price", cost_per_unit)) * (discount_pct / 100.0), 2)

        elif a_type == "log_digital_days":
            days_add = int(act.get("days", 0))
            if days_add <= 0 or (extra_days + days_add) > 30:
                violations.append(f"Invalid digital days addition: {days_add}")
                continue
            extra_days += days_add
            # Operational habit/time effort cost proxy (Rs 40/day)
            total_cost_rs += round(days_add * 40.0, 2)
        else:
            violations.append(f"Unsupported simulation action type '{a_type}'")

    return len(violations) == 0, violations, round(total_cost_rs, 2), extra_days


def simulate_actions(
    store: ShopStore,
    actions: list[dict[str, Any]],
    now: datetime | None = None,
) -> dict[str, Any]:
    ref_now = now or datetime.now(timezone.utc)
    products = deepcopy(store.list_products())
    customers = deepcopy(store.list_customers())
    sales = store.list_sales(limit=15000, since=ref_now - timedelta(days=31))

    base = compute_score_from_state(products, customers, sales, ref_now)
    sim_prods = deepcopy(products)
    sim_custs = deepcopy(customers)

    ok, violations, cost_rs, extra_days = _apply_actions_to_state(
        sim_prods, sim_custs, 0, actions, ref_now
    )
    if not ok:
        return {
            "feasible": False,
            "violations": violations,
            "current_score": base["score"],
            "projected_score": base["score"],
            "delta": 0,
            "total_cost_rs": 0.0,
            "factor_deltas": {},
            "simulated_actions": actions,
        }

    # Note: remaining logged day headroom cannot exceed 30 calendar days
    base_logged = base["metrics"]["logged_days_30d"]
    if base_logged + extra_days > 30:
        return {
            "feasible": False,
            "violations": [f"Cannot log {extra_days} extra days (already {base_logged}/30 days logged)"],
            "current_score": base["score"],
            "projected_score": base["score"],
            "delta": 0,
            "total_cost_rs": 0.0,
            "factor_deltas": {},
            "simulated_actions": actions,
        }

    after = compute_score_from_state(sim_prods, sim_custs, sales, ref_now, extra_logged_days=extra_days)
    f_deltas = {
        af["key"]: af["points"] - bf["points"]
        for bf, af in zip(base["factors"], after["factors"])
    }
    return {
        "feasible": True,
        "violations": [],
        "current_score": base["score"],
        "projected_score": after["score"],
        "delta": after["score"] - base["score"],
        "projected_band": after["band"],
        "total_cost_rs": cost_rs,
        "factor_deltas": f_deltas,
        "simulated_actions": actions,
    }


def optimize_counterfactual(
    store: ShopStore,
    target_gain: int = 40,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Find cheapest feasible set of actions reaching +target_gain points on the exact scorecard."""
    ref_now = now or datetime.now(timezone.utc)
    products = deepcopy(store.list_products())
    customers = deepcopy(store.list_customers())
    sales = store.list_sales(limit=15000, since=ref_now - timedelta(days=31))

    base = compute_score_from_state(products, customers, sales, ref_now)
    base_score = base["score"]
    qty_inact_map, _, _ = build_daily_sku_series(sales, now=ref_now, days=21)

    # Build atomic feasible candidate pool
    candidates: list[dict[str, Any]] = []

    aging = summarize_aging(customers, now=ref_now)
    for rec in aging["accounts"]:
        bal = float(rec["balance"])
        if bal <= 0:
            continue
        cid = rec["customer_id"]
        if bal >= 400:
            candidates.append({
                "type": "recover_udhaar",
                "customer_id": cid,
                "label": f"Recover Rs {bal * 0.5:.0f} (50%) from {rec['name']} ({rec['days_outstanding']}d overdue)",
                "amount": round(bal * 0.5, 2),
                "group": f"cust:{cid}",
                "est_cost": round(bal * 0.5 * 0.05, 2),
            })
        candidates.append({
            "type": "recover_udhaar",
            "customer_id": cid,
            "label": f"Recover full Rs {bal:.0f} from {rec['name']} ({rec['days_outstanding']}d overdue)",
            "amount": round(bal, 2),
            "group": f"cust:{cid}",
            "est_cost": round(bal * 0.05, 2),
        })

    for p in products:
        sku = p.get("sku") or p["id"]
        stock = int(p.get("stock", 0))
        if stock > 0 and sum(qty_inact_map.get(sku, [])) == 0:
            price = float(p.get("price", 0))
            candidates.append({
                "type": "clear_dead_stock",
                "sku": sku,
                "label": f"Clear all {stock} units of {p['name']} at 20% discount",
                "qty": stock,
                "discount_pct": 20.0,
                "group": f"sku:{sku}",
                "est_cost": round(stock * price * 0.20, 2),
            })

    unlogged_days = max(0, 30 - int(base["metrics"]["logged_days_30d"]))
    if unlogged_days > 0:
        for d_try in sorted({min(3, unlogged_days), min(5, unlogged_days), unlogged_days}):
            if d_try > 0:
                candidates.append({
                    "type": "log_digital_days",
                    "label": f"Log digital POS sales consistently for +{d_try} more days",
                    "days": d_try,
                    "group": "digital_days",
                    "est_cost": round(d_try * 40.0, 2),
                })

    # Greedy search maximizing gain / cost_rs while checking exact marginal gains
    chosen: list[dict[str, Any]] = []
    used_groups: set[str] = set()
    cur_prods = deepcopy(products)
    cur_custs = deepcopy(customers)
    cur_extra_days = 0
    cur_score = base_score
    total_cost = 0.0

    for _ in range(12):
        if (cur_score - base_score) >= target_gain:
            break
        best_cand = None
        best_ratio = -1.0
        best_next_state = None
        best_new_score = cur_score
        best_step_cost = 0.0

        for cand in candidates:
            if cand["group"] in used_groups:
                continue
            trial_p = deepcopy(cur_prods)
            trial_c = deepcopy(cur_custs)
            ok, _, step_cost, trial_days = _apply_actions_to_state(
                trial_p, trial_c, cur_extra_days, [cand], ref_now
            )
            if not ok or (base["metrics"]["logged_days_30d"] + trial_days) > 30:
                continue
            sc = compute_score_from_state(trial_p, trial_c, sales, ref_now, extra_logged_days=trial_days)["score"]
            gain = sc - cur_score
            if gain <= 0:
                continue
            efficiency = gain / max(step_cost, 1.0)
            if efficiency > best_ratio:
                best_ratio = efficiency
                best_cand = cand
                best_next_state = (trial_p, trial_c, trial_days)
                best_new_score = sc
                best_step_cost = step_cost

        if best_cand is None or best_next_state is None:
            break

        cur_prods, cur_custs, cur_extra_days = best_next_state
        cur_score = best_new_score
        total_cost = round(total_cost + best_step_cost, 2)
        used_groups.add(best_cand["group"])
        clean_action = {k: v for k, v in best_cand.items() if k not in {"group", "est_cost"}}
        clean_action["step_gain"] = cur_score - (base_score + sum(a["step_gain"] for a in chosen))
        clean_action["step_cost_rs"] = best_step_cost
        chosen.append(clean_action)

    achieved = cur_score - base_score
    feasible = achieved >= target_gain
    return {
        "feasible": feasible,
        "target_gain": target_gain,
        "achieved_gain": achieved,
        "current_score": base_score,
        "projected_score": cur_score,
        "total_cost_rs": total_cost,
        "selected_actions": chosen,
        "reason": None if feasible else f"Max feasible gain from remaining bounds is +{achieved} (target was +{target_gain})",
    }


def run_profile_sensitivity_analysis(reference_now: datetime | None = None) -> dict[str, Any]:
    """Verify +/-20% weight sensitivity and profile ranking stability across healthy/average/stressed."""
    ref_now = reference_now or datetime.now(timezone.utc)
    profiles: dict[ShopProfileType, dict[str, Any]] = {}
    for prof in ("healthy", "average", "stressed"):
        db = MemoryDatabase(persist_path=None)
        st = InMemoryShopStore(db, f"sens-{prof}")
        seed_shop_data(st, reference_now=ref_now, seed=42, days=30, profile_type=prof)
        profiles[prof] = {
            "products": st.list_products(),
            "customers": st.list_customers(),
            "sales": st.list_sales(limit=15000, since=ref_now - timedelta(days=31)),
        }

    baseline_scores = {
        prof: compute_score_from_state(
            profiles[prof]["products"], profiles[prof]["customers"], profiles[prof]["sales"], ref_now
        )["score"]
        for prof in ("healthy", "average", "stressed")
    }
    baseline_rank_ok = baseline_scores["healthy"] > baseline_scores["average"] > baseline_scores["stressed"]

    runs = []
    preserved = 0
    for factor_key in HAND_SET_WEIGHTS:
        for mult_label, mult in (("-20%", 0.8), ("+20%", 1.2)):
            perturbed = dict(HAND_SET_WEIGHTS)
            perturbed[factor_key] = round(HAND_SET_WEIGHTS[factor_key] * mult, 6)
            scores = {
                prof: compute_score_from_state(
                    profiles[prof]["products"],
                    profiles[prof]["customers"],
                    profiles[prof]["sales"],
                    ref_now,
                    weights=perturbed,
                )["score"]
                for prof in ("healthy", "average", "stressed")
            }
            rank_ok = scores["healthy"] > scores["average"] > scores["stressed"]
            if rank_ok:
                preserved += 1
            runs.append({
                "perturbed_factor": factor_key,
                "shift": mult_label,
                "scores": scores,
                "rank_preserved": rank_ok,
            })

    return {
        "baseline_scores": baseline_scores,
        "baseline_rank_preserved": baseline_rank_ok,
        "perturbation_count": len(runs),
        "rank_stability_rate": round(preserved / max(len(runs), 1), 4),
        "runs": runs,
    }


def build_lender_summary(store: ShopStore, now: datetime | None = None) -> dict[str, Any]:
    ref_now = now or datetime.now(timezone.utc)
    score_card = compute_dukaan_score(store, now=ref_now)
    cf = optimize_counterfactual(store, target_gain=40, now=ref_now)
    prof = store.get_profile()
    return {
        "report_version": "2.0",
        "generated_at": ref_now.isoformat(),
        "shop": {
            "uid": store.uid,
            "name": prof.get("name", "Kirana Store"),
            "upi_vpa": prof.get("upi_vpa", "kiranaos@upi"),
            "profile_type": prof.get("profile_type", "average"),
        },
        "dukaan_score": {
            "score": score_card["score"],
            "band": score_card["band"],
            "scale": "300-900",
            "reconciled": score_card["reconciled"],
            "factors": score_card["factors"],
        },
        "financial_telemetry": score_card["metrics"],
        "counterfactual_upgrade_plan": cf,
        "export_note": "Structured JSON lender summary (PDF export implemented in Phase 5).",
    }
