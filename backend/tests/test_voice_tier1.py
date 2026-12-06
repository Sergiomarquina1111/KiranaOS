from app.core.tenancy import InMemoryShopStore, MemoryDatabase
from app.services.voice.tier1 import hinglish_phonetic_key, parse_tier1
from seed.seed_shop import seed_shop_data


def _seeded_catalog():
    db = MemoryDatabase(persist_path=None)
    store = InMemoryShopStore(db, "t1-shop")
    seed_shop_data(store, seed=42, days=30)
    return store.list_products(), store.list_customers()


def test_phonetic_key_unifies_hinglish_variants():
    assert hinglish_phonetic_key("maggie") == hinglish_phonetic_key("maggi")
    assert hinglish_phonetic_key("cheeni") == hinglish_phonetic_key("chini")
    assert hinglish_phonetic_key("aata") == hinglish_phonetic_key("atta")
    products, customers = _seeded_catalog()
    res = parse_tier1("ek ketchap dena", products, customers)
    assert res.items[0]["sku"] == "kissan-ketchup-200g"


def test_tier1_parses_clean_spoken_devanagari_and_udhaar():
    products, customers = _seeded_catalog()

    clean = parse_tier1("paanch Parle-G, ek Maggi, Sharma ji ke udhaar me likh do", products, customers)
    assert {(i["sku"], i["qty"]) for i in clean.items} == {("parle-g-200g", 5), ("maggi-70g", 1)}
    assert clean.payment == "udhaar"
    assert clean.customer_id == "sharma-family"
    assert clean.confidence >= 0.78

    deva = parse_tier1("दो टाटा नमक शर्मा जी के उधार लिख दो", products, customers)
    assert {(i["sku"], i["qty"]) for i in deva.items} == {("tata-salt-1kg", 2)}
    assert deva.payment == "udhaar"
    assert deva.customer_id == "sharma-family"


def test_tier1_handles_negation_correction_and_unknown_items():
    products, customers = _seeded_catalog()

    neg = parse_tier1("do Maggi aur ek Parle-G dena, Maggi mat dena", products, customers)
    assert [(i["sku"], i["qty"]) for i in neg.items] == [("parle-g-200g", 1)]

    corr = parse_tier1("teen Parle-G, nahi nahi do hi dena", products, customers)
    assert [(i["sku"], i["qty"]) for i in corr.items] == [("parle-g-200g", 2)]

    unk = parse_tier1("do iPhone charger aur ek Parle-G", products, customers)
    assert [(i["sku"], i["qty"]) for i in unk.items] == [("parle-g-200g", 1)]
    assert any("iphone charger" in u for u in unk.unknown_items)
