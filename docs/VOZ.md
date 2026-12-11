# Voz — arquitetura, opções e próximos passos

Três componentes independentes (trocar um não afeta os outros):

| Componente | Interface | Implementações | Configuração |
|---|---|---|---|
| Palavra de ativação | `voice/engines.py: WakeEngine.feed(pcm) -> frase` | `VoskWake` (padrão), `OpenWakeWordEngine` | `[activation] wake_engine` |
| Reconhecimento (STT) | `STTEngine.transcribe(pcm) -> texto` | `FasterWhisperSTT` (padrão), `VoskSTT` | `[stt] engine/model` |
| Síntese (TTS) | `tts/providers.py: TTSProvider.synthesize(texto) -> (float32, sr)` | `SapiTTS` (padrão), `PiperTTS`, `KokoroTTS`, `ElevenLabsTTS` (desligado), `NullTTS` | `[tts] provider/fallback/voice` |

Depois da síntese, **qualquer** provedor passa pela cadeia `tts/fx.py` (passa-altas, modulação em anel sutil,
chorus, reverberação metálica curta) — é ela que dá o timbre "levemente robótico" e mantém a identidade ao
trocar de motor. Parâmetros em `[tts.fx]`. `Speaker` cuida de fila, interrupção e envelope para a animação.

## Trocar de voz
- Piper: `pip install piper-tts` → `python scripts/download_models.py piper` → `[tts] provider = "piper"`.
- Kokoro: `pip install kokoro-onnx` → `python scripts/download_models.py kokoro` → `provider = "kokoro"`,
  `voice = "pf_dora"` (feminina) ou `"pm_alex"` (masculina).
- WinRT (padrão): usa as vozes modernas do Windows (Configurações → Hora e idioma → Fala), inclusive as que o SAPI
  não enxerga. `voice = "Francisca"` ou parte do nome; vazio = primeira voz pt-BR.
- SAPI: `voice = "Maria"` (ou parte do nome de qualquer voz instalada no Windows).

## ElevenLabs (amanhã, com créditos)
1. No site, use **Voice Design** para criar uma voz original (sem clonar atores/personagens).
2. `.env`: `ELEVENLABS_API_KEY=...` e `ELEVENLABS_VOICE_ID=...`.
3. `config/user.toml`: `[tts] provider = "elevenlabs"`, `elevenlabs_enabled = true`, `fallback = ["kokoro","sapi","null"]`.
4. Considere `[tts.fx] enabled = false` se a voz já vier com o timbre desejado, ou reduza `ring_mix`.
5. Custo: cada resposta falada consome créditos. Sugestão futura: cache de frases fixas (saudações) em
   `data/tts_cache/` para economizar.

## Wake word com o nome definitivo
- Se o nome for palavra comum do português (está no vocabulário do Vosk), basta mudar `short_phrase`.
- Para "Astéria" ou outro nome inventado: treinar um modelo openWakeWord (amostras sintéticas geradas por TTS
  + ruído; há notebooks e ferramentas da comunidade, ex.: `openwakeword-train`). Salvar o `.onnx` em
  `data/models/` e configurar `wake_engine = "openwakeword"`, `openwakeword_model = "data/models/asteria.onnx"`.
  Atenção: os modelos *pré-treinados* do openWakeWord são CC BY-NC-SA (uso pessoal ok).

## Próximos passos de voz
- Barge-in (interromper a fala dizendo o nome): hoje a escuta fica pausada enquanto o assistente fala, para
  não ouvir a si mesmo. Exige cancelamento de eco (AEC) ou wake word robusto.
- Streaming de TTS por frase (começar a falar antes da resposta completa).
- Medir latência real (wake → resposta) no Windows e ajustar `silence_seconds`.
