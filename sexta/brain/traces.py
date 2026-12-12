"""Rastros de desempenho por turno (ideia do OpenJarvis: medir para melhorar).

Cada pedido grava uma linha em data/traces.jsonl: provedor, segundos, ferramentas usadas (só nomes e sucesso),
trocas de provedor e se terminou bem. NUNCA grava o texto do usuário, respostas ou argumentos das ferramentas.
"""
from __future__ import annotations

import json
import logging
import threading
import time
from collections import Counter
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)
MAX_LINES = 2000


class Traces:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()
        self.recent: list[dict[str, Any]] = []

    def record(self, trace: dict[str, Any]) -> None:
        row = {"ts": int(time.time()), "provider": trace.get("provider"), "seconds": trace.get("seconds"),
               "ok": bool(trace.get("ok")), "fallbacks": list(trace.get("fallbacks") or []),
               "tools": [{"name": t["name"], "ok": bool(t["ok"])} for t in trace.get("tools") or []]}
        self.recent = (self.recent + [row])[-200:]
        try:
            with self._lock:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with self.path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
                if self.path.stat().st_size > 400_000:
                    lines = self.path.read_text(encoding="utf-8").splitlines()[-MAX_LINES // 2:]
                    self.path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        except OSError:
            log.warning("Não consegui gravar o rastro do turno", exc_info=True)

    def summary(self) -> dict[str, Any]:
        rows = self.recent
        if not rows:
            return {"turns": 0}
        secs = sorted(r["seconds"] or 0 for r in rows)
        tools = Counter(t["name"] for r in rows for t in r["tools"])
        fails = Counter(t["name"] for r in rows for t in r["tools"] if not t["ok"])
        return {"turns": len(rows), "median_s": secs[len(secs) // 2], "p90_s": secs[int(len(secs) * 0.9)],
                "ok_rate": round(sum(r["ok"] for r in rows) / len(rows), 2),
                "fallbacks": sum(bool(r["fallbacks"]) for r in rows),
                "top_tools": tools.most_common(5), "failing_tools": fails.most_common(3)}
