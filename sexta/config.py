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
    ring_mod_hz: float = 32.0
    ring_mix: float = 0.10
    chorus_ms: float = 9.0
    chorus_mix: float = 0.18
    reverb_mix: float = 0.10
    highpass_hz: float = 110.0


class TTSCfg(_M):
    provider: str = "kokoro"
    fallback: list[str] = Field(default_factory=lambda: ["winrt", "sapi", "null"])
    voice: str = "pf_dora"
    rate: float = 1.0
    volume: float = 0.9
    speak: bool = True             # False: responde só com texto (ajustável no painel Sistema)
    elevenlabs_enabled: bool = False
    fx: FXCfg = Field(default_factory=FXCfg)


class OllamaCfg(_M):
    base_url: str = "http://127.0.0.1:11434"
    model: str = "qwen3:8b"
    keep_alive: str = "15m"


class OpenAICompatCfg(_M):
    base_url: str = ""
    model: str = ""


class LLMCfg(_M):
    chain: list[str] = Field(default_factory=lambda: ["ollama", "openai_compat", "offline"])
    temperature: float = 0.4
    max_steps: int = 6
    timeout_seconds: float = 90
    early_speech: bool = True      # fala a 1ª frase enquanto o resto da resposta ainda é gerado
    ollama: OllamaCfg = Field(default_factory=OllamaCfg)
    openai_compat: OpenAICompatCfg = Field(default_factory=OpenAICompatCfg)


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


UI_OVERRIDE_KEYS = {("activation", "barge_in"), ("tts", "speak")}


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
