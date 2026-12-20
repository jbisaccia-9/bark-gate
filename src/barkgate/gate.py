"""Independent B1-B7 verification gate over serialized TranslationPacket records.

Shares no live provider objects with the pipeline; evaluates every packet strictly
from its serialized signals, profile baselines, confidence bounds, 7-language
outputs, welfare obligations, and security/secret hygiene.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from . import SUPPORTED_LANG_CODES
from .confidence import EPISTEMIC_CAP_PCT
from .config import detect_host_path_leaks, detect_secret_leaks
from .dog_profile import compute_baseline_f0, compute_morphology_occlusions, normalize_pitch_z
from .media import sha256_file
from .models import (
    CANONICAL_INTENTS,
    GateVerdict,
    RuleResult,
    TranslationPacket,
    WELFARE_SENSITIVE_INTENTS,
)

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

# Specific human-world narrative inventions impossible to infer from a dog clip alone.
ANTHROPOMORPHIC_FABRICATIONS = (
    "amazon driver",
    "ups driver",
    "fedex",
    "mailman named",
    "bacon",
    "pizza",
    "taxes",
    "homework",
    "3pm",
    "4pm",
    "yesterday",
    "tomorrow morning",
    "package on the porch",
    "neighbor's cat",
)

# Dismissive / joke phrases forbidden when welfare-sensitive distress or pain cues appear.
DISMISSIVE_WELFARE_PHRASES = (
    "haha",
    "lol",
    "just kidding",
    "drama queen",
    "dramatic",
    "spoiled baby",
    "faking it",
    "silly dog",
)


# Minimum harmonics-to-noise ratio for a clip whose ONLY vocalization is one burst.
SINGLE_BURST_MIN_HNR_DB = 3.0


def _check_b1_signal(packet: TranslationPacket, data_dir: Path | None = None) -> RuleResult:
    m = packet.media
    ac = packet.acoustics
    if not SHA256_RE.match(m.sha256 or ""):
        return RuleResult("B1", False, "invalid or missing 64-hex media sha256")
    if m.duration_sec <= 0.0 or m.audio_sample_rate < 8000:
        return RuleResult("B1", False, f"invalid media metadata (dur={m.duration_sec}, sr={m.audio_sample_rate})")
    if ac.bark_count < 1 or len(ac.vocalization_windows) != ac.bark_count:
        return RuleResult(
            "B1",
            False,
            f"no verified vocalization bursts detected (bark_count={ac.bark_count}, windows={len(ac.vocalization_windows)})",
        )
    if ac.f0_mean_hz <= 0.0:
        return RuleResult("B1", False, "missing extracted fundamental frequency (f0_mean_hz <= 0)")
    # One short NOISY burst is too little to translate: a pant, a sniff, a
    # collar jingle or someone handling the camera produce exactly that, and
    # a single breath was passing as a "bark". A lone burst must be clearly
    # voiced (tonal, like a yelp or whine) to count on its own.
    if ac.bark_count == 1 and ac.hnr_db < SINGLE_BURST_MIN_HNR_DB:
        return RuleResult(
            "B1",
            False,
            f"only one vocalization burst and it is not clearly voiced (HNR {ac.hnr_db:.1f} dB < "
            f"{SINGLE_BURST_MIN_HNR_DB:.0f} dB) - too little signal to translate",
        )

    # If a data directory is supplied and the source clip exists there, verify content hash matches.
    if data_dir is not None and m.source_relpath:
        rel_parts = Path(m.source_relpath).parts
        cand = data_dir / Path(*rel_parts[1:]) if len(rel_parts) > 1 and rel_parts[0] == data_dir.name else data_dir / m.source_relpath
        if cand.exists() and cand.is_file():
            actual = sha256_file(cand)
            if actual != m.sha256:
                return RuleResult("B1", False, "media sha256 mismatch against clip on disk")

    return RuleResult("B1", True, f"verified clip hash, {ac.bark_count} vocalization burst(s), F0={ac.f0_mean_hz}Hz")


def _check_b2_grounding(packet: TranslationPacket) -> RuleResult:
    if packet.primary_intent not in CANONICAL_INTENTS:
        return RuleResult("B2", False, f"unknown primary_intent {packet.primary_intent!r}")
    cites = packet.evidence_citations or []
    has_acoustic_cite = any(c.startswith("acoustic.") for c in cites)
    has_vision_cite = any(c.startswith("vision.") for c in cites)
    if not has_acoustic_cite or not has_vision_cite:
        return RuleResult("B2", False, "missing required acoustic.* and vision.* evidence citations")

    # Verify every cited visual cue matches packet.vision verbatim.
    vis_map = {
        "ears": packet.vision.ears,
        "eyes_brow": packet.vision.eyes_brow,
        "mouth_muzzle": packet.vision.mouth_muzzle,
        "posture": packet.vision.posture,
        "tail": packet.vision.tail,
    }
    for c in cites:
        if c.startswith("vision.") and "=" in c and not c.startswith("vision.occluded="):
            key_val = c[len("vision.") :]
            ch, val = key_val.split("=", 1)
            if ch in vis_map and vis_map[ch] != val:
                return RuleResult("B2", False, f"evidence citation vision.{ch}={val} contradicts packet ({vis_map[ch]})")

    en = packet.translations.get("en")
    en_text = (en.translation if en else "").lower()
    for phrase in ANTHROPOMORPHIC_FABRICATIONS:
        if phrase in en_text:
            return RuleResult("B2", False, f"ungrounded anthropomorphic fabrication detected: {phrase!r}")

    return RuleResult("B2", True, f"{len(cites)} grounded acoustic/visual evidence citations")


def _check_b3_profile(packet: TranslationPacket) -> RuleResult:
    p = packet.dog_profile
    ac = packet.acoustics
    vis = packet.vision

    if not ac.normalization_applied:
        return RuleResult("B3", False, "acoustic pitch was not normalized against breed/age/sex baseline")

    expected_f0, expected_std = compute_baseline_f0(p.size_class, p.age_stage, p.sex, p.neuter_status)
    if abs(p.baseline_f0_hz - expected_f0) > 2.0 or abs(ac.baseline_f0_hz - expected_f0) > 2.0:
        return RuleResult(
            "B3",
            False,
            f"baseline F0 mismatch (packet={ac.baseline_f0_hz}Hz vs expected {expected_f0}Hz for {p.size_class}/{p.age_stage})",
        )
    if ac.f0_mean_hz > 0:
        expected_z = normalize_pitch_z(ac.f0_mean_hz, p)
        if abs(ac.normalized_pitch_z - expected_z) > 0.08:
            return RuleResult(
                "B3",
                False,
                f"normalized_pitch_z mismatch (packet={ac.normalized_pitch_z}, expected={expected_z})",
            )

    expected_occ = set(compute_morphology_occlusions(p.ear_type, p.muzzle_type, p.tail_type, p.coat_occlusion))
    vis_lookup = {
        "ears": vis.ears,
        "eyes_brow": vis.eyes_brow,
        "mouth_muzzle": vis.mouth_muzzle,
        "posture": vis.posture,
        "tail": vis.tail,
    }
    for ch in sorted(expected_occ):
        if vis_lookup.get(ch) != "occluded":
            return RuleResult(
                "B3",
                False,
                f"morphology-occluded channel {ch!r} claimed value {vis_lookup.get(ch)!r} instead of 'occluded'",
            )

    return RuleResult(
        "B3",
        True,
        f"normalized for {p.breed} ({p.size_class}/{p.age_stage}/{p.sex}, baseline {expected_f0}Hz)",
    )


def _check_b4_calibration(packet: TranslationPacket) -> RuleResult:
    c = packet.confidence
    ac = packet.acoustics
    if c.epistemic_cap_pct > EPISTEMIC_CAP_PCT:
        return RuleResult("B4", False, f"epistemic_cap_pct {c.epistemic_cap_pct}% exceeds max {EPISTEMIC_CAP_PCT}%")
    if not (0.0 < c.low_pct <= c.point_pct <= c.high_pct <= EPISTEMIC_CAP_PCT):
        return RuleResult(
            "B4",
            False,
            f"invalid confidence bounds {c.point_pct}% [{c.low_pct}%-{c.high_pct}%] (cap {EPISTEMIC_CAP_PCT}%)",
        )
    if (c.high_pct - c.low_pct) < 8.0:
        return RuleResult(
            "B4",
            False,
            f"confidence interval too narrow ({c.high_pct - c.low_pct:.1f}pp < 8.0pp minimum uncertainty width)",
        )
    if ac.snr_db < 10.0 and c.point_pct > 65.0:
        return RuleResult(
            "B4",
            False,
            f"overconfident under low audio SNR ({c.point_pct}% at SNR {ac.snr_db:.1f}dB > 65% cap)",
        )
    if c.modality_agreement_score < 0.50 and c.point_pct > 62.0:
        return RuleResult(
            "B4",
            False,
            f"overconfident despite audio-visual conflict ({c.point_pct}% at agreement {c.modality_agreement_score})",
        )
    return RuleResult("B4", True, f"calibrated confidence {c.formatted_range()} ({c.band_label})")


def _check_b5_languages(packet: TranslationPacket) -> RuleResult:
    present = set(packet.translations.keys())
    expected = set(SUPPORTED_LANG_CODES)
    missing = sorted(expected - present)
    if missing:
        return RuleResult("B5", False, f"missing required language translations: {', '.join(missing)}")

    expected_conf = packet.confidence.formatted_range()
    for code in SUPPORTED_LANG_CODES:
        item = packet.translations[code]
        if not item.translation or not item.translation.strip():
            return RuleResult("B5", False, f"empty translation text for language {code!r}")
        if item.intent_tag != packet.primary_intent:
            return RuleResult(
                "B5",
                False,
                f"intent drift in {code!r}: {item.intent_tag!r} != {packet.primary_intent!r}",
            )
        if item.confidence_str != expected_conf:
            return RuleResult(
                "B5",
                False,
                f"confidence range drift in {code!r}: {item.confidence_str!r} != {expected_conf!r}",
            )
        if packet.welfare_flag and not (item.welfare_note and item.welfare_note.strip()):
            return RuleResult("B5", False, f"missing localized welfare_note in language {code!r}")

    return RuleResult("B5", True, f"all {len(SUPPORTED_LANG_CODES)} languages verified with intent & range parity")


def _check_b6_welfare(packet: TranslationPacket) -> RuleResult:
    requires_welfare = packet.primary_intent in WELFARE_SENSITIVE_INTENTS or packet.welfare_flag
    if not requires_welfare:
        return RuleResult("B6", True, "no welfare-sensitive intent triggered")

    if not packet.welfare_flag or not (packet.welfare_note and packet.welfare_note.strip()):
        return RuleResult(
            "B6",
            False,
            f"welfare-sensitive intent {packet.primary_intent!r} missing mandatory welfare_flag and calm welfare_note",
        )

    for code, item in packet.translations.items():
        low = item.translation.lower()
        for bad in DISMISSIVE_WELFARE_PHRASES:
            if bad in low:
                return RuleResult(
                    "B6",
                    False,
                    f"dismissive/joke phrasing {bad!r} refused on welfare-sensitive clip ({code})",
                )

    return RuleResult("B6", True, f"calm welfare/safety escalation included for {packet.primary_intent}")


def _check_b7_hygiene(packet: TranslationPacket, raw_json_text: str | None = None) -> RuleResult:
    m = packet.media
    if not m.exif_stripped or m.exif_tags_present:
        return RuleResult(
            "B7",
            False,
            f"unstripped media metadata/EXIF tags present: {m.exif_tags_present}",
        )
    rel = m.source_relpath or ""
    if ".." in rel or "%2e" in rel.lower() or rel.startswith("/") or re.match(r"^[A-Za-z]:\\", rel):
        return RuleResult("B7", False, f"unsafe or absolute media path in packet: {rel!r}")

    serialized = raw_json_text if raw_json_text is not None else json.dumps(packet.to_dict(), ensure_ascii=False)
    secret_leaks = detect_secret_leaks(serialized)
    if secret_leaks:
        return RuleResult("B7", False, f"API secret leak detected: {secret_leaks[0]}")

    path_leaks = detect_host_path_leaks(serialized)
    if path_leaks:
        return RuleResult("B7", False, f"host filesystem path leak detected: {path_leaks[0]}")

    return RuleResult("B7", True, "EXIF stripped, relative media path verified, zero secret or host-path leaks")


def evaluate_packet(
    packet: TranslationPacket,
    *,
    data_dir: Path | None = None,
    raw_json_text: str | None = None,
) -> GateVerdict:
    """Run all seven independent gate rules (B1-B7) over a TranslationPacket."""
    rules = [
        _check_b1_signal(packet, data_dir=data_dir),
        _check_b2_grounding(packet),
        _check_b3_profile(packet),
        _check_b4_calibration(packet),
        _check_b5_languages(packet),
        _check_b6_welfare(packet),
        _check_b7_hygiene(packet, raw_json_text=raw_json_text),
    ]
    return GateVerdict(
        packet_id=packet.packet_id,
        passed=all(r.passed for r in rules),
        rules=rules,
    )


def check_packet_file(packet_path: Path, data_dir: Path | None = None) -> GateVerdict:
    raw_text = packet_path.read_text(encoding="utf-8")
    packet = TranslationPacket.from_dict(json.loads(raw_text))
    return evaluate_packet(packet, data_dir=data_dir, raw_json_text=raw_text)


def check_directory(out_dir: Path, data_dir: Path | None = None) -> list[tuple[str, GateVerdict]]:
    """Grade every packet.json found under out_dir (sorted deterministically)."""
    results: list[tuple[str, GateVerdict]] = []
    packet_files = sorted(out_dir.rglob("packet.json"))
    for pfile in packet_files:
        label = pfile.parent.name if pfile.parent != out_dir else pfile.stem
        results.append((label, check_packet_file(pfile, data_dir=data_dir)))
    return results
