## What does this change?

## Why?

## Checklist
- [ ] Gate still passes both ways locally: `check-dir out/run` is 6/6 PASS and `check-dir out/cx` refuses all 7, each for its own rule
- [ ] A new or changed gate rule comes with its own isolated counterexample and tests
- [ ] `python scripts/build_site.py` re-run (`docs/index.html` fresh) and `RESULTS.md` regenerated via `scripts/make_results.py`
- [ ] No real user videos, PII, credentials, or API keys added (deliberate test keys contain `FAKE`)
