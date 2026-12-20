"""Local stdlib HTTP server for uploading dog videos/WAVs and viewing gated 7-language analyses.

Binds to 127.0.0.1 by default, caps upload size via BARKGATE_MAX_UPLOAD_MB,
jails uploads to the local uploads/ directory, and never exposes API keys.
"""

from __future__ import annotations

import base64
import json
import uuid
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .config import AppConfig, load_config, redact_secrets, resolve_authorized_media_path
from .demo import run_demo
from .dog_profile import list_known_breeds
from .gate import evaluate_packet
from .pipeline import analyze_clip
from .seed import seed_corpus

STATIC_INDEX = Path(__file__).resolve().parent / "static" / "index.html"
ALLOWED_UPLOAD_EXTS = frozenset({".mp4", ".mov", ".webm", ".mkv", ".wav"})


def _make_handler(data_dir: Path, uploads_dir: Path, cfg: AppConfig):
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

        def do_GET(self) -> None:  # noqa: N802
            if self.path in ("/", "/index.html"):
                html = STATIC_INDEX.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.end_headers()
                self.wfile.write(html)
                return

            if self.path == "/api/config":
                self._send_json(HTTPStatus.OK, cfg.safe_summary())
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
                if not raw_name.endswith(".wav"):
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Only .wav seeded clips are served here."})
                    return
                clip_path = (data_dir / "clips" / raw_name).resolve()
                try:
                    clip_path.relative_to((data_dir / "clips").resolve())
                except ValueError:
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": "Path outside seeded clips directory."})
                    return
                if not clip_path.exists():
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "Clip not found"})
                    return
                raw_bytes = clip_path.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "audio/wav")
                self.send_header("Content-Length", str(len(raw_bytes)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(raw_bytes)
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

        def do_POST(self) -> None:  # noqa: N802
            if self.path != "/api/analyze":
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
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

            try:
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                filename = Path(str(body.get("filename", "upload.wav"))).name
                ext = Path(filename).suffix.lower()
                if ext not in ALLOWED_UPLOAD_EXTS:
                    self._send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"error": f"Unsupported file extension {ext!r}. Use .mp4, .mov, .webm, or .wav."},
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
                        "packet": packet.to_dict(),
                        "verdict": verdict.to_dict(),
                    },
                )
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": redact_secrets(str(exc))})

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
    handler = _make_handler(data_dir.resolve(), uploads_dir, cfg)
    server = ThreadingHTTPServer((bind_host, bind_port), handler)
    print(f"bark-gate UI listening on http://{bind_host}:{bind_port} (provider={cfg.provider}, translator={cfg.translator})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nshutting down bark-gate server")
        server.server_close()
