"""Spotify.

Níveis (honestos):
1. API Web + OAuth PKCE + conta Premium → busca a faixa e TOCA no dispositivo ativo (ou abre o app e tenta de novo).
2. Sem API configurada / sem Premium → abre o app do Spotify na busca (`spotify:search:...`); o usuário escolhe.

A API de reprodução exige Premium (docs oficiais) e, desde 2026, apps em Development Mode exigem que o dono do
app seja Premium. Nada aqui compra, assina ou gera custos.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import logging
import secrets
import time
from pathlib import Path
from urllib.parse import quote, urlencode

import aiohttp
from aiohttp import web
from pydantic import Field

from ..config import Settings
from . import winapi
from .base import Args, RiskLevel, Tool, ToolContext, ToolResult
from ..net import web_session

log = logging.getLogger(__name__)

AUTH_URL = "https://accounts.spotify.com/authorize"
TOKEN_URL = "https://accounts.spotify.com/api/token"
API = "https://api.spotify.com/v1"
SCOPES = "user-read-playback-state user-modify-playback-state user-read-currently-playing"


class SpotifyError(RuntimeError):
    pass


class SpotifyClient:
    def __init__(self, settings: Settings) -> None:
        self.client_id = settings.spotify.client_id.strip()
        self.port = settings.spotify.redirect_port
        self.token_path: Path = settings.path("data/spotify_token.json")
        self._token: dict | None = None

    @property
    def redirect_uri(self) -> str:
        return f"http://127.0.0.1:{self.port}/callback"

    @property
    def configured(self) -> bool:
        return bool(self.client_id)

    def _load(self) -> dict | None:
        if self._token is None and self.token_path.exists():
            try:
                self._token = json.loads(self.token_path.read_text("utf-8"))
            except (OSError, json.JSONDecodeError):
                self._token = None
        return self._token

    def _save(self, tok: dict) -> None:
        tok["expires_at"] = time.time() + int(tok.get("expires_in", 3600)) - 60
        old = self._load() or {}
        if "refresh_token" not in tok and "refresh_token" in old:
            tok["refresh_token"] = old["refresh_token"]
        self._token = tok
        self.token_path.parent.mkdir(parents=True, exist_ok=True)
        self.token_path.write_text(json.dumps(tok), "utf-8")

    @property
    def authorized(self) -> bool:
        return bool(self.configured and (self._load() or {}).get("refresh_token"))

    async def authorize(self, timeout: float = 180) -> None:
        """Fluxo PKCE: abre o navegador e aguarda o retorno em 127.0.0.1:<porta>/callback."""
        if not self.configured:
            raise SpotifyError("Configure spotify.client_id em config/user.toml (veja docs/SPOTIFY.md).")
        verifier = secrets.token_urlsafe(64)[:96]
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        state = secrets.token_urlsafe(16)
        got: asyncio.Future = asyncio.get_running_loop().create_future()

        async def callback(request: web.Request) -> web.Response:
            if request.query.get("state") != state:
                return web.Response(text="Estado inválido.", status=400)
            if not got.done():
                got.set_result(request.query.get("code") or "")
            return web.Response(text="Spotify conectado ao assistente. Pode fechar esta aba.",
                                content_type="text/plain", charset="utf-8")

        app = web.Application()
        app.router.add_get("/callback", callback)
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, "127.0.0.1", self.port)
        await site.start()
        try:
            url = AUTH_URL + "?" + urlencode({"client_id": self.client_id, "response_type": "code",
                                              "redirect_uri": self.redirect_uri, "scope": SCOPES, "state": state,
                                              "code_challenge_method": "S256", "code_challenge": challenge})
            await asyncio.to_thread(winapi.open_target, url)
            code = await asyncio.wait_for(got, timeout)
        finally:
            await runner.cleanup()
        if not code:
            raise SpotifyError("Autorização recusada.")
        async with web_session() as s:
            async with s.post(TOKEN_URL, data={"grant_type": "authorization_code", "code": code,
                                               "redirect_uri": self.redirect_uri, "client_id": self.client_id,
                                               "code_verifier": verifier}) as r:
                if r.status != 200:
                    raise SpotifyError(f"Falha ao obter token ({r.status}).")
                self._save(await r.json())

    async def _access_token(self, s: aiohttp.ClientSession) -> str:
        tok = self._load()
        if not tok or not tok.get("refresh_token"):
            raise SpotifyError("Spotify não autorizado.")
        if time.time() < tok.get("expires_at", 0):
            return tok["access_token"]
        async with s.post(TOKEN_URL, data={"grant_type": "refresh_token", "refresh_token": tok["refresh_token"],
                                           "client_id": self.client_id}) as r:
            if r.status != 200:
                raise SpotifyError(f"Não consegui renovar o token ({r.status}). Conecte o Spotify novamente.")
            self._save(await r.json())
        return self._token["access_token"]  # type: ignore[index]

    async def _req(self, s: aiohttp.ClientSession, method: str, path: str, **kw) -> tuple[int, dict | None]:
        headers = {"Authorization": f"Bearer {await self._access_token(s)}"}
        async with s.request(method, API + path, headers=headers, **kw) as r:
            body = None
            if r.content_type == "application/json":
                body = await r.json()
            return r.status, body

    async def search_track(self, s: aiohttp.ClientSession, query: str) -> dict | None:
        st, body = await self._req(s, "GET", "/search", params={"q": query, "type": "track", "limit": "1",
                                                                 "market": "from_token"})
        if st != 200 or not body:
            raise SpotifyError(f"Busca falhou ({st}).")
        items = body.get("tracks", {}).get("items", [])
        if not items:
            return None
        t = items[0]
        return {"uri": t["uri"], "name": t["name"], "artists": ", ".join(a["name"] for a in t["artists"]),
                "album": t["album"]["name"], "image": (t["album"].get("images") or [{}])[0].get("url")}

    async def play_uri(self, s: aiohttp.ClientSession, uri: str) -> None:
        st, body = await self._req(s, "PUT", "/me/player/play", json={"uris": [uri]})
        if st in (200, 202, 204):
            return
        if st == 404:  # nenhum dispositivo ativo: abre o app e tenta novamente
            await asyncio.to_thread(winapi.open_target, "spotify:")
            for _ in range(8):
                await asyncio.sleep(1.5)
                st2, devs = await self._req(s, "GET", "/me/player/devices")
                devices = (devs or {}).get("devices", [])
                if devices:
                    dev = next((d for d in devices if d.get("type") == "Computer"), devices[0])
                    st, body = await self._req(s, "PUT", f"/me/player/play?device_id={dev['id']}",
                                               json={"uris": [uri]})
                    if st in (200, 202, 204):
                        return
                    break
        if st == 403:
            raise SpotifyError("O Spotify recusou a reprodução (a API exige conta Premium).")
        raise SpotifyError(f"Não consegui tocar ({st}): {(body or {}).get('error', {}).get('message', '')}")


class PlayArgs(Args):
    query: str = Field(..., min_length=1, max_length=200, description="Música/artista, ex.: 'Highway to Hell AC/DC'")


class PlayMusic(Tool):
    name = "play_music"
    description = ("Toca uma música no Spotify. Com a API configurada (Premium), toca direto; sem ela, abre a busca "
                   "no aplicativo do Spotify.")
    Args = PlayArgs
    risk = RiskLevel.LOW

    async def run(self, args: PlayArgs, ctx: ToolContext) -> ToolResult:
        client: SpotifyClient = ctx.services["spotify"]
        if client.authorized:
            try:
                async with web_session() as s:
                    track = await client.search_track(s, args.query)
                    if not track:
                        return ToolResult(False, f"Não encontrei '{args.query}' no Spotify.")
                    await client.play_uri(s, track["uri"])
                return ToolResult(True, f"Tocando {track['name']}, de {track['artists']}.", track,
                                  display={"kind": "music", **track})
            except (SpotifyError, aiohttp.ClientError) as e:
                log.warning("Spotify API: %s — usando busca no app", e)
                fallback_note = f" ({e})"
        else:
            fallback_note = ""
        await asyncio.to_thread(winapi.open_target, f"spotify:search:{quote(args.query)}")
        return ToolResult(True, f"Abri o Spotify na busca por '{args.query}'. Sem a API autorizada não consigo "
                                f"iniciar a faixa sozinho{fallback_note}.", {"mode": "search"})


class SpotifyConnect(Tool):
    name = "spotify_connect"
    description = "Conecta a conta do Spotify ao assistente (abre a página de autorização no navegador)."
    risk = RiskLevel.LOW

    async def run(self, args, ctx: ToolContext) -> ToolResult:
        client: SpotifyClient = ctx.services["spotify"]
        try:
            await client.authorize()
        except (SpotifyError, asyncio.TimeoutError) as e:
            return ToolResult(False, f"Conexão com o Spotify não concluída: {e or 'tempo esgotado'}")
        return ToolResult(True, "Spotify conectado.")


TOOLS = [PlayMusic(), SpotifyConnect()]
