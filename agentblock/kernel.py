# SPDX-License-Identifier: Apache-2.0
"""Carga agentblock.bpf.o en el kernel usando la libbpf que Ubuntu ya trae."""
import ctypes as C, hashlib, os, struct
from pathlib import Path

PIN = Path("/sys/fs/bpf/agentblock")
OBJ = Path(__file__).with_name("agentblock.bpf.o")
MAPS = ("cfg", "tagged", "pending", "marks", "names", "browsers", "counts", "events")
R, STATE, X, AGENT, NAMED, COMMON, CAGE, SCRATCH = 1, 2, 4, 8, 16, 32, 64, 128
K_AGENT, K_MUTE, K_CAGE, K_ALWAYS = 1, 2, 4, 8  # tipo de marca; el número de jaula va en los 16 bits de arriba
USER_LIVE = 15
OPS = {1: "leer", 2: "escribir", 3: "ejecutar", 4: "red", 5: "hablar con otro programa",
       6: "mandar señal", 7: "espiar proceso", 8: "función del kernel"}

lib = C.CDLL("libbpf.so.1", use_errno=True)
P, I = C.c_void_p, C.c_int
for name, res, args in [
    ("bpf_object__open_file", P, [C.c_char_p, P]), ("bpf_object__load", I, [P]), ("bpf_object__close", None, [P]),
    ("bpf_object__next_program", P, [P, P]), ("bpf_program__name", C.c_char_p, [P]),
    ("bpf_program__section_name", C.c_char_p, [P]), ("bpf_program__attach", P, [P]),
    ("bpf_program__attach_cgroup", P, [P, I]), ("bpf_link__pin", I, [P, C.c_char_p]),
    ("bpf_object__find_map_by_name", P, [P, C.c_char_p]), ("bpf_map__fd", I, [P]), ("bpf_map__pin", I, [P, C.c_char_p]),
    ("bpf_obj_get", I, [C.c_char_p]), ("bpf_map_update_elem", I, [I, P, P, C.c_uint64]),
    ("bpf_map_lookup_elem", I, [I, P, P]), ("bpf_map_delete_elem", I, [I, P]), ("bpf_map_get_next_key", I, [I, P, P]),
    ("ring_buffer__new", P, [I, P, P, P]), ("ring_buffer__poll", I, [P, I])]:
    f = getattr(lib, name); f.restype, f.argtypes = res, args


class KernelError(RuntimeError):
    pass


def _ok(p, what):
    # libbpf 1.x devuelve NULL y deja el motivo en errno
    if not p:
        raise KernelError(f"{what}: {os.strerror(C.get_errno())}")
    return p


class Map:
    def __init__(self, fd, key, val):
        self.fd, self.key, self.val = fd, struct.Struct(key), struct.Struct(val)

    def _k(self, k):
        return self.key.pack(*k) if isinstance(k, tuple) else self.key.pack(k)

    def set(self, k, v, flags=0):
        v = self.val.pack(*v) if isinstance(v, tuple) else self.val.pack(v)
        return lib.bpf_map_update_elem(self.fd, self._k(k), v, flags) == 0

    def get(self, k):
        out = C.create_string_buffer(self.val.size)
        if lib.bpf_map_lookup_elem(self.fd, self._k(k), out):
            return None
        return self.val.unpack(out.raw)

    def delete(self, k):
        lib.bpf_map_delete_elem(self.fd, self._k(k))

    def keys(self):
        out, prev, nxt = [], None, C.create_string_buffer(self.key.size)
        while lib.bpf_map_get_next_key(self.fd, prev, nxt) == 0:
            out.append(self.key.unpack(nxt.raw)); prev = C.create_string_buffer(nxt.raw, self.key.size)
            if len(out) > 200000:
                break
        return out


class Kernel:
    """Los programas y sus datos quedan "clavados" en el kernel: si el servicio
    se muere, el bloqueo sigue puesto."""

    def __init__(self):
        if "bpf" not in Path("/sys/kernel/security/lsm").read_text().strip().split(","):
            raise KernelError("este kernel no tiene activo el módulo de seguridad bpf")
        sha = hashlib.sha256(OBJ.read_bytes()).hexdigest()[:16]
        self.dir = PIN / sha
        if not (self.dir / "lista").is_dir():
            self._load()
        fds = {m: lib.bpf_obj_get(str(self.dir / "maps" / m).encode()) for m in MAPS}
        if min(fds.values()) < 0:
            raise KernelError("no pude abrir los datos del kernel")
        self.cfg = Map(fds["cfg"], "I", "IIII")
        self.tagged = Map(fds["tagged"], "I", "II16s")
        self.marks = Map(fds["marks"], "QII", "I")
        self.names = Map(fds["names"], "16s", "I")
        self.browsers = Map(fds["browsers"], "16s", "I")
        self.counts = Map(fds["counts"], "I", "q")
        self.events_fd = fds["events"]
        self._adopt_old()

    def _load(self):
        links, maps = self.dir / "links", self.dir / "maps"
        for d in (links, maps):
            d.mkdir(parents=True, exist_ok=True)
            for f in d.iterdir():
                f.unlink()
        obj = _ok(lib.bpf_object__open_file(str(OBJ).encode(), None), "abrir el programa")
        if lib.bpf_object__load(obj):
            raise KernelError(f"el kernel rechazó el programa: {os.strerror(C.get_errno())}")
        for m in MAPS:
            mp = _ok(lib.bpf_object__find_map_by_name(obj, m.encode()), m)
            if lib.bpf_map__pin(mp, str(maps / m).encode()):
                raise KernelError(f"no pude clavar {m}")
        cg = os.open("/sys/fs/cgroup", os.O_RDONLY | os.O_DIRECTORY)
        prog = None
        while prog := lib.bpf_object__next_program(obj, prog):
            name, sec = lib.bpf_program__name(prog).decode(), lib.bpf_program__section_name(prog).decode()
            link = lib.bpf_program__attach_cgroup(prog, cg) if sec.startswith("cgroup/") else lib.bpf_program__attach(prog)
            _ok(link, f"enganchar {name}")
            if lib.bpf_link__pin(link, str(links / name).encode()):
                raise KernelError(f"no pude clavar {name}")
        os.close(cg)
        (self.dir / "lista").mkdir()  # señal de que quedó completo

    def _adopt_old(self):
        """Tras una actualización: hereda a los agentes ya conocidos y quita la versión vieja."""
        for old in PIN.iterdir():
            if old == self.dir or not old.is_dir():
                continue
            fd = lib.bpf_obj_get(str(old / "maps" / "tagged").encode())
            if fd >= 0:
                prev = Map(fd, "I", "II16s")
                for (pid,) in prev.keys():
                    if (v := prev.get(pid)) and self.tagged.set(pid, v, 1):
                        self._user_live(1)
                os.close(fd)
            remove(old)

    def _user_live(self, d):
        self.counts.set(USER_LIVE, self.counts.get(USER_LIVE)[0] + d)

    def tag(self, tgid, name, root=None, kind=1):
        if self.tagged.set(tgid, (kind, root or tgid, name.encode()[:15]), 1):
            self._user_live(1)
            return True
        return False

    def denied(self):
        return sum(self.counts.get(i)[0] for i in OPS)

    def poll_events(self, on_event):
        E = struct.Struct("<QIIIIII16s16s240s")
        CB = C.CFUNCTYPE(I, P, P, C.c_size_t)

        def cb(_ctx, data, size):
            try:
                ts, tgid, root, op, typ, addr, port, comm, agent, parts = E.unpack(C.string_at(data, E.size))
                s = lambda b: b.split(b"\0")[0].decode("utf-8", "replace")
                names = [s(parts[i * 40:i * 40 + 40]) for i in range(6)]
                path = "/".join(reversed([n for n in names if n and n != "/"]))
                ip = ".".join(str(b) for b in struct.pack("<I", addr)) if addr else ""
                on_event(dict(tgid=tgid, op=OPS.get(op, "?"), tipo=typ, comm=s(comm), agente=s(agent),
                              objeto=("…/" if names[-1] and names[-1] != "/" else "/") + path if path else (f"{ip}:{port}" if ip or port else "")))
            except Exception:  # un recibo mal formado nunca debe tumbar el servicio
                pass
            return 0
        self._cb = CB(cb)
        rb = _ok(lib.ring_buffer__new(self.events_fd, C.cast(self._cb, P), None, None), "recibos")
        while True:
            lib.ring_buffer__poll(rb, 1000)


def remove(d=PIN):
    """Desengancha todo (solo para actualizar o desinstalar)."""
    if not d.is_dir():
        return
    for f in sorted(d.rglob("*"), key=lambda p: -len(p.parts)):
        f.rmdir() if f.is_dir() else f.unlink()
    d.rmdir()
