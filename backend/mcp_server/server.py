"""Stdio JSON-RPC 2.0 MCP server exposing read + draft tools only (never confirm/mutate)."""

from __future__ import annotations

import json
import os
import sys
from typing import Any

from app.core.tenancy import ShopStore, create_shop_store
from app.services.agent.sanitizer import sanitize_tool_payload
from app.services.tools.registry import TOOL_REGISTRY

PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "kirana-os-mcp", "version": "0.3.0"}


class KiranaMCPServer:
    """Shop-scoped MCP server exposing read and draft tools (confirm explicitly disallowed)."""

    def __init__(self, store: ShopStore | None = None, shop_uid: str | None = None) -> None:
        uid = shop_uid or os.getenv("KIRANA_SHOP_UID", "demo-shop")
        self.shop_uid = uid
        self.store = store if store is not None else create_shop_store(uid)

    def list_tools(self) -> list[dict[str, Any]]:
        tools = []
        for name, spec in TOOL_REGISTRY.items():
            # Strictly read + draft only (never confirm/mutate)
            if spec.kind not in {"read", "draft"}:
                continue
            tools.append(
                {
                    "name": name,
                    "description": f"[{spec.kind.upper()} | shop={self.shop_uid}] {spec.description}",
                    "inputSchema": spec.args_schema.model_json_schema(),
                }
            )
        return tools

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        spec = TOOL_REGISTRY.get(name)
        if spec is None or spec.kind not in {"read", "draft"}:
            return {
                "isError": True,
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(
                            {
                                "error": f"Tool '{name}' is not allowed. Only read and draft tools are exposed; confirm must occur in KiranaOS UI."
                            }
                        ),
                    }
                ],
            }

        try:
            validated = spec.args_schema.model_validate(arguments or {})
            raw = spec.fn(self.store, validated)
            sanitized = sanitize_tool_payload(raw)
            return {
                "isError": False,
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(sanitized, ensure_ascii=False, indent=2),
                    }
                ],
                "structuredContent": sanitized,
            }
        except Exception as exc:
            return {
                "isError": True,
                "content": [{"type": "text", "text": json.dumps({"error": str(exc)})}],
            }

    def handle_message(self, msg: dict[str, Any]) -> dict[str, Any] | None:
        method = msg.get("method")
        msg_id = msg.get("id")
        params = msg.get("params") or {}

        # Notifications have no id and expect no response
        if method == "notifications/initialized":
            return None

        if method == "initialize":
            result = {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": SERVER_INFO,
            }
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": self.list_tools()}
        elif method == "tools/call":
            result = self.call_tool(
                name=str(params.get("name", "")),
                arguments=params.get("arguments"),
            )
        else:
            if msg_id is None:
                return None
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            }

        if msg_id is None:
            return None
        return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def serve_stdio() -> None:
    server = KiranaMCPServer()
    for line in sys.stdin:
        raw = line.strip()
        if not raw:
            continue
        try:
            msg = json.loads(raw)
        except json.JSONDecodeError as exc:
            sys.stdout.write(
                json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}}) + "\n"
            )
            sys.stdout.flush()
            continue

        resp = server.handle_message(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    serve_stdio()
