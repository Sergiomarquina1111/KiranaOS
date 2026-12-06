"""Phase 4 forecast backtest eval (`make eval-forecast`) over 120-day synthetic history."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.tenancy import InMemoryShopStore, MemoryDatabase  # noqa: E402
from app.services.forecast import MODEL_NAMES, run_rolling_origin_backtest  # noqa: E402
from seed.seed_shop import seed_shop_data  # noqa: E402

RESULTS_DIR = ROOT / "evals" / "results"


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    ref_now = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)
    db = MemoryDatabase(persist_path=None)
    store = InMemoryShopStore(db, "eval-forecast-120d")
    seed_shop_data(store, reference_now=ref_now, seed=42, days=120, profile_type="average")

    report = run_rolling_origin_backtest(store, days=120, horizon=7, now=ref_now)

    md_lines = [
        "# Phase 4: Demand Forecasting Rolling-Origin Backtest",
        "",
        "- **Dataset:** 120-day synthetic seasonal shop (`seed=42`, `profile=average`, 60 SKUs). Synthetic Poisson + weekday/payday/festival generation makes accuracy optimistic.",
        f"- **Horizon:** {report['horizon']} days | **Tuned EWMA alpha (early windows only):** `{report['tuned_ewma_alpha']}`",
        f"- **Early Tuning Cutoffs:** `{report['early_cutoffs']}` | **Held-Out Last Cutoffs:** `{report['test_cutoffs']}`",
        f"- **SKU Classes (pre-test classification):** `fast={report['class_sku_counts']['fast']}`, `medium={report['class_sku_counts']['medium']}`, `intermittent={report['class_sku_counts']['intermittent']}`",
        "",
        "## Selected Best Model per Class (chosen strictly on Early Validation WAPE)",
        "",
        "| SKU Class | n (SKUs) | Selected Winner | Held-Out Test WAPE | Held-Out Bias | Stockout Prec | Stockout Recall |",
        "| --- | ---: | --- | ---: | ---: | ---: | ---: |",
    ]
    for cls in ("fast", "medium", "intermittent"):
        winner = report["selected_model_by_class"][cls]
        m = report["test_held_out"][cls][winner]
        md_lines.append(
            f"| {cls} | {report['class_sku_counts'][cls]} | `{winner}` | {m['wape']:.4f} | {m['bias']:+.4f} | {m['stockout_precision']:.3f} | {m['stockout_recall']:.3f} |"
        )

    md_lines.extend([
        "",
        "## Asymmetric Stockout-Cost Selection (Under-Forecast 3x vs Over-Forecast 1x Penalty, Early Val)",
        "",
        "| SKU Class | WAPE Winner | Asym-Cost Winner | Changed? | Test Asym Cost (WAPE vs Asym) | Test WAPE (WAPE vs Asym) | Test Bias (WAPE vs Asym) |",
        "| --- | --- | --- | :---: | --- | --- | --- |",
    ])
    for cls in ("fast", "medium", "intermittent"):
        w_win = report["selected_model_by_class"][cls]
        a_win = report["selected_model_by_asymmetric_cost"][cls]
        changed = "YES" if report["selection_changed_by_class"][cls] else "NO"
        mw = report["test_held_out"][cls][w_win]
        ma = report["test_held_out"][cls][a_win]
        md_lines.append(
            f"| {cls} | `{w_win}` | `{a_win}` | {changed} | {mw['asym_cost']:.4f} vs {ma['asym_cost']:.4f} | {mw['wape']:.4f} vs {ma['wape']:.4f} | {mw['bias']:+.4f} vs {ma['bias']:+.4f} |"
        )

    md_lines.extend([
        "",
        "## Held-Out Test Windows: All Models x SKU Class",
        "",
        "| SKU Class | Model | n (windows) | WAPE | Asym Cost (3:1) | MAPE (y>0, n) | Bias | Stockout Prec | Stockout Recall | Selected? |",
        "| --- | --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | :---: |",
    ])
    for cls in ("fast", "medium", "intermittent"):
        w_win = report["selected_model_by_class"][cls]
        a_win = report["selected_model_by_asymmetric_cost"][cls]
        for model_name in MODEL_NAMES:
            m = report["test_held_out"][cls][model_name]
            mape_str = f"{m['mape_nonzero']:.4f} (n={m['mape_n']})" if m["mape_nonzero"] is not None else "n/a (0)"
            sel_tags = []
            if model_name == w_win:
                sel_tags.append("WAPE")
            if model_name == a_win:
                sel_tags.append("ASYM")
            sel = ",".join(sel_tags)
            md_lines.append(
                f"| {cls} | `{model_name}` | {m['n_windows']} | {m['wape']:.4f} | {m['asym_cost']:.4f} | {mape_str} | {m['bias']:+.4f} | "
                f"{m['stockout_precision']:.3f} | {m['stockout_recall']:.3f} | {sel} |"
            )

    md_text = "\n".join(md_lines) + "\n"
    (RESULTS_DIR / "forecast_latest.md").write_text(md_text, encoding="utf-8")
    (RESULTS_DIR / "forecast_eval.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(md_text)


if __name__ == "__main__":
    main()
