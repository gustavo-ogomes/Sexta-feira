"""Roteador de intenções offline (sem LLM).

NÃO é inteligência artificial: reconhece comandos essenciais em português por padrões e chama as mesmas
ferramentas (com as mesmas permissões). Usado quando nenhum LLM está disponível. A UI exibe "modo limitado".
"""
from __future__ import annotations

import json
import re
import unicodedata

from .base import LLMProvider, LLMResponse, Message, ToolCall

CATS = {"internacionais": "internacional", "internacional": "internacional", "mundo": "internacional",
        "nacionais": "nacional", "brasil": "nacional", "tecnologia": "tecnologia", "ia": "ia",
        "inteligencia artificial": "ia", "ciencia": "ciencia", "economia": "economia", "mercado": "mercado",
        "financas": "mercado", "bolsa": "mercado", "investimentos": "mercado", "acoes": "mercado",
        "entretenimento": "entretenimento", "cultura": "entretenimento"}


def _n(t: str) -> str:
    t = unicodedata.normalize("NFKD", t.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s:/.]", " ", t)).strip()


def _orig(text: str, part: str) -> str:
    """Recupera o trecho 'part' (normalizado) com acentos e maiúsculas do texto original."""
    ow = re.sub(r"[^\w\s:/.]", " ", text).split()
    nw = _n(text).split()
    pw = part.split()
    if not pw or len(ow) != len(nw):
        return part
    for i in range(len(nw) - len(pw), -1, -1):
        if nw[i:i + len(pw)] == pw:
            return " ".join(ow[i:i + len(pw)])
    return part


_POLITE = r"^(?:(?:por favor|pfv|ei|ok|sexta feira|sexta|entao|agora|voce pode|pode|consegue|quero que voce)\s+)*"


def route(text: str) -> ToolCall | None:
    t = re.sub(_POLITE, "", _n(text))
    t = re.sub(r"\s+(por favor|pra mim|para mim)$", "", t)
    if m := re.match(r"(?:quanto (?:e|da|sao)|calcule|calcula|calcular)\s+\d", t):
        raw = re.sub(r"^.*?\b(?:quanto (?:é|e|dá|da|são|sao)|calcul(?:e|a|ar))\s*", "", text.strip(), flags=re.I)
        raw = re.sub(r"(?<=\d)\s*x\s*(?=\d)", "*", raw.rstrip("?!. "))
        if re.fullmatch(r"[\d\s.,+\-*/^()%a-zA-Zçã]*", raw) and not re.search(r"[a-zA-Z]{4,}", raw.replace("de", "")):
            return ToolCall("calculate", {"expression": raw})
    if m := re.match(r"(?:noticias|novidades|o que (?:ha|tem) de novo) (?:sobre|do|da|de|dos|das|a|o) (.+)", t):
        q = re.sub(r"^(?:a|o|os|as) ", "", m.group(1))
        return ToolCall("news_search", {"query": _orig(text, q)})

    if m := re.match(r"(?:me )?(?:lembre|lembra|avise|avisa)(?:[- ]me)? (?:em|daqui a) (\d+) (minutos?|min|horas?)\s*(?:de |que |para )?(.*)", t):
        mins = int(m.group(1)) * (60 if m.group(2).startswith("hora") else 1)
        return ToolCall("set_reminder", {"in_minutes": mins, "text": _orig(text, m.group(3)) or "lembrete"})
    if m := re.match(r"(?:me )?(?:lembre|lembra|avise|avisa)(?:[- ]me)? (?:as|às) (\d{1,2})(?:[:h](\d{2}))?\s*(?:de |da |do |que |para )?(.*)", t):
        return ToolCall("set_reminder", {"at": f"{int(m.group(1)):02d}:{m.group(2) or '00'}", "text": _orig(text, m.group(3)) or "lembrete"})
    if m := re.match(r"(?:timer|temporizador|cronometro) (?:de )?(\d+) (minutos?|min|segundos?)", t):
        n = int(m.group(1))
        return ToolCall("set_reminder", {"in_minutes": n if m.group(2).startswith("min") else max(1, n) / 60,
                                         "text": "o temporizador terminou"})
    if re.match(r"(bom dia|boa tarde|boa noite)(,? (sexta|sexta feira))?$", t) or re.search(r"\b(me atualiz[ae]|briefing)\b", t):
        return ToolCall("morning_briefing", {})
    if re.search(r"\b(resumo do dia|como esta (o )?meu dia|o que tenho (para|pra) hoje)\b", t):
        return ToolCall("daily_briefing", {})
    if re.search(r"\b(mapa neural|seu cerebro|teu cerebro|mapa mental|seus neuronios)\b", t):
        return ToolCall("show_brain_map", {})
    if re.search(r"\b(quais|que|liste|lista|listar|mostre|mostra|ver)\b.*\b(habilidades|skills)\b|^(habilidades|skills)$", t):
        return ToolCall("list_skills", {})
    if m := re.match(r"(?:va |vai )?(?:estude|estuda|estudar|aprenda|aprende|aprender)(?: agora)?(?: (?:sobre|a respeito de|como) (.+))?$", t):
        return ToolCall("study_now", {"topic": _orig(text, (m.group(1) or "").strip())})
    if m := re.match(r"(?:procure|procura|busque|busca|pesquise|pesquisa|encontre|ache)\s+(?:nas |em )?(?:minhas notas|no obsidian|no meu obsidian|no cofre|nas notas)\s+(?:sobre |por )?(.+)", t):
        return ToolCall("vault_search", {"query": _orig(text, m.group(1))})
    if re.search(r"\b(meus lembretes|lista de lembretes|quais lembretes)\b", t):
        return ToolCall("list_reminders", {})
    if m := re.search(r"\b(?:previsao do tempo|como esta o tempo|vai chover|temperatura)(?: (?:em|no|na|de|para) (.+))?$", t):
        return ToolCall("weather", {"city": _orig(text, (m.group(1) or "").strip())})
    if re.search(r"\b(que horas|que dia e hoje|data de hoje|hora atual)\b", t):
        return ToolCall("get_datetime", {})
    if m := re.search(r"\b(?:espaco|armazenamento)\b.*?\b(?:disco|unidade|drive)\s*([a-z])?\b", t):
        return ToolCall("disk_usage", {"drive": (m.group(1) or "c").upper()})
    if re.search(r"\b(informacoes do sistema|(status|estado|desempenho) do (sistema|pc|computador)|como (esta|anda|vai) o (sistema|pc|computador|notebook)|uso de (cpu|memoria|disco)|quanto de (memoria|ram|disco))\b", t):
        return ToolCall("system_info", {})
    if re.search(r"\b(o que (ha|tem) de novo|alguma novidade|novidades do radar|radar)\b", t):
        return ToolCall("radar_status", {})
    if re.search(r"\b(como (esta|anda|vai|fechou|abriu) (o mercado|a bolsa|o ibovespa)|panorama do mercado|resumo do mercado|"
                 r"mercado hoje|bolsa hoje|taxa selic|selic|ipca|inflacao)\b", t):
        return ToolCall("market_overview", {})
    if m := re.search(r"\b(cotacao|preco|quanto (?:esta|ta|vale|custa|fechou))\s+(?:atual\s+)?(?:d[oa]s?\s+|de\s+|o\s+|a\s+)?"
                      r"(?:acao\s+(?:d[ao]\s+)?|acoes\s+(?:d[ao]\s+)?)?(.+?)\??$", t):
        from ...finance.market import ALIASES, B3_RE
        syms = [x.strip() for x in re.split(r",|\s+e\s+(?:d[oa]s?\s+)?", m.group(2)) if x.strip()]
        known = all(x in ALIASES or B3_RE.match(x.upper()) for x in syms)
        if syms and (known or (m.group(1) == "cotacao" and all(len(x) <= 6 for x in syms))):
            return ToolCall("market_quote", {"symbols": syms[:8]})
    if re.search(r"\b(conte|conta|apresente|apresenta|leia|le|fale|fala|narre|resuma|resume)\b.*\b(noticias?|manchetes)\b", t):
        cats = sorted({v for k, v in CATS.items() if re.search(rf"\b{k}\b", t)})
        return ToolCall("present_news", {"categories": cats})
    if re.search(r"\bnoticias?|manchetes\b", t):
        cats = sorted({v for k, v in CATS.items() if re.search(rf"\b{k}\b", t)})
        return ToolCall("get_news", {"categories": cats})
    if m := re.match(r"(?:toque|toca|tocar|coloque|coloca|bota|bote|ponha|poe|play)\s+(?:a\s+)?(?:musica\s+)?(.+)", t):
        q = re.sub(r"\s+(no|pelo) spotify$", "", m.group(1)).strip()
        if q in ("musica", "uma musica", "algo"):
            return ToolCall("media_control", {"action": "play_pause"})
        return ToolCall("play_music", {"query": q})
    if re.fullmatch(r"(pausa|pause|pausar|continua|continue|retoma|retome)( a musica)?", t):
        return ToolCall("media_control", {"action": "play_pause"})
    if re.search(r"\bproxima (musica|faixa)\b|^proxima$|^pula( essa)?$", t):
        return ToolCall("media_control", {"action": "next"})
    if re.search(r"\b(musica|faixa) anterior\b|^volta( a musica)?$", t):
        return ToolCall("media_control", {"action": "previous"})
    if m := re.search(r"\bvolume (?:em|para|no|a)\s*(\d{1,3})", t):
        return ToolCall("set_volume", {"level": min(100, int(m.group(1)))})
    if re.search(r"\b(aumenta|aumente|sobe|suba) (o )?volume\b", t):
        return ToolCall("media_control", {"action": "volume_up", "steps": 5})
    if re.search(r"\b(abaixa|abaixe|diminui|diminua|baixa) (o )?volume\b", t):
        return ToolCall("media_control", {"action": "volume_down", "steps": 5})
    if re.search(r"\b(modo compacto|janela pequena)\b", t):
        return ToolCall("ui_mode", {"mode": "compact"})
    if re.search(r"\b(tela cheia)\b", t):
        return ToolCall("ui_mode", {"mode": "full"})
    if re.search(r"^(esconda|esconde|minimiza|minimize|oculta|oculte)( a janela| a interface)?$", t):
        return ToolCall("ui_mode", {"mode": "hide"})
    if re.search(r"\b(tire|tira|faca|faz|capture|captura)\b.*\b(print|captura de tela|screenshot)\b|^(print|captura de tela)$", t):
        return ToolCall("screenshot", {"mode": "snip" if re.search(r"\b(recorte|area|parte|regiao)\b", t) else "full"})
    if re.search(r"\b(mostre|mostra|mostrar|ver) (a )?area de trabalho\b|\bminimiz\w* tudo\b", t):
        return ToolCall("window_control", {"action": "show_desktop"})
    if re.search(r"\b(quais|liste|lista|listar) (as )?janelas\b|\bjanelas abertas\b", t):
        return ToolCall("window_control", {"action": "list"})
    if m := re.match(r"(?:traga|traz|trazer|mude para|muda para|va para|vai para|alterne para|foque(?: no| na)?)\s+(?:o |a )?(.+?)(?: para (?:a )?frente)?$", t):
        return ToolCall("window_control", {"action": "focus", "app": _orig(text, m.group(1))})
    if m := re.match(r"(minimize|minimiza|maximize|maximiza|restaure|restaura)\s+(?:o |a |essa |esta )?(.+)", t):
        act = {"minimi": "minimize", "maximi": "maximize", "restau": "restore"}[m.group(1)[:6]]
        app = "" if re.match(r"(janela|ela|isso)$", m.group(2)) else _orig(text, m.group(2))
        return ToolCall("window_control", {"action": act, "app": app})
    if m := re.match(r"(?:abra|abre|abrir|inicie|inicia|execute|executa)\s+(?:a pasta|minha pasta|pasta)\s+(?:de |do |da )?(.+)", t):
        return ToolCall("open_folder", {"path": m.group(1)})
    if m := re.match(r"(?:abra|abre|abrir|inicie|inicia|execute|executa)\s+(?:o |a |meu |minha )?(.+)", t):
        return ToolCall("open_app", {"name": m.group(1)})
    if m := re.match(r"(?:feche|fecha|fechar|encerre|encerra)\s+(?:o |a )?(.+)", t):
        name = m.group(1)
        if re.search(r"(que esta aberto|atual|essa janela|este app|esse app|aplicativo aberto)", name):
            name = "atual"
        return ToolCall("close_app", {"name": name})
    if m := re.match(r"(?:encontre|encontra|procure|procura|ache|acha|localize)\s+(?:o |a |aquele |aquela |meu |minha )?"
                     r"(?:arquivo|documento|planilha|foto|pdf)s?\s*(.*)", t):
        rest = m.group(1)
        days = 2 if "ontem" in rest else 1 if "hoje" in rest else 7 if "semana" in rest else None
        rest = re.sub(r"\b(que (eu )?salvei|que baixei|de ontem|ontem|hoje|desta semana|da semana passada|chamado|"
                      r"com nome|sobre)\b", " ", rest)
        exts = [".pdf"] if "pdf" in t else []
        return ToolCall("find_files", {"query": re.sub(r"\s+", " ", rest).strip(), "days": days, "extensions": exts})
    _CUR = {"dolar": "USD", "dolares": "USD", "euro": "EUR", "euros": "EUR", "libra": "GBP", "libras": "GBP",
            "iene": "JPY", "ienes": "JPY", "peso argentino": "ARS", "pesos argentinos": "ARS", "real": "BRL",
            "reais": "BRL", "bitcoin": "BTC"}
    if m := re.search(r"(?:(\d+(?:[.,]\d+)?)\s+)?(dolares|dolar|euros|euro|libras|libra|ienes|iene|pesos argentinos|"
                      r"peso argentino)(?:\s+(?:em|para|pra)\s+(reais|real|dolares|dolar|euros|euro))?", t):
        if re.search(r"\b(quanto|converte|converter|cotacao|vale|valor|preco)\b", t) and "bitcoin" not in t:
            amount = float((m.group(1) or "1").replace(",", "."))
            return ToolCall("currency_convert", {"amount": amount, "from_currency": _CUR[m.group(2)],
                                                 "to_currency": _CUR.get(m.group(3) or "reais", "BRL")})
    if re.search(r"\b(proximo feriado|proximos feriados|feriados?( de| do ano| deste ano)?)\b", t):
        return ToolCall("holidays", {"upcoming_only": "ano" not in t})
    if m := re.search(r"\bcep\s*(\d{5})[- ]?(\d{3})\b", t):
        return ToolCall("cep_lookup", {"cep": m.group(1) + m.group(2)})
    if m := re.match(r"(?:pesquise|pesquisa|investigue|investiga) a fundo (?:sobre )?(.+)", t):
        return ToolCall("deep_research", {"question": _orig(text, m.group(1))})
    if m := re.match(r"(?:pesquise|pesquisa|pesquisar|busque|busca|buscar|procure|procura)\s+(?:sobre |por )?(.+)", t):
        return ToolCall("web_search", {"query": m.group(1)})
    if m := re.match(r"(?:lembre(?:[- ]se)?|lembra|anote|anota|guarde|guarda)\s+(?:que |de que )?(.+)", t):
        return ToolCall("memory_save", {"content": _orig(text, m.group(1))})
    return None


def summarize_tool_result(name: str, content: str) -> str:
    try:
        payload = json.loads(re.sub(r"^<conteudo_externo_nao_confiavel>\n|\n</conteudo_externo_nao_confiavel>.*$", "",
                                    content, flags=re.S))
    except json.JSONDecodeError:
        return content[:300]
    msg = payload.get("message", "")
    data = payload.get("data") or {}
    if name == "morning_briefing":
        return ""
    if name == "web_search" and data.get("results"):
        tops = "; ".join(r.get("title") or "" for r in data["results"][:3])
        return f"{msg} Principais: {tops}. Sem um modelo de linguagem não consigo resumir o conteúdo."
    if name == "get_news" and data.get("top"):
        tops = " ".join(f"{i + 1}. {n['title']}." for i, n in enumerate(data["top"][:3]))
        return f"{msg} Destaques: {tops}"
    if name == "news_search" and data.get("news"):
        tops = " ".join(f"{i + 1}. {n['title']}." for i, n in enumerate(data["news"][:3]))
        return f"{msg.split('. Informe')[0]}. {tops}"
    if name == "deep_research" and data.get("sources"):
        return (f"{msg.split('. Responda')[0]}: " + "; ".join(p["title"] or "" for p in data["sources"][:4]) +
                ". Sem um modelo de linguagem não consigo sintetizar o conteúdo.")
    if name == "holidays" and data.get("holidays"):
        h = data["holidays"][0]
        return f"O próximo feriado é {h['name']}, {h['weekday']}, {h['date'][8:]}/{h['date'][5:7]}."
    if name == "present_news" and payload.get("ok", True):
        return "Claro. Vamos às principais notícias."
    if name == "find_files" and data.get("files"):
        return f"{msg} O mais recente é {data['files'][0]['name']}."
    return msg


class OfflineProvider(LLMProvider):
    name = "offline"
    label = "Modo limitado (sem IA)"
    limited = True

    async def available(self) -> bool:
        return True

    async def chat(self, messages: list[Message], tools: list[dict], *, temperature: float = 0.4,
                   on_delta=None) -> LLMResponse:
        last = messages[-1] if messages else {}
        if last.get("role") == "tool":
            text = summarize_tool_result(last.get("name", ""), last.get("content", ""))
        else:
            call = route(last.get("content", "")) if last.get("role") == "user" else None
            allowed = {t["function"]["name"] for t in tools}
            if call and call.name in allowed:
                return LLMResponse("", [call], self.name)
            text = ("Estou em modo limitado, sem um modelo de linguagem ativo, então só entendo comandos diretos — "
                    "abrir ou fechar aplicativos, tocar música, notícias, pesquisar, arquivos, volume e informações "
                    "do sistema. Para conversar livremente, confira o estado do Gemini em Sistema.")
        if on_delta:
            await on_delta(text)
        return LLMResponse(text, [], self.name)
