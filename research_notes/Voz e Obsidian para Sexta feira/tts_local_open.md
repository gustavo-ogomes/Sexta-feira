# Local / open-weight TTS for a Brazilian Portuguese (pt-BR) Windows desktop assistant (state as of Dec 2026)

> Research method note: huggingface.co could not be reached from this research session (DNS blocked by the sandbox network policy). Because of that, Hugging Face model cards and LICENSE files were **not** read directly. Licenses below were checked on GitHub READMEs/LICENSE badges where possible. Claims that come only from search snippets or third-party sites are marked "(unverified)". Before shipping, re-check every weights license on its HF model card.
> Several items below are 2026 events found on live pages and are newer than general background knowledge (e.g., Chatterbox retired Aug 2026, Supertonic repo archived Sep 2026, Fish Audio "Drama 3", Qwen3-TTS Jan 2026, OmniVoice ~Apr 2026, Pocket TTS multilingual). Treat older blog rankings (2024-2025) as outdated.

## Q1. Which open models speak pt-BR, how well, and under what license? (per-model facts)

### Takeaway
The models with real pt-BR (or at least "Portuguese") support and permissive licenses in Dec 2026 are: Kokoro-82M (Apache-2.0, 3 native pt-BR preset voices, CPU), Qwen3-TTS (Apache-2.0, Portuguese + voice design + 3 s cloning + streaming, GPU), OmniVoice (Apache-2.0 code, 600+ languages, voice design + cloning, strong community pt-BR report; weights license not verified), Kyutai Pocket TTS (MIT code, CPU streaming, one Portuguese voice + cloning; weights license unverified), Chatterbox Multilingual V3 + pt-br language pack (MIT, but project retired Aug 2026), Supertonic 3 (OpenRAIL-M weights, ONNX CPU, archived), and Piper (pt_BR voices, but piper-tts is GPL-3.0). XTTS-v2 and F5-TTS weights are non-commercial; Zonos, MeloTTS, CosyVoice 3, IndexTTS2, Higgs Audio v2, NeuTTS lack Portuguese.

### Cited Findings

**Kokoro-82M (hexgrad)**
- Code and weights Apache-2.0 ("Apache-licensed" weights); `lang_code='p'` = Brazilian Portuguese; install `pip install kokoro>=0.9.4 soundfile`; uses misaki G2P with espeak-ng for non-English languages; on Windows you install espeak-ng from its `.msi` release. Repo ~10.7k stars, only 71 commits, 189 open issues — [GitHub hexgrad/kokoro](https://github.com/hexgrad/kokoro)
- pt-BR voices: pf_dora (female), pm_alex and pm_santa (male) — [Soniqo Kokoro guide](https://soniqo.audio/pt/guides/kokoro), [OfflineTTS pf_dora](https://offlinetts.com/voice/pf-dora/), [OfflineTTS pm_alex](https://offlinetts.com/voice/pm-alex/)
- Quality: third-party site rates pf_dora and pm_alex "C" ("usable speech ... for drafts, testing, and content where perfection is not critical"); no methodology published (promotional, weak evidence) — [OfflineTTS pm_alex](https://offlinetts.com/voice/pm-alex/)
- A user who A/B-tested Kokoro pt-BR voices vs Qwen3-TTS (4-bit MLX) vs Kyutai pocket-tts vs OmniVoice for pt-BR narration chose OmniVoice as "the clear winner" — [OmniVoice issue #316](https://github.com/k2-fsa/OmniVoice/issues/316)
- ONNX route: `kokoro-onnx` (MIT code, Apache-2.0 model), ~300 MB model, ~80 MB quantized; "near real-time on macOS M1" — [GitHub thewh1teagle/kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx)
- No cloning; custom voices are style tensors loaded from `.pt` files — [GitHub hexgrad/kokoro](https://github.com/hexgrad/kokoro)

**Piper (OHF-Voice/piper1-gpl)**
- New home is `OHF-Voice/piper1-gpl`, licensed **GPL-3.0**; `pip install piper-tts`; "Fast and local neural text-to-speech engine"; ~6.6k stars, 519 commits; separate LICENSING.md and COMMERCIAL_USE.md docs exist (contents not read) — [GitHub piper1-gpl](https://github.com/OHF-Voice/piper1-gpl)
- pt_BR voices confirmed: `pt_BR-edresson-low` named in VOICES.md — [piper1-gpl VOICES.md](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/VOICES.md); `pt_BR-faber-medium` (1 speaker, 22,050 Hz, ~63 MB ONNX) — [HF piper-voices faber](https://huggingface.co/rhasspy/piper-voices/tree/v1.0.0/pt) (seen via search snippet only)
- Other pt_BR voice names (cadu, jeff) could NOT be confirmed in this session (see gaps).
- Piper models are ONNX (VITS); no cloning, no emotion control.

**Chatterbox Multilingual (Resemble AI)**
- "As of August 2026, Chatterbox is retired research and is no longer maintained" — MIT archive — [GitHub resemble-ai/chatterbox](https://github.com/resemble-ai/chatterbox)
- Multilingual V3: 500M params, 23+ languages including Portuguese (pt); a "Single Language Pack" of six 500M finetunes includes **pt-br** and pt-pt — same source
- Controls: `exaggeration` and `cfg_weight` (emotion intensity / pacing); Turbo (350M, English) and Nano (110M, English, ~3x real-time on 8 CPU cores) add paralinguistic tags `[laugh]`, `[chuckle]` — English only — same source
- Zero-shot cloning via `audio_prompt_path` (~10 s); all outputs carry an imperceptible Perth watermark; `pip install chatterbox-tts`; devices cuda/cpu/mps; tested on Python 3.11/Debian — same source
- Cross-language cloning can inherit the reference clip's accent; mitigation `cfg_weight=0` and use a reference in the target language — [travisvn/chatterbox-multilingual](https://github.com/travisvn/chatterbox-multilingual)
- Vendor claims the pt-br pack has "stronger dialect behavior and prosody control" (vendor claim, no independent test found) — [Resemble Chatterbox Multilingual page](https://www.resemble.ai/learn/models/chatterbox-multilingual)
- No streaming mentioned in the official README — [GitHub resemble-ai/chatterbox](https://github.com/resemble-ai/chatterbox)

**XTTS-v2 (Coqui) / idiap coqui-tts fork**
- Fork `coqui-tts` on PyPI, code MPL-2.0, releases up to 0.27.x, prebuilt wheels for Windows/macOS, Python 3.10–3.14; "XTTS can stream with <200ms latency"; original coqui-ai/TTS "unmaintained" — [GitHub idiap/coqui-ai-TTS](https://github.com/idiap/coqui-ai-TTS)
- XTTS-v2 weights: Coqui Public Model License 1.0.0 — "allows only non-commercial use of a machine learning model and its outputs"; Coqui Inc. shut down (Dec 2023/Jan 2024 sources differ); no reachable channel to buy a commercial license — [localaimaster XTTS license](https://localaimaster.com/blog/xtts-coqui-commercial-license), [coqui-ai/TTS discussion #4145](https://github.com/coqui-ai/TTS/discussions/4145), [HF XTTS-v2 discussion #65](https://huggingface.co/coqui/XTTS-v2/discussions/65)
- XTTS-v2's 17 languages include Portuguese (background knowledge; the fork README did not list them — unverified in-session).

**F5-TTS and pt-BR fine-tune**
- Code MIT; pretrained models **CC-BY-NC** "due to the training data Emilia"; `pip install f5-tts`; RTF 0.147 offline PyTorch on L20 GPU (0.04 with TensorRT-LLM); last base release v1 (2025-03-12) — [GitHub SWivid/F5-TTS](https://github.com/SWivid/F5-TTS)
- firstpixel/F5-TTS-pt-br exists; an aggregator lists it as ~680 days old (i.e., stale, early 2025) — [aibase listing](https://model.aibase.com/models/details/1915693314571132930); model card itself unreachable (HF blocked). As a fine-tune of a CC-BY-NC base it should be treated as non-commercial (inference).

**Fish Speech / OpenAudio / Fish Audio**
- Repo now features "Drama 3" (35B-A3B MoE, ~3B active) and S2-Pro (4B); OpenAudio S1/S1-mini no longer mentioned on README. Code and weights under **Fish Audio Community License**; S2-Pro weights under **Fish Audio Research License** (both non-OSI, research/non-commercial-type terms — exact terms not read). S2-Pro: "about a hundred languages", RTF 0.195 on an H200, ~100 ms to first audio; inline tags `[excited]`, `[whisper]`, `[angry]`, `[laughing]`; cloning from 10–30 s; Portuguese not explicitly confirmed — [GitHub fishaudio/fish-speech](https://github.com/fishaudio/fish-speech)

**Qwen3-TTS (Alibaba Qwen)**
- Released 2026-01-22; 0.6B and 1.7B; variants Base (3 s cloning), CustomVoice (9 preset speakers, none Portuguese-named: Vivian, Serena, Uncle_Fu, Dylan, Eric, Ryan, Aiden, Ono_Anna, Sohee), VoiceDesign 1.7B (voice from natural-language description); 10 languages incl. **Portuguese**; streaming "end-to-end latency as low as 97 ms"; **Apache-2.0**; `pip install -U qwen-tts` (Python 3.12, FlashAttention 2 optional) — [GitHub QwenLM/Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS), [tech report arXiv 2601.15621](https://arxiv.org/html/2601.15621), [Alibaba Cloud blog](https://www.alibabacloud.com/blog/qwen3-tts-family-is-now-open-sourced-voice-design-clone-and-generation_602826)
- "Portuguese" is not stated as pt-BR vs pt-PT — [search summary of model cards](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice/blob/main/README.md)

**OmniVoice (k2-fsa, ~Apr 2026)**
- 600+ languages, diffusion-LM architecture, voice design from attributes (gender, age, pitch, whisper...) without reference audio, cloning from 3–10 s; code Apache-2.0 (weights license not stated on README); RTF "as low as 0.025"; H100 batch-1 RTF 0.09 baseline / 0.037 with CUDA graphs; CUDA, Apple MPS, Intel Arc (tested on 4 GB A310); `pip install omnivoice`; ~18k stars; no streaming mentioned; voice design trained on zh/en so may be unstable for low-resource languages — [GitHub k2-fsa/OmniVoice](https://github.com/k2-fsa/OmniVoice)
- User report (M4 Mac mini 16 GB, mlx-audio, `language="pt"`, `instruct="female, low pitch"`, 32 steps): accent "natural and Brazilian (São Paulo-like), not European", ~15–25 s compute for 22–27 s audio, replaced a paid Gemini TTS; Google "still a bit more polished" — [OmniVoice issue #316](https://github.com/k2-fsa/OmniVoice/issues/316)

**Kyutai Pocket TTS / Kyutai TTS**
- Pocket TTS: ~100M params; languages english, french, german, **portuguese**, italian (+ one more per aggregator); single Portuguese voice **"rafael"** (variant not specified); ~6x real-time on MacBook Air M4 using 2 CPU cores, ~2.3–2.5x real-time on a 4-vCPU x86 cloud VM; ~200 ms to first chunk; streaming; cloning from a WAV via `--voice`; prohibits cloning without explicit lawful consent; `pip install pocket-tts` (PyTorch 2.5+, CPU build fine); **standalone Windows x86 binary** (needs AVX2; SSE4.2 build available); tech reports Jan, Sep, Oct 2026 — [Pocket TTS README](https://raw.githubusercontent.com/kyutai-labs/pocket-tts/main/README.md), [AlphaSignal](https://alphasignal.ai/news/kyutai-s-pocket-tts-now-speaks-6-languages-faster-than-real-time-on-cpu)
- License: code MIT; weights claimed CC-BY-4.0 by a community ONNX mirror and "per-voice licenses on the voice card" by a review (unverified) — [dev.to review](https://dev.to/andrew-ooo/pocket-tts-review-kyutais-100m-cpu-voice-cloner-2026-40lb), [ONNX mirror](https://huggingface.co/xennonf4/pocket-tts-onnx)
- Larger Kyutai TTS (delayed-streams-modeling): code MIT/Apache; TTS weights license and languages not stated on README — [GitHub delayed-streams-modeling](https://github.com/kyutai-labs/delayed-streams-modeling)

**Supertonic (Supertone)**
- Supertonic 2 (~66M, 5 languages incl. Portuguese, 2026-01-06), Supertonic 3 (~99M, 31 languages incl. `pt`, 2026-04-29); weights **OpenRAIL-M**, sample code MIT; ONNX Runtime; `pip install supertonic` (1.3.1 adds `supertonic serve`); preset styles (M1–M5, F1–F5); no open cloning (Voice Builder ends 2026-08-31); **repo archived Sep 9, 2026** — [GitHub supertone-inc/supertonic](https://github.com/supertone-inc/supertonic)
- v2 card: ~912 chars/s on M4 Pro CPU, RTF ~0.02 — [search summary of HF card](https://huggingface.co/Supertone/supertonic-2)

**VibeVoice-Realtime-0.5B (Microsoft)**
- Primarily English; experimental speakers for 9 languages incl. Portuguese (added Dec 2025), "not extensively tested"; ~200–300 ms first audio; real-time on NVIDIA T4 / M4 Pro; **no cloning** (embedded voice prompts to reduce deepfake risk); "research and development purposes only", not recommended for commercial use — [VibeVoice realtime doc](https://raw.githubusercontent.com/microsoft/VibeVoice/refs/heads/main/docs/vibevoice-realtime-0.5b.md)

**Kani-TTS-2**
- `nineninesix/kani-tts-2-pt` Portuguese finetune exists; `pip install kani-tts-2`; RTF ~0.2, ~3 GB VRAM on RTX 5080; cloning from reference; speaker embeddings — [HF kani-tts-2-pt (snippet)](https://huggingface.co/nineninesix/kani-tts-2-pt), [PyPI kani-tts-2](https://pypi.org/project/kani-tts-2/). License and pt-BR vs pt-PT not verified.

**NeuTTS (Neuphonic)**
- Air (Apache-2.0, ~360M/552M) and Nano/2E (NeuTTS Open License 1.0); languages English, Spanish, German, French — **no Portuguese**; GGUF + llama-cpp for CPU streaming; Perth watermark — [GitHub neuphonic/neutts-air](https://github.com/neuphonic/neutts-air)

**Models without Portuguese (confirmed in-session)**
- Zonos v0.1 (Apache-2.0): en, ja, zh, fr, de; 6 GB+ VRAM; ~2x real-time on RTX 4090; Windows not officially supported — [GitHub Zyphra/Zonos](https://github.com/Zyphra/Zonos)
- MeloTTS (MIT): en, es, fr, zh, ja, ko — no pt — [MeloTTS README](https://raw.githubusercontent.com/myshell-ai/MeloTTS/main/README.md)
- Fun-CosyVoice3 (Apache-2.0 weights per secondary sources): 9 languages, no Portuguese; maintainers said no Portuguese plans for CosyVoice2 for lack of data — [CosyVoice 3 paper](https://arxiv.org/html/2505.17589v2), [HF CosyVoice2 discussion #4](https://huggingface.co/FunAudioLLM/CosyVoice2-0.5B/discussions/4)
- IndexTTS2: en/zh; IndexTTS 2.5: zh, en, ja, es, ar (Bilibili Model License) — [IndexTTS 2.5 report](https://arxiv.org/html/2601.03888v3)
- Higgs Audio v2: en, zh, de, ko; license disputed ("other"/research). Higgs TTS 3 includes Portuguese but under a "Research and Non-Commercial License" — [search summary incl. HF higgs-audio-v3 card](https://huggingface.co/bosonai/higgs-audio-v3-tts-4b), [Higgs README](https://raw.githubusercontent.com/boson-ai/higgs-audio/HEAD/README.md)

**Small pt-BR-only community models**
- tiny-broca-v2: ~4.5M params, pt-BR, 2 voices (F1, M1), 24 kHz, Apache-2.0 code/weights, CC-BY-4.0 data, aimed at local CPU — [HF tiny-broca-v2 (snippet)](https://huggingface.co/brenorb/tiny-broca-v2); also gorack/Chatterbox-TTS-Portuguese, oProfM/LuaNovaV1, Kitsune-TTS-V1 exist — [search results](https://huggingface.co/gorack/Chatterbox-TTS-Portuguese) (not evaluated).

### Inferences
- Only Kokoro, Piper, tiny-broca, Chatterbox pt-br pack and (per one user report) OmniVoice have evidence of *specifically Brazilian* accent; Qwen3-TTS, Pocket TTS, Supertonic and VibeVoice say only "Portuguese" — the accent should be tested by ear (risk of pt-PT drift).
- Kokoro's pt-BR pronunciation depends on espeak-ng G2P (misaki has no dedicated pt G2P to my knowledge), which likely explains the middling "C" grade — numbers, abbreviations and English loanwords from LLM output should be normalized before synthesis.
- License-safe for an eventual commercial/free distribution: Kokoro (Apache), Qwen3-TTS (Apache), Chatterbox (MIT, watermark), OmniVoice code (Apache; weights to verify), MeloTTS/Zonos (no pt). Piper is fine for personal use, but GPL-3.0 affects distribution if the assistant links/ships piper-tts (can be isolated as a subprocess/CLI). Non-commercial: XTTS-v2 (CPML), F5-TTS (CC-BY-NC), Fish Audio licenses, Higgs v3, VibeVoice (research only).

### Gaps
- HF model cards (Kokoro VOICES.md grades for pt voices, Piper pt_BR voice list and per-voice dataset licenses, OpenAudio S1 license, firstpixel F5 pt-br card, Pocket TTS weights license, Kani-TTS-2-pt license, OmniVoice weights license) could not be read: huggingface.co blocked in this session.
- Orpheus multilingual language list and license not stated in README; Sesame CSM and StyleTTS2 not checked in-session (background knowledge: both English-only base releases — unverified).
- No independent, methodical pt-BR MOS/listening benchmark found for any of these models; TTS Arena leaderboards are English-centric.

## Q2. Which are usable for real-time conversational speech on CPU only, and which need a GPU?

### Takeaway
CPU-only real-time pt-BR: Kokoro (82M), Piper, Pocket TTS (streaming, ~200 ms first chunk, Windows binary), Supertonic 2/3 (ONNX, very fast) and tiny-broca. Everything with cloning/voice-design quality (Qwen3-TTS, OmniVoice, Chatterbox Multilingual 500M, XTTS-v2, F5-TTS, Kani-TTS-2) realistically needs an NVIDIA GPU for conversational latency.

### Cited Findings
- Pocket TTS: ~6x real-time on 2 cores of M4; ~2.3–2.5x real-time on 4-vCPU x86 VM; ~200 ms to first chunk; streaming — [Pocket TTS README](https://raw.githubusercontent.com/kyutai-labs/pocket-tts/main/README.md)
- Supertonic 2: ~912 chars/s on M4 Pro CPU, RTF ~0.02 (ONNX) — [HF supertonic-2 (snippet)](https://huggingface.co/Supertone/supertonic-2); Supertonic 3 "runs fast on CPU" — [GitHub supertonic](https://github.com/supertone-inc/supertonic)
- Kokoro ONNX "near real-time on macOS M1" (weak claim, no x86 numbers) — [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx)
- Chatterbox: only Nano (English) is advertised for CPU (~3x real-time on 8 cores); Multilingual is 500M — [GitHub chatterbox](https://github.com/resemble-ai/chatterbox)
- Zonos: CPU "much slower and likely too slow for interactive use"; 6 GB+ VRAM — [GitHub Zonos](https://github.com/Zyphra/Zonos)
- Kani-TTS-2: ~3 GB VRAM, RTF ~0.2 on RTX 5080 — [HF kani-tts-2-pt (snippet)](https://huggingface.co/nineninesix/kani-tts-2-pt)
- F5-TTS: RTF 0.147 on a datacenter L20 GPU with PyTorch — [GitHub F5-TTS](https://github.com/SWivid/F5-TTS)
- OmniVoice on Apple M4 (MLX): ~0.6–1.1x real-time (15–25 s for 22–27 s audio), i.e., not conversational on non-NVIDIA hardware — [issue #316](https://github.com/k2-fsa/OmniVoice/issues/316); fast numbers are on H100 — [GitHub OmniVoice](https://github.com/k2-fsa/OmniVoice)
- Qwen3-TTS streaming 97 ms first packet (hardware for that number not stated; VRAM not stated) — [GitHub Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS)
- XTTS (coqui-tts fork) streaming <200 ms (GPU implied) — [idiap coqui-ai-TTS](https://github.com/idiap/coqui-ai-TTS)

### Inferences
- For an LLM assistant, sentence-level chunking (synthesize sentence N while playing N-1) makes any model with RTF < ~0.5 feel conversational; Kokoro and Piper achieve that on CPU even without native streaming.
- On a mid-range NVIDIA card (8–12 GB), Qwen3-TTS 0.6B/1.7B and Chatterbox Multilingual should fit and be real-time, but no measured consumer-GPU pt-BR numbers were found (gap). Running the assistant's local LLM on the same GPU competes for VRAM — CPU TTS avoids this.
- Windows install difficulty: easiest = Pocket TTS (standalone .exe), Supertonic/kokoro-onnx (ONNX, pip), Piper (pip, ONNX), Kokoro (pip + espeak-ng .msi); moderate = Qwen3-TTS, Chatterbox, coqui-tts (PyTorch CUDA; flash-attn on Windows is painful but optional); hard = Zonos (no official Windows), Fish/Higgs (large).

### Gaps
- No verified x86 Windows CPU RTF numbers for Kokoro pt-BR or Piper pt_BR in this session.
- VRAM requirements for Qwen3-TTS and OmniVoice not stated on READMEs.

## Q3. Which allow creating an ORIGINAL synthetic voice (design / mixing / cloning with permission), and which top 3 to recommend?

### Takeaway
Best path to a distinctive, legally clean "cinematic AI" pt-BR voice: design it from a text description with Qwen3-TTS VoiceDesign or OmniVoice voice design (no real person involved), save a clean reference clip, then reuse it via zero-shot cloning (Qwen3-TTS Base, OmniVoice, Pocket TTS, Chatterbox) — or, on CPU, blend Kokoro pt-BR voice tensors and add post-processing (EQ/reverb/subtle chorus) for the "AI" timbre. Recommended top 3: (1) Kokoro-82M pm_alex/pf_dora as the always-on CPU baseline, (2) Qwen3-TTS (VoiceDesign + Base cloning + streaming, Apache-2.0) as the GPU "premium" voice, (3) Kyutai Pocket TTS as the CPU streaming + cloning option (feed it the designed voice), with OmniVoice as the strongest alternative for voice design/pt-BR accent if its weights license checks out.

### Cited Findings
- Voice design from text: Qwen3-TTS VoiceDesign (Portuguese supported, Apache-2.0) — [GitHub Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS); OmniVoice attribute-based design (gender, age, pitch, whisper), cloned voices can be saved and reused — [GitHub OmniVoice](https://github.com/k2-fsa/OmniVoice); a pt-BR user used `instruct="female, low pitch"` successfully — [issue #316](https://github.com/k2-fsa/OmniVoice/issues/316)
- Zero-shot cloning: Qwen3-TTS Base (~3 s, transcript recommended) — [Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS); Chatterbox (~10 s, watermarked) — [chatterbox](https://github.com/resemble-ai/chatterbox); Pocket TTS (`--voice` WAV, consent required) — [Pocket TTS README](https://raw.githubusercontent.com/kyutai-labs/pocket-tts/main/README.md); XTTS-v2 (non-commercial) — [coqui-tts](https://github.com/idiap/coqui-ai-TTS); Kani-TTS-2 (reference audio, speaker embeddings) — [PyPI kani-tts-2](https://pypi.org/project/kani-tts-2/)
- No cloning: Kokoro (preset `.pt` style tensors) — [kokoro](https://github.com/hexgrad/kokoro); Piper (fixed voices; would require fine-tuning); VibeVoice-Realtime (deliberately none) — [VibeVoice doc](https://raw.githubusercontent.com/microsoft/VibeVoice/refs/heads/main/docs/vibevoice-realtime-0.5b.md); Supertonic open weights (cloning only hosted; Voice Builder ended 2026-08-31) — [supertonic](https://github.com/supertone-inc/supertonic)
- Emotion/expressiveness controls: Chatterbox `exaggeration`/`cfg_weight` — [chatterbox](https://github.com/resemble-ai/chatterbox); Zonos emotion vector (no pt) — [Zonos](https://github.com/Zyphra/Zonos); Fish S2/Drama inline tags (restrictive license) — [fish-speech](https://github.com/fishaudio/fish-speech); Qwen3-TTS instruction-driven style (VoiceDesign) — [Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS)
- Ethics/legal: Pocket TTS lists cloning without explicit lawful consent as prohibited use — [Pocket TTS README](https://raw.githubusercontent.com/kyutai-labs/pocket-tts/main/README.md); VibeVoice withholds cloning to reduce deepfake risk — [VibeVoice doc](https://raw.githubusercontent.com/microsoft/VibeVoice/refs/heads/main/docs/vibevoice-realtime-0.5b.md); Chatterbox and NeuTTS watermark all output (Perth) — [chatterbox](https://github.com/resemble-ai/chatterbox), [neutts-air](https://github.com/neuphonic/neutts-air)

### Inferences
- Ranking for "free, local pt-BR assistant voice with cinematic AI character" (my synthesis):
  1. **Kokoro-82M** — native pt-BR presets, Apache-2.0, CPU real-time, tiny; weak point: average pt-BR prosody, no cloning/emotion. Voice blending (averaging style tensors, e.g., pm_alex + pm_santa) is a community technique (not documented in the official README — unverified) to get a non-stock timbre. Pair with audio FX for the "AI" character.
  2. **Qwen3-TTS (0.6B/1.7B)** — Apache-2.0, Portuguese, VoiceDesign to invent an original voice by description ("voz masculina grave, calma, tom de IA cinematográfica..."), 3 s cloning for consistency, 97 ms streaming; needs NVIDIA GPU; pt-BR accent must be verified by ear (one user still preferred OmniVoice).
  3. **Kyutai Pocket TTS** — CPU streaming (~200 ms), Windows binary, Portuguese voice "rafael" plus consent-based cloning so the designed voice can run on CPU; caveats: one Portuguese voice of unspecified variant, weights license to verify.
  - Strong alternates: **OmniVoice** (best reported pt-BR accent + voice design; weights license and streaming unverified; slow without NVIDIA); **Chatterbox Multilingual pt-br pack** (MIT, emotion exaggeration, cloning; but retired Aug 2026, watermarked, GPU); **Piper pt_BR-faber-medium** (rock-solid CPU fallback; GPL-3.0; robotic/flat).
- Avoid for this use: XTTS-v2 (non-commercial CPML, dead vendor), F5-TTS pt-br (CC-BY-NC, stale), Fish/OpenAudio (restrictive licenses, heavy), Zonos/MeloTTS/CosyVoice3/IndexTTS2/NeuTTS (no Portuguese), VibeVoice (research-only, Portuguese experimental, no cloning).
- Legal: create the voice via text-description design or from a self-recorded/consenting speaker; never clone actors or the voice of a fictional AI from films (e.g., dubbing actors of J.A.R.V.I.S./F.R.I.D.A.Y. in pt-BR) — personality/publicity and voice rights apply (Brazilian law treats voice as a personality right; no source checked in-session — flag for verification).

### Gaps
- No side-by-side pt-BR listening test across Kokoro / Qwen3-TTS / Pocket TTS / OmniVoice / Chatterbox pt-br beyond one user report.
- Whether Qwen3-TTS VoiceDesign keeps a Brazilian (vs European) accent when prompted in Portuguese is untested in sources found.
- Brazilian legal specifics on synthetic voice/voice rights not researched here.
