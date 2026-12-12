"""Ferramentas disponíveis ao cérebro. Para adicionar uma integração, crie um módulo com TOOLS e inclua aqui."""
from __future__ import annotations

from .base import Tool


def all_tools() -> list[Tool]:
    from . import apps, brain_tools, files, finance, memory_tools, productivity, research, spotify, system, web

    out: list[Tool] = []
    for mod in (system, apps, files, web, research, finance, spotify, memory_tools, productivity, brain_tools):
        out.extend(mod.TOOLS)
    return out
