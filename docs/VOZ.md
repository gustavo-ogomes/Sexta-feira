# Voz — arquitetura, medições e próximos passos

## Componentes (independentes e trocáveis)

| Componente | Interface | Implementações | Configuração |
|---|---|---|---|
| Palavra de ativação | `voice/engines.py: WakeEngine.feed(pcm) -> frase` | `VoskWake` (padrão), `OpenWakeWordEngine` | `[activation] wake_engine` |
| Reconhecimento (STT) | `STTEngine.transcribe(pcm) -> texto` | `FasterWhisperSTT` (padrão), `VoskSTT` | `[stt] engine/model` |
| Síntese (TTS) | `tts/providers.py: TTSProvider.synthesize(texto) -> (float32, sr)` | **`KokoroTTS` (padrão)**, `WinRtTTS`, `SapiTTS`, `PiperTTS`, `ElevenLabsTTS` (desligado), `NullTTS` | `[tts] provider/fallback/voice` |

## Pipeline de fala

```
texto da IA ─► split_sentences (1ª oração curta → começa a falar cedo; demais agrupadas até ~180 caracteres)
            ─► normalize_pt (horas, datas, R$/US$/€ e "mi/bi", °C, unidades, siglas, abreviações, URLs → domínio)
            ─► provedor (Kokoro; se falhar em execução, passa ao próximo da cadeia sem perder a fala)
            ─► fx.py (passa-altas · anel sutil · chorus · reverb metálica curta · normalização de pico)
            ─► pausa natural entre trechos (0,12 s após vírgula, 0,22 s após ponto)
            ─► reprodução local (sounddevice) ou na interface (WAV via WebSocket), com envelope para animar o núcleo
```

Enquanto um trecho toca, o próximo já está sendo sintetizado. Com `[llm] early_speech = true`, a 1ª frase da
resposta é falada assim que chega pelo streaming do modelo. "Pare", Esc ou ■ interrompem na hora; com
`[activation] barge_in = true` dizer o nome durante a fala também interrompe (recomendado com fone).

## Medições (bancada `scripts/voice_check.py`)

Kokoro-82M int8, voz `pf_dora`, efeitos ligados, CPU de servidor Linux (4 vCPU, sem GPU) — 11/12/2026:

| Métrica | Valor |
|---|---|
| RTF mediano (tempo de síntese ÷ duração do áudio) | **0,27** (≈3,7× mais rápido que o tempo real) |
| Latência até o 1º trecho | 0,5 s (frase curta) · ~0,9–1,3 s (frase longa, com divisão na 1ª oração) |
| Pico / RMS | −1,4 dBFS / −20 a −23 dBFS · sem clipping em 12 frases |
| Aquecimento (1ª síntese após iniciar) | ~0,5 s |

Rode no Windows para obter os números da sua máquina: `python scripts/voice_check.py` (relatório e WAVs em
`data/voice_check/`). Opções: `--voice pm_alex`, `--provider winrt`, `--no-fx`. ElevenLabs nunca é usado pela bancada.

Não foi possível medir inteligibilidade automática (STT de ida e volta) neste ambiente: os servidores dos modelos
de reconhecimento estão bloqueados aqui. No Windows, com o modelo do faster-whisper baixado, esse teste pode ser
acrescentado à bancada.

## Trocar de voz

- Kokoro (padrão): `voice = "pf_dora"` (feminina), `"pm_alex"` ou `"pm_santa"` (masculinas); `rate` ajusta a
  velocidade. `python scripts/download_models.py kokoro` baixa o modelo int8 (`--full` para o fp32, 310 MB).
- WinRT: vozes modernas do Windows (Configurações → Hora e idioma → Fala); `voice = "Francisca"` ou parte do nome.
- SAPI: `voice = "Maria"` (ou parte do nome de qualquer voz instalada).
- Piper: `pip install piper-tts` → `download_models.py piper` → `provider = "piper"`.
- Timbre: `[tts.fx]` (`enabled = false` desliga os efeitos; `ring_mix`, `chorus_mix`, `reverb_mix` dosam).

## ElevenLabs (só com autorização explícita)

Desligado por dupla trava (`elevenlabs_enabled = false` e chave ausente). Plano grátis: 10 mil caracteres/mês,
insuficiente para uso diário. Se um dia for autorizado: criar voz original por *Voice Design* (sem clonar
pessoas/personagens), preferir `eleven_flash_v2_5` (metade do custo por caractere) e manter `kokoro` como reserva.

## Wake word com o nome definitivo

- Nome comum do português (no vocabulário do Vosk): basta mudar `short_phrase`.
- "Astéria" ou outro nome inventado: treinar um modelo openWakeWord (amostras sintéticas por TTS + ruído) e
  configurar `wake_engine = "openwakeword"`, `openwakeword_model = "data/models/asteria.onnx"`. Os modelos
  pré-treinados do openWakeWord são CC BY-NC-SA (uso pessoal ok).

## Próximos passos

1. **Voz própria (pedido do usuário):** ajuste fino (*fine-tuning*) de um modelo aberto com uma voz original e
   autorizada. Caminho sugerido: gerar/gravar 1–3 h de áudio limpo pt-BR com consentimento → treinar Piper
   (VITS, ferramentas oficiais, GPU recomendada) ou adaptar estilo no Kokoro (vetores de voz) → exportar ONNX →
   novo `voice` sem mudar o resto do pipeline. Detalhes em `docs/01_PESQUISA_TECNICA.md` §4.
2. Medir latência real (ativação → 1ª palavra) no Windows e ajustar `silence_seconds`.
3. Cancelamento de eco (AEC) para barge-in confiável sem fone.
