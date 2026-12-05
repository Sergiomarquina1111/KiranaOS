from app.core.llm import LLMCallMeta, LLMGateway, LLMProvider, LLMResult, ReplayCache
from app.core.tenancy import InMemoryShopStore
from app.services.voice.tier2 import Tier2CartItem, Tier2CartSchema
from seed.seed_shop import seed_shop_data


class _SpyLLM(LLMProvider):
    name = "spy"
    model = "spy-3b"

    def __init__(self):
        self.calls = 0

    def generate_structured(self, schema, prompt, system_prompt="", timeout=None):
        self.calls += 1
        return LLMResult(
            data=Tier2CartSchema(
                items=[
                    Tier2CartItem(sku="surf-excel-500g", qty=1),
                    Tier2CartItem(sku="tata-salt-1kg", qty=1),
                ],
                payment="udhaar",
                customer_id="gupta-aunty",
            ),
            meta=LLMCallMeta(provider=self.name, model=self.model, tokens_in=50, tokens_out=20, latency_ms=10.0),
        )


def test_voice_parse_endpoint_under_llm_off(make_client, mem_db):
    client = make_client("voice-shop")
    seed_shop_data(InMemoryShopStore(mem_db, "voice-shop"), seed=42, days=30)

    resp = client.post("/voice/parse", json={"utterance": "paanch Parle-G, ek Maggi, Sharma ji ke udhaar me likh do"})
    assert resp.status_code == 200
    body = resp.json()
    assert {(i["sku"], i["qty"]) for i in body["items"]} == {("parle-g-200g", 5), ("maggi-70g", 1)}
    assert body["payment"] == "udhaar"
    assert body["customer_id"] == "sharma-family"


def test_cascade_skips_llm_on_high_conf_and_escalates_on_low_conf(tmp_path):
    from app.core.tenancy import MemoryDatabase
    from app.services.voice.router import route_voice_parse

    db = MemoryDatabase(persist_path=None)
    store = InMemoryShopStore(db, "router-shop")
    seed_shop_data(store, seed=42, days=30)
    products = store.list_products()
    customers = store.list_customers()

    spy = _SpyLLM()
    gw = LLMGateway(primary=spy, cache=ReplayCache(tmp_path / "r.json"), mode="live")

    # High confidence utterance should stay at Tier 1 (0 LLM calls)
    r1 = route_voice_parse("2 Parle-G, 1 Maggi", products, customers, mode="cascade", threshold=0.78, gateway=gw)
    assert r1["escalated"] is False
    assert r1["tier_used"] == "tier1"
    assert spy.calls == 0

    # Ambiguous contextual utterance should escalate to Tier 2
    r2 = route_voice_parse(
        "bhai woh chhota surf aur namak, Gupta aunty ko likh dena",
        products,
        customers,
        mode="cascade",
        threshold=0.78,
        gateway=gw,
    )
    assert r2["escalated"] is True
    assert spy.calls == 1
    assert {(i["sku"], i["qty"]) for i in r2["items"]} == {("surf-excel-500g", 1), ("tata-salt-1kg", 1)}
    assert r2["customer_id"] == "gupta-aunty"
