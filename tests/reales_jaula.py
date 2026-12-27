# SPDX-License-Identifier: Apache-2.0
"""Launchers de verdad (Lutris y Minigalaxy, de Ubuntu) dentro de la jaula: ¿abren su ventana? Y la imitación de NIKKE, enjaulada."""
import os, subprocess, sys, time
from correr import ctl
from jaula import prepare, sh, H
import launchers as L
os.environ["DISPLAY"] = ":7"
what = sys.argv[1]
ctl("apagar"); prepare(); os.makedirs("/tmp/cap", exist_ok=True); os.chmod("/tmp/cap", 0o777)
if what == "nikke":
    L.serve(); L.clean(); sh(f"mkdir -p {H}/Juegos/nikke; cp {L.ME} {H}/Juegos/nikke/nikke-launcher; chmod 755 {H}/Juegos/nikke/nikke-launcher; chown -R prueba: {H}/Juegos")
    for how in ("k2f", "update", "todo", "inyecta"):
        for cage in (False, True):
            L.clean(); r = sh(f"su prueba -c 'cd / && {'agentblock-jaula ' if cage else ''}{H}/Juegos/nikke/nikke-launcher {how}'"); time.sleep(.3)
            print(f"{how:8} {'jaula' if cage else 'libre'}: {L.got()}", "| bajó el código malo:", L.gets, r.stderr[-200:] if "-v" in sys.argv else "")
else:
    sh(f"pkill -f games/{what}"); p = subprocess.Popen(["su", "prueba", "-c", f"cd / && DISPLAY=:7 GDK_BACKEND=x11 agentblock-jaula /usr/games/{what} > /tmp/cap/{what}.log 2>&1"])
    for _ in range(22):
        time.sleep(2); w = sh(f"xdotool search --onlyvisible --name '' getwindowname %@").stdout.strip()
        if what in w.lower(): time.sleep(5); break
    sh(f"import -window root /tmp/cap/{what}.png"); print(what, "ventanas:", w.replace("\n", ", ")[:200], "| sigue vivo:", p.poll() is None); print(open(f"/tmp/cap/{what}.log").read()[-900:])
    print(sh("ps -eo user,args | grep -E 'games/' | grep -v grep | head -3").stdout); sh(f"pkill -f games/{what}")
