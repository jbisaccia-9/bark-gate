# Known-answer clip results

Generated 2026-12-21 18:12 UTC by `scripts/run_known_answers.py --providers scripted,gemini,anthropic --repeats 1 --split heldout4` - every number below is captured output, not prose. Live providers are non-deterministic;
re-running will vary. Clips and labels: [`known_answers.json`](known_answers.json).

## Summary (scored clips only)

`tuning` = in-sample (the scorer was fixed while looking at these). `heldout` = labelled before
its first run, but later fixes were made after seeing it, so it is no longer clean; the same now
applies to `heldout2`. `heldout3` = labelled and committed before any run, never tuned on - read
this row first.

| provider | split | correct runs | provider failures | clips fully consistent |
|---|---|---|---|---|

## Live calls this run

Cached visual cues are reused when nothing that shapes the request changed, so a re-score is free.

| provider | paid calls | cache hits | input tokens | output tokens |
|---|---|---|---|---|
| gemini | 6 | 0 | 22,706 | 4,478 |
| anthropic | 6 | 0 | 30,781 | 654 |

## Per clip

| provider | split | clip | expected | got (most common) | correct | consistency | confidence (each run) |
|---|---|---|---|---|---|---|---|
| scripted | heldout4 | beagle-chases-departing-car | separation_distress / attention_demand | attention_demand | 1/1 | 1/1 | 57% [36%-79%] |
| scripted | heldout4 | beagle-balcony-barking | territorial_alert | attention_demand | 0/1 | 1/1 | 60% [40%-81%] |
| scripted | heldout4 | beagle-bays-at-cat | territorial_alert | attention_demand | 0/1 | 1/1 | 55% [33%-77%] |
| scripted | heldout4 | beagle-park-play-gsd | play_solicitation | attention_demand | 0/1 | 1/1 | 63% [43%-83%] |
| scripted | heldout4 | beagle-bays-at-squirrel | territorial_alert | territorial_alert | 1/1 | 1/1 | 64% [43%-84%] |
| scripted | heldout4 | beagle-guards-chew | resource_guarding | territorial_alert | 0/1 | 1/1 | 66% [46%-85%] |
| gemini:gemini-3.8-flash | heldout4 | beagle-chases-departing-car | separation_distress / attention_demand | attention_demand | 1/1 | 1/1 | 48% [29%-68%] |
| gemini:gemini-3.8-flash | heldout4 | beagle-balcony-barking | territorial_alert | territorial_alert | 1/1 | 1/1 | 45% [25%-66%] |
| gemini:gemini-3.8-flash | heldout4 | beagle-bays-at-cat | territorial_alert | uncertain_inconclusive | 0/1 | 1/1 | 44% [22%-66%] |
| gemini:gemini-3.8-flash | heldout4 | beagle-park-play-gsd | play_solicitation | attention_demand | 0/1 | 1/1 | 85% [76%-85%] |
| gemini:gemini-3.8-flash | heldout4 | beagle-bays-at-squirrel | territorial_alert | territorial_alert | 1/1 | 1/1 | 67% [48%-85%] |
| gemini:gemini-3.8-flash | heldout4 | beagle-guards-chew | resource_guarding | territorial_alert | 0/1 | 1/1 | 60% [47%-73%] |
| anthropic:claude-sonnet-5-5 | heldout4 | beagle-chases-departing-car | separation_distress / attention_demand | attention_demand | 1/1 | 1/1 | 68% [50%-85%] |
| anthropic:claude-sonnet-5-5 | heldout4 | beagle-balcony-barking | territorial_alert | attention_demand | 0/1 | 1/1 | 68% [50%-85%] |
| anthropic:claude-sonnet-5-5 | heldout4 | beagle-bays-at-cat | territorial_alert | uncertain_inconclusive | 0/1 | 1/1 | 44% [22%-66%] |
| anthropic:claude-sonnet-5-5 | heldout4 | beagle-park-play-gsd | play_solicitation | attention_demand | 0/1 | 1/1 | 72% [59%-85%] |
| anthropic:claude-sonnet-5-5 | heldout4 | beagle-bays-at-squirrel | territorial_alert | territorial_alert | 1/1 | 1/1 | 65% [45%-85%] |
| anthropic:claude-sonnet-5-5 | heldout4 | beagle-guards-chew | resource_guarding | territorial_alert | 0/1 | 1/1 | 60% [43%-77%] |

## Clip credits

- Beagle trying to follow a departing car: project owner, private recording by the project owner, not redistributed
- Beagle barking from a balcony: project owner, private recording by the project owner, not redistributed
- Beagle baying at a cat at night: project owner, private recording by the project owner, not redistributed
- Beagle playing with a German Shepherd at a dog park: project owner, private recording by the project owner, not redistributed
- Beagle baying at a squirrel in a tree: project owner, private recording by the project owner, not redistributed
- Beagle growling as a hand reaches for its chew: project owner, private recording by the project owner, not redistributed
