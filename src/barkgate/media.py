"""Media ingestion, metadata stripping, and synthetic canine audio fixture generation.

Supports:
- Real video clips (.mp4, .mov, .webm, .mkv) via ffmpeg/ffprobe when installed.
- Native PCM WAV + optional JSON visual sidecar (zero external dependencies, used in CI).
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import shutil
import struct
import subprocess
import tempfile
import wave
from pathlib import Path
from typing import Any

from .models import MediaManifest

SUPPORTED_VIDEO_EXTS = frozenset({".mp4", ".mov", ".webm", ".mkv", ".avi"})
SUPPORTED_AUDIO_EXTS = frozenset({".wav"})


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def extract_media_and_audio(
    media_path: Path,
    safe_relpath: str,
    work_dir: Path | None = None,
) -> tuple[MediaManifest, Path, list[Path], dict[str, Any]]:
    """Inspect a video or WAV clip, strip metadata, extract 16 kHz mono WAV & keyframes.

    Returns (manifest, wav_path, keyframe_paths, sidecar_meta).
    """
    if not media_path.exists():
        raise FileNotFoundError(f"Media file does not exist: {safe_relpath}")

    ext = media_path.suffix.lower()
    clip_hash = sha256_file(media_path)
    clip_id = f"{media_path.stem}-{clip_hash[:8]}"

    sidecar_path = media_path.with_suffix(".meta.json")
    sidecar: dict[str, Any] = {}
    if sidecar_path.exists():
        sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))

    if ext in SUPPORTED_AUDIO_EXTS:
        with wave.open(str(media_path), "rb") as wf:
            sr = wf.getframerate()
            n_frames = wf.getnframes()
            duration = round(n_frames / max(sr, 1), 3)
        kf_count = int(sidecar.get("keyframe_count", 4))
        manifest = MediaManifest(
            clip_id=clip_id,
            source_relpath=safe_relpath,
            sha256=clip_hash,
            container_format="wav+sidecar" if sidecar else "wav",
            duration_sec=duration,
            audio_sample_rate=sr,
            keyframe_count=kf_count,
            exif_stripped=True,
            exif_tags_present=[],
        )
        return manifest, media_path, [], sidecar

    if ext in SUPPORTED_VIDEO_EXTS:
        if not ffmpeg_available():
            raise RuntimeError(
                "ffmpeg and ffprobe are required to decode video containers (.mp4/.mov/.webm). "
                "Install ffmpeg or pass a .wav + .meta.json clip for offline testing."
            )
        out_dir = Path(work_dir) if work_dir else Path(tempfile.mkdtemp(prefix="barkgate_media_"))
        out_dir.mkdir(parents=True, exist_ok=True)
        wav_path = out_dir / f"{clip_id}.wav"

        # Probe duration via ffprobe
        probe = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(media_path),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        duration = round(float(probe.stdout.strip() or "0.0"), 3)

        # Extract 16 kHz mono WAV with all container metadata/EXIF stripped (-map_metadata -1)
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(media_path),
                "-map_metadata",
                "-1",
                "-vn",
                "-ac",
                "1",
                "-ar",
                "16000",
                "-sample_fmt",
                "s16",
                str(wav_path),
            ],
            capture_output=True,
            check=True,
        )

        # Sample up to 6 keyframes evenly spaced across the clip
        fps = max(0.5, min(2.0, 6.0 / max(duration, 1.0)))
        kf_pattern = out_dir / "frame_%02d.jpg"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(media_path),
                "-map_metadata",
                "-1",
                "-vf",
                f"fps={fps:.3f},scale=640:-1",
                "-frames:v",
                "6",
                str(kf_pattern),
            ],
            capture_output=True,
            check=True,
        )
        keyframes = sorted(out_dir.glob("frame_*.jpg"))
        manifest = MediaManifest(
            clip_id=clip_id,
            source_relpath=safe_relpath,
            sha256=clip_hash,
            container_format=ext.lstrip("."),
            duration_sec=duration,
            audio_sample_rate=16000,
            keyframe_count=len(keyframes),
            exif_stripped=True,
            exif_tags_present=[],
        )
        return manifest, wav_path, keyframes, sidecar

    raise ValueError(f"Unsupported media format: {ext!r}")


def synthesize_canine_wav(
    dest_path: Path,
    *,
    f0_start_hz: float,
    f0_end_hz: float,
    bark_count: int = 3,
    bark_duration_sec: float = 0.24,
    inter_bark_gap_sec: float = 0.22,
    roughness: float = 0.20,
    snr_db: float = 22.0,
    sample_rate: int = 16000,
    seed: int = 42,
) -> Path:
    """Generate a deterministic 16-bit PCM WAV clip mimicking canine vocalization acoustics.

    Used by `seed.py` and unit tests so `acoustics.py` runs real DSP math offline.
    """
    rng = random.Random(seed)
    lead_silence = 0.30
    tail_silence = 0.30
    total_sec = (
        lead_silence
        + bark_count * bark_duration_sec
        + max(0, bark_count - 1) * inter_bark_gap_sec
        + tail_silence
    )
    total_samples = int(total_sec * sample_rate)
    signal = [0.0] * total_samples

    # Compute signal amplitude and background noise amplitude for target SNR.
    sig_amp = 0.55
    noise_amp = sig_amp / (10.0 ** (snr_db / 20.0))

    cursor = lead_silence
    for b_idx in range(bark_count):
        start_i = int(cursor * sample_rate)
        n_samp = int(bark_duration_sec * sample_rate)
        phase = 0.0
        for i in range(n_samp):
            idx = start_i + i
            if idx >= total_samples:
                break
            frac = i / max(n_samp - 1, 1)
            # Smooth attack/decay envelope
            env = math.sin(math.pi * frac) ** 0.7
            # Instantaneous F0 sweep (rising, falling, or flat)
            f0 = f0_start_hz + (f0_end_hz - f0_start_hz) * frac
            phase += 2.0 * math.pi * f0 / sample_rate
            # Harmonic stack + controlled roughness/subharmonic noise
            tonal = (
                0.65 * math.sin(phase)
                + 0.25 * math.sin(2.0 * phase)
                + 0.10 * math.sin(3.0 * phase)
            )
            rasp = (rng.uniform(-1.0, 1.0)) * roughness * 0.85
            signal[idx] += env * sig_amp * ((1.0 - 0.5 * roughness) * tonal + rasp)
        cursor += bark_duration_sec + inter_bark_gap_sec

    # Add background room/outdoor noise across entire clip.
    pcm = bytearray()
    for s in signal:
        val = s + rng.gauss(0.0, noise_amp)
        clamped = max(-0.99, min(0.99, val))
        pcm.extend(struct.pack("<h", int(clamped * 32767)))

    dest_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(dest_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(pcm))
    return dest_path
