"""Memória de longo prazo (com consentimento) e controle da interface."""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from ..memory.store import SensitiveDataError
from .base import Args, Confirmation, RiskLevel, Tool, ToolContext, ToolResult


class SaveArgs(Args):
    content: str = Field(..., min_length=3, max_length=500, description="Fato/preferência em uma frase curta")
    kind: Literal["preference", "fact", "person", "project", "routine"] = "fact"


class MemorySave(Tool):
    name = "memory_save"
    description = ("Guarda uma informação útil sobre o usuário para sessões futuras (preferências, projetos, rotina). "
                   "Use SOMENTE quando o usuário pedir para lembrar ou disser claramente uma preferência. "
                   "Nunca guarde senhas, tokens, documentos ou dados financeiros.")
    Args = SaveArgs
    risk = RiskLevel.LOW

    async def run(self, args: SaveArgs, ctx: ToolContext) -> ToolResult:
        try:
            mid = ctx.memory.add_memory(args.content, args.kind, source="assistant")
        except SensitiveDataError as e:
            return ToolResult(False, f"Não guardei: {e}")
        await ctx.bus.publish("memory.changed", {"action": "add", "id": mid})
        return ToolResult(True, "Anotado na memória.", {"id": mid})


class SearchArgs(Args):
    query: str = Field(..., min_length=2, max_length=200)


class MemorySearch(Tool):
    name = "memory_search"
    description = "Procura nas memórias guardadas e no histórico de conversas anteriores."
    Args = SearchArgs

    async def run(self, args: SearchArgs, ctx: ToolContext) -> ToolResult:
        mems = ctx.memory.search_memories(args.query, 8)
        msgs = ctx.memory.search_messages(args.query, 6)
        return ToolResult(True, f"{len(mems)} memória(s), {len(msgs)} mensagem(ns) relacionadas.",
                          {"memories": [{"id": m["id"], "kind": m["kind"], "content": m["content"]} for m in mems],
                           "messages": [{"role": m["role"], "content": m["content"][:300]} for m in msgs]})


class ForgetArgs(Args):
    id: int = Field(..., ge=1)


class MemoryForget(Tool):
    name = "memory_forget"
    description = "Apaga uma memória guardada pelo id (requer confirmação)."
    Args = ForgetArgs
    risk = RiskLevel.MEDIUM

    def confirmation(self, args: ForgetArgs, ctx: ToolContext) -> Confirmation:
        mem = next((m for m in ctx.memory.list_memories() if m["id"] == args.id), None)
        if not mem:
            raise ValueError("Memória não encontrada.")
        return Confirmation("Esquecer memória", "Apagar", [{"label": "Memória", "value": mem["content"]}],
                            "A informação será removida permanentemente.", reversible=False)

    async def run(self, args: ForgetArgs, ctx: ToolContext) -> ToolResult:
        ok = ctx.memory.delete_memory(args.id)
        await ctx.bus.publish("memory.changed", {"action": "delete", "id": args.id})
        return ToolResult(ok, "Memória apagada." if ok else "Memória não encontrada.")


class UIArgs(Args):
    mode: Literal["full", "compact", "conversation", "news", "hide"]


class UIMode(Tool):
    name = "ui_mode"
    description = "Muda o modo da interface: tela cheia, compacto, conversa, painel de notícias ou ocultar."
    Args = UIArgs
    risk = RiskLevel.LOW

    async def run(self, args: UIArgs, ctx: ToolContext) -> ToolResult:
        if args.mode in ("conversation", "news"):
            await ctx.bus.publish("ui.layout", {"mode": args.mode})
        else:
            await ctx.bus.publish("window.mode", {"mode": args.mode})
        return ToolResult(True, "Interface ajustada.")


TOOLS = [MemorySave(), MemorySearch(), MemoryForget(), UIMode()]
