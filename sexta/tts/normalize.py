"""Normalização de texto pt-BR antes da síntese (para motores baseados em espeak, como Kokoro e Piper).

O espeak já lê números simples; aqui corrigimos o que ele lê mal: horários, dinheiro, temperatura, unidades,
abreviações de tratamento e algumas siglas comuns no contexto de um assistente.
"""
from __future__ import annotations

import re

_UNITS = ["zero", "um", "dois", "três", "quatro", "cinco", "seis", "sete", "oito", "nove", "dez", "onze", "doze",
          "treze", "quatorze", "quinze", "dezesseis", "dezessete", "dezoito", "dezenove"]
_TENS = ["", "", "vinte", "trinta", "quarenta", "cinquenta", "sessenta", "setenta", "oitenta", "noventa"]
_HUNDREDS = ["", "cento", "duzentos", "trezentos", "quatrocentos", "quinhentos", "seiscentos", "setecentos",
             "oitocentos", "novecentos"]


def number_words(n: int) -> str:
    """Inteiro por extenso (até centenas de bilhões)."""
    if n < 0:
        return "menos " + number_words(-n)
    if n < 20:
        return _UNITS[n]
    if n < 100:
        t, u = divmod(n, 10)
        return _TENS[t] + ("" if u == 0 else " e " + _UNITS[u])
    if n == 100:
        return "cem"
    if n < 1000:
        c, r = divmod(n, 100)
        return _HUNDREDS[c] + ("" if r == 0 else " e " + number_words(r))
    for value, sing, plur in ((10**9, "um bilhão", "bilhões"), (10**6, "um milhão", "milhões"), (1000, "mil", "mil")):
        if n >= value:
            q, r = divmod(n, value)
            head = sing if q == 1 else f"{number_words(q)} {plur}"
            if r == 0:
                return head
            sep = " e " if r < 100 or (r < 1000 and r % 100 == 0) else " "
            return head + sep + number_words(r)
    return str(n)


def _money(m: re.Match) -> str:
    reais = int(m.group(1).replace(".", ""))
    cents = int((m.group(2) or "0").ljust(2, "0")[:2])
    parts = []
    if reais or not cents:
        parts.append(f"{number_words(reais)} {'real' if reais == 1 else 'reais'}")
    if cents:
        parts.append(f"{number_words(cents)} {'centavo' if cents == 1 else 'centavos'}")
    return " e ".join(parts)


def _time(m: re.Match) -> str:
    h, mi = int(m.group(1)), int(m.group(2))
    if h > 23 or mi > 59:
        return m.group(0)
    hs = "uma" if h == 1 else "duas" if h == 2 else number_words(h)
    if mi == 0:
        return f"{hs} {'hora' if h == 1 else 'horas'}"
    return f"{hs} e {number_words(mi)}"


_ABBR = {r"\bSr\.": "senhor", r"\bSra\.": "senhora", r"\bDr\.": "doutor", r"\bDra\.": "doutora",
         r"\bProf\.": "professor", r"\bsr\.": "senhor", r"\bsra\.": "senhora", r"\bnº": "número", r"\betc\.": "etcétera"}
_UNIT_WORDS = {"TB": "terabytes", "GB": "gigabytes", "MB": "megabytes", "KB": "quilobytes", "km/h": "quilômetros por hora",
               "km": "quilômetros", "kg": "quilos", "ms": "milissegundos", "GHz": "gigahertz", "MHz": "megahertz"}
_ACRONYMS = {"RAM": "ram", "SSD": "esse esse dê", "HD": "agá dê", "Wi-Fi": "uai-fai", "WiFi": "uai-fai",
             "OK": "ok", "PDF": "pê dê efe", "URL": "u erre éle", "IA": "i a"}


_MONTHS = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
           "novembro", "dezembro"]


def _date(m: re.Match) -> str:
    d, mo, y = int(m.group(1)), int(m.group(2)), m.group(3)
    if not (1 <= d <= 31 and 1 <= mo <= 12):
        return m.group(0)
    out = f"{'primeiro' if d == 1 else d} de {_MONTHS[mo - 1]}"
    if y:
        out += f" de {int(y) + (2000 if len(y) == 2 else 0)}"
    return out


def _foreign_money(m: re.Match) -> str:
    cur = {"US$": ("dólar", "dólares"), "€": ("euro", "euros"), "£": ("libra", "libras")}[m.group(1)]
    num, scale = m.group(2), m.group(3)
    if scale:
        return f"{num} {_SCALE[scale.lower()]} de {cur[1]}"
    return f"{num} {cur[0] if num == '1' else cur[1]}"


_DM = re.compile(r"(\d+)/(\d+)()")
_SCALE = {"mi": "milhões", "bi": "bilhões", "tri": "trilhões"}


def normalize_pt(text: str) -> str:
    t = text
    t = re.sub(r"https?://(?:www\.)?([\w.-]+)\S*", lambda m: m.group(1).replace(".", " ponto "), t)
    t = re.sub(r"(US\$|€|£)\s?(\d+(?:,\d+)?)(?:\s?(mi|bi|tri)\b)?", _foreign_money, t)
    t = re.sub(r"R\$\s?(\d+(?:,\d+)?)\s?(mi|bi|tri)\b", lambda m: f"{m.group(1)} {_SCALE[m.group(2)]} de reais", t)
    t = re.sub(r"\b(\d+(?:,\d+)?)\s?(mi|bi|tri)\b", lambda m: f"{m.group(1)} {_SCALE[m.group(2)]}", t)
    t = re.sub(r"\b(\d{1,2})/(\d{1,2})/(\d{4}|\d{2})\b", _date, t)
    t = re.sub(r"(?i)\b(dia|em|até|desde|de) (\d{1,2})/(\d{1,2})\b",
               lambda m: m.group(1) + " " + _date(_DM.match(m.group(2) + "/" + m.group(3))), t)
    t = re.sub(r"(?<![\w])\+(\d)", r"mais \1", t)
    t = re.sub(r"R\$\s?(\d{1,3}(?:\.\d{3})*|\d+)(?:,(\d{1,2}))?", _money, t)
    t = re.sub(r"\b(\d{1,2})[:h](\d{2})\b", _time, t)
    t = re.sub(r"(-?\d+(?:,\d+)?)\s?°\s?C\b", lambda m: f"{m.group(1)} graus Celsius", t)
    t = re.sub(r"(\d)\s?°", r"\1 graus", t)
    for pat, rep in _ABBR.items():
        t = re.sub(pat, rep, t)
    for u, w in _UNIT_WORDS.items():
        t = re.sub(rf"(\d)\s?{re.escape(u)}\b", rf"\1 {w}", t)
    for a, w in _ACRONYMS.items():
        t = re.sub(rf"\b{re.escape(a)}\b", w, t)
    t = re.sub(r"\b(\d{1,3}(?:\.\d{3})+)\b", lambda m: m.group(1).replace(".", ""), t)   # 1.500 -> 1500
    return t
