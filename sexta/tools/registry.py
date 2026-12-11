"""Registro de ferramentas: validação de argumentos, política, execução e auditoria."""
from __future__ import annotations

import asyncio
import json
import logging
import sys
import time
from typing import Any

from pydantic import ValidationError

from ..security.permissions import PermissionManager
from .base import Tool, ToolContext, ToolResult

log = logging.getLogger(__name__)


class ToolRegistry:
    def __init__(self, permissions: PermissionManager) -> None:
        self.permissions = permissions
        self.tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        if sys.platform not in tool.platforms:
            log.debug("Ferramenta %s indisponível nesta plataforma", tool.name)
            return
        if tool.name in self.tools:
            raise ValueError(f"Ferramenta duplicada: {tool.name}")
        self.tools[tool.name] = tool

    def schemas(self) -> list[dict[str, Any]]:
        return [t.schema() for t in self.tools.values()]

    def describe(self) -> list[dict[str, str]]:
        return [{"name": t.name, "risk": t.risk.value, "description": t.description} for t in self.tools.values()]

    async def call(self, name: str, raw_args: dict[str, Any] | str | None, ctx: ToolContext) -> ToolResult:
        tool = self.tools.get(name)
        if tool is None:
            return ToolResult(False, f"Ferramenta desconhecida: {name}. Use apenas as ferramentas disponíveis.")
        if isinstance(raw_args, str):
            try:
                raw_args = json.loads(raw_args) if raw_args.strip() else {}
            except json.JSONDecodeError:
                return ToolResult(False, "Argumentos inválidos (JSON malformado).")
        raw_args = raw_args or {}
        try:
            args = tool.Args.model_validate(raw_args)
        except ValidationError as e:
            errs = "; ".join(f"{'.'.join(map(str, er['loc']))}: {er['msg']}" for er in e.errors()[:5])
            return ToolResult(False, f"Argumentos inválidos para {name}: {errs}")

        args_dict = args.model_dump()
        risk = tool.risk_for(args, ctx)
        turn = ctx.turn
        try:
            confirmation = tool.confirmation(args, ctx)
        except Exception as e:  # noqa: BLE001 — a descrição falhou (ex.: arquivo inexistente)
            return ToolResult(False, str(e))
        decision = await self.permissions.authorize(
            name, args_dict, risk, confirmation,
            tainted=bool(turn and turn.tainted), cancel=turn.cancel if turn else None)
        if not decision.allowed:
            ctx.memory.audit(name, risk.value, args_dict, "denied", decision.reason)
            return ToolResult(False, f"Ação não executada: {decision.reason}")

        call_id = f"{name}-{int(time.time() * 1000)}"
        await ctx.bus.publish("tool.started", {"id": call_id, "tool": name, "risk": risk.value, "args": args_dict})
        try:
            result = await tool.run(args, ctx)
        except asyncio.CancelledError:
            ctx.memory.audit(name, risk.value, args_dict, decision.confirmed_by or "allowed", "cancelado")
            await ctx.bus.publish("tool.finished", {"id": call_id, "tool": name, "ok": False, "message": "Cancelado"})
            raise
        except Exception as e:  # noqa: BLE001
            log.exception("Falha na ferramenta %s", name)
            result = ToolResult(False, f"Erro ao executar {name}: {e}")
        if result.untrusted and turn is not None:
            turn.tainted = True
        ctx.memory.audit(name, risk.value, args_dict, decision.confirmed_by or "allowed", result.message)
        await ctx.bus.publish("tool.finished", {"id": call_id, "tool": name, "ok": result.ok,
                                                "message": result.message, "display": result.display})
        return result
