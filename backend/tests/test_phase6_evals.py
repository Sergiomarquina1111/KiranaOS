"""Phase 6 unit tests: asymmetric forecast selection, 120d policy simulation, score validity, and CI hygiene."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import yaml

from app.core.tenancy import InMemoryShopStore, MemoryDatabase
from app.services.forecast import run_rolling_origin_backtest
from evals.eval_policy import run_policy_simulation
from evals.eval_score_validity import run_score_validity_eval
from seed.seed_shop import seed_shop_data


def test_asymmetric_stockout_cost_reported_in_backtest() -> None:
    ref_now = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)
    db = MemoryDatabase(persist_path=None)
    store = InMemoryShopStore(db, "test-asym-forecast")
    seed_shop_data(store, reference_now=ref_now, seed=42, days=120, profile_type="average")

    report = run_rolling_origin_backtest(store, days=120, horizon=7, now=ref_now)
    assert "selected_model_by_asymmetric_cost" in report
    assert "selection_changed_by_class" in report
    assert report["asymmetric_loss_weights"] == {"under_forecast_penalty": 3.0, "over_forecast_penalty": 1.0}
    for cls in ("fast", "medium", "intermittent"):
        w_win = report["selected_model_by_class"][cls]
        a_win = report["selected_model_by_asymmetric_cost"][cls]
        assert report["selection_changed_by_class"][cls] == (a_win != w_win)
        for model_name, metrics in report["test_held_out"][cls].items():
            assert "asym_cost" in metrics
            assert metrics["asym_cost"] >= metrics["wape"]


def test_policy_simulation_deterministic_and_runs_z_sweep(tmp_path: Path) -> None:
    from evals.eval_policy import ASYMMETRIC_MODEL_MAP, _save_tradeoff_plot

    r1 = run_policy_simulation(seeds=[101, 102])
    r2 = run_policy_simulation(seeds=[101, 102])
    assert r1 == r2
    assert r1["forecast_models_by_class"] == ASYMMETRIC_MODEL_MAP
    assert "lightgbm" in r1["forecast_models_by_class"]["medium"]
    assert "ewma" in r1["forecast_models_by_class"]["fast"]
    assert set(r1["profiles"].keys()) == {"healthy", "average", "stressed"}
    for prof, prof_data in r1["profiles"].items():
        for pol in ("baseline", "forecast_safety"):
            assert 0.0 <= prof_data[pol]["stockout_rate_pct"]["mean"] <= 100.0
            assert 0.0 <= prof_data[pol]["service_level_pct"]["mean"] <= 100.0
            assert prof_data[pol]["avg_inv_value_rs"]["mean"] > 0.0
        assert len(r1["baseline_sweep"][prof]) == len(r1["baseline_mults"])
        assert len(r1["forecast_sweep"][prof]) == len(r1["z_sweep_values"])
        assert "verdict" in r1["matched_inventory"][prof]
    assert set(r1["z_sweep_average"].keys()) == {"0.5", "0.85", "1.0", "1.28", "1.65", "2.0"}

    plot_out = tmp_path / "tradeoff.png"
    _save_tradeoff_plot(r1, plot_out)
    assert plot_out.exists() and plot_out.stat().st_size > 1000


def test_score_validity_synthetic_correlation_positive() -> None:
    report = run_score_validity_eval(n_shops=40, seed=123)
    assert report["n_shops"] == 40
    assert report["spearman_rho"] > 0.75
    assert len(report["deciles"]) == 10
    assert report["deciles"][-1]["mean_score"] > report["deciles"][0]["mean_score"]


def test_ci_workflow_has_required_jobs_and_no_global_dev_auth() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    ci_path = repo_root / ".github" / "workflows" / "ci.yml"
    data = yaml.safe_load(ci_path.read_text(encoding="utf-8"))
    jobs = data["jobs"]
    for job_name in ("backend", "flutter", "hygiene-and-secrets", "eval-smoke", "apk-build"):
        assert job_name in jobs
    assert (data.get("env") or {}).get("AUTH_MODE") != "dev"
    assert jobs["apk-build"].get("continue-on-error") is True
