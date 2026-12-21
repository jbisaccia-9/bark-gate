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
strict SSRF checks (blocking `file://`, private/loopback/cloud-metadata IPs,
embedded credentials, and optional `BARKGATE_ALLOWED_URL_HOSTS`).

### Optional external APIs (configured by environment variable name only)

- **Multimodal vision/video (`BARKGATE_PROVIDER`):** `scripted` (default, zero
  keys), `gemini` (`GEMINI_API_KEY`; sends the clip itself when it is 14 MB or
  smaller, otherwise sampled keyframes), `anthropic` (`ANTHROPIC_API_KEY`;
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

### First live run: one real clip, three providers

A 3.4 s CC BY 4.0 clip from Wikimedia Commons
([dog behind a fence](https://commons.wikimedia.org/wiki/File:Pahrump,_Nevada_-_Dog_behind_fence_says_Bark_Bark_Bark_Bark.webm))
was run through every provider. The visual cues were then re-extracted 3 times
per provider to check consistency:

| provider | reading | visual cues identical across 3 runs | avg time |
|---|---|---|---|
| offline (audio only) | play_solicitation, 57% [36–78] | n/a | ~5 s |
| `gemini-3.8-flash` (video) | **territorial_alert**, 60% [44–77] | 5/5 | ~24 s |
| `claude-sonnet-5-5` (keyframes) | **territorial_alert**, 59% [42–76] | 5/5 | ~3 s |
| `gpt-6.2-sol` (keyframes) | n/a | 3/5 | ~3 s |
| `gpt-5.4-mini` (keyframes) | attention_demand, 78% (before the calibration fix) | 2/5 | ~3 s |

Gemini and Claude agreed with each other, and with a manual look at the frames:
an alert dog standing square with its tail high. In both runs the audio still
pointed toward play, so the audio–visual conflict penalty kept confidence
moderate. That inconsistent `gpt-5.4-mini` run exposed a calibration hole, now
closed: see *How confidence is capped* below. **Recommended live setup:
`gemini`, with `anthropic` as a cross-check.**

### Known-answer clip set

[`evals/known_answers.json`](evals/known_answers.json) lists 31 real, openly
licensed Wikimedia Commons clips, each credited to its author. Every clip has
an expected outcome: the uploader's title or description, cross-checked
against six sampled frames (labels written with Claude Code, not by a dog
behaviour expert). Two are "must refuse" cases: a video
with no audio track, and a puppy that never vocalizes. Both must be refused on
B1, not translated from body language. The videos are not stored here.
`scripts/run_known_answers.py` downloads them through bark-gate's own SSRF
checks, verifies their sha256, and writes
[`evals/RESULTS_known_answers.md`](evals/RESULTS_known_answers.md).

Results, 2 repeats per clip, 6 scored clips:

| provider | first run | after the audio-scorer fix |
|---|---|---|
| offline (audio only) | 4/12 (the two refusals only) | 12/12 |
| `gemini-3.8-flash` | 8/12 | 12/12 |
| `claude-sonnet-5-5` | 8/12 | 12/12 |

What the first run showed:

- The audio-only scorer got 0 of 4 real barks right.
- Real barks sit 3–8 standard deviations above the breed pitch baselines,
  which were built for synthetic clips. The "pain yelp" rule fired on almost
  any high-pitched bark.
- Rising pitch counted as play even on harsh alarm barks.
- There was no rule for harsh, rapid, repeated barking at normal pitch, and
  none for tonal whimpering.

The fixes: pain-yelp evidence now needs an isolated, tonal cry; play from a
rising contour needs a tonal sound; and there are new rules for harsh
repeated barking (alert) and whimpering (distress or attention). Seeded
results are unchanged.

**Read 12/12 with care. It is in-sample:** the rules were fixed after
looking at these same clips, so a perfect score on them is expected, not a
measure of accuracy.

#### Held-out clips: the honest number

Eight more Commons clips were added as a `heldout` split. Their labels were
written from the title, description, frames and a spectrogram, and
[committed](evals/known_answers.json) *before* bark-gate ran on them. Three
are real barking or play; three have no barks at all (dogs snoring, a dog
panting, a dog chewing a treat), plus a sled run with only wind noise. For
those four, the right answer is to claim nothing, so a refusal or
`uncertain_inconclusive` counts as correct. One ambiguous sled-dog chorus is
not scored. Nothing has been tuned on these clips.

Results, 2 repeats per clip, 7 scored clips:

| provider | tuning (in-sample) | **held-out, first run** | after B1/fallback fix* | after play override* |
|---|---|---|---|---|
| offline (audio only) | 12/12 | **6/14** | 10/14 | 10/14 (no video) |
| `gemini-3.8-flash` | 12/12 | **6/14** | 8/14 | 9/14 |
| `claude-sonnet-5-5` | 12/12 | **4/14** | 8/14 | 10/14 |

\* The last two columns are no longer clean held-out numbers: the fixes came
after seeing these clips. The first-run column is the honest one.

What the held-out run showed:

- **The audio fix overfit.** The new "harsh repeated barking = alert" rule
  fires on most real barks. A Pomeranian tied outside a shop, a puppy's
  single bark at its owner, and a Labrador and a boxer play-fighting were
  all read as `territorial_alert` (offline 0 of 3).
- **`territorial_alert` is the fallback.** On the snoring and chewing clips,
  the scorer's top guess was territorial before B1 refused them.
- **Panting can pass B1.** One breath was detected as a 1,131 Hz "bark", so
  the gate passed it and every provider claimed `territorial_alert`.
- **Video didn't rescue the audio.** Both live models saw an obvious play
  fight and still agreed with the audio. On the wind-only sled clip they
  turned an offline `uncertain_inconclusive` into a confident
  `territorial_alert`, so the video made that case worse.
- **Refusing silence works.** Snoring and chewing were refused on B1 by every
  provider.

What the fix changed (tuning set and seeded demo unchanged):

- **B1 refuses a lone noisy burst.** If the only vocalization is a single
  burst, it must be clearly voiced (HNR ≥ 3 dB, like a yelp or whine) to
  count. Panting is now refused. *Trade-off:* the puppy's single, harsh real
  bark is refused too. One noisy burst can't be told apart from a breath, so
  bark-gate now declines it rather than guess.
- **No voiced audio = no acoustic vote.** Silence used to look like a harsh,
  flat alarm bark (roughness defaulted to 0.78), so territorial won by
  default. Now every intent stays even.
- **An alarm volley must be rapid.** "Harsh repeated barking = alert" now
  needs barks less than 0.40 s apart on average. The tied-up Pomeranian
  (0.58 s apart) now reads as `attention_demand`; the fence dog (0.10 s)
  stays `territorial_alert`.

**Visual play override.** Play growls and warning growls sound nearly the
same, so audio alone read the play fight as territorial. Neither live model
could say "play" either, because the cue vocabulary only had `play_bow`. Two
changes:

- There's a new posture, `play_wrestle` (wrestling, rolling, mouthing, taking
  turns on top), and the extraction prompt now describes it.
- When the video shows `play_wrestle` and no threat cue at all (no hard
  stare, snarl, stiff body, pinned ears, tucked tail and so on), play wins
  over a growl-like audio reading (`territorial_alert` or
  `resource_guarding`). It's scored like partial agreement: capped at 72%,
  never `high_calibrated`, and logged as a `visual_play_override` penalty.

Both live models now report `play_wrestle` and read the play fight as
`play_solicitation` at 72%. The override is deliberately narrow: a play
*bow* over a harsh bark still counts as a conflict and stays uncertain
(seeded scenario 06), because that dog may be conflicted rather than
playing.

Still wrong: the wind-only sled clip, where both live models claim
`attention_demand` at about 40%, and Gemini sometimes reads the tied-up
Pomeranian's posture as stiff.

#### Second held-out set (`heldout2`): the current honest number

Because the first held-out set was used for those fixes, eight more Commons
clips were labelled the same way and
[committed](evals/known_answers.json) before any run. There are 6 scored
clips:

- a Shiba "answering" its owner
- a dog crying while stuck in vines
- a dog-park montage whose soundtrack is music (claim nothing)
- a stray dog playing in rain noise (claim nothing)
- play-fighting puppies with no audio track (must be refused on B1, which
  checks the play override can't bypass B1)
- a swimming dog whose audio track was silenced (must be refused on B1)

Two mirror-test clips are too ambiguous to score.

| provider | `heldout2` (never tuned on) |
|---|---|
| offline (audio only) | **10/12** |
| `gemini-3.8-flash` | **9/12** |
| `claude-sonnet-5-5` | **8/12** |

Read this with care: only 2 of the 6 scored clips need an actual
translation; the other 4 test refusing or claiming nothing. Commons has few
openly licensed clips of clearly motivated barking.

What it showed:

- **Refusals held up.** No audio track, a silenced track, and rain noise
  were refused by every provider. The puppies' obvious play didn't sneak
  past B1.
- **Distress calls are still misread.** The stuck dog's long (0.46 s), low,
  harmonic cries hit the "low + rough = territorial" rule; Claude's video
  reading made it play. All three providers got it wrong, which fits the
  known gap: the scorer has no rule for long, low distress calls.
- **Video makes claims from non-dog sound.** Offline stayed
  `uncertain_inconclusive` on the music soundtrack (37%, just under the 38%
  cutoff). Claude claimed `attention_demand` both times and Gemini once, the
  same pattern as the wind-only sled clip.

**Fixed: noisy audio can't be turned into a claim by video.** Below 8 dB
SNR (the code's existing "very poor audio" threshold), the result is now
always `uncertain_inconclusive`, capped at 37%, with a `noisy_audio_no_claim`
penalty. Wind, rain and the music soundtrack measured 5–6.5 dB; every clip
with a real, scorable vocalization measured 10 dB or more. After the fix
(no longer a clean held-out number), all three providers score 10/12 on `heldout2` (Claude 12/14 on `heldout`), and
the wind and music clips are uncertain for every provider. The unscored
sled-dog chorus (7.8 dB, real dogs) is now uncertain too, which is the
honest answer for a noisy chorus.

**Fixed: long, low distress calls.** Barks are short (about 0.1–0.3 s). The
stuck dog's cries averaged 0.46 s, but the "low pitch + rough = territorial"
rule fired on them anyway. That rule now applies only to bark-length sounds
(under 0.40 s). A new rule reads repeated (3 or more), long (0.40 s or
more), harmonic (HNR ≥ 3.5 dB) calls spaced at least 0.5 s apart as
`separation_distress`, with some weight on `attention_demand`. The
harmonicity check keeps long noisy growls out, and the repeat check keeps a
single pain cry out.

Offline, `heldout2` goes from 5/6 to 6/6 clips. The unscored howling husky
also moves from play to `separation_distress`, which its label accepts.
Tuning results, the seeded demo and the counterexamples are unchanged. Live
providers were *not* re-run for this change: the cue cache is still mostly
empty, so a full live pass would cost about 46 new paid calls. Both
`heldout2` fixes were made after seeing it, so these numbers aren't clean
held-out results any more.

#### Third held-out set (`heldout3`): the current honest number

Eight more Commons clips, labelled and
[committed](evals/known_answers.json) before any run, all scored:

- two pug-litter greetings: puppies swarming a man as he comes in
  (`greeting_excitement` or play; same litter, so not independent)
- five "claim nothing" clips: quiet dogs at a distance, a dog chasing an
  animal, a dog near swans, and a pointing-dog trial whose only tonal sound
  is a handler's whistle
- a pug puppy with no audio track (must be refused on B1)

One run, 1 repeat ([full results](evals/RESULTS_heldout3.md)):

| provider | `heldout3` (never tuned on) |
|---|---|
| offline (audio only) | **5/8** |
| `gemini-3.8-flash` | **7/8** |
| `claude-sonnet-5-5` | **6/8** |

The whole live check cost 16 calls. Claude: 23,157 input and 878 output
tokens, about $0.06. Gemini: 27,563 input and 6,731 output tokens.

What it showed:

- **The whistle fooled everyone.** Its pitch read exactly 1,454.5 Hz, the
  pitch tracker's ceiling, which means tracking failed. "Flat + rough" then
  defaulted to `territorial_alert` for every provider. A pitch pinned at the
  ceiling looks like a "not a dog" signal (panting and wind came close too).
- **Video rescued the greetings.** The man's voice and laughter appear to dominate the
  pug clips (measured pitch 361 Hz, far below a pug puppy's yips), so the
  audio read low and harsh, i.e. territorial. Gemini corrected both clips to
  play; Claude corrected one.
- **Quiet scenes were refused correctly** by every provider.
- **Cost fix found here:** 5 of the 8 paid vision calls went to clips that
  B1 refuses on the audio alone. Live vision is now skipped for those clips:
  no result changes, and no calls are spent on them.

**Fixed: pinned pitch.** The pitch tracker searches for a repeat period in
dog range. When the best match fell on the edge of that range, it reported
the edge (1,454.5 Hz) as if it were a pitch. Three changes:

- An edge match now means "unvoiced": the sound is outside dog range or is
  noise.
- An octave check catches tones above range that also repeat at 2× or 3×
  their period; a 2.6 kHz whistle used to read as 1.33 kHz.
- The ceiling rises from 1.4 to 2 kHz, because real toy-dog barks reach that
  high. A Pomeranian had a third of its voiced frames above 1.4 kHz, and the
  old ceiling had been pinning them.

The whistle now has no voiced frames and is refused on B1, before any paid
vision call, so every provider gets it right: offline `heldout3` goes from
5/8 to 6/8. Across all 31 clips, the only other change is an unscored mirror
clip moving from attention to territorial (its label accepts either). Seeded
demo and counterexamples are unchanged. The other live clips were not
re-run: their pitch values shifted, so their cached cues no longer match and
re-running would mean paid calls. This was fixed after seeing `heldout3`, so
its numbers aren't clean any more either.

**Tried and removed: a human-voice filter.** Owners talk and laugh over
their dogs. To handle that, bursts that were harmonic and below
min(300 Hz, half the dog's expected pitch) were set aside as a person
talking. It never changed an answer on the 31 Wikimedia clips; the pug clips
stayed `territorial_alert`. Then the first real recording it met showed the
flaw: a beagle bays at ~125–175 Hz, well under its ~255 Hz cutoff. The filter
threw out all four of the dog's barks, and a clip it would have scored
correctly as `territorial_alert` was refused on B1. Pitch alone can't tell a
hound's bay from a man's voice, so the filter was reverted rather than tuned.

#### Owner's own clips (`own`)

Wikimedia Commons has almost no greeting videos with audible dogs, so the
eval can now also use the project owner's own phone recordings. They live in
`uploads/own/`, which is gitignored, so the videos are never published. The
manifest holds only the label, a filename and a SHA-256 fingerprint. A
swapped file fails the fingerprint check. On a machine without the files,
these clips are skipped.

The first two are from an adult beagle. They were labelled (and the owner
confirmed the context) and committed before any run:

| clip | what happens | expected |
|---|---|---|
| `beagle-begging-at-grill` | sits by a smoker with meat on it, whining and yipping up at the camera | `attention_demand` |
| `beagle-barks-at-egret` | on leash at a pond, quiet, then short barks at an egret | `territorial_alert` (closest fit; no prey intent exists) |

Neither is a greeting, so greeting coverage is still the open gap.

First run (offline, then live with 1 repeat; 4 paid calls, about 3 cents;
Gemini 9,788 input / 1,522 output tokens, Claude 10,566 / 210):

| clip | offline | Gemini 3.8 Flash | Claude Sonnet 5.5 |
|---|---|---|---|
| `beagle-barks-at-egret` | ✅ `territorial_alert` | ✅ | ✅ |
| `beagle-begging-at-grill` | ❌ `separation_distress` | ❌ (59%) | ❌ (59%) |

- **The egret clip exposed a bug.** Its first offline run was refused on B1,
  because the human-voice filter had discarded the beagle's low bays. The
  filter was reverted (see above) and these numbers are from after that.
  Because the fix came after seeing the clip, `own` is not a clean test.
- **The grill clip is a known limit, not a bug.** Begging whines are long,
  tonal and high, a second or so apart, which is exactly what the distress
  rule looks for. Both vision models saw a happy dog (relaxed ears, soft
  eyes, relaxed open mouth, loose wag). That only lowered confidence from
  63% to 59%; it didn't overturn the audio. The cue vocabulary also has no
  way to say "looking up at a person, food nearby", which is what begging
  looks like.

**Fixed: begging vs distress (calm-body override).** It works like the play
override. When the audio reads `separation_distress` but the video shows a
clearly relaxed dog, the call is read as `attention_demand`: whining *at*
someone for something. "Clearly relaxed" means all of these:

- loose wagging tail, relaxed or play mouth, and a loose or play-bow posture,
  with all three visible;
- no stress or threat cue anywhere: pinned ears, a worried inner-brow raise,
  whale eye, pain squint, lip lick or yawn, tucked tail, crouch, stiff body,
  hard stare.

It is deliberately narrow, because hiding real distress is the costly
mistake. Confidence is capped at 72% and never "high", and the packet says the
override happened (`calm_body_override(...)`).

Re-scored from the cached Gemini and Claude answers (zero paid calls), the
grill clip is now correct for both, at 72%. Offline it stays
`separation_distress`, because without video there's no body to read. No
other clip with cached answers changed. The seeded demo is still 6/6, and all
counterexamples are still refused. Checked live on the two real distress
clips (`stuck-dog-crying`, `husky-howling-car`; 4 paid calls, about 3 cents).
Both still read `separation_distress` offline and for Gemini and Claude, and
the override did not fire. This was fixed after seeing the grill clip, so it
is in-sample.

#### Fourth held-out set (`heldout4`): the final clean test

**Scoring rules are frozen from here on.** heldout4 is six more of the
owner's beagle recordings. They were labelled (the owner confirmed the
context of each) and committed before any run, and nothing will be tuned on
them.

| clip | context | expected |
|---|---|---|
| `beagle-chases-departing-car` | a household member just left in a car; whines, then barks/bays trying to follow | `separation_distress` / `attention_demand` |
| `beagle-balcony-barking` | barking from a balcony at a dog or person below | `territorial_alert` |
| `beagle-bays-at-cat` | baying at a cat on a porch at night | `territorial_alert` (closest fit) |
| `beagle-park-play-gsd` | playing with a German Shepherd at a dog park | `play_solicitation` |
| `beagle-bays-at-squirrel` | baying at a squirrel up a tree | `territorial_alert` (closest fit) |
| `beagle-guards-chew` | growls as a hand reaches for his chew (14 s cut, metadata stripped) | `resource_guarding` |

**Taxonomy gap:** hounds bay at prey all the time (egret, cat, squirrel), and
bark-gate has no prey/chase intent. Those clips use `territorial_alert` as the
closest fit, at medium label confidence. Still no greeting clip.

**First (and only) run, rules frozen:** 1 repeat, 12 paid calls, about 9
cents. Gemini used 22,706 input / 4,478 output tokens; Claude 30,781 / 654.

| clip | offline | Gemini 3.8 Flash | Claude Sonnet 5.5 |
|---|---|---|---|
| chases departing car | ✅ attention | ✅ attention 48% | ✅ attention 68% |
| balcony barking | ❌ attention | ✅ territorial 45% | ❌ attention 68% |
| bays at cat | ❌ attention | ⚪ abstained (44%) | ⚪ abstained (44%) |
| plays with Shepherd | ❌ attention | ❌ attention **85%** | ❌ attention 72% |
| bays at squirrel | ✅ territorial | ✅ territorial 67% | ✅ territorial 65% |
| guards chew | ❌ territorial | ❌ territorial 60% | ❌ territorial 60% |
| **total** | **2/6** | **3/6** | **2/6** |

These are the honest numbers: about half right on unseen clips of one dog.
What the misses show:

- **Play vs asking.** The dog-park barks are spaced, so the audio reads
  "attention". The relaxed body also votes attention, so both channels agree
  and Gemini is **85% confident and wrong**. This is the worst kind of miss.
  It shows that full agreement between two weak signals is not real
  certainty.
- **The guarding growl.** Gemini saw the full guarding picture: pinned ears,
  hard stare, lip curl, hunched body, tucked tail. Claude saw a relaxed dog,
  so the two models disagree about the same frames. The low, rough growl
  reads `territorial_alert`, and even Gemini's strong guarding cues didn't
  overturn it. The welfare cap did hold confidence to 60%.
- **The cat (a safe failure).** It was a noisy night recording (SNR under
  10 dB), and the long bays were chopped into 27 short bursts. Both providers
  ended `uncertain_inconclusive`: no claim rather than a wrong one.
- **The squirrel.** The camera was on the squirrel, so all five visual
  channels were occluded. Audio alone got it right.
- **Balcony.** The two models saw different bodies (stiff vs loose), which
  shows how much the result depends on the vision model.

Gaps that remain: greeting is covered only by one litter, and pain, fear
and resource guarding still have no clips.

Known gaps: Commons has no openly licensed clips of pain, resource guarding,
fear, or greeting with clean dog audio. This is a small smoke-test set, not a
benchmark.

```bash
python scripts/run_known_answers.py                                   # offline, free
python scripts/run_known_answers.py --providers gemini,anthropic --max-live-calls 50   # live, paid
python scripts/run_known_answers.py --split heldout3 --out evals/RESULTS_heldout3.md   # never-tuned-on clips
```

The runner caches live visual cues in `uploads/known/.vision_cache/`, so
re-scoring after a scoring-only change makes **zero** paid calls (`--no-cache`
forces fresh ones). `--cache-only` guarantees it: a clip with no cached answer
falls back offline and counts as a provider failure instead of buying a call. It refuses to make more than `--max-live-calls` (default
30) paid calls in one run, and prints the calls and tokens it actually used.
A full uncached live pass costs clips × providers × repeats calls (23 × 2 × 2
= 92 here), so keep `--repeats` at 1 unless you are measuring consistency.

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
  EXIF/GPS tags are stripped prior to analysis, API keys are read from
  environment variables at call time only, and `redact_secrets()` strips key
  patterns before logging errors.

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
  build_site.py      builds docs/index.html static replay (tested for freshness in CI)
  make_results.py    regenerates RESULTS.md solely from captured command output
  run_known_answers.py  runs the real-clip known-answer set (evals/) against any providers; not in CI
tests/               unit, DSP, calibration, isolated counterexample, secret-hygiene, MCP path-jail, and site freshness tests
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
  responses. The vision providers were exercised manually on one real clip
  (above), which is a smoke test, not an accuracy benchmark.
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
