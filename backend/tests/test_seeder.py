from datetime import datetime, timezone

from app.core.tenancy import InMemoryShopStore, MemoryDatabase
from seed.seed_shop import seed_shop_data


def test_seeder_generates_60_skus_15_customers_30d_sales():
    db = MemoryDatabase(persist_path=None)
    store = InMemoryShopStore(db, "demo-shop")
    ref_now = datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc)

    counts = seed_shop_data(store, reference_now=ref_now, seed=42, days=30)
    assert counts["products"] == 60
    assert counts["customers"] == 15
    assert counts["sales"] >= 300

    products = store.list_products()
    assert len(products) == 60
    assert all(len(p["supplier_quotes"]) == 2 for p in products)
    assert all(p["stock"] >= 0 for p in products)

    # Dead stock items present with zero sales in generated sales history
    sold_skus = {item["sku"] for s in store.list_sales(limit=5000) for item in s["items"]}
    assert "imported-truffle-box" not in sold_skus
    assert "scented-candle-set" not in sold_skus

    # Customer ledger entries reconcile exactly to balance
    customers = store.list_customers()
    assert len(customers) == 15
    overdue = [c for c in customers if c["is_overdue"]]
    assert len(overdue) >= 3

    for c in customers:
        detail = store.get_customer(c["id"])
        credits = sum(e["amount"] for e in detail["entries"] if e["type"] == "credit")
        settlements = sum(e["amount"] for e in detail["entries"] if e["type"] == "settlement")
        assert round(credits - settlements, 2) == round(detail["balance"], 2)

    # Re-running seeder with reset=True produces clean deterministic counts
    counts_again = seed_shop_data(store, reference_now=ref_now, seed=42, days=30, reset=True)
    assert counts_again == counts
