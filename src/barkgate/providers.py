"""Pluggable multimodal vision/video analysis providers.

Supported providers:
- scripted (default, zero-key offline): uses video sidecar visual cues or deterministic fallback
- gemini: Google Gemini API (native video + audio multimodal analysis)
- anthropic: Anthropic Claude Messages API (keyframes + acoustic telemetry)
- openai: OpenAI Chat Completions Vision API (keyframes + acoustic telemetry)

API keys are read from os.environ at call time only and never copied into packets or logs.

Cost controls (live calls cost money):
- Optional on-disk cache of extracted visual cues (BARKGATE_VISION_CACHE_DIR). The
  key covers everything sent to the model, so re-scoring an unchanged clip after
  a scoring-only code change never calls the API again. Off unless set.
- Token usage from each live call is recorded in provider_meta["usage"].
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from .config import AppConfig, redact_secrets
from .models import AcousticFeatures, DogProfile, VisualCues
from .vision import build_visual_cues

EXTRACTION_PROMPT = """Analyze this dog's facial expression, ear position, eye/brow tension, mouth/muzzle, posture, and tail across the provided frames/video.
Return ONLY valid JSON with these exact keys and allowed enum values:
{
  "ears": "forward_erect | relaxed | pinned_back | rotated | occluded",
  "eyes_brow": "soft_blinking | hard_stare | whale_eye | inner_brow_raise | squinting_pain | occluded",
  "mouth_muzzle": "relaxed_open | play_grin | tense_closed | lip_curl_snarl | lip_lick_yawn | occluded",
  "posture": "play_bow | play_wrestle | stiff_forward | neutral_loose | crouched_back | hunched_guarding | occluded",
  "tail": "loose_wag | high_stiff | tucked_low | rapid_low_wag | neutral | occluded",
  "occluded_channels": ["list of any obscured body parts from ears/eyes_brow/mouth_muzzle/posture/tail"],
  "frame_sharpness": 0.0 to 1.0,
  "visible_face_ratio": 0.0 to 1.0
}
Never guess an occluded channel; mark it "occluded".
Judge ears relative to this dog's natural ear type (given below): floppy/drop ears
hang by default - only report "pinned_back" if they are clearly pulled back flat
against the head; otherwise use "relaxed" or "forward_erect".
A fence, bars, or mesh in front of the dog is not occlusion if the body part is
still visible through it.
Use posture "play_wrestle" for social play-fighting: dogs wrestling, rolling over,
mouthing each other with loose, bouncy bodies, taking turns on top. Growls during
this are normal play noises - report what the bodies show."""


# Live provider calls can be slow (video understanding took ~30s in testing) and
# overloaded services return 429/5xx transiently. These are tunable by env var.
_RETRYABLE_HTTP = {429, 500, 502, 503, 504}


def _provider_timeout_sec() -> float:
    try:
        return max(5.0, float(os.environ.get("BARKGATE_PROVIDER_TIMEOUT_SEC", "90")))
    except ValueError:
        return 90.0


def _post_json(req: urllib.request.Request, *, attempts: int = 3) -> dict[str, Any]:
    """POST and parse JSON, retrying overload errors with exponential backoff.

    Backoff waits 2s, then 4s between attempts. Non-retryable errors (bad key,
    bad request) raise immediately so the pipeline can fall back to offline.
    """
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(req, timeout=_provider_timeout_sec()) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code not in _RETRYABLE_HTTP or attempt == attempts:
                raise
        except (TimeoutError, urllib.error.URLError):
            if attempt == attempts:
                raise
        time.sleep(2 ** attempt)
    raise RuntimeError("unreachable")


# Inline request bodies are capped at 20 MB by Gemini; base64 inflates bytes by
# 4/3, so ~14 MB of raw video is the largest clip that fits with the prompt.
GEMINI_INLINE_VIDEO_MAX_BYTES = 14 * 1024 * 1024
_VIDEO_MIME = {".mp4": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm", ".mkv": "video/x-matroska", ".avi": "video/x-msvideo"}


# JSON schema mirroring EXTRACTION_PROMPT. Sent as Claude structured output
# (output_config.format) so the reply is guaranteed-valid JSON restricted to the
# allowed DogFACS values - no fenced markdown, no invented labels.
_CHANNELS = ["ears", "eyes_brow", "mouth_muzzle", "posture", "tail"]
VISUAL_CUES_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "ears": {"type": "string", "enum": ["forward_erect", "relaxed", "pinned_back", "rotated", "occluded"]},
        "eyes_brow": {"type": "string", "enum": ["soft_blinking", "hard_stare", "whale_eye", "inner_brow_raise", "squinting_pain", "occluded"]},
        "mouth_muzzle": {"type": "string", "enum": ["relaxed_open", "play_grin", "tense_closed", "lip_curl_snarl", "lip_lick_yawn", "occluded"]},
        "posture": {"type": "string", "enum": ["play_bow", "play_wrestle", "stiff_forward", "neutral_loose", "crouched_back", "hunched_guarding", "occluded"]},
        "tail": {"type": "string", "enum": ["loose_wag", "high_stiff", "tucked_low", "rapid_low_wag", "neutral", "occluded"]},
        "occluded_channels": {"type": "array", "items": {"type": "string", "enum": _CHANNELS}},
        "frame_sharpness": {"type": "number"},
        "visible_face_ratio": {"type": "number"},
    },
    "required": ["ears", "eyes_brow", "mouth_muzzle", "posture", "tail", "occluded_channels", "frame_sharpness", "visible_face_ratio"],
    "additionalProperties": False,
}


def _profile_hint(profile: DogProfile) -> str:
    return (
        f"Dog profile: {profile.breed} ({profile.size_class}, {profile.age_stage}, {profile.sex}); "
        f"natural ear type: {profile.ear_type}, tail type: {profile.tail_type}, coat: {profile.coat_occlusion}."
    )


def _parse_json_block(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        cleaned = "\n".join(line for line in lines if not line.strip().startswith("```"))
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("Provider did not return a JSON object.")
    return json.loads(cleaned[start : end + 1])


def _extract_gemini(
    upload_path: Path | None,
    keyframes: list[Path],
    acoustics: AcousticFeatures,
    profile: DogProfile,
    model: str,
) -> dict[str, Any]:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set.")

    parts: list[dict[str, Any]] = [
        {
            "text": (
                f"{EXTRACTION_PROMPT}\n\n{_profile_hint(profile)} "
                f"Measured acoustics: F0={acoustics.f0_mean_hz}Hz (z={acoustics.normalized_pitch_z:+.2f}), "
                f"contour={acoustics.intonation_contour}, roughness={acoustics.spectral_roughness}."
            )
        }
    ]
    # Gemini's advantage is native video+audio understanding, so send the clip
    # itself when it fits inline; otherwise fall back to sampled keyframes.
    # upload_path is the metadata-stripped copy, never the original file, which
    # can carry GPS coordinates and device details.
    mime = _VIDEO_MIME.get(upload_path.suffix.lower()) if upload_path else None
    if upload_path and mime and upload_path.stat().st_size <= GEMINI_INLINE_VIDEO_MAX_BYTES:
        parts.append(
            {"inline_data": {"mime_type": mime, "data": base64.b64encode(upload_path.read_bytes()).decode("ascii")}}
        )
    else:
        for kf in keyframes[:4]:
            parts.append(
                {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(kf.read_bytes()).decode("ascii")}}
            )

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = json.dumps(
        {
            "contents": [{"parts": parts}],
            # Ask for raw JSON (no markdown fences) so parsing is reliable.
            "generationConfig": {"responseMimeType": "application/json"},
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    payload = _post_json(req)
    text = payload["candidates"][0]["content"]["parts"][0]["text"]
    out = _parse_json_block(text)
    um = payload.get("usageMetadata") or {}
    out["_usage"] = {
        "input_tokens": um.get("promptTokenCount", 0),
        # Gemini reports thinking separately; both are billed as output.
        "output_tokens": um.get("candidatesTokenCount", 0) + um.get("thoughtsTokenCount", 0),
    }
    return out


def _extract_anthropic(
    keyframes: list[Path],
    acoustics: AcousticFeatures,
    profile: DogProfile,
    model: str,
) -> dict[str, Any]:
    api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY is not set.")

    content: list[dict[str, Any]] = []
    for kf in keyframes[:4]:
        content.append(
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": "image/jpeg",
                    "data": base64.b64encode(kf.read_bytes()).decode("ascii"),
                },
            }
        )
    content.append(
        {
            "type": "text",
            "text": (
                f"{EXTRACTION_PROMPT}\n\n{_profile_hint(profile)} "
                f"Acoustics: F0={acoustics.f0_mean_hz}Hz (z={acoustics.normalized_pitch_z:+.2f}), "
                f"contour={acoustics.intonation_contour}."
            ),
        }
    )

    request: dict[str, Any] = {
        "model": model,
        # Current Claude models may think before answering and the thinking
        # counts against max_tokens - 512 left no room for the JSON (it was
        # cut off after 457 thinking tokens). 16000 is a ceiling, not a cost:
        # you pay only for tokens actually produced.
        "max_tokens": 16000,
        "output_config": {
            # "low" effort keeps any thinking short - this is a quick visual
            # classification, not a reasoning task.
            "effort": "low",
            "format": {"type": "json_schema", "schema": VISUAL_CUES_SCHEMA},
        },
        # If a safety classifier declines, the API re-runs the request on a
        # suitable fallback model instead of returning nothing.
        "fallbacks": "default",
        "messages": [{"role": "user", "content": content}],
    }
    thinking = _anthropic_thinking_off(model)
    if thinking:
        # Thinking tokens are billed as output and were most of each call's
        # cost; filling in a fixed JSON schema from 4 frames doesn't need them.
        request["thinking"] = thinking
    body = json.dumps(request).encode("utf-8")
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=body,
        headers={
            "Content-Type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "anthropic-beta": "server-side-fallback-2026-07-01",
        },
        method="POST",
    )
    payload = _post_json(req)
    stop = payload.get("stop_reason")
    if stop == "refusal":
        raise RuntimeError(f"Claude declined the request (stop_details={payload.get('stop_details')}).")
    if stop == "max_tokens":
        raise RuntimeError("Claude hit max_tokens before finishing the JSON answer.")
    # The reply can contain thinking blocks before the answer; only "text"
    # blocks hold the JSON, so join those and ignore everything else.
    text = "".join(b.get("text", "") for b in payload.get("content", []) if b.get("type") == "text")
    out = _parse_json_block(text)
    u = payload.get("usage") or {}
    out["_usage"] = {"input_tokens": u.get("input_tokens", 0), "output_tokens": u.get("output_tokens", 0)}
    return out


def _anthropic_thinking_off(model: str) -> dict[str, str] | None:
    """The request field that turns thinking off for this model, or None if it can't be.

    Each model family spells this differently, and a wrong value is a 400:
    Sonnet 5.5 rejects {"type": "disabled"} and uses "between_tools" instead;
    Haiku 5.5 accepts "disabled" (at effort high or below, which "low" is);
    Opus 5.5 can't turn thinking off at all - only effort lowers it.
    """
    m = model.lower()
    if m.startswith("claude-sonnet-5-5"):
        return {"type": "between_tools"}
    if m.startswith("claude-haiku-5-5"):
        return {"type": "disabled"}
    return None


def _extract_openai(
    keyframes: list[Path],
    acoustics: AcousticFeatures,
    profile: DogProfile,
    model: str,
) -> dict[str, Any]:
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not set.")

    content: list[dict[str, Any]] = [
        {
            "type": "text",
            "text": (
                f"{EXTRACTION_PROMPT}\n\n{_profile_hint(profile)} "
                f"Acoustics: F0={acoustics.f0_mean_hz}Hz (z={acoustics.normalized_pitch_z:+.2f})."
            ),
        }
    ]
    for kf in keyframes[:4]:
        b64 = base64.b64encode(kf.read_bytes()).decode("ascii")
        content.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}})

    request: dict[str, Any] = {
        "model": model,
        # Newer OpenAI models reject "max_tokens" (400) and require
        # "max_completion_tokens", which older models also accept. Reasoning
        # models spend part of this on hidden reasoning, so leave headroom.
        "max_completion_tokens": 16000,
        # Strict structured output: the reply must match the schema exactly,
        # so values like occluded_channels=["none"] can't come back.
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "dogfacs_visual_cues", "strict": True, "schema": VISUAL_CUES_SCHEMA},
        },
        "messages": [{"role": "user", "content": content}],
    }
    if _is_openai_reasoning_model(model):
        # Keep hidden reasoning short for a quick visual classification.
        # (Non-reasoning models such as gpt-4o reject this parameter.)
        request["reasoning_effort"] = "low"
    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=json.dumps(request).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        method="POST",
    )
    payload = _post_json(req)
    choice = payload["choices"][0]
    message = choice.get("message", {})
    if message.get("refusal"):
        raise RuntimeError(f"OpenAI model declined the request: {message['refusal']}")
    if choice.get("finish_reason") == "length":
        raise RuntimeError("OpenAI model hit max_completion_tokens before finishing the JSON answer.")
    out = _parse_json_block(message.get("content") or "")
    u = payload.get("usage") or {}
    out["_usage"] = {"input_tokens": u.get("prompt_tokens", 0), "output_tokens": u.get("completion_tokens", 0)}
    return out


def _is_openai_reasoning_model(model: str) -> bool:
    """gpt-4.x / gpt-4o / gpt-3.5 are non-reasoning; gpt-5+, gpt-6+ and o-series reason."""
    m = model.lower()
    return not m.startswith(("gpt-4", "gpt-3", "chatgpt-4"))


def _audio_can_pass_b1(ac: AcousticFeatures) -> bool:
    """Mirror of the gate's B1 signal checks that depend only on the audio."""
    from .gate import SINGLE_BURST_MIN_HNR_DB  # local import: gate is heavier and imports confidence

    if ac.bark_count < 1 or ac.f0_mean_hz <= 0.0:
        return False
    return not (ac.bark_count == 1 and ac.hnr_db < SINGLE_BURST_MIN_HNR_DB)


# Bump when keyframe extraction changes, so old cache entries stop matching.
VISION_CACHE_VERSION = "1"


def _vision_cache_file(
    provider: str,
    model: str,
    media_path: Path,
    keyframes: list[Path],
    acoustics: AcousticFeatures,
    profile: DogProfile,
) -> Path | None:
    """Cache location for this exact request, or None when caching is off.

    The key is a SHA-256 over everything that shapes the model's answer:
    provider, model, prompt, schema, the dog profile hint, the acoustic values
    quoted in the prompt, and the clip's own bytes. Change any of them and the
    cache misses, so a stale answer is never reused. BARKGATE_VISION_CACHE_TAG
    lets an eval keep separate entries per repeat (for consistency checks).
    """
    root = os.environ.get("BARKGATE_VISION_CACHE_DIR", "").strip()
    if not root:
        return None
    h = hashlib.sha256()
    for part in (
        VISION_CACHE_VERSION,
        provider,
        model,
        EXTRACTION_PROMPT,
        json.dumps(VISUAL_CUES_SCHEMA, sort_keys=True),
        _profile_hint(profile),
        f"{acoustics.f0_mean_hz}|{acoustics.normalized_pitch_z:+.2f}|{acoustics.intonation_contour}|{acoustics.spectral_roughness}",
        str(len(keyframes[:4])),
        os.environ.get("BARKGATE_VISION_CACHE_TAG", ""),
    ):
        h.update(part.encode("utf-8"))
        h.update(b"\0")  # separator, so "ab"+"c" never collides with "a"+"bc"
    with media_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return Path(root) / provider / f"{h.hexdigest()}.json"


def extract_visual_cues(
    *,
    media_path: Path,
    keyframes: list[Path],
    sidecar: dict[str, Any],
    acoustics: AcousticFeatures,
    profile: DogProfile,
    config: AppConfig,
    upload_path: Path | None = None,
) -> tuple[VisualCues, dict[str, Any]]:
    """Extract DogFACS visual cues using the configured provider, with safe scripted default.

    media_path (the original) is only hashed for the cache key. upload_path is
    the metadata-stripped copy; without one, Gemini gets keyframes instead.
    """
    provider = config.provider
    meta: dict[str, Any] = {"requested_provider": provider, "used_provider": "scripted", "egress": False}

    # Don't pay for vision on a clip the gate will refuse anyway: with no usable
    # vocalization, B1 rejects it whatever the video shows. (In one eval run, 5
    # of 8 paid calls were spent on such clips.)
    if provider in ("gemini", "anthropic", "openai") and not _audio_can_pass_b1(acoustics):
        meta["fallback_reason"] = (
            "skipped: no usable dog vocalization in the audio (B1 will refuse it), so no paid vision call was made"
        )
        provider = "scripted"

    live = None
    if provider == "gemini" and config.has_gemini_key:
        live = (config.gemini_model, lambda: _extract_gemini(upload_path, keyframes, acoustics, profile, config.gemini_model))
    elif provider == "anthropic" and config.has_anthropic_key and keyframes:
        live = (config.anthropic_model, lambda: _extract_anthropic(keyframes, acoustics, profile, config.anthropic_model))
    elif provider == "openai" and config.has_openai_key and keyframes:
        live = (config.openai_model, lambda: _extract_openai(keyframes, acoustics, profile, config.openai_model))

    if live is not None:
        model, call = live
        used = f"{provider}:{model}"
        cache_file = _vision_cache_file(provider, model, media_path, keyframes, acoustics, profile)
        try:
            if cache_file is not None and cache_file.exists():
                raw = json.loads(cache_file.read_text(encoding="utf-8"))
                meta.update({"used_provider": used, "vision_cache": "hit"})
            elif os.environ.get("BARKGATE_VISION_CACHE_ONLY") == "1":
                # Re-scoring mode: reuse earlier paid answers, never buy new ones.
                # A miss falls back to the offline path below, and the eval runner
                # counts it as provider_failed (neither right nor wrong).
                raise RuntimeError("cache-only run: no cached cues for this clip, so no paid call was made")
            else:
                raw = call()
                meta.update({"used_provider": used, "egress": True, "usage": raw.pop("_usage", {})})
                if cache_file is not None:
                    cache_file.parent.mkdir(parents=True, exist_ok=True)
                    cache_file.write_text(json.dumps(raw), encoding="utf-8")
                    meta["vision_cache"] = "miss"
            raw.pop("_usage", None)
            return build_visual_cues(raw, profile, provider_used=used), meta
        except Exception as exc:
            meta["fallback_reason"] = redact_secrets(str(exc))

    # Offline deterministic scripted path: uses sidecar visual annotations if present,
    # otherwise marks visual channels occluded (honest audio-only mode).
    raw_vis = sidecar.get("visual_cues")
    if isinstance(raw_vis, dict):
        return build_visual_cues(raw_vis, profile, provider_used="scripted"), meta

    audio_only_raw = {
        "ears": "occluded",
        "eyes_brow": "occluded",
        "mouth_muzzle": "occluded",
        "posture": "occluded",
        "tail": "occluded",
        "occluded_channels": ["ears", "eyes_brow", "mouth_muzzle", "posture", "tail"],
        "frame_sharpness": 0.0,
        "visible_face_ratio": 0.0,
    }
    if meta.get("fallback_reason"):
        meta["note"] = (
            f"live provider '{provider}' failed ({meta['fallback_reason']}); "
            "scored in audio-only mode with widened bounds"
        )
    else:
        meta["note"] = "no live provider or sidecar visual cues; scored in audio-only mode with widened bounds"
    return build_visual_cues(audio_only_raw, profile, provider_used="scripted_audio_only"), meta
