"""Servidor local (127.0.0.1): arquivos da interface + WebSocket com token por execução."""
from __future__ import annotations

import asyncio
import json
import logging
import secrets
from pathlib import Path
from typing import Any, Awaitable, Callable

from aiohttp import WSMsgType, web

from ..core.events import EventBus

log = logging.getLogger(__name__)

# Tópicos internos que não vão para a UI.
PRIVATE_TOPICS = {"ui."}
UIHandler = Callable[[str, dict[str, Any], web.WebSocketResponse], Awaitable[None]]


class UIServer:
    def __init__(self, bus: EventBus, frontend_dir: Path, host: str = "127.0.0.1", port: int = 0) -> None:
        self.bus = bus
        self.frontend = frontend_dir
        self.host = host
        self.port = port
        self.token = secrets.token_urlsafe(24)
        self.control_token = secrets.token_urlsafe(24)   # para uma 2ª execução pedir "mostre o painel" (instância única)
        self.control: Callable[[str], Awaitable[None]] | None = None
        self.clients: set[web.WebSocketResponse] = set()
        self.handler: UIHandler | None = None
        self.on_connect: Callable[[web.WebSocketResponse], Awaitable[None]] | None = None
        self._runner: web.AppRunner | None = None
        bus.subscribe("*", self._forward)

    @property
    def url(self) -> str:
        return f"http://{self.host}:{self.port}/?token={self.token}"

    async def _forward(self, topic: str, data: dict[str, Any]) -> None:
        if topic.startswith("ui.") and topic != "ui.layout":
            return
        if not self.clients:
            return
        msg = json.dumps({"type": topic, "data": data}, ensure_ascii=False, default=str)
        dead = []
        for ws in list(self.clients):
            try:
                await ws.send_str(msg)
            except (ConnectionError, RuntimeError):
                dead.append(ws)
        for ws in dead:
            self.clients.discard(ws)

    async def send(self, ws: web.WebSocketResponse, topic: str, data: dict[str, Any]) -> None:
        await ws.send_str(json.dumps({"type": topic, "data": data}, ensure_ascii=False, default=str))

    async def _ws(self, request: web.Request) -> web.WebSocketResponse:
        origin = request.headers.get("Origin", "")
        if origin and not origin.startswith((f"http://{self.host}:{self.port}", f"http://localhost:{self.port}")):
            raise web.HTTPForbidden(text="origem não permitida")
        ws = web.WebSocketResponse(heartbeat=20, max_msg_size=4 * 1024 * 1024)
        await ws.prepare(request)
        authed = False
        try:
            async for msg in ws:
                if msg.type != WSMsgType.TEXT:
                    continue
                try:
                    payload = json.loads(msg.data)
                except json.JSONDecodeError:
                    continue
                topic, data = str(payload.get("type", "")), payload.get("data") or {}
                if not authed:
                    if topic == "ui.hello" and secrets.compare_digest(str(data.get("token", "")), self.token):
                        authed = True
                        self.clients.add(ws)
                        if self.on_connect:
                            await self.on_connect(ws)
                        continue
                    await ws.close(code=4401, message=b"unauthorized")
                    break
                if self.handler and topic.startswith("ui."):
                    asyncio.get_running_loop().create_task(self._safe(topic, data, ws))
        finally:
            self.clients.discard(ws)
        return ws

    async def _safe(self, topic: str, data: dict, ws: web.WebSocketResponse) -> None:
        try:
            await self.handler(topic, data, ws)  # type: ignore[misc]
        except Exception:  # noqa: BLE001
            log.exception("Erro tratando %s", topic)

    async def _index(self, request: web.Request) -> web.FileResponse:
        return web.FileResponse(self.frontend / "index.html", headers={"Cache-Control": "no-store"})

    async def _health(self, request: web.Request) -> web.Response:
        return web.json_response({"ok": True})

    async def _control(self, request: web.Request) -> web.Response:
        """Ações fixas (show/activate) para a instância única. Só aceita o token de controle desta execução."""
        if request.remote not in ("127.0.0.1", "::1"):
            raise web.HTTPForbidden()
        if not secrets.compare_digest(request.headers.get("X-Sexta-Control", ""), self.control_token):
            raise web.HTTPForbidden(text="token inválido")
        try:
            action = str((await request.json()).get("action", ""))
        except (ValueError, AttributeError):
            raise web.HTTPBadRequest() from None
        if action not in ("show", "activate", "ping", "quit"):
            raise web.HTTPBadRequest(text="ação desconhecida")
        if self.control and action != "ping":
            await self.control(action)
        return web.json_response({"ok": True})

    @web.middleware
    async def _security_headers(self, request: web.Request, handler):
        resp = await handler(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        resp.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' https: http: data: blob:; media-src 'self' data: blob:; "
            "connect-src 'self' ws://127.0.0.1:* ws://localhost:*; style-src 'self' 'unsafe-inline'; "
            "font-src 'self' data:; script-src 'self'")
        return resp

    async def start(self) -> None:
        app = web.Application(middlewares=[self._security_headers])
        app.router.add_get("/", self._index)
        app.router.add_get("/ws", self._ws)
        app.router.add_get("/api/health", self._health)
        app.router.add_post("/api/control", self._control)
        app.router.add_static("/static/", self.frontend, show_index=False)
        self._runner = web.AppRunner(app, access_log=None)
        await self._runner.setup()
        site = web.TCPSite(self._runner, self.host, self.port)
        await site.start()
        if self.port == 0:
            self.port = site._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
        log.info("Interface em http://%s:%s", self.host, self.port)

    async def stop(self) -> None:
        for ws in list(self.clients):
            await ws.close()
        if self._runner:
            await self._runner.cleanup()
