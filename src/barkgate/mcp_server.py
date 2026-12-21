"""Path-jailed MCP stdio server exposing bark-gate analysis and verification tools.

Every file path passed to MCP tools is normalized (URL-decoding, '..', symlinks)
and checked against BARKGATE_ALLOWED_MEDIA_ROOTS before opening. Every analysis
tool runs the full B1-B7 gate before delivering a translation.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Callable

from .config import (
    AppConfig,
    PathBoundaryError,
    URLSecurityError,
    load_config,
    public_error,
    redact_secrets,
    resolve_authorized_media_path,
)
from .dog_profile import resolve_dog_profile
from .integrations import lookup_breed_thedogapi
from .models import TranslationPacket


class MCPToolkit:
    """Callable MCP tool implementations usable both via stdio MCP and direct unit tests."""

    def __init__(self, config: AppConfig | None = None, base_dir: Path | None = None) -> None:
        self.config = config or load_config(base_dir=base_dir)

    def lookup_breed_baseline(
        self,
        breed: str = "mixed",
        age_stage: str = "adult",
        sex: str = "unknown",
        neuter_status: str = "unknown",
        size_class: str | None = None,
        weight_kg: float | None = None,
    ) -> dict[str, Any]:
        ext = lookup_breed_thedogapi(breed) if self.config.has_thedogapi_key else None
        profile = resolve_dog_profile(
            breed=breed,
            size_class=size_class,
            age_stage=age_stage,
            sex=sex,
            neuter_status=neuter_status,
            weight_kg=weight_kg,
            external_lookup=ext,
        )
        return profile.to_dict()

    def analyze_dog_video(
        self,
        media_path: str,
        breed: str = "mixed",
        age_stage: str = "adult",
        sex: str = "unknown",
        neuter_status: str = "unknown",
        size_class: str | None = None,
    ) -> dict[str, Any]:
        from .gate import evaluate_packet
        from .pipeline import analyze_clip

        resolved, rel = resolve_authorized_media_path(media_path, self.config.allowed_media_roots)
        packet = analyze_clip(
            media_path=resolved,
            safe_relpath=rel,
            breed=breed,
            age_stage=age_stage,
            sex=sex,
            neuter_status=neuter_status,
            size_class=size_class,
            config=self.config,
        )
        verdict = evaluate_packet(packet)
        if not verdict.passed:
            return {
                "delivered": False,
                "reason": "Blocked by bark-gate rules: " + ", ".join(verdict.failed_rules),
                "verdict": verdict.to_dict(),
            }
        return {
            "delivered": True,
            "packet": packet.to_dict(),
            "verdict": verdict.to_dict(),
        }

    def analyze_dog_video_url(
        self,
        url: str,
        breed: str = "mixed",
        age_stage: str = "adult",
        sex: str = "unknown",
        neuter_status: str = "unknown",
        size_class: str | None = None,
    ) -> dict[str, Any]:
        from .gate import evaluate_packet
        from .pipeline import analyze_url

        dest_dir = self.config.allowed_media_roots[-1]
        packet, _ = analyze_url(
            url=url,
            dest_dir=dest_dir,
            breed=breed,
            age_stage=age_stage,
            sex=sex,
            neuter_status=neuter_status,
            size_class=size_class,
            config=self.config,
        )
        verdict = evaluate_packet(packet)
        if not verdict.passed:
            return {
                "delivered": False,
                "reason": "Blocked by bark-gate rules: " + ", ".join(verdict.failed_rules),
                "verdict": verdict.to_dict(),
            }
        return {
            "delivered": True,
            "packet": packet.to_dict(),
            "verdict": verdict.to_dict(),
        }

    def verify_translation_packet(self, packet_path: str) -> dict[str, Any]:
        from .gate import evaluate_packet

        resolved, _ = resolve_authorized_media_path(packet_path, self.config.allowed_media_roots)
        raw = json.loads(resolved.read_text(encoding="utf-8"))
        packet = TranslationPacket.from_dict(raw)
        verdict = evaluate_packet(packet, raw_json_text=resolved.read_text(encoding="utf-8"))
        return verdict.to_dict()

    def translate_canine_packet(self, packet_path: str) -> dict[str, Any]:
        from .gate import evaluate_packet
        from .translate import build_translations

        resolved, _ = resolve_authorized_media_path(packet_path, self.config.allowed_media_roots)
        raw = json.loads(resolved.read_text(encoding="utf-8"))
        packet = TranslationPacket.from_dict(raw)
        translations, welfare_en = build_translations(
            intent=packet.primary_intent,
            ac=packet.acoustics,
            vis=packet.vision,
            profile=packet.dog_profile,
            confidence=packet.confidence,
            welfare_flag=packet.welfare_flag,
            config=self.config,
        )
        packet.translations = translations
        packet.welfare_note = welfare_en
        verdict = evaluate_packet(packet)
        return {
            "delivered": verdict.passed,
            "translations": {k: v.to_dict() for k, v in translations.items()} if verdict.passed else {},
            "verdict": verdict.to_dict(),
        }


def _guarded(call: Callable[[], dict[str, Any]], *, ok_key: str = "delivered") -> dict[str, Any]:
    """Run a tool; turn any failure into a refusal that leaks no secrets or local paths."""
    try:
        return call()
    except (PathBoundaryError, URLSecurityError) as exc:
        refusal: dict[str, Any] = {ok_key: False, "error": public_error(exc)}
        refusal.update({"failed_rules": ["B7"]} if ok_key == "passed" else {"rule": "B7"})
        return refusal
    except Exception as exc:
        # Details go to the operator's stderr log (stdout carries the MCP protocol).
        print(redact_secrets(f"bark-gate mcp: {type(exc).__name__}: {exc}"), file=sys.stderr)
        return {ok_key: False, "error": public_error(exc)}


def run_stdio_mcp_server(base_dir: Path | None = None) -> None:
    """Run the bark-gate MCP server over stdio (requires optional `pip install 'bark-gate[mcp]'`)."""
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError as exc:
        raise SystemExit(
            "MCP server requires the mcp package, version 1.x (2.x removed the API it uses). "
            "Install or repair with: pip install -e '.[mcp]'"
        ) from exc

    toolkit = MCPToolkit(base_dir=base_dir)
    mcp = FastMCP("bark-gate")

    @mcp.tool()
    def lookup_breed_baseline(
        breed: str = "mixed",
        age_stage: str = "adult",
        sex: str = "unknown",
        neuter_status: str = "unknown",
        size_class: str = "",
    ) -> dict[str, Any]:
        """Look up acoustic F0 baseline and morphology occlusions for any dog breed, age, and sex."""
        return toolkit.lookup_breed_baseline(
            breed=breed,
            age_stage=age_stage,
            sex=sex,
            neuter_status=neuter_status,
            size_class=size_class or None,
        )

    @mcp.tool()
    def analyze_dog_video(
        media_path: str,
        breed: str = "mixed",
        age_stage: str = "adult",
        sex: str = "unknown",
        neuter_status: str = "unknown",
        size_class: str = "",
    ) -> dict[str, Any]:
        """Analyze a dog video/audio clip inside authorized roots and return gated 7-language translations."""
        return _guarded(lambda: toolkit.analyze_dog_video(
            media_path=media_path,
            breed=breed,
            age_stage=age_stage,
            sex=sex,
            neuter_status=neuter_status,
            size_class=size_class or None,
        ))

    @mcp.tool()
    def analyze_dog_video_url(
        url: str,
        breed: str = "mixed",
        age_stage: str = "adult",
        sex: str = "unknown",
        neuter_status: str = "unknown",
        size_class: str = "",
    ) -> dict[str, Any]:
        """Download and analyze a YouTube or public web dog video URL behind SSRF checks and the B1-B7 gate."""
        return _guarded(lambda: toolkit.analyze_dog_video_url(
            url=url,
            breed=breed,
            age_stage=age_stage,
            sex=sex,
            neuter_status=neuter_status,
            size_class=size_class or None,
        ))

    @mcp.tool()
    def verify_translation_packet(packet_path: str) -> dict[str, Any]:
        """Run the independent B1-B7 gate over a saved translation packet JSON inside authorized roots."""
        return _guarded(lambda: toolkit.verify_translation_packet(packet_path), ok_key="passed")

    @mcp.tool()
    def translate_canine_packet(packet_path: str) -> dict[str, Any]:
        """Re-translate a saved canine packet into all 7 supported languages behind the B1-B7 gate."""
        return _guarded(lambda: toolkit.translate_canine_packet(packet_path))

    mcp.run(transport="stdio")
