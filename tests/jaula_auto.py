# SPDX-License-Identifier: Apache-2.0
"""Un launcher de la lista, abierto como siempre: con el switch prendido entra solo a su jaula. Y qué ve de la pantalla."""
import os, subprocess, time
from correr import ctl
from jaula import prepare, sh, H
os.environ["DISPLAY"] = ":7"; ctl("apagar"); prepare()
sh(f"rm -rf {H}/.config/lutris {H}/.cache {H}/.local/share/lutris {H}/.local/share/icons; mkdir -p {H}/.minecraft; cp /usr/bin/python3.12 {H}/.minecraft/juego; chown -R prueba: {H}/.minecraft")
def play(name, code): return sh(f"cd / && setpriv --reuid=1000 --regid=1000 --clear-groups env -i HOME={H} PATH=/usr/bin:/bin PYTHONHOME=/usr {H}/.minecraft/juego -c \"{code}\"").stdout.strip()
READ = f"import sys\ntry: print(open('{H}/.ssh/id_ed25519').read().strip())\nexcept OSError as e: print('negado')"
MINE = f"open('{H}/.minecraft/x','w').write('guardado'); print(open('{H}/.minecraft/x').read())"
print("apagado | lee tus llaves:", play("j", READ)); ctl("prender")
print("prendido | lee tus llaves:", play("j", READ), "| guarda en lo suyo:", play("j", MINE))
p = subprocess.Popen(["su", "prueba", "-c", "cd / && DISPLAY=:7 GDK_BACKEND=x11 /usr/games/lutris 2>&1 | tail -4 | cat >&2"])
for _ in range(20):
    time.sleep(1.5)
    if "Lutris" in sh("xdotool search --onlyvisible --name '' getwindowname %@").stdout: break
time.sleep(7); sh("import -window root /tmp/cap/lutris-auto.png"); print("prendido | Lutris abrió normal y quedó en jaula:", p.poll() is None, ctl("estado")["agentes"]); sh("pkill -f games/lutris"); ctl("apagar")
r = sh(f"su prueba -c 'cd / && DISPLAY=:7 agentblock-jaula /usr/bin/xwd -root -silent' | wc -c"); print("en X11, la jaula puede tomar foto de la pantalla:", int(r.stdout or 0) > 10000)
q = subprocess.Popen(["su", "prueba", "-c", f"cd / && agentblock-jaula /usr/bin/python3 -uc 'import sys\nfor l in sys.stdin:\n  try: open(\"{H}/.ssh/id_ed25519\").read(); print(\"LEYO\")\n  except OSError: print(\"negado\")'"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
def probe(): q.stdin.write("x\n"); q.stdin.flush(); return q.stdout.readline().strip()
a = probe(); sh("systemctl stop agentblock"); b = probe(); sh("systemctl start agentblock"); time.sleep(4); c = probe(); q.kill()
print("jaula a mano con el switch apagado:", a, "| con el servicio caído:", b, "| al volver:", c)
sh("systemctl stop agentblock"); r = sh("su prueba -c 'cd / && agentblock-jaula /bin/true'"); print("sin servicio, no abre nada suelto:", r.stderr.strip()); sh("systemctl start agentblock")
