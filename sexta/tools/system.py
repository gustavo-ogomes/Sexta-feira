"""Informações do sistema, mídia, volume e inicialização automática."""
from __future__ import annotations

import asyncio
import datetime as dt
import sys
import time
from typing import Literal

from pydantic import Field

from . import winapi
from .base import Args, Confirmation, NoArgs, RiskLevel, Tool, ToolContext, ToolResult


def _gb(n: float) -> float:
    return round(n / (1024 ** 3), 1)


def snapshot() -> dict:
    """Telemetria leve (também usada pelo painel da UI)."""
    import psutil

    vm = psutil.virtual_memory()
    data = {"cpu": psutil.cpu_percent(interval=None), "ram_percent": vm.percent, "ram_used_gb": _gb(vm.used),
            "ram_total_gb": _gb(vm.total), "uptime_h": round((time.time() - psutil.boot_time()) / 3600, 1)}
    try:
        b = psutil.sensors_battery()
        if b:
            data["battery"] = {"percent": round(b.percent), "plugged": bool(b.power_plugged)}
    except (AttributeError, NotImplementedError):
        pass
    return data


def disks() -> list[dict]:
    import psutil

    out = []
    for part in psutil.disk_partitions(all=False):
        if "cdrom" in part.opts or not part.fstype:
            continue
        try:
            u = psutil.disk_usage(part.mountpoint)
        except (PermissionError, OSError):
            continue
        out.append({"mount": part.mountpoint, "total_gb": _gb(u.total), "free_gb": _gb(u.free),
                    "used_percent": u.percent})
    return out


class SystemInfo(Tool):
    name = "system_info"
    description = "Mostra CPU, memória RAM, bateria, tempo ligado e espaço em todos os discos."
    Args = NoArgs

    async def run(self, args: NoArgs, ctx: ToolContext) -> ToolResult:
        snap = await asyncio.to_thread(snapshot)
        dsk = await asyncio.to_thread(disks)
        snap["disks"] = dsk
        msg = f"CPU em {snap['cpu']:.0f}%, memória em {snap['ram_percent']:.0f}% de {snap['ram_total_gb']} GB."
        return ToolResult(True, msg, snap, display={"kind": "system", **snap})


class DiskArgs(Args):
    drive: str = Field("C", max_length=200, description="Letra da unidade (ex.: 'C') ou ponto de montagem")


class DiskUsage(Tool):
    name = "disk_usage"
    description = "Informa o espaço livre e total de uma unidade de disco (ex.: C)."
    Args = DiskArgs

    async def run(self, args: DiskArgs, ctx: ToolContext) -> ToolResult:
        import psutil

        d = args.drive.strip().rstrip(":\\/")
        if sys.platform == "win32":
            mount = f"{d.upper()}:\\" if len(d) == 1 else args.drive
        else:
            mount = "/" if len(d) <= 1 else args.drive
        try:
            u = await asyncio.to_thread(psutil.disk_usage, mount)
        except (FileNotFoundError, OSError):
            return ToolResult(False, f"Unidade {args.drive} não encontrada.")
        data = {"mount": mount, "total_gb": _gb(u.total), "free_gb": _gb(u.free), "used_percent": u.percent}
        return ToolResult(True, f"A unidade {mount} tem {data['free_gb']} GB livres de {data['total_gb']} GB "
                                f"({u.percent:.0f}% usado).", data, display={"kind": "disk", **data})


class ProcArgs(Args):
    filter: str = Field("", max_length=60)
    sort: Literal["memory", "cpu", "name"] = "memory"


class ListProcesses(Tool):
    name = "list_processes"
    description = "Lista processos em execução (os que mais usam memória/CPU, ou filtrados por nome)."
    Args = ProcArgs

    async def run(self, args: ProcArgs, ctx: ToolContext) -> ToolResult:
        import psutil

        def collect():
            items = []
            for p in psutil.process_iter(["pid", "name", "memory_info", "cpu_percent"]):
                name = p.info.get("name") or ""
                if args.filter and args.filter.lower() not in name.lower():
                    continue
                mem = p.info.get("memory_info")
                items.append({"pid": p.info["pid"], "name": name, "mem_mb": round((mem.rss if mem else 0) / 2**20),
                              "cpu": p.info.get("cpu_percent") or 0.0})
            key = {"memory": lambda x: -x["mem_mb"], "cpu": lambda x: -x["cpu"], "name": lambda x: x["name"].lower()}
            return sorted(items, key=key[args.sort])[:15]

        items = await asyncio.to_thread(collect)
        return ToolResult(True, f"{len(items)} processo(s).", {"processes": items})


class DateTime(Tool):
    name = "get_datetime"
    description = "Data, hora e dia da semana atuais (horário local do computador)."
    Args = NoArgs

    async def run(self, args: NoArgs, ctx: ToolContext) -> ToolResult:
        now = dt.datetime.now().astimezone()
        dias = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]
        return ToolResult(True, f"{dias[now.weekday()]}, {now:%d/%m/%Y %H:%M}", {"iso": now.isoformat()})


class MediaArgs(Args):
    action: Literal["play_pause", "next", "previous", "stop", "volume_up", "volume_down", "mute"]
    steps: int = Field(1, ge=1, le=25, description="Repetições (para volume: cada passo ≈ 2%)")


class MediaControl(Tool):
    name = "media_control"
    description = "Controla a reprodução de mídia do sistema (tocar/pausar, próxima, anterior) e o volume."
    Args = MediaArgs
    risk = RiskLevel.LOW
    platforms = ("win32",)

    async def run(self, args: MediaArgs, ctx: ToolContext) -> ToolResult:
        await asyncio.to_thread(winapi.press_vk, winapi.VK[args.action], args.steps)
        labels = {"play_pause": "Alternei tocar/pausar.", "next": "Próxima faixa.", "previous": "Faixa anterior.",
                  "stop": "Parei a reprodução.", "volume_up": "Aumentei o volume.", "volume_down": "Diminuí o volume.",
                  "mute": "Alternei o mudo."}
        return ToolResult(True, labels[args.action])


class ScreenshotArgs(Args):
    mode: Literal["full", "snip"] = Field("full", description="full = tela inteira salva em Imagens\\Capturas de Tela; "
                                                              "snip = abre a ferramenta de recorte do Windows")


class Screenshot(Tool):
    name = "screenshot"
    description = ("Captura de tela pelo próprio Windows: tela inteira (salva em Imagens > Capturas de Tela) ou "
                   "recorte de uma área (Win+Shift+S).")
    Args = ScreenshotArgs
    risk = RiskLevel.LOW
    platforms = ("win32",)

    async def run(self, args: ScreenshotArgs, ctx: ToolContext) -> ToolResult:
        await ctx.bus.publish("window.mode", {"mode": "hide"})   # não aparecer na captura
        await asyncio.sleep(0.6)
        if args.mode == "snip":
            await asyncio.to_thread(winapi.hotkey, 0x5B, 0x10, 0x53)    # Win+Shift+S
            return ToolResult(True, "Ferramenta de recorte aberta. Selecione a área.")
        await asyncio.to_thread(winapi.hotkey, 0x5B, 0x2C)              # Win+PrtSc
        await asyncio.sleep(0.8)
        await ctx.bus.publish("window.mode", {"mode": "show"})
        return ToolResult(True, "Captura salva em Imagens, Capturas de Tela.")


class ClipArgs(Args):
    action: Literal["read", "copy"] = Field(..., description="read = ler o texto copiado; copy = copiar um texto")
    text: str = Field("", max_length=20000, description="Texto a copiar (action=copy)")


def _clip(action: str, text: str = "") -> str:
    import win32clipboard as cb  # pywin32

    cb.OpenClipboard()
    try:
        if action == "copy":
            cb.EmptyClipboard()
            cb.SetClipboardText(text, cb.CF_UNICODETEXT)
            return text
        return cb.GetClipboardData(cb.CF_UNICODETEXT) if cb.IsClipboardFormatAvailable(cb.CF_UNICODETEXT) else ""
    finally:
        cb.CloseClipboard()


class Clipboard(Tool):
    name = "clipboard"
    description = ("Área de transferência: 'read' lê o texto que o usuário copiou (para resumir, traduzir, "
                   "corrigir); 'copy' copia um texto pronto (ex.: resposta, e-mail, código) para ele colar.")
    Args = ClipArgs
    risk = RiskLevel.LOW
    platforms = ("win32",)

    async def run(self, args: ClipArgs, ctx: ToolContext) -> ToolResult:
        try:
            got = await asyncio.to_thread(_clip, args.action, args.text)
        except Exception as e:  # noqa: BLE001 — área de transferência ocupada por outro programa
            return ToolResult(False, f"Área de transferência indisponível: {e}")
        if args.action == "copy":
            return ToolResult(True, f"Copiado ({len(got)} caracteres). É só colar com Ctrl+V.")
        if not got:
            return ToolResult(False, "Não há texto na área de transferência.")
        return ToolResult(True, f"Texto copiado pelo usuário ({len(got)} caracteres).", {"text": got[:8000]},
                          untrusted=True)


class VolumeArgs(Args):
    level: int = Field(..., ge=0, le=100)


class SetVolume(Tool):
    name = "set_volume"
    description = "Define o volume geral do sistema em porcentagem (0–100)."
    Args = VolumeArgs
    risk = RiskLevel.LOW
    platforms = ("win32",)

    async def run(self, args: VolumeArgs, ctx: ToolContext) -> ToolResult:
        def apply() -> bool:
            try:
                from pycaw.pycaw import AudioUtilities  # type: ignore

                dev = AudioUtilities.GetSpeakers()
                vol = dev.EndpointVolume
                vol.SetMasterVolumeLevelScalar(args.level / 100.0, None)
                return True
            except Exception:  # noqa: BLE001 — pycaw ausente/versão diferente: fallback por teclas
                winapi.press_vk(winapi.VK["volume_down"], 50)
                winapi.press_vk(winapi.VK["volume_up"], round(args.level / 2))
                return False

        exact = await asyncio.to_thread(apply)
        return ToolResult(True, f"Volume em {args.level}%." + ("" if exact else " (aproximado)"))


class AutostartArgs(Args):
    enabled: bool


class SetAutostart(Tool):
    name = "set_autostart"
    description = "Ativa ou desativa a inicialização automática do assistente junto com o Windows."
    Args = AutostartArgs
    risk = RiskLevel.MEDIUM
    platforms = ("win32",)

    def confirmation(self, args: AutostartArgs, ctx: ToolContext) -> Confirmation:
        return Confirmation("Inicialização com o Windows", "Ativar" if args.enabled else "Desativar",
                            [{"label": "Registro", "value": r"HKCU\...\CurrentVersion\Run"}],
                            "Altera apenas a sua conta de usuário; pode ser desfeito a qualquer momento.")

    async def run(self, args: AutostartArgs, ctx: ToolContext) -> ToolResult:
        exe = sys.executable.replace("python.exe", "pythonw.exe")
        launcher = ctx.settings.root / "run_sexta.pyw"
        cmd = f'"{exe}" "{launcher}" --standby' if args.enabled else None
        await asyncio.to_thread(winapi.set_autostart, "SextaFeira", cmd)
        return ToolResult(True, "Inicialização automática " + ("ativada." if args.enabled else "desativada."))


TOOLS = [Clipboard(), SystemInfo(), DiskUsage(), ListProcesses(), DateTime(), MediaControl(), SetVolume(), SetAutostart(), Screenshot()]
