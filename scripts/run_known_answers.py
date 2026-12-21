#!/usr/bin/env python3
"""Run the known-answer clip set (evals/known_answers.json) through bark-gate.

What it does, per clip:
  1. Downloads the clip through bark-gate's own SSRF-checked URL ingestion into
     uploads/known/ (cached; sha256-verified so a changed upstream file is caught).
  2. Runs the full pipeline + B1-B7 gate once per provider per repeat.
  3. Scores each run against the clip's expected outcome:
       translated -> gate PASS and primary_intent in accept_intents
       refused    -> gate REFUSED with the expected rule among failed_rules
       abstain    -> no intent claimed: REFUSED on any rule, or PASS with
                     uncertain_inconclusive (for clips with no barks at all)
     A run where the live provider silently fell back to offline counts as
     "provider_failed", never as right or wrong.

Every clip has a split. "tuning" clips were looked at while fixing the scorer,
so their numbers are in-sample. "heldout" clips were labelled and committed
before their first run, but later fixes were made after seeing them, so they
are no longer clean; the same goes for "heldout2", "heldout3" and "own".
"heldout4" (the owner's clips, under uploads/own/) was labelled after the
scoring rules were frozen and has never been tuned on: it is the clean test.
The report keeps the splits apart.

It writes evals/RESULTS_known_answers.md (generated - don't hand-edit).
Live providers cost money and are non-deterministic, so this is NOT run in CI.

Cost controls:
  - Visual cues from live providers are cached in uploads/known/.vision_cache/,
    one entry per clip x provider x model x prompt x repeat. Re-running after a
    scoring-only change makes ZERO live calls. --no-cache forces fresh calls.
  - --cache-only guarantees zero paid calls: clips with no cached cues fall
    back offline and are reported as provider failures, not right or wrong.
  - --max-live-calls (default 30) stops the run before it exceeds that many
    paid calls. A full live pass of every clip is clips x providers x repeats.
  - Token usage of the calls actually made is printed and written to the report.

Examples:
  python scripts/run_known_answers.py                                  # offline only, free
  python scripts/run_known_answers.py --providers scripted,gemini,anthropic --repeats 3
  python scripts/run_known_answers.py --providers openai --openai-model gpt-6.2-sol
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.error
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))  # run from a checkout without installing

from barkgate.config import load_config  # noqa: E402
from barkgate.gate import evaluate_packet  # noqa: E402
from barkgate.media import download_media_from_url  # noqa: E402
from barkgate.pipeline import analyze_clip  # noqa: E402

MANIFEST = ROOT / "evals" / "known_answers.json"
CACHE = ROOT / "uploads" / "known"
OWN_DIR = ROOT / "uploads" / "own"  # owner's own clips (gitignored, never published)
REPORT = ROOT / "evals" / "RESULTS_known_answers.md"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(clip: dict, cfg) -> Path | None:
    """Return a verified local copy of the clip, downloading it if needed.

    Clips with "local_file" are the project owner's own recordings. They live in
    the gitignored uploads/own/ folder and are never downloaded or published.
    Only the label and the sha256 fingerprint are committed. On a machine
    without the file, the clip is skipped (returns None) instead of failing.
    """
    if "local_file" in clip:
        own = OWN_DIR.resolve()
        path = (own / clip["local_file"]).resolve()
        if path.parent != own:  # bare filename only: no ../ or sub-folders
            raise RuntimeError(f"{clip['id']}: local_file must be a plain filename in uploads/own/")
        if not path.exists():
            return None
        if _sha256(path) != clip["sha256"]:
            raise RuntimeError(f"{clip['id']}: sha256 mismatch - uploads/own/{path.name} is not the pre-registered file")
        return path
    ext = Path(clip["file_url"].split("?")[0]).suffix.lower()
    cached = CACHE / f"{clip['id']}{ext}"
    if cached.exists() and _sha256(cached) == clip["sha256"]:
        return cached
    CACHE.mkdir(parents=True, exist_ok=True)
    # Wikimedia rate-limits bursts (HTTP 429); back off 10s, 20s, 40s and retry.
    for attempt in range(4):
        try:
            tmp, _meta = download_media_from_url(
                clip["file_url"], CACHE, max_mb=cfg.max_upload_mb, allowed_hosts=("wikimedia.org",)
            )
            break
        except urllib.error.HTTPError as exc:
            if exc.code != 429 or attempt == 3:
                raise
            time.sleep(10 * 2 ** attempt)
    got = _sha256(tmp)
    if got != clip["sha256"]:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"{clip['id']}: sha256 mismatch (upstream file changed?) got {got[:12]}")
    tmp.replace(cached)
    return cached


def score(clip: dict, packet, verdict) -> str:
    exp = clip["expected"]
    meta = packet.provider_meta or {}
    requested, used = meta.get("requested_provider", ""), str(meta.get("used_provider", ""))
    if requested != "scripted" and not used.startswith(requested) and verdict.passed:
        return "provider_failed"
    if exp["outcome"] == "refused":
        return "correct" if (not verdict.passed and exp["refuse_rule"] in verdict.failed_rules) else "wrong"
    if exp["outcome"] == "abstain":
        return "correct" if (not verdict.passed or packet.primary_intent == "uncertain_inconclusive") else "wrong"
    return "correct" if (verdict.passed and packet.primary_intent in exp["accept_intents"]) else "wrong"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--providers", default="scripted", help="comma list: scripted,gemini,anthropic,openai")
    ap.add_argument("--repeats", type=int, default=1, help="runs per clip per provider (consistency check)")
    ap.add_argument("--gemini-model")
    ap.add_argument("--anthropic-model")
    ap.add_argument("--openai-model")
    ap.add_argument("--only", help="comma list of clip ids to run")
    ap.add_argument("--split", choices=("all", "tuning", "heldout", "heldout2", "heldout3", "own", "heldout4"), default="all")
    ap.add_argument("--no-cache", action="store_true", help="ignore cached visual cues and call live providers again")
    ap.add_argument("--cache-only", action="store_true",
                    help="re-score from cached visual cues only; a cache miss falls back offline, never a paid call")
    ap.add_argument("--max-live-calls", type=int, default=30, help="abort before making more paid calls than this")
    ap.add_argument("--out", type=Path, default=REPORT, help="report path (default evals/RESULTS_known_answers.md)")
    args = ap.parse_args()

    for flag, var in (("gemini_model", "BARKGATE_GEMINI_MODEL"), ("anthropic_model", "BARKGATE_ANTHROPIC_MODEL"), ("openai_model", "BARKGATE_OPENAI_MODEL")):
        if getattr(args, flag):
            os.environ[var] = getattr(args, flag)

    os.chdir(ROOT)  # so load_config() finds the project .env
    clips = json.loads(MANIFEST.read_text(encoding="utf-8"))["clips"]
    if args.only:
        wanted = set(args.only.split(","))
        clips = [c for c in clips if c["id"] in wanted]
    if args.split != "all":
        clips = [c for c in clips if c["split"] == args.split]

    if args.cache_only and args.no_cache:
        raise SystemExit("--cache-only and --no-cache contradict each other")
    if args.cache_only:
        os.environ["BARKGATE_VISION_CACHE_ONLY"] = "1"
    if args.no_cache:
        os.environ.pop("BARKGATE_VISION_CACHE_DIR", None)
    else:
        os.environ["BARKGATE_VISION_CACHE_DIR"] = str(CACHE / ".vision_cache")
    spend: dict[str, Counter] = {}  # provider -> live calls, cache hits, tokens

    base_cfg = load_config()
    local = {}
    for c in clips:
        path = fetch(c, base_cfg)
        if path is None:
            print(f"skipped {c['id']}: uploads/own/{c['local_file']} is not on this machine")
            continue
        local[c["id"]] = path
        if "local_file" not in c:
            time.sleep(2)  # be polite to Wikimedia between downloads
    clips = [c for c in clips if c["id"] in local]

    providers = [p.strip() for p in args.providers.split(",") if p.strip()]
    rows: list[dict] = []
    for provider in providers:
        os.environ["BARKGATE_PROVIDER"] = provider  # shell env beats .env in load_config()
        cfg = load_config()
        model = {"gemini": cfg.gemini_model, "anthropic": cfg.anthropic_model, "openai": cfg.openai_model}.get(provider, "offline")
        for clip in clips:
            runs = []
            for rep in range(args.repeats):
                # Separate cache entry per repeat, so repeats stay real consistency checks.
                os.environ["BARKGATE_VISION_CACHE_TAG"] = f"r{rep}"
                tally = spend.setdefault(provider, Counter())
                if provider != "scripted" and tally["live_calls"] >= args.max_live_calls:
                    _print_spend(spend)
                    raise SystemExit(
                        f"\nStopped: reached --max-live-calls={args.max_live_calls} paid calls. Nothing was "
                        "written. Re-run with a higher limit if the spend is intended (cached clips are free)."
                    )
                dog = clip.get("dog", {})
                packet = analyze_clip(
                    media_path=local[clip["id"]],
                    safe_relpath=local[clip["id"]].relative_to(ROOT).as_posix(),  # uploads/known/... or uploads/own/...
                    breed=dog.get("breed"),
                    size_class=dog.get("size_class"),
                    age_stage=dog.get("age_stage"),
                    config=cfg,
                )
                verdict = evaluate_packet(packet)
                meta = packet.provider_meta or {}
                if meta.get("egress"):
                    tally["live_calls"] += 1
                    tally["input_tokens"] += int((meta.get("usage") or {}).get("input_tokens", 0))
                    tally["output_tokens"] += int((meta.get("usage") or {}).get("output_tokens", 0))
                elif meta.get("vision_cache") == "hit":
                    tally["cache_hits"] += 1
                outcome = "REFUSED " + ",".join(verdict.failed_rules) if not verdict.passed else packet.primary_intent
                runs.append({"result": score(clip, packet, verdict), "outcome": outcome, "conf": packet.confidence.formatted_range()})
            modal, modal_n = Counter(r["outcome"] for r in runs).most_common(1)[0]
            row = {
                "provider": f"{provider}:{model}" if provider != "scripted" else "scripted",
                "clip": clip["id"],
                "scored": clip["scored"],
                "split": clip["split"],
                "expected": _expected_text(clip["expected"]),
                "runs": runs,
                "correct": sum(r["result"] == "correct" for r in runs),
                "failed": sum(r["result"] == "provider_failed" for r in runs),
                "consistency": f"{modal_n}/{len(runs)}",
                "modal": modal,
            }
            rows.append(row)
            print(f"{row['provider']:28} {clip['id']:24} {row['correct']}/{len(runs)} correct  "
                  f"consistency {row['consistency']}  -> {modal}  (expected: {row['expected']})"
                  + (f"  [{row['failed']} provider failures]" if row["failed"] else ""))

    _print_spend(spend)
    _write_report(rows, providers, args, clips, spend)
    print(f"\nwrote {args.out}")
    return 0


def _spend_lines(spend: dict[str, Counter]) -> list[str]:
    return [
        f"| {prov} | {t['live_calls']} | {t['cache_hits']} | {t['input_tokens']:,} | {t['output_tokens']:,} |"
        for prov, t in spend.items()
        if prov != "scripted"
    ]


def _print_spend(spend: dict[str, Counter]) -> None:
    for prov, t in spend.items():
        if prov != "scripted":
            print(f"{prov}: {t['live_calls']} paid calls, {t['cache_hits']} cache hits, "
                  f"{t['input_tokens']:,} input / {t['output_tokens']:,} output tokens")


def _expected_text(exp: dict) -> str:
    if exp["outcome"] == "refused":
        return f"REFUSED {exp['refuse_rule']}"
    if exp["outcome"] == "abstain":
        return "no intent claimed (refused or uncertain)"
    return " / ".join(exp["accept_intents"])


def _write_report(rows: list[dict], providers: list[str], args, clips: list[dict], spend: dict[str, Counter]) -> None:
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    out = [
        "# Known-answer clip results",
        "",
        f"Generated {ts} by `scripts/run_known_answers.py --providers {','.join(providers)} --repeats {args.repeats} --split {args.split}`"
        " - every number below is captured output, not prose. Live providers are non-deterministic;",
        "re-running will vary. Clips and labels: [`known_answers.json`](known_answers.json).",
        "",
        "## Summary (scored clips only)",
        "",
        "`heldout4` = the owner's own clips, labelled and committed after the scoring rules were frozen and",
        "never tuned on - **read this row first**. Every other split is contaminated: `tuning` is",
        "in-sample, and `heldout`, `heldout2`, `heldout3` and `own` were each labelled before their first",
        "run but had fixes made after seeing them.",
        "",
        "| provider | split | correct runs | provider failures | clips fully consistent |",
        "|---|---|---|---|---|",
    ]
    for prov in dict.fromkeys(r["provider"] for r in rows):
        for split in ("heldout4", "own", "heldout3", "heldout2", "heldout", "tuning"):
            scored = [r for r in rows if r["provider"] == prov and r["scored"] and r["split"] == split]
            if not scored:
                continue
            total = sum(len(r["runs"]) for r in scored)
            correct = sum(r["correct"] for r in scored)
            failed = sum(r["failed"] for r in scored)
            consistent = sum(1 for r in scored if r["consistency"].split("/")[0] == r["consistency"].split("/")[1])
            out.append(f"| {prov} | {split} | {correct}/{total} | {failed} | {consistent}/{len(scored)} |")
    if _spend_lines(spend):
        out += ["", "## Live calls this run", "",
                "Cached visual cues are reused when nothing that shapes the request changed, so a re-score is free.", "",
                "| provider | paid calls | cache hits | input tokens | output tokens |", "|---|---|---|---|---|"]
        out += _spend_lines(spend)
    out += ["", "## Per clip", "", "| provider | split | clip | expected | got (most common) | correct | consistency | confidence (each run) |", "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        tag = "" if r["scored"] else " *(not scored)*"
        confs = ", ".join(x["conf"] for x in r["runs"])
        out.append(f"| {r['provider']} | {r['split']} | {r['clip']}{tag} | {r['expected']} | {r['modal']} | {r['correct']}/{len(r['runs'])} | {r['consistency']} | {confs} |")
    out += ["", "## Clip credits", ""]
    for c in clips:
        if "local_file" in c:
            out.append(f"- {c['title']}: {c['author']}, {c['license']}")
        else:
            out.append(f"- [{c['title']}]({c['page_url']}) by {c['author']}, {c['license']}")
    args.out.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
