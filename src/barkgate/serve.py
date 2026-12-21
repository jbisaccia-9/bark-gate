"""Local stdlib HTTP server for uploading dog videos/WAVs and viewing gated 7-language analyses.

Binds to 127.0.0.1 by default, caps upload size via BARKGATE_MAX_UPLOAD_MB,
jails uploads to the local uploads/ directory, and never exposes API keys.
"""

from __future__ import annotations

import base64
import ipaddress
import json
import sys
import uuid
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from .config import (
    AppConfig,
    URLSecurityError,
    load_config,
    public_error,
    redact_secrets,
    resolve_authorized_media_path,
)
from .demo import run_demo
from .dog_profile import list_known_breeds
from .gate import evaluate_packet
from .media import ffmpeg_available, ytdlp_available
from .pipeline import analyze_clip, analyze_url
from .seed import seed_corpus

STATIC_INDEX = Path(__file__).resolve().parent / "static" / "index.html"
ALLOWED_UPLOAD_EXTS = frozenset({".mp4", ".mov", ".webm", ".mkv", ".ogv", ".wav"})
MIME_BY_EXT = {
    ".mp4": "video/mp4",
    ".mov": "video/quicktime",
    ".webm": "video/webm",
    ".mkv": "video/x-matroska",
    ".ogv": "video/ogg",
    ".wav": "audio/wav",
}


def _is_ip(value: str) -> bool:
    try:
        ipaddress.ip_address(value)
        return True
    except ValueError:
        return False


def host_header_allowed(host_header: str | None, bind_host: str) -> bool:
    """True if the Host header names this server.

    A DNS-rebinding page reaches 127.0.0.1 under its own hostname, so any
    unexpected name is refused. When the user deliberately binds to every
    interface, IP-literal hosts are accepted too (an IP can't be rebound).
    """
    try:
        name = (urlsplit(f"//{host_header or ''}").hostname or "").lower()
    except ValueError:
        return False
    if name in {"localhost", "127.0.0.1", "::1"} or (name and name == bind_host.lower()):
        return True
    return bind_host in ("0.0.0.0", "::") and _is_ip(name)


def parse_byte_range(header: str, total: int) -> tuple[int, int] | None:
    """Parse a single "bytes=" range into inclusive (start, end); None if unsatisfiable.

    Raises ValueError when the header is malformed (callers then ignore it).
    """
    unit, _, spec = header.partition("=")
    start_s, dash, end_s = spec.split(",")[0].strip().partition("-")
    if unit.strip() != "bytes" or not dash or not (start_s or end_s):
        raise ValueError("malformed Range header")
    if any(s and not (s.isascii() and s.isdigit()) for s in (start_s, end_s)):
        raise ValueError("malformed Range header")
    if not start_s:  # "-N" means the last N bytes
        n = min(int(end_s), total)
        return (total - n, total - 1) if n else None
    start = int(start_s)
    end = min(int(end_s), total - 1) if end_s else total - 1
    if end_s and int(end_s) < start:
        raise ValueError("malformed Range header")
    return (start, end) if start < total else None


def _make_handler(data_dir: Path, uploads_dir: Path, cfg: AppConfig, bind_host: str = "127.0.0.1"):
    class BarkGateHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            msg = format % args
            super().log_message("%s", redact_secrets(msg))

        def _send_json(self, code: int, payload: dict[str, Any]) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _refuse_foreign_request(self) -> bool:
            """Refuse requests another website makes through the user's browser."""
            host = self.headers.get("Host")
            if not host_header_allowed(host, bind_host):
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "Unexpected Host header refused."})
                return True
            origin = self.headers.get("Origin")
            foreign_origin = origin is not None and origin.lower() not in (
                f"http://{host}".lower(),
                f"https://{host}".lower(),
            )
            # Browsers set Sec-Fetch-Site themselves; pages can't forge it.
            foreign_site = self.headers.get("Sec-Fetch-Site") in ("cross-site", "same-site")
            if foreign_origin or (foreign_site and self.path.startswith("/api/")):
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "Cross-origin request refused."})
                return True
            return False

        def _send_failure(self, exc: Exception) -> None:
            print(redact_secrets(f"bark-gate: {type(exc).__name__}: {exc}"), file=sys.stderr)
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": public_error(exc)})

        def _serve_jailed_media(self, target_path: Path, jail_dir: Path) -> None:
            resolved = target_path.resolve()
            try:
                resolved.relative_to(jail_dir.resolve())
            except ValueError:
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "Path outside authorized directory."})
                return
            if not resolved.exists() or not resolved.is_file():
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Clip not found"})
                return
            mime = MIME_BY_EXT.get(resolved.suffix.lower())
            if not mime:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Unsupported media type."})
                return
            raw_bytes = resolved.read_bytes()
            total = len(raw_bytes)
            range_hdr = self.headers.get("Range")
            try:
                byte_range = parse_byte_range(range_hdr, total) if range_hdr else None
            except ValueError:
                range_hdr = None  # malformed: ignore it and send the whole file (RFC 9110)
            if range_hdr:
                if byte_range is None:
                    self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                    self.send_header("Content-Range", f"bytes */{total}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                start, end = byte_range
                chunk = raw_bytes[start : end + 1]
                self.send_response(HTTPStatus.PARTIAL_CONTENT)
                self.send_header("Content-Type", mime)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Range", f"bytes {start}-{end}/{total}")
                self.send_header("Content-Length", str(len(chunk)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(chunk)
                return

            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", mime)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(total))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw_bytes)

        def do_GET(self) -> None:  # noqa: N802
            if self._refuse_foreign_request():
                return
            if self.path in ("/", "/index.html"):
                html = STATIC_INDEX.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.end_headers()
                self.wfile.write(html)
                return

            if self.path == "/api/config":
                summary = cfg.safe_summary()
                summary["capabilities"] = {
                    "ffmpeg": ffmpeg_available(),
                    "ytdlp": ytdlp_available(),
                }
                self._send_json(HTTPStatus.OK, summary)
                return

            if self.path == "/api/breeds":
                self._send_json(HTTPStatus.OK, {"breeds": list_known_breeds()})
                return

            if self.path == "/api/demo":
                if not (data_dir / "manifest.json").exists():
                    seed_corpus(data_dir)
                demo_out = data_dir.parent / ".barkgate" / "web_demo"
                run_demo(data_dir, demo_out)
                items = []
                for pfile in sorted(demo_out.rglob("packet.json")):
                    vfile = pfile.parent / "verdict.json"
                    items.append(
                        {
                            "slug": pfile.parent.name,
                            "packet": json.loads(pfile.read_text(encoding="utf-8")),
                            "verdict": json.loads(vfile.read_text(encoding="utf-8")),
                        }
                    )
                self._send_json(HTTPStatus.OK, {"items": items})
                return

            if self.path.startswith("/api/media/"):
                raw_name = Path(self.path[len("/api/media/") :]).name
                self._serve_jailed_media(data_dir / "clips" / raw_name, data_dir / "clips")
                return

            if self.path.startswith("/api/uploads/"):
                raw_name = Path(self.path[len("/api/uploads/") :]).name
                self._serve_jailed_media(uploads_dir / raw_name, uploads_dir)
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

        def do_POST(self) -> None:  # noqa: N802
            if self._refuse_foreign_request():
                return
            if self.path not in ("/api/analyze", "/api/analyze-url"):
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
                return

            # A cross-site form or "simple" fetch can't send this type without a
            # CORS preflight, which this server never approves.
            if self.headers.get_content_type() != "application/json":
                self._send_json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": "Content-Type must be application/json."})
                return

            max_bytes = cfg.max_upload_mb * 1024 * 1024
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid Content-Length"})
                return
            if length <= 0 or length > max_bytes * 2:
                self._send_json(
                    HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                    {"error": f"Payload exceeds {cfg.max_upload_mb} MB limit."},
                )
                return

            if self.path == "/api/analyze-url":
                try:
                    body = json.loads(self.rfile.read(length).decode("utf-8"))
                    url = str(body.get("url", "")).strip()
                    packet, saved = analyze_url(
                        url=url,
                        dest_dir=uploads_dir,
                        breed=body.get("breed") or "mixed",
                        size_class=body.get("size_class") or None,
                        age_stage=body.get("age_stage") or "adult",
                        sex=body.get("sex") or "unknown",
                        neuter_status=body.get("neuter_status") or "unknown",
                        config=cfg,
                    )
                    verdict = evaluate_packet(packet)
                    self._send_json(
                        HTTPStatus.OK,
                        {
                            "delivered": verdict.passed,
                            "playback_url": f"/api/uploads/{saved.name}",
                            "playback_is_video": saved.suffix.lower() != ".wav",
                            "packet": packet.to_dict(),
                            "verdict": verdict.to_dict(),
                        },
                    )
                except URLSecurityError as exc:
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": f"REFUSED [B7]: {public_error(exc)}"})
                except Exception as exc:
                    self._send_failure(exc)
                return

            try:
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                filename = Path(str(body.get("filename", "upload.wav"))).name
                ext = Path(filename).suffix.lower()
                if ext not in ALLOWED_UPLOAD_EXTS:
                    self._send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"error": f"Unsupported file extension {ext!r}. Use .mp4, .mov, .webm, .mkv, .ogv, or .wav."},
                    )
                    return

                media_bytes = base64.b64decode(str(body.get("media_base64", "")), validate=True)
                if len(media_bytes) > max_bytes:
                    self._send_json(
                        HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                        {"error": f"Decoded clip exceeds {cfg.max_upload_mb} MB limit."},
                    )
                    return

                uploads_dir.mkdir(parents=True, exist_ok=True)
                saved = uploads_dir / f"{uuid.uuid4().hex[:10]}{ext}"
                saved.write_bytes(media_bytes)
                resolved, rel = resolve_authorized_media_path(str(saved), cfg.allowed_media_roots)

                packet = analyze_clip(
                    media_path=resolved,
                    safe_relpath=rel,
                    breed=body.get("breed") or "mixed",
                    size_class=body.get("size_class") or None,
                    age_stage=body.get("age_stage") or "adult",
                    sex=body.get("sex") or "unknown",
                    neuter_status=body.get("neuter_status") or "unknown",
                    config=cfg,
                )
                verdict = evaluate_packet(packet)
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "delivered": verdict.passed,
                        "playback_url": f"/api/uploads/{saved.name}",
                        "playback_is_video": saved.suffix.lower() != ".wav",
                        "packet": packet.to_dict(),
                        "verdict": verdict.to_dict(),
                    },
                )
            except Exception as exc:
                self._send_failure(exc)

    return BarkGateHandler


def run_server(data_dir: Path, host: str | None = None, port: int | None = None) -> None:
    uploads_dir = (Path.cwd() / "uploads").resolve()
    uploads_dir.mkdir(parents=True, exist_ok=True)
    cfg = load_config()
    # Ensure both data_dir and uploads_dir are authorized for local server analysis.
    roots = tuple(dict.fromkeys([*cfg.allowed_media_roots, data_dir.resolve(), uploads_dir]))
    cfg = AppConfig(**{**cfg.__dict__, "allowed_media_roots": roots})

    bind_host = host or cfg.host
    bind_port = port or cfg.port
    handler = _make_handler(data_dir.resolve(), uploads_dir, cfg, bind_host)
    server = ThreadingHTTPServer((bind_host, bind_port), handler)
    print(f"bark-gate UI listening on http://{bind_host}:{bind_port} (provider={cfg.provider}, translator={cfg.translator})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nshutting down bark-gate server")
        server.server_close()
