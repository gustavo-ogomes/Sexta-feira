"""Política de permissões e confirmações vinculadas a argumentos.

Regras:
- READ executa; LOW executa e registra — exceto quando o turno está "contaminado" por conteúdo externo
  (web/arquivos), caso em que LOW também pede confirmação (defesa contra prompt injection).
- MEDIUM pede confirmação (clique ou voz "confirmo").
- HIGH pede confirmação detalhada e SÓ aceita clique na interface.
- FORBIDDEN nunca executa.
- Cada autorização vale para UMA chamada, identificada pelo hash (ferramenta + argumentos canônicos).
  Consentimentos antigos não autorizam ações futuras.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any

from ..core.events import EventBus
from ..tools.base import Confirmation, RiskLevel

log = logging.getLogger(__name__)


def args_hash(tool: str, args: dict[str, Any]) -> str:
    canon = json.dumps({"tool": tool, "args": args}, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


@dataclass
class PendingConfirmation:
    id: str
    tool: str
    risk: RiskLevel
    digest: str
    confirmation: Confirmation
    created: float = field(default_factory=time.time)
    expires: float = 0.0
    future: asyncio.Future | None = None

    def public(self) -> dict[str, Any]:
        return {"id": self.id, "tool": self.tool, "risk": self.risk.value, "expires": self.expires,
                "voice_allowed": self.risk != RiskLevel.HIGH, **asdict(self.confirmation)}


@dataclass
class Decision:
    allowed: bool
    reason: str
    confirmed_by: str = ""     # "", "policy", "click", "voice"


class PermissionManager:
    def __init__(self, bus: EventBus, timeout: float = 60.0) -> None:
        self.bus = bus
        self.timeout = timeout
        self.pending: dict[str, PendingConfirmation] = {}

    def needs_confirmation(self, risk: RiskLevel, tainted: bool) -> bool:
        if risk in (RiskLevel.MEDIUM, RiskLevel.HIGH):
            return True
        return risk == RiskLevel.LOW and tainted

    async def authorize(self, tool: str, args: dict[str, Any], risk: RiskLevel, confirmation: Confirmation,
                        *, tainted: bool = False, cancel: asyncio.Event | None = None) -> Decision:
        if risk == RiskLevel.FORBIDDEN:
            return Decision(False, "Ação proibida pela política de segurança.")
        if not self.needs_confirmation(risk, tainted):
            return Decision(True, "Permitido pela política.", "policy")

        loop = asyncio.get_running_loop()
        pc = PendingConfirmation(id=uuid.uuid4().hex[:12], tool=tool, risk=risk, digest=args_hash(tool, args),
                                 confirmation=confirmation, expires=time.time() + self.timeout,
                                 future=loop.create_future())
        self.pending[pc.id] = pc
        await self.bus.publish("confirm.request", pc.public())
        waiters = [pc.future]
        cancel_task = None
        if cancel is not None:
            cancel_task = loop.create_task(cancel.wait())
            waiters.append(cancel_task)
        decision = Decision(False, "Confirmação cancelada (negado por padrão).")   # vale se a tarefa for cancelada
        try:
            done, _ = await asyncio.wait(waiters, timeout=self.timeout, return_when=asyncio.FIRST_COMPLETED)
            if pc.future in done:
                approved, via = pc.future.result()
                decision = Decision(approved, "Autorizado pelo usuário." if approved else "Negado pelo usuário.", via)
            elif cancel_task is not None and cancel_task in done:
                decision = Decision(False, "Tarefa interrompida.")
            else:
                decision = Decision(False, "Sem resposta: confirmação expirou (negado por padrão).")
        finally:
            if cancel_task:
                cancel_task.cancel()
            self.pending.pop(pc.id, None)
            await self.bus.publish("confirm.resolved", {"id": pc.id, "approved": decision.allowed,
                                                        "reason": decision.reason})
        # Verificação final: a autorização só vale para exatamente estes argumentos.
        if decision.allowed and args_hash(tool, args) != pc.digest:
            return Decision(False, "Argumentos mudaram após a confirmação.")
        return decision

    def resolve(self, confirm_id: str, approved: bool, via: str = "click") -> bool:
        pc = self.pending.get(confirm_id)
        if not pc or not pc.future or pc.future.done():
            return False
        if approved and via == "voice" and pc.risk == RiskLevel.HIGH:
            log.info("Confirmação por voz recusada para ação de alto risco %s", pc.tool)
            return False
        pc.future.set_result((approved, via))
        return True

    def resolve_latest_by_voice(self, approved: bool) -> bool:
        if not self.pending:
            return False
        latest = max(self.pending.values(), key=lambda p: p.created)
        return self.resolve(latest.id, approved, via="voice")

    def deny_all(self, reason: str = "stop") -> None:
        for pc in list(self.pending.values()):
            if pc.future and not pc.future.done():
                pc.future.set_result((False, reason))
