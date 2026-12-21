"""Tests for secure environment hygiene, path-boundary jailing, secret redaction, and MCP tools."""

from pathlib import Path

import pytest

from barkgate.config import (
    ConfigSecurityError,
    PathBoundaryError,
    SECRET_ENV_VARS,
    detect_secret_leaks,
    load_config,
    parse_allowed_roots,
    redact_secrets,
    resolve_authorized_media_path,
)
from barkgate.mcp_server import MCPToolkit
from barkgate.seed import seed_corpus


def test_env_example_contains_no_real_secrets():
    repo_root = Path(__file__).resolve().parents[1]
    env_example = (repo_root / ".env.example").read_text(encoding="utf-8")
    assert detect_secret_leaks(env_example) == []
    for var in SECRET_ENV_VARS:
        # Each secret var must appear as an empty assignment (`VAR=`), never populated.
        assert f"{var}=" in env_example
        for line in env_example.splitlines():
            if line.startswith(f"{var}="):
                assert line.split("=", 1)[1].strip() == "", f".env.example has non-empty secret for {var}"


def test_config_refuses_wildcard_and_root_media_paths(tmp_path: Path):
    with pytest.raises(ConfigSecurityError):
        parse_allowed_roots("/*", base_dir=tmp_path)
    with pytest.raises(ConfigSecurityError):
        parse_allowed_roots("/", base_dir=tmp_path)
    with pytest.raises(ConfigSecurityError):
        parse_allowed_roots("./data/*", base_dir=tmp_path)


def test_path_boundary_blocks_all_escape_vectors(tmp_path: Path):
    allowed = tmp_path / "allowed"
    secret_dir = tmp_path / "secret"
    allowed.mkdir()
    secret_dir.mkdir()
    ok_file = allowed / "clip.wav"
    ok_file.write_bytes(b"ok")
    secret_file = secret_dir / "private.wav"
    secret_file.write_bytes(b"secret")

    # Symlink inside allowed pointing outside must be refused!
    escape_link = allowed / "sneaky_link.wav"
    escape_link.symlink_to(secret_file)

    resolved, rel = resolve_authorized_media_path("clip.wav", [allowed])
    assert resolved == ok_file.resolve()
    assert rel == "allowed/clip.wav"

    for bad_path in (
        "../secret/private.wav",
        "%2e%2e/secret/private.wav",
        "%252e%252e/secret/private.wav",
        str(secret_file),
        "sneaky_link.wav",
        "clip.wav\x00.txt",
        "",
    ):
        with pytest.raises(PathBoundaryError):
            resolve_authorized_media_path(bad_path, [allowed])


def test_secret_redaction_and_safe_config_summary(tmp_path: Path):
    fake_env = {
        "GEMINI_API_KEY": "AIzaSyFAKEKEY99999999999999999999",
        "ANTHROPIC_API_KEY": "sk-ant-api03-FAKEANTHROPICKEY9999999",
        "BARKGATE_ALLOWED_MEDIA_ROOTS": str(tmp_path),
    }
    cfg = load_config(env=fake_env, base_dir=tmp_path)
    summary = str(cfg.safe_summary())
    assert "AIzaSyFAKEKEY" not in summary
    assert "sk-ant-api03" not in summary
    assert cfg.has_gemini_key is True
    assert cfg.has_anthropic_key is True

    redacted = redact_secrets(
        "Request failed with AIzaSyFAKEKEY99999999999999999999 and sk-ant-api03-FAKEANTHROPICKEY9999999",
        env=fake_env,
    )
    assert "AIzaSyFAKEKEY" not in redacted
    assert "sk-ant-api03" not in redacted
    assert "<REDACTED:GEMINI_API_KEY>" in redacted


def test_mcp_toolkit_enforces_path_jail_and_gate(tmp_path: Path):
    data_dir = tmp_path / "data"
    outside_dir = tmp_path / "outside"
    outside_dir.mkdir()
    seed_corpus(data_dir)
    (outside_dir / "escape.wav").write_bytes(b"RIFF")

    cfg = load_config(
        env={
            "BARKGATE_PROVIDER": "scripted",
            "BARKGATE_TRANSLATOR": "offline",
            "BARKGATE_ALLOWED_MEDIA_ROOTS": str(data_dir),
        },
        base_dir=tmp_path,
    )
    kit = MCPToolkit(config=cfg)

    # Breed lookup works for any breed/age/sex
    profile = kit.lookup_breed_baseline("French Bulldog", age_stage="puppy", sex="female")
    assert profile["size_class"] == "small"
    assert "tail" in profile["morphology_occluded_channels"]

    # Authorized clip passes gate and returns all 7 languages
    res = kit.analyze_dog_video("clips/01-chihuahua-puppy-play.wav")
    assert res["delivered"] is True
    assert res["verdict"]["passed"] is True
    assert len(res["packet"]["translations"]) == 7

    # Traversal outside authorized root is refused
    with pytest.raises(PathBoundaryError):
        kit.analyze_dog_video("../outside/escape.wav")


def test_dotenv_loader_parses_values_without_overwriting_shell(tmp_path: Path):
    from barkgate.config import load_dotenv_file

    dotenv = tmp_path / ".env"
    dotenv.write_text(
        '# comment\nBARKGATE_PROVIDER=gemini\nexport BARKGATE_TRANSLATOR="deepl"\nEMPTY_KEY=\n',
        encoding="utf-8",
    )
    parsed = load_dotenv_file(dotenv)
    assert parsed["BARKGATE_PROVIDER"] == "gemini"
    assert parsed["BARKGATE_TRANSLATOR"] == "deepl"
    assert parsed["EMPTY_KEY"] == ""


def test_web_ui_ships_playback_and_hud_overlay():
    repo_root = Path(__file__).resolve().parents[1]
    html = (repo_root / "src" / "barkgate" / "static" / "index.html").read_text(encoding="utf-8")
    for token in (
        'id="stageVideo"',
        'id="stageYoutube"',
        'id="hudCanvas"',
        'id="hudProgress"',
        'id="timelineBar"',
        'id="dropzone"',
        'id="mediaUrl"',
        'id="tabUrl"',
        'id="volumeSlider"',
        'id="unmuteBanner"',
        'id="subLangSelect"',
        "function playWithAudio",
        "function ytPost",
        "function isSameOriginMedia",
        "enablejsapi=1",
        "/api/analyze-url",
        "createMediaElementSource",
    ):
        assert token in html, f"missing expected playback/overlay element {token!r} in static/index.html"


def test_url_validator_blocks_ssrf_and_bad_schemes():
    from barkgate.config import URLSecurityError, validate_media_url

    # Valid public URLs pass
    url, host = validate_media_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ", resolve_dns=False)
    assert host == "www.youtube.com"
    assert url.startswith("https://")

    # Host allowlist enforces permitted domains
    _, h2 = validate_media_url(
        "https://youtu.be/dQw4w9WgXcQ", allowed_hosts=("youtube.com", "youtu.be"), resolve_dns=False
    )
    assert h2 == "youtu.be"
    with pytest.raises(URLSecurityError):
        validate_media_url(
            "https://example.com/dog.mp4", allowed_hosts=("youtube.com", "youtu.be"), resolve_dns=False
        )

    # All SSRF, local, cloud-metadata, credentialed, and non-HTTP(S) URLs must be refused
    for bad in (
        "file:///etc/passwd",
        "ftp://example.com/dog.mp4",
        "javascript:alert(1)",
        "http://127.0.0.1:8710/api/config",
        "http://localhost/dog.mp4",
        "http://169.254.169.254/latest/meta-data/",
        "http://metadata.google.internal/computeMetadata/v1/",
        "http://10.0.0.5/internal.mp4",
        "http://192.168.1.10/cam.mp4",
        "http://[::1]/dog.mp4",
        "https://user:pass@youtube.com/watch?v=dQw4w9WgXcQ",
        "https://dog.local/clip.mp4",
        "",
    ):
        with pytest.raises(URLSecurityError):
            validate_media_url(bad, resolve_dns=False)


def test_youtube_id_extraction_and_mcp_url_ssrf_refusal(tmp_path: Path):
    from barkgate.config import URLSecurityError
    from barkgate.media import extract_youtube_id

    assert extract_youtube_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert extract_youtube_id("https://youtu.be/dQw4w9WgXcQ?t=12") == "dQw4w9WgXcQ"
    assert extract_youtube_id("https://youtube.com/shorts/dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert extract_youtube_id("https://example.com/dog.mp4") is None

    cfg = load_config(env={"BARKGATE_ALLOWED_MEDIA_ROOTS": str(tmp_path)}, base_dir=tmp_path)
    kit = MCPToolkit(config=cfg)
    with pytest.raises(URLSecurityError):
        kit.analyze_dog_video_url("http://169.254.169.254/latest/meta-data/")




def _redirect_server(location: str):
    """Start a throwaway local HTTP server whose every response is a 302 to `location`."""
    import http.server
    import threading

    class _Redirect(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 - stdlib naming
            self.send_response(302)
            self.send_header("Location", location)
            self.end_headers()

        def log_message(self, *args):  # keep pytest output quiet
            pass

    srv = http.server.HTTPServer(("127.0.0.1", 0), _Redirect)  # port 0 = any free port
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def test_redirect_to_internal_address_is_blocked_before_request():
    # The local server stands in for a public host that 302s to cloud metadata.
    # Our handler must refuse the hop before urllib ever connects to it.
    import urllib.request

    import pytest

    from barkgate.config import URLSecurityError
    from barkgate.media import _ValidatingRedirectHandler

    srv = _redirect_server("http://169.254.169.254/latest/meta-data/")
    try:
        opener = urllib.request.build_opener(_ValidatingRedirectHandler((), False))
        with pytest.raises(URLSecurityError, match="169.254.169.254"):
            opener.open(f"http://127.0.0.1:{srv.server_port}/dog.mp4", timeout=5)
    finally:
        srv.shutdown()


def test_redirect_to_host_outside_allowlist_is_blocked():
    import urllib.request

    import pytest

    from barkgate.config import URLSecurityError
    from barkgate.media import _ValidatingRedirectHandler

    srv = _redirect_server("https://evil.example.net/dog.mp4")
    try:
        opener = urllib.request.build_opener(_ValidatingRedirectHandler(("wikimedia.org",), False))
        with pytest.raises(URLSecurityError, match="not in BARKGATE_ALLOWED_URL_HOSTS"):
            opener.open(f"http://127.0.0.1:{srv.server_port}/dog.mp4", timeout=5)
    finally:
        srv.shutdown()


def test_ytdlp_command_is_locked_down():
    from barkgate.media import build_ytdlp_command

    cmd = build_ytdlp_command("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "/tmp/out.%(ext)s", 50)
    assert "--ignore-config" in cmd
    assert cmd[cmd.index("--use-extractors") + 1] == "default,-generic"
    assert "--no-exec" in cmd and "--no-playlist" in cmd
    # URL is always the final argument, after "--", so it can never parse as a flag.
    assert cmd[-2:] == ["--", "https://www.youtube.com/watch?v=dQw4w9WgXcQ"]


def test_provider_post_retries_overload_then_succeeds(monkeypatch):
    # A 503 "high demand" from a live provider should be retried, not treated
    # as a hard failure that silently drops to offline mode.
    import io
    import urllib.error
    import urllib.request

    from barkgate import providers

    calls = {"n": 0}

    class _Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake_urlopen(req, timeout=None):
        calls["n"] += 1
        if calls["n"] == 1:
            raise urllib.error.HTTPError(req.full_url, 503, "Service Unavailable", {}, None)
        return _Resp(b'{"ok": true}')

    monkeypatch.setattr(providers.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(providers.time, "sleep", lambda s: None)  # don't actually wait
    req = urllib.request.Request("https://example.invalid/", data=b"{}", method="POST")
    assert providers._post_json(req) == {"ok": True}
    assert calls["n"] == 2


def test_provider_post_does_not_retry_auth_errors(monkeypatch):
    import urllib.error
    import urllib.request

    import pytest

    from barkgate import providers

    calls = {"n": 0}

    def fake_urlopen(req, timeout=None):
        calls["n"] += 1
        raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, None)

    monkeypatch.setattr(providers.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(providers.time, "sleep", lambda s: None)
    req = urllib.request.Request("https://example.invalid/", data=b"{}", method="POST")
    with pytest.raises(urllib.error.HTTPError):
        providers._post_json(req)
    assert calls["n"] == 1


def _capture_request(monkeypatch, fn, *args, reply):
    """Run a provider extractor with _post_json stubbed; return the JSON body it sent."""
    import json

    from barkgate import providers

    sent = {}

    def fake_post(req, **_kw):
        sent.update(json.loads(req.data.decode("utf-8")))
        sent["_headers"] = dict(req.header_items())
        return reply

    monkeypatch.setattr(providers, "_post_json", fake_post)
    return fn(*args), sent


def _fake_inputs(tmp_path):
    from barkgate.acoustics import analyze_wav
    from barkgate.dog_profile import resolve_dog_profile
    from barkgate.seed import seed_corpus

    seed_corpus(tmp_path / "data")
    wav = tmp_path / "data" / "clips" / "02-gsd-adult-territorial.wav"
    prof = resolve_dog_profile("German Shepherd")
    frame = tmp_path / "frame.jpg"
    frame.write_bytes(b"\xff\xd8\xff\xd9")  # minimal JPEG markers; never decoded here
    return [frame], analyze_wav(wav, prof), prof


_CUES = '{"ears":"forward_erect","eyes_brow":"hard_stare","mouth_muzzle":"relaxed_open","posture":"stiff_forward","tail":"high_stiff","occluded_channels":[],"frame_sharpness":0.8,"visible_face_ratio":0.7}'


def test_anthropic_request_uses_structured_output_and_skips_thinking_blocks(tmp_path, monkeypatch):
    from barkgate import providers

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-not-a-real-key")
    frames, ac, prof = _fake_inputs(tmp_path)
    reply = {"stop_reason": "end_turn", "content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": _CUES}]}
    out, sent = _capture_request(monkeypatch, providers._extract_anthropic, frames, ac, prof, "claude-sonnet-5-5", reply=reply)
    assert out["tail"] == "high_stiff"  # parsed from the text block, not the thinking block
    assert sent["max_tokens"] >= 4096
    assert sent["output_config"]["format"]["type"] == "json_schema"
    assert sent["output_config"]["effort"] == "low"


def test_anthropic_truncated_reply_is_an_error_not_a_guess(tmp_path, monkeypatch):
    import pytest

    from barkgate import providers

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-not-a-real-key")
    frames, ac, prof = _fake_inputs(tmp_path)
    reply = {"stop_reason": "max_tokens", "content": [{"type": "text", "text": '{"ears": "forw'}]}
    with pytest.raises(RuntimeError, match="max_tokens"):
        _capture_request(monkeypatch, providers._extract_anthropic, frames, ac, prof, "claude-sonnet-5-5", reply=reply)


def test_openai_request_shape_for_new_and_old_models(tmp_path, monkeypatch):
    from barkgate import providers

    monkeypatch.setenv("OPENAI_API_KEY", "test-not-a-real-key")
    frames, ac, prof = _fake_inputs(tmp_path)
    reply = {"choices": [{"finish_reason": "stop", "message": {"content": _CUES}}]}

    _, new = _capture_request(monkeypatch, providers._extract_openai, frames, ac, prof, "gpt-5.4-mini", reply=reply)
    assert "max_tokens" not in new and new["max_completion_tokens"] >= 4096
    assert new["response_format"]["json_schema"]["strict"] is True
    assert new["reasoning_effort"] == "low"

    _, old = _capture_request(monkeypatch, providers._extract_openai, frames, ac, prof, "gpt-4o-mini", reply=reply)
    assert "reasoning_effort" not in old  # non-reasoning models reject it


def test_openai_refusal_is_reported(tmp_path, monkeypatch):
    import pytest

    from barkgate import providers

    monkeypatch.setenv("OPENAI_API_KEY", "test-not-a-real-key")
    frames, ac, prof = _fake_inputs(tmp_path)
    reply = {"choices": [{"finish_reason": "stop", "message": {"content": None, "refusal": "can't help"}}]}
    with pytest.raises(RuntimeError, match="declined"):
        _capture_request(monkeypatch, providers._extract_openai, frames, ac, prof, "gpt-5.4-mini", reply=reply)


def test_claude_thinking_is_turned_off_where_the_model_allows_it(tmp_path, monkeypatch):
    # Thinking tokens are billed as output; a fixed-schema extraction doesn't need them.
    from barkgate import providers

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-not-a-real-key")
    frames, ac, prof = _fake_inputs(tmp_path)
    reply = {"stop_reason": "end_turn", "content": [{"type": "text", "text": _CUES}], "usage": {"input_tokens": 900, "output_tokens": 80}}
    out, sent = _capture_request(monkeypatch, providers._extract_anthropic, frames, ac, prof, "claude-sonnet-5-5", reply=reply)
    assert sent["thinking"] == {"type": "between_tools"}  # Sonnet 5.5 rejects "disabled"
    assert out["_usage"] == {"input_tokens": 900, "output_tokens": 80}
    _, sent = _capture_request(monkeypatch, providers._extract_anthropic, frames, ac, prof, "claude-haiku-5-5", reply=reply)
    assert sent["thinking"] == {"type": "disabled"}
    _, sent = _capture_request(monkeypatch, providers._extract_anthropic, frames, ac, prof, "claude-opus-5-5", reply=reply)
    assert "thinking" not in sent  # Opus 5.5 can't disable thinking; sending it would 400


def test_vision_cache_reuses_answers_and_misses_on_any_change(tmp_path, monkeypatch):
    # Re-scoring an unchanged clip must not pay for a second live call.
    from barkgate import providers
    from barkgate.config import load_config

    frames, ac, prof = _fake_inputs(tmp_path)
    media = tmp_path / "data" / "clips" / "02-gsd-adult-territorial.wav"
    monkeypatch.setenv("BARKGATE_PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-not-a-real-key")
    monkeypatch.setenv("BARKGATE_VISION_CACHE_DIR", str(tmp_path / "cache"))
    calls = []

    def fake_extract(*_a, **_k):
        calls.append(1)
        import json
        return dict(json.loads(_CUES), _usage={"input_tokens": 900, "output_tokens": 80})

    monkeypatch.setattr(providers, "_extract_anthropic", fake_extract)
    cfg = load_config()
    run = lambda: providers.extract_visual_cues(media_path=media, keyframes=frames, sidecar={}, acoustics=ac, profile=prof, config=cfg)

    vis1, meta1 = run()
    vis2, meta2 = run()
    assert len(calls) == 1
    assert (meta1["vision_cache"], meta2["vision_cache"]) == ("miss", "hit")
    assert meta1["usage"]["output_tokens"] == 80 and meta1["egress"] is True
    assert meta2["egress"] is False and meta2["used_provider"].startswith("anthropic")
    assert vis1.to_dict() == vis2.to_dict()

    monkeypatch.setenv("BARKGATE_VISION_CACHE_TAG", "r1")  # e.g. a second repeat
    run()
    assert len(calls) == 2

    monkeypatch.delenv("BARKGATE_VISION_CACHE_DIR")  # caching is opt-in
    run()
    run()
    assert len(calls) == 4


def test_cache_only_mode_never_makes_a_paid_call(tmp_path, monkeypatch):
    # Re-scoring old live runs must be free: a hit is reused, a miss falls back
    # offline instead of calling the provider.
    from barkgate import providers
    from barkgate.config import load_config

    frames, ac, prof = _fake_inputs(tmp_path)
    media = tmp_path / "data" / "clips" / "02-gsd-adult-territorial.wav"
    monkeypatch.setenv("BARKGATE_PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-not-a-real-key")
    monkeypatch.setenv("BARKGATE_VISION_CACHE_DIR", str(tmp_path / "cache"))
    calls = []

    def fake_extract(*_a, **_k):
        calls.append(1)
        import json
        return dict(json.loads(_CUES), _usage={"input_tokens": 900, "output_tokens": 80})

    monkeypatch.setattr(providers, "_extract_anthropic", fake_extract)
    cfg = load_config()
    run = lambda: providers.extract_visual_cues(media_path=media, keyframes=frames, sidecar={}, acoustics=ac, profile=prof, config=cfg)

    monkeypatch.setenv("BARKGATE_VISION_CACHE_ONLY", "1")
    _, miss = run()  # nothing cached yet
    assert calls == [] and miss["egress"] is False
    assert "cache-only" in miss["fallback_reason"] and miss["used_provider"] == "scripted"

    monkeypatch.delenv("BARKGATE_VISION_CACHE_ONLY")
    run()  # a normal run fills the cache (one paid call)
    monkeypatch.setenv("BARKGATE_VISION_CACHE_ONLY", "1")
    _, hit = run()
    assert len(calls) == 1 and hit["vision_cache"] == "hit" and hit["egress"] is False


def test_no_paid_vision_call_for_a_clip_b1_will_refuse(tmp_path, monkeypatch):
    # Silence / a single breath is refused on B1 whatever the video shows, so
    # paying a live provider to look at it is wasted money.
    from barkgate import providers
    from barkgate.config import load_config

    frames, ac, prof = _fake_inputs(tmp_path)
    media = tmp_path / "data" / "clips" / "02-gsd-adult-territorial.wav"
    monkeypatch.setenv("BARKGATE_PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-not-a-real-key")
    calls = []
    monkeypatch.setattr(providers, "_extract_anthropic", lambda *a, **k: calls.append(1) or {})
    cfg = load_config()

    for silent in ({"bark_count": 0, "f0_mean_hz": 0.0}, {"bark_count": 1, "hnr_db": -1.4}):
        quiet = type(ac).from_dict({**ac.to_dict(), **silent})
        _, meta = providers.extract_visual_cues(media_path=media, keyframes=frames, sidecar={}, acoustics=quiet, profile=prof, config=cfg)
        assert meta["used_provider"] == "scripted" and meta["egress"] is False
        assert "no paid vision call" in meta["fallback_reason"]
    assert calls == []
