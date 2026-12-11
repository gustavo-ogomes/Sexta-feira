"""Abrir/fechar aplicativos, URLs e pastas."""
from __future__ import annotations

import asyncio
import configparser
import difflib
import os
import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from urllib.parse import quote_plus, urlparse

from pydantic import Field, field_validator

from . import winapi
from .base import Args, Confirmation, RiskLevel, Tool, ToolContext, ToolResult


def norm(text: str) -> str:
    t = unicodedata.normalize("NFKD", text.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"[^a-z0-9+ ]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


# Nomes falados → alvo (URI, executável no PATH/App Paths, ou nome a procurar no Menu Iniciar).
ALIASES: dict[str, str] = {
    "navegador": "url:https://duckduckgo.com", "browser": "url:https://duckduckgo.com",
    "internet": "url:https://duckduckgo.com",
    "spotify": "uri:spotify:",
    "vs code": "find:Visual Studio Code", "vscode": "find:Visual Studio Code", "code": "find:Visual Studio Code",
    "visual studio code": "find:Visual Studio Code",
    "configuracoes": "uri:ms-settings:", "configuracoes do windows": "uri:ms-settings:",
    "calculadora": "uri:calculator:", "bloco de notas": "exe:notepad.exe", "notepad": "exe:notepad.exe",
    "gerenciador de tarefas": "exe:taskmgr.exe", "explorador de arquivos": "exe:explorer.exe",
    "explorer": "exe:explorer.exe", "terminal": "exe:wt.exe", "paint": "exe:mspaint.exe",
    "whatsapp": "uri:whatsapp:", "youtube": "url:https://www.youtube.com", "gmail": "url:https://mail.google.com",
    "word": "find:Word", "excel": "find:Excel", "powerpoint": "find:PowerPoint", "outlook": "find:Outlook",
    "chrome": "find:Google Chrome", "google chrome": "find:Google Chrome", "edge": "find:Microsoft Edge",
    "firefox": "find:Firefox", "discord": "find:Discord", "steam": "find:Steam", "blender": "find:Blender",
    "obs": "find:OBS Studio", "teams": "find:Microsoft Teams",
}

# Nome falado → nomes de processo (para fechar).
PROCESS_ALIASES: dict[str, list[str]] = {
    "spotify": ["spotify.exe"], "vs code": ["code.exe"], "vscode": ["code.exe"], "visual studio code": ["code.exe"],
    "chrome": ["chrome.exe"], "google chrome": ["chrome.exe"], "edge": ["msedge.exe"], "firefox": ["firefox.exe"],
    "navegador": ["chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe"],
    "word": ["winword.exe"], "excel": ["excel.exe"], "powerpoint": ["powerpnt.exe"], "outlook": ["outlook.exe"],
    "bloco de notas": ["notepad.exe"], "notepad": ["notepad.exe"], "discord": ["discord.exe"],
    "steam": ["steam.exe"], "teams": ["ms-teams.exe", "teams.exe"], "blender": ["blender.exe"],
    "obs": ["obs64.exe"], "calculadora": ["calculatorapp.exe"], "paint": ["mspaint.exe"],
}

# Nunca fechados pelo assistente.
PROTECTED_PROCESSES = {
    "system", "system idle process", "csrss.exe", "wininit.exe", "winlogon.exe", "services.exe", "lsass.exe",
    "svchost.exe", "smss.exe", "dwm.exe", "explorer.exe", "fontdrvhost.exe", "sihost.exe", "ctfmon.exe",
    "python.exe", "pythonw.exe", "msmpeng.exe", "securityhealthservice.exe", "taskmgr.exe", "conhost.exe",
    "runtimebroker.exe", "searchhost.exe", "startmenuexperiencehost.exe", "msedgewebview2.exe",
}

_SKIP_WORDS = ("uninstall", "desinstal", "readme", "leia-me", "help", "ajuda", "website", "documentation",
               "release notes", "license")


@dataclass
class AppEntry:
    name: str
    target: str
    key: str


class AppIndex:
    """Índice de aplicativos instalados (atalhos do Menu Iniciar; .desktop no Linux)."""

    def __init__(self) -> None:
        self.entries: list[AppEntry] = []

    def build(self) -> int:
        entries: dict[str, AppEntry] = {}
        if sys.platform == "win32":
            for d in winapi.start_menu_dirs():
                for p in d.rglob("*.lnk"):
                    name = p.stem
                    if any(w in name.lower() for w in _SKIP_WORDS):
                        continue
                    entries.setdefault(norm(name), AppEntry(name, str(p), norm(name)))
        else:
            for d in (Path("/usr/share/applications"), Path.home() / ".local/share/applications"):
                if not d.exists():
                    continue
                for p in d.glob("*.desktop"):
                    cp = configparser.ConfigParser(interpolation=None, strict=False)
                    try:
                        cp.read(p, encoding="utf-8")
                        name = cp.get("Desktop Entry", "Name", fallback=p.stem)
                    except (configparser.Error, UnicodeDecodeError):
                        continue
                    entries.setdefault(norm(name), AppEntry(name, str(p), norm(name)))
        self.entries = sorted(entries.values(), key=lambda e: e.name.lower())
        return len(self.entries)

    def add(self, name: str, target: str) -> None:
        self.entries.append(AppEntry(name, target, norm(name)))

    def find(self, query: str) -> AppEntry | None:
        q = norm(query)
        if not q or not self.entries:
            return None
        for e in self.entries:
            if e.key == q:
                return e
        starts = [e for e in self.entries if e.key.startswith(q + " ") or e.key.startswith(q)]
        if starts:
            return min(starts, key=lambda e: len(e.key))
        qtok = set(q.split())
        contains = [e for e in self.entries if qtok <= set(e.key.split())]
        if contains:
            return min(contains, key=lambda e: len(e.key))
        best = difflib.get_close_matches(q, [e.key for e in self.entries], n=1, cutoff=0.78)
        if best:
            return next(e for e in self.entries if e.key == best[0])
        return None

    def resolve(self, spoken: str) -> tuple[str, str] | None:
        """Retorna (tipo, alvo) — tipo em {url, uri, exe, file}."""
        q = norm(spoken)
        q = re.sub(r"^(o|a|meu|minha|aplicativo|app|programa)\s+", "", q)
        alias = ALIASES.get(q)
        if alias:
            kind, _, target = alias.partition(":")
            if kind == "find":
                e = self.find(target)
                return ("file", e.target) if e else None
            return kind, target
        e = self.find(q)
        return ("file", e.target) if e else None


# --------------------------------------------------------------------- tools
class OpenAppArgs(Args):
    name: str = Field(..., min_length=1, max_length=80, description="Nome do aplicativo, ex.: 'Spotify', 'VS Code'")


class OpenApp(Tool):
    name = "open_app"
    description = "Abre um aplicativo instalado pelo nome (Menu Iniciar), ex.: Spotify, VS Code, navegador, Word."
    Args = OpenAppArgs
    risk = RiskLevel.LOW

    def confirmation(self, args: OpenAppArgs, ctx: ToolContext) -> Confirmation:
        return Confirmation("Abrir aplicativo", "Abrir", [{"label": "Aplicativo", "value": args.name}])

    async def run(self, args: OpenAppArgs, ctx: ToolContext) -> ToolResult:
        index: AppIndex = ctx.services["apps"]
        resolved = index.resolve(args.name)
        if not resolved:
            return ToolResult(False, f"Não encontrei o aplicativo '{args.name}' no Menu Iniciar.")
        kind, target = resolved
        await asyncio.to_thread(winapi.open_target, target)
        label = Path(target).stem if kind == "file" else args.name
        return ToolResult(True, f"Abrindo {label}.", {"target": target, "kind": kind})


class CloseAppArgs(Args):
    name: str = Field(..., min_length=1, max_length=80,
                      description="Nome do aplicativo a fechar, ou 'atual' para a janela em primeiro plano")


def _match_processes(spoken: str) -> list:
    import psutil

    q = norm(spoken)
    names = set(PROCESS_ALIASES.get(q, []))
    if q in ("atual", "aplicativo atual", "janela atual", "o que esta aberto", "este", "esse"):
        # "Atual" = a janela de aplicativo mais à frente que NÃO é o assistente (que costuma estar em foco ao ouvir).
        try:
            wins = winapi.list_windows()
        except winapi.NotSupported:
            return []
        for w in wins:
            if w["pid"] == os.getpid():
                continue
            try:
                p = psutil.Process(w["pid"])
                if (p.name() or "").lower() not in PROTECTED_PROCESSES:
                    return [p]
            except psutil.Error:
                continue
        return []
    procs = []
    for p in psutil.process_iter(["pid", "name"]):
        pname = (p.info.get("name") or "").lower()
        if not pname or pname in PROTECTED_PROCESSES or p.info["pid"] == os.getpid():
            continue
        if pname in names or (not names and norm(pname.removesuffix(".exe")) == q.replace(" ", "")):
            procs.append(p)
    return procs


class CloseApp(Tool):
    name = "close_app"
    description = ("Fecha um aplicativo aberto (tenta fechar normalmente primeiro). "
                   "Use name='atual' para a janela em primeiro plano. Requer confirmação.")
    Args = CloseAppArgs
    risk = RiskLevel.MEDIUM

    def confirmation(self, args: CloseAppArgs, ctx: ToolContext) -> Confirmation:
        procs = _match_processes(args.name)
        if not procs:
            raise ValueError(f"Nenhum aplicativo '{args.name}' aberto (ou ele é protegido).")
        desc = ", ".join(sorted({f"{p.info['name']}" for p in procs}))
        return Confirmation("Fechar aplicativo", "Fechar processo(s)",
                            [{"label": "Aplicativo", "value": desc},
                             {"label": "Processos", "value": ", ".join(str(p.pid) for p in procs[:12])}],
                            "Trabalho não salvo pode ser perdido. Tento fechar normalmente antes de forçar.",
                            reversible=False)

    async def run(self, args: CloseAppArgs, ctx: ToolContext) -> ToolResult:
        import psutil

        procs = _match_processes(args.name)
        if not procs:
            return ToolResult(False, f"'{args.name}' não está aberto.")
        graceful = 0
        for p in procs:
            try:
                graceful += await asyncio.to_thread(winapi.close_windows_of_pid, p.pid)
            except winapi.NotSupported:
                break
        if graceful:
            _, alive = await asyncio.to_thread(psutil.wait_procs, procs, 4)
        else:
            alive = procs
        for p in alive:
            try:
                p.terminate()
            except psutil.Error:
                pass
        return ToolResult(True, f"Fechei {args.name}.", {"processes": len(procs), "graceful_windows": graceful})


class OpenUrlArgs(Args):
    url: str = Field(..., max_length=2000)

    @field_validator("url")
    @classmethod
    def _http_only(cls, v: str) -> str:
        u = urlparse(v.strip())
        if u.scheme not in ("http", "https") or not u.netloc:
            raise ValueError("Somente endereços http(s) completos.")
        return v.strip()


class OpenUrl(Tool):
    name = "open_url"
    description = "Abre um endereço http(s) no navegador padrão."
    Args = OpenUrlArgs
    risk = RiskLevel.LOW

    def confirmation(self, args: OpenUrlArgs, ctx: ToolContext) -> Confirmation:
        return Confirmation("Abrir endereço", "Abrir no navegador", [{"label": "URL", "value": args.url}])

    async def run(self, args: OpenUrlArgs, ctx: ToolContext) -> ToolResult:
        await asyncio.to_thread(winapi.open_target, args.url)
        return ToolResult(True, "Abri o endereço no navegador.", {"url": args.url})


class BrowserSearchArgs(Args):
    query: str = Field(..., min_length=1, max_length=300)
    site: Literal["web", "youtube", "imagens", "maps"] = "web"


class BrowserSearch(Tool):
    name = "browser_search"
    description = "Abre uma pesquisa no navegador (web, YouTube, imagens ou mapas) para o usuário ver."
    Args = BrowserSearchArgs
    risk = RiskLevel.LOW

    async def run(self, args: BrowserSearchArgs, ctx: ToolContext) -> ToolResult:
        q = quote_plus(args.query)
        url = {"web": f"https://duckduckgo.com/?q={q}", "youtube": f"https://www.youtube.com/results?search_query={q}",
               "imagens": f"https://duckduckgo.com/?q={q}&iax=images&ia=images",
               "maps": f"https://www.google.com/maps/search/{q}"}[args.site]
        await asyncio.to_thread(winapi.open_target, url)
        return ToolResult(True, f"Abri a pesquisa por '{args.query}'.", {"url": url})


KNOWN_FOLDERS = {
    "downloads": "~/Downloads", "documentos": "~/Documents", "documents": "~/Documents",
    "area de trabalho": "~/Desktop", "desktop": "~/Desktop", "imagens": "~/Pictures", "fotos": "~/Pictures",
    "musicas": "~/Music", "videos": "~/Videos", "projetos": "~/Projects", "pasta pessoal": "~",
}


class OpenFolderArgs(Args):
    path: str = Field(..., max_length=500, description="Caminho absoluto ou nome conhecido (Downloads, Documentos...)")


class OpenFolder(Tool):
    name = "open_folder"
    description = "Abre uma pasta no Explorador de Arquivos (nomes conhecidos ou caminho dentro das pastas permitidas)."
    Args = OpenFolderArgs
    risk = RiskLevel.LOW

    async def run(self, args: OpenFolderArgs, ctx: ToolContext) -> ToolResult:
        guard = ctx.services["paths"]
        raw = KNOWN_FOLDERS.get(norm(args.path), args.path)
        p = Path(os.path.expanduser(raw))
        if raw != "~":
            p = guard.check(p)
        if not p.is_dir():
            return ToolResult(False, f"A pasta não existe: {p}")
        await asyncio.to_thread(winapi.open_target, str(p))
        return ToolResult(True, f"Abri a pasta {p.name or p}.", {"path": str(p)})


class WindowArgs(Args):
    action: Literal["focus", "minimize", "maximize", "restore", "show_desktop", "list"] = Field(
        ..., description="focus = trazer para frente; show_desktop = mostrar a área de trabalho; list = listar janelas")
    app: str = Field("", max_length=80, description="Aplicativo ou parte do título; vazio = janela ativa (fora o assistente)")


def _find_window(spoken: str) -> dict | None:
    import psutil

    wins = winapi.list_windows()
    if not spoken.strip():
        return wins[0] if wins else None
    q = norm(spoken)
    names = set(PROCESS_ALIASES.get(q, []))
    for w in wins:
        try:
            pname = psutil.Process(w["pid"]).name().lower()
        except psutil.Error:
            continue
        if pname in names or norm(pname.removesuffix(".exe")) == q.replace(" ", "") or q in norm(w["title"]):
            return w
    return None


class WindowControl(Tool):
    name = "window_control"
    description = ("Gerencia janelas: trazer um aplicativo para frente, minimizar, maximizar, restaurar, "
                   "mostrar a área de trabalho ou listar as janelas abertas.")
    Args = WindowArgs
    risk = RiskLevel.LOW
    platforms = ("win32",)

    def risk_for(self, args: WindowArgs, ctx: ToolContext) -> RiskLevel:
        return RiskLevel.READ if args.action == "list" else RiskLevel.LOW

    async def run(self, args: WindowArgs, ctx: ToolContext) -> ToolResult:
        if args.action == "show_desktop":
            await asyncio.to_thread(winapi.show_desktop)
            return ToolResult(True, "Área de trabalho à vista.")
        if args.action == "list":
            wins = await asyncio.to_thread(winapi.list_windows)
            titles = [w["title"][:80] for w in wins[:20]]
            # Títulos vêm de páginas/documentos de terceiros: tratados como não confiáveis.
            return ToolResult(True, f"{len(wins)} janela(s) aberta(s).", {"windows": titles}, untrusted=True)
        w = await asyncio.to_thread(_find_window, args.app)
        if not w:
            return ToolResult(False, f"Não encontrei uma janela de '{args.app}'." if args.app else "Nenhuma janela aberta.")
        await asyncio.to_thread(winapi.window_action, w["hwnd"], args.action)
        verb = {"focus": "Trouxe para frente", "minimize": "Minimizei", "maximize": "Maximizei", "restore": "Restaurei"}
        return ToolResult(True, f"{verb[args.action]}: {w['title'][:60]}.")


class ListAppsArgs(Args):
    query: str = Field("", max_length=80)


class ListInstalledApps(Tool):
    name = "list_installed_apps"
    description = "Lista aplicativos instalados que correspondem a um termo (para descobrir o nome exato)."
    Args = ListAppsArgs

    async def run(self, args: ListAppsArgs, ctx: ToolContext) -> ToolResult:
        index: AppIndex = ctx.services["apps"]
        q = norm(args.query)
        names = [e.name for e in index.entries if not q or q in e.key][:40]
        return ToolResult(True, f"{len(names)} aplicativo(s) encontrados.", {"apps": names})


TOOLS = [WindowControl(), OpenApp(), CloseApp(), OpenUrl(), BrowserSearch(), OpenFolder(), ListInstalledApps()]
