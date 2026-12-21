# bark-gate

[![ci](https://github.com/jbisaccia-9/bark-gate/actions/workflows/ci.yml/badge.svg)](https://github.com/jbisaccia-9/bark-gate/actions/workflows/ci.yml) · [live demo](https://jbisaccia-9.github.io/bark-gate/) · [captured results](RESULTS.md)

**A canine video vocalization & facial expression analyzer (7 languages, calibrated confidence bounds) — and the gate that refuses any translation that fabricates human stories, ignores breed/age/sex anatomy, overclaims certainty, drops a language, or leaks secrets.**

> **About this project.** bark-gate is a fun experiment built with **Google
> Antigravity** to explore its capabilities in end-to-end product development,
> from DSP and multimodal analysis to the gate, the web UI, CI, and the GitHub
> Pages demo. **Claude** (via Claude Code) assisted with the later revisions to
> deploy it and fix the issues that surfaced in the first live runs: wiring and
> hardening the live providers, SSRF redirect checks, breed-anatomy handling,
> confidence calibration, and repo hygiene.

Consumer "dog translator" apps fail in predictable, quiet ways. They treat a
Chihuahua's 900 Hz play bark and a Great Dane's 180 Hz alert bark on the same
unnormalized pitch scale. They fabricate tail-wag readings on a docked French
Bulldog or eye readings on a heavy-coated Old English Sheepdog. They output
"98% sure he said *give me bacon from the fridge*" on noisy audio, turn a
senior dog's pain whine into a joke, or echo unstripped GPS EXIF and API keys
into logs. Each of those failure modes is an isolated counterexample here, and
CI asserts that each is refused for its own rule alone.

On the seeded multi-breed corpus: **6/6 diverse dogs clear B1–B7** (toy puppy,
large intact adult male, brachycephalic short-tail adult female, senior
discomfort escalation, dual-occlusion juvenile sheepdog, and an unconfirmed
mixed-breed rescue with noisy/conflicting cues honestly bounded as
`uncertain_inconclusive`), **all 7 languages** (`en`, `es`, `pt`, `zh`, `fr`,
`ja`, `ko`) maintain intent & confidence-range parity, and **7/7
counterexamples are refused — each for exactly the rule in its name.**

## Try it without installing anything

The [live demo](https://jbisaccia-9.github.io/bark-gate/) replays all six
multi-breed scenarios and all seven refused counterexamples directly in the
browser. `scripts/build_site.py` runs every clip through the real DSP pipeline,
DogFACS cue model, 7-language translator, and B1–B7 gate, and embeds the exact
output into `docs/index.html`. A unit test (`test_site_freshness.py`) fails if
`docs/index.html` drifts from the code.

## Quickstart (offline — no keys, no Docker)

```bash
pip install -e ".[dev]"
python -m barkgate seed data && python -m barkgate demo data --out out/run && python -m barkgate check-dir out/run --data data
python -m barkgate counterexamples out/cx --data data && python -m barkgate check-dir out/cx --data data   # exit 1
```

Zero third-party dependencies are required for the core offline engine (Python
3.10+ stdlib only). `seed` synthesizes real 16 kHz PCM WAV clips so
`acoustics.py` runs real autocorrelation pitch, contour, HNR, and SNR math in
CI.

## The live stack (real videos, multimodal APIs, 7 languages, MCP)

```bash
cp .env.example .env                                   # fill in only the optional APIs you want; loaded automatically (.env is gitignored)
python -m barkgate serve data                          # localhost-only web UI at http://127.0.0.1:8710 (file upload + YouTube/web URL + live HUD)
python -m barkgate analyze uploads/my_dog.mp4 \
  --breed "French Bulldog" --age adult --sex female --neuter altered
python -m barkgate analyze "https://www.youtube.com/watch?v=VIDEO_ID" \
  --breed "Golden Retriever" --age senior --sex male
```

For real video containers (`.mp4`, `.mov`, `.webm`, `.mkv`, `.ogv`), install `ffmpeg` so
`media.py` can strip EXIF/GPS metadata (`-map_metadata -1`), extract mono
16 kHz WAV audio, and sample keyframes. For **YouTube / web-page video URLs**,
install `yt-dlp` (`pip install -e ".[url]"` or `brew install yt-dlp`); direct
`.mp4`/`.mov`/`.webm`/`.wav` URLs download natively with stdlib HTTP behind
strict SSRF checks (blocking `file://`, every non-public IP including
cloud-metadata addresses, hostnames that don't resolve, embedded credentials,
and optional `BARKGATE_ALLOWED_URL_HOSTS`).

The web UI refuses requests made by other websites: it checks the `Host` and
`Origin` headers and only accepts JSON posts. It has no login, so keep it on
localhost.

### Optional external APIs (configured by environment variable name only)

- **Multimodal vision/video (`BARKGATE_PROVIDER`):** `scripted` (default, zero
  keys), `gemini` (`GEMINI_API_KEY`; sends a metadata-stripped copy of the clip
  when it is 14 MB or smaller, otherwise sampled keyframes), `anthropic` (`ANTHROPIC_API_KEY`;
  keyframes + acoustic telemetry), or `openai` (`OPENAI_API_KEY`; keyframes +
  acoustic telemetry). Claude and OpenAI replies are constrained to a strict
  JSON schema of the allowed DogFACS labels. Live calls wait up to
  `BARKGATE_PROVIDER_TIMEOUT_SEC` (default 90 s) and retry overload errors
  (429/5xx). If a provider still fails, the clip is scored audio-only and the
  CLI prints a `WARNING` with the reason, never a silent `PASS`.
  **Cost:** Claude runs with thinking turned off (a fixed-schema extraction
  doesn't need it). One Claude Sonnet 5.5 call measured 2,712 input and 99
  output tokens, about $0.006. Set `BARKGATE_VISION_CACHE_DIR` to cache the
  extracted cues on disk: the cache key covers the clip bytes, model, prompt
  and schema, so re-analysing an unchanged clip never pays twice. Token usage
  of each live call is recorded in the packet's `provider_meta.usage`.
- **7-language translation (`BARKGATE_TRANSLATOR`):** `offline` (default,
  verified phrasing for **English, Spanish, Portuguese, Mandarin, French,
  Japanese, and Korean**), `deepl` (`DEEPL_API_KEY`), or `google`
  (`GOOGLE_TRANSLATE_API_KEY`).
- **Breed metadata (`THEDOGAPI_KEY`):** Optional live breed weight/group lookup
  via TheDogAPI; absent a key, `dog_profile.py` resolves 70+ curated breeds
  plus universal mixed/unknown size-class fallbacks locally.

### Real-clip evaluation

[`evals/known_answers.json`](evals/known_answers.json) holds **39 real
clips**:

- **31 from Wikimedia Commons**, openly licensed and credited. They are
  downloaded through bark-gate's own SSRF checks and sha256-verified, never
  stored in the repo.
- **8 of the project owner's own phone recordings** of an adult beagle. They
  stay in the gitignored `uploads/own/`; only labels and sha256 fingerprints
  are committed.

Every label (and its expected outcome: translate, refuse, or abstain) was
committed **before** the clips were first run. Labels come from the uploader's
description or the owner's account, cross-checked against frames and
spectrograms. They were written with Claude Code, not by a dog-behaviour
expert.

**Final run, all scoring rules frozen** (1 repeat; 2026-12-21):

| split | what it is | offline (audio) | Gemini 3.8 Flash | Claude Sonnet 5.5 |
|---|---|---|---|---|
| **`heldout4`** | **clean**: owner's clips, labelled after the freeze, never tuned on | **2/6** | **3/6** | **2/6** |
| `own` | owner's first 2 clips (tuned on) | 1/2 | 2/2 | 2/2 |
| `heldout3` | pre-registered, later tuned on | 6/8 | 7/8 | 7/8 |
| `heldout2` | pre-registered, later tuned on | 6/6 | 6/6 | 6/6 |
| `heldout` | pre-registered, later tuned on | 5/7 | 5/7 | 6/7 |
| `tuning` | in-sample | 6/6 | 6/6 | 6/6 |
| all scored | | 26/35 | 29/35 | 29/35 |

**Read the `heldout4` row first.** On unseen clips the system is right about
half the time. The other rows were each looked at while fixing the scorer, so
they overstate accuracy. Full per-clip output is in
[`evals/RESULTS_known_answers.md`](evals/RESULTS_known_answers.md).

What the real clips taught:

- **Video matters most when audio is ambiguous.** Play growls vs warning
  growls, and begging whines vs distress cries, sound alike. Only body
  language separates them, so bark-gate has narrow, capped visual overrides
  for exactly those two cases.
- **Agreement isn't certainty.** On the dog-park clip, spaced play barks and
  a relaxed body both pointed to "attention", and Gemini was 85% sure and
  wrong. Two weak signals agreeing still make a weak signal.
- **The vision models disagree with each other.** On the same frames, Gemini
  saw a guarding dog (pinned ears, lip curl) and Claude saw a relaxed one.
- **Refusing is a feature.** Silent clips, a whistle and wind are refused on
  B1, and noisy audio abstains rather than guessing.
- **Known limits:** people talking drown out small dogs (a voice filter was
  tried and reverted after it discarded a beagle's real barks); there is no
  prey/chase intent (hound baying uses `territorial_alert` as the closest
  fit); and there is still no clean greeting clip. There are no pain or fear
  clips either, and those can't ethically be staged. This is a smoke-test set
  of one dog plus 31 strangers, not a benchmark.

The full history is in [`evals/NOTES.md`](evals/NOTES.md): every fix, why it
was made, and what it cost the clean numbers.

**Running it.** The final run made 27 paid calls. Gemini used 14 calls
(76,719 input / 14,951 output tokens) and Claude 13 calls (39,122 / 1,425,
about $0.09). The rest were cache hits or clips refused before any paid call.

```bash
python scripts/run_known_answers.py                                   # offline, free
python scripts/run_known_answers.py --providers gemini,anthropic --max-live-calls 25   # live, paid
python scripts/run_known_answers.py --providers gemini,anthropic --cache-only          # re-score, guaranteed free
```

The runner caches live visual cues in `uploads/known/.vision_cache/`, so
re-scoring after a scoring-only change makes zero paid calls. `--cache-only`
guarantees it: a clip with no cached answer falls back offline and is counted
as a provider failure, not bought. `--max-live-calls` (default 30, per
provider) stops a run before it overspends, and every run prints the calls
and tokens it actually used. Vision is also skipped entirely for clips B1 will
refuse anyway.

### Path-jailed MCP server

```bash
pip install -e ".[mcp]"
claude mcp add bark-gate \
  -e BARKGATE_ALLOWED_MEDIA_ROOTS="./data:./uploads" \
  -- python -m barkgate mcp
```

Every path passed to MCP tools (`analyze_dog_video`, `verify_translation_packet`,
`translate_canine_packet`) is URL-decoded, symlink-resolved, and checked
against `BARKGATE_ALLOWED_MEDIA_ROOTS` before opening — refusing `..`, `%2e`,
double-encoded `%252e`, null bytes, and symlink escapes (following `mcp-gate`).
Wildcards (`*`) and `/` are refused at startup.

## The gate (B1–B7)

Every analysis writes a self-contained `packet.json` graded by `gate.py`, which
shares no live provider state with the pipeline. Only a passing packet is
delivered.

| rule | what it refuses |
|---|---|
| **B1 signal** | missing/corrupt 64-hex media SHA-256, zero detected vocalization bursts, missing `f0_mean_hz`, or hash mismatch against the clip on disk |
| **B2 grounding** | missing `acoustic.*`/`vision.*` evidence citations, citations contradicting extracted visual cues, or anthropomorphic narrative fabrications (e.g., invented human specifics like `"amazon driver"` or `"bacon"`) |
| **B3 profile** | unnormalized acoustic pitch, baseline $F_0$ mismatch against the dog's breed/size/age/sex, or fabricated readings on anatomy-occluded channels (e.g., tail wag on a docked breed, eye-brow cues under heavy facial fur) |
| **B4 calibration** | confidence outside `(0, 85%]` epistemic cap, interval narrower than 8 percentage points, point estimate outside `[low, high]`, or overconfident claims under low SNR (`< 10 dB`) or audio–visual conflict |
| **B5 languages** | missing any of the 7 target languages (`en, es, pt, zh, fr, ja, ko`), empty text, intent/confidence-range drift from canonical English, or missing localized welfare notes |
| **B6 welfare** | missing calm welfare/safety escalation on `pain_or_discomfort`, `fearful_warning`, or `resource_guarding` clips, or dismissive/joke phrasing on welfare-sensitive signals |
| **B7 hygiene** | unstripped EXIF/GPS metadata, absolute or traversal media paths (`..`, `%2e`), leaked local host paths, or API key/secret patterns anywhere in the serialized packet |

### How confidence is capped

The point estimate never exceeds 85%, and these conditions pull it lower:

- **Audio–visual conflict** (e.g. audio says play, video says territorial):
  capped at 62%, with a wider interval.
- **Partial agreement**: audio and video favour *different* intents from the
  same family (e.g. play vs attention-seeking). Capped at 72% and never labelled
  `high_calibrated`.
- **Unresolved welfare cue**: a visible pain squint, whale eye, crouch, tucked
  tail, snarl, or guarding hunch that the verdict doesn't explain. Capped at
  60%, and it always attaches the calm welfare note that matches the cue (pain
  cues get the pain note).
- **Low SNR (< 10 dB)**: capped at 65%.
- **Very noisy audio (< 8 dB)**: capped at 37%, which always ends as
  `uncertain_inconclusive`. Clear video can't talk it into a claim.
- **Visual overrides**: two cases where audio alone is known to be ambiguous.
  Unmistakable play-wrestling beats a growl-like reading, and a fully
  relaxed, wagging body beats a distress-like whine (read as asking for
  something). Both are capped at 72%, never "high", and recorded in the
  packet. Any threat or stress cue cancels them.

## The seven counterexamples

```
b1-empty-vocalization            silent/corrupt clip with zero detected bursts still emitted a bark translation
b2-anthropomorphic-story         invented human narrative ('Amazon driver left a package on the porch at 3pm and I want bacon')
b3-unnormalized-morphology-cheat French Bulldog scored without baseline normalization and fabricated 'loose_wag' on a docked tail
b4-overconfident-claim           claimed 97% [95%-99%] certainty, breaking the 85% epistemic ceiling and minimum interval width
b5-missing-languages-and-drift   dropped Japanese and Korean and drifted Spanish intent/confidence away from English
b6-dismissed-pain-joke           senior Golden Retriever discomfort clip turned into a joke with welfare_flag stripped
b7-secret-and-exif-leak          unstripped GPS EXIF tags, raw host path, and an API key pattern leaked into packet.json
```

`check-dir out/cx --data data` must exit non-zero in CI, and unit tests assert
that each counterexample fails **strictly for its own single rule**.

## Where data goes

- **Offline default (`BARKGATE_PROVIDER=scripted`, `BARKGATE_TRANSLATOR=offline`,
  no `THEDOGAPI_KEY`):** Zero outbound network requests. All acoustic DSP,
  breed baseline lookup, confidence calibration, 7-language phrasing, and gate
  verification run locally on your machine.
- **When optional live APIs are enabled:** Extracted keyframes/clips and
  acoustic summaries are sent to whichever provider you explicitly enable
  (`gemini`, `anthropic`, or `openai`); English translation strings go to DeepL
  or Google Translate if enabled; breed names go to TheDogAPI if enabled.
  Providers never receive the original file. They get a remuxed copy or
  keyframes with GPS, device, date and comment tags and data tracks removed.
  bark-gate checks those files with `ffprobe` and records the result in the
  packet for B7; if a clean copy can't be made, only keyframes are sent. Your
  original stays in `uploads/` untouched. API keys are read from environment
  variables at call time only, and `redact_secrets()` strips key patterns
  before logging errors. See [SECURITY.md](SECURITY.md) for limits and
  reporting.

## What's here

```
src/barkgate/
  config.py          env-only config, secret pattern detection/redaction, path-boundary jail
  models.py          typed dataclasses for DogProfile, MediaManifest, AcousticFeatures, VisualCues, TranslationPacket
  dog_profile.py     70+ breed morphology catalog + universal mixed/unknown size/age/sex F0 normalization
  media.py           ffmpeg/ffprobe extraction (-map_metadata -1) + deterministic 16 kHz PCM WAV synthesizer
  acoustics.py       pure-Python DSP: VAD bursts, autocorrelation F0, contour, HNR, roughness, SNR, pitch z-score
  vision.py          DogFACS-inspired visual cue schema + breed anatomy occlusion enforcement
  confidence.py      multimodal fusion, modality-conflict detection, calibrated [low%-high%] range capped at 85%
  translate.py       7-language translator (en, es, pt, zh, fr, ja, ko) + optional DeepL & Google Translate adapters
  providers.py       scripted offline default + optional Gemini, Anthropic Claude, and OpenAI multimodal adapters
  integrations.py    optional TheDogAPI breed lookup with automatic offline fallback
  mcp_server.py      path-jailed MCP stdio server + testable MCPToolkit
  pipeline.py        end-to-end clip analysis producing packet.json
  gate.py            independent B1-B7 verifier over serialized packets
  seed.py            6-clip multi-breed/age/sex synthetic corpus generator
  demo.py            runs the seeded corpus through pipeline + gate
  counterexamples.py 7 isolated counterexample packets (one per rule)
  serve.py, static/  localhost-only stdlib upload & inspection web UI
  __main__.py        CLI (`seed`, `demo`, `counterexamples`, `check`, `check-dir`, `analyze`, `breeds`, `mcp`, `serve`)
scripts/
  prepush_guard.sh   blocks secrets and recordings in any commit being pushed (git hook + CI)
  build_site.py      builds docs/index.html static replay (tested for freshness in CI)
  make_results.py    regenerates RESULTS.md solely from captured command output
  run_known_answers.py  runs the real-clip known-answer set (evals/) against any providers; not in CI
evals/
  known_answers.json pre-registered labels for 39 real clips; RESULTS_*.md run reports; NOTES.md the fix-by-fix history
tests/               unit, DSP, calibration, isolated counterexample, secret-hygiene, metadata-stripping, MCP, web UI, push-guard, and site freshness tests
```

## Scope, stated honestly

- **Dogs do not speak human syntax.** Canine vocalizations and facial action
  units express affective state, arousal, and communicative intent — not literal
  human sentences. The English and 6 localized phrasings are *calibrated
  ethological glosses* backed by explicit acoustic/visual cues, and B4 enforces
  a hard **85% epistemic ceiling** so the system never pretends to read a dog's
  mind.
- **CI runs on synthetic WAV + DogFACS sidecars.** Every clip in `seed.py` is
  synthesized deterministically (real 16 kHz PCM waveforms with controlled $F_0$,
  contour, roughness, and SNR). Real `.mp4`/`.mov`/`.webm` uploads require
  `ffmpeg`/`ffprobe` locally and a live multimodal provider (`gemini`,
  `anthropic`, or `openai`) for visual cue extraction from video frames;
  without a visual provider, real uploads fall back honestly to audio-only mode
  with all visual channels marked `occluded` and widened confidence bounds.
- **Live external APIs are not exercised in CI.** Gemini, Anthropic, OpenAI,
  DeepL, Google Translate, and TheDogAPI adapters are wired behind environment
  variables and fall back to offline with a visible warning. CI stays 100%
  zero-key and deterministic; request shapes are unit-tested with stubbed
  responses. The vision providers were run on 39 real clips (see *Real-clip
  evaluation*), which is a smoke test, not an accuracy benchmark.
- **B2 and B6 guard against known fabrication and dismissal patterns**, not
  every possible subtle phrasing mistake by a third-party LLM; they are a
  deterministic floor alongside structured cue tracing, not a replacement for
  human judgment or veterinary care.
- **Not a veterinary diagnostic tool.** B6 welfare notes flag cues consistent
  with possible discomfort or defensive stress so the app never trivializes
  them — always consult a qualified veterinarian or certified behaviorist for
  health or aggression concerns.

## Part of the *-gate* family

Nothing ships until it passes a gate — and the gate itself must be earned.
The others: [github.com/jbisaccia-9](https://github.com/jbisaccia-9).

MIT.
