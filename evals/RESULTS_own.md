# Known-answer clip results

Generated 2026-12-21 17:28 UTC by `scripts/run_known_answers.py --providers scripted,gemini,anthropic --repeats 1 --split own` - every number below is captured output, not prose. Live providers are non-deterministic;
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
| gemini | 2 | 0 | 9,788 | 1,522 |
| anthropic | 2 | 0 | 10,566 | 210 |

## Per clip

| provider | split | clip | expected | got (most common) | correct | consistency | confidence (each run) |
|---|---|---|---|---|---|---|---|
| scripted | own | beagle-begging-at-grill | attention_demand | separation_distress | 0/1 | 1/1 | 63% [42%-84%] |
| scripted | own | beagle-barks-at-egret | territorial_alert | territorial_alert | 1/1 | 1/1 | 67% [47%-85%] |
| gemini:gemini-3.8-flash | own | beagle-begging-at-grill | attention_demand | separation_distress | 0/1 | 1/1 | 59% [42%-76%] |
| gemini:gemini-3.8-flash | own | beagle-barks-at-egret | territorial_alert | territorial_alert | 1/1 | 1/1 | 83% [71%-85%] |
| anthropic:claude-sonnet-5-5 | own | beagle-begging-at-grill | attention_demand | separation_distress | 0/1 | 1/1 | 59% [42%-76%] |
| anthropic:claude-sonnet-5-5 | own | beagle-barks-at-egret | territorial_alert | territorial_alert | 1/1 | 1/1 | 83% [71%-85%] |

## Clip credits

- Beagle at the grill: project owner, private recording by the project owner, not redistributed
- Beagle on leash watching an egret: project owner, private recording by the project owner, not redistributed
