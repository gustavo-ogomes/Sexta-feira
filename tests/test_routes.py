"""Roteador offline (sem IA): frases comuns → ferramenta e argumentos esperados."""
import pytest

from sexta.brain.providers.offline import route

CASES = [
    ("que horas são", "get_datetime", {}),
    ("como está o sistema", "system_info", {}),
    ("bom dia", "morning_briefing", {}),
    ("me atualize", "morning_briefing", {}),
    ("cotação do dólar e do bitcoin", "market_quote", {"symbols": ["dolar", "bitcoin"]}),
    ("quanto está a petr4", "market_quote", {"symbols": ["petr4"]}),
    ("como está a bolsa hoje", "market_overview", {}),
    ("alguma novidade", "radar_status", {}),
    ("quanto de memória estou usando", "system_info", {}),
    ("Sexta-feira, abra o bloco de notas", "open_app", {"name": "bloco de notas"}),
    ("feche o aplicativo que está aberto", "close_app", {"name": "atual"}),
    ("coloque Highway to Hell", "play_music", {"query": "highway to hell"}),
    ("próxima música", "media_control", {"action": "next"}),
    ("volume em 30", "set_volume", {"level": 30}),
    ("me lembre em 10 minutos de tirar o bolo", "set_reminder", {"in_minutes": 10}),
    ("me lembre às 7:30 de ligar para a Ana", "set_reminder", {"at": "07:30"}),
    ("como está o tempo em São Paulo", "weather", {"city": "São Paulo"}),
    ("mostre as notícias de tecnologia", "get_news", {"categories": ["tecnologia"]}),
    ("me conte as notícias", "present_news", {"categories": []}),
    ("tire um print", "screenshot", {"mode": "full"}),
    ("traga o Chrome para frente", "window_control", {"action": "focus"}),
    ("mostre a área de trabalho", "window_control", {"action": "show_desktop"}),
    ("quanto espaço tem no disco D", "disk_usage", {"drive": "D"}),
    ("encontre o pdf que eu salvei ontem", "find_files", {"days": 2, "extensions": [".pdf"]}),
    ("pesquise sobre fusão nuclear", "web_search", {"query": "fusao nuclear"}),
    ("lembre que eu prefiro café sem açúcar", "memory_save", {}),
    ("resumo do dia", "daily_briefing", {}),
    ("mostre seu mapa neural", "show_brain_map", {}),
    ("quais habilidades você tem", "list_skills", {}),
    ("estude sobre fotografia noturna", "study_now", {"topic": "fotografia noturna"}),
    ("procure nas minhas notas orçamento", "vault_search", {"query": "orçamento"}),
    ("modo compacto", "ui_mode", {"mode": "compact"}),
]


@pytest.mark.parametrize("text,tool,args", CASES)
def test_offline_route(text, tool, args):
    call = route(text)
    assert call is not None, text
    assert call.name == tool, (text, call)
    for k, v in args.items():
        assert call.arguments.get(k) == v, (text, call.arguments)


def test_unknown_phrase_is_not_routed():
    assert route("qual o sentido da vida") is None
