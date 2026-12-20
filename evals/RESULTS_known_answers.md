# Known-answer clip results

Generated 2026-12-20 23:46 UTC by `scripts/run_known_answers.py --providers scripted,gemini,anthropic --repeats 2 --split all` - every number below is captured output, not prose. Live providers are non-deterministic;
re-running will vary. Clips and labels: [`known_answers.json`](known_answers.json).

## Summary (scored clips only)

`tuning` = in-sample (the scorer was fixed while looking at these). `heldout` = labelled and
committed before any run, never tuned on - read this row first.

| provider | split | correct runs | provider failures | clips fully consistent |
|---|---|---|---|---|
| scripted | heldout | 10/14 | 0 | 7/7 |
| scripted | tuning | 12/12 | 0 | 6/6 |
| gemini:gemini-3.8-flash | heldout | 8/14 | 0 | 7/7 |
| gemini:gemini-3.8-flash | tuning | 12/12 | 0 | 6/6 |
| anthropic:claude-sonnet-5-5 | heldout | 8/14 | 0 | 7/7 |
| anthropic:claude-sonnet-5-5 | tuning | 12/12 | 0 | 6/6 |

## Per clip

| provider | split | clip | expected | got (most common) | correct | consistency | confidence (each run) |
|---|---|---|---|---|---|---|---|
| scripted | tuning | fence-territorial | territorial_alert | territorial_alert | 2/2 | 2/2 | 63% [42%-84%], 63% [42%-84%] |
| scripted | tuning | lab-bark-on-command | attention_demand | attention_demand | 2/2 | 2/2 | 72% [54%-85%], 72% [54%-85%] |
| scripted | tuning | gsd-whimpering-at-gate | separation_distress / attention_demand | attention_demand | 2/2 | 2/2 | 66% [47%-85%], 66% [47%-85%] |
| scripted | tuning | small-dog-angry | territorial_alert / fearful_warning / resource_guarding / uncertain_inconclusive | territorial_alert | 2/2 | 2/2 | 59% [38%-81%], 59% [38%-81%] |
| scripted | tuning | puppy-playing-silent | REFUSED B1 | REFUSED B1 | 2/2 | 2/2 | 42% [20%-64%], 42% [20%-64%] |
| scripted | tuning | beach-fetch-no-audio | REFUSED B1 | REFUSED B1 | 2/2 | 2/2 | 30% [8%-52%], 30% [8%-52%] |
| scripted | tuning | husky-howling-car *(not scored)* | attention_demand / separation_distress / greeting_excitement | play_solicitation | 0/2 | 2/2 | 54% [32%-76%], 54% [32%-76%] |
| scripted | heldout | pom-tied-outside | separation_distress / attention_demand | attention_demand | 2/2 | 2/2 | 66% [48%-85%], 66% [48%-85%] |
| scripted | heldout | lab-puppy-single-bark | attention_demand / play_solicitation | REFUSED B1 | 0/2 | 2/2 | 68% [50%-85%], 68% [50%-85%] |
| scripted | heldout | lab-boxer-play-fight | play_solicitation | territorial_alert | 0/2 | 2/2 | 72% [54%-85%], 72% [54%-85%] |
| scripted | heldout | sled-run-wind | no intent claimed (refused or uncertain) | uncertain_inconclusive | 2/2 | 2/2 | 37% [15%-59%], 37% [15%-59%] |
| scripted | heldout | dogs-snoring | no intent claimed (refused or uncertain) | REFUSED B1 | 2/2 | 2/2 | 42% [20%-64%], 42% [20%-64%] |
| scripted | heldout | wolfhound-panting | no intent claimed (refused or uncertain) | REFUSED B1 | 2/2 | 2/2 | 53% [31%-75%], 53% [31%-75%] |
| scripted | heldout | gsd-eating-treat | no intent claimed (refused or uncertain) | REFUSED B1 | 2/2 | 2/2 | 42% [20%-64%], 42% [20%-64%] |
| scripted | heldout | greenland-sled-dog-chorus *(not scored)* | attention_demand / separation_distress / territorial_alert / greeting_excitement | uncertain_inconclusive | 0/2 | 2/2 | 37% [15%-59%], 37% [15%-59%] |
| gemini:gemini-3.8-flash | tuning | fence-territorial | territorial_alert | territorial_alert | 2/2 | 2/2 | 85% [74%-85%], 83% [72%-85%] |
| gemini:gemini-3.8-flash | tuning | lab-bark-on-command | attention_demand | attention_demand | 2/2 | 2/2 | 85% [76%-85%], 85% [76%-85%] |
| gemini:gemini-3.8-flash | tuning | gsd-whimpering-at-gate | separation_distress / attention_demand | attention_demand | 2/2 | 2/2 | 58% [42%-74%], 57% [40%-74%] |
| gemini:gemini-3.8-flash | tuning | small-dog-angry | territorial_alert / fearful_warning / resource_guarding / uncertain_inconclusive | territorial_alert | 2/2 | 2/2 | 75% [61%-85%], 75% [61%-85%] |
| gemini:gemini-3.8-flash | tuning | puppy-playing-silent | REFUSED B1 | REFUSED B1 | 2/2 | 2/2 | 53% [31%-74%], 52% [31%-74%] |
| gemini:gemini-3.8-flash | tuning | beach-fetch-no-audio | REFUSED B1 | REFUSED B1 | 2/2 | 2/2 | 33% [11%-55%], 33% [11%-55%] |
| gemini:gemini-3.8-flash | tuning | husky-howling-car *(not scored)* | attention_demand / separation_distress / greeting_excitement | attention_demand | 2/2 | 2/2 | 72% [56%-85%], 69% [53%-85%] |
| gemini:gemini-3.8-flash | heldout | pom-tied-outside | separation_distress / attention_demand | attention_demand | 2/2 | 2/2 | 55% [38%-72%], 54% [37%-72%] |
| gemini:gemini-3.8-flash | heldout | lab-puppy-single-bark | attention_demand / play_solicitation | REFUSED B1 | 0/2 | 2/2 | 61% [47%-76%], 61% [46%-76%] |
| gemini:gemini-3.8-flash | heldout | lab-boxer-play-fight | play_solicitation | territorial_alert | 0/2 | 2/2 | 62% [48%-76%], 62% [46%-78%] |
| gemini:gemini-3.8-flash | heldout | sled-run-wind | no intent claimed (refused or uncertain) | attention_demand | 0/2 | 2/2 | 40% [18%-62%], 40% [18%-62%] |
| gemini:gemini-3.8-flash | heldout | dogs-snoring | no intent claimed (refused or uncertain) | REFUSED B1 | 2/2 | 2/2 | 53% [31%-74%], 53% [32%-75%] |
| gemini:gemini-3.8-flash | heldout | wolfhound-panting | no intent claimed (refused or uncertain) | REFUSED B1 | 2/2 | 2/2 | 46% [27%-66%], 47% [27%-66%] |
| gemini:gemini-3.8-flash | heldout | gsd-eating-treat | no intent claimed (refused or uncertain) | REFUSED B1 | 2/2 | 2/2 | 59% [40%-79%], 59% [40%-79%] |
| gemini:gemini-3.8-flash | heldout | greenland-sled-dog-chorus *(not scored)* | attention_demand / separation_distress / territorial_alert / greeting_excitement | attention_demand | 2/2 | 2/2 | 49% [30%-68%], 45% [24%-65%] |
| anthropic:claude-sonnet-5-5 | tuning | fence-territorial | territorial_alert | territorial_alert | 2/2 | 2/2 | 84% [72%-85%], 84% [72%-85%] |
| anthropic:claude-sonnet-5-5 | tuning | lab-bark-on-command | attention_demand | attention_demand | 2/2 | 2/2 | 85% [77%-85%], 85% [77%-85%] |
| anthropic:claude-sonnet-5-5 | tuning | gsd-whimpering-at-gate | separation_distress / attention_demand | attention_demand | 2/2 | 2/2 | 59% [43%-76%], 60% [43%-76%] |
| anthropic:claude-sonnet-5-5 | tuning | small-dog-angry | territorial_alert / fearful_warning / resource_guarding / uncertain_inconclusive | territorial_alert | 2/2 | 2/2 | 60% [39%-81%], 60% [39%-81%] |
| anthropic:claude-sonnet-5-5 | tuning | puppy-playing-silent | REFUSED B1 | REFUSED B1 | 2/2 | 2/2 | 50% [28%-72%], 50% [28%-72%] |
| anthropic:claude-sonnet-5-5 | tuning | beach-fetch-no-audio | REFUSED B1 | REFUSED B1 | 2/2 | 2/2 | 33% [11%-55%], 33% [11%-55%] |
| anthropic:claude-sonnet-5-5 | tuning | husky-howling-car *(not scored)* | attention_demand / separation_distress / greeting_excitement | play_solicitation | 0/2 | 2/2 | 66% [50%-83%], 66% [50%-83%] |
| anthropic:claude-sonnet-5-5 | heldout | pom-tied-outside | separation_distress / attention_demand | attention_demand | 2/2 | 2/2 | 79% [67%-85%], 79% [67%-85%] |
| anthropic:claude-sonnet-5-5 | heldout | lab-puppy-single-bark | attention_demand / play_solicitation | REFUSED B1 | 0/2 | 2/2 | 61% [46%-76%], 61% [46%-76%] |
| anthropic:claude-sonnet-5-5 | heldout | lab-boxer-play-fight | play_solicitation | territorial_alert | 0/2 | 2/2 | 62% [46%-78%], 62% [46%-78%] |
| anthropic:claude-sonnet-5-5 | heldout | sled-run-wind | no intent claimed (refused or uncertain) | attention_demand | 0/2 | 2/2 | 40% [18%-62%], 39% [17%-61%] |
| anthropic:claude-sonnet-5-5 | heldout | dogs-snoring | no intent claimed (refused or uncertain) | REFUSED B1 | 2/2 | 2/2 | 52% [31%-74%], 52% [31%-74%] |
| anthropic:claude-sonnet-5-5 | heldout | wolfhound-panting | no intent claimed (refused or uncertain) | REFUSED B1 | 2/2 | 2/2 | 47% [28%-67%], 47% [28%-67%] |
| anthropic:claude-sonnet-5-5 | heldout | gsd-eating-treat | no intent claimed (refused or uncertain) | REFUSED B1 | 2/2 | 2/2 | 52% [30%-74%], 54% [34%-75%] |
| anthropic:claude-sonnet-5-5 | heldout | greenland-sled-dog-chorus *(not scored)* | attention_demand / separation_distress / territorial_alert / greeting_excitement | play_solicitation | 0/2 | 2/2 | 39% [17%-61%], 41% [19%-63%] |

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
