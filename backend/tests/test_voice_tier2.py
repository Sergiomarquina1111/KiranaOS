from app.core.llm import LLMCallMeta, LLMGateway, LLMProvider, LLMResult, ReplayCache
from app.core.tenancy import InMemoryShopStore, MemoryDatabase
from app.services.voice.tier2 import (
    MAX_CANDIDATE_SKUS,
    Tier2CartItem,
    Tier2CartSchema,
    parse_tier2,
    retrieve_top_k_candidates,
)
from seed.seed_shop import seed_shop_data


class FakeLLMProvider(LLMProvider):
    name = "fake_ollama"
    model = "qwen2.5:3b"

    def __init__(self, response: Tier2CartSchema | None = None, fail: bool = False):
        self.response = response
        self.fail = fail
        self.calls = 0

    def generate_structured(self, schema, prompt, system_prompt="", timeout=None):
        self.calls += 1
        if self.fail:
            raise TimeoutError("simulated timeout")
        return LLMResult(
            data=schema.model_validate(self.response.model_dump()),
            meta=LLMCallMeta(provider=self.name, model=self.model, tokens_in=120, tokens_out=30, latency_ms=42.0),
        )


def _seeded():
    db = MemoryDatabase(persist_path=None)
    store = InMemoryShopStore(db, "t2-shop")
    seed_shop_data(store, seed=42, days=30)
    return store.list_products(), store.list_customers()


def test_tier2_limits_candidates_and_rejects_unknown_skus(tmp_path):
    products, customers = _seeded()
    cand_skus, cand_custs = retrieve_top_k_candidates("bhai chhota surf aur namak", products, customers)
    assert len(cand_skus) <= MAX_CANDIDATE_SKUS
    assert len(cand_skus) < len(products)
    assert len(cand_custs) <= 5

    fake = FakeLLMProvider(
        response=Tier2CartSchema(
            items=[
                Tier2CartItem(sku="surf-excel-500g", qty=1),
                Tier2CartItem(sku="hallucinated-sku-999", qty=2),
            ],
            payment="cash",
            customer_id="fake-customer",
        )
    )
    gw = LLMGateway(primary=fake, cache=ReplayCache(tmp_path / "cache.json"), mode="live")
    out, _ = parse_tier2("bhai chhota surf aur namak", products, customers, gateway=gw)

    assert [i["sku"] for i in out["items"]] == ["surf-excel-500g"]
    assert "hallucinated-sku-999" in out["rejected_skus"]
    assert out["customer_id"] is None


def test_llm_gateway_replay_cache_and_off_fallback(tmp_path):
    products, customers = _seeded()
    cache = ReplayCache(tmp_path / "replay.json")
    fake = FakeLLMProvider(
        response=Tier2CartSchema(
            items=[Tier2CartItem(sku="tata-salt-1kg", qty=1)],
            payment="udhaar",
            customer_id="gupta-aunty",
        )
    )
    gw_live = LLMGateway(primary=fake, cache=cache, mode="live")
    out1, meta1 = parse_tier2("namak gupta aunty ko likh do", products, customers, gateway=gw_live)
    assert fake.calls == 1
    assert meta1.meta.provider == "fake_ollama"

    # Replay mode serves identical output without calling provider
    gw_replay = LLMGateway(primary=FakeLLMProvider(fail=True), cache=cache, mode="replay")
    # Match cache key using same provider name/model
    gw_replay.primary.name = "fake_ollama"
    gw_replay.primary.model = "qwen2.5:3b"
    out2, meta2 = parse_tier2("namak gupta aunty ko likh do", products, customers, gateway=gw_replay)
    assert meta2.meta.from_cache is True
    assert out2["items"][0]["sku"] == out1["items"][0]["sku"]

    # Off mode uses deterministic fallback cleanly
    gw_off = LLMGateway(primary=FakeLLMProvider(fail=True), cache=cache, mode="off")
    out_off, meta_off = parse_tier2("namak gupta aunty ko likh do", products, customers, gateway=gw_off)
    assert meta_off.meta.provider == "fallback"
    assert out_off["payment"] == "udhaar"
