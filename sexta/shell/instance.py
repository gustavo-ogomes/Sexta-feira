"""Instância única: se a SEXTA-FEIRA já estiver rodando (ex.: iniciada com o Windows, oculta na bandeja),
abrir de novo pelo Menu Iniciar só pede à instância ativa que mostre o painel — sem abrir uma segunda cópia.

O arquivo data/instance.json (só desta máquina/usuário) guarda porta, pid e um token de controle aleatório por
execução; o servidor local só aceita as ações fixas "show"/"activate" com esse token, em 127.0.0.1.
"""
from __future__ import annotations

import json
import logging
import os
import urllib.request
from pathlib import Path

log = logging.getLogger(__name__)


def write(path: Path, port: int, token: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"port": port, "token": token, "pid": os.getpid()}), encoding="utf-8")
    os.replace(tmp, path)


def clear(path: Path) -> None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("pid") == os.getpid():
            path.unlink()
    except (OSError, ValueError):
        pass


def signal(path: Path, action: str = "show", timeout: float = 2.0) -> bool:
    """Pede à instância em execução que execute `action`. True = há uma instância ativa e ela atendeu."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        port, token = int(data["port"]), str(data["token"])
    except (OSError, ValueError, KeyError, TypeError):
        return False
    req = urllib.request.Request(f"http://127.0.0.1:{port}/api/control", method="POST",
                                 data=json.dumps({"action": action}).encode(),
                                 headers={"Content-Type": "application/json", "X-Sexta-Control": token})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # sempre direto, nunca via proxy
    try:
        with opener.open(req, timeout=timeout) as r:
            return r.status == 200
    except OSError:
        return False
