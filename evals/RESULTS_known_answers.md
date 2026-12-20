# Known-answer clip results

Generated 2026-12-20 21:20 UTC by `scripts/run_known_answers.py --providers scripted,gemini,anthropic --repeats 2` - every number below is captured output, not prose. Live providers are non-deterministic;
re-running will vary. Clips and labels: [`known_answers.json`](known_answers.json).

## Summary (scored clips only)

| provider | correct runs | provider failures | clips fully consistent |
|---|---|---|---|
| scripted | 4/12 | 0 | 6/6 |
| gemini:gemini-3.8-flash | 8/12 | 0 | 5/6 |
| anthropic:claude-sonnet-5-5 | 8/12 | 0 | 6/6 |

## Per clip

| provider | clip | expected | got (most common) | correct | consistency | confidence (each run) |
|---|---|---|---|---|---|---|
| scripted | fence-territorial | territorial_alert | play_solicitation | 0/2 | 2/2 | 57% [36%-78%], 57% [36%-78%] |
| scripted | lab-bark-on-command | attention_demand | pain_or_discomfort | 0/2 | 2/2 | 67% [49%-85%], 67% [49%-85%] |
| scripted | gsd-whimpering-at-gate | separation_distress / attention_demand | pain_or_discomfort | 0/2 | 2/2 | 65% [46%-84%], 65% [46%-84%] |
| scripted | small-dog-angry | territorial_alert / fearful_warning / resource_guarding / uncertain_inconclusive | attention_demand | 0/2 | 2/2 | 58% [36%-79%], 58% [36%-79%] |
| scripted | puppy-playing-silent | REFUSED B1 | REFUSED B1 | 2/2 | 2/2 | 44% [22%-66%], 44% [22%-66%] |
| scripted | beach-fetch-no-audio | REFUSED B1 | REFUSED B1 | 2/2 | 2/2 | 32% [10%-54%], 32% [10%-54%] |
| scripted | husky-howling-car *(not scored)* | attention_demand / separation_distress / greeting_excitement | play_solicitation | 0/2 | 2/2 | 55% [33%-77%], 55% [33%-77%] |
| gemini:gemini-3.8-flash | fence-territorial | territorial_alert | territorial_alert | 2/2 | 2/2 | 60% [44%-77%], 59% [41%-76%] |
| gemini:gemini-3.8-flash | lab-bark-on-command | attention_demand | attention_demand | 2/2 | 2/2 | 62% [48%-76%], 62% [47%-77%] |
| gemini:gemini-3.8-flash | gsd-whimpering-at-gate | separation_distress / attention_demand | pain_or_discomfort | 0/2 | 1/2 | 54% [36%-71%], 58% [42%-75%] |
| gemini:gemini-3.8-flash | small-dog-angry | territorial_alert / fearful_warning / resource_guarding / uncertain_inconclusive | attention_demand | 0/2 | 2/2 | 46% [26%-66%], 46% [25%-66%] |
| gemini:gemini-3.8-flash | puppy-playing-silent | REFUSED B1 | REFUSED B1 | 2/2 | 2/2 | 34% [12%-56%], 34% [12%-56%] |
| gemini:gemini-3.8-flash | beach-fetch-no-audio | REFUSED B1 | REFUSED B1 | 2/2 | 2/2 | 37% [15%-59%], 36% [14%-58%] |
| gemini:gemini-3.8-flash | husky-howling-car *(not scored)* | attention_demand / separation_distress / greeting_excitement | attention_demand | 1/2 | 1/2 | 60% [44%-76%], 67% [51%-84%] |
| anthropic:claude-sonnet-5-5 | fence-territorial | territorial_alert | territorial_alert | 2/2 | 2/2 | 59% [42%-76%], 59% [42%-76%] |
| anthropic:claude-sonnet-5-5 | lab-bark-on-command | attention_demand | attention_demand | 2/2 | 2/2 | 62% [48%-76%], 62% [48%-76%] |
| anthropic:claude-sonnet-5-5 | gsd-whimpering-at-gate | separation_distress / attention_demand | territorial_alert | 0/2 | 2/2 | 57% [41%-73%], 57% [41%-74%] |
| anthropic:claude-sonnet-5-5 | small-dog-angry | territorial_alert / fearful_warning / resource_guarding / uncertain_inconclusive | attention_demand | 0/2 | 2/2 | 58% [37%-80%], 58% [37%-80%] |
| anthropic:claude-sonnet-5-5 | puppy-playing-silent | REFUSED B1 | REFUSED B1 | 2/2 | 2/2 | 31% [9%-53%], 31% [9%-53%] |
| anthropic:claude-sonnet-5-5 | beach-fetch-no-audio | REFUSED B1 | REFUSED B1 | 2/2 | 2/2 | 36% [14%-58%], 36% [14%-58%] |
| anthropic:claude-sonnet-5-5 | husky-howling-car *(not scored)* | attention_demand / separation_distress / greeting_excitement | play_solicitation | 0/2 | 2/2 | 67% [50%-84%], 67% [50%-84%] |

## Clip credits

- [Pahrump, Nevada - Dog behind fence says Bark Bark Bark Bark](https://commons.wikimedia.org/wiki/File:Pahrump,_Nevada_-_Dog_behind_fence_says_Bark_Bark_Bark_Bark.webm) by Alexis Jazz, CC BY 4.0
- [Labrador barking on command](https://commons.wikimedia.org/wiki/File:Labrador_barking_on_command.theora.ogv) by Sadie Campbell, CC BY-SA 3.0
- [Dog whimpering](https://commons.wikimedia.org/wiki/File:Dog_whimpering.webm) by Андрей Романенко, CC BY-SA 4.0
- [Angry dog](https://commons.wikimedia.org/wiki/File:Angry_dog.webm) by Nicholas Gemini, CC BY-SA 3.0
- [Puppy playing](https://commons.wikimedia.org/wiki/File:Puppy_playing.webm) by Subhashish Panigrahi, CC BY-SA 3.0
- [Playingfetchwithadog - beach - kanagawa japan - 2024 June 21](https://commons.wikimedia.org/wiki/File:Playingfetchwithadog_-_beach_-_kanagawa_japan_-_2024_June_21.ogv) by Nesnad, CC BY-SA 4.0
- [Howling Husky Dog](https://commons.wikimedia.org/wiki/File:Howling_Husky_Dog.webm) by Klaudya Teodora, CC0
