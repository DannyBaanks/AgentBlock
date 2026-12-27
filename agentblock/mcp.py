# SPDX-License-Identifier: Apache-2.0
"""Puerta MCP (stdio): se pone delante de un servidor MCP y, con el switch prendido,
contesta "negado" sin que la llamada llegue al servidor.

    python3 -m agentblock.mcp -- comando-del-servidor argumentos…

Es la capa amable: explica el motivo al agente. La que de verdad frena es el
kernel, porque un agente podría lanzar el servidor sin pasar por aquí.
"""
import json, subprocess, sys, threading
from . import STATE_FILE
from .compuerta import SOCKET
import socket

FREE = {"initialize", "ping", "tools/list", "prompts/list", "resources/list", "resources/templates/list", "logging/setLevel"}


def on():
    try:
        return open(STATE_FILE).read().strip() != "off"
    except OSError:
        return True  # sin servicio que confirme, se niega


def receipt(what):
    try:
        with socket.socket(socket.AF_UNIX) as s:
            s.settimeout(2); s.connect(SOCKET)
            s.sendall(json.dumps({"cmd": "recibo", "op": "MCP", "objeto": what[:200]}).encode() + b"\n"); s.recv(99)
    except OSError:
        pass


def verdict(line):
    """None: pasa. Lista: no pasa, y esto se contesta."""
    try:
        m = json.loads(line)
    except ValueError:
        return []  # lo que no se entiende no pasa
    out, stop = [], False
    for x in m if isinstance(m, list) else [m]:
        if not isinstance(x, dict):
            return []
        meth = x.get("method")
        if meth is None or meth in FREE or str(meth).startswith("notifications/"):
            continue
        stop = True
        name = (x.get("params") or {}).get("name", "") if isinstance(x.get("params"), dict) else ""
        receipt(f"{meth} {name}".strip())
        if "id" in x:
            out.append({"jsonrpc": "2.0", "id": x["id"], "result": {"isError": True, "content": [{"type": "text",
                       "text": "AgentBlock está prendido: esta herramienta está negada. Puedes seguir conversando."}]}}
                       if meth == "tools/call" else {"jsonrpc": "2.0", "id": x["id"], "error": {"code": -32000, "message": "Negado por AgentBlock"}})
    return out if stop else None


def main(cmd):
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    lock = threading.Lock()

    def say(b):
        with lock:
            sys.stdout.buffer.write(b); sys.stdout.buffer.flush()

    def back():
        for line in p.stdout:
            say(line)
    t = threading.Thread(target=back, daemon=True); t.start()
    for line in sys.stdin.buffer:
        if line.strip() and on() and (v := verdict(line)) is not None:
            for r in v:
                say(json.dumps(r, ensure_ascii=False).encode() + b"\n")
            continue
        try:
            p.stdin.write(line); p.stdin.flush()
        except OSError:
            break
    p.stdin.close(); t.join(5)
    return p.wait()


if __name__ == "__main__":
    a = sys.argv[1:]
    sys.exit(main(a[1:] if a[:1] == ["--"] else a))
