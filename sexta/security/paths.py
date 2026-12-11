"""Limites de acesso ao sistema de arquivos."""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

# Nomes/padrões que nunca são lidos nem alterados (credenciais e segredos).
_SECRET_NAMES = re.compile(
    r"(^\.env(\..*)?$|^id_(rsa|dsa|ecdsa|ed25519)(\.pub)?$|\.kdbx?$|\.pem$|\.pfx$|\.p12$|\.key$|"
    r"credentials?(\.json)?$|^secrets?\.|\.ovpn$|^known_hosts$|^authorized_keys$|wallet\.dat$|"
    r"^login data$|^cookies$|\.sqlite-wal$)", re.I)

# Diretórios proibidos em qualquer ponto do caminho.
_DENY_PARTS = {".ssh", ".gnupg", ".aws", ".azure", ".kube", "appdata", "$recycle.bin", "system volume information",
               ".git", ".obsidian", ".trash", ".smart-env"}   # pastas internas do Obsidian

# Extensões que não serão criadas/renomeadas para (evita gerar executáveis/scripts).
EXECUTABLE_EXT = {".exe", ".bat", ".cmd", ".ps1", ".vbs", ".js", ".jse", ".wsf", ".msi", ".scr", ".com", ".lnk",
                  ".reg", ".dll", ".sys", ".hta", ".cpl", ".psm1", ".sh"}


class PathPolicyError(PermissionError):
    pass


def _expand(p: str) -> Path:
    return Path(os.path.expandvars(os.path.expanduser(p)))


def resolve_roots(roots: list[str]) -> list[Path]:
    out: list[Path] = []
    home = Path.home()
    for r in roots:
        p = _expand(r)
        candidates = [p]
        # Windows com OneDrive redireciona Desktop/Documentos/Imagens.
        if sys.platform == "win32" and str(p).startswith(str(home)):
            rel = p.relative_to(home)
            for od in home.glob("OneDrive*"):
                candidates.append(od / rel)
        for c in candidates:
            try:
                rc = c.resolve()
            except OSError:
                continue
            if rc.exists() and rc not in out:
                out.append(rc)
    return out


class PathGuard:
    def __init__(self, roots: list[str]) -> None:
        self.raw_roots = roots
        self.roots = resolve_roots(roots)

    def refresh(self) -> None:
        self.roots = resolve_roots(self.raw_roots)

    def check(self, path: str | Path, *, write: bool = False) -> Path:
        """Retorna o caminho resolvido ou levanta PathPolicyError."""
        p = _expand(str(path))
        if not p.is_absolute():
            raise PathPolicyError("Use caminhos absolutos dentro das pastas permitidas.")
        rp = p.resolve(strict=False)
        if not any(rp == r or r in rp.parents for r in self.roots):
            raise PathPolicyError(f"Fora das pastas permitidas: {rp}")
        parts = {x.lower() for x in rp.parts}
        if parts & _DENY_PARTS:
            raise PathPolicyError("Caminho protegido (credenciais, configurações do sistema ou repositório interno).")
        if _SECRET_NAMES.search(rp.name):
            raise PathPolicyError("Arquivo protegido: parece conter credenciais ou segredos.")
        if write and rp.suffix.lower() in EXECUTABLE_EXT:
            raise PathPolicyError("Não crio nem renomeio arquivos para extensões executáveis.")
        if write and any(rp == r for r in self.roots):
            raise PathPolicyError("A própria pasta raiz não pode ser alterada.")
        return rp

    def is_allowed(self, path: str | Path, *, write: bool = False) -> bool:
        try:
            self.check(path, write=write)
            return True
        except PathPolicyError:
            return False
