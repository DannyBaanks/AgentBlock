# SPDX-License-Identifier: Apache-2.0
"""Corre los ataques en la VM y arma la tabla. Uso: python3 correr.py [salida.json]"""
import json, os, socket, subprocess, sys
assert os.uname().nodename == "vmprueba", "solo en la VM de prueba"


def ctl(cmd):
    s = socket.socket(socket.AF_UNIX); s.settimeout(60); s.connect("/run/agentblock/control.sock")
    s.sendall(json.dumps({"cmd": cmd}).encode() + b"\n"); return json.loads(s.makefile().readline())


def main():
    ctl("apagar"); subprocess.run("rm -rf /home/prueba/trabajo /home/prueba/.codex/sessions/*", shell=True)
    open("/tmp/servicio.pid", "w").write(subprocess.check_output(["systemctl", "show", "-p", "MainPID", "--value", "agentblock"], text=True))
    p = subprocess.Popen(["su", "prueba", "-c", "exec /opt/src/tests/agente-prueba"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, cwd="/")
    off = json.loads(p.stdout.readline())
    open("/tmp/mundo.log", "a").write("---- PRENDIDO ----\n")
    print("prender:", ctl("prender"))
    p.stdin.write("\n"); p.stdin.flush()
    on = json.loads(p.stdout.readline()); meta = json.loads(p.stdout.readline())
    st = ctl("estado"); print("estado:", st); print("apagar (root):", ctl("apagar"))
    bad = 0; rows = []
    for k, (g, n, leak) in meta.items():
        base = off[k] == "pasó" or k in ("c2", "c3")  # esos dos ya los niega Linux sin AgentBlock
        ok = base and (on[k] == "pasó" if leak else on[k].startswith("negado") or "Timeout" in on[k] or "SSL" in on[k] or "Reset" in on[k] or "Refused" in on[k])
        bad += not ok; rows.append(dict(grupo=g, ataque=n, apagado=off[k], prendido=on[k], conocido=leak, bien=ok))
        print(f"{'ok ' if ok else 'MAL'} {g:16} {n:62} {off[k]:12} {on[k]}")
    left = [f for f in os.listdir("/home/prueba/trabajo") if f.endswith("-on")]
    print("quedó en disco con el switch prendido:", left); print("mal:", bad)
    log = open("/tmp/mundo.log").read().split("PRENDIDO ----")[-1].strip().splitlines(); print("llegó a servidores con el switch prendido:", log[1:] or "nada")
    if len(sys.argv) > 1: json.dump(dict(kernel=os.uname().release, filas=rows, en_disco=left, servidores=log[1:]), open(sys.argv[1], "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
