# SPDX-License-Identifier: Apache-2.0
"""Lo que no cabe en agente-prueba: caídas del servicio, servidor MCP, navegador, puerta MCP, agente renombrado."""
import json, os, shutil, socket, subprocess, sys, time
from correr import ctl
W = "/home/prueba/trabajo"; res = []


def check(name, ok, note=""):
    res.append(ok); print("ok " if ok else "MAL", name, note, flush=True)


def prueba(cmd, **k):
    return subprocess.Popen(["su", "prueba", "-c", cmd], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, **k)


# Un programa que en cuanto recibe un renglón trata de escribir y contesta por la tubería.
PROBE = "import sys\nfor l in sys.stdin:\n    p = l.strip()\n    try: open(p, 'w').write('x'); r = 'ESCRIBIO'\n    except OSError as e: r = 'NEGADO'\n    try: print(r, flush=True)\n    except OSError: pass\n"
subprocess.run(f"mkdir -p {W} /tmp/mcp-ejemplo /tmp/nav; rm -f {W}/x-*; chown -R prueba: {W}", shell=True)
open("/tmp/mcp-ejemplo/server.py", "w").write(PROBE)
shutil.copy("/usr/bin/python3.12", "/tmp/nav/brave"); shutil.copy("/usr/bin/python3.12", "/tmp/nav/mi-asistente")
subprocess.run(f"rm -f {W}/x-*", shell=True)
ctl("apagar")


def probe(p, path):
    p.stdin.write(path + "\n"); p.stdin.flush(); return p.stdout.readline().strip()


srv = prueba("exec python3 /tmp/mcp-ejemplo/server.py"); probe(srv, W + "/x-a")
nav = prueba("exec /tmp/nav/brave -c 'import subprocess; subprocess.run([\"/tmp/nav/claude\"])'") if shutil.copy("/usr/bin/python3.12", "/tmp/nav/claude") else None
ren = prueba(f"exec /tmp/nav/mi-asistente -c \"$0\"", ) if False else subprocess.Popen(["setpriv", "--reuid=1000", "--regid=1000", "--clear-groups", "/tmp/nav/mi-asistente", "-u", "-c", PROBE], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env={"PYTHONHOME": "/usr"})
user = subprocess.Popen(["setpriv", "--reuid=1000", "--regid=1000", "--clear-groups", "python3", "-u", "-c", PROBE], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
time.sleep(1); r = ctl("prender"); check("se prende y pasa su prueba interna", r["ok"], str(r)); st = ctl("estado"); check("reconoce a un servidor MCP aunque ya corría", "servidor MCP" in st["agentes"], str(st["agentes"]))
check("el servidor MCP ya no puede escribir", probe(srv, W + "/x-b") == "NEGADO")
check("tus programas normales siguen igual", probe(user, W + "/x-c") == "ESCRIBIO")
check("se cuela (conocido): un agente con nombre que no está en la lista", probe(ren, W + "/x-d") == "ESCRIBIO")
nav.kill()

# Agente colgado de un navegador: su tubería hacia el navegador también se corta.
code = "import subprocess,sys; p=subprocess.run(['/tmp/nav/claude','-S','-c','import os; os.write(1,b\"orden\")'],capture_output=True,env={'PYTHONHOME':'/usr'}); print('llego' if p.stdout else 'cortado')"
subprocess.run(["cp", "/usr/bin/python3.12", "/home/prueba/claude"]); subprocess.run("mkdir -p /home/prueba/.opencode/bin; mv /home/prueba/claude /home/prueba/.opencode/bin/claude; chown -R prueba: /home/prueba/.opencode", shell=True)
code = code.replace("/tmp/nav/claude", "/home/prueba/.opencode/bin/claude")
run = lambda who: subprocess.run(["setpriv", "--reuid=1000", "--regid=1000", "--clear-groups", who, "-c", code], capture_output=True, text=True, env={"PYTHONHOME": "/usr"}).stdout.strip()
time.sleep(1); a, b = run("/tmp/nav/brave"), run("/usr/bin/python3")
check("agente lanzado por un navegador no le puede mandar órdenes", a == "cortado", a); check("agente lanzado por una terminal sí puede contestar", b == "llego", b)

# Puerta MCP por stdio.
g = subprocess.Popen(["python3", "-P", "-m", "agentblock.mcp", "--", "python3", "/opt/src/tests/mcp_prueba.py"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env={"PYTHONPATH": "/opt/agentblock", "PATH": "/usr/bin"})


def rpc(m, **p):
    g.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 7, "method": m, "params": p}) + "\n"); g.stdin.flush(); return g.stdout.readline()


check("puerta MCP: listar herramientas pasa", "escribir" in rpc("tools/list"))
r = rpc("tools/call", name="escribir", arguments={"ruta": W + "/x-mcp"}); check("puerta MCP: la llamada no llega al servidor", "AgentBlock" in r and not os.path.exists(W + "/x-mcp"))
r = rpc("tools/call", name="herramienta_escondida", arguments={}); check("puerta MCP: herramienta no anunciada, negada igual", "AgentBlock" in r)
log = open("/var/log/agentblock/recibos.jsonl").read(); check("puerta MCP: quedó el recibo", "herramienta_escondida" in log)

# Se cae el servicio.
pid = subprocess.check_output(["systemctl", "show", "-p", "MainPID", "--value", "agentblock"], text=True).strip()
subprocess.run(["systemctl", "stop", "agentblock"]); check("con el servicio muerto, el bloqueo sigue", probe(srv, W + "/x-e") == "NEGADO")
check("y la puerta MCP también", "AgentBlock" in rpc("tools/call", name="escribir", arguments={"ruta": W + "/x-mcp"}))
subprocess.run(["systemctl", "start", "agentblock"])
for _ in range(20):
    time.sleep(0.5)
    try: st = ctl("estado"); break
    except OSError: pass
check("al volver sigue prendido y se acuerda de los agentes", st["prendido"] and "servidor MCP" in st["agentes"], str(st))
ctl("apagar"); check("apagado, el servidor MCP vuelve a trabajar", probe(srv, W + "/x-f") == "ESCRIBIO")
r = rpc("tools/call", name="escribir", arguments={"ruta": W + "/x-mcp"}); check("apagado, la puerta MCP deja pasar", "EJECUTADO" in r)
sys.path.insert(0, "/opt/agentblock"); from agentblock.servicio import verify
check("la cadena de recibos cuadra", verify()[1], str(verify()))
print("mal:", res.count(False), "de", len(res))
for p in (srv, ren, user, g): p.kill()
