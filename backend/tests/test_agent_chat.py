"""End-to-end API, mocked-LLM planner, rephrase gate, and tenant isolation tests (LLM_MODE=off)."""

from __future__ import annotations

import json

from pydantic import ValidationError

from app.core.llm import (
    LLMCallMeta,
    LLMGateway,
    LLMProvider,
    LLMResult,
    ReplayCache,
    SchemaValidationFailure,
)
from app.core.tenancy import InMemoryShopStore
from app.services.agent.copilot import run_agent_chat
from app.services.agent.renderer import rephrase_with_groundedness
from seed.seed_shop import seed_shop_data


class _MockSequenceProvider(LLMProvider):
    name = "mock-ollama"
    model = "mock-qwen2.5:3b"

    def __init__(self, responses: list[str]) -> None:
        self._responses = list(responses)

    def generate_structured(
        self,
        schema,
        prompt: str,
        system_prompt: str = "",
        timeout: float | None = None,
    ) -> LLMResult:
        raw_text = self._responses.pop(0)
        try:
            parsed = schema.model_validate_json(raw_text)
        except ValidationError as exc:
            raise SchemaValidationFailure(str(exc)) from exc
        return LLMResult(
            data=parsed,
            meta=LLMCallMeta(provider=self.name, model=self.model, tokens_in=40, tokens_out=20),
        )


def test_mocked_llm_planner_and_grounded_rephrase_gate(mem_db, tmp_path):
    store = InMemoryShopStore(mem_db, "shop-mock")
    seed_shop_data(store)
    store._shop()["products"]["tata-salt-1kg"]["stock"] = 1

    # 1. Valid structured planner response + ungrounded rephrase rejected cleanly
    mock_plan_json = json.dumps(
        {
            "intent": "stockout_check",
            "tool_calls": [
                {"tool": "get_stockout_forecast", "args": {"horizon_days": 5}},
                {"tool": "hack_admin_table", "args": {}},  # must be stripped by sanitizer
            ],
        }
    )
    gw = LLMGateway(
        primary=_MockSequenceProvider([mock_plan_json]),
        cache=ReplayCache(tmp_path / "cache1.json"),
        mode="live",
        read_cache_in_live=False,
    )
    run_doc = run_agent_chat(
        store,
        "kaunsa maal jaldi khatam hoga?",
        gateway=gw,
        force_deterministic=False,
        planner_mode="llm_only",
    )
    assert run_doc["intent"] == "stockout_check"
    assert "hack_admin_table" in run_doc["rejected_tools"]
    assert [t["tool"] for t in run_doc["tool_trace"]] == ["get_stockout_forecast"]
    assert run_doc["groundedness"]["passed"] is True

    # Test rephrase gate discards ungrounded number hallucination
    bad_rephrase_gw = LLMGateway(
        primary=_MockSequenceProvider([json.dumps({"answer": "Stock left is 88888 units!"})]),
        cache=ReplayCache(tmp_path / "cache2.json"),
        mode="live",
        read_cache_in_live=False,
    )
    final_ans, used_rephrase = rephrase_with_groundedness(
        question="stockout batao",
        draft_answer=run_doc["answer"],
        tool_trace=run_doc["tool_trace"],
        intent=run_doc["intent"],
        gateway=bad_rephrase_gw,
    )
    assert used_rephrase is False
    assert final_ans == run_doc["answer"]

    # 2. Malformed LLM output gracefully falls back to deterministic router
    bad_gw = LLMGateway(
        primary=_MockSequenceProvider(["NOT VALID JSON AT ALL"]),
        cache=ReplayCache(tmp_path / "cache3.json"),
        mode="live",
        read_cache_in_live=False,
    )
    fallback_run = run_agent_chat(
        store,
        "kisse paisa nikalna hai?",
        gateway=bad_gw,
        force_deterministic=False,
        planner_mode="llm_only",
    )
    assert fallback_run["planner_meta"]["used_fallback"] is True
    assert "get_udhaar_aging" in [t["tool"] for t in fallback_run["tool_trace"]]
    assert fallback_run["groundedness"]["passed"] is True

    # 3. Confidence-gated cascade skips LLM on high-confidence query, escalates on vague query
    escalate_gw = LLMGateway(
        primary=_MockSequenceProvider([mock_plan_json]),
        cache=ReplayCache(tmp_path / "cache4.json"),
        mode="live",
        read_cache_in_live=False,
    )
    high_conf_run = run_agent_chat(
        store,
        "kaunsa maal kal tak khatam hoga?",
        gateway=escalate_gw,
        planner_mode="cascade",
        threshold=0.75,
    )
    assert high_conf_run["cascade"]["escalated"] is False
    assert high_conf_run["cascade"]["llm_called"] is False
    assert high_conf_run["cascade"]["det_confidence"] >= 0.75

    low_conf_run = run_agent_chat(
        store,
        "batao kya scene hai?",
        gateway=escalate_gw,
        planner_mode="cascade",
        threshold=0.75,
    )
    assert low_conf_run["cascade"]["escalated"] is True
    assert low_conf_run["cascade"]["llm_called"] is True


def test_agent_http_endpoints_and_tenant_isolation(make_client, mem_db):
    seed_shop_data(InMemoryShopStore(mem_db, "shop-alpha"))
    InMemoryShopStore(mem_db, "shop-alpha")._shop()["products"]["tata-salt-1kg"]["stock"] = 1
    seed_shop_data(InMemoryShopStore(mem_db, "shop-beta"))

    client_a = make_client("shop-alpha")

    # Draft PO via POST /agent/chat under LLM_MODE=off
    r_chat = client_a.post(
        "/agent/chat",
        json={"question": "low stock items ke liye purchase order draft karo", "mode": "deterministic"},
    )
    assert r_chat.status_code == 200
    body = r_chat.json()
    run_id = body["run_id"]
    assert body["groundedness"]["passed"] is True
    assert len(body["action_cards"]) == 1
    card = body["action_cards"][0]
    assert card["status"] == "draft"

    # Fetch saved run in tenant A works; switch active client override to tenant B -> 404
    assert client_a.get(f"/agent/runs/{run_id}").status_code == 200

    client_b = make_client("shop-beta")
    assert client_b.get(f"/agent/runs/{run_id}").status_code == 404

    # Tenant B cannot confirm tenant A's action even with valid token
    r_cross = client_b.post(
        f"/agent/actions/{card['action_id']}/confirm",
        json={"confirmation_token": card["confirmation_token"]},
    )
    assert r_cross.status_code == 404
    assert len(client_b.get("/agent/purchase-orders").json()["purchase_orders"]) == 0

    # Switch back to tenant A: confirms once -> 200 and PO persisted
    client_a = make_client("shop-alpha")
    r_ok = client_a.post(
        f"/agent/actions/{card['action_id']}/confirm",
        json={"confirmation_token": card["confirmation_token"]},
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["status"] == "confirmed"

    # Second confirm attempt (replay) -> 409
    r_replay = client_a.post(
        f"/agent/actions/{card['action_id']}/confirm",
        json={"confirmation_token": card["confirmation_token"]},
    )
    assert r_replay.status_code == 409

    # Purchase orders scoped strictly to shop-alpha
    assert len(client_a.get("/agent/purchase-orders").json()["purchase_orders"]) == 1
