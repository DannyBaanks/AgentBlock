# SPDX-License-Identifier: Apache-2.0
"""A quién reconoce la política, sin tocar el kernel. Corre en cualquier PC: python3 tests/reconocer.py"""
import json, os, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); sys.dont_write_bytecode = True
from agentblock import politica
from agentblock.servicio import compile_rules, recognize
POL = Path(politica.__file__).with_name("politica.json"); PY, NODE = "/usr/bin/python3.12", "/usr/bin/node"

SI = [
    ("/home/ana/MiMCP/hub/bin/mimcp-hub", "/home/ana/MiMCP/hub/bin/mimcp-hub serve"),
    ("/home/ana/.bun/bin/bun", "bun run /home/ana/MiMCP/src/mcp/archivos.ts"),
    ("/home/ana/.bun/bin/bun", "/home/ana/.bun/bin/bun run src/mimcp.ts link serve"),
    ("/home/ana/.bun/bin/bun", "bun /home/ana/MiMCP/src/telefono/escena.ts"),
    ("/home/ana/.bun/bin/bun", "bun --watch run src/mcp.ts"),
    (PY, "python3 /home/ana/MiMCP/puentes/server.py --port 8733"), (PY, "python3 -u /srv/files_mcp.py"), (PY, "/usr/bin/python3 -m mcp_server_git"),
    (PY, "python3 -m mcp.server.fastmcp"), (PY, "/home/ana/.venv/bin/python /home/ana/.venv/bin/mcp-server-fetch"),
    (NODE, "npm exec @modelcontextprotocol/server-filesystem /home/ana"), (NODE, "npx -y @modelcontextprotocol/server-memory"),
    (NODE, "node /home/ana/.npm/_npx/a1/node_modules/.bin/mcp-server-filesystem /home/ana"), (NODE, "node /opt/MCPServer/index.js"), (NODE, "node /opt/mcpserver/index.js"),
    ("/usr/bin/uv", "uvx mcp-server-time"), ("/usr/bin/uv", "uv tool run mcp-server-time"), ("/usr/bin/uv", "uv run --with mcp server.py"),
    ("/usr/bin/bash", "bash /home/ana/bin/arranca-mcp.sh"), ("/usr/bin/java", "java -jar /opt/db-mcp.jar"), ("/opt/github-mcp-server", "/opt/github-mcp-server stdio"),
    ("/home/ana/.local/share/claude/versions/2.1", "claude"), ("/home/ana/.codex/bin/codex", "codex app-server"),
]
NO = [
    ("/usr/bin/mcpelauncher-client", "mcpelauncher-client"), ("/usr/bin/mcopy", "mcopy a b"), ("/usr/bin/gedit", "gedit /home/ana/notas-mcp.md"),
    ("/usr/bin/grep", "grep -r mcp ."), ("/usr/bin/less", "less /home/ana/MiMCP/README.md"), ("/usr/bin/git", "git -C /home/ana/MiMCP status"),
    (PY, "python3 entrenar.py --salida mcp"), (PY, "/usr/bin/python3 /usr/bin/gnome-terminal"), (NODE, "node servidor.js"), ("/usr/bin/bash", "bash"), ("/usr/bin/bash", "-bash"),
    ("/usr/share/code/code", "/usr/share/code/code /home/ana/MiMCP"), ("/usr/bin/nautilus", "nautilus --gapplication-service"),
]


def who(policy, exe, cmd):
    return recognize({9: (1, cmd.split(" "), exe)}, policy, compile_rules(policy)).get(9)


def main():
    base = json.loads(POL.read_text()); bad = []
    bad += [f"no reconoce: {c}" for e, c in SI if not who(base, e, c)] + [f"reconoce de más: {c}" for e, c in NO if who(base, e, c)]
    # Lo tuyo se suma, se conserva al actualizar y un archivo malo no tumba lo demás.
    old = json.loads(POL.read_text())
    old["ejecutores"].insert(0, {"nombre": "mio", "programa": "/MiPuente/"}); old["nombres"] += ["mi-agente", "agente-prueba"]; old["jaulas"]["Steam"]["carpetas"].append("Juegos/Steam")
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); (t / "vieja.json").write_text(json.dumps(old)); local = t / "etc" / "local.json"
        politica.migrate(t / "vieja.json", POL, local); got = json.loads(local.read_text()); got.pop("_nota")
        if got != {"nombres": ["mi-agente"], "jaulas": {"Steam": {"carpetas": ["Juegos/Steam"]}}, "ejecutores": [{"nombre": "mio", "programa": "/MiPuente/"}]}:
            bad.append(f"migración: {got}")
        merged = politica.merge(base, got)
        if not who(merged, "/opt/MiPuente/x", "x") or who(merged, "/bin/x", "mi-agente")[0] != "mi-agente" or list(merged["jaulas"]) != list(base["jaulas"]):
            bad.append("no sumó lo local")
        before = local.read_text(); politica.migrate(t / "vieja.json", POL, local)
        if local.read_text() != before:
            bad.append("pisó el archivo local")
        for wrong in ("{", '{"nombrs": ["x"]}', '{"nombres": "x"}', '{"ejecutores": [{"nombre": "x", "comando": "("}]}', '[]', '{"jaulas": {"Steam": {"otra": ["x"]}}}'):
            local.write_text(wrong); p, notice = politica.load(POL, local)
            if p != base or not notice:
                bad.append(f"archivo local malo: {wrong}")
        if os.getuid() == 0:
            local.write_text("{}"); local.chmod(0o666)
            if not politica.load(POL, local)[1]:
                bad.append("aceptó un archivo que cualquiera puede escribir")
    print("\n".join(bad) or f"bien: reconoce {len(SI)} de {len(SI)}, y deja en paz {len(NO)} de {len(NO)}")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
