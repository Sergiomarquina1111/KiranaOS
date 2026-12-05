"""Multi-model SKU demand forecasting + leak-free rolling-origin backtesting.

Models:
- naive_seasonal (7-day seasonal naive)
- ewma (exponentially weighted moving average)
- holt_winters (damped additive seasonal Holt-Winters, period=7)
- croston_sba (Syntetos-Boylan approximation for intermittent demand)
- lightgbm (recursive direct/lagged LightGBM regressor using strictly past features <= cutoff)
"""

from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone
from typing import Any

import lightgbm as lgb
import numpy as np

from app.core.tenancy import ShopStore
from app.services.velocity import (
    VelocityClass,
    build_daily_sku_series,
    classify_velocity_tier,
)

MODEL_NAMES = (
    "naive_seasonal",
    "ewma",
    "holt_winters",
    "croston_sba",
    "lightgbm",
)


def is_payday_date(d: date) -> int:
    return 1 if 1 <= d.day <= 5 else 0


def is_festival_offset(d: date, reference_date: date) -> int:
    offset = max(0, (reference_date - d).days)
    return 1 if (offset % 30) in {6, 15} else 0


def forecast_naive_seasonal(history: list[float], horizon: int = 7) -> list[float]:
    if not history:
        return [0.0] * horizon
    if len(history) < 7:
        mean_val = sum(history) / len(history)
        return [round(max(0.0, mean_val), 3)] * horizon
    return [round(max(0.0, float(history[-7 + (h % 7)])), 3) for h in range(horizon)]


def forecast_ewma(history: list[float], horizon: int = 7, alpha: float = 0.25) -> list[float]:
    if not history:
        return [0.0] * horizon
    level = float(history[0])
    for val in history[1:]:
        level = alpha * float(val) + (1.0 - alpha) * level
    pred = round(max(0.0, level), 3)
    return [pred] * horizon


def forecast_holt_winters(
    history: list[float],
    horizon: int = 7,
    alpha: float = 0.25,
    beta: float = 0.05,
    gamma: float = 0.20,
    period: int = 7,
) -> list[float]:
    n = len(history)
    if n < period * 2:
        return forecast_ewma(history, horizon=horizon, alpha=alpha)

    first_season_mean = max(0.01, sum(history[:period]) / period)
    seasonals = [history[i] - first_season_mean for i in range(period)]
    level = first_season_mean
    trend = (sum(history[period : 2 * period]) - sum(history[:period])) / (period * period)

    for i in range(period, n):
        val = float(history[i])
        last_level = level
        s_prev = seasonals[i % period]
        level = alpha * (val - s_prev) + (1.0 - alpha) * (level + trend)
        trend = beta * (level - last_level) + (1.0 - beta) * trend
        seasonals[i % period] = gamma * (val - level) + (1.0 - gamma) * s_prev

    # Damp trend slightly to avoid multi-step explosion on noisy SKUs
    preds: list[float] = []
    for h in range(1, horizon + 1):
        s_idx = (n + h - 1) % period
        val = max(0.0, level + (0.5 ** h) * trend * h + seasonals[s_idx])
        preds.append(round(val, 3))
    return preds


def forecast_croston_sba(history: list[float], horizon: int = 7, alpha: float = 0.15) -> list[float]:
    if not history:
        return [0.0] * horizon
    nonzero = [v for v in history if v > 0]
    if not nonzero:
        return [0.0] * horizon

    z = float(nonzero[0])
    p = 1.0
    q = 1
    started = False
    for y in history:
        if y > 0:
            if not started:
                z = float(y)
                p = float(q)
                started = True
            else:
                z = alpha * float(y) + (1.0 - alpha) * z
                p = alpha * float(q) + (1.0 - alpha) * p
            q = 1
        else:
            q += 1

    # Syntetos-Boylan bias correction (1 - alpha / 2)
    rate = max(0.0, (1.0 - alpha / 2.0) * (z / max(p, 1.0)))
    return [round(rate, 3)] * horizon


def _build_lag_features(
    buf: list[float],
    t_idx: int,
    d: date,
    ref_date: date,
) -> list[float]:
    """Build strictly causal features at index `t_idx` looking ONLY at `buf[:t_idx]`."""
    lag1 = buf[t_idx - 1] if t_idx >= 1 else 0.0
    lag7 = buf[t_idx - 7] if t_idx >= 7 else lag1
    w7 = buf[max(0, t_idx - 7) : t_idx]
    w14 = buf[max(0, t_idx - 14) : t_idx]
    roll_mean_7 = sum(w7) / len(w7) if w7 else 0.0
    roll_mean_14 = sum(w14) / len(w14) if w14 else roll_mean_7
    if len(w7) >= 2:
        m = roll_mean_7
        roll_std_7 = math.sqrt(sum((x - m) ** 2 for x in w7) / len(w7))
    else:
        roll_std_7 = 0.0
    nonzero_14 = (sum(1 for x in w14 if x > 0) / len(w14)) if w14 else 0.0
    return [
        lag1,
        lag7,
        roll_mean_7,
        roll_mean_14,
        roll_std_7,
        nonzero_14,
        float(d.weekday()),
        1.0 if d.weekday() >= 5 else 0.0,
        float(is_payday_date(d)),
        float(is_festival_offset(d, ref_date)),
    ]


def forecast_lightgbm_single(
    history: list[float],
    hist_dates: list[date],
    horizon: int = 7,
    ref_date: date | None = None,
) -> list[float]:
    """Train LightGBM strictly on `history` <= cutoff and step recursively for `horizon` days."""
    if len(history) < 21 or sum(history) <= 0:
        return forecast_ewma(history, horizon=horizon)

    r_date = ref_date or hist_dates[-1]
    X_rows: list[list[float]] = []
    y_rows: list[float] = []
    start_t = 14
    for t in range(start_t, len(history)):
        X_rows.append(_build_lag_features(history, t, hist_dates[t], r_date))
        y_rows.append(float(history[t]))

    X = np.asarray(X_rows, dtype=np.float32)
    y = np.asarray(y_rows, dtype=np.float32)
    dataset = lgb.Dataset(X, label=y, free_raw_data=True)
    params = {
        "objective": "regression",
        "learning_rate": 0.08,
        "num_leaves": 15,
        "min_data_in_leaf": 5,
        "bagging_fraction": 0.9,
        "bagging_freq": 1,
        "seed": 42,
        "deterministic": True,
        "verbose": -1,
    }
    booster = lgb.train(params, dataset, num_boost_round=40)

    buf = list(history)
    preds: list[float] = []
    last_date = hist_dates[-1]
    for h in range(1, horizon + 1):
        fut_date = last_date + timedelta(days=h)
        feats = _build_lag_features(buf, len(buf), fut_date, r_date)
        pred = float(booster.predict(np.asarray([feats], dtype=np.float32))[0])
        pred = round(max(0.0, pred), 3)
        preds.append(pred)
        buf.append(pred)
    return preds


def train_pooled_lightgbm_models(
    train_series_by_sku: dict[str, list[float]],
    hist_dates: list[date],
    sku_classes: dict[str, VelocityClass],
    ref_date: date,
) -> dict[VelocityClass, lgb.Booster]:
    """Fit pooled class-level LightGBM boosters using strictly <= cutoff training slice."""
    buckets_X: dict[VelocityClass, list[list[float]]] = {"fast": [], "medium": [], "intermittent": []}
    buckets_y: dict[VelocityClass, list[float]] = {"fast": [], "medium": [], "intermittent": []}

    for sku, hist in train_series_by_sku.items():
        cls = sku_classes.get(sku, "medium")
        if len(hist) <= 14:
            continue
        sku_prior = sum(hist[:14]) / 14.0
        for t in range(14, len(hist)):
            feats = _build_lag_features(hist, t, hist_dates[t], ref_date) + [sku_prior]
            buckets_X[cls].append(feats)
            buckets_y[cls].append(float(hist[t]))

    fitted: dict[VelocityClass, lgb.Booster] = {}
    for cls, X_list in buckets_X.items():
        if len(X_list) < 20:
            continue
        dataset = lgb.Dataset(
            np.asarray(X_list, dtype=np.float32),
            label=np.asarray(buckets_y[cls], dtype=np.float32),
            free_raw_data=True,
        )
        params = {
            "objective": "regression",
            "learning_rate": 0.07,
            "num_leaves": 15,
            "min_data_in_leaf": 8,
            "bagging_fraction": 0.9,
            "bagging_freq": 1,
            "feature_fraction": 0.9,
            "seed": 42,
            "deterministic": True,
            "verbose": -1,
        }
        fitted[cls] = lgb.train(params, dataset, num_boost_round=60)
    return fitted


def predict_with_pooled_lightgbm(
    model: lgb.Booster | None,
    history: list[float],
    hist_dates: list[date],
    horizon: int,
    ref_date: date,
) -> list[float]:
    if model is None or len(history) < 14:
        return forecast_ewma(history, horizon=horizon)
    sku_prior = sum(history[:14]) / 14.0
    buf = list(history)
    preds: list[float] = []
    last_date = hist_dates[-1]
    for h in range(1, horizon + 1):
        fut_date = last_date + timedelta(days=h)
        feats = _build_lag_features(buf, len(buf), fut_date, ref_date) + [sku_prior]
        pred = round(max(0.0, float(model.predict(np.asarray([feats], dtype=np.float32))[0])), 3)
        preds.append(pred)
        buf.append(pred)
    return preds


def _predict_statistical(
    model_name: str,
    history: list[float],
    horizon: int = 7,
    ewma_alpha: float = 0.25,
    hw_alpha: float = 0.25,
) -> list[float]:
    if model_name == "naive_seasonal":
        return forecast_naive_seasonal(history, horizon=horizon)
    if model_name == "ewma":
        return forecast_ewma(history, horizon=horizon, alpha=ewma_alpha)
    if model_name == "holt_winters":
        return forecast_holt_winters(history, horizon=horizon, alpha=hw_alpha)
    if model_name == "croston_sba":
        return forecast_croston_sba(history, horizon=horizon)
    raise ValueError(f"Unknown statistical model '{model_name}'")


def _compute_forecast_metrics(
    records: list[dict[str, Any]],
    under_penalty: float = 3.0,
    over_penalty: float = 1.0,
) -> dict[str, Any]:
    if not records:
        return {
            "n_windows": 0,
            "wape": 0.0,
            "asym_cost": 0.0,
            "mape_nonzero": None,
            "mape_n": 0,
            "bias": 0.0,
            "stockout_precision": 0.0,
            "stockout_recall": 0.0,
        }

    abs_err = 0.0
    asym_err = 0.0
    signed_err = 0.0
    sum_actual = 0.0
    ape_vals: list[float] = []

    tp = 0
    fp = 0
    fn = 0

    for rec in records:
        actuals = rec["actuals"]
        preds = rec["preds"]
        for y, yhat in zip(actuals, preds):
            diff = y - yhat
            abs_err += abs(diff)
            asym_err += (under_penalty * diff) if diff > 0 else (over_penalty * (-diff))
            signed_err += yhat - y
            sum_actual += y
            if y > 0:
                ape_vals.append(abs(diff) / y)

        opening_stock = rec["opening_stock"]
        actual_stockout = sum(actuals) >= opening_stock
        pred_alert = sum(preds) >= opening_stock
        if pred_alert and actual_stockout:
            tp += 1
        elif pred_alert and not actual_stockout:
            fp += 1
        elif not pred_alert and actual_stockout:
            fn += 1

    wape = round(abs_err / max(sum_actual, 1e-6), 4) if sum_actual > 0 else (0.0 if abs_err == 0 else 1.0)
    asym_cost = round(asym_err / max(sum_actual, 1e-6), 4) if sum_actual > 0 else (0.0 if asym_err == 0 else float(over_penalty))
    bias = round(signed_err / max(sum_actual, 1e-6), 4) if sum_actual > 0 else 0.0
    mape_nz = round(sum(ape_vals) / len(ape_vals), 4) if ape_vals else None
    precision = round(tp / max(tp + fp, 1), 4) if (tp + fp) > 0 else 1.0
    recall = round(tp / max(tp + fn, 1), 4) if (tp + fn) > 0 else 1.0

    return {
        "n_windows": len(records),
        "wape": wape,
        "asym_cost": asym_cost,
        "mape_nonzero": mape_nz,
        "mape_n": len(ape_vals),
        "bias": bias,
        "stockout_precision": precision,
        "stockout_recall": recall,
    }


def run_rolling_origin_backtest(
    store: ShopStore,
    days: int = 120,
    horizon: int = 7,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Leak-free rolling-origin backtest: tune on early cutoffs, select winner per class, evaluate last cutoffs."""
    ref_now = now or datetime.now(timezone.utc)
    products = store.list_products()
    sales = store.list_sales(limit=25000, since=ref_now - timedelta(days=days + 1))
    qty_map, dates, _ = build_daily_sku_series(sales, now=ref_now, days=days)
    ref_date = dates[-1]

    all_skus = [p.get("sku") or p["id"] for p in products]
    series_map = {sku: qty_map.get(sku, [0.0] * days) for sku in all_skus}
    reorder_map = {p.get("sku") or p["id"]: max(1, int(p.get("reorder_level", 5))) for p in products}

    # Early tuning windows vs last held-out windows
    if days >= 100:
        early_cutoffs = [42, 49, 56, 63, 70]
        test_cutoffs = [84, 91, 98, 105, 112]
    else:
        mid = max(21, days // 2)
        early_cutoffs = [max(14, mid - 7)]
        test_cutoffs = [days - horizon]

    # Classify SKUs strictly using pre-test history up to first test cutoff - 1 (zero test leakage)
    class_end = test_cutoffs[0]
    sku_classes: dict[str, VelocityClass] = {
        sku: classify_velocity_tier(series_map[sku][:class_end]) for sku in all_skus
    }

    # Tune EWMA/HW alpha cleanly on early validation windows only
    best_ewma_alpha = 0.25
    best_ewma_wape = 999.0
    for alpha_cand in (0.15, 0.25, 0.35):
        recs = []
        for cutoff in early_cutoffs:
            for sku in all_skus:
                hist = series_map[sku][:cutoff]
                act = series_map[sku][cutoff : cutoff + horizon]
                pred = forecast_ewma(hist, horizon=horizon, alpha=alpha_cand)
                open_stk = max(float(reorder_map[sku]), (sum(hist[-7:]) / max(len(hist[-7:]), 1)) * 6.5)
                recs.append({"actuals": act, "preds": pred, "opening_stock": open_stk})
        m = _compute_forecast_metrics(recs)
        if m["wape"] < best_ewma_wape:
            best_ewma_wape = m["wape"]
            best_ewma_alpha = alpha_cand

    def _eval_cutoffs(cutoffs: list[int]) -> dict[VelocityClass, dict[str, dict[str, Any]]]:
        raw_records: dict[VelocityClass, dict[str, list[dict[str, Any]]]] = {
            c: {m: [] for m in MODEL_NAMES} for c in ("fast", "medium", "intermittent")
        }
        for cutoff in cutoffs:
            if cutoff + horizon > len(dates):
                continue
            train_slice = {sku: series_map[sku][:cutoff] for sku in all_skus}
            hist_dates = dates[:cutoff]
            lgb_models = train_pooled_lightgbm_models(train_slice, hist_dates, sku_classes, ref_date)

            for sku in all_skus:
                cls = sku_classes[sku]
                hist = train_slice[sku]
                act = series_map[sku][cutoff : cutoff + horizon]
                # Realistic stockout probe: 6.5 days of trailing cover
                trailing = sum(hist[-7:]) / max(len(hist[-7:]), 1)
                open_stk = max(float(reorder_map[sku]) * 0.6, trailing * 6.5)

                for m_name in MODEL_NAMES:
                    if m_name == "lightgbm":
                        pred = predict_with_pooled_lightgbm(
                            lgb_models.get(cls), hist, hist_dates, horizon, ref_date
                        )
                    else:
                        pred = _predict_statistical(m_name, hist, horizon=horizon, ewma_alpha=best_ewma_alpha)
                    raw_records[cls][m_name].append({
                        "actuals": act,
                        "preds": pred,
                        "opening_stock": open_stk,
                    })

        out: dict[VelocityClass, dict[str, dict[str, Any]]] = {}
        for cls in ("fast", "medium", "intermittent"):
            out[cls] = {m: _compute_forecast_metrics(raw_records[cls][m]) for m in MODEL_NAMES}
        return out

    early_metrics = _eval_cutoffs(early_cutoffs)
    test_metrics = _eval_cutoffs(test_cutoffs)

    # Select best model per class strictly from early validation WAPE and asymmetric stockout cost (3:1)
    simplicity_order = {"naive_seasonal": 0, "ewma": 1, "croston_sba": 2, "holt_winters": 3, "lightgbm": 4}
    selected_by_class: dict[str, str] = {}
    selected_by_asym: dict[str, str] = {}
    selection_changed: dict[str, bool] = {}
    for cls in ("fast", "medium", "intermittent"):
        best_model = min(
            MODEL_NAMES,
            key=lambda m: (
                early_metrics[cls][m]["wape"],
                abs(early_metrics[cls][m]["bias"]),
                simplicity_order[m],
            ),
        )
        best_asym = min(
            MODEL_NAMES,
            key=lambda m: (
                early_metrics[cls][m]["asym_cost"],
                early_metrics[cls][m]["wape"],
                simplicity_order[m],
            ),
        )
        selected_by_class[cls] = best_model
        selected_by_asym[cls] = best_asym
        selection_changed[cls] = best_asym != best_model

    class_sku_counts = {
        cls: sum(1 for c in sku_classes.values() if c == cls)
        for cls in ("fast", "medium", "intermittent")
    }

    return {
        "days": days,
        "horizon": horizon,
        "tuned_ewma_alpha": best_ewma_alpha,
        "early_cutoffs": early_cutoffs,
        "test_cutoffs": test_cutoffs,
        "class_sku_counts": class_sku_counts,
        "asymmetric_loss_weights": {"under_forecast_penalty": 3.0, "over_forecast_penalty": 1.0},
        "selected_model_by_class": selected_by_class,
        "selected_model_by_asymmetric_cost": selected_by_asym,
        "selection_changed_by_class": selection_changed,
        "validation_early": early_metrics,
        "test_held_out": test_metrics,
    }


def forecast_sku(
    store: ShopStore,
    sku: str,
    horizon_days: int = 7,
    history_days: int = 60,
    selected_models: dict[str, str] | None = None,
    now: datetime | None = None,
) -> dict[str, Any] | None:
    """Forecast daily demand over `horizon_days` and estimate residual error std for one SKU."""
    product = store.get_product(sku)
    if product is None:
        return None
    canonical_sku = product.get("sku") or product["id"]

    ref_now = now or datetime.now(timezone.utc)
    sales = store.list_sales(limit=20000, since=ref_now - timedelta(days=history_days + 1))
    qty_map, dates, _ = build_daily_sku_series(sales, now=ref_now, days=history_days)
    history = qty_map.get(canonical_sku, [0.0] * history_days)
    v_class = classify_velocity_tier(history)

    default_by_class = {
        "fast": "holt_winters",
        "medium": "ewma",
        "intermittent": "croston_sba",
    }
    chosen_model = (selected_models or default_by_class).get(v_class, "ewma")

    # Compute all 5 model forecasts over next horizon_days strictly from past series
    all_forecasts = {
        "naive_seasonal": forecast_naive_seasonal(history, horizon=horizon_days),
        "ewma": forecast_ewma(history, horizon=horizon_days),
        "holt_winters": forecast_holt_winters(history, horizon=horizon_days),
        "croston_sba": forecast_croston_sba(history, horizon=horizon_days),
        "lightgbm": forecast_lightgbm_single(history, dates, horizon=horizon_days, ref_date=dates[-1]),
    }
    chosen_preds = all_forecasts[chosen_model]

    # Estimate in-sample 1-step residual std strictly on history for safety stock sizing
    residuals: list[float] = []
    if len(history) >= 15:
        for t in range(14, len(history)):
            step_pred = _predict_statistical(
                "ewma" if chosen_model == "lightgbm" else chosen_model,
                history[:t],
                horizon=1,
            )[0]
            residuals.append(history[t] - step_pred)
    error_std = round(
        math.sqrt(sum(r * r for r in residuals) / len(residuals)), 3
    ) if residuals else round(max(0.25, sum(chosen_preds) / max(len(chosen_preds), 1) * 0.35), 3)

    future_dates = [(ref_now.date() + timedelta(days=h)).isoformat() for h in range(1, horizon_days + 1)]
    stock = int(product.get("stock", 0))
    cum = 0.0
    projected_stockout_day = None
    for idx, q in enumerate(chosen_preds, start=1):
        cum += q
        if projected_stockout_day is None and cum >= stock and stock >= 0:
            projected_stockout_day = idx

    return {
        "sku": canonical_sku,
        "name": product["name"],
        "velocity_class": v_class,
        "selected_model": chosen_model,
        "horizon_days": horizon_days,
        "history_days": history_days,
        "current_stock": stock,
        "reorder_level": int(product.get("reorder_level", 5)),
        "forecast_error_std": error_std,
        "total_forecast_units": round(sum(chosen_preds), 2),
        "projected_stockout_in_days": projected_stockout_day,
        "daily_forecast": [
            {"date": d_str, "units": val}
            for d_str, val in zip(future_dates, chosen_preds)
        ],
        "model_comparison_horizon_totals": {
            m: round(sum(vals), 2) for m, vals in all_forecasts.items()
        },
        "recent_30d_units": int(round(sum(history[-30:]))),
    }
