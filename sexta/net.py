"""Sessões HTTP para a internet.

`trust_env=True` faz o aiohttp respeitar o proxy do sistema (HTTPS_PROXY/NO_PROXY e, no Windows, o proxy
configurado nas opções da Internet), o que é comum em redes corporativas e universitárias. Os certificados vêm
do repositório do sistema (no Windows, o do próprio Windows), então antivírus com inspeção HTTPS também funcionam.
Serviços locais (Ollama em 127.0.0.1) NÃO usam esta função: não devem passar por proxy.
"""
from __future__ import annotations

import aiohttp

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) SextaFeira/0.1 (assistente pessoal; leitor RSS)"


def web_session(**kw) -> aiohttp.ClientSession:
    headers = {"User-Agent": UA, "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.6", **(kw.pop("headers", None) or {})}
    return aiohttp.ClientSession(trust_env=True, headers=headers, **kw)
