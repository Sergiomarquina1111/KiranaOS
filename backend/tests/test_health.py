import logging

from fastapi.testclient import TestClient

from app import auth as auth_mod
from app import config
from app.core.tenancy import InMemoryShopStore, get_memory_db
from app.main import app
from seed.seed_shop import seed_shop_data


def test_health_endpoint():
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["version"] == "2.0.0"
    assert "auth_mode" in body
    assert "llm_mode" in body
    assert "demo_mode" in body


def test_auth_mode_dev_requires_explicit_opt_in_and_logs_warning(monkeypatch, caplog):
    app.dependency_overrides.clear()
    monkeypatch.setattr(config, "AUTH_MODE", "firebase")
    monkeypatch.setattr(config, "AUTH_ENABLED", True)
    raw = TestClient(app)
    assert raw.get("/products").status_code == 401

    seed_shop_data(InMemoryShopStore(get_memory_db(), "demo-shop"), days=30, profile_type="healthy")
    monkeypatch.setattr(config, "AUTH_MODE", "dev")
    monkeypatch.setattr(auth_mod, "_DEV_WARNING_EMITTED", False)
    with caplog.at_level(logging.WARNING):
        res = raw.get("/health")
        assert res.status_code == 200
        assert res.json()["demo_mode"] is True

        r_dev = raw.get("/products", headers={"X-Dev-Uid": "demo-shop"})
        assert r_dev.status_code == 200
        assert len(r_dev.json()) == 60
    assert any("SECURITY WARNING: AUTH_MODE=dev" in rec.message for rec in caplog.records)
