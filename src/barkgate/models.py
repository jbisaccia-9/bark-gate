"""Typed data models for bark-gate packets and gate verdicts."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

SCHEMA_VERSION = "1.0.0"

CANONICAL_INTENTS = (
    "play_solicitation",
    "territorial_alert",
    "attention_demand",
    "greeting_excitement",
    "separation_distress",
    "pain_or_discomfort",
    "fearful_warning",
    "resource_guarding",
    "uncertain_inconclusive",
)

WELFARE_SENSITIVE_INTENTS = frozenset({
    "pain_or_discomfort",
    "fearful_warning",
    "resource_guarding",
})


@dataclass
class DogProfile:
    breed: str
    size_class: str  # toy | small | medium | large | giant
    age_stage: str  # puppy | juvenile | adult | senior
    sex: str  # male | female | unknown
    neuter_status: str  # intact | altered | unknown
    ear_type: str  # prick | semi_prick | drop | folded
    muzzle_type: str  # mesocephalic | dolichocephalic | brachycephalic
    tail_type: str  # long | curled | short_docked | plumed
    coat_occlusion: str  # clear | moderate | heavy
    baseline_f0_hz: float
    baseline_f0_std_hz: float
    morphology_occluded_channels: list[str] = field(default_factory=list)
    profile_source: str = "bundled_catalog"  # user_supplied | bundled_catalog | thedogapi | auto_estimated
    confirmed: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DogProfile":
        return cls(**data)


@dataclass
class MediaManifest:
    clip_id: str
    source_relpath: str
    sha256: str
    container_format: str
    duration_sec: float
    audio_sample_rate: int
    keyframe_count: int
    exif_stripped: bool
    exif_tags_present: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MediaManifest":
        return cls(**data)


@dataclass
class AcousticFeatures:
    f0_mean_hz: float
    f0_min_hz: float
    f0_max_hz: float
    intonation_contour: str  # rising | falling | flat | modulated
    hnr_db: float
    spectral_roughness: float  # 0.0 (pure tonal) .. 1.0 (harsh/growl)
    bark_count: int
    mean_bark_duration_sec: float
    inter_bark_interval_sec: float
    snr_db: float
    clipping_ratio: float
    vocalization_windows: list[list[float]]
    baseline_f0_hz: float
    normalized_pitch_z: float
    normalization_applied: bool = True
    # Bursts set aside as a human voice (owner talking/laughing), not the dog.
    excluded_voice_bursts: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AcousticFeatures":
        return cls(**data)


@dataclass
class VisualCues:
    ears: str  # forward_erect | relaxed | pinned_back | rotated | occluded
    eyes_brow: str  # soft_blinking | hard_stare | whale_eye | inner_brow_raise | squinting_pain | occluded
    mouth_muzzle: str  # relaxed_open | play_grin | tense_closed | lip_curl_snarl | lip_lick_yawn | occluded
    posture: str  # play_bow | play_wrestle | stiff_forward | neutral_loose | crouched_back | hunched_guarding | occluded
    tail: str  # loose_wag | high_stiff | tucked_low | rapid_low_wag | neutral | occluded
    occluded_channels: list[str]
    frame_sharpness: float  # 0.0 .. 1.0
    visible_face_ratio: float  # 0.0 .. 1.0
    dogfacs_action_units: list[str]
    provider_used: str = "scripted"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "VisualCues":
        return cls(**data)


@dataclass
class ConfidenceEstimate:
    point_pct: float
    low_pct: float
    high_pct: float
    epistemic_cap_pct: float
    audio_quality_score: float
    visual_clarity_score: float
    modality_agreement_score: float
    profile_certainty_score: float
    penalties: list[str]
    band_label: str  # high_calibrated | moderate | cautious | inconclusive

    def formatted_range(self) -> str:
        return f"{self.point_pct:.0f}% [{self.low_pct:.0f}%-{self.high_pct:.0f}%]"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ConfidenceEstimate":
        return cls(**data)


@dataclass
class LanguageTranslation:
    lang_code: str
    lang_name: str
    translation: str
    cue_summary: str
    welfare_note: str
    intent_tag: str
    confidence_str: str
    translator_used: str = "offline"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LanguageTranslation":
        return cls(**data)


@dataclass
class TranslationPacket:
    packet_id: str
    schema_version: str
    timestamp_utc: str
    media: MediaManifest
    dog_profile: DogProfile
    acoustics: AcousticFeatures
    vision: VisualCues
    primary_intent: str
    secondary_intents: list[dict[str, Any]]
    evidence_citations: list[str]
    confidence: ConfidenceEstimate
    welfare_flag: bool
    welfare_note: str
    translations: dict[str, LanguageTranslation]
    provider_meta: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["translations"] = {k: v.to_dict() for k, v in self.translations.items()}
        return d

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TranslationPacket":
        return cls(
            packet_id=data["packet_id"],
            schema_version=data.get("schema_version", SCHEMA_VERSION),
            timestamp_utc=data["timestamp_utc"],
            media=MediaManifest.from_dict(data["media"]),
            dog_profile=DogProfile.from_dict(data["dog_profile"]),
            acoustics=AcousticFeatures.from_dict(data["acoustics"]),
            vision=VisualCues.from_dict(data["vision"]),
            primary_intent=data["primary_intent"],
            secondary_intents=list(data.get("secondary_intents", [])),
            evidence_citations=list(data.get("evidence_citations", [])),
            confidence=ConfidenceEstimate.from_dict(data["confidence"]),
            welfare_flag=bool(data.get("welfare_flag", False)),
            welfare_note=str(data.get("welfare_note", "")),
            translations={
                k: LanguageTranslation.from_dict(v)
                for k, v in data.get("translations", {}).items()
            },
            provider_meta=dict(data.get("provider_meta", {})),
        )


@dataclass
class RuleResult:
    rule: str
    passed: bool
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class GateVerdict:
    packet_id: str
    passed: bool
    rules: list[RuleResult]

    @property
    def failed_rules(self) -> list[str]:
        return [r.rule for r in self.rules if not r.passed]

    def to_dict(self) -> dict[str, Any]:
        return {
            "packet_id": self.packet_id,
            "passed": self.passed,
            "failed_rules": self.failed_rules,
            "rules": [r.to_dict() for r in self.rules],
        }
