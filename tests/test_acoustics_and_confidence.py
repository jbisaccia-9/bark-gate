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


def _real_ac(**kw):
    """AcousticFeatures measured from the real Commons clips in evals/known_answers.json."""
    from barkgate.models import AcousticFeatures

    base = {"f0_min_hz": 0.0, "f0_max_hz": 0.0, "clipping_ratio": 0.0, "vocalization_windows": [], "normalization_applied": True}
    return AcousticFeatures.from_dict({**base, **kw})


# Measured features (rounded) from the real clips; see scripts/run_known_answers.py.
REAL_FENCE = dict(f0_mean_hz=383, intonation_contour="rising", hnr_db=4.7, spectral_roughness=0.52, bark_count=4, mean_bark_duration_sec=0.14, inter_bark_interval_sec=0.10, snr_db=16.1, baseline_f0_hz=360, normalized_pitch_z=0.28)
REAL_LAB_SPEAK = dict(f0_mean_hz=484, intonation_contour="modulated", hnr_db=0.8, spectral_roughness=0.73, bark_count=2, mean_bark_duration_sec=0.17, inter_bark_interval_sec=2.30, snr_db=36.6, baseline_f0_hz=245, normalized_pitch_z=4.11)
REAL_WHIMPER = dict(f0_mean_hz=723, intonation_contour="modulated", hnr_db=7.5, spectral_roughness=0.36, bark_count=6, mean_bark_duration_sec=0.16, inter_bark_interval_sec=1.06, snr_db=22.3, baseline_f0_hz=245, normalized_pitch_z=8.24)
REAL_ANGRY_SMALL = dict(f0_mean_hz=838, intonation_contour="rising", hnr_db=1.3, spectral_roughness=0.70, bark_count=98, mean_bark_duration_sec=0.18, inter_bark_interval_sec=0.36, snr_db=14.9, baseline_f0_hz=510, normalized_pitch_z=3.12)


def _audio_top(features, breed="mixed"):
    from barkgate.confidence import _score_acoustics

    scores = _score_acoustics(_real_ac(**features), resolve_dog_profile(breed))
    return max(scores.items(), key=lambda kv: kv[1])[0]


def test_harsh_rising_bark_is_alert_not_play():
    # Rising pitch on a harsh, noisy bark must not read as play.
    assert _audio_top(REAL_FENCE) == "territorial_alert"
    assert _audio_top(REAL_ANGRY_SMALL) == "territorial_alert"


def test_high_pitch_alone_is_not_pain():
    # Real barks sit far above breed baselines (z=+4..+8); that alone must not
    # trigger the pain-yelp rule.
    assert _audio_top(REAL_LAB_SPEAK, "Labrador Retriever") == "attention_demand"
    assert _audio_top(REAL_WHIMPER, "German Shepherd") in {"separation_distress", "attention_demand"}


def test_isolated_tonal_yelp_still_scores_pain():
    # Guard against over-correcting: a few clean, high, short cries remain pain evidence.
    from barkgate.confidence import _score_acoustics

    yelp = dict(REAL_LAB_SPEAK, hnr_db=6.0, spectral_roughness=0.30, bark_count=2, normalized_pitch_z=2.0)
    scores = _score_acoustics(_real_ac(**yelp), resolve_dog_profile("Labrador Retriever"))
    assert scores["pain_or_discomfort"] >= 0.39


# Measured features (rounded) from held-out clips that exposed the fallbacks.
REAL_POM_TIED = dict(f0_mean_hz=1096, intonation_contour="modulated", hnr_db=3.2, spectral_roughness=0.60, bark_count=9, mean_bark_duration_sec=0.16, inter_bark_interval_sec=0.58, snr_db=22.2, baseline_f0_hz=680, normalized_pitch_z=3.2)
REAL_PANT = dict(f0_mean_hz=1131, intonation_contour="falling", hnr_db=-1.4, spectral_roughness=0.85, bark_count=1, mean_bark_duration_sec=0.22, inter_bark_interval_sec=0.0, snr_db=10.4, baseline_f0_hz=245, normalized_pitch_z=15.27)
NO_VOICE = dict(f0_mean_hz=0.0, intonation_contour="flat", hnr_db=0.0, spectral_roughness=0.78, bark_count=0, mean_bark_duration_sec=0.0, inter_bark_interval_sec=0.0, snr_db=25.0, baseline_f0_hz=245, normalized_pitch_z=0.0)


def test_no_voiced_audio_casts_no_acoustic_vote():
    # Silence/chewing used to score as territorial because the "no data"
    # defaults (roughness 0.78, flat contour) looked like a harsh alarm bark.
    from barkgate.confidence import _score_acoustics

    scores = _score_acoustics(_real_ac(**NO_VOICE), resolve_dog_profile("German Shepherd"))
    assert len(set(scores.values())) == 1, scores


def test_slow_harsh_barking_is_not_an_alarm_volley():
    # Tied-outside barking: as harsh as an alarm, but ~0.6 s apart.
    assert _audio_top(REAL_POM_TIED, "Pomeranian") != "territorial_alert"
    # ...while rapid harsh barking still is (guards against over-correcting).
    assert _audio_top(REAL_FENCE) == "territorial_alert"


def _gate_packet(tmp_path: Path, **acoustic_overrides):
    import copy

    from barkgate.pipeline import analyze_clip
    from barkgate.seed import seed_corpus

    data_dir = tmp_path / "data"
    seed_corpus(data_dir)
    wav = data_dir / "clips" / "03-frenchie-attention-docked.wav"
    packet = copy.deepcopy(analyze_clip(media_path=wav, safe_relpath="data/clips/03-frenchie-attention-docked.wav"))
    for key, value in acoustic_overrides.items():
        setattr(packet.acoustics, key, value)
    packet.acoustics.vocalization_windows = packet.acoustics.vocalization_windows[: packet.acoustics.bark_count]
    return packet


def test_b1_refuses_a_single_noisy_burst(tmp_path: Path):
    # One breath from a panting dog was passing B1 as a 1,131 Hz "bark".
    from barkgate.gate import evaluate_packet

    pant = _gate_packet(tmp_path, bark_count=1, hnr_db=REAL_PANT["hnr_db"])
    verdict = evaluate_packet(pant)
    assert "B1" in verdict.failed_rules


def test_b1_still_accepts_a_single_clearly_voiced_cry(tmp_path: Path):
    # A lone tonal yelp/whine is real signal and must keep passing B1.
    from barkgate.gate import _check_b1_signal

    yelp = _gate_packet(tmp_path, bark_count=1, hnr_db=6.0)
    assert _check_b1_signal(yelp).passed is True


# Lab + boxer play fight (held-out clip): low, harsh play growls.
REAL_PLAY_FIGHT = dict(f0_mean_hz=160, intonation_contour="falling", hnr_db=3.7, spectral_roughness=0.57, bark_count=4, mean_bark_duration_sec=0.25, inter_bark_interval_sec=0.05, snr_db=27.2, baseline_f0_hz=245, normalized_pitch_z=-1.47)


def _wrestle_vis(profile, **overrides):
    cues = {"ears": "relaxed", "eyes_brow": "soft_blinking", "mouth_muzzle": "relaxed_open",
            "posture": "play_wrestle", "tail": "neutral", "frame_sharpness": 0.7, "visible_face_ratio": 0.6}
    return build_visual_cues({**cues, **overrides}, profile)


def test_visual_play_wrestling_overrides_growl_like_audio():
    # Play growls sound like warning growls; the bodies decide. Capped, never high.
    lab = resolve_dog_profile("Labrador Retriever")
    intent, _, conf, _, _ = infer_intent_and_confidence(_real_ac(**REAL_PLAY_FIGHT), _wrestle_vis(lab), lab)
    assert intent == "play_solicitation"
    assert conf.point_pct <= 72.0
    assert conf.band_label != "high_calibrated"
    assert any(p.startswith("visual_play_override(audio=territorial_alert") for p in conf.penalties)


def test_play_override_never_fires_with_a_threat_cue():
    # Any hard stare / snarl / stiff body means it may not be play - keep the audio reading.
    lab = resolve_dog_profile("Labrador Retriever")
    for cue in ({"eyes_brow": "hard_stare"}, {"mouth_muzzle": "lip_curl_snarl"}, {"tail": "high_stiff"}):
        intent, _, conf, _, _ = infer_intent_and_confidence(_real_ac(**REAL_PLAY_FIGHT), _wrestle_vis(lab, **cue), lab)
        assert intent != "play_solicitation", cue
        assert not any(p.startswith("visual_play_override") for p in conf.penalties)


def test_play_wrestle_is_an_accepted_posture_everywhere():
    from barkgate.providers import VISUAL_CUES_SCHEMA
    from barkgate.vision import VALID_POSTURE

    assert "play_wrestle" in VALID_POSTURE
    assert "play_wrestle" in VISUAL_CUES_SCHEMA["properties"]["posture"]["enum"]


def test_video_cannot_turn_noisy_non_dog_audio_into_a_claim():
    # Wind and music soundtracks measured 5-6.5 dB SNR; live video then lifted
    # them over the 38% cutoff. Below 8 dB, no visual evidence may make a claim.
    from barkgate.confidence import NO_CLAIM_CAP_PCT, NOISY_AUDIO_SNR_DB

    gsd = resolve_dog_profile("German Shepherd")
    alert_vis = build_visual_cues(
        {"ears": "forward_erect", "eyes_brow": "hard_stare", "mouth_muzzle": "tense_closed",
         "posture": "stiff_forward", "tail": "high_stiff", "frame_sharpness": 0.9, "visible_face_ratio": 0.9},
        gsd,
    )
    noisy = _real_ac(**dict(REAL_FENCE, snr_db=NOISY_AUDIO_SNR_DB - 1.5))
    intent, _, conf, _, _ = infer_intent_and_confidence(noisy, alert_vis, gsd)
    assert intent == "uncertain_inconclusive"
    assert conf.point_pct <= NO_CLAIM_CAP_PCT
    assert conf.band_label == "inconclusive"
    assert any(p.startswith("noisy_audio_no_claim") for p in conf.penalties)

    # Guard against over-correcting: the same clip with clean audio still claims.
    clean = _real_ac(**REAL_FENCE)
    intent, _, conf, _, _ = infer_intent_and_confidence(clean, alert_vis, gsd)
    assert intent == "territorial_alert"
    assert not any(p.startswith("noisy_audio_no_claim") for p in conf.penalties)


# Dog stuck in vines (heldout2): repeated long, low, harmonic cries for help.
REAL_STUCK_CRYING = dict(f0_mean_hz=267, intonation_contour="rising", hnr_db=4.47, spectral_roughness=0.53, bark_count=30, mean_bark_duration_sec=0.46, inter_bark_interval_sec=0.94, snr_db=19.9, baseline_f0_hz=360, normalized_pitch_z=-1.16)


def test_long_low_harmonic_cries_are_distress_not_territorial():
    # Low pitch + some roughness used to read as a territorial bark even though
    # each call lasted ~0.46 s - a cry, not a bark.
    assert _audio_top(REAL_STUCK_CRYING) == "separation_distress"


def test_distress_rule_does_not_swallow_growls_yelps_or_barks():
    # A long but NOISY call is a growl, not a cry.
    growl = dict(REAL_STUCK_CRYING, hnr_db=-1.0, spectral_roughness=0.85)
    assert _audio_top(growl) != "separation_distress"
    # Two long cries close together is the pain/discomfort pattern, not repeated pleading.
    from barkgate.confidence import _score_acoustics

    two = _score_acoustics(_real_ac(**dict(REAL_STUCK_CRYING, bark_count=2, inter_bark_interval_sec=0.48)), resolve_dog_profile("mixed"))
    many = _score_acoustics(_real_ac(**REAL_STUCK_CRYING), resolve_dog_profile("mixed"))
    assert two["separation_distress"] < many["separation_distress"]
    # Short, rapid, harsh barking stays territorial.
    assert _audio_top(REAL_FENCE) == "territorial_alert"


def _tone(freq_hz, sr=16000, ms=40):
    import math

    return [0.5 * math.sin(2 * math.pi * freq_hz * i / sr) for i in range(int(sr * ms / 1000))]


def test_pitch_outside_canine_range_is_unvoiced_not_pinned_to_the_ceiling():
    # A handler's whistle used to report exactly 1454.5 Hz (the search edge),
    # pass B1 as a "bark" and score territorial_alert.
    from barkgate.acoustics import _estimate_frame_f0_and_hnr

    for whistle_hz in (2600.0, 3200.0):
        f0, hnr = _estimate_frame_f0_and_hnr(_tone(whistle_hz), 16000)
        assert f0 is None, whistle_hz
    f0, _ = _estimate_frame_f0_and_hnr(_tone(60.0, ms=80), 16000)  # mains hum below range
    assert f0 is None


def test_high_toy_breed_bark_pitch_is_still_measured():
    # Toy-breed barks reach ~2 kHz and must keep a real pitch reading.
    from barkgate.acoustics import _estimate_frame_f0_and_hnr

    for bark_hz in (450.0, 1250.0, 1750.0):
        f0, hnr = _estimate_frame_f0_and_hnr(_tone(bark_hz), 16000)
        assert f0 is not None and abs(f0 - bark_hz) / bark_hz < 0.06, (bark_hz, f0)
        assert hnr > 10.0  # a pure tone is highly harmonic


def test_low_hound_bay_counts_as_barks(tmp_path: Path):
    # Regression: a beagle bays at ~125-175 Hz, far below its ~510 Hz profile
    # pitch. A (since removed) human-voice filter threw these out as "a person
    # talking" and refused a real recording on B1. Low, clean bays are the dog.
    wav = synthesize_canine_wav(
        tmp_path / "bay.wav", f0_start_hz=170.0, f0_end_hz=130.0, bark_count=3,
        bark_duration_sec=0.45, inter_bark_gap_sec=0.6, roughness=0.15, snr_db=22.0,
    )
    beagle = resolve_dog_profile("beagle", age_stage="adult")
    ac = analyze_wav(wav, beagle)
    assert ac.bark_count == 3
    assert ac.f0_mean_hz < 250.0


# Owner's beagle whining at a grill (own clip), measured features: long, tonal,
# high, spaced calls - indistinguishable from a distress cry by audio alone.
REAL_BEGGING = dict(f0_mean_hz=831.4, intonation_contour="rising", hnr_db=11.25, spectral_roughness=0.153, bark_count=10, mean_bark_duration_sec=0.434, inter_bark_interval_sec=1.287, snr_db=15.96, baseline_f0_hz=510, normalized_pitch_z=3.061)


def _calm_vis(profile, **overrides):
    # What both Gemini and Claude reported for the grill clip.
    cues = {"ears": "relaxed", "eyes_brow": "soft_blinking", "mouth_muzzle": "relaxed_open",
            "posture": "neutral_loose", "tail": "loose_wag", "frame_sharpness": 0.8, "visible_face_ratio": 0.7}
    return build_visual_cues({**cues, **overrides}, profile)


def test_begging_whines_read_as_distress_without_video():
    # Audio alone can't tell begging from distress; that's why the body decides.
    assert _audio_top(REAL_BEGGING, breed="beagle") == "separation_distress"


def test_calm_wagging_body_turns_distress_reading_into_attention_demand():
    beagle = resolve_dog_profile("beagle", age_stage="adult")
    intent, _, conf, _, _ = infer_intent_and_confidence(_real_ac(**REAL_BEGGING), _calm_vis(beagle), beagle)
    assert intent == "attention_demand"
    assert conf.point_pct <= 72.0 and conf.band_label != "high_calibrated"
    assert any(p.startswith("calm_body_override(audio=separation_distress") for p in conf.penalties)


def test_calm_override_never_fires_on_any_stress_cue_or_hidden_body():
    # Hiding real distress is the expensive mistake: any stress cue, or a body
    # part we can't see, keeps the distress reading.
    beagle = resolve_dog_profile("beagle", age_stage="adult")
    for cue in (
        {"eyes_brow": "inner_brow_raise"}, {"ears": "pinned_back"}, {"mouth_muzzle": "lip_lick_yawn"},
        {"tail": "tucked_low"}, {"posture": "crouched_back"}, {"eyes_brow": "whale_eye"},
        {"posture": "occluded"}, {"tail": "occluded"},
    ):
        intent, _, conf, _, _ = infer_intent_and_confidence(_real_ac(**REAL_BEGGING), _calm_vis(beagle, **cue), beagle)
        assert not any(p.startswith("calm_body_override") for p in conf.penalties), cue
