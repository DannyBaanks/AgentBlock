# SPDX-License-Identifier: Apache-2.0
"""La compuerta: el único camino de red de un agente con el switch prendido.

No descifra nada. Lee el nombre del servidor en el saludo TLS y conecta solo si
es de un modelo permitido, resolviendo la dirección por su cuenta (así un agente
no puede decir "voy a OpenAI" y apuntar a otra máquina). Corre sin privilegios.
"""
import asyncio, json, socket, struct, sys
from . import DNS_PORT, GW_PORT, SOCKET
from .politica import load


def sni(b):
    """Nombre del servidor en un ClientHello. None: falta más. "": no hay o no es TLS."""
    if len(b) < 5:
        return None
    if b[0] != 22:
        return ""
    hs, pos = b"", 0
    while pos + 5 <= len(b) and b[pos] == 22:      # el saludo puede venir en varios registros
        n = struct.unpack(">H", b[pos + 3:pos + 5])[0]
        hs += b[pos + 5:pos + 5 + n]; pos += 5 + n
    if len(hs) < 4:
        return None
    if hs[0] != 1:
        return ""
    if len(hs) < 4 + int.from_bytes(hs[1:4], "big"):
        return None
    try:
        p = 4 + 2 + 32
        p += 1 + hs[p]
        p += 2 + int.from_bytes(hs[p:p + 2], "big")
        p += 1 + hs[p]
        end = p + 2 + int.from_bytes(hs[p:p + 2], "big"); p += 2
        while p + 4 <= end:
            t, n = struct.unpack(">HH", hs[p:p + 4]); p += 4
            if t == 0:
                m = int.from_bytes(hs[p + 3:p + 5], "big")
                return hs[p + 5:p + 5 + m].decode("ascii").lower().rstrip(".")
            p += n
    except (IndexError, struct.error, UnicodeDecodeError):
        pass
    return ""


def qname(pkt):
    p, labels = 12, []
    while pkt[p]:
        n = pkt[p]
        if n > 63:
            raise ValueError
        labels.append(pkt[p + 1:p + 1 + n].decode("ascii").lower()); p += 1 + n
    return ".".join(labels), p + 5


def report(what):
    try:
        with socket.socket(socket.AF_UNIX) as s:
            s.settimeout(1); s.connect(SOCKET)
            s.sendall(json.dumps({"cmd": "recibo", "op": "red", "objeto": what[:200]}).encode() + b"\n")
    except OSError:
        pass


class Gate:
    def __init__(self, hosts):
        self.hosts = {h.lower() for h in hosts}

    async def refuse(self, w, what):
        w.close()
        await asyncio.to_thread(report, what)

    async def client(self, r, w):
        buf, host = b"", None
        try:
            async with asyncio.timeout(10):
                while host is None and len(buf) < 65536:
                    d = await r.read(16384)
                    if not d:
                        break
                    buf += d; host = sni(buf)
            if host not in self.hosts:
                return await self.refuse(w, host or "conexión sin nombre de servidor")
            async with asyncio.timeout(15):
                r2, w2 = await asyncio.open_connection(host, 443)
        except (OSError, TimeoutError):
            return w.close()
        w2.write(buf)
        await asyncio.gather(self.pipe(r, w2), self.pipe(r2, w), return_exceptions=True)
        w.close(); w2.close()

    @staticmethod
    async def pipe(r, w):
        try:
            while d := await r.read(65536):
                w.write(d); await w.drain()
            w.write_eof()
        except OSError:
            w.close()


class Dns(asyncio.DatagramProtocol):
    """Contesta solo por los modelos permitidos: el DNS no sirve para sacar datos."""

    def __init__(self, hosts):
        self.hosts = {h.lower() for h in hosts}

    def connection_made(self, t):
        self.t = t

    def datagram_received(self, pkt, addr):
        try:
            name, end = qname(pkt)
        except (IndexError, ValueError, UnicodeDecodeError):
            return
        if name in self.hosts:
            # Se rehace la pregunta: del paquete del agente solo pasa el nombre.
            q = pkt[:2] + b"\1\0\0\1\0\0\0\0\0\0" + pkt[12:end]
            asyncio.get_running_loop().create_task(self.forward(q, addr))
        else:
            self.t.sendto(pkt[:2] + b"\x81\x85\0\1\0\0\0\0\0\0" + pkt[12:end], addr)
            asyncio.get_running_loop().run_in_executor(None, report, "DNS " + name)

    async def forward(self, q, addr):
        def ask():
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.settimeout(4); s.connect((upstream(), 53)); s.send(q); return s.recv(4096)
        try:
            self.t.sendto(await asyncio.to_thread(ask), addr)
        except OSError:
            pass


def upstream():
    for line in open("/etc/resolv.conf"):
        f = line.split()
        if len(f) > 1 and f[0] == "nameserver" and ":" not in f[1]:
            return f[1]
    return "127.0.0.53"


async def main(policy):
    hosts = load(policy)[0]["modelos"]
    loop = asyncio.get_running_loop()
    await loop.create_datagram_endpoint(lambda: Dns(hosts), local_addr=("127.0.0.1", DNS_PORT))
    srv = await asyncio.start_server(Gate(hosts).client, "127.0.0.1", GW_PORT)
    async with srv:
        await srv.serve_forever()

if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
