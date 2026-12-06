# KiranaOS Local MCP Server

Exposes all KiranaOS **read** and **draft** tools over stdio JSON-RPC 2.0 (`PROTOCOL_VERSION=2024-11-05`).
Confirmation/mutation actions (`POST /agent/actions/{id}/confirm`) are intentionally **not** exposed via MCP and always require an authenticated single-use confirmation token inside KiranaOS.

## Configuration

Set `KIRANA_SHOP_UID` (default `demo-shop`) to scope every tool call to a single store:

```json
{
  "mcpServers": {
    "kirana-os": {
      "command": "backend/.venv/Scripts/python.exe",
      "args": ["-m", "mcp_server.server"],
      "cwd": "backend",
      "env": {
        "KIRANA_SHOP_UID": "demo-shop",
        "STORAGE_BACKEND": "memory"
      }
    }
  }
}
```
