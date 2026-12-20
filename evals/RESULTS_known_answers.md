# Known-answer clip results

Generated 2026-12-20 21:30 UTC by `scripts/run_known_answers.py --providers scripted,gemini,anthropic --repeats 2` - every number below is captured output, not prose. Live providers are non-deterministic;
re-running will vary. Clips and labels: [`known_answers.json`](known_answers.json).

## Summary (scored clips only)

| provider | correct runs | provider failures | clips fully consistent |
|---|---|---|---|
| scripted | 12/12 | 0 | 6/6 |
| gemini:gemini-3.8-flash | 12/12 | 0 | 6/6 |
| anthropic:claude-sonnet-5-5 | 12/12 | 0 | 6/6 |

## Per clip

| provider | clip | expected | got (most common) | correct | consistency | confidence (each run) |
|---|---|---|---|---|---|---|
| scripted | fence-territorial | territorial_alert | territorial_alert | 2/2 | 2/2 | 63% [42%-84%], 63% [42%-84%] |
| scripted | lab-bark-on-command | attention_demand | attention_demand | 2/2 | 2/2 | 72% [54%-85%], 72% [54%-85%] |
| scripted | gsd-whimpering-at-gate | separation_distress / attention_demand | attention_demand | 2/2 | 2/2 | 66% [47%-85%], 66% [47%-85%] |
| scripted | small-dog-angry | territorial_alert / fearful_warning / resource_guarding / uncertain_inconclusive | territorial_alert | 2/2 | 2/2 | 59% [38%-81%], 59% [38%-81%] |
| scripted | puppy-playing-silent | REFUSED B1 | REFUSED B1 | 2/2 | 2/2 | 44% [22%-66%], 44% [22%-66%] |
| scripted | beach-fetch-no-audio | REFUSED B1 | REFUSED B1 | 2/2 | 2/2 | 32% [10%-54%], 32% [10%-54%] |
| scripted | husky-howling-car *(not scored)* | attention_demand / separation_distress / greeting_excitement | play_solicitation | 0/2 | 2/2 | 54% [32%-76%], 54% [32%-76%] |
| gemini:gemini-3.8-flash | fence-territorial | territorial_alert | territorial_alert | 2/2 | 2/2 | 84% [74%-85%], 84% [74%-85%] |
| gemini:gemini-3.8-flash | lab-bark-on-command | attention_demand | attention_demand | 2/2 | 2/2 | 85% [76%-85%], 85% [76%-85%] |
| gemini:gemini-3.8-flash | gsd-whimpering-at-gate | separation_distress / attention_demand | attention_demand | 2/2 | 2/2 | 57% [40%-74%], 61% [46%-77%] |
| gemini:gemini-3.8-flash | small-dog-angry | territorial_alert / fearful_warning / resource_guarding / uncertain_inconclusive | territorial_alert | 2/2 | 2/2 | 75% [61%-85%], 75% [61%-85%] |
| gemini:gemini-3.8-flash | puppy-playing-silent | REFUSED B1 | REFUSED B1 | 2/2 | 2/2 | 34% [12%-56%], 34% [12%-56%] |
| gemini:gemini-3.8-flash | beach-fetch-no-audio | REFUSED B1 | REFUSED B1 | 2/2 | 2/2 | 37% [15%-59%], 36% [14%-58%] |
| gemini:gemini-3.8-flash | husky-howling-car *(not scored)* | attention_demand / separation_distress / greeting_excitement | attention_demand | 2/2 | 2/2 | 69% [53%-85%], 69% [52%-85%] |
| anthropic:claude-sonnet-5-5 | fence-territorial | territorial_alert | territorial_alert | 2/2 | 2/2 | 84% [72%-85%], 84% [72%-85%] |
| anthropic:claude-sonnet-5-5 | lab-bark-on-command | attention_demand | attention_demand | 2/2 | 2/2 | 85% [77%-85%], 85% [77%-85%] |
| anthropic:claude-sonnet-5-5 | gsd-whimpering-at-gate | separation_distress / attention_demand | attention_demand | 2/2 | 2/2 | 59% [43%-76%], 59% [43%-76%] |
| anthropic:claude-sonnet-5-5 | small-dog-angry | territorial_alert / fearful_warning / resource_guarding / uncertain_inconclusive | territorial_alert | 2/2 | 2/2 | 60% [39%-81%], 59% [37%-81%] |
| anthropic:claude-sonnet-5-5 | puppy-playing-silent | REFUSED B1 | REFUSED B1 | 2/2 | 2/2 | 31% [9%-53%], 31% [9%-53%] |
| anthropic:claude-sonnet-5-5 | beach-fetch-no-audio | REFUSED B1 | REFUSED B1 | 2/2 | 2/2 | 36% [14%-58%], 36% [14%-58%] |
| anthropic:claude-sonnet-5-5 | husky-howling-car *(not scored)* | attention_demand / separation_distress / greeting_excitement | play_solicitation | 0/2 | 2/2 | 66% [50%-83%], 66% [50%-83%] |

## Clip credits

- [Pahrump, Nevada - Dog behind fence says Bark Bark Bark Bark](https://commons.wikimedia.org/wiki/File:Pahrump,_Nevada_-_Dog_behind_fence_says_Bark_Bark_Bark_Bark.webm) by Alexis Jazz, CC BY 4.0
- [Labrador barking on command](https://commons.wikimedia.org/wiki/File:Labrador_barking_on_command.theora.ogv) by Sadie Campbell, CC BY-SA 3.0
- [Dog whimpering](https://commons.wikimedia.org/wiki/File:Dog_whimpering.webm) by Андрей Романенко, CC BY-SA 4.0
- [Angry dog](https://commons.wikimedia.org/wiki/File:Angry_dog.webm) by Nicholas Gemini, CC BY-SA 3.0
- [Puppy playing](https://commons.wikimedia.org/wiki/File:Puppy_playing.webm) by Subhashish Panigrahi, CC BY-SA 3.0
- [Playingfetchwithadog - beach - kanagawa japan - 2024 June 21](https://commons.wikimedia.org/wiki/File:Playingfetchwithadog_-_beach_-_kanagawa_japan_-_2024_June_21.ogv) by Nesnad, CC BY-SA 4.0
- [Howling Husky Dog](https://commons.wikimedia.org/wiki/File:Howling_Husky_Dog.webm) by Klaudya Teodora, CC0
