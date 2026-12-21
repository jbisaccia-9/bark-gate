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
import re
import shutil
import struct
import subprocess
import tempfile
import urllib.request
import uuid
import wave
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from .config import URLSecurityError, validate_media_url
from .models import MediaManifest

SUPPORTED_VIDEO_EXTS = frozenset({".mp4", ".mov", ".webm", ".mkv", ".avi", ".ogv"})
SUPPORTED_AUDIO_EXTS = frozenset({".wav"})
DIRECT_MEDIA_EXTS = SUPPORTED_VIDEO_EXTS | SUPPORTED_AUDIO_EXTS

CONTENT_TYPE_EXT = {
    "video/mp4": ".mp4",
    "video/quicktime": ".mov",
    "video/webm": ".webm",
    "video/ogg": ".ogv",
    "video/x-matroska": ".mkv",
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
    "audio/wave": ".wav",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def ytdlp_available() -> bool:
    return shutil.which("yt-dlp") is not None


def _run_tool(cmd: list[str], problem: str) -> subprocess.CompletedProcess[str]:
    """Run ffmpeg/ffprobe; on failure raise a message without the command line or local paths."""
    proc = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(f"{problem} ({cmd[0]} exit {proc.returncode}). The file may be corrupt or unsupported.")
    return proc


# Tags that ffmpeg itself writes or that only describe the container format.
_BENIGN_TAGS = frozenset(
    {"major_brand", "minor_version", "compatible_brands", "encoder", "language", "vendor_id", "duration"}
)
_BENIGN_HANDLERS = frozenset({"VideoHandler", "SoundHandler"})


def metadata_tags_present(path: Path) -> list[str]:
    """List identifying metadata ffprobe finds in a file: GPS, device, dates, comments, data tracks."""
    proc = _run_tool(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-show_chapters", "-of", "json", str(path)],
        "Could not inspect media metadata",
    )
    info = json.loads(proc.stdout)
    found: set[str] = set()
    for section in [info.get("format", {}), *info.get("streams", []), *info.get("chapters", [])]:
        for key, value in (section.get("tags") or {}).items():
            low = key.lower()
            if low in _BENIGN_TAGS or (low == "handler_name" and value in _BENIGN_HANDLERS):
                continue
            found.add(key)
    # Phones and action cameras keep a timed GPS log in a separate data track.
    if any(s.get("codec_type") not in ("video", "audio") for s in info.get("streams", [])):
        found.add("data_track")
    return sorted(found)


def strip_media_metadata(media_path: Path, out_dir: Path) -> Path | None:
    """Remux the first video + audio track into a metadata-free copy (no re-encode).

    Returns None if the clip can't be remuxed or anything identifying survives;
    callers must then use keyframes and never fall back to the original file.
    """
    out_path = out_dir / f"stripped{media_path.suffix.lower()}"
    try:
        _run_tool(
            [
                "ffmpeg", "-y", "-v", "error", "-i", str(media_path),
                # Explicit maps drop every data / subtitle / attachment track.
                "-map", "0:v:0", "-map", "0:a:0?",
                # Global, per-stream and chapter metadata.
                "-map_metadata", "-1", "-map_metadata:s:v", "-1", "-map_metadata:s:a", "-1", "-map_chapters", "-1",
                "-fflags", "+bitexact", "-c", "copy", str(out_path),
            ],
            "Could not strip media metadata",
        )
        if not metadata_tags_present(out_path):
            return out_path
    except (RuntimeError, ValueError):
        pass
    out_path.unlink(missing_ok=True)
    return None


def _wav_extra_chunks(path: Path) -> list[str]:
    """Names of WAV chunks other than the audio itself (LIST/INFO, bext, iXML, id3 ...)."""
    extra: list[str] = []
    with path.open("rb") as fh:
        fh.seek(12)  # RIFF <size> WAVE
        while len(header := fh.read(8)) == 8:
            name, size = struct.unpack("<4sI", header)
            if name not in (b"fmt ", b"data", b"fact"):
                extra.append(name.decode("latin-1").strip())
            fh.seek(size + (size & 1), 1)  # chunks are padded to even length
    return extra


def _rewrite_wav(src: Path, dest: Path) -> None:
    """Copy only the audio samples of a WAV, leaving every metadata chunk behind."""
    with wave.open(str(src), "rb") as rf, wave.open(str(dest), "wb") as wf:
        wf.setparams(rf.getparams())
        wf.writeframes(rf.readframes(rf.getnframes()))


def is_remote_url(value: str) -> bool:
    low = (value or "").strip().lower()
    return low.startswith("http://") or low.startswith("https://")


def extract_youtube_id(url: str) -> str | None:
    """Extract an 11-character YouTube video ID from watch, shorts, embed, or youtu.be URLs."""
    parsed = urlparse((url or "").strip())
    raw_host = (parsed.hostname or "").lower()
    host = raw_host[4:] if raw_host.startswith("www.") else raw_host
    if host == "youtu.be":
        vid = parsed.path.strip("/").split("/")[0]
        return vid if re.match(r"^[A-Za-z0-9_-]{11}$", vid) else None
    if host in ("youtube.com", "m.youtube.com", "music.youtube.com", "youtube-nocookie.com"):
        if parsed.path == "/watch":
            vid = (parse_qs(parsed.query).get("v") or [""])[0]
            return vid if re.match(r"^[A-Za-z0-9_-]{11}$", vid) else None
        for prefix in ("/shorts/", "/embed/", "/live/"):
            if parsed.path.startswith(prefix):
                vid = parsed.path[len(prefix) :].split("/")[0]
                return vid if re.match(r"^[A-Za-z0-9_-]{11}$", vid) else None
    return None


MAX_REDIRECTS = 5


class _ValidatingRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Re-run SSRF + host-allowlist checks on every redirect BEFORE following it.

    urllib's default handler follows a 302 to wherever it points and only then
    lets you inspect the final URL - by which time a request to an internal
    address (e.g. 169.254.169.254 cloud metadata) has already been sent.
    redirect_request() is the hook urllib calls for each hop, so validating
    here blocks the request instead of just discarding the response.
    """

    max_redirections = MAX_REDIRECTS  # urllib's per-request hop limit (default 10)

    def __init__(self, allowed_hosts: tuple[str, ...], resolve_dns: bool) -> None:
        super().__init__()
        self._allowed_hosts = allowed_hosts
        self._resolve_dns = resolve_dns

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401 - urllib hook
        validate_media_url(newurl, allowed_hosts=self._allowed_hosts, resolve_dns=self._resolve_dns)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def build_ytdlp_command(url: str, out_tmpl: str, max_mb: int) -> list[str]:
    """Build a locked-down yt-dlp argv for a pre-validated URL.

    yt-dlp fetches pages and media itself, so bark-gate can't vet each request.
    Instead it narrows what yt-dlp is allowed to do:
      --ignore-config            ignore any user/system yt-dlp config files
      --use-extractors default,-generic
                                 only site-specific extractors (YouTube, Vimeo,
                                 Wikimedia, ...); the "generic" extractor, which
                                 scrapes ANY web page and follows embedded links
                                 to arbitrary hosts, is disabled
      --no-playlist / --no-exec  one video only, never run post-download commands
      --                         end of options: the URL can never be read as a flag
    """
    fmt = (
        f"best[ext=mp4][vcodec^=avc][acodec^=mp4a][filesize<={max_mb}M]/"
        f"bestvideo[vcodec^=avc][ext=mp4]+bestaudio[acodec^=mp4a]/"
        f"best[ext=mp4][acodec!=none][vcodec!=none][filesize<={max_mb}M]/"
        f"bestvideo[ext=mp4]+bestaudio[ext=m4a]/"
        f"best[acodec!=none]/best"
    )
    return [
        "yt-dlp",
        "--ignore-config",
        "--use-extractors",
        "default,-generic",
        "--no-playlist",
        "--no-exec",
        "--max-filesize",
        f"{max_mb}M",
        "-S",
        "vcodec:h264,acodec:m4a",
        "-f",
        fmt,
        "--merge-output-format",
        "mp4",
        "-o",
        out_tmpl,
        "--",
        url,
    ]


def download_media_from_url(
    raw_url: str,
    dest_dir: Path,
    *,
    max_mb: int = 50,
    allowed_hosts: tuple[str, ...] = (),
    resolve_dns: bool = True,
) -> tuple[Path, dict[str, Any]]:
    """Safely download a YouTube or direct web video/audio URL into dest_dir.

    Enforces SSRF validation before download and after redirects, caps total
    bytes at max_mb, and uses yt-dlp for YouTube/web video pages or stdlib
    streaming HTTP for direct .mp4/.mov/.webm/.wav URLs.
    """
    url, host = validate_media_url(raw_url, allowed_hosts=allowed_hosts, resolve_dns=resolve_dns)
    dest_dir.mkdir(parents=True, exist_ok=True)
    max_bytes = max_mb * 1024 * 1024
    token = uuid.uuid4().hex[:10]

    parsed = urlparse(url)
    path_ext = Path(parsed.path).suffix.lower()
    yt_id = extract_youtube_id(url)

    # Direct media URL path (fast stdlib streaming download with strict byte ceiling)
    if path_ext in DIRECT_MEDIA_EXTS and not yt_id:
        req = urllib.request.Request(url, headers={"User-Agent": "bark-gate/0.1"})
        # build_opener swaps urllib's default redirect handler for ours, so every
        # hop is validated before the next request goes out.
        opener = urllib.request.build_opener(_ValidatingRedirectHandler(allowed_hosts, resolve_dns))
        with opener.open(req, timeout=30) as resp:
            final_url = resp.geturl()
            # Belt and braces: the handler already checked every hop.
            validate_media_url(final_url, allowed_hosts=allowed_hosts, resolve_dns=resolve_dns)
            ctype = (resp.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            ext = path_ext if path_ext in DIRECT_MEDIA_EXTS else CONTENT_TYPE_EXT.get(ctype, ".mp4")
            out_path = dest_dir / f"url_{token}{ext}"
            total = 0
            with out_path.open("wb") as fh:
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > max_bytes:
                        fh.close()
                        out_path.unlink(missing_ok=True)
                        raise ValueError(f"Remote media exceeds {max_mb} MB limit.")
                    fh.write(chunk)
        return out_path, {
            "source_type": "direct_url",
            "source_host": host,
            "downloader": "urllib",
            "bytes": total,
        }

    # YouTube or general web video page: delegate to yt-dlp when installed
    if not ytdlp_available():
        raise RuntimeError(
            "yt-dlp is required to download YouTube and web-page videos. "
            "Install with `pip install yt-dlp` (or `pip install -e '.[url]'` / `brew install yt-dlp`), "
            "or paste a direct .mp4/.mov/.webm/.wav URL."
        )

    out_tmpl = str(dest_dir / f"url_{token}.%(ext)s")
    # For YouTube, hand yt-dlp a rebuilt canonical URL (just the 11-char ID), so
    # nothing else from the user-supplied URL reaches the downloader.
    fetch_url = f"https://www.youtube.com/watch?v={yt_id}" if yt_id else url
    cmd = build_ytdlp_command(fetch_url, out_tmpl, max_mb)
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0:
        err_msg = (proc.stderr or proc.stdout or "yt-dlp failed").strip().splitlines()[-1]
        raise RuntimeError(f"Failed to fetch video from {host}: {err_msg}")

    matches = sorted(dest_dir.glob(f"url_{token}.*"))
    media_files = [m for m in matches if m.suffix.lower() in DIRECT_MEDIA_EXTS]
    if not media_files:
        raise RuntimeError(f"Downloaded clip from {host} did not produce a supported video/audio file.")
    saved = media_files[0]
    if saved.stat().st_size > max_bytes:
        saved.unlink(missing_ok=True)
        raise ValueError(f"Downloaded video exceeds {max_mb} MB limit.")
    return saved, {
        "source_type": "youtube" if yt_id else "web_url",
        "source_host": host,
        "youtube_id": yt_id,
        "downloader": "yt-dlp",
        "bytes": saved.stat().st_size,
    }


def extract_media_and_audio(
    media_path: Path,
    safe_relpath: str,
    work_dir: Path | None = None,
) -> tuple[MediaManifest, Path, list[Path], dict[str, Any], Path | None]:
    """Inspect a video or WAV clip, strip metadata, extract 16 kHz mono WAV & keyframes.

    Returns (manifest, wav_path, keyframe_paths, sidecar_meta, upload_path).
    upload_path is a verified metadata-free copy of a video - the only version
    of the clip a live provider may receive - or None when there isn't one.
    manifest.exif_* reports what was actually found in the derived files.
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
        wav_path = media_path
        leftover = _wav_extra_chunks(media_path)
        if leftover:
            clean_dir = Path(work_dir) if work_dir else Path(tempfile.mkdtemp(prefix="barkgate_media_"))
            clean_dir.mkdir(parents=True, exist_ok=True)
            wav_path = clean_dir / f"{clip_id}.wav"
            _rewrite_wav(media_path, wav_path)
            leftover = _wav_extra_chunks(wav_path)
        manifest = MediaManifest(
            clip_id=clip_id,
            source_relpath=safe_relpath,
            sha256=clip_hash,
            container_format="wav+sidecar" if sidecar else "wav",
            duration_sec=duration,
            audio_sample_rate=sr,
            keyframe_count=kf_count,
            exif_stripped=not leftover,
            exif_tags_present=leftover,
        )
        return manifest, wav_path, [], sidecar, None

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
        probe = _run_tool(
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
            "Could not read this video",
        )
        duration = round(float(probe.stdout.strip() or "0.0"), 3)

        # A video with no audio track can't be decoded to WAV (ffmpeg exits with an
        # error). Instead of crashing, write silence of the same length: the DSP
        # then finds zero vocalization bursts and gate rule B1 refuses the clip
        # with a clear reason - the honest outcome for "no bark to translate".
        audio_probe = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", str(media_path)],
            capture_output=True,
            text=True,
        )
        has_audio = bool(audio_probe.stdout.strip())
        if not has_audio:
            with wave.open(str(wav_path), "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)  # 16-bit samples
                wf.setframerate(16000)
                wf.writeframes(b"\x00\x00" * int(16000 * max(duration, 0.5)))
            sidecar = {**sidecar, "audio_track_present": False}

        # Extract 16 kHz mono WAV with all container metadata/EXIF stripped (-map_metadata -1)
        if has_audio:
            _run_tool(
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
                "Could not decode the audio track",
            )

        # Sample up to 6 keyframes evenly spaced across the clip
        fps = max(0.5, min(2.0, 6.0 / max(duration, 1.0)))
        kf_pattern = out_dir / "frame_%02d.jpg"
        _run_tool(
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
            "Could not extract video frames",
        )
        keyframes = sorted(out_dir.glob("frame_*.jpg"))
        upload_path = strip_media_metadata(media_path, out_dir)
        # Measured, not assumed: check every derived file that is analysed or sent.
        derived = [wav_path, *keyframes, *([upload_path] if upload_path else [])]
        leftover = sorted({tag for f in derived for tag in metadata_tags_present(f)})
        manifest = MediaManifest(
            clip_id=clip_id,
            source_relpath=safe_relpath,
            sha256=clip_hash,
            container_format=ext.lstrip("."),
            duration_sec=duration,
            audio_sample_rate=16000,
            keyframe_count=len(keyframes),
            exif_stripped=not leftover,
            exif_tags_present=leftover,
        )
        return manifest, wav_path, keyframes, sidecar, upload_path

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
