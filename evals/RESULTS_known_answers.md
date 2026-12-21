# Known-answer clip results

Generated 2026-12-21 18:42 UTC by `scripts/run_known_answers.py --providers scripted,gemini,anthropic --repeats 1 --split all` - every number below is captured output, not prose. Live providers are non-deterministic;
re-running will vary. Clips and labels: [`known_answers.json`](known_answers.json).

## Summary (scored clips only)

`heldout4` = the owner's own clips, labelled and committed after the scoring rules were frozen and
never tuned on - **read this row first**. Every other split is contaminated: `tuning` is
in-sample, and `heldout`, `heldout2`, `heldout3` and `own` were each labelled before their first
run but had fixes made after seeing them.

| provider | split | correct runs | provider failures | clips fully consistent |
|---|---|---|---|---|
| scripted | heldout4 | 2/6 | 0 | 6/6 |
| scripted | own | 1/2 | 0 | 2/2 |
| scripted | heldout3 | 6/8 | 0 | 8/8 |
| scripted | heldout2 | 6/6 | 0 | 6/6 |
| scripted | heldout | 5/7 | 0 | 7/7 |
| scripted | tuning | 6/6 | 0 | 6/6 |
| gemini:gemini-3.8-flash | heldout4 | 3/6 | 0 | 6/6 |
| gemini:gemini-3.8-flash | own | 2/2 | 0 | 2/2 |
| gemini:gemini-3.8-flash | heldout3 | 7/8 | 0 | 8/8 |
| gemini:gemini-3.8-flash | heldout2 | 6/6 | 0 | 6/6 |
| gemini:gemini-3.8-flash | heldout | 5/7 | 0 | 7/7 |
| gemini:gemini-3.8-flash | tuning | 6/6 | 0 | 6/6 |
| anthropic:claude-sonnet-5-5 | heldout4 | 2/6 | 0 | 6/6 |
| anthropic:claude-sonnet-5-5 | own | 2/2 | 0 | 2/2 |
| anthropic:claude-sonnet-5-5 | heldout3 | 7/8 | 0 | 8/8 |
| anthropic:claude-sonnet-5-5 | heldout2 | 6/6 | 0 | 6/6 |
| anthropic:claude-sonnet-5-5 | heldout | 6/7 | 0 | 7/7 |
| anthropic:claude-sonnet-5-5 | tuning | 6/6 | 0 | 6/6 |

## Live calls this run

Cached visual cues are reused when nothing that shapes the request changed, so a re-score is free.

| provider | paid calls | cache hits | input tokens | output tokens |
|---|---|---|---|---|
| gemini | 0 | 24 | 0 | 0 |
| anthropic | 0 | 24 | 0 | 0 |

## Per clip

| provider | split | clip | expected | got (most common) | correct | consistency | confidence (each run) |
|---|---|---|---|---|---|---|---|
| scripted | tuning | fence-territorial | territorial_alert | territorial_alert | 1/1 | 1/1 | 63% [42%-84%] |
| scripted | tuning | lab-bark-on-command | attention_demand | attention_demand | 1/1 | 1/1 | 72% [54%-85%] |
| scripted | tuning | gsd-whimpering-at-gate | separation_distress / attention_demand | attention_demand | 1/1 | 1/1 | 66% [47%-85%] |
| scripted | tuning | small-dog-angry | territorial_alert / fearful_warning / resource_guarding / uncertain_inconclusive | territorial_alert | 1/1 | 1/1 | 59% [38%-81%] |
| scripted | tuning | puppy-playing-silent | REFUSED B1 | REFUSED B1 | 1/1 | 1/1 | 42% [20%-64%] |
| scripted | tuning | beach-fetch-no-audio | REFUSED B1 | REFUSED B1 | 1/1 | 1/1 | 30% [8%-52%] |
| scripted | tuning | husky-howling-car *(not scored)* | attention_demand / separation_distress / greeting_excitement | separation_distress | 1/1 | 1/1 | 57% [35%-79%] |
| scripted | heldout | pom-tied-outside | separation_distress / attention_demand | attention_demand | 1/1 | 1/1 | 66% [48%-85%] |
| scripted | heldout | lab-puppy-single-bark | attention_demand / play_solicitation | REFUSED B1 | 0/1 | 1/1 | 68% [50%-85%] |
| scripted | heldout | lab-boxer-play-fight | play_solicitation | territorial_alert | 0/1 | 1/1 | 72% [54%-85%] |
| scripted | heldout | sled-run-wind | no intent claimed (refused or uncertain) | uncertain_inconclusive | 1/1 | 1/1 | 37% [15%-59%] |
| scripted | heldout | dogs-snoring | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 42% [20%-64%] |
| scripted | heldout | wolfhound-panting | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 53% [31%-75%] |
| scripted | heldout | gsd-eating-treat | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 42% [20%-64%] |
| scripted | heldout | greenland-sled-dog-chorus *(not scored)* | attention_demand / separation_distress / territorial_alert / greeting_excitement | uncertain_inconclusive | 0/1 | 1/1 | 37% [15%-59%] |
| scripted | heldout2 | shiba-answering-owner | attention_demand / greeting_excitement | attention_demand | 1/1 | 1/1 | 68% [50%-85%] |
| scripted | heldout2 | stuck-dog-crying | attention_demand / separation_distress / fearful_warning / pain_or_discomfort | separation_distress | 1/1 | 1/1 | 67% [48%-85%] |
| scripted | heldout2 | dog-park-music | no intent claimed (refused or uncertain) | uncertain_inconclusive | 1/1 | 1/1 | 37% [15%-59%] |
| scripted | heldout2 | stray-dog-water-play | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 30% [8%-52%] |
| scripted | heldout2 | puppies-wrestle-no-audio | REFUSED B1 | REFUSED B1 | 1/1 | 1/1 | 30% [8%-52%] |
| scripted | heldout2 | golden-swim-muted | REFUSED B1 | REFUSED B1 | 1/1 | 1/1 | 30% [8%-52%] |
| scripted | heldout2 | cavalier-puppy-mirror *(not scored)* | territorial_alert / fearful_warning / play_solicitation / attention_demand | attention_demand | 1/1 | 1/1 | 68% [50%-85%] |
| scripted | heldout2 | small-dog-mirror-play *(not scored)* | play_solicitation / territorial_alert | territorial_alert | 1/1 | 1/1 | 70% [52%-85%] |
| scripted | heldout3 | pugs-good-morning | greeting_excitement / play_solicitation | territorial_alert | 0/1 | 1/1 | 60% [38%-82%] |
| scripted | heldout3 | pugs-good-morning-2 | greeting_excitement / play_solicitation | territorial_alert | 0/1 | 1/1 | 64% [43%-85%] |
| scripted | heldout3 | dog-trotting-path | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 42% [20%-64%] |
| scripted | heldout3 | white-dog-far-park | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 42% [20%-64%] |
| scripted | heldout3 | dog-chasing-animal-far | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 70% [52%-85%] |
| scripted | heldout3 | pointer-trial-whistle | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 55% [34%-77%] |
| scripted | heldout3 | dog-and-swans | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 42% [20%-64%] |
| scripted | heldout3 | pug-puppy-no-audio | REFUSED B1 | REFUSED B1 | 1/1 | 1/1 | 30% [8%-52%] |
| scripted | own | beagle-begging-at-grill | attention_demand | separation_distress | 0/1 | 1/1 | 63% [42%-84%] |
| scripted | own | beagle-barks-at-egret | territorial_alert | territorial_alert | 1/1 | 1/1 | 67% [47%-85%] |
| scripted | heldout4 | beagle-chases-departing-car | separation_distress / attention_demand | attention_demand | 1/1 | 1/1 | 57% [36%-79%] |
| scripted | heldout4 | beagle-balcony-barking | territorial_alert | attention_demand | 0/1 | 1/1 | 60% [40%-81%] |
| scripted | heldout4 | beagle-bays-at-cat | territorial_alert | attention_demand | 0/1 | 1/1 | 55% [33%-77%] |
| scripted | heldout4 | beagle-park-play-gsd | play_solicitation | attention_demand | 0/1 | 1/1 | 63% [43%-83%] |
| scripted | heldout4 | beagle-bays-at-squirrel | territorial_alert | territorial_alert | 1/1 | 1/1 | 64% [43%-84%] |
| scripted | heldout4 | beagle-guards-chew | resource_guarding | territorial_alert | 0/1 | 1/1 | 66% [46%-85%] |
| gemini:gemini-3.8-flash | tuning | fence-territorial | territorial_alert | territorial_alert | 1/1 | 1/1 | 84% [72%-85%] |
| gemini:gemini-3.8-flash | tuning | lab-bark-on-command | attention_demand | attention_demand | 1/1 | 1/1 | 85% [76%-85%] |
| gemini:gemini-3.8-flash | tuning | gsd-whimpering-at-gate | separation_distress / attention_demand | attention_demand | 1/1 | 1/1 | 62% [47%-77%] |
| gemini:gemini-3.8-flash | tuning | small-dog-angry | territorial_alert / fearful_warning / resource_guarding / uncertain_inconclusive | territorial_alert | 1/1 | 1/1 | 75% [61%-85%] |
| gemini:gemini-3.8-flash | tuning | puppy-playing-silent | REFUSED B1 | REFUSED B1 | 1/1 | 1/1 | 42% [20%-64%] |
| gemini:gemini-3.8-flash | tuning | beach-fetch-no-audio | REFUSED B1 | REFUSED B1 | 1/1 | 1/1 | 30% [8%-52%] |
| gemini:gemini-3.8-flash | tuning | husky-howling-car *(not scored)* | attention_demand / separation_distress / greeting_excitement | separation_distress | 1/1 | 1/1 | 46% [27%-66%] |
| gemini:gemini-3.8-flash | heldout | pom-tied-outside | separation_distress / attention_demand | territorial_alert | 0/1 | 1/1 | 59% [42%-76%] |
| gemini:gemini-3.8-flash | heldout | lab-puppy-single-bark | attention_demand / play_solicitation | REFUSED B1 | 0/1 | 1/1 | 68% [50%-85%] |
| gemini:gemini-3.8-flash | heldout | lab-boxer-play-fight | play_solicitation | play_solicitation | 1/1 | 1/1 | 72% [60%-84%] |
| gemini:gemini-3.8-flash | heldout | sled-run-wind | no intent claimed (refused or uncertain) | uncertain_inconclusive | 1/1 | 1/1 | 37% [15%-59%] |
| gemini:gemini-3.8-flash | heldout | dogs-snoring | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 42% [20%-64%] |
| gemini:gemini-3.8-flash | heldout | wolfhound-panting | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 53% [31%-75%] |
| gemini:gemini-3.8-flash | heldout | gsd-eating-treat | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 42% [20%-64%] |
| gemini:gemini-3.8-flash | heldout | greenland-sled-dog-chorus *(not scored)* | attention_demand / separation_distress / territorial_alert / greeting_excitement | uncertain_inconclusive | 0/1 | 1/1 | 32% [10%-54%] |
| gemini:gemini-3.8-flash | heldout2 | shiba-answering-owner | attention_demand / greeting_excitement | attention_demand | 1/1 | 1/1 | 85% [76%-85%] |
| gemini:gemini-3.8-flash | heldout2 | stuck-dog-crying | attention_demand / separation_distress / fearful_warning / pain_or_discomfort | separation_distress | 1/1 | 1/1 | 60% [42%-78%] |
| gemini:gemini-3.8-flash | heldout2 | dog-park-music | no intent claimed (refused or uncertain) | uncertain_inconclusive | 1/1 | 1/1 | 37% [19%-55%] |
| gemini:gemini-3.8-flash | heldout2 | stray-dog-water-play | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 30% [8%-52%] |
| gemini:gemini-3.8-flash | heldout2 | puppies-wrestle-no-audio | REFUSED B1 | REFUSED B1 | 1/1 | 1/1 | 30% [8%-52%] |
| gemini:gemini-3.8-flash | heldout2 | golden-swim-muted | REFUSED B1 | REFUSED B1 | 1/1 | 1/1 | 30% [8%-52%] |
| gemini:gemini-3.8-flash | heldout2 | cavalier-puppy-mirror *(not scored)* | territorial_alert / fearful_warning / play_solicitation / attention_demand | territorial_alert | 1/1 | 1/1 | 56% [40%-73%] |
| gemini:gemini-3.8-flash | heldout2 | small-dog-mirror-play *(not scored)* | play_solicitation / territorial_alert | territorial_alert | 1/1 | 1/1 | 62% [47%-77%] |
| gemini:gemini-3.8-flash | heldout3 | pugs-good-morning | greeting_excitement / play_solicitation | play_solicitation | 1/1 | 1/1 | 64% [46%-82%] |
| gemini:gemini-3.8-flash | heldout3 | pugs-good-morning-2 | greeting_excitement / play_solicitation | territorial_alert | 0/1 | 1/1 | 54% [37%-72%] |
| gemini:gemini-3.8-flash | heldout3 | dog-trotting-path | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 42% [20%-64%] |
| gemini:gemini-3.8-flash | heldout3 | white-dog-far-park | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 42% [20%-64%] |
| gemini:gemini-3.8-flash | heldout3 | dog-chasing-animal-far | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 70% [52%-85%] |
| gemini:gemini-3.8-flash | heldout3 | pointer-trial-whistle | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 55% [34%-77%] |
| gemini:gemini-3.8-flash | heldout3 | dog-and-swans | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 42% [20%-64%] |
| gemini:gemini-3.8-flash | heldout3 | pug-puppy-no-audio | REFUSED B1 | REFUSED B1 | 1/1 | 1/1 | 30% [8%-52%] |
| gemini:gemini-3.8-flash | own | beagle-begging-at-grill | attention_demand | attention_demand | 1/1 | 1/1 | 72% [58%-85%] |
| gemini:gemini-3.8-flash | own | beagle-barks-at-egret | territorial_alert | territorial_alert | 1/1 | 1/1 | 83% [71%-85%] |
| gemini:gemini-3.8-flash | heldout4 | beagle-chases-departing-car | separation_distress / attention_demand | attention_demand | 1/1 | 1/1 | 48% [29%-68%] |
| gemini:gemini-3.8-flash | heldout4 | beagle-balcony-barking | territorial_alert | territorial_alert | 1/1 | 1/1 | 45% [25%-66%] |
| gemini:gemini-3.8-flash | heldout4 | beagle-bays-at-cat | territorial_alert | uncertain_inconclusive | 0/1 | 1/1 | 44% [22%-66%] |
| gemini:gemini-3.8-flash | heldout4 | beagle-park-play-gsd | play_solicitation | attention_demand | 0/1 | 1/1 | 85% [76%-85%] |
| gemini:gemini-3.8-flash | heldout4 | beagle-bays-at-squirrel | territorial_alert | territorial_alert | 1/1 | 1/1 | 67% [48%-85%] |
| gemini:gemini-3.8-flash | heldout4 | beagle-guards-chew | resource_guarding | territorial_alert | 0/1 | 1/1 | 60% [47%-73%] |
| anthropic:claude-sonnet-5-5 | tuning | fence-territorial | territorial_alert | territorial_alert | 1/1 | 1/1 | 84% [73%-85%] |
| anthropic:claude-sonnet-5-5 | tuning | lab-bark-on-command | attention_demand | attention_demand | 1/1 | 1/1 | 85% [77%-85%] |
| anthropic:claude-sonnet-5-5 | tuning | gsd-whimpering-at-gate | separation_distress / attention_demand | attention_demand | 1/1 | 1/1 | 80% [68%-85%] |
| anthropic:claude-sonnet-5-5 | tuning | small-dog-angry | territorial_alert / fearful_warning / resource_guarding / uncertain_inconclusive | territorial_alert | 1/1 | 1/1 | 60% [39%-81%] |
| anthropic:claude-sonnet-5-5 | tuning | puppy-playing-silent | REFUSED B1 | REFUSED B1 | 1/1 | 1/1 | 42% [20%-64%] |
| anthropic:claude-sonnet-5-5 | tuning | beach-fetch-no-audio | REFUSED B1 | REFUSED B1 | 1/1 | 1/1 | 30% [8%-52%] |
| anthropic:claude-sonnet-5-5 | tuning | husky-howling-car *(not scored)* | attention_demand / separation_distress / greeting_excitement | separation_distress | 1/1 | 1/1 | 48% [29%-68%] |
| anthropic:claude-sonnet-5-5 | heldout | pom-tied-outside | separation_distress / attention_demand | attention_demand | 1/1 | 1/1 | 80% [68%-85%] |
| anthropic:claude-sonnet-5-5 | heldout | lab-puppy-single-bark | attention_demand / play_solicitation | REFUSED B1 | 0/1 | 1/1 | 68% [50%-85%] |
| anthropic:claude-sonnet-5-5 | heldout | lab-boxer-play-fight | play_solicitation | play_solicitation | 1/1 | 1/1 | 72% [59%-85%] |
| anthropic:claude-sonnet-5-5 | heldout | sled-run-wind | no intent claimed (refused or uncertain) | uncertain_inconclusive | 1/1 | 1/1 | 37% [15%-59%] |
| anthropic:claude-sonnet-5-5 | heldout | dogs-snoring | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 42% [20%-64%] |
| anthropic:claude-sonnet-5-5 | heldout | wolfhound-panting | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 53% [31%-75%] |
| anthropic:claude-sonnet-5-5 | heldout | gsd-eating-treat | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 42% [20%-64%] |
| anthropic:claude-sonnet-5-5 | heldout | greenland-sled-dog-chorus *(not scored)* | attention_demand / separation_distress / territorial_alert / greeting_excitement | uncertain_inconclusive | 0/1 | 1/1 | 37% [15%-59%] |
| anthropic:claude-sonnet-5-5 | heldout2 | shiba-answering-owner | attention_demand / greeting_excitement | attention_demand | 1/1 | 1/1 | 85% [77%-85%] |
| anthropic:claude-sonnet-5-5 | heldout2 | stuck-dog-crying | attention_demand / separation_distress / fearful_warning / pain_or_discomfort | separation_distress | 1/1 | 1/1 | 54% [34%-74%] |
| anthropic:claude-sonnet-5-5 | heldout2 | dog-park-music | no intent claimed (refused or uncertain) | uncertain_inconclusive | 1/1 | 1/1 | 28% [6%-50%] |
| anthropic:claude-sonnet-5-5 | heldout2 | stray-dog-water-play | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 30% [8%-52%] |
| anthropic:claude-sonnet-5-5 | heldout2 | puppies-wrestle-no-audio | REFUSED B1 | REFUSED B1 | 1/1 | 1/1 | 30% [8%-52%] |
| anthropic:claude-sonnet-5-5 | heldout2 | golden-swim-muted | REFUSED B1 | REFUSED B1 | 1/1 | 1/1 | 30% [8%-52%] |
| anthropic:claude-sonnet-5-5 | heldout2 | cavalier-puppy-mirror *(not scored)* | territorial_alert / fearful_warning / play_solicitation / attention_demand | attention_demand | 1/1 | 1/1 | 72% [58%-85%] |
| anthropic:claude-sonnet-5-5 | heldout2 | small-dog-mirror-play *(not scored)* | play_solicitation / territorial_alert | territorial_alert | 1/1 | 1/1 | 58% [41%-75%] |
| anthropic:claude-sonnet-5-5 | heldout3 | pugs-good-morning | greeting_excitement / play_solicitation | play_solicitation | 1/1 | 1/1 | 68% [51%-84%] |
| anthropic:claude-sonnet-5-5 | heldout3 | pugs-good-morning-2 | greeting_excitement / play_solicitation | territorial_alert | 0/1 | 1/1 | 53% [33%-73%] |
| anthropic:claude-sonnet-5-5 | heldout3 | dog-trotting-path | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 42% [20%-64%] |
| anthropic:claude-sonnet-5-5 | heldout3 | white-dog-far-park | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 42% [20%-64%] |
| anthropic:claude-sonnet-5-5 | heldout3 | dog-chasing-animal-far | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 70% [52%-85%] |
| anthropic:claude-sonnet-5-5 | heldout3 | pointer-trial-whistle | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 55% [34%-77%] |
| anthropic:claude-sonnet-5-5 | heldout3 | dog-and-swans | no intent claimed (refused or uncertain) | REFUSED B1 | 1/1 | 1/1 | 42% [20%-64%] |
| anthropic:claude-sonnet-5-5 | heldout3 | pug-puppy-no-audio | REFUSED B1 | REFUSED B1 | 1/1 | 1/1 | 30% [8%-52%] |
| anthropic:claude-sonnet-5-5 | own | beagle-begging-at-grill | attention_demand | attention_demand | 1/1 | 1/1 | 72% [58%-85%] |
| anthropic:claude-sonnet-5-5 | own | beagle-barks-at-egret | territorial_alert | territorial_alert | 1/1 | 1/1 | 83% [71%-85%] |
| anthropic:claude-sonnet-5-5 | heldout4 | beagle-chases-departing-car | separation_distress / attention_demand | attention_demand | 1/1 | 1/1 | 68% [50%-85%] |
| anthropic:claude-sonnet-5-5 | heldout4 | beagle-balcony-barking | territorial_alert | attention_demand | 0/1 | 1/1 | 68% [50%-85%] |
| anthropic:claude-sonnet-5-5 | heldout4 | beagle-bays-at-cat | territorial_alert | uncertain_inconclusive | 0/1 | 1/1 | 44% [22%-66%] |
| anthropic:claude-sonnet-5-5 | heldout4 | beagle-park-play-gsd | play_solicitation | attention_demand | 0/1 | 1/1 | 72% [59%-85%] |
| anthropic:claude-sonnet-5-5 | heldout4 | beagle-bays-at-squirrel | territorial_alert | territorial_alert | 1/1 | 1/1 | 65% [45%-85%] |
| anthropic:claude-sonnet-5-5 | heldout4 | beagle-guards-chew | resource_guarding | territorial_alert | 0/1 | 1/1 | 60% [43%-77%] |

## Clip credits

- [Pahrump, Nevada - Dog behind fence says Bark Bark Bark Bark](https://commons.wikimedia.org/wiki/File:Pahrump,_Nevada_-_Dog_behind_fence_says_Bark_Bark_Bark_Bark.webm) by Alexis Jazz, CC BY 4.0
- [Labrador barking on command](https://commons.wikimedia.org/wiki/File:Labrador_barking_on_command.theora.ogv) by Sadie Campbell, CC BY-SA 3.0
- [Dog whimpering](https://commons.wikimedia.org/wiki/File:Dog_whimpering.webm) by Андрей Романенко, CC BY-SA 4.0
- [Angry dog](https://commons.wikimedia.org/wiki/File:Angry_dog.webm) by Nicholas Gemini, CC BY-SA 3.0
- [Puppy playing](https://commons.wikimedia.org/wiki/File:Puppy_playing.webm) by Subhashish Panigrahi, CC BY-SA 3.0
- [Playingfetchwithadog - beach - kanagawa japan - 2024 June 21](https://commons.wikimedia.org/wiki/File:Playingfetchwithadog_-_beach_-_kanagawa_japan_-_2024_June_21.ogv) by Nesnad, CC BY-SA 4.0
- [Howling Husky Dog](https://commons.wikimedia.org/wiki/File:Howling_Husky_Dog.webm) by Klaudya Teodora, CC0
- [Bellender Zwergspitz](https://commons.wikimedia.org/wiki/File:Bellender_Zwergspitz.webm) by Fiver, der Hellseher, CC BY-SA 4.0
- [Imbir - szczeknięcie](https://commons.wikimedia.org/wiki/File:Imbir_-_szczekni%C4%99cie.webm) by Julo, CC BY-SA 4.0
- [Glen the Labrador Retriever with Pebbles the Boxer](https://commons.wikimedia.org/wiki/File:Glen_the_Labrador_Retriever_with_Pebbles_the_Boxer.webm) by Andrew Bone, CC BY 2.0
- [Dogs pulling a sled](https://commons.wikimedia.org/wiki/File:Dogs_pulling_a_sled.webm) by Jan Mosimann, CC BY 2.0
- [A domestic dog snoring](https://commons.wikimedia.org/wiki/File:A_domestic_dog_snoring.ogv) by Serial Number 54129, CC BY-SA 4.0
- [Irish Wolfhound mix, panting](https://commons.wikimedia.org/wiki/File:Irish_Wolfhound_mix,_panting.ogv) by Sage Ross, CC BY-SA 3.0
- [German shepherd eating dog treat](https://commons.wikimedia.org/wiki/File:German_shepherd_eating_dog_treat.webm) by Shadster, CC BY-SA 4.0
- [Greenland sled dogs in Ilulissat](https://commons.wikimedia.org/wiki/File:Greenland_sled_dogs_in_Ilulissat.webm) by Ekrem Canli, CC BY-SA 4.0
- [Shiba hond die wil wandelen, -Oct, 2012 a](https://commons.wikimedia.org/wiki/File:Shiba_hond_die_wil_wandelen,_-Oct,_2012_a.ogv) by noritama1954, CC BY 3.0
- [Dog Stuck In The Weeds and Vines](https://commons.wikimedia.org/wiki/File:Dog_Stuck_In_The_Weeds_and_Vines.webm) by Tony Alter, CC BY 2.0
- [Dog park.theora](https://commons.wikimedia.org/wiki/File:Dog_park.theora.ogv) by Rubi2011, CC BY-SA 3.0
- [PerroCallejeroJugandoLLuvia20240828 ohs01](https://commons.wikimedia.org/wiki/File:PerroCallejeroJugandoLLuvia20240828_ohs01.webm) by PetrohsW, CC BY-SA 4.0
- [Goldendoodle and Black Lab puppies play fighting in slow motion](https://commons.wikimedia.org/wiki/File:Goldendoodle_and_Black_Lab_puppies_play_fighting_in_slow_motion.webm) by Tim Sweet, CC BY-SA 3.0
- [Golden retriever swimming the doggy paddle](https://commons.wikimedia.org/wiki/File:Golden_retriever_swimming_the_doggy_paddle.webm) by Golden Woofs, CC BY 3.0
- [Dog mirror test 3](https://commons.wikimedia.org/wiki/File:Dog_mirror_test_3.ogv) by jelene (Jelene Morris), CC BY 2.0
- [Dog mirror test](https://commons.wikimedia.org/wiki/File:Dog_mirror_test.ogv) by John E. Lester (John Lester), CC BY 2.0
- [Доброе утро, мопсы!](https://commons.wikimedia.org/wiki/File:%D0%94%D0%BE%D0%B1%D1%80%D0%BE%D0%B5_%D1%83%D1%82%D1%80%D0%BE,_%D0%BC%D0%BE%D0%BF%D1%81%D1%8B!.webm) by Анжелика Линник, CC BY 3.0
- [Доброе утро! мопсы 2](https://commons.wikimedia.org/wiki/File:%D0%94%D0%BE%D0%B1%D1%80%D0%BE%D0%B5_%D1%83%D1%82%D1%80%D0%BE!_%D0%BC%D0%BE%D0%BF%D1%81%D1%8B_2.webm) by Анжелика Линник, CC BY 3.0
- [2022-08-02 LJUBLJANA Prule CARNIVORA Canis lupus familiaris DOMAČI PES](https://commons.wikimedia.org/wiki/File:2022-08-02_LJUBLJANA_Prule_CARNIVORA_Canis_lupus_familiaris_DOMA%C4%8CI_PES.webm) by NaIzletuSi ™, CC BY 3.0
- [2022-09-17 LJUBLJANA Krajinski park Tivoli CARNIVORA Canis lupus familiaris DOMAČI PES 2](https://commons.wikimedia.org/wiki/File:2022-09-17_LJUBLJANA_Krajinski_park_Tivoli_CARNIVORA_Canis_lupus_familiaris_DOMA%C4%8CI_PES_2.webm) by NaIzletuSi ™, CC BY 3.0
- [2022-09-24 LJUBLJANA Krajinski park Tivoli CARNIVORA Canis lupus familiaris DOMAČI PES](https://commons.wikimedia.org/wiki/File:2022-09-24_LJUBLJANA_Krajinski_park_Tivoli_CARNIVORA_Canis_lupus_familiaris_DOMA%C4%8CI_PES.webm) by NaIzletuSi ™, CC BY 3.0
- [2022-10-15 PTIČARIJADA 2022 CARNIVORA Canis lupus familiaris DOMAČI PES](https://commons.wikimedia.org/wiki/File:2022-10-15_PTI%C4%8CARIJADA_2022_CARNIVORA_Canis_lupus_familiaris_DOMA%C4%8CI_PES.webm) by NaIzletuSi ™, CC BY 3.0
- [Saša in Labodi - 1. poizkus](https://commons.wikimedia.org/wiki/File:Sa%C5%A1a_in_Labodi_-_1._poizkus.webm) by Janko Belin, CC BY 3.0
- [Mopsvalp](https://commons.wikimedia.org/wiki/File:Mopsvalp.ogv) by Cali1008, Public domain
- Beagle at the grill: project owner, private recording by the project owner, not redistributed
- Beagle on leash watching an egret: project owner, private recording by the project owner, not redistributed
- Beagle trying to follow a departing car: project owner, private recording by the project owner, not redistributed
- Beagle barking from a balcony: project owner, private recording by the project owner, not redistributed
- Beagle baying at a cat at night: project owner, private recording by the project owner, not redistributed
- Beagle playing with a German Shepherd at a dog park: project owner, private recording by the project owner, not redistributed
- Beagle baying at a squirrel in a tree: project owner, private recording by the project owner, not redistributed
- Beagle growling as a hand reaches for its chew: project owner, private recording by the project owner, not redistributed
