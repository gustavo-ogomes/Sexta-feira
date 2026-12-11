"""Ferramentas do cérebro (Obsidian): busca e leitura de notas (somente leitura), habilidades e estudo."""
from __future__ import annotations

import asyncio

from pydantic import Field

from ..security.paths import PathPolicyError
from .base import Args, NoArgs, RiskLevel, Tool, ToolContext, ToolResult


def _svc(ctx: ToolContext, name: str):
    s = ctx.services.get(name)
    if s is None:
        raise RuntimeError("Cérebro (Obsidian) não inicializado.")
    return s


class VaultSearchArgs(Args):
    query: str = Field(..., min_length=2, max_length=200, description="O que procurar nas notas")
    only_mine: bool = Field(False, description="true = só no cofre do usuário; false = cofre do usuário e cérebro da Sexta")


class VaultSearch(Tool):
    name = "vault_search"
    description = "Pesquisa nas notas do Obsidian do usuário e no cérebro da Sexta (somente leitura)."
    Args = VaultSearchArgs

    async def run(self, args: VaultSearchArgs, ctx: ToolContext) -> ToolResult:
        v = _svc(ctx, "vault")
        await asyncio.to_thread(v.scan)
        hits = await asyncio.to_thread(v.search, args.query, 6, None, "vault" if args.only_mine else None)
        if not hits:
            return ToolResult(True, "Nada encontrado nas notas.", {"results": []})
        return ToolResult(True, f"{len(hits)} nota(s) encontrada(s).",
                          {"results": [{k: h[k] for k in ("title", "heading", "snippet", "path", "root")} for h in hits]},
                          display={"kind": "notes", "results": hits}, untrusted=True)


class VaultReadArgs(Args):
    note: str = Field(..., min_length=1, max_length=500, description="Título da nota ou caminho retornado pela busca")


class VaultRead(Tool):
    name = "vault_read"
    description = "Lê uma nota do Obsidian (cofre do usuário ou cérebro da Sexta). Somente leitura."
    Args = VaultReadArgs

    async def run(self, args: VaultReadArgs, ctx: ToolContext) -> ToolResult:
        v = _svc(ctx, "vault")
        path = args.note if args.note.lower().endswith(".md") else await asyncio.to_thread(v.resolve_title, args.note)
        if not path:
            return ToolResult(False, "Nota não encontrada.")
        try:
            p = _svc(ctx, "vault_guard").check(path)
        except PathPolicyError as e:
            return ToolResult(False, str(e))
        if not p.is_file():
            return ToolResult(False, "Nota não encontrada.")
        note = await asyncio.to_thread(v.read, str(p))
        return ToolResult(True, f"Nota: {note['title']}", note, untrusted=True)


class ListSkills(Tool):
    name = "list_skills"
    description = "Lista as habilidades que a Sexta aprendeu (nome, resumo, status) e abre a aba Habilidades."

    async def run(self, args: NoArgs, ctx: ToolContext) -> ToolResult:
        store = _svc(ctx, "skills")
        skills = await asyncio.to_thread(store.all)
        await ctx.bus.publish("ui.skills.open", {})
        if not skills:
            return ToolResult(True, "Ainda não aprendi nenhuma habilidade.", {"skills": []})
        return ToolResult(True, f"Tenho {len(skills)} habilidade(s).",
                          {"skills": [{"nome": s.nome, "resumo": s.resumo, "status": s.status} for s in skills[:30]]})


class ShowBrain(Tool):
    name = "show_brain_map"
    description = "Mostra na tela o mapa neural do cérebro (habilidades e notas ligadas como neurônios)."

    async def run(self, args: NoArgs, ctx: ToolContext) -> ToolResult:
        await ctx.bus.publish("ui.layout", {"mode": "brain"})
        n = len(await asyncio.to_thread(_svc(ctx, "skills").all))
        return ToolResult(True, f"Mapa neural aberto: {n} habilidade(s).")


class StudyArgs(Args):
    topic: str = Field("", max_length=160, description="Tema para estudar; vazio = escolhe pela lista de interesses e lacunas")


class StudyNow(Tool):
    name = "study_now"
    description = ("Inicia uma sessão de estudo em segundo plano: pesquisa na web e aprende uma habilidade nova "
                   "(gravada no cérebro). Use quando o usuário pedir para aprender/estudar algo.")
    Args = StudyArgs
    risk = RiskLevel.LOW

    async def run(self, args: StudyArgs, ctx: ToolContext) -> ToolResult:
        learner = _svc(ctx, "learner")
        if learner.running:
            return ToolResult(True, "Já estou estudando agora.")
        topics = [args.topic] if args.topic.strip() else None
        task = asyncio.get_running_loop().create_task(learner.session(reason="pedido do usuário", topics=topics))
        ctx.services.setdefault("_bg", set()).add(task)
        task.add_done_callback(ctx.services["_bg"].discard)
        what = f"sobre {args.topic}" if args.topic.strip() else "pelos meus temas de interesse"
        return ToolResult(True, f"Comecei a estudar {what}. Aviso quando aprender algo.")


TOOLS = [VaultSearch(), VaultRead(), ListSkills(), ShowBrain(), StudyNow()]
