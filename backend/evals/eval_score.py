"""Phase 4 Dukaan Score profile separation, +/-20% sensitivity, and counterfactual optimizer eval."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.tenancy import InMemoryShopStore, MemoryDatabase  # noqa: E402
from app.services.score import (  # noqa: E402
    compute_dukaan_score,
    optimize_counterfactual,
    run_profile_sensitivity_analysis,
)
from seed.seed_shop import seed_shop_data  # noqa: E402

RESULTS_DIR = ROOT / "evals" / "results"


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    ref_now = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)

    profile_rows = []
    for prof in ("healthy", "average", "stressed"):
        db = MemoryDatabase(persist_path=None)
        st = InMemoryShopStore(db, f"eval-score-{prof}")
        seed_shop_data(st, reference_now=ref_now, seed=42, days=30, profile_type=prof)  # type: ignore[arg-type]
        sc = compute_dukaan_score(st, now=ref_now)
        cf_40 = optimize_counterfactual(st, target_gain=40, now=ref_now)
        profile_rows.append({
            "profile": prof,
            "score": sc["score"],
            "band": sc["band"],
            "reconciled": sc["reconciled"],
            "factors": sc["factors"],
            "metrics": sc["metrics"],
            "cf_target_40": cf_40,
        })

    sens = run_profile_sensitivity_analysis(reference_now=ref_now)

    md_lines = [
        "# Phase 4: Dukaan Score & Counterfactual Optimizer Evaluation",
        "",
        "Weights are hand-set (`turnover=0.25, udhaar=0.25, stability=0.15, digital=0.20, dead_stock=0.15`) mapping linearly from factor health ratios to integer points in `[300, 900]`.",
        "",
        "## Profile Discrimination & Exact Point Reconciliation (seed=42, days=30)",
        "",
        "| Profile | Score (300-900) | Band | Factor Sum Reconciled? | +40 Counterfactual Feasible? | Achieved Gain | Est. Cost (Rs) |",
        "| --- | ---: | --- | :---: | :---: | ---: | ---: |",
    ]
    for r in profile_rows:
        cf = r["cf_target_40"]
        md_lines.append(
            f"| {r['profile']} | {r['score']} | {r['band']} | {r['reconciled']} | {cf['feasible']} | +{cf['achieved_gain']} | Rs {cf['total_cost_rs']:.0f} |"
        )

    md_lines.extend([
        "",
        "## +/-20% Weight Sensitivity Analysis (10 Perturbations across 3 Profiles)",
        "",
        f"- **Baseline Ordering (`healthy > average > stressed`):** `{sens['baseline_scores']['healthy']} > {sens['baseline_scores']['average']} > {sens['baseline_scores']['stressed']}` (`{sens['baseline_rank_preserved']}`)",
        f"- **Rank Stability across {sens['perturbation_count']} +/-20% Weight Perturbations:** **{sens['rank_stability_rate'] * 100:.1f}%**",
        "",
        "| Factor Perturbed | Shift | Healthy | Average | Stressed | Rank Preserved? |",
        "| --- | ---: | ---: | ---: | ---: | :---: |",
    ])
    for run in sens["runs"]:
        s = run["scores"]
        md_lines.append(
            f"| `{run['perturbed_factor']}` | {run['shift']} | {s['healthy']} | {s['average']} | {s['stressed']} | {run['rank_preserved']} |"
        )

    md_text = "\n".join(md_lines) + "\n"
    (RESULTS_DIR / "score_latest.md").write_text(md_text, encoding="utf-8")
    (RESULTS_DIR / "score_eval.json").write_text(
        json.dumps({"profiles": profile_rows, "sensitivity": sens}, indent=2),
        encoding="utf-8",
    )
    print(md_text)

    if not sens["baseline_rank_preserved"] or sens["rank_stability_rate"] < 1.0:
        sys.exit(1)


if __name__ == "__main__":
    main()
