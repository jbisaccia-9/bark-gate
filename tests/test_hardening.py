"""Regression tests for metadata stripping, the web UI's origin checks, SSRF ranges, errors, MCP startup and the push guard."""

from __future__ import annotations

import asyncio
import base64
import http.client
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import threading
import wave
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from barkgate.config import (
    PathBoundaryError,
    URLSecurityError,
    detect_secret_leaks,
    load_config,
    public_error,
    redact_secrets,
    validate_media_url,
)
from barkgate.gate import evaluate_packet
from barkgate.media import _wav_extra_chunks, extract_media_and_audio, ffmpeg_available, metadata_tags_present
from barkgate.pipeline import analyze_clip
from barkgate.seed import seed_corpus
from barkgate.serve import _make_handler, host_header_allowed, parse_byte_range

ROOT = Path(__file__).resolve().parents[1]
GPS = "+12.3456-098.7654/"


def _need(available: bool, what: str) -> None:
    """Skip locally when an optional tool is missing, but never in CI."""
    if not available:
        if os.environ.get("BARKGATE_REQUIRE_ALL_TESTS"):
            pytest.fail(f"{what} is required in CI")
        pytest.skip(f"{what} is not installed")


@pytest.fixture()
def corpus(tmp_path: Path) -> Path:
    seed_corpus(tmp_path / "data")
    return tmp_path / "data" / "clips"


# --- 1. clip metadata -----------------------------------------------------------


def _gps_clip(corpus: Path, out: Path, *codec: str) -> Path:
    subprocess.run(
        [
            "ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=d=2:s=160x120",
            "-i", str(corpus / "01-chihuahua-puppy-play.wav"), "-shortest", *codec,
            "-metadata", f"location={GPS}", "-metadata", "comment=PRIVATE-NOTE",
            "-metadata:s:v:0", "handler_name=Example Phone", str(out),
        ],
        check=True,
    )
    return out


def _capture_gemini(monkeypatch) -> dict:
    from barkgate import providers

    monkeypatch.setenv("BARKGATE_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-not-a-real-key")
    cues = {
        "ears": "relaxed", "eyes_brow": "soft_blinking", "mouth_muzzle": "relaxed_open", "posture": "play_bow",
        "tail": "loose_wag", "occluded_channels": [], "frame_sharpness": 0.8, "visible_face_ratio": 0.7,
    }
    sent: dict = {"media": []}

    def fake_post(req, **_kw):
        for part in json.loads(req.data)["contents"][0]["parts"]:
            if "inline_data" in part:
                sent["media"].append((part["inline_data"]["mime_type"], base64.b64decode(part["inline_data"]["data"])))
        return {"candidates": [{"content": {"parts": [{"text": json.dumps(cues)}]}}]}

    monkeypatch.setattr(providers, "_post_json", fake_post)
    return sent


def test_gemini_receives_a_stripped_copy_not_the_original(corpus, tmp_path, monkeypatch):
    _need(ffmpeg_available(), "ffmpeg")
    clip = _gps_clip(corpus, tmp_path / "gps.mov", "-c:v", "mpeg4", "-c:a", "aac")
    assert GPS.encode() in clip.read_bytes()  # the fixture really carries GPS
    assert {"location", "comment", "handler_name"} <= set(metadata_tags_present(clip))

    sent = _capture_gemini(monkeypatch)
    packet = analyze_clip(media_path=clip, safe_relpath="uploads/gps.mov", breed="Chihuahua", age_stage="puppy")

    [(mime, data)] = sent["media"]
    assert mime == "video/quicktime"  # still the video itself, not just frames
    for private in (GPS.encode(), b"PRIVATE-NOTE", b"Example Phone"):
        assert private not in data
    assert packet.media.exif_stripped is True and packet.media.exif_tags_present == []
    assert evaluate_packet(packet).passed


def test_gemini_gets_keyframes_when_stripping_fails(corpus, tmp_path, monkeypatch):
    _need(ffmpeg_available(), "ffmpeg")
    from barkgate import media

    clip = _gps_clip(corpus, tmp_path / "gps.mov", "-c:v", "mpeg4", "-c:a", "aac")
    monkeypatch.setattr(media, "strip_media_metadata", lambda *_a: None)
    sent = _capture_gemini(monkeypatch)
    analyze_clip(media_path=clip, safe_relpath="uploads/gps.mov")
    assert sent["media"] and {mime for mime, _ in sent["media"]} == {"image/jpeg"}
    assert all(GPS.encode() not in data for _, data in sent["media"])


@pytest.mark.parametrize("ext", ["mp4", "mkv"])
def test_other_containers_strip_clean(corpus, tmp_path, ext):
    _need(ffmpeg_available(), "ffmpeg")
    clip = _gps_clip(corpus, tmp_path / f"gps.{ext}", "-c:v", "mpeg4", "-c:a", "aac")
    manifest, _, _, _, upload = extract_media_and_audio(clip, "uploads/x", tmp_path / "w")
    assert upload is not None and metadata_tags_present(upload) == []
    assert manifest.exif_stripped is True


def test_b7_flag_is_measured_not_assumed(corpus, tmp_path, monkeypatch):
    # If a derived file still carries a tag, the packet must say so and B7 must refuse it.
    _need(ffmpeg_available(), "ffmpeg")
    from barkgate import media

    clip = _gps_clip(corpus, tmp_path / "gps.mov", "-c:v", "mpeg4", "-c:a", "aac")
    monkeypatch.setattr(media, "metadata_tags_present", lambda p: ["location"])
    packet = analyze_clip(media_path=clip, safe_relpath="uploads/gps.mov")
    assert packet.media.exif_tags_present == ["location"]
    assert "B7" in evaluate_packet(packet).failed_rules


def test_wav_metadata_chunks_are_dropped(corpus, tmp_path):
    src = corpus / "01-chihuahua-puppy-play.wav"
    tagged = tmp_path / "tagged.wav"
    note = b"PRIVATE-NOTE"
    tagged.write_bytes(src.read_bytes() + b"LIST" + len(note).to_bytes(4, "little") + note)
    assert _wav_extra_chunks(tagged) == ["LIST"]
    manifest, wav, *_ = extract_media_and_audio(tagged, "uploads/tagged.wav", tmp_path / "w")
    assert wav != tagged and note not in wav.read_bytes()
    assert manifest.exif_stripped is True
    with wave.open(str(wav)) as a, wave.open(str(src)) as b:
        assert a.readframes(a.getnframes()) == b.readframes(b.getnframes())


# --- 2. MCP server startup ----------------------------------------------------------


def test_mcp_server_starts_and_hides_local_paths(corpus, tmp_path):
    _need(importlib.util.find_spec("mcp") is not None, "the mcp extra")
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    (corpus / "broken.mp4").write_bytes(b"junk")
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "barkgate", "mcp"], cwd=str(tmp_path),
        env={**os.environ, "PYTHONPATH": str(ROOT / "src"), "BARKGATE_ALLOWED_MEDIA_ROOTS": "./data"},
    )

    async def talk():
        async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
            await s.initialize()
            tools = {t.name for t in (await s.list_tools()).tools}

            async def call(name, **kw):
                return json.loads((await s.call_tool(name, kw)).content[0].text)

            return (
                tools,
                await call("analyze_dog_video", media_path="data/clips/01-chihuahua-puppy-play.wav", breed="Chihuahua", age_stage="puppy"),
                await call("analyze_dog_video", media_path="../../etc/passwd"),
                await call("analyze_dog_video", media_path="data/clips/broken.mp4"),
                await call("verify_translation_packet", packet_path="../../etc/passwd"),
            )

    tools, good, escape, broken, verify = asyncio.run(asyncio.wait_for(talk(), 60))
    assert "analyze_dog_video" in tools and len(tools) == 5
    assert good["delivered"] is True
    assert escape["delivered"] is False and escape["rule"] == "B7"
    assert broken["delivered"] is False and str(tmp_path) not in json.dumps(broken)
    assert verify["passed"] is False and verify["failed_rules"] == ["B7"]


# --- 3, 7, 8. web UI -------------------------------------------------------------------


@pytest.fixture()
def ui(corpus, tmp_path):
    uploads = tmp_path / "uploads"
    cfg = load_config(env={"BARKGATE_ALLOWED_MEDIA_ROOTS": f"{tmp_path / 'data'}:{uploads}"}, base_dir=tmp_path)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _make_handler(tmp_path / "data", uploads, cfg))
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def request(method, path, body=None, **headers):
        conn = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=30)
        conn.request(method, path, body=body, headers={k.replace("_", "-"): v for k, v in headers.items()})
        resp = conn.getresponse()
        return resp.status, resp.read(), resp.headers

    request.origin = f"http://127.0.0.1:{srv.server_port}"
    request.uploads = uploads
    yield request
    srv.shutdown()
    srv.server_close()


def _upload(name: str, data: bytes) -> str:
    return json.dumps({"filename": name, "media_base64": base64.b64encode(data).decode()})


def test_web_ui_refuses_other_websites(ui, corpus):
    body = _upload("a.wav", (corpus / "01-chihuahua-puppy-play.wav").read_bytes())
    js = "application/json"
    assert ui("POST", "/api/analyze", body, Content_Type=js, Origin="https://evil.example")[0] == 403
    assert ui("POST", "/api/analyze", body, Content_Type=js, Origin="null")[0] == 403
    assert ui("POST", "/api/analyze", body, Content_Type=js, Host="evil.example")[0] == 403
    assert ui("POST", "/api/analyze", body, Content_Type="text/plain")[0] == 415
    assert ui("GET", "/api/config", Host="evil.example:8710")[0] == 403
    assert ui("GET", "/api/demo", Sec_Fetch_Site="cross-site")[0] == 403
    assert not ui.uploads.exists()  # nothing was written by any refused request

    # The UI's own requests, and command-line clients, still work.
    status, raw, _ = ui("POST", "/api/analyze", body, Content_Type=js, Origin=ui.origin, Sec_Fetch_Site="same-origin")
    assert status == 200 and json.loads(raw)["packet"]["primary_intent"]
    assert ui("GET", "/api/config")[0] == 200
    assert ui("GET", "/", Sec_Fetch_Site="cross-site")[0] == 200  # following a link to the UI is fine


def test_host_header_rules():
    assert host_header_allowed("localhost:8710", "127.0.0.1")
    assert host_header_allowed("[::1]:8710", "127.0.0.1")
    assert not host_header_allowed(None, "127.0.0.1")
    assert not host_header_allowed("192.168.1.5:8710", "127.0.0.1")
    assert host_header_allowed("192.168.1.5:8710", "0.0.0.0")
    assert not host_header_allowed("evil.example", "0.0.0.0")


def test_web_errors_do_not_leak_local_paths(ui, tmp_path):
    status, raw, _ = ui("POST", "/api/analyze", _upload("x.mp4", b"junk"), Content_Type="application/json")
    assert status == 400
    assert str(tmp_path) not in raw.decode() and "-show_entries" not in raw.decode()


def test_public_error_redaction():
    assert public_error(PathBoundaryError("bad: /srv/private/a.mp4")) == "bad: <path>"
    assert public_error(ValueError("see https://example.com/a/b.mp4")) == "see https://example.com/a/b.mp4"
    err = subprocess.CalledProcessError(1, ["ffmpeg", "/srv/private/a.mp4"])
    assert "private" not in public_error(err)
    assert "private" not in public_error(FileNotFoundError(2, "No such file", "/srv/private/a.mp4"))


def test_range_requests(ui, corpus):
    path = "/api/media/01-chihuahua-puppy-play.wav"
    data = (corpus / "01-chihuahua-puppy-play.wav").read_bytes()
    assert ui("GET", path, Range="bytes=0-9")[:2] == (206, data[:10])
    assert ui("GET", path, Range="bytes=-5")[:2] == (206, data[-5:])
    assert ui("GET", path, Range="bytes=99999999-")[0] == 416
    for malformed in ("bytes=abc-", "bytes=-", "bytes=5-2", "items=0-1"):
        assert ui("GET", path, Range=malformed)[:2] == (200, data)
    assert parse_byte_range("bytes=-0", 10) is None


# --- 4. secret patterns -------------------------------------------------------------------

# Built at runtime so no token-shaped literal is ever committed.
_TOKENS = {
    "github": "ghu_" + "a1" * 18,
    "github_pat": "github_pat_" + "a1" * 20,
    "aws": "AKIA" + "A1" * 8,
    "slack": "xoxb-" + "1a" * 10,
    "google": "AIza" + "B1" * 18,
    "jwt": "eyJ" + "a1" * 10 + ".eyJ" + "b1" * 10 + ".c1c1",
    "pem": "-" * 5 + "BEGIN RSA PRIVATE KEY-----\nc2VjcmV0\n-----END " + "RSA PRIVATE KEY-----",
}


@pytest.mark.parametrize("name", _TOKENS)
def test_b7_catches_and_redacts_common_tokens(name):
    text = json.dumps({"note": _TOKENS[name]})
    assert detect_secret_leaks(text, env={})
    clean = redact_secrets(text, env={})
    assert not detect_secret_leaks(clean, env={}) and "c2VjcmV0" not in clean


# --- 6. SSRF ----------------------------------------------------------------------------------


@pytest.mark.parametrize("host", ["100.100.100.200", "100.64.0.1", "[2002:7f00:1::]", "[::ffff:169.254.169.254]", "224.0.0.1"])
def test_non_public_addresses_are_refused(host):
    with pytest.raises(URLSecurityError):
        validate_media_url(f"http://{host}/dog.mp4", resolve_dns=False)


def test_public_addresses_pass_and_unresolvable_hosts_are_refused(monkeypatch):
    import socket

    validate_media_url("http://8.8.8.8/dog.mp4", resolve_dns=False)

    def no_dns(*_a, **_k):
        raise socket.gaierror("no such host")

    monkeypatch.setattr(socket, "getaddrinfo", no_dns)
    with pytest.raises(URLSecurityError, match="could not be resolved"):
        validate_media_url("https://example.com/dog.mp4")


# --- 5. push guard -------------------------------------------------------------------------------


@pytest.fixture()
def guarded_repo(tmp_path):
    _need(shutil.which("bash") is not None and shutil.which("git") is not None, "bash and git")
    repo = tmp_path / "bark-gate"
    repo.mkdir()
    # Isolate from the developer's git config and from GIT_* set by an outer hook.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", HOME=str(tmp_path))

    def git(*args):
        ident = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
        return subprocess.run(["git", *ident, *args], cwd=repo, env=env, check=True, capture_output=True, text=True).stdout.strip()

    def commit(name, text, message="change"):
        if text is None:
            git("rm", "-q", name)
        else:
            (repo / name).write_text(text)
            git("add", "-f", name)
        git("commit", "-qm", message)
        return git("rev-parse", "HEAD")

    def guard(*args, stdin=""):
        return subprocess.run(
            ["bash", str(ROOT / "scripts" / "prepush_guard.sh"), *args],
            cwd=repo, env=env, input=stdin, capture_output=True, text=True,
        )

    git("init", "-q")
    base = commit("README.md", "hello\nkey = AIzaFAKE" + "9" * 40 + "\n")
    return commit, guard, base


def test_guard_passes_clean_history_and_fake_keys(guarded_repo):
    _, guard, _ = guarded_repo
    res = guard("--all")
    assert res.returncode == 0, res.stderr


@pytest.mark.parametrize("name", _TOKENS)
def test_guard_catches_a_key_deleted_in_a_later_commit(guarded_repo, name):
    commit, guard, base = guarded_repo
    commit("a.txt", _TOKENS[name] + "\n")
    head = commit("a.txt", None)
    line = f"refs/heads/x {head} refs/heads/x {base}\n"
    for res in (guard("--all"), guard(), guard("origin", "url", stdin=line)):
        assert res.returncode == 1
        assert _TOKENS[name].splitlines()[0] not in res.stderr  # location only, never the key


def test_guard_catches_recordings_messages_and_env_files(guarded_repo):
    commit, guard, base = guarded_repo
    head = commit("Clip.MOV", "x")
    assert "Clip.MOV" in guard("--all").stderr
    commit("Clip.MOV", None)
    assert guard("--all").returncode == 1

    # Only commits being pushed count: the clip is already on the remote here.
    tip = commit("b.txt", "fine\n")
    assert guard("origin", "url", stdin=f"r {tip} r {tip}\n").returncode == 0
    assert guard("origin", "url", stdin=f"r {'0' * 40} r {head}\n").returncode == 0  # branch deletion

    tip2 = commit("c.txt", "fine\n", message="oops " + _TOKENS["aws"])
    assert "(message)" in guard("origin", "url", stdin=f"r {tip2} r {tip}\n").stderr
    tip3 = commit("notes.txt", "MY_API" + "_KEY=abcdefgh1234\n")
    assert ".env key assignment" in guard("origin", "url", stdin=f"r {tip3} r {tip2}\n").stderr
