# Known-answer clip results

Generated 2026-12-21 02:41 UTC by `scripts/run_known_answers.py --providers scripted,gemini,anthropic --repeats 1 --split heldout3` - every number below is captured output, not prose. Live providers are non-deterministic;
re-running will vary. Clips and labels: [`known_answers.json`](known_answers.json).

## Summary (scored clips only)

`tuning` = in-sample (the scorer was fixed while looking at these). `heldout` = labelled before
its first run, but later fixes were made after seeing it, so it is no longer clean; the same now
applies to `heldout2`. `heldout3` = labelled and committed before any run, never tuned on - read
this row first.

| provider | split | correct runs | provider failures | clips fully consistent |
|---|---|---|---|---|
| scripted | heldout3 | 5/8 | 0 | 8/8 |
| gemini:gemini-3.8-flash | heldout3 | 7/8 | 0 | 8/8 |
| anthropic:claude-sonnet-5-5 | heldout3 | 6/8 | 0 | 8/8 |

## Live calls this run

Cached visual cues are reused when nothing that shapes the request changed, so a re-score is free.

| provider | paid calls | cache hits | input tokens | output tokens |
|---|---|---|---|---|
| gemini | 0 | 3 | 0 | 0 |
| anthropic | 0 | 3 | 0 | 0 |

## Per clip

| provider | split | clip | expected | got (most common) | correct | consistency | confidence (each run) |
|---|---|---|---|---|---|---|---|
| scripted | heldout3 | pugs-good-morning | greeting_excitement / play_solicitation | territorial_alert | 0/1 | 1/1 | 60% [38%-82%] |
| scripted | heldout3 | pugs-good-morning-2 | greeting_excitement / play_solicitation | territorial_alert | 0/1 | 1/1 | 64% [43%-85%] |
| scripted | heldout3 | dog-trotting-path | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 42% [20%-64%] |
| scripted | heldout3 | white-dog-far-park | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 42% [20%-64%] |
| scripted | heldout3 | dog-chasing-animal-far | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 67% [48%-85%] |
| scripted | heldout3 | pointer-trial-whistle | no intent claimed (refused or uncertain) | territorial_alert | 0/1 | 1/1 | 61% [40%-83%] |
| scripted | heldout3 | dog-and-swans | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 42% [20%-64%] |
| scripted | heldout3 | pug-puppy-no-audio | REFUSED B1 | REFUSED B1 | 1/1 | 1/1 | 30% [8%-52%] |
| gemini:gemini-3.8-flash | heldout3 | pugs-good-morning | greeting_excitement / play_solicitation | play_solicitation | 1/1 | 1/1 | 64% [46%-82%] |
| gemini:gemini-3.8-flash | heldout3 | pugs-good-morning-2 | greeting_excitement / play_solicitation | play_solicitation | 1/1 | 1/1 | 70% [54%-85%] |
| gemini:gemini-3.8-flash | heldout3 | dog-trotting-path | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 42% [20%-64%] |
| gemini:gemini-3.8-flash | heldout3 | white-dog-far-park | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 42% [20%-64%] |
| gemini:gemini-3.8-flash | heldout3 | dog-chasing-animal-far | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 67% [48%-85%] |
| gemini:gemini-3.8-flash | heldout3 | pointer-trial-whistle | no intent claimed (refused or uncertain) | territorial_alert | 0/1 | 1/1 | 82% [71%-85%] |
| gemini:gemini-3.8-flash | heldout3 | dog-and-swans | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 42% [20%-64%] |
| gemini:gemini-3.8-flash | heldout3 | pug-puppy-no-audio | REFUSED B1 | REFUSED B1 | 1/1 | 1/1 | 30% [8%-52%] |
| anthropic:claude-sonnet-5-5 | heldout3 | pugs-good-morning | greeting_excitement / play_solicitation | play_solicitation | 1/1 | 1/1 | 68% [51%-84%] |
| anthropic:claude-sonnet-5-5 | heldout3 | pugs-good-morning-2 | greeting_excitement / play_solicitation | territorial_alert | 0/1 | 1/1 | 52% [33%-72%] |
| anthropic:claude-sonnet-5-5 | heldout3 | dog-trotting-path | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 42% [20%-64%] |
| anthropic:claude-sonnet-5-5 | heldout3 | white-dog-far-park | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 42% [20%-64%] |
| anthropic:claude-sonnet-5-5 | heldout3 | dog-chasing-animal-far | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 67% [48%-85%] |
| anthropic:claude-sonnet-5-5 | heldout3 | pointer-trial-whistle | no intent claimed (refused or uncertain) | territorial_alert | 0/1 | 1/1 | 54% [36%-73%] |
| anthropic:claude-sonnet-5-5 | heldout3 | dog-and-swans | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 42% [20%-64%] |
| anthropic:claude-sonnet-5-5 | heldout3 | pug-puppy-no-audio | REFUSED B1 | REFUSED B1 | 1/1 | 1/1 | 30% [8%-52%] |

## Clip credits

- [Доброе утро, мопсы!](https://commons.wikimedia.org/wiki/File:%D0%94%D0%BE%D0%B1%D1%80%D0%BE%D0%B5_%D1%83%D1%82%D1%80%D0%BE,_%D0%BC%D0%BE%D0%BF%D1%81%D1%8B!.webm) by Анжелика Линник, CC BY 3.0
- [Доброе утро! мопсы 2](https://commons.wikimedia.org/wiki/File:%D0%94%D0%BE%D0%B1%D1%80%D0%BE%D0%B5_%D1%83%D1%82%D1%80%D0%BE!_%D0%BC%D0%BE%D0%BF%D1%81%D1%8B_2.webm) by Анжелика Линник, CC BY 3.0
- [2022-08-02 LJUBLJANA Prule CARNIVORA Canis lupus familiaris DOMAČI PES](https://commons.wikimedia.org/wiki/File:2022-08-02_LJUBLJANA_Prule_CARNIVORA_Canis_lupus_familiaris_DOMA%C4%8CI_PES.webm) by NaIzletuSi ™, CC BY 3.0
- [2022-09-17 LJUBLJANA Krajinski park Tivoli CARNIVORA Canis lupus familiaris DOMAČI PES 2](https://commons.wikimedia.org/wiki/File:2022-09-17_LJUBLJANA_Krajinski_park_Tivoli_CARNIVORA_Canis_lupus_familiaris_DOMA%C4%8CI_PES_2.webm) by NaIzletuSi ™, CC BY 3.0
- [2022-09-24 LJUBLJANA Krajinski park Tivoli CARNIVORA Canis lupus familiaris DOMAČI PES](https://commons.wikimedia.org/wiki/File:2022-09-24_LJUBLJANA_Krajinski_park_Tivoli_CARNIVORA_Canis_lupus_familiaris_DOMA%C4%8CI_PES.webm) by NaIzletuSi ™, CC BY 3.0
- [2022-10-15 PTIČARIJADA 2022 CARNIVORA Canis lupus familiaris DOMAČI PES](https://commons.wikimedia.org/wiki/File:2022-10-15_PTI%C4%8CARIJADA_2022_CARNIVORA_Canis_lupus_familiaris_DOMA%C4%8CI_PES.webm) by NaIzletuSi ™, CC BY 3.0
- [Saša in Labodi - 1. poizkus](https://commons.wikimedia.org/wiki/File:Sa%C5%A1a_in_Labodi_-_1._poizkus.webm) by Janko Belin, CC BY 3.0
- [Mopsvalp](https://commons.wikimedia.org/wiki/File:Mopsvalp.ogv) by Cali1008, Public domain
