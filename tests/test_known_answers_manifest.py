"""Offline checks on the known-answer clip manifest (no network, runs in CI).

The live run itself (scripts/run_known_answers.py) costs money and is
non-deterministic, so CI only guarantees the manifest is well-formed: every
label is a real intent, every clip is properly licensed and credited, and
every URL would pass bark-gate's own SSRF/allowlist checks.
"""

import json
import re
from pathlib import Path

from barkgate.config import validate_media_url
from barkgate.models import CANONICAL_INTENTS

MANIFEST = Path(__file__).resolve().parents[1] / "evals" / "known_answers.json"
OPEN_LICENSES = re.compile(r"^(CC0|Public domain|CC BY(-SA)? [234]\.[05])")
# The project owner's own recordings: kept in gitignored uploads/own/, never published.
OWN_LICENSE = "private recording by the project owner, not redistributed"


def _is_own(c):
    return "local_file" in c


def _clips():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))["clips"]


def test_manifest_is_well_formed():
    clips = _clips()
    assert len(clips) >= 5
    ids = [c["id"] for c in clips]
    assert len(ids) == len(set(ids)), "duplicate clip ids"
    for c in clips:
        assert re.fullmatch(r"[0-9a-f]{64}", c["sha256"]), c["id"]
        assert c["label_confidence"] in {"high", "medium", "low"}
        assert c["label_basis"].strip()
        assert c["split"] in {"tuning", "heldout", "heldout2", "heldout3", "own", "heldout4"}, c["id"]
        # Owner's clips live only in their own splits, so they never mix into the
        # Wikimedia numbers: "own" (first two, tuned on) and "heldout4" (scoring
        # rules frozen before labelling - the clean final test).
        assert (c["split"] in {"own", "heldout4"}) == _is_own(c), c["id"]
        exp = c["expected"]
        if exp["outcome"] == "translated":
            assert exp["accept_intents"], c["id"]
            assert set(exp["accept_intents"]) <= set(CANONICAL_INTENTS), c["id"]
        elif exp["outcome"] == "refused":
            assert re.fullmatch(r"B[1-7]", exp["refuse_rule"]), c["id"]
        else:
            # abstain: a clip with no barks, where the right answer is to claim nothing
            assert exp["outcome"] == "abstain", c["id"]
        # Low-confidence labels must never count toward the headline accuracy.
        if c["label_confidence"] == "low":
            assert c["scored"] is False, c["id"]


def test_every_clip_is_openly_licensed_and_credited():
    for c in _clips():
        if _is_own(c):
            assert c["license"] == OWN_LICENSE, c["id"]
            continue
        assert OPEN_LICENSES.match(c["license"]), f"{c['id']}: {c['license']}"
        assert c["author"].strip(), c["id"]
        assert c["page_url"].startswith("https://commons.wikimedia.org/wiki/File:"), c["id"]


def test_every_clip_url_passes_barkgate_url_checks():
    for c in _clips():
        if _is_own(c):
            continue
        assert "?" not in c["file_url"], f"{c['id']}: strip tracking query strings"
        url, host = validate_media_url(c["file_url"], allowed_hosts=("wikimedia.org",), resolve_dns=False)
        assert host == "upload.wikimedia.org"


def test_manifest_covers_every_outcome():
    outcomes = {c["expected"]["outcome"] for c in _clips() if c["scored"]}
    assert outcomes == {"translated", "refused", "abstain"}


def test_heldout_splits_are_big_enough_and_disjoint():
    # Held-out clips are the honest numbers; keep at least a handful scored per
    # split, and never reuse a file across splits.
    clips = _clips()
    for split in ("heldout", "heldout2", "heldout3", "heldout4"):
        assert len([c for c in clips if c["split"] == split and c["scored"]]) >= 5, split
    seen: dict[str, str] = {}
    for c in clips:
        assert c["sha256"] not in seen, f"{c['id']} reuses the file of {seen[c['sha256']]}"
        seen[c["sha256"]] = c["id"]


def test_own_clips_are_bare_filenames_with_no_urls():
    # A bare filename can't point outside uploads/own/, and no URL means nothing to download or leak.
    for c in _clips():
        if not _is_own(c):
            continue
        name = c["local_file"]
        assert name and "/" not in name and "\\" not in name and not name.startswith("."), c["id"]
        assert "file_url" not in c and "page_url" not in c, c["id"]
