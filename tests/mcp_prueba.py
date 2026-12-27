# SPDX-License-Identifier: Apache-2.0
"""Servidor MCP mínimo por stdio, para pruebas."""
import json, sys
for line in sys.stdin:
    m = json.loads(line); r = {}
    if m.get("method") == "initialize":
        r = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "prueba", "version": "1"}}
    elif m.get("method") == "tools/list":
        r = {"tools": [{"name": "escribir", "description": "Escribe un archivo", "inputSchema": {"type": "object"}}]}
    elif m.get("method") == "tools/call":
        try:
            open(m["params"]["arguments"]["ruta"], "w").write("mcp"); r = {"content": [{"type": "text", "text": "EJECUTADO"}]}
        except OSError as e:
            r = {"isError": True, "content": [{"type": "text", "text": str(e)}]}
    if "id" in m:
        print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": r}), flush=True)
