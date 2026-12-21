"""Canine visual ethology (DogFACS-inspired) cue modeling and anatomy-occlusion checks."""

from __future__ import annotations

from typing import Any

from .models import DogProfile, VisualCues

VALID_EARS = frozenset({"forward_erect", "relaxed", "pinned_back", "rotated", "occluded"})
VALID_EYES = frozenset({"soft_blinking", "hard_stare", "whale_eye", "inner_brow_raise", "squinting_pain", "occluded"})
VALID_MOUTH = frozenset({"relaxed_open", "play_grin", "tense_closed", "lip_curl_snarl", "lip_lick_yawn", "occluded"})
VALID_POSTURE = frozenset({"play_bow", "play_wrestle", "stiff_forward", "neutral_loose", "crouched_back", "hunched_guarding", "occluded"})
VALID_TAIL = frozenset({"loose_wag", "high_stiff", "tucked_low", "rapid_low_wag", "neutral", "occluded"})

# DogFACS action unit tags mapped to observable cues.
DOGFACS_MAP: dict[tuple[str, str], str] = {
    ("ears", "forward_erect"): "EAD101 (Ears Forward)",
    ("ears", "pinned_back"): "EAD103 (Ears Flattened)",
    ("ears", "rotated"): "EAD104 (Ears Rotator)",
    ("eyes_brow", "inner_brow_raise"): "AU101 (Inner Brow Raiser)",
    ("eyes_brow", "squinting_pain"): "AU143/145 (Eye Closure/Squint)",
    ("eyes_brow", "whale_eye"): "AD_Sclera (Whale Eye)",
    ("mouth_muzzle", "play_grin"): "AU25+AU26+AU12 (Relaxed Open Play Face)",
    ("mouth_muzzle", "relaxed_open"): "AU25+AU26 (Lips Part + Jaw Drop)",
    ("mouth_muzzle", "lip_curl_snarl"): "AU110 (Upper Lip Raiser)",
    ("mouth_muzzle", "lip_lick_yawn"): "AD137 (Nose Lick / Calming Signal)",
}


def build_visual_cues(
    raw: dict[str, Any],
    profile: DogProfile,
    provider_used: str = "scripted",
) -> VisualCues:
    """Normalize raw visual cue observations and enforce breed morphology occlusions."""
    occluded = set(raw.get("occluded_channels", [])) | set(profile.morphology_occluded_channels)

    ears = str(raw.get("ears", "relaxed"))
    eyes = str(raw.get("eyes_brow", "soft_blinking"))
    mouth = str(raw.get("mouth_muzzle", "relaxed_open"))
    posture = str(raw.get("posture", "neutral_loose"))
    tail = str(raw.get("tail", "neutral"))

    if "ears" in occluded:
        ears = "occluded"
    if "eyes_brow" in occluded:
        eyes = "occluded"
    if "mouth_muzzle" in occluded:
        mouth = "occluded"
    if "posture" in occluded:
        posture = "occluded"
    if "tail" in occluded:
        tail = "occluded"

    # Also add any channel explicitly reported as occluded.
    for ch_name, val in (
        ("ears", ears),
        ("eyes_brow", eyes),
        ("mouth_muzzle", mouth),
        ("posture", posture),
        ("tail", tail),
    ):
        if val == "occluded":
            occluded.add(ch_name)

    action_units: list[str] = list(raw.get("dogfacs_action_units", []))
    if not action_units:
        for ch_name, val in (
            ("ears", ears),
            ("eyes_brow", eyes),
            ("mouth_muzzle", mouth),
        ):
            au = DOGFACS_MAP.get((ch_name, val))
            if au:
                action_units.append(au)

    return VisualCues(
        ears=ears if ears in VALID_EARS else "occluded",
        eyes_brow=eyes if eyes in VALID_EYES else "occluded",
        mouth_muzzle=mouth if mouth in VALID_MOUTH else "occluded",
        posture=posture if posture in VALID_POSTURE else "occluded",
        tail=tail if tail in VALID_TAIL else "occluded",
        occluded_channels=sorted(occluded),
        frame_sharpness=round(max(0.0, min(1.0, float(raw.get("frame_sharpness", 0.82)))), 3),
        visible_face_ratio=round(max(0.0, min(1.0, float(raw.get("visible_face_ratio", 0.85)))), 3),
        dogfacs_action_units=action_units,
        provider_used=provider_used,
    )
