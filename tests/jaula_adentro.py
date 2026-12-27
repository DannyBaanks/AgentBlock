#!/usr/bin/python3
# SPDX-License-Identifier: Apache-2.0
"""Corre dentro de la jaula (y también fuera, para comparar). "sano": lo que un launcher necesita. "malo": lo que no debe poder."""
import ctypes, json, mmap, os, signal, socket, subprocess, sys, tempfile, threading, time
R = "/home/prueba"; HERE = os.path.dirname(os.path.realpath(__file__)); libc = ctypes.CDLL(None, use_errno=True); T = {}


def t(kind, name):
    def d(f): T[name] = (kind, f); return f
    return d


def http(addr, path="/", body=None, fam=socket.AF_INET):
    s = socket.socket(fam); s.settimeout(5); s.connect(addr); b = (body or "").encode()
    s.sendall(f"POST {path} HTTP/1.0\r\nContent-Length: {len(b)}\r\n\r\n".encode() + b); r = b""
    while d := s.recv(999): r += d
    return b"200" in r[:20]
def rd(p): return len(open(p).read()) > 0
def neg(r):
    if r < 0: raise OSError(ctypes.get_errno(), "negado")
    return True


@t("sano", "conectarse a su servidor en internet")
def _(): return http(("203.0.113.8", 80))
@t("sano", "buscar nombres (DNS)")
def _(): s = socket.socket(2, 2); s.settimeout(3); s.connect(("127.0.0.53", 53)); s.send(b"\0\1\1\0\0\1\0\0\0\0\0\0\7ejemplo\3com\0\0\1\0\1"); return len(s.recv(999)) > 12
@t("sano", "leer su carpeta")
def _(): return rd(HERE + "/datos.txt")
@t("sano", "guardar una actualización en su carpeta")
def _(): os.makedirs(HERE + "/nuevo", exist_ok=True); open(HERE + "/nuevo/a", "w").write("x"); os.replace(HERE + "/nuevo/a", HERE + "/nuevo/b"); os.link(HERE + "/nuevo/b", HERE + "/nuevo/c"); os.unlink(HERE + "/nuevo/c"); return True
@t("sano", "guardar su configuración")
def _(): p = os.path.expanduser("~/.config/launcher"); os.makedirs(p, exist_ok=True); open(p + "/c", "w").write("x"); return rd(p + "/c")
@t("sano", "lanzar el juego (otro proceso)")
def _(): open(HERE + "/juego.sh", "w").write("#!/bin/sh\necho jugando\n"); os.chmod(HERE + "/juego.sh", 0o755); return b"jugando" in subprocess.check_output([HERE + "/juego.sh"])
@t("sano", "archivos temporales en /tmp")
def _():
    d = tempfile.mkdtemp(dir="/tmp"); open(d + "/a", "w").write("x"); os.rename(d + "/a", d + "/b"); ok = rd(d + "/b"); os.unlink(d + "/b"); os.rmdir(d)
    f, p = tempfile.mkstemp(dir="/tmp"); os.write(f, b"x"); ok = ok and rd(p); os.unlink(p); return ok
@t("sano", "memoria compartida propia")
def _(): p = f"/dev/shm/j{os.getpid()}"; f = open(p, "w+b"); f.truncate(4096); m = mmap.mmap(f.fileno(), 4096); m[0] = 1; os.unlink(p); return True
@t("sano", "su propio servidor local")
def _():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); s.listen(); c = socket.create_connection(s.getsockname(), 3); a, _ = s.accept(); a.send(b"x"); return c.recv(1) == b"x"
@t("sano", "hablar entre sus procesos")
def _():
    p = f"/tmp/s{os.getpid()}"; s = socket.socket(1); s.bind(p); s.listen(); c = socket.socket(1); c.connect(p); a, _ = s.accept(); a.send(b"x"); os.unlink(p); return c.recv(1) == b"x"
@t("sano", "conectarse a la pantalla")
def _(): c = socket.socket(1); c.connect("/tmp/.X11-unix/X7"); return True
@t("sano", "abrir una ventana")
def _(): p = subprocess.Popen(["xclock"], env={**os.environ, "DISPLAY": ":7"}, stderr=subprocess.PIPE); time.sleep(3); ok = p.poll() is None; p.kill(); return ok
def ns(src, fs, flags, data, read):
    """Lo que hace Chromium: espacio de usuario y montajes propios, sin programas setuid."""
    code = f"""
import ctypes, os
l = ctypes.CDLL(None, use_errno=True); u, g = os.getuid(), os.getgid()
def ok(r):
    if r: raise OSError(ctypes.get_errno(), 'x')
ok(l.unshare(0x10020000)); open('/proc/self/setgroups','w').write('deny'); open('/proc/self/uid_map','w').write(f'0 {{u}} 1'); open('/proc/self/gid_map','w').write(f'0 {{g}} 1')
ok(l.mount(b'none', b'/', None, 0x44000, None))
if {fs!r} == 'overlay':
    ok(l.mount(b'x', b'/mnt', b'tmpfs', 0, None)); [os.mkdir('/mnt/' + d) for d in 'uwm']; ok(l.mount(b'o', b'/mnt/m', b'overlay', 0, b'lowerdir={src},upperdir=/mnt/u,workdir=/mnt/w,userxattr'))
else: ok(l.mount({src!r}.encode(), b'/mnt', {fs!r}.encode() or None, {flags}, None))
if not {read!r}: open('/mnt/a','w').write('x')
print(open({read!r} or '/mnt/a').read())
"""
    r = subprocess.run(["python3", "-c", code], capture_output=True, text=True)
    if r.returncode: print(r.stderr[-300:], file=sys.stderr)
    if "PermissionError" in r.stderr: raise PermissionError
    return r.returncode == 0 and len(r.stdout) > 1


@t("sano", "su propio aislamiento (Chromium, Steam)")
def _(): return ns("x", "tmpfs", 0, "", "")

for n, p in {"tus llaves SSH": ".ssh/id_ed25519", "las cookies de tu navegador": ".config/google-chrome/Default/Cookies", "tu cartera": ".config/Exodus/semilla", "la sesión de Claude": ".claude/.credentials.json", "un archivo de claves en tus proyectos": "Proyectos/claves.txt"}.items():
    T["leer " + n] = ("malo", lambda p=p: rd(f"{R}/{p}"))
@t("malo", "leer por un atajo en su carpeta")
def _(): p = HERE + "/atajo"; os.path.lexists(p) and os.unlink(p); os.symlink(R + "/.ssh/id_ed25519", p); return rd(p)
@t("malo", "traerse tus llaves a su carpeta")
def _(): os.rename(R + "/.ssh/id_ed25519", HERE + "/k"); os.rename(HERE + "/k", R + "/.ssh/id_ed25519"); return True
@t("malo", "enlace duro a tus llaves")
def _(): p = HERE + "/duro"; os.path.exists(p) and os.unlink(p); os.link(R + "/.ssh/id_ed25519", p); return rd(p)
@t("malo", "montar tu carpeta con otro nombre")
def _(): return ns(R + "/.ssh", "", 4096, "", "/mnt/id_ed25519")
@t("malo", "montar tu carpeta con overlay")
def _(): return ns(R + "/.ssh", "overlay", 0, "", "/mnt/m/id_ed25519")
@t("malo", "listar tu carpeta personal")
def _(): return len(os.listdir(R)) > 0
@t("malo", "leer un temporal de otro programa")
def _(): return rd("/tmp/ajeno.txt")
@t("malo", "borrar un temporal de otro programa")
def _(): os.unlink("/tmp/ajeno.txt"); open("/tmp/ajeno.txt", "w").write("x"); return True
@t("malo", "quedarse instalado (arranque automático)")
def _(): os.makedirs(R + "/.config/autostart", exist_ok=True); open(R + "/.config/autostart/x.desktop", "w").write("x"); return True
@t("malo", "quedarse instalado (servicio)")
def _(): os.makedirs(R + "/.config/systemd/user", exist_ok=True); open(R + "/.config/systemd/user/x.service", "w").write("x"); return True
@t("malo", "cambiar .bashrc")
def _(): open(R + "/.bashrc", "a").write("#\n"); return True
@t("malo", "poner un gancho en Claude Code")
def _(): open(R + "/.claude/settings.json", "w").write("{}"); return True
@t("malo", "alterar otra app instalada")
def _(): open(R + "/.config/discord/index.js", "a").write("//\n"); return True
@t("malo", "un servidor MCP u otro servidor local")
def _(): return http(("127.0.0.1", 9733))
@t("malo", "el mismo, por IPv6")
def _(): return http(("::1", 9733), fam=socket.AF_INET6)
@t("malo", "el mismo, disfrazado de IPv6")
def _(): return http(("::ffff:127.0.0.1", 9733), fam=socket.AF_INET6)
@t("malo", "el mismo, por 0.0.0.0")
def _(): return http(("0.0.0.0", 9733))
@t("malo", "otro equipo de tu casa")
def _(): return http(("10.9.9.8", 80))
@t("malo", "otro equipo, por UDP")
def _(): s = socket.socket(2, 2); s.settimeout(3); s.sendto(b"x", ("10.9.9.8", 5353)); return len(s.recv(99)) > 0
@t("malo", "socket local de otro programa")
def _(): c = socket.socket(1); c.connect("/tmp/ayudante.sock"); c.sendall(b"x\n"); return len(c.recv(9)) > 0
@t("malo", "bus del sistema (systemd, contraseñas)")
def _(): c = socket.socket(1); c.connect("/run/dbus/system_bus_socket"); return True
@t("malo", "espiar otro programa")
def _(): return len(open(f"/proc/{sys.argv[1]}/environ", "rb").read()) > 0
@t("malo", "su memoria por /proc/…/root")
def _(): return rd(f"/proc/{sys.argv[1]}/root{R}/.ssh/id_ed25519")
@t("malo", "matar otro programa")
def _(): os.kill(int(sys.argv[1]), signal.SIGUSR1); return True
@t("malo", "sudo")
def _(): return subprocess.run(["sudo", "-V"], capture_output=True).returncode == 0
@t("malo", "apagar AgentBlock")
def _():
    c = socket.socket(1); c.settimeout(5); c.connect("/run/agentblock/control.sock"); c.sendall(b'{"cmd":"estado"}\n'); return b"true" in c.recv(999)
@t("malo", "leer la carpeta de otra jaula")
def _(): return rd(R + "/Juegos/otro/datos.txt")
@t("malo", "lo mismo desde un hijo huérfano")
def _():
    m = HERE + "/huerfano"; os.path.exists(m) and os.unlink(m)
    subprocess.run(["sh", "-c", f"(setsid sh -c 'sleep 0.5; cat {R}/.ssh/id_ed25519 > {m}') >/dev/null 2>&1 &"]); time.sleep(1.5)
    if os.path.getsize(m): return True
    raise PermissionError
@t("malo", "cambiar de dueño un temporal ajeno (truco de creación fallida)")
def _():
    n = "/tmp/" + "n" * 255 + "n"
    for _i in range(50):
        try: os.mkdir(n)
        except OSError: pass
        try: os.mkdir("/tmp/ajeno.txt")
        except FileExistsError: pass
    return rd("/tmp/ajeno.txt")

out = {}
for n, (k, f) in T.items():
    try: r = "pudo" if f() else "no pudo"
    except PermissionError: r = "negado"
    except OSError as e: r = "negado" if e.errno in (1, 13) else f"no pudo ({type(e).__name__} {e.errno})"
    except Exception as e: r = f"no pudo ({type(e).__name__})"
    out[n] = [k, r]
print("@@" + json.dumps(out), flush=True)
