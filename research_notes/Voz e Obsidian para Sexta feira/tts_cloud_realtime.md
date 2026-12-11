# Cloud TTS APIs and native speech-to-speech / realtime voice models for pt-BR (state as of December 2026)

Research date: 2026-12-11. Method note: this session's network only allowed fetching cloud.google.com and github.com directly. azure.microsoft.com, ai.google.dev, platform/developers.openai.com, elevenlabs.io and aws.amazon.com were blocked for direct fetch, so the figures for those vendors come from search-engine snippets of the official pages plus third-party 2026 pricing blogs. These are flagged as lower confidence. Model names seen in Dec 2026 sources (e.g. "Gemini 3.8 Flash TTS", "gpt-realtime-2.1", "Gemini 4 Live") are newer than the assistant's training data. They are reported as found, not independently verified.

Usage assumption for "is it free?": ~50-200 short replies/day, ~10-30k characters/day, which is roughly 300k-900k characters/month. In audio time, at ~15 characters/second of spoken pt-BR (an estimate), that is ~11-33 min/day, or ~330-1000 min/month.

## Q1. Cloud TTS options for pt-BR: voices, free tier, pricing, streaming, customization, ToS, reliability

### Takeaway
Within the target volume, Google Cloud TTS (Neural2/Chirp 3 HD at 1M characters/month free, Standard/WaveNet at 4M) and Microsoft Azure F0 (0.5M neural characters/month) are the only official, ToS-clean free options with good pt-BR neural voices. Azure F0 covers only the low end (~16k characters/day). The edge-tts package is free and has the same Microsoft pt-BR voices, but it is unofficial. It broke globally with HTTP 403 errors in October 2026 and works again only on newer releases, so it is a fragile choice. ElevenLabs and Cartesia free plans (10k and 20k credits/month) are far too small and non-commercial. Gemini API TTS has a rate-limited free tier, but on that tier Google may use your inputs to improve its products.

### Cited Findings

**Microsoft Azure AI Speech**
- F0 (free) tier: Neural text to speech is "0.5 million characters free per month", billed per character — [Azure Speech pricing (search snippet)](https://azure.microsoft.com/en-us/pricing/details/speech/)
- A footnote says the free allowance covers real-time and batch synthesis with "prebuilt non-HD and non-AOAI neural voices". HD voices, Azure OpenAI voices, Custom Neural Voice and Personal Voice are excluded. The exact tie to the 0.5M figure was not visible in the snippet. — [Azure Speech pricing (search snippet)](https://azure.microsoft.com/en-gb/pricing/details/speech/?cdn=disable)
- Neural HD has a separate per-1M-character rate, but the figure rendered as "$-" in the snippets, so it could not be read — [Azure Speech pricing (search snippet)](https://azure.microsoft.com/en-in/pricing/details/speech)
- pt-BR neural voices include pt-BR-FranciscaNeural, pt-BR-AntonioNeural, pt-BR-ThalitaMultilingualNeural, pt-BR-MacerioMultilingualNeural, plus about 17 more single-language voices (Brenda, Donato, Yara, etc.) — [SignalWire Azure voice list](https://docs.signalwire.com/voice/tts/azure); [json2video Azure Portuguese voices](https://json2video.com/ai-voices/azure/languages/portuguese/)
- Francisca was the first pt-BR neural voice (announced 2020) — [Microsoft Tech Community](https://techcommunity.microsoft.com/t5/azure-ai/cognitive-services-adds-brazilian-portuguese-to-neural-text-to/ba-p/1210471)
- A Microsoft Q&A thread reports that the Thalita multilingual voice's sound changed because Microsoft updated the underlying model. It says Azure has no version pinning for standard or multilingual neural voices. This is a reliability and consistency caveat. — [Microsoft Q&A "change in tts voice"](https://learn.microsoft.com/en-us/answers/questions/5771581/change-in-tts-voice)

**edge-tts (unofficial; uses Microsoft Edge's Read Aloud service)**
- Python library and CLI (`edge-tts`, `edge-playback`). Voices are listed with `--list-voices`. Examples cover async usage and streaming. Custom SSML is not supported: "the service only accepts the SSML that Microsoft Edge itself generates". The repo ships gpl-3.0.txt, and the README has no Microsoft ToS or affiliation disclaimer. — [rany2/edge-tts README](https://github.com/rany2/edge-tts)
- Since October 2026, Microsoft's `speech.platform.bing.com` host has returned HTTP 403 for edge-tts in many countries (US from Oct 12, 2026). Edge 155 synthesizes through `api.msedgeservices.com` instead. PR #491 (opened Oct 12) was closed on Oct 13, 2026 as "Superseded by #492", which adds Sec-MS-GEC v2 token support and was merged. — [edge-tts PR #491](https://github.com/rany2/edge-tts/pull/491)
- Downstream projects report that edge-tts 7.2.7 (v1 Sec-MS-GEC tokens) 403s on every synthesis after Microsoft's rotation, and that 7.3.0/7.3.1 fix it. One report says 7.2.8 still failed. — [hermes-agent issue #137944](https://github.com/NousResearch/hermes-agent/issues/137944); [hermes-agent PR #140896](https://github.com/NousResearch/hermes-agent/pull/140896); [hermes-agent issue #140990](https://github.com/NousResearch/hermes-agent/issues/140990)
- Other projects still reported 403s from edge-tts in late 2026 — [humux issue #327](https://github.com/mattmezza/humux/issues/327); [podcaststudiohub issue #616](https://github.com/frankbria/podcaststudiohub/issues/616); [wyoming_openai issue #139](https://github.com/roryeckel/wyoming_openai/issues/139)
- edge-tts issue documentation notes that Microsoft applies IP-level filtering and anti-abuse heuristics, so datacenter IPs and VPNs can trigger 403s — [zread summary of edge-tts issues](https://zread.ai/rany2/edge-tts/5-issues-and-feedback)

**Google Cloud Text-to-Speech** (pricing page fetched directly on 2026-12-11; the page shows no last-updated date)
- Free tier per month: Standard 0-4M characters; WaveNet 0-4M; Neural2 0-1M; Studio 0-1M; Chirp 3 HD 0-1M. Instant custom voice and Gemini-TTS have no free tier. — [Google Cloud TTS pricing](https://cloud.google.com/text-to-speech/pricing)
- Paid per 1M characters: Standard $4; WaveNet $4; Neural2 $16; Studio $160; Chirp 3 HD $30; Instant custom voice $60 — [Google Cloud TTS pricing](https://cloud.google.com/text-to-speech/pricing)
- Gemini-TTS on Cloud is billed per token, with 25 audio tokens per second of audio. Per 1M tokens (text input / audio output): Gemini 3.8 Flash TTS (Preview) $0.50 / $9.00 through Dec 31, 2026, then $1.00 / $18.00 from Jan 1, 2027; Gemini 3.8 Flash-Lite TTS $0.50 / $6.00, then $1.00 / $12.00; Gemini 3.1 Flash TTS $1.00 / $20.00; Gemini 2.5 Flash TTS $0.50 / $10.00; Gemini 2.5 Pro TTS $1.00 / $20.00 — [Google Cloud TTS pricing](https://cloud.google.com/text-to-speech/pricing)

**Gemini API (AI Studio) TTS**
- Several 2026 sources say Gemini 3.8 Flash TTS and Flash-Lite TTS are "free of charge" on the Gemini API free tier, subject to rate limits. They warn that on the free tier Google may use your text to improve its products. No TTS-specific free quota (minutes or tokens) is published. — [eesel.ai](https://www.eesel.ai/blog/gemini-3-8-flash-tts-pricing); [projedefteri](https://projedefteri.com/en/blog/is-gemini-3-8-tts-free/); [aitoolanalysis](https://aitoolanalysis.com/google-ai-studio-text-to-speech-review/)
- Paid Flash TTS: $0.50 text input / $9.00 audio output per 1M tokens (Batch/Flex $0.25 / $4.50). Rates double on Jan 1, 2027. — [eesel.ai](https://www.eesel.ai/blog/gemini-3-8-flash-tts-pricing); consistent with [Google Cloud TTS pricing](https://cloud.google.com/text-to-speech/pricing)
- One article covers "Gemini 3.1 Flash TTS Preview" at $1 / $20 per 1M tokens, with a free tier — [invideo](https://invideo.io/blog/gemini-tts-ai-voice/)

**OpenAI TTS**
- gpt-4o-mini-tts: text input $0.60 per 1M tokens, audio output $12.00 per 1M tokens. No per-minute figure was found in the 2026 snippets. — [OpenAI gpt-4o-mini-tts model page (search snippet)](https://developers.openai.com/api/docs/models/gpt-4o-mini-tts)

**Amazon Polly**
- Per 1M characters: Standard $4, Neural $16, Long-Form $100, Generative $30 (checked November 2026 by the source) — [texttolab](https://texttolab.com/blog/amazon-polly-pricing); [cartesia.ai Polly overview](https://www.cartesia.ai/learn/top-amazon-polly-alternatives)
- Generative voices get a 100k characters/month free tier for the first 12 months. Sources disagree on whether the Standard free tier (5M characters/month) has an end date. Since July 15, 2025, new AWS customers can get up to $200 in Free Tier credits that apply to Polly. — [texttolab](https://texttolab.com/blog/amazon-polly-pricing); [speechactors](https://speechactors.com/article/amazon-polly-pricing-and-plans); [apio](https://apio.sh/apis/amazon-polly)

**ElevenLabs**
- Free plan: 10,000 credits/month with no rollover. Sources conflict on terms: some say non-commercial use with attribution, others say the free tier has no commercial license at all. Starter costs $5 or $6/month depending on the source and is the minimum plan with a commercial license. — [dev.to techsifted](https://dev.to/techsifted/elevenlabs-pricing-2026-plans-credits-and-api-costs-explained-1549); [bigvu](https://bigvu.tv/blog/elevenlabs-pricing-2026-plans-credits-commercial-rights-api-costs/); [dupple](https://dupple.com/learn/is-elevenlabs-free)
- Eleven Flash is described as about 75 ms latency, the fastest and cheapest model. Flash costs 0.5-1 credit per character depending on plan. — [smallest.ai](https://smallest.ai/blog/elevenlabs-pricing-plans-cost-what-you-get-in-2026); [ElevenLabs billing docs (search snippet)](https://elevenlabs.io/docs/overview/administration/billing)

**Cartesia**
- Free plan: $0 for 20K credits/month with no time limit, plus $1 of voice-agent usage. No commercial license on the free plan. Pro costs about $4-5/month, Startup $49, Scale $299 (sources vary). — [dupple](https://dupple.com/learn/cartesia-pricing); [cloudtalk (updated May 21, 2026)](https://www.cloudtalk.io/blog/cartesia-pricing/); [cekura](https://www.cekura.ai/blogs/cartesia-pricing)
- Sonic 3.5 is said to cover 42 languages with ten-second voice cloning. Another source cites Sonic-3.6 at sub-90 ms across 44 languages. Neither names Portuguese explicitly. — [invideo](https://invideo.io/blog/cartesia-sonic-ai-voice/); [cloudtalk](https://www.cloudtalk.io/blog/cartesia-pricing/)

### Inferences
- **Volume fit** at 300k-900k characters/month:
  - Google Cloud TTS free tier covers the whole range on Neural2 or Chirp 3 HD (1M/month) and has wide headroom on WaveNet/Standard (4M/month).
  - Azure F0 (0.5M) covers only ~16k characters/day. Heavy days would exceed it, and F0 requests are rejected or throttled rather than billed (F0 behavior from prior knowledge; not verified this session).
  - ElevenLabs (10k credits, i.e. ~10-20k characters/month) and Cartesia (20k credits) run out in about one day.
  - Polly is free only within the 12-month or new-account windows, apart from the possibly permanent Standard tier, and Standard voices are low quality.
- **Gemini TTS paid cost** at this volume: ~11-33 min/day of audio is ~16k-50k audio tokens/day, or ~0.5-1.5M tokens/month. That is ~$4.50-13.50/month at the 2026 Flash rate and roughly double from Jan 2027. The free tier may cover it, but rate limits and the "data used to improve products" clause apply.
- **OpenAI gpt-4o-mini-tts** at $12/1M audio tokens is likely ~$10-20/month at the upper volume. This is an estimate: no per-minute figure or OpenAI audio-token-per-second ratio was found in-session. OpenAI has no free API tier.
- **Recommended setup for "free, ToS-clean, good pt-BR":**
  - Primary: Google Cloud TTS Chirp 3 HD or Neural2 with streaming, inside the 1M free characters, with a budget alert set to $0. Google Cloud billing requires a billing account, usually with a credit card, which is a friction point for this user.
  - Alternative: Azure F0 with Francisca/Thalita/Antonio, which keeps the same voices as edge-tts, plus a fallback when the monthly quota runs out.
  - edge-tts: acceptable as a hobby/dev fallback only. It breaks whenever Microsoft rotates tokens or endpoints, needs version pinning to the newest release (≥7.3.x), and has no official license to use the service.
- A local TTS fallback (Piper/Kokoro/XTTS etc., covered by other researchers) would remove all quota and ToS risk.

### Gaps
- **Azure:** paid rates (Neural, Neural HD, Custom Neural Voice, Personal Voice), whether F0 needs a credit card, and the exact list of HD/Dragon pt-BR voices could not be read from official pages (azure.microsoft.com was blocked). From pre-2026 knowledge (unverified): Neural ~$15-16/1M characters; Azure account signup requires a card, but F0 itself is not billed.
- **Azure voice customization:** Custom Neural Voice / Personal Voice are gated (limited-access application). Not re-verified in 2026.
- **Google Chirp 3 HD:** pt-BR voice names, streaming support and the exact free-tier ToS were not confirmed. The docs page redirected to docs.cloud.google.com and was not refetched. Prior knowledge says Chirp 3 HD has pt-BR voices with star names (e.g. "pt-BR-Chirp3-HD-Achernar") and supports streaming synthesis. Verify.
- **Gemini API:** no official ai.google.dev page was readable. The free-tier RPM/RPD limits for TTS models and the exact current model IDs are unverified. Model naming (2.5 / 3.1 / 3.8) is inconsistent across sources.
- **OpenAI:** tts-1 and tts-1-hd 2026 prices were not found. pt-BR quality of the OpenAI voices (alloy, marin, cedar, etc.) is not documented per language.
- **Amazon Polly:** current pt-BR voice list by engine (Camila, Vitória, Thiago; which have neural or generative versions) was not verified in-session.
- **ElevenLabs:** exact Voice Design and cloning restrictions on the free plan (prior knowledge: instant cloning needs a paid plan), pt-BR voice library and v3 credit cost were not verified. The commercial and attribution terms conflict between sources.
- **Cartesia:** Portuguese support not confirmed by name.
- **PlayHT:** no current data found. Its 2026 status is unknown.

## Q2. Native speech-to-speech / realtime models with pt-BR support (cloud and open-weight)

### Takeaway
The cloud realtime options with documented Portuguese or multilingual support are Gemini Live (native audio, with a free tier on the Gemini API), Amazon Nova 2 Sonic (Portuguese explicitly added), and OpenAI gpt-realtime (multilingual, no free tier, and expensive at $64/1M output audio tokens for the flagship). Among open-weight models, Qwen3-Omni is the only one found that explicitly supports Portuguese speech output. It needs about 79 GB of VRAM in BF16, so it is not practical on a typical Windows desktop. MiniCPM-o's speech covers only English and Chinese, and Kyutai Unmute is a cascaded STT+LLM+TTS system, not true end-to-end. For this assistant, a realtime model would replace the user's own LLM and tool-calling stack, so a text LLM + streaming TTS pipeline remains the more controllable choice.

### Cited Findings
- **OpenAI:**
  - gpt-realtime-2.1: audio $32.00 input / $64.00 output per 1M tokens ($0.40 cached input).
  - gpt-realtime-2.1-mini: audio $10.00 / $20.00 per 1M tokens.
  - The older gpt-realtime model page also lists $32 / $64.
  - The pricing page also lists "gpt-live-1" at $0.05/min active and $0.02/min standby.
  - Sources: [OpenAI pricing (search snippet)](https://developers.openai.com/api/docs/pricing); [gpt-realtime model page (search snippet)](https://developers.openai.com/api/docs/models/gpt-realtime); [gpt-realtime-mini (search snippet)](https://developers.openai.com/api/docs/models/gpt-realtime-mini)
- **Gemini Live API:** Google's pricing page lists native-audio Live models as "Free of charge" for input and output on the free tier. Free-tier content is used to improve Google's products. One source cites 65,000 tokens/min on the free tier. Paid rates per third parties are ~$3/1M audio input tokens (~$0.005/min) and ~$12/1M audio output tokens (~$0.018/min). Model names conflict across sources ("Gemini 4 Live", "Gemini 3.8 Live", "Gemini 2.5 Flash Native Audio"). — [Gemini API pricing (search snippet)](https://ai.google.dev/gemini-api/docs/pricing); [toolcolumn](https://www.toolcolumn.com/learn/gemini-4-live-api-pricing-and-limits); [projedefteri](https://projedefteri.com/en/blog/gemini-3-8-live-api/); [zentor](https://zentor.ai/blog/gemini-3-8-live-pricing)
- **Amazon Nova 2 Sonic:** "Beyond the original English, French, Italian, German, and Spanish languages, Nova 2 Sonic now supports Portuguese and Hindi." Bedrock model ID amazon.nova-2-sonic-v1:0, in us-east-1, us-west-2 and ap-northeast-1. No per-minute price was found; AWS points to Bedrock pricing. A "Nova 2.5 Sonic" model card also exists. — [AWS News Blog](https://aws.amazon.com/blogs/aws/introducing-amazon-nova-2-sonic-next-generation-speech-to-speech-model-for-conversational-ai); [AWS What's New Dec 2025](https://aws.amazon.com/about-aws/whats-new/2025/12/amazon-nova-2-sonic-real-time-conversational-ai); [Nova 2.5 Sonic model card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-2-5-sonic.md)
- **Qwen3-Omni (Alibaba, Apache-2.0):**
  - Speech output in 10 languages, including Portuguese.
  - Only size: 30B-A3B (Instruct, Thinking, Captioner).
  - Minimum GPU memory (BF16): 78.85 GB for Instruct on a 15 s clip; `disable_talker()` saves ~10 GB.
  - The README warns that Transformers inference is slow and recommends vLLM or the DashScope API (Qwen3-Omni-Flash) for low latency.
  - Sources: [QwenLM/Qwen3-Omni GitHub](https://github.com/QwenLM/Qwen3-Omni); [Qwen3-Omni Technical Report](https://arxiv.org/abs/2509.17765)
- **Open-weight comparison (2026):** Qwen3-Omni speech input covers 19 languages and output 10, at ~79 GB and ~234 ms claimed latency. MiniCPM-o 4.5 speech is English and Chinese only and needs ~12 GB NVIDIA. Kyutai Moshi is full-duplex, and its language coverage was not listed. Kyutai Unmute is cascaded (Kyutai STT + any vLLM text model + Kyutai TTS). Kyutai Hibiki-Zero translates Portuguese into English and is not conversational. — [vdf.ai comparison](https://vdf.ai/blog/open-source-speech-to-speech-models/)

### Inferences
- **Cost at ~330-1000 output minutes/month:**
  - Gemini Live paid would be ~$6-18/month for output alone, plus input audio. The free tier could cover it but trains on the data.
  - OpenAI gpt-realtime flagship is several times more expensive. The figure is not computed exactly because the audio tokens/second ratio was not found.
- **Pros of native speech-to-speech:** lowest latency, natural prosody, barge-in.
- **Cons for "Sexta-feira":** the model *is* the LLM, so you lose the free choice of text LLM, and memory/Obsidian/tool integration must go through the provider's function calling. Voice options are a fixed preset list with no pt-BR-specific voices. Costs are per minute (often including input audio and silence). Transcripts and behavior are harder to control. Each vendor has its own lock-in.
- Running locally on a Windows desktop with Portuguese speech-to-speech is not realistic in Dec 2026 with the models found. Qwen3-Omni needs datacenter VRAM, and the smaller omni models found lack Portuguese speech output.
- **Hybrid option:** use Gemini Live or OpenAI realtime only as an optional "conversation mode", and keep LLM + TTS as the default.

### Gaps
- Not researched in-session for Portuguese: Sesame (CSM), GLM-4-Voice, Step-Audio 2, Llama-Omni, Moshi's language list, and Unmute's TTS language list. Prior knowledge: GLM-4-Voice targets Chinese/English, and Moshi/Kyutai TTS mainly English/French. Not verified.
- Nova 2 Sonic per-minute pricing and pt-BR voice availability were not found (aws.amazon.com was blocked).
- The exact current Gemini Live model ID and whether its native-audio voices sound natural in pt-BR are not verified.
- No independent 2026 latency benchmarks for pt-BR specifically were found.

## Q3. Which options are genuinely free at personal-assistant volume (~10-30k chars/day)?

### Takeaway
Fully free and official at 300k-900k characters/month:
- **Google Cloud TTS:** Neural2 or Chirp 3 HD within 1M characters/month; WaveNet or Standard within 4M.
- **Azure F0:** only up to 0.5M characters/month, so it suits the lower end.

Free with caveats:
- **Gemini API TTS / Gemini Live free tier:** rate-limited, and data may be used to improve Google's products.
- **edge-tts:** unofficial, broke in October 2026, works with version ≥7.3.x.
- **Amazon Polly:** free only during the first 12 months or with new-account credits.

Not free at this volume: ElevenLabs, Cartesia, OpenAI TTS and OpenAI Realtime.

### Cited Findings
- Google Cloud TTS free tier: Standard and WaveNet 4M characters/month; Neural2, Studio and Chirp 3 HD 1M/month; Gemini-TTS on Cloud has no free tier — [Google Cloud TTS pricing](https://cloud.google.com/text-to-speech/pricing)
- Azure F0: 0.5M neural characters/month; HD, AOAI, Custom and Personal voices excluded — [Azure Speech pricing (search snippet)](https://azure.microsoft.com/en-us/pricing/details/speech/)
- Gemini API free tier covers Flash TTS and Live native-audio models, rate-limited, with content used to improve products — [eesel.ai](https://www.eesel.ai/blog/gemini-3-8-flash-tts-pricing); [Gemini API pricing (search snippet)](https://ai.google.dev/gemini-api/docs/pricing)
- ElevenLabs free plan has 10k credits/month — [dev.to techsifted](https://dev.to/techsifted/elevenlabs-pricing-2026-plans-credits-and-api-costs-explained-1549). Cartesia free plan has 20k credits/month — [dupple](https://dupple.com/learn/cartesia-pricing)
- Polly Generative free tier is 100k characters/month for 12 months, and new accounts get up to $200 in credits — [texttolab](https://texttolab.com/blog/amazon-polly-pricing)
- edge-tts 403 outage since October 2026, fixed by Sec-MS-GEC v2 in newer releases — [edge-tts PR #491](https://github.com/rany2/edge-tts/pull/491); [hermes-agent PR #140896](https://github.com/NousResearch/hermes-agent/pull/140896)

### Inferences
- **Suggested tiering:**
  1. Google Cloud TTS (Chirp 3 HD or Neural2 pt-BR) as the primary free cloud voice, with a budget alert.
  2. Azure F0 (Francisca/Thalita) as a secondary option, or as the primary when daily volume is low.
  3. edge-tts as a zero-setup fallback, accepting possible breakage.
  4. A local TTS as the final fallback.
- Implement a character counter per provider so the app switches providers before a free tier is exceeded.
- If privacy matters (assistant replies may contain personal notes from Obsidian), avoid the Gemini API free tier and edge-tts for sensitive content. The paid or Cloud tiers have stronger data terms (general knowledge; not verified this session).

### Gaps
- Whether Google Cloud's TTS free tier needs an active billing account with a card, and whether the new-customer $300 credit is still offered in Dec 2026: not verified in-session.
- The exact Gemini free-tier rate limits (RPD) for TTS models: not published, per one source, and not verified.
- Whether Azure F0 needs a credit card at signup in Dec 2026: not verified.
