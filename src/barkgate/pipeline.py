"""End-to-end canine video/audio analysis pipeline producing a TranslationPacket."""

from __future__ import annotations

import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .acoustics import analyze_wav
from .confidence import infer_intent_and_confidence
from .config import AppConfig, load_config
from .dog_profile import resolve_dog_profile
from .integrations import lookup_breed_thedogapi
from .media import extract_media_and_audio
from .models import SCHEMA_VERSION, TranslationPacket
from .providers import extract_visual_cues
from .translate import build_translations


def analyze_clip(
    *,
    media_path: Path,
    safe_relpath: str,
    breed: str | None = None,
    size_class: str | None = None,
    age_stage: str | None = None,
    sex: str | None = None,
    neuter_status: str | None = None,
    weight_kg: float | None = None,
    confirmed_profile: bool | None = None,
    config: AppConfig | None = None,
) -> TranslationPacket:
    """Analyze a dog video or WAV clip and return a serialized-ready TranslationPacket."""
    cfg = config or load_config()

    with tempfile.TemporaryDirectory(prefix="barkgate_run_") as tmp:
        manifest, wav_path, keyframes, sidecar, upload_path = extract_media_and_audio(
            media_path=media_path,
            safe_relpath=safe_relpath,
            work_dir=Path(tmp),
        )

        # Merge explicit CLI/UI arguments with optional sidecar dog metadata.
        sc_dog: dict[str, Any] = sidecar.get("dog_profile", {}) if isinstance(sidecar, dict) else {}
        eff_breed = breed or sc_dog.get("breed") or "mixed"
        eff_size = size_class or sc_dog.get("size_class")
        eff_age = age_stage or sc_dog.get("age_stage") or "adult"
        eff_sex = sex or sc_dog.get("sex") or "unknown"
        eff_neuter = neuter_status or sc_dog.get("neuter_status") or "unknown"
        eff_confirmed = (
            confirmed_profile
            if confirmed_profile is not None
            else bool(sc_dog.get("confirmed", True))
        )

        ext_breed = lookup_breed_thedogapi(eff_breed) if cfg.has_thedogapi_key else None
        profile = resolve_dog_profile(
            breed=eff_breed,
            size_class=eff_size,
            age_stage=eff_age,
            sex=eff_sex,
            neuter_status=eff_neuter,
            ear_type=sc_dog.get("ear_type"),
            muzzle_type=sc_dog.get("muzzle_type"),
            tail_type=sc_dog.get("tail_type"),
            coat_occlusion=sc_dog.get("coat_occlusion"),
            weight_kg=weight_kg,
            external_lookup=ext_breed,
            confirmed=eff_confirmed,
        )

        acoustics = analyze_wav(wav_path, profile)
        vision, provider_meta = extract_visual_cues(
            media_path=media_path,
            upload_path=upload_path,
            keyframes=keyframes,
            sidecar=sidecar,
            acoustics=acoustics,
            profile=profile,
            config=cfg,
        )

        primary_intent, secondary_intents, confidence, citations, welfare_flag = (
            infer_intent_and_confidence(acoustics, vision, profile)
        )

        translations, welfare_en = build_translations(
            intent=primary_intent,
            ac=acoustics,
            vis=vision,
            profile=profile,
            confidence=confidence,
            welfare_flag=welfare_flag,
            config=cfg,
        )

        ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        packet_id = f"{manifest.clip_id}"
        provider_meta["translator_mode"] = cfg.translator
        provider_meta["thedogapi_used"] = bool(ext_breed)

        return TranslationPacket(
            packet_id=packet_id,
            schema_version=SCHEMA_VERSION,
            timestamp_utc=ts,
            media=manifest,
            dog_profile=profile,
            acoustics=acoustics,
            vision=vision,
            primary_intent=primary_intent,
            secondary_intents=secondary_intents,
            evidence_citations=citations,
            confidence=confidence,
            welfare_flag=welfare_flag,
            welfare_note=welfare_en,
            translations=translations,
            provider_meta=provider_meta,
        )


def analyze_url(
    *,
    url: str,
    dest_dir: Path,
    breed: str | None = None,
    size_class: str | None = None,
    age_stage: str | None = None,
    sex: str | None = None,
    neuter_status: str | None = None,
    weight_kg: float | None = None,
    confirmed_profile: bool | None = None,
    config: AppConfig | None = None,
) -> tuple[TranslationPacket, Path]:
    """Download a YouTube or web video URL safely into dest_dir and run the full pipeline."""
    from .media import download_media_from_url

    cfg = config or load_config()
    saved_path, url_meta = download_media_from_url(
        url,
        dest_dir=dest_dir,
        max_mb=cfg.max_upload_mb,
        allowed_hosts=cfg.allowed_url_hosts,
    )
    rel = f"{dest_dir.name}/{saved_path.name}"
    packet = analyze_clip(
        media_path=saved_path,
        safe_relpath=rel,
        breed=breed,
        size_class=size_class,
        age_stage=age_stage,
        sex=sex,
        neuter_status=neuter_status,
        weight_kg=weight_kg,
        confirmed_profile=confirmed_profile,
        config=cfg,
    )
    packet.provider_meta.update(url_meta)
    return packet, saved_path


def write_packet(packet: TranslationPacket, out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(packet.to_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out_path
