"""Phase 6b-fix: Matched-inventory 120-day policy simulation across 20 seeds and 3 shop profiles.

Uses the exact asymmetric-cost model selection from Phase 6b (`eval_forecast.py`):
  - fast: `ewma` (alpha=0.15)
  - medium: `lightgbm` (causal pooled class-level LightGBM retrained on history <= t every 30 days)
  - intermittent: `croston_sba`

Compares on identical daily demand streams and supplier lead times (`lead_time_days=2`):
  - Baseline sweep: `stock + in_transit <= round(m * reorder_level)` for m in [0.6 .. 2.5]
  - Forecast + safety-stock sweep: causal forecast + `z * error_std * sqrt(lead_time)` for z in [0.5 .. 2.0]
    (plus ABC-tiered z: A=1.65, B=1.28, C=1.00)

Outputs both Markdown/JSON tables and `evals/results/policy_tradeoff.png`.
"""

from __future__ import annotations

import json
import math
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.forecast import (  # noqa: E402
    _build_lag_features,
    forecast_croston_sba,
    forecast_ewma,
    train_pooled_lightgbm_models,
)
from app.services.reorder import Z_BY_ABC  # noqa: E402
from app.services.velocity import classify_velocity_tier  # noqa: E402
from seed.seed_shop import PROFILE_PARAMS, SKU_CATALOG, ShopProfileType, _poisson_approx  # noqa: E402

RESULTS_DIR = ROOT / "evals" / "results"
PLOT_PATH = RESULTS_DIR / "policy_tradeoff.png"

SEEDS = list(range(100, 120))  # 20 paired random seeds
WARMUP_DAYS = 30
SIM_DAYS = 120
TOTAL_DAYS = WARMUP_DAYS + SIM_DAYS
LEAD_TIME_DAYS = 2  # Matches ONDC Direct lead_time_days=2 in seed_shop.py

BASELINE_MULTS = [0.6, 0.8, 1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.5]
Z_SWEEP = [0.5, 0.85, 1.0, 1.28, 1.65, 2.0]

ASYMMETRIC_MODEL_MAP = {
    "fast": "ewma (alpha=0.15)",
    "medium": "lightgbm (pooled causal, 30d refit)",
    "intermittent": "croston_sba",
}


def _generate_demand_streams(
    profile_type: ShopProfileType,
    seed: int,
    reference_now: datetime,
) -> tuple[list[dict[str, Any]], dict[str, list[int]]]:
    """Generate identical 150-day per-SKU demand streams and ABC classes for a seed & profile."""
    params = PROFILE_PARAMS[profile_type]
    rng = random.Random(seed)
    active_items = [item for item in SKU_CATALOG if item[9] > 0]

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
        cum += s["rev_weight"] / total_rev_w
        s["abc_class"] = "A" if cum <= 0.70 else ("B" if cum <= 0.90 else "C")

    demand: dict[str, list[int]] = {s["sku"]: [0] * TOTAL_DAYS for s in skus}
    start_dt = reference_now - timedelta(days=TOTAL_DAYS - 1)

    for t in range(TOTAL_DAYS):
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
            demand[s["sku"]][t] = _poisson_approx(rng, s["daily_rate"] * cat_mult)

    return skus, demand


def _precompute_causal_forecasts(
    skus: list[dict[str, Any]],
    demand: dict[str, list[int]],
    reference_now: datetime,
) -> dict[str, tuple[list[float], list[float], list[float]]]:
    """Precompute strictly causal daily (lead_demand, cycle_demand, err_std) across days [30..149].

    Forecasts depend solely on identical observed demand[:t+1] (never on safety factor `z`),
    so we can compute pooled causal LightGBM (`medium`), `ewma` (`fast`), and `croston_sba`
    (`intermittent`) once per `(profile, seed)` and replay across all `z` values cleanly.
    """
    start_date = (reference_now - timedelta(days=TOTAL_DAYS - 1)).date()
    all_dates = [start_date + timedelta(days=i) for i in range(TOTAL_DAYS)]
    ref_date = all_dates[-1]

    sku_list = [s["sku"] for s in skus]
    float_series = {sku: [float(x) for x in demand[sku]] for sku in sku_list}

    lead_arr: dict[str, list[float]] = {sku: [0.0] * SIM_DAYS for sku in sku_list}
    cycle_arr: dict[str, list[float]] = {sku: [0.0] * SIM_DAYS for sku in sku_list}
    std_arr: dict[str, list[float]] = {sku: [0.0] * SIM_DAYS for sku in sku_list}

    # Causal rolling LightGBM models refitted every 30 days on history strictly <= t
    med_booster = None
    sku_classes: dict[str, str] = {}

    for t in range(WARMUP_DAYS, TOTAL_DAYS):
        sim_idx = t - WARMUP_DAYS
        if sim_idx % 30 == 0:
            sku_classes = {
                sku: classify_velocity_tier(float_series[sku][max(0, t - 59) : t + 1])
                for sku in sku_list
            }
            train_slice = {
                sku: float_series[sku][:t]
                for sku in sku_list
                if sku_classes[sku] == "medium"
            }
            if train_slice:
                fitted = train_pooled_lightgbm_models(
                    train_slice,
                    all_dates[:t],
                    sku_classes,
                    ref_date,
                )
                med_booster = fitted.get("medium")
            else:
                med_booster = None
        elif sim_idx % 7 == 0:
            sku_classes = {
                sku: classify_velocity_tier(float_series[sku][max(0, t - 59) : t + 1])
                for sku in sku_list
            }

        med_skus: list[str] = []
        for sku in sku_list:
            hist = float_series[sku][max(0, t - 59) : t + 1]
            tail = hist[-30:]
            mean_h = sum(tail) / len(tail)
            std_arr[sku][sim_idx] = math.sqrt(sum((x - mean_h) ** 2 for x in tail) / len(tail))

            cls = sku_classes[sku]
            if cls == "intermittent":
                preds = forecast_croston_sba(hist, horizon=7)
                lead_arr[sku][sim_idx] = sum(preds[:LEAD_TIME_DAYS])
                cycle_arr[sku][sim_idx] = sum(preds[:7])
            elif cls == "fast" or med_booster is None:
                preds = forecast_ewma(hist, horizon=7, alpha=0.15)
                lead_arr[sku][sim_idx] = sum(preds[:LEAD_TIME_DAYS])
                cycle_arr[sku][sim_idx] = sum(preds[:7])
            else:
                med_skus.append(sku)

        # Batched recursive 7-step LightGBM prediction across medium SKUs at day t
        if med_skus and med_booster is not None:
            hist_end_idx = t + 1
            hist_date = all_dates[t]
            bufs = [list(float_series[sku][max(0, t - 59) : hist_end_idx]) for sku in med_skus]
            priors = [
                sum(buf[:14]) / 14.0 if len(buf) >= 14 else (sum(buf) / max(len(buf), 1))
                for buf in bufs
            ]
            preds_by_sku = [[] for _ in med_skus]
            for h in range(1, 8):
                fut_date = hist_date + timedelta(days=h)
                X_batch = [
                    _build_lag_features(bufs[k], len(bufs[k]), fut_date, ref_date) + [priors[k]]
                    for k in range(len(med_skus))
                ]
                raw_preds = med_booster.predict(np.asarray(X_batch, dtype=np.float32))
                for k, rp in enumerate(raw_preds):
                    val = round(max(0.0, float(rp)), 3)
                    bufs[k].append(val)
                    preds_by_sku[k].append(val)

            for k, sku in enumerate(med_skus):
                p = preds_by_sku[k]
                lead_arr[sku][sim_idx] = sum(p[:LEAD_TIME_DAYS])
                cycle_arr[sku][sim_idx] = sum(p[:7])

    return {sku: (lead_arr[sku], cycle_arr[sku], std_arr[sku]) for sku in sku_list}


def simulate_policy_run(
    skus: list[dict[str, Any]],
    demand: dict[str, list[int]],
    policy: str,
    profile_mult: float,
    baseline_mult: float = 1.0,
    uniform_z: float | None = None,
    precomputed_forecasts: dict[str, tuple[list[float], list[float], list[float]]] | None = None,
) -> dict[str, float]:
    """Replay days [WARMUP_DAYS, TOTAL_DAYS) under baseline(m) or forecast+safety(z)."""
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
        pending_orders: list[tuple[int, int]] = []

        eff_rol = max(1, int(round(reorder_level * baseline_mult)))
        z = uniform_z if uniform_z is not None else Z_BY_ABC.get(s["abc_class"], 1.28)
        lead_f, cycle_f, std_f = (
            precomputed_forecasts[sku] if precomputed_forecasts is not None else ([], [], [])
        )

        for t in range(WARMUP_DAYS, TOTAL_DAYS):
            sim_idx = t - WARMUP_DAYS
            if pending_orders:
                arrived = sum(q for arr_t, q in pending_orders if arr_t <= t)
                if arrived:
                    stock += arrived
                    pending_orders = [(arr_t, q) for arr_t, q in pending_orders if arr_t > t]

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

            in_transit = sum(q for _, q in pending_orders)
            inv_pos = stock + in_transit

            if policy == "baseline":
                if inv_pos <= eff_rol:
                    target = max(eff_rol * 2, eff_rol + 1)
                    order_qty = max(1, target - inv_pos)
                    pending_orders.append((t + lead_time, order_qty))
            elif policy == "forecast_safety":
                safety_stock = z * std_f[sim_idx] * math.sqrt(lead_time)
                reorder_point = lead_f[sim_idx] + safety_stock
                if inv_pos <= int(math.ceil(reorder_point)):
                    target = max(int(math.ceil(cycle_f[sim_idx] + safety_stock)), reorder_level)
                    order_qty = max(1, target - inv_pos)
                    pending_orders.append((t + lead_time, order_qty))
            else:
                raise ValueError(f"Unknown policy: {policy}")

    return {
        "stockout_rate_pct": (stockout_sku_days / max(total_sku_days, 1)) * 100.0,
        "service_level_pct": ((total_demanded_units - total_lost_units) / max(total_demanded_units, 1)) * 100.0,
        "avg_inv_value_rs": total_inv_value_days / SIM_DAYS,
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


def _interpolate_y_at_x(curve_xy: list[tuple[float, float]], x_target: float) -> float | None:
    pts = sorted(curve_xy, key=lambda p: p[0])
    if len(pts) < 2 or x_target < pts[0][0] or x_target > pts[-1][0]:
        return None
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        if x0 <= x_target <= x1:
            if abs(x1 - x0) < 1e-9:
                return (y0 + y1) / 2.0
            frac = (x_target - x0) / (x1 - x0)
            return y0 + frac * (y1 - y0)
    return None


def _compute_matched_inventory_table(
    baseline_sweep: dict[str, dict[str, Any]],
    forecast_sweep: dict[str, dict[str, Any]],
) -> tuple[list[dict[str, Any]], str]:
    base_lost_curve = [
        (baseline_sweep[str(m)]["avg_inv_value_rs"]["mean"], baseline_sweep[str(m)]["total_lost_sales_rs"]["mean"])
        for m in BASELINE_MULTS
    ]
    base_so_curve = [
        (baseline_sweep[str(m)]["avg_inv_value_rs"]["mean"], baseline_sweep[str(m)]["stockout_rate_pct"]["mean"])
        for m in BASELINE_MULTS
    ]

    rows: list[dict[str, Any]] = []
    for z in Z_SWEEP:
        fm = forecast_sweep[str(z)]
        inv = fm["avg_inv_value_rs"]["mean"]
        f_lost = fm["total_lost_sales_rs"]["mean"]
        f_so = fm["stockout_rate_pct"]["mean"]
        b_lost = _interpolate_y_at_x(base_lost_curve, inv)
        b_so = _interpolate_y_at_x(base_so_curve, inv)
        rows.append({
            "z": z,
            "avg_inv_rs": round(inv, 1),
            "forecast_lost_rs": round(f_lost, 1),
            "baseline_interp_lost_rs": round(b_lost, 1) if b_lost is not None else None,
            "lost_diff_rs": round(f_lost - b_lost, 1) if b_lost is not None else None,
            "forecast_stockout_pct": round(f_so, 3),
            "baseline_interp_stockout_pct": round(b_so, 3) if b_so is not None else None,
            "stockout_diff_pp": round(f_so - b_so, 3) if b_so is not None else None,
        })

    in_range = [r for r in rows if r["lost_diff_rs"] is not None]
    if not in_range:
        base_min = min(x for x, _ in base_lost_curve)
        base_max = max(x for x, _ in base_lost_curve)
        return rows, f"No overlapping inventory range (`baseline` Rs {base_min:,.0f}..{base_max:,.0f})."

    f_wins = [r for r in in_range if r["lost_diff_rs"] < 0]
    b_wins = [r for r in in_range if r["lost_diff_rs"] > 0]
    inv_lo = in_range[0]["avg_inv_rs"]
    inv_hi = in_range[-1]["avg_inv_rs"]

    if len(f_wins) == len(in_range):
        verdict = (
            f"Forecast dominates baseline at all {len(in_range)} matched inventory levels "
            f"(Rs {inv_lo:,.0f}..{inv_hi:,.0f}), reducing lost sales by "
            f"Rs {min(-r['lost_diff_rs'] for r in in_range):,.0f}..{max(-r['lost_diff_rs'] for r in in_range):,.0f}."
        )
    elif len(b_wins) == len(in_range):
        verdict = (
            f"Baseline matches or beats forecast at all {len(in_range)} matched inventory levels "
            f"(Rs {inv_lo:,.0f}..{inv_hi:,.0f}; forecast lost sales are "
            f"+Rs {min(r['lost_diff_rs'] for r in in_range):,.0f}..+{max(r['lost_diff_rs'] for r in in_range):,.0f} higher)."
        )
    else:
        f_range = f"Rs {min(r['avg_inv_rs'] for r in f_wins):,.0f}..{max(r['avg_inv_rs'] for r in f_wins):,.0f}"
        b_range = f"Rs {min(r['avg_inv_rs'] for r in b_wins):,.0f}..{max(r['avg_inv_rs'] for r in b_wins):,.0f}"
        verdict = (
            f"Mixed crossover across matched inventory: Forecast beats baseline at {len(f_wins)}/{len(in_range)} "
            f"points ({f_range}), while scaled baseline beats forecast at {len(b_wins)}/{len(in_range)} points ({b_range})."
        )
    return rows, verdict


def _save_tradeoff_plot(report: dict[str, Any], out_path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter

    fig, axes = plt.subplots(1, 3, figsize=(15.5, 5.0), dpi=160)
    profiles: tuple[ShopProfileType, ...] = ("healthy", "average", "stressed")

    for ax, prof in zip(axes, profiles):
        b_sweep = report["baseline_sweep"][prof]
        f_sweep = report["forecast_sweep"][prof]
        f_abc = report["profiles"][prof]["forecast_safety"]

        bx = [b_sweep[str(m)]["avg_inv_value_rs"]["mean"] for m in BASELINE_MULTS]
        by = [b_sweep[str(m)]["total_lost_sales_rs"]["mean"] for m in BASELINE_MULTS]
        by_err = [b_sweep[str(m)]["total_lost_sales_rs"]["ci95"] for m in BASELINE_MULTS]

        fx = [f_sweep[str(z)]["avg_inv_value_rs"]["mean"] for z in Z_SWEEP]
        fy = [f_sweep[str(z)]["total_lost_sales_rs"]["mean"] for z in Z_SWEEP]
        fy_err = [f_sweep[str(z)]["total_lost_sales_rs"]["ci95"] for z in Z_SWEEP]

        ax.errorbar(
            bx,
            by,
            yerr=by_err,
            fmt="o--",
            color="#D97706",
            linewidth=2.0,
            markersize=5,
            capsize=3,
            label="Baseline (m x reorder_level)",
        )
        ax.errorbar(
            fx,
            fy,
            yerr=fy_err,
            fmt="s-",
            color="#0F766E",
            linewidth=2.2,
            markersize=5,
            capsize=3,
            label="Forecast + Safety (z)",
        )

        # Mark default 1.0x baseline and ABC forecast point cleanly
        b1_x = b_sweep["1.0"]["avg_inv_value_rs"]["mean"]
        b1_y = b_sweep["1.0"]["total_lost_sales_rs"]["mean"]
        ax.scatter([b1_x], [b1_y], color="#B45309", s=70, zorder=5)
        ax.annotate("1.0x", (b1_x, b1_y), textcoords="offset points", xytext=(5, 6), fontsize=8, color="#92400E")

        for idx_m in (0, len(BASELINE_MULTS) - 1):
            m_val = BASELINE_MULTS[idx_m]
            ax.annotate(f"{m_val}x", (bx[idx_m], by[idx_m]), textcoords="offset points", xytext=(4, 4), fontsize=7.5, color="#B45309")

        abc_x = f_abc["avg_inv_value_rs"]["mean"]
        abc_y = f_abc["total_lost_sales_rs"]["mean"]
        ax.scatter([abc_x], [abc_y], marker="*", color="#115E59", s=130, zorder=6, label="Forecast (ABC z)")

        for idx_z in (0, 3, len(Z_SWEEP) - 1):
            z_val = Z_SWEEP[idx_z]
            ax.annotate(f"z={z_val}", (fx[idx_z], fy[idx_z]), textcoords="offset points", xytext=(-18, -12), fontsize=7.5, color="#0F766E")

        ax.set_title(f"{prof.capitalize()} Shop (20 seeds, 120d)", fontsize=11, fontweight="bold")
        ax.set_xlabel("Avg Inventory Value Held (Rs)", fontsize=9.5)
        if prof == "healthy":
            ax.set_ylabel("Total Lost Sales over 120d (Rs)", fontsize=9.5)
        ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{int(x/1000)}k"))
        ax.yaxis.set_major_formatter(FuncFormatter(lambda y, _: f"{int(y/1000)}k"))
        ax.grid(True, linestyle=":", alpha=0.5)
        ax.legend(fontsize=8, loc="upper right")

    fig.suptitle(
        "Matched-Inventory Frontier: Lost Sales vs Working Capital Held (EWMA fast / LightGBM medium / Croston intermittent)",
        fontsize=12,
        fontweight="bold",
        y=0.99,
    )
    plt.tight_layout(rect=[0, 0, 1, 0.94])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def run_policy_simulation(seeds: list[int] | None = None) -> dict[str, Any]:
    seed_list = seeds if seeds is not None else SEEDS
    ref_now = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)
    profiles: tuple[ShopProfileType, ...] = ("healthy", "average", "stressed")

    profile_results: dict[str, dict[str, Any]] = {}
    baseline_sweep: dict[str, dict[str, Any]] = {}
    forecast_sweep: dict[str, dict[str, Any]] = {}
    matched_inventory: dict[str, Any] = {}

    for prof in profiles:
        prof_mult = PROFILE_PARAMS[prof]["sales_mult"]
        b_runs_by_m: dict[float, list[dict[str, float]]] = {m: [] for m in BASELINE_MULTS}
        f_runs_by_z: dict[float, list[dict[str, float]]] = {z: [] for z in Z_SWEEP}
        f_abc_runs: list[dict[str, float]] = []

        for sd in seed_list:
            skus, demand = _generate_demand_streams(prof, sd, ref_now)
            precomp = _precompute_causal_forecasts(skus, demand, ref_now)

            for m in BASELINE_MULTS:
                b_runs_by_m[m].append(
                    simulate_policy_run(skus, demand, "baseline", prof_mult, baseline_mult=m)
                )

            f_abc_runs.append(
                simulate_policy_run(
                    skus, demand, "forecast_safety", prof_mult, uniform_z=None, precomputed_forecasts=precomp
                )
            )
            for z in Z_SWEEP:
                f_runs_by_z[z].append(
                    simulate_policy_run(
                        skus, demand, "forecast_safety", prof_mult, uniform_z=z, precomputed_forecasts=precomp
                    )
                )

        b_sum = {str(m): _summarize_seed_runs(b_runs_by_m[m]) for m in BASELINE_MULTS}
        f_sum = {str(z): _summarize_seed_runs(f_runs_by_z[z]) for z in Z_SWEEP}
        baseline_sweep[prof] = b_sum
        forecast_sweep[prof] = f_sum
        profile_results[prof] = {
            "baseline": b_sum["1.0"],
            "forecast_safety": _summarize_seed_runs(f_abc_runs),
        }
        rows, verdict = _compute_matched_inventory_table(b_sum, f_sum)
        matched_inventory[prof] = {"rows": rows, "verdict": verdict}

    return {
        "n_seeds": len(seed_list),
        "seeds": seed_list,
        "warmup_days": WARMUP_DAYS,
        "sim_days": SIM_DAYS,
        "lead_time_days": LEAD_TIME_DAYS,
        "forecast_models_by_class": ASYMMETRIC_MODEL_MAP,
        "abc_z": Z_BY_ABC,
        "baseline_mults": BASELINE_MULTS,
        "z_sweep_values": Z_SWEEP,
        "profiles": profile_results,
        "baseline_sweep": baseline_sweep,
        "forecast_sweep": forecast_sweep,
        "z_sweep_average": forecast_sweep["average"],
        "matched_inventory": matched_inventory,
        "plot_path": "backend/evals/results/policy_tradeoff.png",
    }


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    report = run_policy_simulation()
    _save_tradeoff_plot(report, PLOT_PATH)

    lines = [
        "# Phase 6b-fix: 120-Day Matched-Inventory Policy Simulation (20 Random Seeds)",
        "",
        f"- **Horizon:** {report['sim_days']} simulated days per run (after {report['warmup_days']}-day warm-up) across `n={report['n_seeds']}` paired seeds (`{report['seeds'][0]}..{report['seeds'][-1]}`)",
        "- **Matched Stream Guarantee:** Baseline (`m x reorder_level`) and Forecast + Safety (`z`) see identical daily Poisson+calendar demand streams and fixed lead time (`2` days) per `(profile, seed, SKU)`.",
        f"- **Asymmetric-Cost Forecast Models Used (`fast` / `medium` / `intermittent`):** `fast={ASYMMETRIC_MODEL_MAP['fast']}`, `medium={ASYMMETRIC_MODEL_MAP['medium']}`, `intermittent={ASYMMETRIC_MODEL_MAP['intermittent']}` (confirmed matching Phase 6b `3:1` asymmetric stockout-cost selection in `forecast_latest.md`).",
        f"- **Sweeps:** Baseline multiplier `m` in `{BASELINE_MULTS}`; Forecast safety factor `z` in `{Z_SWEEP}` (plus ABC-tiered `z={report['abc_z']}`).",
        f"- **Tradeoff Plot:** `{report['plot_path']}`",
        "- **Intervals:** Mean +/- 95% Student-t CI across 20 seeds (`df=19`).",
        "",
        "## 1. Default Policy Snapshot (`1.0x` Baseline vs Forecast + ABC Safety Stock)",
        "",
        "| Profile | Policy | Stockout Rate (% SKU-days) | Service Level (% units) | Avg Inventory Value (Rs) | Total Lost Sales (Rs) |",
        "| --- | --- | --- | --- | --- | --- |",
    ]

    for prof in ("healthy", "average", "stressed"):
        for pol_key, pol_label in (("baseline", "Baseline (`1.0x reorder_level`)"), ("forecast_safety", "Forecast + ABC Safety")):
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
        "## 2. Matched-Inventory Frontier Comparison (Interpolated Baseline vs Forecast at Equal Avg Inventory Held)",
        "",
    ])
    for prof in ("healthy", "average", "stressed"):
        mi = report["matched_inventory"][prof]
        lines.append(f"### `{prof}` profile")
        lines.append(f"- **Empirical Finding:** {mi['verdict']}")
        lines.append("")
        lines.append("| Forecast `z` | Matched Avg Inv (Rs) | Forecast Lost Sales (Rs) | Interp. Baseline Lost Sales (Rs) | Delta (Forecast - Baseline) | Forecast Stockout % | Interp. Baseline Stockout % |")
        lines.append("| ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
        for r in mi["rows"]:
            b_lost_s = f"Rs {r['baseline_interp_lost_rs']:,.0f}" if r["baseline_interp_lost_rs"] is not None else "out of range"
            diff_s = f"{r['lost_diff_rs']:+,.0f}" if r["lost_diff_rs"] is not None else "n/a"
            b_so_s = f"{r['baseline_interp_stockout_pct']:.2f}%" if r["baseline_interp_stockout_pct"] is not None else "n/a"
            lines.append(
                f"| `{r['z']:.2f}` | Rs {r['avg_inv_rs']:,.0f} | Rs {r['forecast_lost_rs']:,.0f} | {b_lost_s} | {diff_s} | {r['forecast_stockout_pct']:.2f}% | {b_so_s} |"
            )
        lines.append("")

    lines.extend([
        "## 3. Full Policy Curves Across Profiles (Mean +/- 95% CI, n=20 seeds)",
        "",
        "| Profile | Policy / Setting | Avg Inventory Value (Rs) | Total Lost Sales (Rs) | Stockout Rate (% SKU-days) | Service Level (% units) |",
        "| --- | --- | --- | --- | --- | --- |",
    ])
    for prof in ("healthy", "average", "stressed"):
        for mult in BASELINE_MULTS:
            m = report["baseline_sweep"][prof][str(mult)]
            iv, ls, sr, sl = m["avg_inv_value_rs"], m["total_lost_sales_rs"], m["stockout_rate_pct"], m["service_level_pct"]
            lines.append(
                f"| {prof} | Baseline `{mult:.2f}x` | Rs {iv['mean']:,.0f} +/- {iv['ci95']:,.0f} | Rs {ls['mean']:,.0f} +/- {ls['ci95']:,.0f} | "
                f"{sr['mean']:.2f}% +/- {sr['ci95']:.2f}% | {sl['mean']:.2f}% +/- {sl['ci95']:.2f}% |"
            )
        for z in Z_SWEEP:
            m = report["forecast_sweep"][prof][str(z)]
            iv, ls, sr, sl = m["avg_inv_value_rs"], m["total_lost_sales_rs"], m["stockout_rate_pct"], m["service_level_pct"]
            lines.append(
                f"| {prof} | Forecast `z={z:.2f}` | Rs {iv['mean']:,.0f} +/- {iv['ci95']:,.0f} | Rs {ls['mean']:,.0f} +/- {ls['ci95']:,.0f} | "
                f"{sr['mean']:.2f}% +/- {sr['ci95']:.2f}% | {sl['mean']:.2f}% +/- {sl['ci95']:.2f}% |"
            )

    md_text = "\n".join(lines) + "\n"
    (RESULTS_DIR / "policy_latest.md").write_text(md_text, encoding="utf-8")
    (RESULTS_DIR / "policy_eval.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(md_text)


if __name__ == "__main__":
    main()
