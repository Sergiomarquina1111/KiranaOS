import json

import httpx
from pydantic import BaseModel

from app.core.llm import LLMGateway, LLMProvider, OllamaProvider, ReplayCache


class _MiniSchema(BaseModel):
    ok: bool


class _MalformedProvider(LLMProvider):
    name = "ollama"
    model = "bad-json-model"

    def generate_structured(self, schema, prompt, system_prompt="", timeout=None):
        # Simulate invalid JSON parsed inside OllamaProvider
        return schema.model_validate_json("{not valid json")


def test_gateway_tracks_schema_failure_and_uses_fallback(tmp_path):
    gw = LLMGateway(
        primary=_MalformedProvider(),
        cache=ReplayCache(tmp_path / "cache.json"),
        mode="live",
        max_retries=0,
    )
    res = gw.generate_structured(
        schema=_MiniSchema,
        prompt="test",
        fallback_fn=lambda: _MiniSchema(ok=True),
    )
    assert res.data.ok is True
    assert res.meta.schema_failed is True
    assert res.meta.used_fallback is True
    assert res.meta.provider == "fallback"


def test_ollama_provider_sends_keep_alive_num_predict_and_warmup(monkeypatch):
    seen_payloads = []

    def _fake_post(self, url, json=None, **kwargs):
        seen_payloads.append((url, json))
        body = {
            "message": {"content": '{"ok": true}'},
            "prompt_eval_count": 10,
            "eval_count": 4,
        }
        return httpx.Response(200, request=httpx.Request("POST", url), content=json_module_dumps(body))

    def json_module_dumps(obj):
        return json.dumps(obj).encode("utf-8")

    monkeypatch.setattr(httpx.Client, "post", _fake_post)

    provider = OllamaProvider(model="qwen2.5:3b", keep_alive="10m", num_ctx=1024, num_predict=128)
    warm_ms = provider.warm_up()
    assert warm_ms >= 0.0
    res = provider.generate_structured(_MiniSchema, "hello")
    assert res.data.ok is True
    assert len(seen_payloads) == 2

    warmup_body = seen_payloads[0][1]
    assert warmup_body["keep_alive"] == "10m"
    assert warmup_body["options"]["num_predict"] == 1

    gen_body = seen_payloads[1][1]
    assert gen_body["keep_alive"] == "10m"
    assert gen_body["options"]["num_ctx"] == 1024
    assert gen_body["options"]["num_predict"] == 128
