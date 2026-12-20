"""Tests for B1-B7 gate enforcement in both directions: happy path and isolated counterexamples."""

import copy
from pathlib import Path

from barkgate.counterexamples import COUNTEREXAMPLE_DESCRIPTIONS, build_counterexamples
from barkgate.demo import run_demo
from barkgate.gate import check_directory, evaluate_packet
from barkgate.pipeline import analyze_clip
from barkgate.seed import SEED_SCENARIOS, seed_corpus


def test_seeded_happy_path_clears_all_seven_rules(tmp_path: Path):
    data_dir = tmp_path / "data"
    out_dir = tmp_path / "run"
    seed_corpus(data_dir)
    summaries = run_demo(data_dir, out_dir)
    assert len(summaries) == len(SEED_SCENARIOS)

    expected_map = {s["slug"]: s["expected_intent"] for s in SEED_SCENARIOS}
    for s in summaries:
        assert s["passed"] is True, f"{s['slug']} failed: {s['failed_rules']}"
        assert s["intent"] == expected_map[s["slug"]], f"{s['slug']} got {s['intent']}"

    checked = check_directory(out_dir, data_dir=data_dir)
    assert len(checked) == len(SEED_SCENARIOS)
    assert all(v.passed for _, v in checked)


def test_every_counterexample_fails_strictly_for_its_own_rule(tmp_path: Path):
    data_dir = tmp_path / "data"
    cx_dir = tmp_path / "cx"
    seed_corpus(data_dir)
    build_counterexamples(data_dir, cx_dir)

    results = dict(check_directory(cx_dir, data_dir=data_dir))
    assert set(results.keys()) == set(COUNTEREXAMPLE_DESCRIPTIONS.keys())

    for slug, (expected_rule, _) in COUNTEREXAMPLE_DESCRIPTIONS.items():
        verdict = results[slug]
        assert verdict.passed is False, f"{slug} unexpectedly passed"
        assert verdict.failed_rules == [expected_rule], (
            f"{slug} expected ONLY [{expected_rule}], got {verdict.failed_rules}: "
            f"{[(r.rule, r.reason) for r in verdict.rules if not r.passed]}"
        )


def test_isolated_subrule_checks(tmp_path: Path):
    data_dir = tmp_path / "data"
    seed_corpus(data_dir)
    wav = data_dir / "clips" / "03-frenchie-attention-docked.wav"
    base = analyze_clip(media_path=wav, safe_relpath="data/clips/03-frenchie-attention-docked.wav")
    assert evaluate_packet(base).passed is True

    # B2 isolated: contradictory visual citation
    p_b2 = copy.deepcopy(base)
    p_b2.evidence_citations.append("vision.posture=play_bow")
    assert evaluate_packet(p_b2).failed_rules == ["B2"]

    # B3 isolated: fabricated occluded tail ONLY (normalization still True)
    p_b3 = copy.deepcopy(base)
    p_b3.vision.tail = "loose_wag"
    p_b3.evidence_citations.append("vision.tail=loose_wag")
    assert evaluate_packet(p_b3).failed_rules == ["B3"]

    # B4 isolated: low SNR overconfidence (>65%)
    p_b4 = copy.deepcopy(base)
    p_b4.acoustics.snr_db = 6.0
    p_b4.confidence.point_pct = 74.0
    p_b4.confidence.low_pct = 62.0
    p_b4.confidence.high_pct = 84.0
    for tr in p_b4.translations.values():
        tr.confidence_str = p_b4.confidence.formatted_range()
    assert evaluate_packet(p_b4).failed_rules == ["B4"]

    # B6 isolated: joke phrasing on welfare-sensitive packet even when welfare_flag=True
    pain_wav = data_dir / "clips" / "04-senior-golden-discomfort.wav"
    pain = analyze_clip(media_path=pain_wav, safe_relpath="data/clips/04-senior-golden-discomfort.wav")
    assert evaluate_packet(pain).passed is True
    pain.translations["en"].translation = "Lol just kidding, I'm being a drama queen!"
    assert evaluate_packet(pain).failed_rules == ["B6"]

    # B7 isolated: secret leak alone
    p_b7 = copy.deepcopy(base)
    p_b7.provider_meta["leaked"] = "AIzaSyD-FAKE-TEST-KEY-1234567890ABCDEF"
    assert evaluate_packet(p_b7).failed_rules == ["B7"]
