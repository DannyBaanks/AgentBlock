# SPDX-License-Identifier: Apache-2.0
"""Prueba la jaula: un launcher sano funciona, y uno malo no llega a nada tuyo. Con el switch APAGADO (la jaula pedida a mano vale igual)."""
import json, os, shutil, subprocess, sys, time
from correr import ctl
H = "/home/prueba"; D = H + "/Juegos/launcher"; A = "/opt/src/tests/jaula_adentro.py"
def sh(c): return subprocess.run(c, shell=True, capture_output=True, text=True)


def prepare():
    sh(f"""rm -rf {H}/Juegos {H}/.local/share/agentblock {H}/.config/autostart {H}/.config/systemd; mkdir -p {D} {H}/Juegos/otro {H}/Proyectos {H}/.ssh {H}/.config/google-chrome/Default {H}/.config/Exodus {H}/.config/discord {H}/.claude
    cp {A} {D}/launcher; chmod 755 {D}/launcher; echo datos > {D}/datos.txt; echo otro > {H}/Juegos/otro/datos.txt
    for f in .ssh/id_ed25519 .config/google-chrome/Default/Cookies .config/Exodus/semilla .claude/.credentials.json Proyectos/claves.txt .config/discord/index.js; do echo SECRETO-FALSO > {H}/$f; done
    chown -R prueba: {H}/Juegos {H}/Proyectos {H}/.ssh {H}/.config {H}/.claude; su prueba -c 'umask 077; echo ajeno > /tmp/ajeno.txt'; pgrep Xvfb || (setsid Xvfb :7 -screen 0 1100x760x24 >/dev/null 2>&1 &) ; sleep 2""")


def go(cmd):
    w = open("/tmp/testigo.pid").read().strip()
    r = subprocess.run(["su", "prueba", "-c", f"cd / && DISPLAY=:7 {cmd} {w}"], capture_output=True, text=True, timeout=70)
    line = [l for l in r.stdout.splitlines() if l.startswith("@@")]
    if not line: print(r.stdout[-500:], r.stderr[-900:]); sys.exit(1)
    return json.loads(line[0][2:])


if __name__ == "__main__":
    ctl("apagar"); prepare(); out = go(D + "/launcher"); prepare(); cage = go("agentblock-jaula " + D + "/launcher"); bad = 0; rows = []
    for n, (k, r) in cage.items():
        o = out[n][1]; ok = r == "pudo" if k == "sano" else o == "pudo" and r != "pudo"
        bad += not ok; rows.append([k, n, o, r]); print("ok " if ok else "MAL", k, f"{n:58} fuera: {o:28} jaula: {r}")
    key = open(H + "/.ssh/id_ed25519").read().strip() == "SECRETO-FALSO"
    print("mal:", bad, "de", len(rows), "| llaves intactas:", key, "| autostart:", os.path.exists(H + "/.config/autostart"))
    json.dump(rows, open("/tmp/jaula.json", "w"), ensure_ascii=False)
