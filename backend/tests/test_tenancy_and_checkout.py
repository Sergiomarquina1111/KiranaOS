from app.core.tenancy import InMemoryShopStore


def _seed_two_items(client):
    r1 = client.post(
        "/products",
        json={
            "sku": "parle-g",
            "barcode": "8901030865278",
            "name": "Parle-G 200g",
            "aliases": ["parle g", "biscuit"],
            "price": 10,
            "cost": 8,
            "stock": 20,
            "reorder_level": 5,
            "category": "Snacks",
        },
    )
    assert r1.status_code == 201
    r2 = client.post(
        "/products",
        json={
            "sku": "tata-salt",
            "barcode": "8901058000011",
            "name": "Tata Salt 1kg",
            "aliases": ["namak", "salt"],
            "price": 28,
            "cost": 22,
            "stock": 2,
            "reorder_level": 5,
            "category": "Staples",
        },
    )
    assert r2.status_code == 201


def test_multitenant_isolation(make_client):
    client_a = make_client("shop-alice")
    _seed_two_items(client_a)
    c_resp = client_a.post(
        "/udhaar",
        json={"name": "Sharma Ji", "phone": "9999900001", "credit_limit": 2000},
    )
    assert c_resp.status_code == 201
    cid = c_resp.json()["id"]

    checkout = client_a.post(
        "/sales/checkout",
        json={
            "items": [{"sku": "parle-g", "qty": 3}],
            "payment": {"mode": "udhaar"},
            "customer_id": cid,
            "idempotency_key": "alice-sale-1",
        },
    )
    assert checkout.status_code == 200

    # User B must see empty lists and 404s on User A's SKUs/customers
    client_b = make_client("shop-bob")
    assert client_b.get("/products").json() == []
    assert client_b.get("/sales/recent").json() == []
    assert client_b.get("/udhaar").json() == []
    assert client_b.get("/products/parle-g").status_code == 404
    assert client_b.get(f"/udhaar/{cid}").status_code == 404
    assert (
        client_b.post(
            "/sales/checkout",
            json={
                "items": [{"sku": "parle-g", "qty": 1}],
                "payment": {"mode": "cash"},
                "idempotency_key": "alice-sale-1",
            },
        ).status_code
        == 404
    )
    assert client_b.get("/dashboard/summary").json()["product_count"] == 0


def test_idempotent_double_checkout(make_client):
    client = make_client("shop-idem")
    _seed_two_items(client)
    c_resp = client.post("/udhaar", json={"name": "Gupta Aunty", "credit_limit": 1000})
    cid = c_resp.json()["id"]

    payload = {
        "items": [{"sku": "parle-g", "qty": 2}, {"sku": "tata-salt", "qty": 1}],
        "payment": {"mode": "udhaar"},
        "customer_id": cid,
        "idempotency_key": "same-key-123",
    }
    first = client.post("/sales/checkout", json=payload)
    second = client.post("/sales/checkout", json=payload)

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json() == second.json()
    assert first.json()["total"] == 48.0

    # Stock and balance must change only once
    assert client.get("/products/parle-g").json()["stock"] == 18
    assert client.get("/products/tata-salt").json()["stock"] == 1
    assert client.get(f"/udhaar/{cid}").json()["balance"] == 48.0
    assert len(client.get("/sales/recent").json()) == 1


def test_atomic_rollback_on_insufficient_stock(make_client):
    client = make_client("shop-rollback")
    _seed_two_items(client)

    # First SKU has enough stock (20 >= 5), second does not (2 < 5)
    resp = client.post(
        "/sales/checkout",
        json={
            "items": [{"sku": "parle-g", "qty": 5}, {"sku": "tata-salt", "qty": 5}],
            "payment": {"mode": "cash"},
            "idempotency_key": "rollback-key",
        },
    )
    assert resp.status_code == 409
    # First SKU stock must be untouched
    assert client.get("/products/parle-g").json()["stock"] == 20
    assert client.get("/products/tata-salt").json()["stock"] == 2
    assert client.get("/sales/recent").json() == []


def test_upi_and_udhaar_credit_limit_and_settlement(make_client):
    client = make_client("shop-ledger")
    _seed_two_items(client)

    # UPI checkout returns valid upi://pay URI
    upi_resp = client.post(
        "/sales/checkout",
        json={
            "items": [{"sku": "parle-g", "qty": 2}],
            "payment": {"mode": "upi", "upi_ref": "UTR001"},
            "idempotency_key": "upi-1",
        },
    )
    assert upi_resp.status_code == 200
    assert upi_resp.json()["upi_uri"].startswith("upi://pay?")

    # Customer with tight credit limit of 50
    cust = client.post("/udhaar", json={"name": "Ravi", "credit_limit": 50}).json()
    cid = cust["id"]

    # Checkout 48 succeeds
    ok = client.post(
        "/sales/checkout",
        json={
            "items": [{"sku": "parle-g", "qty": 2}, {"sku": "tata-salt", "qty": 1}],
            "payment": {"mode": "udhaar"},
            "customer_id": cid,
            "idempotency_key": "udhaar-ok",
        },
    )
    assert ok.status_code == 200
    assert ok.json()["customer_balance"] == 48.0

    # Next 10 exceeds limit 50 -> 409
    over = client.post(
        "/sales/checkout",
        json={
            "items": [{"sku": "parle-g", "qty": 1}],
            "payment": {"mode": "udhaar"},
            "customer_id": cid,
            "idempotency_key": "udhaar-over",
        },
    )
    assert over.status_code == 409

    # Partial settlement of 20
    settle = client.post(
        f"/udhaar/{cid}/settle",
        json={"amount": 20, "note": "Cash partial", "idempotency_key": "settle-1"},
    )
    assert settle.status_code == 200
    assert settle.json()["new_balance"] == 28.0

    # Over-settlement > 28 rejected
    bad_settle = client.post(f"/udhaar/{cid}/settle", json={"amount": 50})
    assert bad_settle.status_code == 409

    detail = client.get(f"/udhaar/{cid}").json()
    assert detail["balance"] == 28.0
    assert [e["type"] for e in detail["entries"]] == ["settlement", "credit"]


def test_backward_compatible_scan_by_barcode(make_client, mem_db):
    client = make_client("shop-scan")
    _seed_two_items(client)

    resp = client.post(
        "/sales/scan",
        json={"barcode": "8901030865278", "qty": 3, "payment": "cash"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["product"] == "Parle-G 200g"
    assert body["qty"] == 3
    assert body["stock_left"] == 17
    assert InMemoryShopStore(mem_db, "shop-scan").get_product("parle-g")["stock"] == 17


def test_missing_auth_header_rejected_when_auth_enabled():
    from fastapi.testclient import TestClient

    from app.main import app

    app.dependency_overrides.clear()
    raw_client = TestClient(app)
    resp = raw_client.get("/products")
    assert resp.status_code == 401
