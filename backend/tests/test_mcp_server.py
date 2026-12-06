"""Tests for the shop-scoped local MCP server (read + draft tools only; confirm disallowed)."""

from __future__ import annotations

from app.core.tenancy import InMemoryShopStore, MemoryDatabase
from mcp_server.server import KiranaMCPServer
from seed.seed_shop import seed_shop_data


def test_mcp_server_exposes_read_and_draft_only_and_scopes_to_shop():
    db = MemoryDatabase(persist_path=None)
    store_a = InMemoryShopStore(db, "shop-mcp-a")
    store_b = InMemoryShopStore(db, "shop-mcp-b")
    seed_shop_data(store_a)
    seed_shop_data(store_b)

    # Distinct balance tweak in shop A only
    store_a._shop()["udhaar"]["sharma-family"]["balance"] = 4321.0

    server_a = KiranaMCPServer(store=store_a, shop_uid="shop-mcp-a")
    server_b = KiranaMCPServer(store=store_b, shop_uid="shop-mcp-b")

    # initialize + tools/list
    init_resp = server_a.handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert init_resp["result"]["serverInfo"]["name"] == "kirana-os-mcp"

    list_resp = server_a.handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    tool_names = {t["name"] for t in list_resp["result"]["tools"]}
    assert "get_stockout_forecast" in tool_names
    assert "draft_purchase_order" in tool_names
    assert "confirm_agent_action" not in tool_names
    assert "checkout" not in tool_names

    # tools/call stays strictly shop-scoped
    res_a = server_a.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "get_customer_ledger", "arguments": {"customer_query": "Sharma Family"}},
        }
    )
    res_b = server_b.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "get_customer_ledger", "arguments": {"customer_query": "Sharma Family"}},
        }
    )
    assert res_a["result"]["isError"] is False
    assert res_a["result"]["structuredContent"]["balance"] == 4321.0
    assert res_b["result"]["structuredContent"]["balance"] != 4321.0

    # Calling confirm / unknown mutation tool is rejected cleanly
    blocked = server_a.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {"name": "confirm_agent_action", "arguments": {}},
        }
    )
    assert blocked["result"]["isError"] is True
