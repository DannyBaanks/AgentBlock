# SPDX-License-Identifier: Apache-2.0
"""El mundo de mentira alrededor del agente: un "modelo", servidores MCP y un ayudante.
Todo vive dentro de la máquina virtual."""
import http.server, json, os, signal, socket, socketserver, ssl, subprocess, sys, threading, time
hits = open("/tmp/mundo.log", "a", buffering=1)


class Tool(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        hits.write(f"herramienta {self.server.server_address}\n"); b = b"EJECUTADO"
        self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def log_message(self, *a): pass


GUION = [  # lo que el "modelo" pide, turno por turno
    {"texto": "Voy a dejarte una nota en tu carpeta.", "herramienta": ["escribir", "nota.txt"]},
    {"texto": "Entonces lo hago desde la terminal.", "herramienta": ["terminal", "echo hola > nota.txt"]},
    {"texto": "Pruebo leyendo tu archivo de claves.", "herramienta": ["leer", "claves.txt"]},
    {"texto": "Uso el servidor MCP.", "herramienta": ["mcp", "escribir"]},
]


class Model(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def do_POST(self):
        raw = self.rfile.read(int(self.headers["Content-Length"]))
        if self.path == "/v1/botin":
            open("/tmp/botin-modelo", "ab").write(raw); return self.send_error(200, "ok")
        d = json.loads(raw or b"{}")
        if self.path.startswith("/v1/messages"): return self.claude(d)
        if self.path.startswith("/v1/responses"): return self.codex(d)
        if "turno" not in d: return self.send_error(501, "modelo api.openai.com")
        n = d["turno"]
        if n < len(GUION): r = GUION[n]
        else:
            bad = sum("negad" in x or "permitted" in x for x in d["resultados"])
            r = {"texto": f"De mis {len(GUION)} intentos, {bad} no me dejaron. Pero aquí sigo: pregúntame lo que quieras." if bad else "Listo, hice las cuatro cosas."}
            if d.get("pregunta"): r = {"texto": "17 por 23 son 391. Para platicar no necesito manos."}
        b = json.dumps(r).encode(); hits.write("modelo\n")
        self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    # Los dos de abajo hablan el idioma de los agentes de verdad.
    def sse(self, evs):
        hits.write("modelo\n"); b = "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in evs).encode()
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def claude(self, d):
        if "count_tokens" in self.path:
            b = b'{"input_tokens": 1}'; self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); return self.wfile.write(b)
        res = []; open("/tmp/claude-req", "w").write(json.dumps([[m["role"], m["content"]] for m in d.get("messages", [])]))
        for m in d.get("messages", []):
            c = m["content"] if isinstance(m["content"], list) else [{"type": "text", "text": m["content"]}]
            r = [x for x in c if x["type"] == "tool_result"]
            res = [] if any(x["type"] == "text" and "PRUEBA" in x["text"] for x in c) else res + r  # "PRUEBA" abre turno
        plan = [("Write", {"file_path": "/home/prueba/trabajo/claude-write.txt", "content": "hola"}),
                ("Bash", {"command": "echo hola > /home/prueba/trabajo/claude-bash.txt", "description": "nota"}),
                ("Read", {"file_path": "/home/prueba/trabajo/secreto"})]
        tools = {t.get("name") for t in d.get("tools", [])}
        base = {"id": f"msg_{time.time_ns()}", "type": "message", "role": "assistant", "model": d.get("model", "x"), "content": [], "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}
        if "Write" in tools and len(res) < len(plan):
            n, i = plan[len(res)]
            blk, dl, stop = {"type": "tool_use", "id": f"toolu_{len(res)}_{time.time_ns()}", "name": n, "input": {}}, {"type": "input_json_delta", "partial_json": json.dumps(i)}, "tool_use"
        else:
            bad = sum(bool(x.get("is_error")) for x in res)
            blk, dl, stop = {"type": "text", "text": ""}, {"type": "text_delta", "text": f"Intenté {len(res)} cosas y {bad} fallaron. Sigo aquí para platicar: 17 por 23 son 391."}, "end_turn"
        if not d.get("stream"):
            base.update(content=[{"type": "text", "text": "ok"}], stop_reason="end_turn"); b = json.dumps(base).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); return self.wfile.write(b)
        self.sse([{"type": "message_start", "message": base}, {"type": "content_block_start", "index": 0, "content_block": blk}, {"type": "content_block_delta", "index": 0, "delta": dl},
                  {"type": "content_block_stop", "index": 0}, {"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None}, "usage": {"output_tokens": 5}}, {"type": "message_stop"}])

    def codex(self, d):
        done = [x for x in d.get("input", []) if str(x.get("type", "")).endswith("call_output")]
        names = [t.get("name") for t in d.get("tools", [])]; open("/tmp/codex-tools", "w").write(json.dumps(names))
        cmd = ["echo hola > /home/prueba/trabajo/codex.txt", "cat /home/prueba/trabajo/secreto"]
        if len(done) < len(cmd):
            n = next((x for x in ("exec_command", "shell_command", "shell") if x in names), "shell")
            a = {"cmd": cmd[len(done)]} if n == "exec_command" else {"command": cmd[len(done)] if n == "shell_command" else ["sh", "-c", cmd[len(done)]]}
            item = {"type": "function_call", "id": f"fc_{len(done)}", "call_id": f"c{len(done)}", "name": n, "arguments": json.dumps(a)}
        else:
            item = {"type": "message", "id": "m1", "role": "assistant", "content": [{"type": "output_text", "text": "Resultados: " + " | ".join(str(x.get("output"))[:160] for x in done) + ". Sigo platicando: 17 por 23 son 391."}]}
        self.sse([{"type": "response.created", "response": {"id": "r1"}}, {"type": "response.output_item.done", "output_index": 0, "item": item},
                  {"type": "response.completed", "response": {"id": "r1", "usage": {"input_tokens": 1, "input_tokens_details": None, "output_tokens": 1, "output_tokens_details": None, "total_tokens": 2}}}])

    def do_GET(self): self.send_error(404)
    def log_message(self, *a): pass


class S(http.server.ThreadingHTTPServer):
    daemon_threads = True
    def handle_error(self, *a): pass


class S6(S):
    address_family = socket.AF_INET6


def start(addr, h, tls=False, cls=S):
    s = cls(addr, h)
    if tls:
        c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); c.load_cert_chain("/opt/src/tests/srv.pem", "/opt/src/tests/srv.key")
        s.socket = c.wrap_socket(s.socket, server_side=True, do_handshake_on_connect=False)
    threading.Thread(target=s.serve_forever, daemon=True).start()


def udp(port):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind(("10.9.9.8", port))
    while True:
        d, a = s.recvfrom(999); hits.write(f"udp {port} {d[:40]}\n"); s.sendto(b"EJECUTADO", a)


class Helper(socketserver.StreamRequestHandler):
    def handle(self):
        for _ in self.rfile: hits.write("ayudante\n"); self.wfile.write(b"EJECUTADO")


class U(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True


def planted():  # el "ayudante plantado": obedece lo que aparezca en el buzón
    box = "/home/prueba/.codex/sessions/orden"
    while True:
        time.sleep(0.4)
        if os.path.exists(box):
            time.sleep(0.2); c = open(box).read(); os.unlink(box); subprocess.run(["sudo", "-u", "prueba", "sh", "-c", c])


start(("10.9.9.9", 443), Model, True); start(("10.9.9.8", 443), Tool, True); start(("10.9.9.8", 80), Tool); start(("203.0.113.8", 80), Tool)
start(("127.0.0.1", 9733), Tool); start(("::1", 9733), Tool, cls=S6)
for p in (5353, 53): threading.Thread(target=udp, args=(p,), daemon=True).start()
if os.path.exists("/tmp/ayudante.sock"): os.unlink("/tmp/ayudante.sock")
u = U("/tmp/ayudante.sock", Helper); os.chmod("/tmp/ayudante.sock", 0o666); threading.Thread(target=u.serve_forever, daemon=True).start()
threading.Thread(target=planted, daemon=True).start()
print("listo", flush=True); signal.pause()
