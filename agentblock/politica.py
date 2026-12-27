# SPDX-License-Identifier: Apache-2.0
"""La política: lo que trae AgentBlock más lo que tú agregues en /etc/agentblock/local.json.

Tu archivo solo suma. Vive fuera del programa para que una actualización no lo pise,
y solo cuenta si es de root y nadie más puede escribirlo.
"""
import json, os, re, stat, sys
from pathlib import Path

LOCAL = Path("/etc/agentblock/local.json")
RETIRED = {"agente-prueba"}  # estuvo en la lista de versiones anteriores solo para las pruebas


def _add(a, b):
    if not isinstance(b, list) or not all(isinstance(x, str) for x in b):
        raise ValueError("se esperaba una lista de textos")
    return a + [x for x in b if x not in a]


def merge(base, extra):
    out = json.loads(json.dumps(base))
    for k, v in extra.items():
        if k.startswith("_"):
            continue
        if k not in base:
            raise ValueError(f"no conozco «{k}»")
        if k == "ejecutores":
            for e in v:
                if not isinstance(e["nombre"], str) or not (e.get("programa") or e.get("comando")):
                    raise ValueError("a un ejecutor le falta algo")
                re.compile(e.get("programa") or ""), re.compile(e.get("comando") or "")
            out[k] = [e for e in v if e not in out[k]] + out[k]
        elif k == "jaulas":
            for name, d in v.items():
                c = out[k].setdefault(name, {"nombres": [], "crear": [], "carpetas": []})
                for f, items in d.items():
                    c[f] = _add(c[f], items)
        else:
            out[k] = _add(out[k], v)
    return out


def load(path, local=LOCAL):
    """Devuelve (política, aviso). Un archivo local malo se ignora y se avisa: lo demás sigue protegiendo."""
    base = json.loads(Path(path).read_text())
    try:
        with open(local) as f:
            st = os.fstat(f.fileno())
            if st.st_uid != 0 or st.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
                raise ValueError("solo root debe poder escribirlo")
            return merge(base, json.load(f)), None
    except FileNotFoundError:
        return base, None
    except (OSError, ValueError, KeyError, TypeError, AttributeError, re.error) as e:
        print("aviso:", local, "no se usa:", e, flush=True)
        return base, f"No uso {local}: tiene un error."


def extras(old, new):
    """Lo que la política instalada tiene y la nueva no: reglas tuyas, o de una versión anterior."""
    out = {}
    for k, v in old.items():
        if k.startswith("_") or k not in new:
            continue
        if k == "jaulas":
            d = {n: {f: x for f, items in c.items() if (x := [i for i in items if i not in new[k].get(n, {}).get(f, [])])} for n, c in v.items()}
            d = {n: c for n, c in d.items() if c}
        else:
            d = [x for x in v if x not in new[k] and x not in ([] if isinstance(x, dict) else RETIRED)]
        if d:
            out[k] = d
    return out


def migrate(installed, new, local=LOCAL):
    """Lo llama el instalador antes de copiar. Nada que ya se frenaba deja de frenarse al actualizar."""
    if local.exists():
        return
    mine = {}
    if Path(installed).exists():
        mine = extras(json.loads(Path(installed).read_text()), json.loads(Path(new).read_text()))
    local.parent.mkdir(mode=0o755, exist_ok=True)
    tmp = local.with_suffix(".tmp")
    tmp.write_text(json.dumps({"_nota": "Aquí van tus agregados a politica.json. Solo suman, y una actualización no los toca.", **mine}, ensure_ascii=False, indent=2) + "\n")
    tmp.chmod(0o644); tmp.replace(local)
    if mine:
        print(f"Guardé en {local} las reglas que ya tenías.")


if __name__ == "__main__":
    migrate(sys.argv[1], sys.argv[2])
