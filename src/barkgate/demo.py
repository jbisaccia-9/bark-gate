"""Run the seeded multi-breed corpus through the full pipeline and B1-B7 gate."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .config import load_config
from .gate import evaluate_packet
from .pipeline import analyze_clip, write_packet


def run_demo(data_dir: Path, out_dir: Path) -> list[dict[str, Any]]:
    """Analyze every seeded clip in data_dir, write packet + verdict into out_dir, and return summaries."""
    manifest_path = data_dir / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Seed manifest not found at {manifest_path}. Run `python -m barkgate seed {data_dir}` first.")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    cfg = load_config(env={"BARKGATE_PROVIDER": "scripted", "BARKGATE_TRANSLATOR": "offline", "BARKGATE_ALLOWED_MEDIA_ROOTS": str(data_dir.resolve())})
    out_dir.mkdir(parents=True, exist_ok=True)

    summaries: list[dict[str, Any]] = []
    for item in manifest:
        slug = item["slug"]
        wav_path = data_dir / item["wav"]
        rel = f"{data_dir.name}/{item['wav']}"
        packet = analyze_clip(media_path=wav_path, safe_relpath=rel, config=cfg)
        verdict = evaluate_packet(packet, data_dir=data_dir)

        clip_out = out_dir / slug
        clip_out.mkdir(parents=True, exist_ok=True)
        write_packet(packet, clip_out / "packet.json")
        (clip_out / "verdict.json").write_text(
            json.dumps(verdict.to_dict(), indent=2) + "\n", encoding="utf-8"
        )

        summaries.append(
            {
                "slug": slug,
                "title": item["title"],
                "breed": packet.dog_profile.breed,
                "size_class": packet.dog_profile.size_class,
                "age_stage": packet.dog_profile.age_stage,
                "sex": packet.dog_profile.sex,
                "intent": packet.primary_intent,
                "confidence": packet.confidence.formatted_range(),
                "band": packet.confidence.band_label,
                "welfare_flag": packet.welfare_flag,
                "en_translation": packet.translations["en"].translation,
                "passed": verdict.passed,
                "failed_rules": verdict.failed_rules,
            }
        )

    return summaries
