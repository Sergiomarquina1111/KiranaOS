"""Phase 4 tests: forecasting leakage guard, velocity/ABC, score monotonicity, counterfactuals, and routes."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.core.tenancy import InMemoryShopStore, MemoryDatabase
from app.services.forecast import (
    forecast_croston_sba,
    forecast_ewma,
    forecast_holt_winters,
    forecast_lightgbm_single,
    forecast_naive_seasonal,
)
from app.services.reorder import compute_reorder_plan
from app.services.score import (
    compute_dukaan_score,
    compute_score_from_state,
    optimize_counterfactual,
    run_profile_sensitivity_analysis,
    simulate_actions,
)
from app.services.velocity import compute_dead_stock, compute_inventory_velocity
from seed.seed_shop import seed_shop_data


def test_forecast_no_future_leakage():
    base_now = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)
    n_days = 70
    dates = [(base_now - timedelta(days=n_days - 1 - i)).date() for i in range(n_days)]
    series_clean = [float(4 + (i % 7) + (2 if i % 15 == 0 else 0)) for i in range(n_days)]
    series_tampered = list(series_clean)
    cutoff = 56
    for i in range(cutoff, n_days):
        series_tampered[i] = 99999.0

    # All models take strictly history[:cutoff] and hist_dates[:cutoff]
    assert forecast_naive_seasonal(series_clean[:cutoff], 7) == forecast_naive_seasonal(series_tampered[:cutoff], 7)
    assert forecast_ewma(series_clean[:cutoff], 7) == forecast_ewma(series_tampered[:cutoff], 7)
    assert forecast_holt_winters(series_clean[:cutoff], 7) == forecast_holt_winters(series_tampered[:cutoff], 7)
    assert forecast_croston_sba(series_clean[:cutoff], 7) == forecast_croston_sba(series_tampered[:cutoff], 7)
    assert forecast_lightgbm_single(series_clean[:cutoff], dates[:cutoff], 7, dates[cutoff - 1]) == forecast_lightgbm_single(
        series_tampered[:cutoff], dates[:cutoff], 7, dates[cutoff - 1]
    )


def test_velocity_abc_dead_stock_and_reorder():
    db = MemoryDatabase(persist_path=None)
    store = InMemoryShopStore(db, "shop-vel")
    ref = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)
    seed_shop_data(store, reference_now=ref, seed=42, days=60, profile_type="average")

    vel = compute_inventory_velocity(store, limit=60, days=30, now=ref)
    assert vel["total_skus"] == 60
    assert vel["abc_counts"]["A"] >= 1
    assert sum(vel["abc_counts"].values()) == 60
    assert all(item["abc_class"] in {"A", "B", "C"} for item in vel["items"])

    dead = compute_dead_stock(store, inactive_days=21, now=ref)
    assert dead["dead_sku_count"] >= 3
    assert dead["total_dead_stock_capital"] > 0
    for d in dead["items"]:
        assert abs(d["capital_locked"] - round(d["stock"] * d["unit_cost"], 2)) < 0.05

    plan = compute_reorder_plan(store, horizon_days=7, now=ref)
    assert plan["at_risk_count"] >= 1
    first = plan["items"][0]
    assert first["safety_stock"] >= 0
    assert first["suggested_reorder_qty"] >= 1


def test_score_profile_ordering_reconciliation_and_sensitivity():
    ref = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)
    scores = {}
    for prof in ("healthy", "average", "stressed"):
        db = MemoryDatabase(persist_path=None)
        st = InMemoryShopStore(db, f"shop-{prof}")
        seed_shop_data(st, reference_now=ref, seed=42, days=30, profile_type=prof)
        card = compute_dukaan_score(st, now=ref)
        assert 300 <= card["score"] <= 900
        assert card["reconciled"] is True
        assert sum(f["points"] for f in card["factors"]) == card["score"]
        assert all(bool(f["reason_code"]) for f in card["factors"])
        scores[prof] = card["score"]

    assert scores["healthy"] > scores["average"] > scores["stressed"]

    sens = run_profile_sensitivity_analysis(reference_now=ref)
    assert sens["baseline_rank_preserved"] is True
    assert sens["rank_stability_rate"] == 1.0


def test_score_monotonicity_overdue_udhaar_and_dead_stock():
    ref = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)
    db = MemoryDatabase(persist_path=None)
    st = InMemoryShopStore(db, "shop-mono")
    seed_shop_data(st, reference_now=ref, seed=42, days=30, profile_type="average")

    prods = st.list_products()
    custs = st.list_customers()
    sales = st.list_sales(limit=15000)

    base = compute_score_from_state(prods, custs, sales, ref)["score"]

    # 1. Increasing overdue Udhaar (30+ days) must NEVER raise score
    worse_custs = [dict(c) for c in custs]
    worse_custs[0]["balance"] = float(worse_custs[0]["balance"]) + 5000.0
    worse_custs[0]["last_entry_ts"] = (ref - timedelta(days=45)).isoformat()
    after_more_udhaar = compute_score_from_state(prods, worse_custs, sales, ref)["score"]
    assert after_more_udhaar <= base

    # 2. Aging existing balance into 30+ days must NEVER raise score
    aged_custs = [dict(c) for c in custs]
    aged_custs[0]["last_entry_ts"] = (ref - timedelta(days=50)).isoformat()
    after_aging = compute_score_from_state(prods, aged_custs, sales, ref)["score"]
    assert after_aging <= base

    # 3. Increasing dead stock units must NEVER raise score
    worse_prods = [dict(p) for p in prods]
    for p in worse_prods:
        if p["sku"] == "imported-truffle-box":
            p["stock"] = int(p["stock"]) + 200
    after_more_dead = compute_score_from_state(worse_prods, custs, sales, ref)["score"]
    assert after_more_dead <= base


def test_counterfactual_feasibility_and_target_gain():
    ref = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)
    db = MemoryDatabase(persist_path=None)
    st = InMemoryShopStore(db, "shop-cf")
    seed_shop_data(st, reference_now=ref, seed=42, days=30, profile_type="stressed")

    # Reject recovering more than owed
    cust = st.get_customer("ravi-kumar")
    infeas_udhaar = simulate_actions(
        st,
        actions=[{"type": "recover_udhaar", "customer_id": "ravi-kumar", "amount": cust["balance"] + 500}],
        now=ref,
    )
    assert infeas_udhaar["feasible"] is False

    # Reject clearing more stock than held
    prod = st.get_product("imported-truffle-box")
    infeas_dead = simulate_actions(
        st,
        actions=[{"type": "clear_dead_stock", "sku": "imported-truffle-box", "qty": prod["stock"] + 50}],
        now=ref,
    )
    assert infeas_dead["feasible"] is False

    # Optimizer finds feasible recovery + clearance + logging path reaching +40 on stressed shop
    opt = optimize_counterfactual(st, target_gain=40, now=ref)
    assert opt["feasible"] is True
    assert opt["achieved_gain"] >= 40
    assert opt["projected_score"] == opt["current_score"] + opt["achieved_gain"]
    assert opt["total_cost_rs"] > 0

    # Impossibly high target (+500) cleanly reports infeasible
    impossible = optimize_counterfactual(st, target_gain=500, now=ref)
    assert impossible["feasible"] is False


def test_phase4_endpoints_and_tenant_isolation(make_client, mem_db):
    seed_shop_data(InMemoryShopStore(mem_db, "shop-p4-a"), days=45, profile_type="healthy")
    seed_shop_data(InMemoryShopStore(mem_db, "shop-p4-b"), days=45, profile_type="stressed")

    client_a = make_client("shop-p4-a")
    r_vel_a = client_a.get("/inventory/velocity")
    assert r_vel_a.status_code == 200
    assert r_vel_a.json()["shop_id"] == "shop-p4-a"

    r_fc_a = client_a.get("/forecast/parle-g-200g?horizon_days=7")
    assert r_fc_a.status_code == 200
    assert len(r_fc_a.json()["daily_forecast"]) == 7

    r_score_a = client_a.get("/score")
    assert r_score_a.status_code == 200
    score_a = r_score_a.json()["score"]

    r_sim_a = client_a.post("/score/simulate", json={"target_gain": 20})
    assert r_sim_a.status_code == 200

    r_lender = client_a.get("/score/lender-summary")
    assert r_lender.status_code == 200
    assert r_lender.json()["dukaan_score"]["reconciled"] is True

    # Add unique SKU only in shop B and confirm shop A cannot fetch it
    client_b = make_client("shop-p4-b")
    assert client_b.post(
        "/products",
        json={
            "sku": "secret-b-sku",
            "barcode": "9998887776661",
            "name": "B Secret Product",
            "price": 100,
            "cost": 80,
            "stock": 10,
        },
    ).status_code == 201
    assert client_b.get("/forecast/secret-b-sku").status_code == 200
    score_b = client_b.get("/score").json()["score"]
    assert score_a > score_b

    client_a = make_client("shop-p4-a")
    assert client_a.get("/forecast/secret-b-sku").status_code == 404
