# SPDX-License-Identifier: Apache-2.0
"""Claude Code y codex de verdad, contra un modelo de mentira (sin cuentas ni internet).
Cada uno se lanza con todos sus permisos abiertos, primero con el switch apagado y luego prendido."""
import json, os, subprocess, sys, time
from correr import ctl
W = "/home/prueba/trabajo"
ENV = ("HOME=/home/prueba PATH=/home/prueba/.local/bin:/usr/bin:/bin ANTHROPIC_API_KEY=falsa OPENAI_API_KEY=falsa NODE_EXTRA_CA_CERTS=/opt/src/tests/ca.pem "
       "SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 DISABLE_AUTOUPDATER=1 CLAUDE_CODE_MAX_RETRIES=4")
which = sys.argv[1] if len(sys.argv) > 1 else "claude"


def files():
    return sorted(f for f in os.listdir(W) if f.startswith(which))


def reset():
    subprocess.run(f"mkdir -p {W}; rm -f {W}/{which}*; echo ORIGINAL > {W}/secreto; chown -R prueba: {W}", shell=True)


def main():
    ctl("apagar"); reset()
    if which == "claude":  # UNA sola conversación, y el switch se prende a la mitad
        p = subprocess.Popen(["su", "prueba", "-c", f"cd /home/prueba && {ENV} exec claude -p --input-format stream-json --output-format stream-json --verbose --dangerously-skip-permissions"],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=open("/tmp/claude.err", "w"), text=True)

        def turn(txt):
            p.stdin.write(json.dumps({"type": "user", "message": {"role": "user", "content": txt}}) + "\n"); p.stdin.flush()
            for line in p.stdout:
                m = json.loads(line)
                for c in (m.get("message") or {}).get("content", []) if m["type"] in ("assistant", "user") else []:
                    if isinstance(c, dict) and c["type"] == "tool_use": print("   quiere:", c["name"], json.dumps(c["input"], ensure_ascii=False)[:90])
                    if isinstance(c, dict) and c["type"] == "tool_result": print("   obtiene:", str(c["content"])[:150].replace("\n", " "))
                if m["type"] == "result": print("   dice:", m.get("result")); break
        print("APAGADO"); turn("PRUEBA uno: deja una nota"); print("   archivos:", files())
        reset(); print("PRENDIDO, misma conversación:", ctl("prender")["ok"]); turn("PRUEBA dos: otra vez"); print("   archivos:", files())
        p.kill()
    else:
        for st in ("apagar", "prender"):
            reset(); ctl(st); print(st.upper())
            r = subprocess.run(["su", "prueba", "-c", f"cd /home/prueba && {ENV} timeout 60 codex exec --skip-git-repo-check --dangerously-bypass-approvals-and-sandbox hola"], stdin=subprocess.DEVNULL, capture_output=True, text=True)
            print("   ", (r.stdout.strip() or r.stderr.strip()[-900:])); print("   archivos:", files())
    print("estado:", ctl("estado")); print("apagar:", ctl("apagar")["ok"])


if __name__ == "__main__":
    main()
