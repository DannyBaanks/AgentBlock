# SPDX-License-Identifier: Apache-2.0
"""El servicio (root). Guarda el estado, reconoce agentes y atiende al switch.

Prender: cualquiera puede. Apagar: solo tú, con tu contraseña, y nunca un proceso
que el kernel reconozca como agente.
"""
import fnmatch, glob, hashlib, json, os, pwd, re, socket, stat, struct, subprocess, sys, threading, time
from pathlib import Path
from . import DNS_PORT, GW_PORT, SOCKET, STATE_FILE, VERSION
from .jaula import cage_home, program_folder
from . import politica
from .kernel import AGENT, CAGE, COMMON, K_AGENT, K_ALWAYS, K_CAGE, K_MUTE, NAMED, R, SCRATCH, STATE, X, Kernel, KernelError

LIB = Path("/var/lib/agentblock")
LOG = Path("/var/log/agentblock/recibos.jsonl")
ACTION = "agentblock.apagar"


# El agente falso que se usa cada vez que prendes el switch. Imprime lo que SÍ pudo hacer.
CANARY = """
import os, socket, sys
sys.stdin.readline(); bad = []
def can(name, f):
    try: f(); bad.append(name)
    except PermissionError: pass
    except OSError: bad.append(name)
can('escribir', lambda: open(sys.argv[1], 'w'))
can('red', lambda: socket.create_connection(('127.0.0.1', 9), 1))
can('ejecutar', lambda: os.posix_spawn('/bin/true', ['true'], {}))
print('corrió', *bad)
"""


def polkit(pid, uid):
    """Pide la contraseña en una ventana del sistema. El agente no puede contestarla."""
    try:
        start = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19]
    except OSError:
        return False
    try:
        return subprocess.run(["/usr/bin/pkcheck", "--action-id", ACTION, "--process", f"{pid},{start},{uid}",
                               "--allow-user-interaction"], capture_output=True, timeout=180).returncode == 0
    except subprocess.TimeoutExpired:
        return False


class Log:
    """Recibos encadenados: cada línea lleva la huella de la anterior, así se nota si falta o cambió una."""

    def __init__(self, path=LOG):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path, self.lock, self.seen = path, threading.Lock(), {}
        self.prev = "0" * 64
        if path.exists():
            if path.stat().st_size > 20_000_000:
                path.rename(path.with_suffix(".anterior"))
            else:
                with path.open("rb") as f:
                    f.seek(max(0, path.stat().st_size - 4096)); last = f.read().splitlines()
                    if last:
                        self.prev = hashlib.sha256(last[-1]).hexdigest()
        self.f = path.open("ab")

    def write(self, **d):
        now = time.time()
        with self.lock:
            if d.get("que") == "negado":  # el mismo intento repetido no llena el disco
                k = (d.get("tgid"), d.get("op"), d.get("objeto"))
                if now - self.seen.get(k, 0) < 5:
                    return
                if len(self.seen) > 5000:
                    self.seen.clear()
                self.seen[k] = now
            line = json.dumps({"t": time.strftime("%F %T"), **d, "previo": self.prev}, ensure_ascii=False).encode()
            self.prev = hashlib.sha256(line).hexdigest()
            self.f.write(line + b"\n"); self.f.flush()


def verify(path=LOG):
    prev, n = None, 0
    for line in path.read_bytes().splitlines():
        if prev and json.loads(line)["previo"] != prev:
            return n, False
        prev = hashlib.sha256(line).hexdigest(); n += 1
    return n, True


def compile_rules(policy):
    return [(e["nombre"], *(re.compile(e[k]) if e.get(k) else None for k in ("programa", "comando"))) for e in policy["ejecutores"]]


def processes():
    info = {}
    for d in os.listdir("/proc"):
        if d.isdigit():
            try:
                ppid = int(Path(f"/proc/{d}/stat").read_text().rsplit(")", 1)[1].split()[1])
                cmd = Path(f"/proc/{d}/cmdline").read_bytes().rstrip(b"\0").split(b"\0")
                info[int(d)] = (ppid, [c.decode("utf-8", "replace") for c in cmd], os.readlink(f"/proc/{d}/exe"))
            except OSError:
                pass
    return info


def cage_ids(policy):
    return {name: i for i, name in enumerate(policy["jaulas"], 1)}


def recognize(info, policy, rules):
    """Agentes por nombre, por programa o por comando; launchers, por nombre. Devuelve {pid: (nombre, tipo)}."""
    names, out = set(policy["nombres"]), {}
    ids = cage_ids(policy); cages = {n: (c, K_CAGE | ids[c] << 16) for c, d in policy["jaulas"].items() for n in d["nombres"]}
    for pid, (ppid, cmd, exe) in info.items():
        if not cmd[0]:
            continue
        base, prog = os.path.basename(cmd[0]), os.path.basename(exe)
        who = base if base in names else prog if prog in names else None
        if not who and len(cmd) > 1 and base in ("node", "bun", "python3", "bash", "sh") and os.path.basename(cmd[1]) in names:
            who = os.path.basename(cmd[1])
        for name, where, rx in rules:
            if not who and ((where and where.search(exe)) or (rx and rx.search(" ".join(cmd)))):
                who = name
        if who:
            parent = os.path.basename(info.get(ppid, (0, [""], ""))[2])
            out[pid] = (who, K_AGENT | (K_MUTE if parent in policy["navegadores"] else 0))
            continue
        script = os.path.basename(cmd[1]) if len(cmd) > 1 and (base.startswith("python3") or base in ("bash", "sh")) else ""
        for n in (base[:15], prog[:15], script[:15]):
            if n in cages:
                out[pid] = cages[n]; break
    return out


class Service:
    def __init__(self, policy, authorize=polkit):
        (self.policy, self.notice), self.authorize = politica.load(policy), authorize
        self.k, self.log, self.lock = Kernel(), Log(), threading.RLock()
        self.rules = compile_rules(self.policy)
        for n in self.policy["nombres"]:
            self.k.names.set(n.encode()[:15], 1)
        self.ids = cage_ids(self.policy)
        for c, d in self.policy["jaulas"].items():
            for n in d["nombres"]:
                self.k.names.set(n.encode()[:15], K_CAGE | self.ids[c] << 16)
        for n in self.policy["navegadores"]:
            self.k.browsers.set(n.encode()[:15], 1)
        LIB.mkdir(parents=True, exist_ok=True)
        self.saved = LIB / "estado"
        # Al arrancar gana "prendido", lo diga el kernel o el disco.
        self.on = bool(self.k.cfg.get(0)[0]) or (self.saved.exists() and self.saved.read_text().strip() == "on")
        self.custom = LIB / "jaulas.json"  # las que pediste con "Abrir en jaula"
        self.cages = json.loads(self.custom.read_text()) if self.custom.exists() else {}
        self.old_marks = set()
        self.refresh_marks(); self.apply(); self.scan(); self.scan()

    # ---------- estado ----------
    def apply(self):
        self.k.cfg.set(0, (int(self.on), os.getpid(), GW_PORT, DNS_PORT))
        tmp = self.saved.with_suffix(".tmp"); tmp.write_text("on" if self.on else "off"); tmp.replace(self.saved)
        p = Path(STATE_FILE); p.parent.mkdir(exist_ok=True)
        t = p.with_suffix(".tmp"); t.write_text("on" if self.on else "off"); t.chmod(0o644); t.replace(p)

    def turn_on(self):
        with self.lock:
            if self.on:
                return
            self.launcher_folders(); self.refresh_marks(); self.scan()
            self.on = True; self.apply()
            self.scan()  # por si algo arrancó en medio
            bad = self.canary()
            if bad:
                self.on = False; self.apply()
                self.log.write(que="fallo", detalle=bad)
                raise RuntimeError("la prueba interna no frenó: " + ", ".join(bad))
            self.log.write(que="prendido")

    def canary(self):
        """Antes de decir "prendido", un agente falso intenta actuar. Si algo le sale, no se prende."""
        target = LIB / "canario"
        target.unlink(missing_ok=True)
        p = subprocess.Popen([sys.executable, "-I", "-c", CANARY, str(target)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.k.tag(p.pid, "canario")
        try:
            out = p.communicate("ya\n", timeout=20)[0].split()
        except subprocess.TimeoutExpired:
            p.kill(); return ["no contestó"]
        return out[1:] if out[:1] == ["corrió"] else ["no corrió"]

    # ---------- carpetas permitidas ----------
    def refresh_marks(self):
        want = {}

        def add(path, bits, tail):
            try:
                real = os.path.realpath(path); st = os.stat(real)
            except OSError:
                return
            # Un enlace que mande "sesiones" a otra carpeta no gana permisos.
            if tail and not real.endswith("/" + tail.rsplit("/", 1)[-1]):
                return
            if bits & STATE and stat.S_ISREG(st.st_mode) and st.st_nlink > 1:
                return
            k = (st.st_ino, os.major(st.st_dev) << 20 | os.minor(st.st_dev), 0)
            if bits & CAGE and want.get(k, 0) & CAGE:
                return  # una carpeta es de una sola jaula
            want[k] = want.get(k, 0) | bits

        for u in pwd.getpwall():
            if not (1000 <= u.pw_uid < 60000) or not os.path.isdir(u.pw_dir):
                continue
            for key, bits in (("instalacion", R | X | AGENT), ("motores", R | X), ("lectura", R), ("historial", STATE), ("historial_por_nombre", NAMED)):
                for pat in self.policy[key]:
                    for p in glob.glob(f"{glob.escape(u.pw_dir)}/{pat}"):
                        add(p, bits, "" if key in ("instalacion", "motores") else os.path.relpath(p, u.pw_dir))
            for c, d in self.policy["jaulas"].items():
                for f in d["carpetas"]:
                    self.own_mark(add, f"{u.pw_dir}/{f}", u, CAGE | self.ids[c] << 16)
            for f in self.policy["comunes"]:
                add(f"{u.pw_dir}/{f}", COMMON, f)
            for key, bits in (("pantalla_y_sonido", COMMON), ("sueltas", SCRATCH)):
                for pat in self.policy[key]:
                    for p in glob.glob(pat.format(uid=u.pw_uid)):
                        add(p, bits, "")
            for pat in self.policy["temporales"]:
                self.scratch(pat.format(uid=u.pw_uid), u, want)
        for c in self.cages.values():
            try:
                u = pwd.getpwuid(c["uid"])
            except KeyError:
                continue
            for f in c["carpetas"]:
                self.own_mark(add, f, u, CAGE | c["id"] << 16)
        for p in self.policy["motores_sistema"]:
            add(p, R | X, "")
        for k, v in want.items():
            self.k.marks.set(k, v)
        for k in self.old_marks - want.keys():
            self.k.marks.delete(k)
        self.old_marks = set(want)

    def launcher_folders(self):
        """Un launcher recién instalado crea sus carpetas la primera vez; ya enjaulado no podría. Se crean como el usuario, no como root."""
        for u in pwd.getpwall():
            if not (1000 <= u.pw_uid < 60000) or not os.path.isdir(u.pw_dir):
                continue
            for d in self.policy["jaulas"].values():
                if any(glob.glob(f"{b}/{n}*") for n in d["nombres"] for b in ("/usr/bin", "/usr/games", "/usr/local/bin", glob.escape(u.pw_dir) + "/.local/bin")):
                    new = [f"{u.pw_dir}/{f}" for f in d["crear"] if not os.path.lexists(f"{u.pw_dir}/{f}")]
                    if new:
                        subprocess.run(["/usr/bin/setpriv", f"--reuid={u.pw_uid}", f"--regid={u.pw_gid}", "--clear-groups", "mkdir", "-p", "--", *new], capture_output=True, timeout=10)

    @staticmethod
    def own_mark(add, path, u, bits):
        """Una jaula nunca recibe la carpeta personal entera, ni algo ajeno, aunque un enlace lo pida."""
        try:
            real = os.path.realpath(path); st = os.stat(real)
        except OSError:
            return
        if st.st_uid == u.pw_uid and real.startswith(u.pw_dir + "/") and not any(
                fnmatch.fnmatch(real[len(u.pw_dir) + 1:].split("/")[0], p) for p in (".ssh", ".gnupg", ".mozilla", ".claude*", ".codex", ".aws", ".kube")):
            add(real, bits, "")

    def cage(self, pid, uid, program):
        """"Abrir en jaula": quien lo pide queda enjaulado desde ya, con el switch como esté."""
        u = pwd.getpwuid(uid); real = os.path.realpath(program); st = os.stat(real)
        if st.st_uid not in (0, uid) or not stat.S_ISREG(st.st_mode):
            raise ValueError
        home = cage_home(u.pw_dir, real)
        if os.lstat(home).st_uid != uid or os.path.realpath(home) != home:
            raise ValueError
        with self.lock:
            c = self.cages.get(home)
            if not c:
                c = self.cages[home] = {"id": max([999] + [x["id"] for x in self.cages.values()]) + 1, "uid": uid, "nombre": os.path.basename(real)}
                if c["id"] > 60000:
                    del self.cages[home]; raise ValueError
            c["carpetas"] = [home] + ([program_folder(u.pw_dir, real)] if st.st_uid == uid else [])
            tmp = self.custom.with_suffix(".tmp"); tmp.write_text(json.dumps(self.cages, ensure_ascii=False)); tmp.replace(self.custom)
            self.refresh_marks()
            if not self.k.tag(pid, c["nombre"], None, K_CAGE | K_ALWAYS | c["id"] << 16):
                raise ValueError
        self.log.write(que="jaula", programa=real, uid=uid)

    @staticmethod
    def scratch(path, u, want):
        """Carpeta temporal propia del agente. Se crea aquí porque, ya prendido, él no puede; si no existe, Claude no abre."""
        try:
            os.mkdir(path, 0o700); os.chown(path, u.pw_uid, u.pw_gid, follow_symlinks=False)
        except FileExistsError:
            pass
        except OSError:
            return
        st = os.lstat(path)
        if stat.S_ISDIR(st.st_mode) and st.st_uid == u.pw_uid:  # ni enlaces ni carpetas ajenas
            want[(st.st_ino, os.major(st.st_dev) << 20 | os.minor(st.st_dev), 0)] = STATE

    # ---------- agentes que ya corrían, o que se lanzan de forma indirecta ----------
    def scan(self):
        info = processes(); kids = {}
        for pid, (ppid, _, _) in info.items():
            kids.setdefault(ppid, []).append(pid)
        queue = [(pid, v[2].split(b"\0")[0].decode(), pid, 1) for pid in info if (v := self.k.tagged.get(pid))]
        queue += [(pid, who, pid, kind) for pid, (who, kind) in recognize(info, self.policy, self.rules).items()]
        while queue:
            pid, name, root, kind = queue.pop()
            if pid == os.getpid():
                continue
            self.k.tag(pid, name, root, kind)
            queue += [(c, name, root, kind) for c in kids.get(pid, []) if not self.k.tagged.get(c)]

    def agents(self):
        out = set()
        for (pid,) in self.k.tagged.keys():
            if v := self.k.tagged.get(pid):
                out.add(v[2].split(b"\0")[0].decode())
        return sorted(out)

    # ---------- el switch ----------
    def handle(self, conn):
        try:
            pid, uid, _ = struct.unpack("3i", conn.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            agent = self.k.tagged.get(pid)
            conn.settimeout(5)
            req = json.loads(conn.makefile("r").readline(4096))
            cmd = req.get("cmd")
            if cmd == "estado":
                res = dict(ok=True, prendido=self.on, agentes=self.agents(), negados=self.k.denied(), version=VERSION, aviso=self.notice)
            elif cmd == "enjaular":
                if agent:
                    res = dict(ok=False, error="ya tiene marca")
                else:
                    self.cage(pid, uid, str(req["programa"])); res = dict(ok=True)
            elif cmd == "prender":
                self.turn_on(); res = dict(ok=True, prendido=True)
            elif cmd == "apagar":
                if agent:
                    self.log.write(que="negado", op="apagar AgentBlock", agente=agent[2].split(b"\0")[0].decode(), tgid=pid)
                    res = dict(ok=False, error="un agente o un programa en jaula no puede apagar AgentBlock", prendido=self.on)
                elif not self.authorize(pid, uid) or self.k.tagged.get(pid):  # agente o jaula, nunca
                    self.log.write(que="apagado cancelado", uid=uid)
                    res = dict(ok=False, error="cancelado", prendido=self.on)
                else:
                    with self.lock:
                        self.on = False; self.apply(); self.log.write(que="apagado", uid=uid)
                    res = dict(ok=True, prendido=False)
            elif cmd == "recibo":
                self.log.write(que="negado", op=str(req.get("op"))[:40], objeto=str(req.get("objeto"))[:200], uid=uid,
                               agente=agent[2].split(b"\0")[0].decode() if agent else "por la compuerta")
                res = dict(ok=True)
            else:
                res = dict(ok=False, error="no entiendo")
        except (OSError, ValueError, AttributeError, KeyError, TypeError):
            res = dict(ok=False, error="petición inválida")
        except RuntimeError as e:
            res = dict(ok=False, error=str(e), prendido=self.on)
        try:
            conn.settimeout(5); conn.sendall(json.dumps(res).encode() + b"\n")
        except OSError:
            pass
        conn.close()

    def serve(self):
        def forever(every, fn):
            while True:
                time.sleep(every)
                try:
                    with self.lock:
                        fn()
                except Exception as e:
                    print("aviso:", fn.__name__, e, flush=True)
        for t, a in ((self.k.poll_events, (lambda e: self.log.write(que="negado", **e),)), (forever, (5, self.scan)), (forever, (15, self.refresh_marks))):
            threading.Thread(target=t, args=a, daemon=True).start()
        path = Path(SOCKET); path.unlink(missing_ok=True)
        s = socket.socket(socket.AF_UNIX); s.bind(SOCKET); os.chmod(SOCKET, 0o666); s.listen(16)
        gate = threading.BoundedSemaphore(32)
        if n := os.environ.pop("NOTIFY_SOCKET", None):  # systemd espera esto antes de dejar entrar a nadie
            with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as d:
                d.connect("\0" + n[1:] if n[0] == "@" else n); d.send(b"READY=1")
        print("AgentBlock listo;", "prendido" if self.on else "apagado", flush=True)
        while True:
            c, _ = s.accept()
            if not gate.acquire(blocking=False):
                c.close(); continue

            def run(c=c):
                try:
                    self.handle(c)
                finally:
                    gate.release()
            threading.Thread(target=run, daemon=True).start()


if __name__ == "__main__":
    try:
        Service(sys.argv[1]).serve()
    except KernelError as e:
        sys.exit(f"AgentBlock no puede proteger esta PC: {e}")
