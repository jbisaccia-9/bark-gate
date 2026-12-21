# Contributing

Thanks for considering a contribution. This repo is part of a small family of "-gate" projects that each enforce one measured bar before letting something ship — please keep contributions in that spirit.

## Ground rules

- **The gate must still pass in both directions.** Every PR needs to pass CI: the seeded multi-breed scenarios must clear B1–B7, and all seven counterexamples must be refused, each for its own rule alone.
- **New rule, new counterexample.** If you add a rule to `gate.py`, add a packet to `counterexamples.py` that only that rule catches, a test that makes it fire, and a test that lets it pass. A counterexample that fails for two reasons only proves one of them.
- **Universal dog coverage stays universal.** Acoustic and visual scoring must continue to normalize across breed size classes, ear/muzzle/tail morphology (including mixed/unknown dogs), age stages, and sex/neuter status — widening confidence intervals whenever anatomy or signal quality limits observation.
- **Data stays synthetic in CI, secrets stay out of git.** Every seeded fixture in `seed.py` is synthetic. Don't commit real user videos, real names, credentials, API keys, or tokens. Configuration is by environment variable *name* only in `.env.example`.

## Getting started

1. Fork the repo and clone your fork.
2. Follow the offline Quickstart in `README.md` — no API keys or external services needed.
3. Run `pytest`, the demo, `check-dir` on the counterexamples, `python scripts/make_results.py`, and `python scripts/build_site.py` before opening a PR (a test fails if `docs/index.html` is stale).
4. Install the push guard once per clone: `cp scripts/prepush_guard.sh .git/hooks/pre-push && chmod +x .git/hooks/pre-push`. It blocks pushes where any commit contains secret patterns, recordings, or `.env`/IDE files (deliberate test keys must contain `FAKE`). Git uses the copy, so copy it again whenever `scripts/prepush_guard.sh` changes. CI runs the same scan over the full history.
5. Open a PR against `main`. Small, focused PRs are easier to review than large ones.

## Code of conduct

This project follows the [Code of Conduct](CODE_OF_CONDUCT.md).
