# bark-gate evaluation notes (lab notebook)

This is the fix-by-fix history of bark-gate's real-clip evaluation, in the
order it happened: the first live run, each scorer fix, and each held-out set
labelled before its first run. The README has the final numbers. This file
shows how they were reached, including the fixes that were later reverted.

Numbers in a section are from that point in time. Later fixes changed some of
them; the final table in the README is the current truth.

## First live run: one real clip, three providers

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
closed: see *How confidence is capped* in the [README](../README.md). **Recommended live setup:
`gemini`, with `anthropic` as a cross-check.**

## Known-answer clip set

[`evals/known_answers.json`](known_answers.json) lists 31 real, openly
licensed Wikimedia Commons clips, each credited to its author. Every clip has
an expected outcome: the uploader's title or description, cross-checked
against six sampled frames (labels written with Claude Code, not by a dog
behaviour expert). Two are "must refuse" cases: a video
with no audio track, and a puppy that never vocalizes. Both must be refused on
B1, not translated from body language. The videos are not stored here.
`scripts/run_known_answers.py` downloads them through bark-gate's own SSRF
checks, verifies their sha256, and writes
[`evals/RESULTS_known_answers.md`](RESULTS_known_answers.md).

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

### First held-out set (`heldout`)

Eight more Commons clips were added as a `heldout` split. Their labels were
written from the title, description, frames and a spectrogram, and
[committed](known_answers.json) *before* bark-gate ran on them. Three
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

### Second held-out set (`heldout2`)

Because the first held-out set was used for those fixes, eight more Commons
clips were labelled the same way and
[committed](known_answers.json) before any run. There are 6 scored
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

### Third held-out set (`heldout3`)

Eight more Commons clips, labelled and
[committed](known_answers.json) before any run, all scored:

- two pug-litter greetings: puppies swarming a man as he comes in
  (`greeting_excitement` or play; same litter, so not independent)
- five "claim nothing" clips: quiet dogs at a distance, a dog chasing an
  animal, a dog near swans, and a pointing-dog trial whose only tonal sound
  is a handler's whistle
- a pug puppy with no audio track (must be refused on B1)

One run, 1 repeat ([full results](RESULTS_heldout3.md)):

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

### Owner's own clips (`own`)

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

### Fourth held-out set (`heldout4`): the final clean test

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

## Final run (all rules frozen)

All 39 clips were re-run once more under the frozen rules, so every split is
scored by the same code. Results and costs are in the README (*Real-clip
evaluation*). Per-clip output is in [RESULTS_known_answers.md](RESULTS_known_answers.md).

