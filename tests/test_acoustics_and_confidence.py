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
