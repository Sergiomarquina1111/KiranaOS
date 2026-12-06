"""Unit tests for all Phase 3 typed, shop-scoped read and draft tools."""

from __future__ import annotations

from app.core.tenancy import InMemoryShopStore, MemoryDatabase
from app.services.tools.drafts import (
    draft_purchase_order,
    draft_whatsapp_reminder,
    propose_clearance_bundle,
)
from app.services.tools.inventory import (
    get_dead_stock_capital,
    get_inventory_velocity,
    get_ondc_quotes,
    get_stockout_forecast,
)
from app.services.tools.registry import ALLOWED_TOOL_NAMES, TOOL_REGISTRY
from app.services.tools.scoring import get_score_breakdown, simulate_score
from app.services.tools.udhaar import get_customer_ledger, get_udhaar_aging
from seed.seed_shop import seed_shop_data


def _seeded_store() -> InMemoryShopStore:
    db = MemoryDatabase(persist_path=None)
    store = InMemoryShopStore(db, "shop-tools-test")
    seed_shop_data(store)
    return store


def test_registry_has_no_mutation_tools():
    assert len(TOOL_REGISTRY) == 11
    for name, spec in TOOL_REGISTRY.items():
        assert spec.kind in {"read", "draft"}, f"Unexpected kind for {name}: {spec.kind}"
        assert "confirm" not in name and "delete" not in name and "wipe" not in name
    assert set(ALLOWED_TOOL_NAMES) == set(TOOL_REGISTRY.keys())


def test_inventory_velocity_and_stockout_and_dead_stock_and_ondc():
    store = _seeded_store()

    vel = get_inventory_velocity(store, limit=10, days=30)
    assert vel["total_skus"] == 60
    assert len(vel["items"]) == 10
    assert vel["items"][0]["ewma_daily_velocity"] >= vel["items"][-1]["ewma_daily_velocity"]

    # Force a low-stock fast mover so stockout forecast always finds at-risk SKUs deterministically
    store._shop()["products"]["tata-salt-1kg"]["stock"] = 1
    stockout = get_stockout_forecast(store, horizon_days=7)
    assert stockout["at_risk_count"] >= 1
    assert any(it["sku"] == "tata-salt-1kg" for it in stockout["items"])

    dead = get_dead_stock_capital(store, inactive_days=21)
    assert dead["dead_sku_count"] >= 1
    assert dead["total_dead_stock_capital"] > 0

    ondc = get_ondc_quotes(store, skus=["tata-salt-1kg", "aashirvaad-atta-5kg"])
    assert ondc["sku_count"] == 2
    assert len(ondc["comparisons"]) == 2
    assert ondc["comparisons"][0]["best_price"] > 0


def test_udhaar_aging_and_customer_ledger():
    store = _seeded_store()

    aging = get_udhaar_aging(store)
    assert aging["total_outstanding"] > 0
    assert set(aging["buckets"].keys()) == {"0_7", "8_30", "30_plus"}
    assert aging["overdue_30_plus_count"] >= 1
    assert len(aging["top_debtors"]) >= 1

    found = get_customer_ledger(store, "Sharma Family")
    assert found["found"] is True
    assert found["customer_id"] == "sharma-family"
    assert found["balance"] >= 0

    missing = get_customer_ledger(store, "Nonexistent Stranger 999")
    assert missing["found"] is False


def test_score_breakdown_and_simulation():
    store = _seeded_store()

    bd = get_score_breakdown(store)
    assert 300 <= bd["score"] <= 900
    assert bd["reconciled"] is True
    assert sum(f["points"] for f in bd["factors"]) == bd["score"]
    assert len(bd["factors"]) == 5

    sim = simulate_score(store)
    assert 300 <= sim["projected_score"] <= 900
    assert sim["projected_score"] >= sim["current_score"]
    assert sim["delta"] == sim["projected_score"] - sim["current_score"]


def test_draft_tools_never_mutate_store():
    store = _seeded_store()
    store._shop()["products"]["tata-salt-1kg"]["stock"] = 1
    before_stock = store.get_product("tata-salt-1kg")["stock"]
    before_pos = len(store.list_purchase_orders())

    po = draft_purchase_order(store, skus=["tata-salt-1kg"])
    assert po["is_draft"] is True
    assert po["action_type"] == "create_purchase_order"
    assert len(po["payload"]["lines"]) == 1
    assert store.get_product("tata-salt-1kg")["stock"] == before_stock
    assert len(store.list_purchase_orders()) == before_pos

    rem = draft_whatsapp_reminder(store, customer="Sharma Family", tone="polite", language="hinglish")
    assert rem["is_draft"] is True
    assert rem["action_type"] == "send_whatsapp_reminder"
    assert "wa.me/" in rem["payload"]["wa_link"]

    bundle = propose_clearance_bundle(store, discount_pct=20.0)
    assert bundle["is_draft"] is True
    assert bundle["action_type"] == "apply_clearance_bundle"
    assert bundle["payload"]["discount_pct"] == 20.0
