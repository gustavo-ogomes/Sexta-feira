"""Arquivos: localizar e ler livremente (dentro das pastas permitidas); alterar SOMENTE com autorização.

Toda operação que modifica, move ou exclui arquivos é RiskLevel.HIGH (ou MEDIUM para criar algo novo),
exige confirmação explícita por clique e vale apenas para aquela operação exata.
Exclusão sempre envia para a Lixeira (send2trash), nunca apaga definitivamente.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import os
import shutil
import time
import uuid
from pathlib import Path

from pydantic import Field

from ..security.paths import PathGuard, PathPolicyError
from .apps import norm
from .base import Args, Confirmation, RiskLevel, Tool, ToolContext, ToolResult

SKIP_DIRS = {"node_modules", ".git", ".venv", "venv", "__pycache__", ".cache", "appdata", "$recycle.bin", ".idea",
             ".vs", "dist", "build", ".gradle", ".m2", ".npm", ".nuget", "site-packages"}
TEXT_EXT = {".txt", ".md", ".py", ".json", ".csv", ".log", ".ini", ".toml", ".yaml", ".yml", ".xml", ".html",
            ".css", ".js", ".ts", ".tsx", ".jsx", ".java", ".c", ".cpp", ".h", ".cs", ".go", ".rs", ".sql", ".bat",
            ".ps1", ".sh", ".srt", ".tex", ".rtf"}

CATEGORIES = {
    "Imagens": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg", ".heic", ".tiff", ".raw"},
    "Documentos": {".pdf", ".doc", ".docx", ".odt", ".txt", ".md", ".rtf", ".tex", ".epub"},
    "Planilhas": {".xls", ".xlsx", ".ods", ".csv"},
    "Apresentações": {".ppt", ".pptx", ".odp", ".key"},
    "Áudio": {".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac"},
    "Vídeos": {".mp4", ".mkv", ".avi", ".mov", ".webm", ".wmv"},
    "Compactados": {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2"},
    "Código": {".py", ".js", ".ts", ".java", ".c", ".cpp", ".cs", ".go", ".rs", ".html", ".css", ".json", ".ipynb"},
    "Instaladores": {".exe", ".msi"},
    "3D": {".blend", ".fbx", ".obj", ".stl", ".glb", ".gltf"},
}


def _guard(ctx: ToolContext) -> PathGuard:
    return ctx.services["paths"]


def _fmt_size(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def _info(p: Path) -> dict:
    st = p.stat()
    return {"path": str(p), "name": p.name, "size": _fmt_size(st.st_size), "is_dir": p.is_dir(),
            "modified": dt.datetime.fromtimestamp(st.st_mtime).strftime("%d/%m/%Y %H:%M")}


# ---------------------------------------------------------------- consulta
class FindArgs(Args):
    query: str = Field("", max_length=120, description="Parte do nome do arquivo (pode ficar vazio se usar filtros)")
    days: int | None = Field(None, ge=0, le=3650, description="Modificado nos últimos N dias (ontem = 2)")
    extensions: list[str] = Field(default_factory=list, max_length=12, description="Ex.: ['.pdf', '.docx']")
    folder: str = Field("", max_length=500, description="Restringir a uma pasta (caminho absoluto permitido)")
    limit: int = Field(15, ge=1, le=50)


def find_files(guard: PathGuard, query: str, days: int | None, extensions: list[str], folder: str, limit: int,
               time_budget: float = 5.0, max_entries: int = 250_000) -> tuple[list[dict], bool]:
    roots = [guard.check(folder)] if folder else list(guard.roots)
    q_tokens = norm(query).split()
    exts = {e.lower() if e.startswith(".") else f".{e.lower()}" for e in extensions}
    cutoff = time.time() - days * 86400 if days is not None else None
    deadline = time.monotonic() + time_budget
    found: list[tuple[float, Path]] = []
    scanned = 0
    truncated = False
    stack = list(roots)
    while stack:
        if time.monotonic() > deadline or scanned > max_entries:
            truncated = True
            break
        d = stack.pop()
        try:
            with os.scandir(d) as it:
                for e in it:
                    scanned += 1
                    name = e.name
                    if name.startswith(".") or name.startswith("~$"):
                        continue
                    try:
                        if e.is_dir(follow_symlinks=False):
                            if name.lower() not in SKIP_DIRS:
                                stack.append(e.path)
                            continue
                        if exts and os.path.splitext(name)[1].lower() not in exts:
                            continue
                        if q_tokens:
                            nn = norm(name)
                            if not all(t in nn for t in q_tokens):
                                continue
                        mtime = e.stat(follow_symlinks=False).st_mtime
                        if cutoff and mtime < cutoff:
                            continue
                        if guard.is_allowed(e.path):
                            found.append((mtime, Path(e.path)))
                    except OSError:
                        continue
        except OSError:
            continue
    found.sort(key=lambda x: -x[0])
    out = []
    for _, p in found[:limit]:
        try:
            out.append(_info(p))
        except OSError:
            continue
    return out, truncated


class FindFiles(Tool):
    name = "find_files"
    description = ("Procura arquivos pelo nome, data de modificação e/ou extensão dentro das pastas permitidas "
                   "(Documentos, Downloads, Área de Trabalho...). Somente leitura.")
    Args = FindArgs

    async def run(self, args: FindArgs, ctx: ToolContext) -> ToolResult:
        if not args.query and args.days is None and not args.extensions:
            return ToolResult(False, "Informe parte do nome, um período (days) ou extensões.")
        results, truncated = await asyncio.to_thread(find_files, _guard(ctx), args.query, args.days,
                                                     args.extensions, args.folder, args.limit)
        msg = f"Encontrei {len(results)} arquivo(s)." if results else "Não encontrei arquivos com esses critérios."
        if truncated:
            msg += " (Busca parcial: limite de tempo atingido.)"
        return ToolResult(True, msg, {"files": results}, display={"kind": "files", "files": results})


class PathArgs(Args):
    path: str = Field(..., min_length=1, max_length=500)


DOC_EXT = {".pdf", ".docx", ".odt"}


def _extract_doc(p: Path, limit: int) -> str:
    """Extrai apenas texto (nunca executa macros/scripts). DOCX/ODT via zipfile+XML; PDF via pypdf (opcional)."""
    ext = p.suffix.lower()
    if ext == ".pdf":
        from pypdf import PdfReader
        out: list[str] = []
        size = 0
        for page in PdfReader(str(p)).pages[:200]:
            t = page.extract_text() or ""
            out.append(t)
            size += len(t)
            if size >= limit:
                break
        return "\n".join(out)[:limit]
    import re as _re
    import zipfile
    member = "word/document.xml" if ext == ".docx" else "content.xml"
    with zipfile.ZipFile(p) as z:
        info = z.getinfo(member)
        if info.file_size > 50 * 1024 * 1024:  # proteção contra "zip bomb"
            raise ValueError("documento grande demais")
        xml = z.read(member).decode("utf-8", errors="replace")
    xml = _re.sub(r"</w:p>|</text:p>|</text:h>|<w:br[^>]*/>|<w:tab[^>]*/>", "\n", xml)
    text = _re.sub(r"<[^>]+>", "", xml)
    import html as _html
    text = _html.unescape(text)
    return _re.sub(r"\n{3,}", "\n\n", text).strip()[:limit]


class ReadFile(Tool):
    name = "read_file"
    description = "Lê o texto de um arquivo (txt, md, csv, código, PDF, DOCX, ODT) dentro das pastas permitidas (limite de tamanho)."
    Args = PathArgs

    async def run(self, args: PathArgs, ctx: ToolContext) -> ToolResult:
        p = _guard(ctx).check(args.path)
        if not p.is_file():
            return ToolResult(False, "Arquivo não encontrado.")
        limit = ctx.settings.security.max_read_bytes
        ext = p.suffix.lower()
        if ext in DOC_EXT:
            if p.stat().st_size > 60 * 1024 * 1024:
                return ToolResult(False, f"{p.name} é grande demais para leitura (limite de 60 MB).")
            try:
                text = await asyncio.to_thread(_extract_doc, p, limit)
            except ImportError:
                return ToolResult(False, "Para ler PDF instale o pacote opcional 'pypdf' (requirements-optional.txt).")
            except Exception as e:  # noqa: BLE001 - arquivo corrompido/protegido
                return ToolResult(False, f"Não consegui extrair o texto de {p.name}: {type(e).__name__}.")
            if not text.strip():
                return ToolResult(False, f"{p.name} não tem texto extraível (talvez seja digitalizado).")
            return ToolResult(True, f"Conteúdo de {p.name}" + (" (truncado)" if len(text) >= limit else ""),
                              {"path": str(p), "content": text[:limit]}, untrusted=True)
        if ext not in TEXT_EXT:
            return ToolResult(False, f"Ainda não sei ler arquivos {p.suffix or 'sem extensão'} (texto, PDF, DOCX, ODT).")
        raw = await asyncio.to_thread(lambda: p.open("rb").read(limit + 1))
        text = raw[:limit].decode("utf-8", errors="replace")
        return ToolResult(True, f"Conteúdo de {p.name}" + (" (truncado)" if len(raw) > limit else ""),
                          {"path": str(p), "content": text}, untrusted=True)


class FileInfo(Tool):
    name = "file_info"
    description = "Mostra tamanho, data de modificação e tipo de um arquivo ou pasta permitido."
    Args = PathArgs

    async def run(self, args: PathArgs, ctx: ToolContext) -> ToolResult:
        p = _guard(ctx).check(args.path)
        if not p.exists():
            return ToolResult(False, "Caminho não encontrado.")
        info = _info(p)
        if p.is_dir():
            try:
                info["items"] = sum(1 for _ in p.iterdir())
            except OSError:
                pass
        return ToolResult(True, f"{p.name}: {info['size']}, modificado em {info['modified']}.", info)


# ---------------------------------------------------------------- alteração
class CreateFolderArgs(Args):
    path: str = Field(..., min_length=1, max_length=500)


class CreateFolder(Tool):
    name = "create_folder"
    description = "Cria uma nova pasta (requer confirmação)."
    Args = CreateFolderArgs
    risk = RiskLevel.MEDIUM

    def confirmation(self, args: CreateFolderArgs, ctx: ToolContext) -> Confirmation:
        p = _guard(ctx).check(args.path, write=True)
        if p.exists():
            raise ValueError("Essa pasta já existe.")
        return Confirmation("Criar pasta", "Criar", [{"label": "Pasta", "value": p.name},
                                                    {"label": "Local", "value": str(p.parent)}],
                            "Uma pasta vazia será criada.")

    async def run(self, args: CreateFolderArgs, ctx: ToolContext) -> ToolResult:
        p = _guard(ctx).check(args.path, write=True)
        await asyncio.to_thread(p.mkdir, parents=True, exist_ok=False)
        return ToolResult(True, f"Pasta {p.name} criada.", {"path": str(p)})


class WriteArgs(Args):
    path: str = Field(..., min_length=1, max_length=500)
    content: str = Field(..., max_length=500_000)
    overwrite: bool = False


class WriteTextFile(Tool):
    name = "write_text_file"
    description = ("Cria um arquivo de texto (ex.: um resumo .md). Sobrescrever um arquivo existente exige "
                   "overwrite=true e confirmação de alto risco.")
    Args = WriteArgs
    risk = RiskLevel.MEDIUM

    def risk_for(self, args: WriteArgs, ctx: ToolContext) -> RiskLevel:
        try:
            exists = Path(os.path.expanduser(args.path)).exists()
        except OSError:
            exists = False
        return RiskLevel.HIGH if exists else RiskLevel.MEDIUM

    def confirmation(self, args: WriteArgs, ctx: ToolContext) -> Confirmation:
        p = _guard(ctx).check(args.path, write=True)
        if p.exists() and not args.overwrite:
            raise ValueError("O arquivo já existe. Peça explicitamente para sobrescrever.")
        preview = args.content[:240] + ("…" if len(args.content) > 240 else "")
        return Confirmation("Sobrescrever arquivo" if p.exists() else "Criar arquivo",
                            "Sobrescrever" if p.exists() else "Criar",
                            [{"label": "Arquivo", "value": p.name}, {"label": "Local", "value": str(p.parent)},
                             {"label": "Tamanho", "value": _fmt_size(len(args.content.encode()))},
                             {"label": "Prévia", "value": preview}],
                            "O conteúdo atual será substituído e NÃO poderá ser recuperado pelo assistente."
                            if p.exists() else "Um novo arquivo será criado.", reversible=not p.exists())

    async def run(self, args: WriteArgs, ctx: ToolContext) -> ToolResult:
        p = _guard(ctx).check(args.path, write=True)
        if p.exists() and not args.overwrite:
            return ToolResult(False, "O arquivo já existe.")
        await asyncio.to_thread(p.write_text, args.content, encoding="utf-8")
        return ToolResult(True, f"Arquivo {p.name} salvo.", {"path": str(p)})


class MoveArgs(Args):
    source: str = Field(..., min_length=1, max_length=500)
    destination: str = Field(..., min_length=1, max_length=500,
                             description="Caminho final completo, ou uma pasta existente")


def _resolve_move(guard: PathGuard, source: str, destination: str) -> tuple[Path, Path]:
    src = guard.check(source, write=True)
    if not src.exists():
        raise ValueError(f"Origem não encontrada: {src}")
    dst = guard.check(destination, write=True) if not Path(os.path.expanduser(destination)).is_dir() \
        else guard.check(Path(os.path.expanduser(destination)) / src.name, write=True)
    if dst.exists():
        raise ValueError(f"Já existe um item em {dst}. Não sobrescrevo arquivos ao mover.")
    if src in dst.parents:
        raise ValueError("Não é possível mover uma pasta para dentro dela mesma.")
    return src, dst


class MoveFile(Tool):
    name = "move_file"
    description = "Move ou renomeia um arquivo/pasta dentro das pastas permitidas (confirmação obrigatória por clique)."
    Args = MoveArgs
    risk = RiskLevel.HIGH

    def confirmation(self, args: MoveArgs, ctx: ToolContext) -> Confirmation:
        src, dst = _resolve_move(_guard(ctx), args.source, args.destination)
        op = "Renomear" if src.parent == dst.parent else "Mover"
        return Confirmation(f"{op} {'pasta' if src.is_dir() else 'arquivo'}", op,
                            [{"label": "Item", "value": src.name}, {"label": "Local atual", "value": str(src.parent)},
                             {"label": "Novo caminho", "value": str(dst)}],
                            "Programas ou atalhos que apontam para o caminho antigo podem deixar de encontrá-lo.")

    async def run(self, args: MoveArgs, ctx: ToolContext) -> ToolResult:
        src, dst = _resolve_move(_guard(ctx), args.source, args.destination)
        dst.parent.mkdir(parents=True, exist_ok=True)
        await asyncio.to_thread(shutil.move, str(src), str(dst))
        return ToolResult(True, f"{src.name} agora está em {dst.parent}.", {"from": str(src), "to": str(dst)})


class DeleteFile(Tool):
    name = "delete_file"
    description = "Envia um arquivo ou pasta para a Lixeira (confirmação obrigatória por clique). Nunca apaga definitivamente."
    Args = PathArgs
    risk = RiskLevel.HIGH

    def confirmation(self, args: PathArgs, ctx: ToolContext) -> Confirmation:
        p = _guard(ctx).check(args.path, write=True)
        if not p.exists():
            raise ValueError("Item não encontrado.")
        info = _info(p)
        return Confirmation(f"Excluir {'pasta' if p.is_dir() else 'arquivo'}", "Enviar para a Lixeira",
                            [{"label": "Item", "value": p.name}, {"label": "Local", "value": str(p.parent)},
                             {"label": "Tamanho", "value": info["size"]},
                             {"label": "Modificado", "value": info["modified"]}],
                            "O item sai da pasta e vai para a Lixeira do Windows, de onde pode ser restaurado.")

    async def run(self, args: PathArgs, ctx: ToolContext) -> ToolResult:
        from send2trash import send2trash

        p = _guard(ctx).check(args.path, write=True)
        await asyncio.to_thread(send2trash, str(p))
        return ToolResult(True, f"{p.name} foi para a Lixeira.", {"path": str(p)})


# ---------------------------------------------------------------- organização
class OrganizeArgs(Args):
    folder: str = Field(..., min_length=1, max_length=500)


def build_organize_plan(guard: PathGuard, folder: str) -> list[dict]:
    base = guard.check(folder)
    if not base.is_dir():
        raise ValueError("Pasta não encontrada.")
    plan = []
    for e in sorted(base.iterdir(), key=lambda x: x.name.lower()):
        if e.is_dir() or e.name.startswith(".") or not guard.is_allowed(e, write=True):
            continue
        cat = next((c for c, exts in CATEGORIES.items() if e.suffix.lower() in exts), None)
        if not cat:
            continue
        target = base / cat / e.name
        if target.exists():
            continue
        plan.append({"from": str(e), "to": str(target), "category": cat})
    return plan


class PlanOrganize(Tool):
    name = "plan_organize_folder"
    description = ("Analisa uma pasta e PROPÕE um plano para organizar arquivos em subpastas por tipo. "
                   "Não altera nada; devolve um plan_id que pode ser aplicado com apply_organize_plan.")
    Args = OrganizeArgs

    async def run(self, args: OrganizeArgs, ctx: ToolContext) -> ToolResult:
        plan = await asyncio.to_thread(build_organize_plan, _guard(ctx), args.folder)
        if not plan:
            return ToolResult(True, "Nada a organizar nessa pasta.", {"moves": []})
        plan_id = uuid.uuid4().hex[:8]
        ctx.services.setdefault("organize_plans", {})[plan_id] = {"folder": args.folder, "moves": plan}
        summary: dict[str, int] = {}
        for m in plan:
            summary[m["category"]] = summary.get(m["category"], 0) + 1
        return ToolResult(True, f"Plano com {len(plan)} movimentações: " +
                          ", ".join(f"{v} em {k}" for k, v in summary.items()) + ". Nada foi alterado ainda.",
                          {"plan_id": plan_id, "summary": summary, "moves": plan[:30]},
                          display={"kind": "organize_plan", "plan_id": plan_id, "summary": summary,
                                   "moves": plan[:60]})


class ApplyPlanArgs(Args):
    plan_id: str = Field(..., min_length=4, max_length=16)


class ApplyOrganizePlan(Tool):
    name = "apply_organize_plan"
    description = "Aplica um plano de organização proposto antes (confirmação obrigatória por clique)."
    Args = ApplyPlanArgs
    risk = RiskLevel.HIGH

    def _plan(self, args: ApplyPlanArgs, ctx: ToolContext) -> dict:
        plan = ctx.services.get("organize_plans", {}).get(args.plan_id)
        if not plan:
            raise ValueError("Plano não encontrado ou expirado. Gere um novo com plan_organize_folder.")
        return plan

    def confirmation(self, args: ApplyPlanArgs, ctx: ToolContext) -> Confirmation:
        plan = self._plan(args, ctx)
        moves = plan["moves"]
        listing = "\n".join(f"{Path(m['from']).name} → {m['category']}/" for m in moves[:25])
        if len(moves) > 25:
            listing += f"\n… e mais {len(moves) - 25}"
        return Confirmation("Organizar pasta", f"Mover {len(moves)} arquivo(s) para subpastas",
                            [{"label": "Pasta", "value": plan["folder"]}, {"label": "Movimentações", "value": listing}],
                            "Os arquivos mudam de lugar dentro da mesma pasta. Nenhum é excluído ou sobrescrito.")

    async def run(self, args: ApplyPlanArgs, ctx: ToolContext) -> ToolResult:
        plan = self._plan(args, ctx)
        guard = _guard(ctx)
        done, skipped = 0, 0
        for m in plan["moves"]:
            try:
                src, dst = guard.check(m["from"], write=True), guard.check(m["to"], write=True)
                if not src.exists() or dst.exists():
                    skipped += 1
                    continue
                dst.parent.mkdir(exist_ok=True)
                await asyncio.to_thread(shutil.move, str(src), str(dst))
                done += 1
            except (OSError, PathPolicyError):
                skipped += 1
        ctx.services["organize_plans"].pop(args.plan_id, None)
        return ToolResult(True, f"Organizei {done} arquivo(s)" + (f"; {skipped} ignorado(s)." if skipped else "."),
                          {"moved": done, "skipped": skipped})


TOOLS = [FindFiles(), ReadFile(), FileInfo(), CreateFolder(), WriteTextFile(), MoveFile(), DeleteFile(),
         PlanOrganize(), ApplyOrganizePlan()]
