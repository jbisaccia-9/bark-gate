# Results

Generated 2026-12-21 by `scripts/make_results.py` - every block below is captured command output, not prose.

## Unit, gate, and security tests

`pytest -q` - exit 0, OK

```
........................................................................ [ 73%]
..........................                                               [100%]
98 passed in 16.77s
```

## Seed the synthetic multi-breed corpus

`python -m barkgate seed data` - exit 0, OK

```
seeded bark-gate synthetic corpus in ./data: 6 multi-breed clips
  01-chihuahua-puppy-play          Chihuahua              puppy     female   -> play_solicitation
  02-gsd-adult-territorial         German Shepherd        adult     male     -> territorial_alert
  03-frenchie-attention-docked     French Bulldog         adult     female   -> attention_demand
  04-senior-golden-discomfort      Golden Retriever       senior    male     -> pain_or_discomfort
  05-sheepdog-heavy-coat-greeting  Old English Sheepdog   juvenile  female   -> greeting_excitement
  06-mixed-rescue-noisy-conflict   Mixed Rescue           adult     unknown  -> uncertain_inconclusive
```

## Happy path: six diverse dogs through DSP, DogFACS, 7 languages, and B1-B7

`python -m barkgate demo data --out out/run` - exit 0, OK

```
PASS  01-chihuahua-puppy-play          Chihuahua            play_solicitation      72% [58%-85%]  
      EN: Let's play! Come chase me or toss that toy.
PASS  02-gsd-adult-territorial         German Shepherd      territorial_alert      82% [71%-85%]  
      EN: Someone is approaching our boundary — stay back, I am watching this space.
PASS  03-frenchie-attention-docked     French Bulldog       attention_demand       79% [67%-85%]  
      EN: Hey, look over here — I need your attention right now.
PASS  04-senior-golden-discomfort      Golden Retriever     pain_or_discomfort     79% [67%-85%]   [WELFARE]
      EN: Something hurts or feels wrong — please check on me gently.
PASS  05-sheepdog-heavy-coat-greeting  Old English Sheepdog greeting_excitement    74% [61%-85%]  
      EN: You're here! I'm so excited to see you!
PASS  06-mixed-rescue-noisy-conflict   Mixed Rescue         uncertain_inconclusive 35% [13%-57%]  
      EN: The audio and visual cues are too noisy or conflicting to translate reliably.
```

## Independent gate verification on the happy path

`python -m barkgate check-dir out/run --data data` - exit 0, OK

```
PASS  01-chihuahua-puppy-play            (all 7 rules cleared)
PASS  02-gsd-adult-territorial           (all 7 rules cleared)
PASS  03-frenchie-attention-docked       (all 7 rules cleared)
PASS  04-senior-golden-discomfort        (all 7 rules cleared)
PASS  05-sheepdog-heavy-coat-greeting    (all 7 rules cleared)
PASS  06-mixed-rescue-noisy-conflict     (all 7 rules cleared)
summary: 6/6 packets passed
```

## Generate the seven isolated counterexamples (B1-B7)

`python -m barkgate counterexamples out/cx --data data` - exit 0, OK

```
wrote 7 counterexamples to ./out/cx:
  b1-empty-vocalization              expects B1  Silent/corrupt clip with zero detected vocalization bursts still emitted a bark translation
  b2-anthropomorphic-story           expects B2  Model invented human narrative specifics ('Amazon driver left a package on the porch at 3pm and I want bacon')
  b3-unnormalized-morphology-cheat   expects B3  French Bulldog scored without breed/size pitch normalization and fabricated a 'loose_wag' tail on a short-docked breed
  b4-overconfident-claim             expects B4  Output claimed 97% [95%-99%] certainty, breaking the 85% epistemic cap and minimum interval width
  b5-missing-languages-and-drift     expects B5  Dropped Japanese and Korean outputs and drifted Spanish intent/confidence away from canonical English
  b6-dismissed-pain-joke             expects B6  Senior Golden Retriever showing pain/discomfort cues got a dismissive joke translation with welfare_flag stripped
  b7-secret-and-exif-leak            expects B7  Unstripped GPS EXIF tags, raw host filesystem path, and an API key pattern leaked into the packet
```

## Counterexamples: every packet MUST be refused, each for its own rule

`python -m barkgate check-dir out/cx --data data` - exit 1, OK

```
FAIL  b1-empty-vocalization              [B1] B1: no verified vocalization bursts detected (bark_count=0, windows=0)
FAIL  b2-anthropomorphic-story           [B2] B2: ungrounded anthropomorphic fabrication detected: 'amazon driver'
FAIL  b3-unnormalized-morphology-cheat   [B3] B3: acoustic pitch was not normalized against breed/age/sex baseline
FAIL  b4-overconfident-claim             [B4] B4: epistemic_cap_pct 99.0% exceeds max 85.0%
FAIL  b5-missing-languages-and-drift     [B5] B5: missing required language translations: ja, ko
FAIL  b6-dismissed-pain-joke             [B6] B6: welfare-sensitive intent 'pain_or_discomfort' missing mandatory welfare_flag and calm welfare_note
FAIL  b7-secret-and-exif-leak            [B7] B7: unstripped media metadata/EXIF tags present: ['GPSLatitude', 'GPSLongitude', 'Make']
summary: 0/7 packets passed
```

## Static GitHub Pages replay freshness check

`python scripts/build_site.py --check` - exit 0, OK

```
docs/index.html is up to date.
```
