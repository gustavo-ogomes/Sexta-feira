"""Configuração: config/default.toml + config/user.toml (opcional) + .env (segredos)."""
from __future__ import annotations

import json
import os
import tomllib
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class _M(BaseModel):
    model_config = ConfigDict(extra="ignore")


class AssistantCfg(_M):
    name: str = "SEXTA-FEIRA"
    codename: str = "sexta"
    user_title: str = "senhor"
    language: str = "pt-BR"
    timezone: str = ""
    city: str = ""


class ActivationCfg(_M):
    wake_engine: str = "vosk"
    full_phrase: str = "sexta feira hora de trabalhar"
    short_phrase: str = "sexta feira"
    arming_scope: str = "launch"
    min_confidence: float = 0.6
    cooldown_seconds: float = 2.0
    hotkey: str = "ctrl+alt+space"
    follow_up_seconds: float = 8.0
    barge_in: bool = False
    vosk_model: str = "data/models/vosk-model-small-pt-0.3"
    openwakeword_model: str = ""


class AudioCfg(_M):
    input_device: str = ""
    output_device: str = ""
    sample_rate: int = 16000
    silence_seconds: float = 0.8
    max_command_seconds: float = 15.0
    energy_threshold: float = 0.012


class STTCfg(_M):
    engine: str = "faster_whisper"
    model: str = "small"
    device: str = "cpu"
    compute_type: str = "int8"
    model_dir: str = "data/models/whisper"


class FXCfg(_M):
    enabled: bool = True
    preset: str = "ia_acolhedora"   # ia_acolhedora | holograma | natural | personalizado
    # Campos usados só com preset = "personalizado":
    highpass_hz: float = 90.0
    warmth_db: float = 1.5
    presence_db: float = 2.5
    air_db: float = 1.5
    comp_ratio: float = 2.2
    chorus_ms: float = 11.0
    chorus_mix: float = 0.11
    shimmer_mix: float = 0.05
    reverb_mix: float = 0.07


class TTSCfg(_M):
    provider: str = "edge"
    fallback: list[str] = Field(default_factory=lambda: ["winrt", "kokoro", "sapi", "null"])
    voice: str = "pt-BR-FranciscaNeural"
    rate: float = 1.06
    pitch_hz: int = -4              # edge: tom um pouco mais grave soa mais "assistente"
    volume: float = 0.9
    speak: bool = True             # False: responde só com texto (ajustável no painel Sistema)
    elevenlabs_enabled: bool = False
    gemini_model: str = "gemini-2.5-flash-preview-tts"
    gemini_voice: str = "Aoede"
    gemini_style: str = ("Fale em português do Brasil como uma assistente de inteligência artificial calorosa, "
                         "serena e confiante, com ritmo natural")
    fx: FXCfg = Field(default_factory=FXCfg)


class OllamaCfg(_M):
    base_url: str = "http://127.0.0.1:11434"
    model: str = "qwen3.5:4b"
    keep_alive: str = "30m"
    # Se o modelo acima não estiver instalado, usa o primeiro desta lista que estiver:
    candidates: list[str] = Field(default_factory=lambda: ["qwen3.5:9b", "qwen3.5:4b", "qwen3:8b", "qwen3:4b",
                                                           "qwen3:14b", "llama3.1:8b"])
    autostart: bool = True          # inicia o servidor do Ollama (oculto) se estiver instalado e parado
    warmup: bool = True             # pré-carrega o modelo na inicialização


class OpenAICompatCfg(_M):
    base_url: str = ""
    model: str = ""


class CloudLLMCfg(_M):
    base_url: str = ""              # vazio = endpoint oficial do provedor
    models: list[str] = Field(default_factory=list)


class LLMCfg(_M):
    chain: list[str] = Field(default_factory=lambda: ["gemini", "groq", "ollama", "openai_compat", "offline"])
    temperature: float = 0.4
    max_steps: int = 6
    timeout_seconds: float = 90
    early_speech: bool = True      # fala a 1ª frase enquanto o resto da resposta ainda é gerado
    ollama: OllamaCfg = Field(default_factory=OllamaCfg)
    openai_compat: OpenAICompatCfg = Field(default_factory=OpenAICompatCfg)
    gemini: CloudLLMCfg = Field(default_factory=lambda: CloudLLMCfg(models=[
        "gemini-flash-latest", "gemini-2.5-flash", "gemini-flash-lite-latest", "gemini-2.5-flash-lite"]))
    groq: CloudLLMCfg = Field(default_factory=lambda: CloudLLMCfg(models=[
        "openai/gpt-oss-120b", "llama-3.3-70b-versatile", "openai/gpt-oss-20b"]))


class MemoryCfg(_M):
    db_path: str = "data/sexta.db"
    recent_messages: int = 16
    relevant_memories: int = 6


class FeedCfg(_M):
    name: str
    url: str
    category: str = "geral"


class NewsCfg(_M):
    window_hours: float = 18
    max_items: int = 36
    per_feed: int = 8
    cache_minutes: float = 15
    concurrency: int = 4
    fetch_images: bool = True
    prefetch_on_start: bool = True
    feeds: list[FeedCfg] = Field(default_factory=list)


class WebCfg(_M):
    search_backend: str = "ddgs"
    searxng_url: str = ""
    max_results: int = 6
    fetch_timeout: float = 12


class SpotifyCfg(_M):
    client_id: str = ""
    redirect_port: int = 8765


class SecurityCfg(_M):
    allowed_roots: list[str] = Field(default_factory=lambda: ["~/Desktop", "~/Documents", "~/Downloads"])
    max_read_bytes: int = 200_000
    confirm_timeout_seconds: float = 60
    allow_admin: bool = False


class ObsidianCfg(_M):
    vault_path: str = ""                 # seu cofre do Obsidian — SOMENTE LEITURA
    brain_path: str = "data/cerebro"     # cérebro da Sexta (cofre próprio; abra no Obsidian para ver o grafo)
    index_path: str = "data/vault_index.db"
    exclude: list[str] = Field(default_factory=list)   # pastas do seu cofre que a Sexta não lê
    show_vault_in_map: bool = True


class LearningCfg(_M):
    enabled: bool = True
    window_start: str = "01:00"
    window_end: str = "06:00"
    idle_minutes: int = 30
    max_skills_per_session: int = 3
    max_pages_per_topic: int = 3
    keep_awake: bool = False         # impede a suspensão por ociosidade de 3 h antes da janela até o fim do estudo
    interests: list[str] = Field(default_factory=lambda: [
        "atalhos de teclado úteis do Windows 11", "como organizar a pasta Downloads", "técnicas de produtividade pomodoro",
        "como verificar notícias falsas", "como liberar espaço em disco no Windows com segurança",
        "playlists para concentração no Spotify"])


class UICfg(_M):
    host: str = "127.0.0.1"
    port: int = 0
    start_mode: str = "full"
    auto_hide_minutes: float = 3.0     # em espera por N min → o painel volta para a bandeja (0 = nunca)
    always_on_top: bool = False
    reduce_motion: bool = False


class LoggingCfg(_M):
    level: str = "INFO"
    dir: str = "data/logs"


class ProfileCfg(_M):
    """Perfil de uso: a Sexta se adapta a cada pessoa (papel, temas, fontes preferidas)."""
    role: str = "assistente pessoal"
    focus: str = ""                         # frase livre: "trabalho com tecnologia e IA e acompanho a bolsa"
    interests: list[str] = Field(default_factory=list)          # palavras-chave que importam (ex.: "Nvidia", "Selic")
    focus_categories: list[str] = Field(default_factory=list)   # categorias de notícias priorizadas
    trusted_sources: list[str] = Field(default_factory=list)    # fontes que recebem prioridade
    adapt: bool = True                      # aprende com o uso quais temas/ativos o usuário mais pede


class MarketCfg(_M):
    enabled: bool = True
    watchlist: list[str] = Field(default_factory=lambda: ["^BVSP", "USDBRL=X", "PETR4", "VALE3", "ITUB4", "^GSPC",
                                                          "^IXIC", "NVDA", "MSFT", "BTC-USD"])
    alert_move_pct: float = 3.0             # avisa quando um ativo da lista se move mais que isso no dia
    cache_seconds: int = 60


class RadarCfg(_M):
    """Monitoramento contínuo dos temas do perfil (notícias + mercado), com avisos na tela."""
    enabled: bool = True
    poll_minutes: float = 20
    min_score: float = 0.55
    max_alerts_per_cycle: int = 2
    speak_alerts: bool = False              # true: fala o aviso se a assistente estiver ociosa e acordada
    quiet_hours: str = "23:00-07:00"        # sem avisos nesse intervalo (o radar continua coletando)


class Settings(_M):
    assistant: AssistantCfg = Field(default_factory=AssistantCfg)
    activation: ActivationCfg = Field(default_factory=ActivationCfg)
    audio: AudioCfg = Field(default_factory=AudioCfg)
    stt: STTCfg = Field(default_factory=STTCfg)
    tts: TTSCfg = Field(default_factory=TTSCfg)
    llm: LLMCfg = Field(default_factory=LLMCfg)
    memory: MemoryCfg = Field(default_factory=MemoryCfg)
    news: NewsCfg = Field(default_factory=NewsCfg)
    web: WebCfg = Field(default_factory=WebCfg)
    spotify: SpotifyCfg = Field(default_factory=SpotifyCfg)
    security: SecurityCfg = Field(default_factory=SecurityCfg)
    obsidian: ObsidianCfg = Field(default_factory=ObsidianCfg)
    profile: ProfileCfg = Field(default_factory=ProfileCfg)
    market: MarketCfg = Field(default_factory=MarketCfg)
    radar: RadarCfg = Field(default_factory=RadarCfg)
    learning: LearningCfg = Field(default_factory=LearningCfg)
    ui: UICfg = Field(default_factory=UICfg)
    logging: LoggingCfg = Field(default_factory=LoggingCfg)

    root: Path = Field(default=PROJECT_ROOT, exclude=True)
    overrides_file: Path | None = Field(default=None, exclude=True)

    def path(self, p: str) -> Path:
        """Resolve um caminho relativo à raiz do projeto (ou absoluto/~)."""
        pp = Path(os.path.expanduser(p))
        return pp if pp.is_absolute() else (self.root / pp)

    def public(self) -> dict[str, Any]:
        """Subconjunto seguro para enviar à UI."""
        return {
            "assistant": self.assistant.model_dump(),
            "ui": self.ui.model_dump(),
            "activation": {"hotkey": self.activation.hotkey, "short_phrase": self.activation.short_phrase,
                           "full_phrase": self.activation.full_phrase},
            "news_categories": sorted({f.category for f in self.news.feeds}),
        }


def _deep_merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def secret(name: str) -> str:
    """Lê um segredo do ambiente (.env já carregado). Nunca registre o valor em logs."""
    return os.environ.get(name, "").strip()


UI_OVERRIDE_KEYS = {("activation", "barge_in"), ("tts", "speak"), ("tts", "provider"), ("tts", "voice"), ("tts", "fx")}


def overrides_path(root: Path, user_file: Path | None = None) -> Path:
    return (user_file.parent if user_file else root / "data") / "ui_overrides.json"


def save_overrides(p: Path, values: dict[str, dict[str, Any]]) -> Path:
    """Grava apenas chaves da lista fechada, no arquivo do próprio aplicativo (não altera config/user.toml)."""
    cur: dict[str, dict[str, Any]] = {}
    if p.exists():
        try:
            cur = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            cur = {}
    for sec, vals in values.items():
        for k, v in vals.items():
            if (sec, k) == ("tts", "fx"):
                v = {"preset": str(v.get("preset", ""))} if isinstance(v, dict) else None
                if not v:
                    continue
            if (sec, k) in UI_OVERRIDE_KEYS:
                cur.setdefault(sec, {})[k] = v
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(cur, indent=2), encoding="utf-8")
    return p


def load_settings(root: Path | None = None, user_file: Path | None = None) -> Settings:
    root = root or PROJECT_ROOT
    try:
        from dotenv import load_dotenv

        load_dotenv(root / ".env", override=False)
    except ImportError:  # pragma: no cover
        pass
    data: dict[str, Any] = {}
    default = root / "config" / "default.toml"
    if default.exists():
        data = tomllib.loads(default.read_text(encoding="utf-8"))
    uf = user_file or (root / "config" / "user.toml")
    if uf.exists():
        data = _deep_merge(data, tomllib.loads(uf.read_text(encoding="utf-8")))
    ov = overrides_path(root, user_file)
    if ov.exists():   # ajustes salvos pelo painel "Sistema" (lista fechada de chaves; ver UI_OVERRIDE_KEYS)
        try:
            raw = json.loads(ov.read_text(encoding="utf-8"))
            data = _deep_merge(data, {sec: {k: v for k, v in vals.items() if (sec, k) in UI_OVERRIDE_KEYS}
                                      for sec, vals in raw.items() if isinstance(vals, dict)})
        except (ValueError, AttributeError):
            pass
    s = Settings.model_validate(data)
    s.root = root
    s.overrides_file = ov
    return s
