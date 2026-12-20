"""Tests for real WAV synthesis, acoustic DSP extraction, and calibrated confidence bounds."""

from pathlib import Path

from barkgate import SUPPORTED_LANG_CODES
from barkgate.acoustics import analyze_wav
from barkgate.confidence import EPISTEMIC_CAP_PCT, infer_intent_and_confidence
from barkgate.dog_profile import resolve_dog_profile
from barkgate.media import synthesize_canine_wav
from barkgate.translate import build_translations
from barkgate.vision import build_visual_cues


def test_real_dsp_detects_rising_play_barks(tmp_path: Path):
    wav = synthesize_canine_wav(
        tmp_path / "play.wav",
        f0_start_hz=450.0,
        f0_end_hz=590.0,
        bark_count=3,
        bark_duration_sec=0.22,
        inter_bark_gap_sec=0.20,
        roughness=0.10,
        snr_db=24.0,
    )
    profile = resolve_dog_profile("Border Collie", age_stage="adult", sex="female")
    ac = analyze_wav(wav, profile)
    assert ac.bark_count == 3
    assert 440.0 <= ac.f0_mean_hz <= 600.0
    assert ac.intonation_contour == "rising"
    assert ac.normalization_applied is True
    assert ac.normalized_pitch_z > 0.5


def test_confidence_widens_on_occlusion_and_conflict(tmp_path: Path):
    wav = synthesize_canine_wav(
        tmp_path / "harsh.wav",
        f0_start_hz=210.0,
        f0_end_hz=175.0,
        bark_count=3,
        roughness=0.65,
        snr_db=20.0,
    )
    gsd = resolve_dog_profile("German Shepherd", age_stage="adult", sex="male", neuter_status="intact")
    ac = analyze_wav(wav, gsd)

    aligned_vis = build_visual_cues(
        {
            "ears": "forward_erect",
            "eyes_brow": "hard_stare",
            "mouth_muzzle": "tense_closed",
            "posture": "stiff_forward",
            "tail": "high_stiff",
            "frame_sharpness": 0.90,
            "visible_face_ratio": 0.90,
        },
        gsd,
    )
    conflicting_vis = build_visual_cues(
        {
            "ears": "relaxed",
            "eyes_brow": "soft_blinking",
            "mouth_muzzle": "play_grin",
            "posture": "play_bow",
            "tail": "loose_wag",
            "frame_sharpness": 0.90,
            "visible_face_ratio": 0.90,
        },
        gsd,
    )

    _, _, conf_aligned, _, _ = infer_intent_and_confidence(ac, aligned_vis, gsd)
    _, _, conf_conflict, _, _ = infer_intent_and_confidence(ac, conflicting_vis, gsd)

    assert conf_aligned.high_pct <= EPISTEMIC_CAP_PCT
    assert conf_conflict.point_pct < conf_aligned.point_pct
    assert conf_conflict.point_pct <= 62.0
    assert (conf_conflict.high_pct - conf_conflict.low_pct) > (conf_aligned.high_pct - conf_aligned.low_pct)
    assert any("audio_visual_conflict" in p for p in conf_conflict.penalties)


def test_seven_languages_generated_with_parity(tmp_path: Path):
    wav = synthesize_canine_wav(tmp_path / "pain.wav", f0_start_hz=420.0, f0_end_hz=450.0, bark_count=2, bark_duration_sec=0.50, roughness=0.35, snr_db=20.0)
    profile = resolve_dog_profile("Golden Retriever", age_stage="senior", sex="male")
    ac = analyze_wav(wav, profile)
    vis = build_visual_cues(
        {
            "ears": "pinned_back",
            "eyes_brow": "squinting_pain",
            "mouth_muzzle": "lip_lick_yawn",
            "posture": "crouched_back",
            "tail": "tucked_low",
        },
        profile,
    )
    intent, _, conf, _, welfare_flag = infer_intent_and_confidence(ac, vis, profile)
    assert intent == "pain_or_discomfort"
    assert welfare_flag is True

    translations, welfare_en = build_translations(intent, ac, vis, profile, conf, welfare_flag)
    assert set(translations.keys()) == set(SUPPORTED_LANG_CODES)
    assert len(translations) == 7
    assert welfare_en
    for code, tr in translations.items():
        assert tr.translation.strip(), f"empty translation for {code}"
        assert tr.welfare_note.strip(), f"empty welfare note for {code}"
        assert tr.intent_tag == intent
        assert tr.confidence_str == conf.formatted_range()


def _live_fence_clip_inputs():
    """Exact acoustics + vision from the live gpt-5.4-mini run on the real
    Wikimedia fence-dog clip that scored 'attention_demand 78% high_calibrated'
    despite a pain squint and audio/vision favouring different intents."""
    import json

    from barkgate.models import AcousticFeatures, DogProfile, VisualCues

    ac = AcousticFeatures.from_dict(json.loads(
        '{"f0_mean_hz": 382.7, "f0_min_hz": 190.5, "f0_max_hz": 533.3, "intonation_contour": "rising",'
        ' "hnr_db": 4.73, "spectral_roughness": 0.515, "bark_count": 4, "mean_bark_duration_sec": 0.145,'
        ' "inter_bark_interval_sec": 0.1, "snr_db": 16.15, "clipping_ratio": 0.0,'
        ' "vocalization_windows": [], "baseline_f0_hz": 360.0, "normalized_pitch_z": 0.284,'
        ' "normalization_applied": true}'
    ))
    profile = resolve_dog_profile("mixed", size_class="medium")
    vis = build_visual_cues(
        {
            "ears": "forward_erect",
            "eyes_brow": "squinting_pain",
            "mouth_muzzle": "relaxed_open",
            "posture": "neutral_loose",
            "tail": "high_stiff",
            "occluded_channels": [],
            "frame_sharpness": 0.86,
            "visible_face_ratio": 0.95,
        },
        profile,
    )
    return ac, vis, profile


def test_unresolved_pain_cue_caps_confidence_and_raises_pain_welfare_note():
    from barkgate.confidence import UNRESOLVED_WELFARE_CAP_PCT

    ac, vis, profile = _live_fence_clip_inputs()
    intent, _, conf, _, welfare_flag = infer_intent_and_confidence(ac, vis, profile)

    assert intent != "pain_or_discomfort"  # the verdict didn't explain the cue...
    assert conf.point_pct <= UNRESOLVED_WELFARE_CAP_PCT  # ...so it can't be confident
    assert conf.band_label != "high_calibrated"
    assert any("unresolved_welfare_cue(eyes_brow=squinting_pain)" in p for p in conf.penalties)
    assert welfare_flag is True

    # The welfare note must be the PAIN note, not the generic fear/stress note.
    from barkgate.translate import WELFARE_NOTES

    _, welfare_en = build_translations(intent, ac, vis, profile, conf, welfare_flag)
    assert welfare_en == WELFARE_NOTES["pain_or_discomfort"]["en"]


def test_partial_agreement_is_capped_and_never_high_calibrated(tmp_path: Path):
    from barkgate.confidence import PARTIAL_AGREEMENT_CAP_PCT

    # Seeded Chihuahua: audio favours greeting, vision favours play (same
    # "friendly" family, different intents) - that's partial, not full, agreement.
    from barkgate.seed import seed_corpus
    from barkgate.pipeline import analyze_clip

    seed_corpus(tmp_path / "data")
    wav = tmp_path / "data" / "clips" / "01-chihuahua-puppy-play.wav"
    packet = analyze_clip(media_path=wav, safe_relpath="data/clips/01-chihuahua-puppy-play.wav")
    conf = packet.confidence
    assert any(p.startswith("audio_visual_partial_agreement(") for p in conf.penalties)
    assert conf.point_pct <= PARTIAL_AGREEMENT_CAP_PCT
    assert conf.band_label != "high_calibrated"
    assert conf.modality_agreement_score < 0.78


def test_clean_aligned_evidence_still_reaches_high_calibrated(tmp_path: Path):
    # Guard against over-correcting: full agreement with no welfare cues keeps its high band.
    from barkgate.seed import seed_corpus
    from barkgate.pipeline import analyze_clip

    seed_corpus(tmp_path / "data")
    wav = tmp_path / "data" / "clips" / "02-gsd-adult-territorial.wav"
    packet = analyze_clip(media_path=wav, safe_relpath="data/clips/02-gsd-adult-territorial.wav")
    assert packet.confidence.band_label == "high_calibrated"
    assert not any("partial" in p or "welfare" in p for p in packet.confidence.penalties)


def test_video_without_audio_track_is_refused_on_b1_not_crashed(tmp_path: Path):
    # A real-world clip (beach-fetch-no-audio in evals/) has no audio stream;
    # ffmpeg's WAV extraction used to raise and crash the whole pipeline.
    import shutil
    import subprocess

    import pytest

    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        pytest.skip("ffmpeg not installed")
    from barkgate.gate import evaluate_packet
    from barkgate.pipeline import analyze_clip

    clip = tmp_path / "silent.mp4"
    # lavfi testsrc = ffmpeg's built-in test pattern; no -f lavfi audio input, so no audio stream.
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=duration=1:size=160x120:rate=10", str(clip)],
        check=True,
    )
    packet = analyze_clip(media_path=clip, safe_relpath="uploads/silent.mp4")
    verdict = evaluate_packet(packet)
    assert not verdict.passed
    assert "B1" in verdict.failed_rules
