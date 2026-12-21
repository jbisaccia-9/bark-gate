"""Shared pytest setup: keep every test hermetic (offline, deterministic).

load_config() reads ./.env and copies its values into os.environ. Without this
fixture, a developer's real .env (API keys, BARKGATE_PROVIDER=gemini, ...) would
leak into the test run - making live network calls with real keys and changing
results. CI has no .env, so tests must behave as if none exists.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from barkgate import config as _config

_REPO_ROOT = Path(__file__).resolve().parents[1]

# Every env var bark-gate reads that can change behavior or trigger network egress.
_LIVE_VARS = (
    "BARKGATE_PROVIDER",
    "BARKGATE_TRANSLATOR",
    "GEMINI_API_KEY",
    "ANTHROPIC_API_KEY",
    "OPENAI_API_KEY",
    "DEEPL_API_KEY",
    "GOOGLE_TRANSLATE_API_KEY",
    "THEDOGAPI_KEY",
    "BARKGATE_GEMINI_MODEL",
    "BARKGATE_ANTHROPIC_MODEL",
    "BARKGATE_OPENAI_MODEL",
    "BARKGATE_ALLOWED_URL_HOSTS",
    "BARKGATE_VISION_CACHE_DIR",
    "BARKGATE_VISION_CACHE_TAG",
    "BARKGATE_VISION_CACHE_ONLY",
    "BARKGATE_PROVIDER_TIMEOUT_SEC",
)


@pytest.fixture(autouse=True)
def _hermetic_env(monkeypatch):
    # autouse=True runs this before every test automatically. monkeypatch undoes
    # every change afterwards, so nothing leaks between tests.
    for name in _LIVE_VARS:
        monkeypatch.delenv(name, raising=False)
    # Ignore the developer's real .env (repo root or current directory), but
    # still parse .env files a test writes itself under tmp_path.
    real_loader = _config.load_dotenv_file
    ignored = {(_REPO_ROOT / ".env").resolve(), (Path.cwd() / ".env").resolve()}

    def _loader(path):
        return {} if Path(path).resolve() in ignored else real_loader(path)

    monkeypatch.setattr(_config, "load_dotenv_file", _loader)
    yield
    # Defensive: drop anything a test exported into os.environ by other means.
    for name in _LIVE_VARS:
        os.environ.pop(name, None)
