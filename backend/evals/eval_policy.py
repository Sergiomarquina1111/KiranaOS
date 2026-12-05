"""Phase 6: 120-day synthetic inventory policy simulation across 20 seeds and 3 shop profiles.

Compares on identical daily demand streams and supplier lead times:
  (a) baseline rule: stock + in_transit <= reorder_level
  (b) forecast + safety-stock reorder: causal trailing forecast over lead_time + z * error_std * sqrt(lead_time)

Also sweeps uniform safety factor z in [0.5, 0.85, 1.0, 1.28, 1.65, 2.0] on the `average` profile.
"""

from __future__ import annotations

import json
import math
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.forecast import forecast_croston_sba, forecast_ewma  # noqa: E402
from app.services.reorder import Z_BY_ABC  # noqa: E402
from app.services.velocity import classify_velocity_tier  # noqa: E402
from seed.seed_shop import PROFILE_PARAMS, SKU_CATALOG, ShopProfileType, _poisson_approx  # noqa: E402

RESULTS_DIR = ROOT / "evals" / "results"
SEEDS = list(range(100, 120))  # 20 independent random seeds
WARMUP_DAYS = 30
SIM_DAYS = 120
TOTAL_DAYS = WARMUP_DAYS + SIM_DAYS
Z_SWEEP = [0.5, 0.85, 1.0, 1.28, 1.65, 2.0]
LEAD_TIME_DAYS = 2  # Matches ONDC Direct lead_time_days=2 in seed_shop.py


def _generate_demand_streams(
    profile_type: ShopProfileType,
    seed: int,
    reference_now: datetime,
) -> tuple[list[dict[str, Any]], dict[str, list[int]]]:
    """Generate identical 150-day per-SKU demand streams and ABC classes for a seed & profile."""
    params = PROFILE_PARAMS[profile_type]
    rng = random.Random(seed)
    active_items = [item for item in SKU_CATALOG if item[9] > 0]

    # Compute revenue share for ABC assignment from catalog rates (pre-sim property)
    skus: list[dict[str, Any]] = []
    for sku, _, name, cat, _, price, cost, base_stock, reorder, rate, _ in active_items:
        skus.append({
            "sku": sku,
            "name": name,
            "category": cat,
            "price": float(price),
            "cost": float(cost),
            "base_stock": int(base_stock),
            "reorder_level": max(1, int(reorder)),
            "daily_rate": float(rate),
            "lead_time_days": LEAD_TIME_DAYS,
            "rev_weight": float(price) * float(rate),
        })

    total_rev_w = max(sum(s["rev_weight"] for s in skus), 1.0)
    cum = 0.0
    for s in sorted(skus, key=lambda x: x["rev_weight"], reverse=True):
        share = s["rev_weight"] / total_rev_w
        cum += share
        if cum <= 0.70:
            s["abc_class"] = "A"
        elif cum <= 0.90:
            s["abc_class"] = "B"
        else:
            s["abc_class"] = "C"

    demand: dict[str, list[int]] = {s["sku"]: [0] * TOTAL_DAYS for s in skus}
    start_dt = reference_now - timedelta(days=TOTAL_DAYS - 1)

    for t in range(TOTAL_DAYS):
        # Simulate unlogged/walk-in variability identically for both policies:
        # demand still occurs even on busy days, or if skip_day_prob represents zero-POS days,
        # keep store demand realistic using sales_mult and calendar effects.
        day_dt = start_dt + timedelta(days=t)
        day_offset = TOTAL_DAYS - 1 - t
        is_weekend = day_dt.weekday() >= 5
        is_payday = 1 <= day_dt.day <= 5
        is_festival = (day_offset % 30) in {6, 15}

        mult = params["sales_mult"]
        if is_weekend:
            mult *= 1.28
        if is_payday:
            mult *= 1.32
        if is_festival:
            mult *= 1.50
        if params["volatility"] > 0:
            jitter = rng.gauss(1.0, params["volatility"])
            mult *= max(0.35, min(2.2, jitter))

        for s in skus:
            cat_mult = mult * (1.35 if is_festival and s["category"] in {"Biscuits & Snacks", "Beverages", "Dairy & Bread"} else 1.0)
            expected = s["daily_rate"] * cat_mult
            demand[s["sku"]][t] = _poisson_approx(rng, expected)

    return skus, demand


def simulate_policy_run(
    skus: list[dict[str, Any]],
    demand: dict[str, list[int]],
    policy: str,
    profile_mult: float,
    uniform_z: float | None = None,
) -> dict[str, float]:
    """Replay days [WARMUP_DAYS, TOTAL_DAYS) under baseline or forecast+safety policy."""
    stockout_sku_days = 0
    total_sku_days = len(skus) * SIM_DAYS
    total_demanded_units = 0
    total_lost_units = 0
    total_lost_sales_rs = 0.0
    total_inv_value_days = 0.0

    for s in skus:
        sku = s["sku"]
        series = demand[sku]
        reorder_level = s["reorder_level"]
        lead_time = s["lead_time_days"]
        price = s["price"]
        cost = s["cost"]
        rate = s["daily_rate"]

        # Shared starting inventory at start of 120d simulation window (~7 days expected demand)
        stock = max(reorder_level * 2, int(round(rate * profile_mult * 7.0)))
        pending_orders: list[tuple[int, int]] = []  # (arrival_day_t, qty)

        # Pre-compute z for forecast policy
        z = uniform_z if uniform_z is not None else Z_BY_ABC.get(s["abc_class"], 1.28)
        cached_v_class = classify_velocity_tier([float(x) for x in series[:WARMUP_DAYS]])

        for t in range(WARMUP_DAYS, TOTAL_DAYS):
            # 1. Receive arrivals at start of day t
            if pending_orders:
                arrived = sum(q for arr_t, q in pending_orders if arr_t <= t)
                if arrived:
                    stock += arrived
                    pending_orders = [(arr_t, q) for arr_t, q in pending_orders if arr_t > t]

            # 2. Fulfill customer demand from identical stream
            d = series[t]
            total_demanded_units += d
            sold = min(stock, d)
            lost = d - sold
            stock -= sold

            if lost > 0:
                stockout_sku_days += 1
                total_lost_units += lost
                total_lost_sales_rs += lost * price

            total_inv_value_days += stock * cost

            # 3. Causal end-of-day reorder check using ONLY observations up to day t
            in_transit = sum(q for _, q in pending_orders)
            inv_pos = stock + in_transit

            if policy == "baseline":
                if inv_pos <= reorder_level:
                    target = max(reorder_level * 2, reorder_level + 1)
                    order_qty = max(1, target - inv_pos)
                    pending_orders.append((t + lead_time, order_qty))
            elif policy == "forecast_safety":
                if (t - WARMUP_DAYS) % 7 == 0:
                    hist_for_cls = [float(x) for x in series[max(0, t - 59) : t + 1]]
                    cached_v_class = classify_velocity_tier(hist_for_cls)

                hist = [float(x) for x in series[max(0, t - 59) : t + 1]]
                if cached_v_class == "intermittent":
                    preds = forecast_croston_sba(hist, horizon=7)
                else:
                    preds = forecast_ewma(hist, horizon=7, alpha=0.15)

                tail = hist[-30:]
                mean_h = sum(tail) / len(tail)
                err_std = math.sqrt(sum((x - mean_h) ** 2 for x in tail) / len(tail))
                safety_stock = z * err_std * math.sqrt(lead_time)
                lead_demand = sum(preds[:lead_time])
                cycle_demand = sum(preds[:7])
                reorder_point = lead_demand + safety_stock

                if inv_pos <= int(math.ceil(reorder_point)):
                    target = max(int(math.ceil(cycle_demand + safety_stock)), reorder_level)
                    order_qty = max(1, target - inv_pos)
                    pending_orders.append((t + lead_time, order_qty))
            else:
                raise ValueError(f"Unknown policy: {policy}")

    stockout_rate_pct = (stockout_sku_days / max(total_sku_days, 1)) * 100.0
    service_level_pct = ((total_demanded_units - total_lost_units) / max(total_demanded_units, 1)) * 100.0
    avg_inv_value_rs = total_inv_value_days / SIM_DAYS

    return {
        "stockout_rate_pct": stockout_rate_pct,
        "service_level_pct": service_level_pct,
        "avg_inv_value_rs": avg_inv_value_rs,
        "total_lost_sales_rs": total_lost_sales_rs,
        "total_lost_units": float(total_lost_units),
    }


def _mean_ci95(values: list[float]) -> tuple[float, float]:
    n = len(values)
    mean_v = sum(values) / n
    if n < 2:
        return mean_v, 0.0
    var = sum((v - mean_v) ** 2 for v in values) / (n - 1)
    se = math.sqrt(var / n)
    t_crit = float(stats.t.ppf(0.975, df=n - 1))
    return mean_v, t_crit * se


def _summarize_seed_runs(runs: list[dict[str, float]]) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {}
    for key in ("stockout_rate_pct", "service_level_pct", "avg_inv_value_rs", "total_lost_sales_rs", "total_lost_units"):
        vals = [r[key] for r in runs]
        m, ci = _mean_ci95(vals)
        out[key] = {"mean": round(m, 4), "ci95": round(ci, 4)}
    return out


def run_policy_simulation(seeds: list[int] | None = None) -> dict[str, Any]:
    seed_list = seeds if seeds is not None else SEEDS
    ref_now = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)
    profiles: tuple[ShopProfileType, ...] = ("healthy", "average", "stressed")

    profile_results: dict[str, dict[str, Any]] = {}
    z_sweep_runs: dict[float, list[dict[str, float]]] = {z: [] for z in Z_SWEEP}

    for prof in profiles:
        baseline_runs: list[dict[str, float]] = []
        forecast_runs: list[dict[str, float]] = []
        prof_mult = PROFILE_PARAMS[prof]["sales_mult"]

        for sd in seed_list:
            skus, demand = _generate_demand_streams(prof, sd, ref_now)
            baseline_runs.append(simulate_policy_run(skus, demand, "baseline", prof_mult))
            forecast_runs.append(simulate_policy_run(skus, demand, "forecast_safety", prof_mult))

            if prof == "average":
                for z in Z_SWEEP:
                    z_sweep_runs[z].append(
                        simulate_policy_run(skus, demand, "forecast_safety", prof_mult, uniform_z=z)
                    )

        profile_results[prof] = {
            "baseline": _summarize_seed_runs(baseline_runs),
            "forecast_safety": _summarize_seed_runs(forecast_runs),
        }

    z_sweep_summary = {str(z): _summarize_seed_runs(z_sweep_runs[z]) for z in Z_SWEEP}
    return {
        "n_seeds": len(seed_list),
        "seeds": seed_list,
        "warmup_days": WARMUP_DAYS,
        "sim_days": SIM_DAYS,
        "lead_time_days": LEAD_TIME_DAYS,
        "abc_z": Z_BY_ABC,
        "profiles": profile_results,
        "z_sweep_average": z_sweep_summary,
    }


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    report = run_policy_simulation()

    lines = [
        "# Phase 6: 120-Day Inventory Policy Simulation (20 Random Seeds)",
        "",
        f"- **Horizon:** {report['sim_days']} simulated days per run (after {report['warmup_days']}-day warm-up) across `n={report['n_seeds']}` paired seeds (`{report['seeds'][0]}..{report['seeds'][-1]}`)",
        "- **Matched Stream Guarantee:** Both policies see the exact same daily Poisson+calendar demand stream and fixed lead time (`2` days) per `(profile, seed, SKU)`.",
        f"- **Policies:** `(a) baseline`: reorder up to `2*reorder_level` when `stock + in_transit <= reorder_level`; `(b) forecast + safety`: causal EWMA (`alpha=0.15`) / Croston-SBA forecast + ABC safety factor `{report['abc_z']}`.",
        "- **Intervals:** Mean +/- 95% Student-t CI across 20 seeds (`df=19`).",
        "",
        "## Policy Comparison Across Shop Profiles (Mean +/- 95% CI)",
        "",
        "| Profile | Policy | Stockout Rate (% SKU-days) | Service Level (% units) | Avg Inventory Value (Rs) | Total Lost Sales (Rs) |",
        "| --- | --- | --- | --- | --- | --- |",
    ]

    for prof in ("healthy", "average", "stressed"):
        for pol_key, pol_label in (("baseline", "Baseline (`<= reorder_level`)"), ("forecast_safety", "Forecast + Safety Stock")):
            m = report["profiles"][prof][pol_key]
            sr = m["stockout_rate_pct"]
            sl = m["service_level_pct"]
            iv = m["avg_inv_value_rs"]
            ls = m["total_lost_sales_rs"]
            lines.append(
                f"| {prof} | {pol_label} | {sr['mean']:.2f}% +/- {sr['ci95']:.2f}% | "
                f"{sl['mean']:.2f}% +/- {sl['ci95']:.2f}% | Rs {iv['mean']:,.0f} +/- {iv['ci95']:,.0f} | "
                f"Rs {ls['mean']:,.0f} +/- {ls['ci95']:,.0f} |"
            )

    lines.extend([
        "",
        "## Safety-Stock `z` Sweep on `average` Profile (Stockout vs Working Capital Tradeoff, n=20 seeds)",
        "",
        "| Safety Factor `z` | Stockout Rate (% SKU-days) | Service Level (% units) | Avg Inventory Value (Rs) | Total Lost Sales (Rs) |",
        "| ---: | --- | --- | --- | --- |",
    ])
    for z in Z_SWEEP:
        m = report["z_sweep_average"][str(z)]
        sr = m["stockout_rate_pct"]
        sl = m["service_level_pct"]
        iv = m["avg_inv_value_rs"]
        ls = m["total_lost_sales_rs"]
        lines.append(
            f"| `{z:.2f}` | {sr['mean']:.2f}% +/- {sr['ci95']:.2f}% | {sl['mean']:.2f}% +/- {sl['ci95']:.2f}% | "
            f"Rs {iv['mean']:,.0f} +/- {iv['ci95']:,.0f} | Rs {ls['mean']:,.0f} +/- {ls['ci95']:,.0f} |"
        )

    md_text = "\n".join(lines) + "\n"
    (RESULTS_DIR / "policy_latest.md").write_text(md_text, encoding="utf-8")
    (RESULTS_DIR / "policy_eval.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(md_text)


if __name__ == "__main__":
    main()
