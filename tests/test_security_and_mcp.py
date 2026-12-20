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


