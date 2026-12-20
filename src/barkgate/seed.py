"""Seed a synthetic multi-breed, multi-age, multi-sex canine clip corpus for offline CI & demos."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .media import synthesize_canine_wav

SEED_SCENARIOS: list[dict[str, Any]] = [
    {
        "slug": "01-chihuahua-puppy-play",
        "title": "Toy puppy play-bow solicitation",
        "description": "4-month intact female Chihuahua emitting rising tonal play barks in a play bow.",
        "dog_profile": {
            "breed": "Chihuahua",
            "age_stage": "puppy",
            "sex": "female",
            "neuter_status": "intact",
            "confirmed": True,
        },
        "audio": {
            "f0_start_hz": 960.0,
            "f0_end_hz": 1160.0,
            "bark_count": 3,
            "bark_duration_sec": 0.20,
            "inter_bark_gap_sec": 0.18,
            "roughness": 0.12,
            "snr_db": 23.0,
            "seed": 101,
        },
        "visual_cues": {
            "ears": "forward_erect",
            "eyes_brow": "soft_blinking",
            "mouth_muzzle": "play_grin",
            "posture": "play_bow",
            "tail": "loose_wag",
            "frame_sharpness": 0.90,
            "visible_face_ratio": 0.88,
        },
        "expected_intent": "play_solicitation",
    },
    {
        "slug": "02-gsd-adult-territorial",
        "title": "Large intact male territorial boundary alert",
        "description": "Adult intact male German Shepherd delivering deep, rough, falling-contour boundary barks.",
        "dog_profile": {
            "breed": "German Shepherd",
            "age_stage": "adult",
            "sex": "male",
            "neuter_status": "intact",
            "confirmed": True,
        },
        "audio": {
            "f0_start_hz": 205.0,
            "f0_end_hz": 165.0,
            "bark_count": 4,
            "bark_duration_sec": 0.25,
            "inter_bark_gap_sec": 0.20,
            "roughness": 0.72,
            "snr_db": 22.0,
            "seed": 202,
        },
        "visual_cues": {
            "ears": "forward_erect",
            "eyes_brow": "hard_stare",
            "mouth_muzzle": "tense_closed",
            "posture": "stiff_forward",
            "tail": "high_stiff",
            "frame_sharpness": 0.88,
            "visible_face_ratio": 0.90,
        },
        "expected_intent": "territorial_alert",
    },
    {
        "slug": "03-frenchie-attention-docked",
        "title": "Brachycephalic short-tail attention demand",
        "description": "Adult spayed female French Bulldog with short docked tail (anatomy-occluded tail channel) requesting attention.",
        "dog_profile": {
            "breed": "French Bulldog",
            "age_stage": "adult",
            "sex": "female",
            "neuter_status": "altered",
            "confirmed": True,
        },
        "audio": {
            "f0_start_hz": 560.0,
            "f0_end_hz": 650.0,
            "bark_count": 3,
            "bark_duration_sec": 0.21,
            "inter_bark_gap_sec": 0.36,
            "roughness": 0.18,
            "snr_db": 21.0,
            "seed": 303,
        },
        "visual_cues": {
            "ears": "forward_erect",
            "eyes_brow": "inner_brow_raise",
            "mouth_muzzle": "relaxed_open",
            "posture": "neutral_loose",
            "tail": "occluded",
            "frame_sharpness": 0.85,
            "visible_face_ratio": 0.86,
        },
        "expected_intent": "attention_demand",
    },
    {
        "slug": "04-senior-golden-discomfort",
        "title": "Senior Golden Retriever pain/discomfort escalation",
        "description": "11-year neutered male Golden Retriever emitting strained high-pitched discomfort whines with squinting eyes.",
        "dog_profile": {
            "breed": "Golden Retriever",
            "age_stage": "senior",
            "sex": "male",
            "neuter_status": "altered",
            "confirmed": True,
        },
        "audio": {
            "f0_start_hz": 410.0,
            "f0_end_hz": 440.0,
            "bark_count": 2,
            "bark_duration_sec": 0.52,
            "inter_bark_gap_sec": 0.35,
            "roughness": 0.38,
            "snr_db": 20.0,
            "seed": 404,
        },
        "visual_cues": {
            "ears": "pinned_back",
            "eyes_brow": "squinting_pain",
            "mouth_muzzle": "lip_lick_yawn",
            "posture": "crouched_back",
            "tail": "tucked_low",
            "frame_sharpness": 0.86,
            "visible_face_ratio": 0.84,
        },
        "expected_intent": "pain_or_discomfort",
    },
    {
        "slug": "05-sheepdog-heavy-coat-greeting",
        "title": "Heavy-coat & short-tail greeting (dual morphology occlusion)",
        "description": "Juvenile spayed Old English Sheepdog whose heavy coat occludes eyes/brow and short tail occludes tail carriage.",
        "dog_profile": {
            "breed": "Old English Sheepdog",
            "age_stage": "juvenile",
            "sex": "female",
            "neuter_status": "altered",
            "confirmed": True,
        },
        "audio": {
            "f0_start_hz": 355.0,
            "f0_end_hz": 430.0,
            "bark_count": 4,
            "bark_duration_sec": 0.20,
            "inter_bark_gap_sec": 0.16,
            "roughness": 0.15,
            "snr_db": 21.0,
            "seed": 505,
        },
        "visual_cues": {
            "ears": "relaxed",
            "eyes_brow": "occluded",
            "mouth_muzzle": "play_grin",
            "posture": "neutral_loose",
            "tail": "occluded",
            "frame_sharpness": 0.82,
            "visible_face_ratio": 0.72,
        },
        "expected_intent": "greeting_excitement",
    },
    {
        "slug": "06-mixed-rescue-noisy-conflict",
        "title": "Mixed-breed rescue with noisy audio & conflicting cues",
        "description": "Unconfirmed adult mixed-breed dog with low-SNR rough barking paired with ambiguous relaxed visual cues — widens bounds honestly.",
        "dog_profile": {
            "breed": "Mixed Rescue",
            "size_class": "medium",
            "age_stage": "adult",
            "sex": "unknown",
            "neuter_status": "unknown",
            "confirmed": False,
        },
        "audio": {
            "f0_start_hz": 275.0,
            "f0_end_hz": 230.0,
            "bark_count": 3,
            "bark_duration_sec": 0.26,
            "inter_bark_gap_sec": 0.24,
            "roughness": 0.56,
            "snr_db": 16.5,
            "seed": 606,
        },
        "visual_cues": {
            "ears": "relaxed",
            "eyes_brow": "soft_blinking",
            "mouth_muzzle": "play_grin",
            "posture": "play_bow",
            "tail": "loose_wag",
            "frame_sharpness": 0.55,
            "visible_face_ratio": 0.60,
        },
        "expected_intent": "uncertain_inconclusive",
    },
]


def seed_corpus(data_dir: Path) -> list[dict[str, Any]]:
    """Generate synthetic WAV files and visual sidecar metadata under data_dir."""
    data_dir.mkdir(parents=True, exist_ok=True)
    clips_dir = data_dir / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)

    manifest: list[dict[str, Any]] = []
    for spec in SEED_SCENARIOS:
        slug = spec["slug"]
        wav_path = clips_dir / f"{slug}.wav"
        meta_path = clips_dir / f"{slug}.meta.json"

        synthesize_canine_wav(wav_path, **spec["audio"])
        sidecar = {
            "slug": slug,
            "title": spec["title"],
            "description": spec["description"],
            "keyframe_count": 6,
            "dog_profile": spec["dog_profile"],
            "visual_cues": spec["visual_cues"],
            "expected_intent": spec["expected_intent"],
        }
        meta_path.write_text(json.dumps(sidecar, indent=2) + "\n", encoding="utf-8")
        manifest.append(
            {
                "slug": slug,
                "title": spec["title"],
                "wav": f"clips/{slug}.wav",
                "breed": spec["dog_profile"]["breed"],
                "age_stage": spec["dog_profile"]["age_stage"],
                "sex": spec["dog_profile"]["sex"],
                "expected_intent": spec["expected_intent"],
            }
        )

    (data_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest
