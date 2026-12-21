"""Secure environment loading, secret redaction, and path-boundary enforcement.

Follows the -gate family standard:
- Configuration is by environment variable name only; offline scripted mode is default.
- Secrets are never serialized into packets, logs, or error strings.
- Media reads are normalized (URL-decoding, symlinks, '..') and jailed to authorized roots.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable
from urllib.parse import unquote

SECRET_ENV_VARS = (
    "GEMINI_API_KEY",
    "ANTHROPIC_API_KEY",
    "OPENAI_API_KEY",
    "DEEPL_API_KEY",
    "GOOGLE_TRANSLATE_API_KEY",
    "THEDOGAPI_KEY",
)

# High-signal patterns for leaked API tokens/keys across supported providers.
SECRET_PATTERNS = (
    re.compile(r"AIza[0-9A-Za-z\-_]{20,}"),
    re.compile(r"sk-ant-[0-9A-Za-z\-_]{16,}"),
    re.compile(r"sk-[0-9A-Za-z\-_]{20,}"),
    re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}:fx"),
    # Same families scripts/prepush_guard.sh blocks: GitHub, AWS, Slack, JWT, PEM.
    re.compile(r"gh[oprsu]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"(?:AKIA|ASIA)[A-Z0-9]{16}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]*(?:\.[A-Za-z0-9_-]*)?"),
    # The whole block when its END line is present, so redaction removes the key body too.
    re.compile(r"-{5}BEGIN [A-Z ]*PRIVATE KEY-{5}(?:[\s\S]*?-{5}END [A-Z ]*PRIVATE KEY-{5})?"),
    re.compile(r"(?i)(api[_-]?key|secret|bearer|token)[ \t]*[:=][ \t]*['\"]?[A-Za-z0-9_\-]{12,}"),
)

ABS_HOST_PATH_PATTERNS = (
    re.compile(r"(?:/Users/|/home/|/root/|/etc/|/var/folders/|C:\\Users\\)[^\s\"']+"),
)


class PathBoundaryError(PermissionError):
    """Raised when a requested media path escapes authorized roots."""


class ConfigSecurityError(RuntimeError):
    """Raised when runtime configuration violates security invariants."""


class URLSecurityError(PermissionError):
    """Raised when a remote video URL fails scheme, SSRF, or host allowlist checks."""


def _is_blocked_ip(ip_str: str) -> bool:
    import ipaddress

    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return True
    # 6to4 / Teredo addresses embed an IPv4 target the checks below can't see.
    if isinstance(ip, ipaddress.IPv6Address) and (ip.sixtofour or ip.teredo):
        return True
    return bool(
        # Allow public addresses only. is_private alone misses shared address
        # space (100.64.0.0/10), which includes a cloud metadata endpoint.
        not ip.is_global
        or ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_media_url(
    raw_url: str,
    allowed_hosts: Iterable[str] | None = None,
    *,
    resolve_dns: bool = True,
) -> tuple[str, str]:
    """Validate a YouTube or web video URL against scheme and SSRF rules.

    Returns (cleaned_url, normalized_hostname).
    Refuses non-http(s) schemes, embedded credentials, localhost/local domains,
    private/loopback/cloud-metadata IP ranges, and hosts outside allowed_hosts (if set).
    """
    import socket
    from urllib.parse import urlparse

    url = (raw_url or "").strip()
    if not url or len(url) > 2048 or any(ch in url for ch in ("\r", "\n", "\x00")):
        raise URLSecurityError("Empty, oversized, or control-character URL refused.")

    parsed = urlparse(url)
    if parsed.scheme.lower() not in ("http", "https"):
        raise URLSecurityError(f"Unsupported URL scheme {parsed.scheme!r}; only http/https allowed.")
    if parsed.username or parsed.password:
        raise URLSecurityError("URLs containing embedded credentials are refused.")

    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if not host:
        raise URLSecurityError("URL is missing a hostname.")

    if host in ("localhost", "ip6-localhost", "metadata.google.internal") or host.endswith(
        (".local", ".internal", ".localhost")
    ):
        raise URLSecurityError(f"Local or internal hostname refused: {host!r}")

    # Direct IP literal check
    try:
        if _is_blocked_ip(host):
            # Only raise if host actually parsed as an IP address
            import ipaddress

            ipaddress.ip_address(host)
            raise URLSecurityError(f"Private, loopback, or reserved IP refused: {host!r}")
    except ValueError:
        pass

    if allowed_hosts:
        allowed_norm = {h.strip().lower().lstrip(".") for h in allowed_hosts if h.strip()}
        if allowed_norm and not any(host == a or host.endswith("." + a) for a in allowed_norm):
            raise URLSecurityError(f"Host {host!r} is not in BARKGATE_ALLOWED_URL_HOSTS.")

    if resolve_dns:
        try:
            infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80))
        except (OSError, UnicodeError) as exc:
            # Fail closed: an address we could not check is not one we may fetch.
            raise URLSecurityError(f"Hostname {host!r} could not be resolved; refused.") from exc
        if not infos:
            raise URLSecurityError(f"Hostname {host!r} could not be resolved; refused.")
        for info in infos:
            ip_addr = info[4][0]
            if _is_blocked_ip(ip_addr):
                raise URLSecurityError(f"Hostname {host!r} resolved to blocked private/local IP {ip_addr}.")

    return url, host


@dataclass(frozen=True)
class AppConfig:
    provider: str
    translator: str
    gemini_model: str
    anthropic_model: str
    openai_model: str
    deepl_api_url: str
    allowed_media_roots: tuple[Path, ...]
    allowed_url_hosts: tuple[str, ...]
    host: str
    port: int
    max_upload_mb: int
    has_gemini_key: bool
    has_anthropic_key: bool
    has_openai_key: bool
    has_deepl_key: bool
    has_google_translate_key: bool
    has_thedogapi_key: bool

    def safe_summary(self) -> dict[str, object]:
        """Return a config summary guaranteed to contain zero secret values."""
        return {
            "provider": self.provider,
            "translator": self.translator,
            "gemini_model": self.gemini_model,
            "anthropic_model": self.anthropic_model,
            "openai_model": self.openai_model,
            "allowed_root_count": len(self.allowed_media_roots),
            "allowed_url_hosts": list(self.allowed_url_hosts),
            "host": self.host,
            "port": self.port,
            "max_upload_mb": self.max_upload_mb,
            "configured_keys": {
                "gemini": self.has_gemini_key,
                "anthropic": self.has_anthropic_key,
                "openai": self.has_openai_key,
                "deepl": self.has_deepl_key,
                "google_translate": self.has_google_translate_key,
                "thedogapi": self.has_thedogapi_key,
            },
        }


def parse_allowed_roots(raw: str | None, base_dir: Path | None = None) -> tuple[Path, ...]:
    """Parse colon-separated media roots and refuse wildcards or filesystem root."""
    base = (base_dir or Path.cwd()).resolve()
    raw_val = (raw if raw is not None else "./data:./uploads").strip()
    if not raw_val:
        raise ConfigSecurityError("BARKGATE_ALLOWED_MEDIA_ROOTS must specify at least one directory.")
    roots: list[Path] = []
    for entry in raw_val.split(":"):
        item = entry.strip()
        if not item:
            continue
        if "*" in item or "?" in item:
            raise ConfigSecurityError(f"Wildcard media root refused: {item!r}")
        p = Path(item)
        resolved = (p if p.is_absolute() else (base / p)).resolve()
        if resolved == resolved.anchor or str(resolved) == "/":
            raise ConfigSecurityError("Filesystem root '/' is refused as an authorized media root.")
        roots.append(resolved)
    if not roots:
        raise ConfigSecurityError("No valid authorized media roots parsed.")
    return tuple(roots)


def load_dotenv_file(dotenv_path: Path) -> dict[str, str]:
    """Parse a simple KEY=VALUE .env file without modifying global state."""
    parsed: dict[str, str] = {}
    if not dotenv_path.exists() or not dotenv_path.is_file():
        return parsed
    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        if key.startswith("export "):
            key = key[len("export ") :].strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        if key:
            parsed[key] = val
    return parsed


def load_config(env: dict[str, str] | None = None, base_dir: Path | None = None) -> AppConfig:
    """Load runtime config from environment variables (plus local .env fallback) without copying secrets."""
    if env is None:
        base = (base_dir or Path.cwd()).resolve()
        file_vals = load_dotenv_file(base / ".env")
        # Export file defaults into os.environ only if not already set in the shell,
        # so provider clients reading os.environ at call time work seamlessly.
        for k, v in file_vals.items():
            if v and k not in os.environ:
                os.environ[k] = v
        e: dict[str, str] = {**file_vals, **os.environ}
    else:
        e = env
    provider = e.get("BARKGATE_PROVIDER", "scripted").strip().lower() or "scripted"
    translator = e.get("BARKGATE_TRANSLATOR", "offline").strip().lower() or "offline"
    roots = parse_allowed_roots(e.get("BARKGATE_ALLOWED_MEDIA_ROOTS"), base_dir=base_dir)
    raw_url_hosts = e.get("BARKGATE_ALLOWED_URL_HOSTS", "").strip()
    url_hosts = tuple(h.strip().lower() for h in raw_url_hosts.split(",") if h.strip())
    return AppConfig(
        provider=provider,
        translator=translator,
        gemini_model=e.get("BARKGATE_GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash",
        anthropic_model=e.get("BARKGATE_ANTHROPIC_MODEL", "claude-sonnet-5-5").strip() or "claude-sonnet-5-5",
        openai_model=e.get("BARKGATE_OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini",
        deepl_api_url=e.get("DEEPL_API_URL", "https://api-free.deepl.com/v2/translate").strip(),
        allowed_media_roots=roots,
        allowed_url_hosts=url_hosts,
        host=e.get("BARKGATE_HOST", "127.0.0.1").strip() or "127.0.0.1",
        port=int(e.get("BARKGATE_PORT", "8710").strip() or "8710"),
        max_upload_mb=int(e.get("BARKGATE_MAX_UPLOAD_MB", "50").strip() or "50"),
        has_gemini_key=bool(e.get("GEMINI_API_KEY", "").strip()),
        has_anthropic_key=bool(e.get("ANTHROPIC_API_KEY", "").strip()),
        has_openai_key=bool(e.get("OPENAI_API_KEY", "").strip()),
        has_deepl_key=bool(e.get("DEEPL_API_KEY", "").strip()),
        has_google_translate_key=bool(e.get("GOOGLE_TRANSLATE_API_KEY", "").strip()),
        has_thedogapi_key=bool(e.get("THEDOGAPI_KEY", "").strip()),
    )


def resolve_authorized_media_path(raw_path: str, allowed_roots: Iterable[Path]) -> tuple[Path, str]:
    """Normalize (URL-decode, '..', symlinks) and verify a media path sits inside an allowed root.

    Returns (resolved_path, safe_relative_display_path).
    Refuses encoded traversal (%2e%2e), null bytes, symlink escapes, and absolute paths outside roots.
    """
    if not raw_path or "\x00" in raw_path:
        raise PathBoundaryError("Empty or null-byte media path refused.")

    # Decode iteratively (catches double-encoded %252e%252e escapes).
    decoded = raw_path
    for _ in range(3):
        nxt = unquote(decoded)
        if nxt == decoded:
            break
        decoded = nxt

    if "\x00" in decoded:
        raise PathBoundaryError("Encoded null-byte media path refused.")

    roots = [r.resolve() for r in allowed_roots]
    if not roots:
        raise PathBoundaryError("No authorized media roots configured.")

    candidate_raw = Path(decoded)
    # Try absolute path directly or relative to each authorized root (and cwd if matching a root).
    candidates: list[Path] = []
    if candidate_raw.is_absolute():
        candidates.append(candidate_raw)
    else:
        candidates.append(Path.cwd() / candidate_raw)
        for root in roots:
            candidates.append(root / candidate_raw)

    last_error = "Path escapes authorized media roots."
    for cand in candidates:
        try:
            resolved = cand.resolve(strict=False)
        except OSError as exc:
            last_error = f"Path resolution failed: {exc}"
            continue
        for root in roots:
            try:
                rel = resolved.relative_to(root)
            except ValueError:
                continue
            # Also reject if the raw un-normalized path tried to jump above root via symlinks.
            if resolved.exists():
                return resolved, f"{root.name}/{rel.as_posix()}"
            # Allow checking non-existent target only if no other candidate exists.
            last_error = f"Authorized path does not exist: {root.name}/{rel.as_posix()}"
            return resolved, f"{root.name}/{rel.as_posix()}"

    raise PathBoundaryError(f"Refused media path outside authorized roots: {last_error}")


def detect_secret_leaks(text: str, env: dict[str, str] | None = None) -> list[str]:
    """Scan serialized text for API secret patterns or live env secret values."""
    findings: list[str] = []
    for pat in SECRET_PATTERNS:
        if pat.search(text):
            findings.append(f"matched secret pattern {pat.pattern!r}")
    e = os.environ if env is None else env
    for var in SECRET_ENV_VARS:
        val = e.get(var, "").strip()
        if len(val) >= 8 and val in text:
            findings.append(f"leaked live env var {var}")
    return findings


def detect_host_path_leaks(text: str) -> list[str]:
    """Scan serialized text for raw local host filesystem paths."""
    findings: list[str] = []
    for pat in ABS_HOST_PATH_PATTERNS:
        for match in pat.findall(text):
            findings.append(f"raw host path leaked: {match[:40]}")
    return findings


def redact_secrets(text: str, env: dict[str, str] | None = None) -> str:
    """Redact any known secret value or key pattern before logging."""
    out = text
    e = os.environ if env is None else env
    for var in SECRET_ENV_VARS:
        val = e.get(var, "").strip()
        if len(val) >= 6:
            out = out.replace(val, f"<REDACTED:{var}>")
    for pat in SECRET_PATTERNS:
        out = pat.sub("<REDACTED:SECRET>", out)
    return out


# Any absolute POSIX or Windows path (but not the path part of a URL).
_ANY_ABS_PATH = re.compile(r"(?<![\w:/.])/(?:[^\s/'\"]+/)+[^\s'\"]*|\b[A-Za-z]:\\[^\s'\"]+")


def public_error(exc: BaseException) -> str:
    """Error text that is safe to return to a web or MCP client.

    bark-gate's own ValueError/RuntimeError/security messages explain what to
    fix, so they pass through with secrets and absolute paths removed. Anything
    else (subprocess, OS and library errors) can embed local paths or full
    command lines, so the client only learns the error type.
    """
    own_not_found = isinstance(exc, FileNotFoundError) and exc.errno is None
    own_security = isinstance(exc, (PathBoundaryError, URLSecurityError))
    if own_not_found or own_security or isinstance(exc, (ValueError, RuntimeError)):
        return _ANY_ABS_PATH.sub("<path>", redact_secrets(str(exc)))
    return f"Analysis failed ({type(exc).__name__}). See the bark-gate log for details."
