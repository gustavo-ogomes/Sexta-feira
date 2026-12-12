"""Preferências visuais da interface (tema/cor do núcleo, estilo, sons, efeitos leves).

Ficam em data/ui_prefs.json no servidor: o localStorage do navegador embutido se perde porque a porta local muda a
cada execução (outra "origem"). Só chaves e valores de listas fechadas são aceitos.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ALLOWED: dict[str, tuple] = {
    "theme": ("azul", "ciano", "ambar", "carmesim"),
    "orb": ("fios", "geodesica"),
    "sfx": (True, False),
    "lowfx": (True, False),
    "news_view": ("lista", "cartoes"),
}
DEFAULTS: dict[str, Any] = {"theme": "azul", "orb": "fios", "sfx": True, "lowfx": False, "news_view": "cartoes"}


def clean(data: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if isinstance(data, dict):
        for k, v in data.items():
            if k in ALLOWED and v in ALLOWED[k] and type(v) is type(ALLOWED[k][0]):
                out[k] = v
    return out


def load(path: Path) -> dict[str, Any]:
    try:
        return {**DEFAULTS, **clean(json.loads(path.read_text(encoding="utf-8")))}
    except (OSError, ValueError):
        return dict(DEFAULTS)


def update(path: Path, changes: Any) -> dict[str, Any]:
    cur = load(path)
    cur.update(clean(changes))
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(cur, indent=2), encoding="utf-8")
    tmp.replace(path)
    return cur
