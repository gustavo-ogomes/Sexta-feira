"""Perfil do usuário: a Sexta se adapta a quem a usa.

Duas camadas:
1. **Declarada** (`[profile]` no config): papel, foco, palavras-chave de interesse, categorias e fontes preferidas.
2. **Aprendida com o uso** (`adapt = true`): cada pedido sobre um tema/ativo soma pontos (com decaimento de
   ~30 dias), guardados na memória local (tabela kv). Só contadores de temas, nunca conteúdo sensível.

A afinidade (0..1) de uma notícia com o perfil reordena o ranking, alimenta o radar e entra no prompt.
"""
from __future__ import annotations

import re
import time
import unicodedata
from typing import Any

from .config import ProfileCfg

KV_KEY = "profile.usage"
HALF_LIFE_DAYS = 30.0


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFKD", t.lower())
    return "".join(c for c in t if not unicodedata.combining(c))


class UserProfile:
    def __init__(self, cfg: ProfileCfg, memory: Any = None) -> None:
        self.cfg = cfg
        self.memory = memory
        self._kw = [(k, re.compile(rf"(?<![\w]){re.escape(_norm(k))}(?![\w])")) for k in cfg.interests if k.strip()]
        self._trusted = [_norm(s) for s in cfg.trusted_sources]
        self._cats = {c.lower() for c in cfg.focus_categories}

    # ------------------------------------------------------------------ uso aprendido
    def usage(self) -> dict[str, float]:
        if not self.memory:
            return {}
        raw = self.memory.kv_get(KV_KEY, {}) or {}
        now = time.time()
        out = {}
        for k, v in raw.items():
            score, ts = (v if isinstance(v, list) and len(v) == 2 else (float(v), now))
            out[k] = float(score) * 0.5 ** ((now - ts) / (HALF_LIFE_DAYS * 86400))
        return out

    def record(self, *topics: str) -> None:
        """Registra que o usuário pediu algo sobre estes temas (categorias, ativos, palavras-chave)."""
        if not (self.cfg.adapt and self.memory):
            return
        cur = self.usage()
        now = time.time()
        for t in topics:
            t = _norm(t).strip()
            if t:
                cur[t] = cur.get(t, 0.0) + 1.0
        top = dict(sorted(cur.items(), key=lambda kv: -kv[1])[:60])
        self.memory.kv_set(KV_KEY, {k: [round(v, 3), now] for k, v in top.items()})

    def top_topics(self, n: int = 8) -> list[str]:
        return [k for k, _ in sorted(self.usage().items(), key=lambda kv: -kv[1])[:n]]

    # ------------------------------------------------------------------ afinidade
    def matches(self, text: str) -> list[str]:
        t = _norm(text)
        return [k for k, rx in self._kw if rx.search(t)]

    def affinity(self, item: Any) -> float:
        """0..1: palavras-chave do perfil + categoria priorizada + fonte confiável + temas mais pedidos."""
        text = f"{getattr(item, 'title', '')} {getattr(item, 'summary', '')}"
        hits = self.matches(text)
        score = min(0.6, 0.3 * len(hits))
        if getattr(item, "category", "").lower() in self._cats:
            score += 0.2
        src = _norm(getattr(item, "source", ""))
        if any(s and s in src for s in self._trusted):
            score += 0.1
        used = self.usage()
        if used:
            t = _norm(text)
            learned = sum(min(1.0, v / 5) for k, v in used.items() if len(k) > 2 and k in t)
            score += min(0.2, 0.1 * learned)
        return round(min(1.0, score), 3)

    def prompt_block(self) -> str:
        c = self.cfg
        parts = [f"Papel: {c.role}."]
        if c.focus:
            parts.append(f"Contexto do usuário: {c.focus}")
        if c.interests:
            parts.append("Temas prioritários: " + ", ".join(c.interests[:20]) + ".")
        learned = self.top_topics(6)
        if learned:
            parts.append("Mais pedidos recentemente: " + ", ".join(learned) + ".")
        if c.trusted_sources:
            parts.append("Fontes preferidas: " + ", ".join(c.trusted_sources[:12]) + ".")
        return "\n".join(parts)
