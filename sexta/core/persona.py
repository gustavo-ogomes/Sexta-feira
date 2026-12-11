"""Identidade e personalidade: saudações conforme horário e contexto, frases de sistema."""
from __future__ import annotations

import datetime as dt
import random

from ..config import AssistantCfg


def period(now: dt.datetime) -> str:
    h = now.hour
    if h < 5:
        return "madrugada"
    if h < 12:
        return "manha"
    if h < 18:
        return "tarde"
    return "noite"


class Persona:
    def __init__(self, cfg: AssistantCfg, rng: random.Random | None = None) -> None:
        self.cfg = cfg
        self.rng = rng or random.Random()

    @property
    def title(self) -> str:
        return self.cfg.user_title

    def greeting(self, now: dt.datetime, hours_since_last: float | None, news_ready: bool) -> tuple[str, bool]:
        """Retorna (frase, pergunta_sobre_noticias)."""
        t = self.title
        p = period(now)
        long_absence = hours_since_last is None or hours_since_last >= 5
        if p == "madrugada":
            base = self.rng.choice([f"Estou aqui, {t}. Trabalhando até tarde de novo?",
                                    f"Estou aqui, {t}. A madrugada é silenciosa — bom momento para produzir."])
            return base + " Em que posso ajudar?", False
        if p == "manha" and long_absence:
            return (f"Bom dia, {t}. Estou aqui. Enquanto o senhor dormia, o mundo não parou. "
                    f"Quer que eu apresente as principais notícias da noite?"
                    if t == "senhor" else
                    f"Bom dia, {t}. Estou aqui. Enquanto você dormia, o mundo não parou. "
                    f"Quer que eu apresente as principais notícias da noite?"), True
        saud = {"manha": "Bom dia", "tarde": "Boa tarde", "noite": "Boa noite"}[p]
        if long_absence and news_ready:
            return f"{saud}, {t}. Estou aqui. Separei as notícias das últimas horas — quer vê-las?", True
        if hours_since_last is not None and hours_since_last < 0.5:
            return self.rng.choice([f"Sim, {t}?", f"Pois não, {t}.", "Estou ouvindo."]), False
        return self.rng.choice([f"{saud}, {t}. Como posso ajudar?", f"Estou aqui, {t}. Como posso ajudá-lo?"]), False

    def common_phrases(self, now: dt.datetime) -> list[str]:
        """Frases que a Sexta mais fala (pré-carregadas no cache de voz para sair sem atraso)."""
        t, p = self.title, period(now)
        out = [f"Sim, {t}?", "Pois não?", "Estou ouvindo.", f"Às ordens, {t}.", f"Pois não, {t}.",
               f"Tudo bem, {t}. Estou à disposição."]
        if p != "madrugada":
            saud = {"manha": "Bom dia", "tarde": "Boa tarde", "noite": "Boa noite"}[p]
            out += [f"{saud}, {t}. Como posso ajudar?", f"Estou aqui, {t}. Como posso ajudá-lo?",
                    f"{saud}, {t}. Estou aqui. Separei as notícias das últimas horas — quer vê-las?"]
        return out

    def wake_ack(self) -> str:
        return self.rng.choice([f"Sim, {self.title}?", "Pois não?", "Estou ouvindo.", f"Às ordens, {self.title}."])

    def boot_line(self) -> str:
        return f"{self.cfg.name} online."

    def learned(self, names: list[str], now: dt.datetime) -> str:
        """Saudação de quando ela aprendeu algo sozinha desde a última conversa."""
        t = self.title
        p = period(now)
        saud = {"manha": "Bom dia", "tarde": "Boa tarde", "noite": "Boa noite", "madrugada": "Olá"}.get(p, "Olá")
        if len(names) == 1:
            what = f"aprendi uma habilidade nova: {names[0]}"
        else:
            what = f"aprendi {len(names)} habilidades novas: " + ", ".join(names[:-1]) + f" e {names[-1]}"
        away = "dormia" if p == "manha" else "esteve fora"
        voce = "o senhor" if t == "senhor" else ("a senhora" if t == "senhora" else "você")
        return (f"{saud}, {t}. Tenho novidades. Enquanto {voce} {away}, estudei e {what}. "
                f"Já está no meu cérebro. Veja como ficou o meu mapa neural.")

    ORDINALS = ("Primeiro", "Em seguida", "Também", "Outra notícia", "Mais uma", "Ainda", "Além disso", "Por fim")

    def news_line(self, item, idx: int, total: int) -> str:
        """Narração de uma notícia: título, essência do resumo, fonte e quando foi publicada."""
        import re as _re
        lead = "Por fim" if idx == total - 1 and total > 1 else self.ORDINALS[min(idx, len(self.ORDINALS) - 2)]
        cat = (item.public().get("category_label") or "").lower()
        title = item.title.rstrip(" .")
        summary = _re.split(r"(?<=[.!?])\s+", (item.summary or "").strip())[0] if item.summary else ""
        if summary and (len(summary) < 25 or summary.lower().startswith(title.lower()[:40])):
            summary = ""
        summary = summary[:220].rsplit(" ", 1)[0] + "…" if len(summary) > 220 else summary
        when = ""
        if item.age_hours is not None:
            h = item.age_hours
            when = (" há poucos minutos" if h < 1 else f" há {round(h)} hora{'s' if round(h) != 1 else ''}" if h < 24
                    else f" há {round(h / 24)} dia{'s' if round(h / 24) != 1 else ''}")
        also = item.extra.get("also") or []
        src = f"Publicado por {item.source}{when}" + (f", e confirmado por mais {len(also)} fonte{'s' if len(also) > 1 else ''}" if also else "")
        parts = [f"{lead}, em {cat}: {title}." if cat else f"{lead}: {title}."]
        if summary:
            parts.append(summary if summary.endswith((".", "!", "?", "…")) else summary + ".")
        parts.append(src + ".")
        return " ".join(parts)

    def news_close(self) -> str:
        t = self.title
        return self.rng.choice([f"Essas são as principais, {t}. Quer que eu aprofunde alguma?",
                                f"É isso por enquanto, {t}. Posso abrir qualquer uma delas.",
                                f"Esse é o panorama, {t}. Quer detalhes de alguma notícia?"])
