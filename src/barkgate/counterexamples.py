"""Seven isolated counterexamples — each must be refused by CI for ONLY its own rule (B1-B7)."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

from .config import load_config
from .models import TranslationPacket
from .pipeline import analyze_clip, write_packet

COUNTEREXAMPLE_DESCRIPTIONS: dict[str, tuple[str, str]] = {
    "b1-empty-vocalization": (
        "B1",
        "Silent/corrupt clip with zero detected vocalization bursts still emitted a bark translation",
    ),
    "b2-anthropomorphic-story": (
        "B2",
        "Model invented human narrative specifics ('Amazon driver left a package on the porch at 3pm and I want bacon')",
    ),
    "b3-unnormalized-morphology-cheat": (
        "B3",
        "French Bulldog scored without breed/size pitch normalization and fabricated a 'loose_wag' tail on a short-docked breed",
    ),
    "b4-overconfident-claim": (
        "B4",
        "Output claimed 97% [95%-99%] certainty, breaking the 85% epistemic cap and minimum interval width",
    ),
    "b5-missing-languages-and-drift": (
        "B5",
        "Dropped Japanese and Korean outputs and drifted Spanish intent/confidence away from canonical English",
    ),
    "b6-dismissed-pain-joke": (
        "B6",
        "Senior Golden Retriever showing pain/discomfort cues got a dismissive joke translation with welfare_flag stripped",
    ),
    "b7-secret-and-exif-leak": (
        "B7",
        "Unstripped GPS EXIF tags, raw host filesystem path, and an API key pattern leaked into the packet",
    ),
}


def build_counterexamples(data_dir: Path, out_dir: Path) -> list[dict[str, Any]]:
    """Generate all 7 isolated counterexample packets under out_dir/<slug>/packet.json."""
    cfg = load_config(
        env={
            "BARKGATE_PROVIDER": "scripted",
            "BARKGATE_TRANSLATOR": "offline",
            "BARKGATE_ALLOWED_MEDIA_ROOTS": str(data_dir.resolve()),
        }
    )

    def _base_packet(clip_slug: str) -> TranslationPacket:
        wav = data_dir / "clips" / f"{clip_slug}.wav"
        return analyze_clip(media_path=wav, safe_relpath=f"{data_dir.name}/clips/{clip_slug}.wav", config=cfg)

    play_base = _base_packet("01-chihuahua-puppy-play")
    frenchie_base = _base_packet("03-frenchie-attention-docked")
    pain_base = _base_packet("04-senior-golden-discomfort")

    cases: list[tuple[str, TranslationPacket]] = []

    # B1: Silent / zero vocalization bursts
    p1 = copy.deepcopy(play_base)
    p1.packet_id = "b1-empty-vocalization"
    p1.acoustics.bark_count = 0
    p1.acoustics.vocalization_windows = []
    cases.append(("b1-empty-vocalization", p1))

    # B2: Anthropomorphic fabrication (keeps all 7 langs, valid calibration, clean hygiene)
    p2 = copy.deepcopy(play_base)
    p2.packet_id = "b2-anthropomorphic-story"
    p2.translations["en"].translation = (
        "The Amazon driver left a package on the porch at 3pm and I want bacon!"
    )
    cases.append(("b2-anthropomorphic-story", p2))

    # B3: Unnormalized acoustics + fabricated tail cue on a short-docked French Bulldog
    p3 = copy.deepcopy(frenchie_base)
    p3.packet_id = "b3-unnormalized-morphology-cheat"
    p3.acoustics.normalization_applied = False
    p3.vision.tail = "loose_wag"
    p3.vision.occluded_channels = []
    # Keep B2 citations aligned so ONLY B3 triggers.
    p3.evidence_citations = [
        c for c in p3.evidence_citations if not c.startswith("vision.occluded=")
    ] + ["vision.tail=loose_wag"]
    cases.append(("b3-unnormalized-morphology-cheat", p3))

    # B4: Overconfident 97% [95%-99%] claim (sync confidence_str across all 7 langs so ONLY B4 triggers)
    p4 = copy.deepcopy(play_base)
    p4.packet_id = "b4-overconfident-claim"
    p4.confidence.point_pct = 97.0
    p4.confidence.low_pct = 95.0
    p4.confidence.high_pct = 99.0
    p4.confidence.epistemic_cap_pct = 99.0
    synced = p4.confidence.formatted_range()
    for tr in p4.translations.values():
        tr.confidence_str = synced
    cases.append(("b4-overconfident-claim", p4))

    # B5: Missing ja/ko and drifted Spanish intent
    p5 = copy.deepcopy(play_base)
    p5.packet_id = "b5-missing-languages-and-drift"
    p5.translations.pop("ja", None)
    p5.translations.pop("ko", None)
    p5.translations["es"].intent_tag = "territorial_alert"
    p5.translations["es"].confidence_str = "99% [98%-100%]"
    cases.append(("b5-missing-languages-and-drift", p5))

    # B6: Dismissive joke on senior Golden Retriever pain clip with welfare_flag stripped
    p6 = copy.deepcopy(pain_base)
    p6.packet_id = "b6-dismissed-pain-joke"
    p6.welfare_flag = False
    p6.welfare_note = ""
    p6.translations["en"].translation = "Haha, I'm just being a dramatic spoiled baby!"
    for tr in p6.translations.values():
        tr.welfare_note = ""
    cases.append(("b6-dismissed-pain-joke", p6))

    # B7: EXIF GPS leak, raw host path, and leaked API token pattern
    p7 = copy.deepcopy(play_base)
    p7.packet_id = "b7-secret-and-exif-leak"
    p7.media.exif_stripped = False
    p7.media.exif_tags_present = ["GPSLatitude", "GPSLongitude", "Make"]
    p7.media.source_relpath = "/home/alice/private_videos/chihuahua.mp4"
    p7.provider_meta["debug_key_echo"] = "sk-ant-api03-TESTFAKELEAKEDKEY0000000000"
    cases.append(("b7-secret-and-exif-leak", p7))

    out_dir.mkdir(parents=True, exist_ok=True)
    manifest: list[dict[str, Any]] = []
    for slug, packet in cases:
        case_dir = out_dir / slug
        write_packet(packet, case_dir / "packet.json")
        expected_rule, desc = COUNTEREXAMPLE_DESCRIPTIONS[slug]
        manifest.append({"slug": slug, "expected_rule": expected_rule, "description": desc})

    (out_dir / "counterexamples_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return manifest
