# SPDX-License-Identifier: Apache-2.0
"""Prueba el apagado con la contraseña de verdad (polkit) desde la ventana ya abierta en :7."""
import os, pty, select, subprocess, sys, time
os.environ["DISPLAY"] = ":7"; O = "/tmp/cap/"
state = lambda: open("/run/agentblock/estado").read()
click = lambda: subprocess.run(["xdotool", "click", "1"])  # sin mover el ratón, a propósito
shot = lambda n: subprocess.run(["import", "-window", "root", O + n + ".png"])
P = [p for p in subprocess.check_output(["pgrep", "-f", "agentblock.ventana"], text=True).split() if open(f"/proc/{p}/comm").read() == "python3\n"][0]
pid, fd = pty.fork()
if pid == 0:
    os.setgid(1000); os.setuid(1000); os.execv("/usr/bin/pkttyagent", ["pkttyagent", "--process", P])


def wait(word, secs):
    buf, end = "", time.time() + secs
    while time.time() < end and word not in buf:
        if select.select([fd], [], [], 0.3)[0]:
            buf += os.read(fd, 999).decode()
    return buf


time.sleep(4)
click(); b = wait("assword", 15); print("polkit pide:", " ".join(b.split())[:200]); shot("esperando")
os.write(fd, b"mala-clave\n"); wait("FAILED", 12); time.sleep(3); shot("clave-mala"); print("con clave mala:", state())
time.sleep(7); click(); print("vuelve a pedir:", "assword" in wait("assword", 15)); os.write(fd, b"prueba-vm\n"); wait("COMPLETE", 10); time.sleep(3); shot("final"); print("con clave buena:", state())
