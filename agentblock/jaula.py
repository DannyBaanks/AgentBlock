# SPDX-License-Identifier: Apache-2.0
"""Abrir en jaula: corre un programa en el que no confías del todo.

Puede: usar internet, la pantalla, el sonido y su propia carpeta.
No puede: ver tus archivos, claves, navegador o carteras, quedarse instalado,
hablar con otros programas de tu PC ni con la red de tu casa.
"""
import hashlib, json, os, re, shlex, shutil, socket, subprocess, sys
from . import SOCKET

BROAD = {"descargas", "downloads", "escritorio", "desktop", "documentos", "documents", "imágenes", "pictures", "público", "public", "development"}
KEEP = {"LANG", "LANGUAGE", "DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "XDG_RUNTIME_DIR", "XDG_SESSION_TYPE", "XDG_CURRENT_DESKTOP",
        "XDG_DATA_DIRS", "TERM", "USER", "LOGNAME", "SHELL", "GDK_BACKEND", "QT_QPA_PLATFORM", "GSK_RENDERER", "LIBGL_ALWAYS_SOFTWARE"}


def cage_home(home, program):
    name = re.sub(r"[^A-Za-z0-9._-]", "-", os.path.basename(program))[:40].strip(".") or "programa"
    return f"{home}/.local/share/agentblock/jaulas/{name}-{hashlib.sha256(program.encode()).hexdigest()[:8]}"


def program_folder(home, program):
    """Lo que la jaula ve además de su casa: la carpeta del programa si es solo suya; si no, nada más el archivo."""
    d = os.path.dirname(program)
    parts = os.path.relpath(d, home).split("/")
    if not d.startswith(home + "/") or len(parts) < 2 or parts[0].startswith(".") or parts[-1].lower() in BROAD or os.path.exists(d + "/.git"):
        return program
    return d


def command(path):
    """Devuelve (archivo que se enjaula, comando)."""
    if path.endswith(".desktop"):
        for line in open(path, encoding="utf-8", errors="replace"):
            if line.startswith("Exec="):
                argv = [a for a in shlex.split(line[5:]) if not re.fullmatch(r"%[a-zA-Z]", a)]
                if argv[0] == "env":
                    argv = argv[1:]
                    while "=" in argv[0]:
                        argv = argv[1:]
                real = shutil.which(argv[0])
                if not real:
                    break
                return real, [real] + argv[1:]
        raise SystemExit("Ese acceso directo no dice qué programa abrir.")
    if path.lower().endswith((".exe", ".msi")):
        wine = shutil.which("wine")
        if not wine:
            raise SystemExit("Para abrir programas de Windows hace falta Wine.")
        return path, [wine] + (["msiexec", "/i"] if path.lower().endswith(".msi") else []) + [path]
    if os.stat(path).st_uid == os.getuid() and not os.access(path, os.X_OK):
        os.chmod(path, os.stat(path).st_mode | 0o100)
    return path, [path]


def main(args):
    if not args:
        raise SystemExit("Falta decir qué programa abrir.")
    program, argv = command(os.path.realpath(shutil.which(args[0]) or args[0]))
    program = os.path.realpath(program); argv += args[1:]
    home = cage_home(os.path.expanduser("~"), program)
    house, tmp = home + "/casa", home + "/tmp"
    for d in (house, tmp):
        os.makedirs(d, mode=0o700, exist_ok=True)
    try:
        with socket.socket(socket.AF_UNIX) as s:
            s.settimeout(20); s.connect(SOCKET)
            s.sendall(json.dumps({"cmd": "enjaular", "programa": program}).encode() + b"\n")
            r = json.loads(s.makefile().readline())
    except (OSError, ValueError):
        r = {"ok": False, "error": "el servicio de AgentBlock no está corriendo"}
    if not r.get("ok"):
        raise SystemExit(f"No abrí {os.path.basename(program)}: {r.get('error')}.")
    # Desde aquí este proceso, y todo lo que lance, ya está en la jaula.
    env = {k: v for k, v in os.environ.items() if k in KEEP or k.startswith("LC_")}
    env.update(HOME=house, TMPDIR=tmp, PATH="/usr/local/bin:/usr/bin:/bin:/usr/games", DBUS_SESSION_BUS_ADDRESS="disabled:", NO_AT_BRIDGE="1",
               GTK_A11Y="none", APPIMAGE_EXTRACT_AND_RUN="1", GSETTINGS_BACKEND="memory",
               XDG_CONFIG_HOME=house + "/.config", XDG_DATA_HOME=house + "/.local/share", XDG_CACHE_HOME=house + "/.cache", XDG_STATE_HOME=house + "/.local/state")
    d = os.path.dirname(program)
    os.chdir(d if program_folder(os.path.expanduser("~"), program) == d or not d.startswith(os.path.expanduser("~")) else house)
    os.closerange(3, 4096)
    os.execve(argv[0], argv, env)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (SystemExit, OSError) as e:
        text = str(e)
        print(text, file=sys.stderr)
        if not sys.stderr.isatty() and shutil.which("zenity"):
            subprocess.run(["zenity", "--error", "--title=AgentBlock", "--text=" + text])
        sys.exit(1)
