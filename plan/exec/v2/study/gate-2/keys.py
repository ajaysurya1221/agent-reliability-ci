"""Load provider keys from a file outside the repository and build a small, clean environment.

The file holds lines `name=value`. No value is ever printed, logged or written by this module.
A child process gets the key of one provider and, from this process's environment, only the
names listed in `_KEEP` (paths, locale, temporary folders, proxy and certificate settings).
"""

from __future__ import annotations

import os
import re
from pathlib import Path

_NAMES = {
    "anthropic": ("anthropic_api_key", "ANTHROPIC_API_KEY"),
    "openai": ("openai_api_key", "OPENAI_API_KEY"),
}
_KEEP = frozenset(
    {
        "PATH",
        "HOME",
        "LANG",
        "TZ",
        "TERM",
        "TMPDIR",
        "TMP",
        "TEMP",
        "PYTHONUNBUFFERED",
        "HTTPS_PROXY",
        "https_proxy",
        "HTTP_PROXY",
        "http_proxy",
        "NO_PROXY",
        "no_proxy",
        "SSL_CERT_FILE",
        "REQUESTS_CA_BUNDLE",
        "CURL_CA_BUNDLE",
    }
)
_VALUE = re.compile(r"[A-Za-z0-9_.\-]+")


def _read(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        out[name.strip().lower()] = value.strip().strip("'\"")
    return out


def child_env(provider: str, keys_file: str | None = None) -> dict[str, str]:
    """Return one provider's child environment: the kept names and that provider's key."""
    path = Path(keys_file or os.environ["GATE2_KEYS_FILE"])
    file_name, env_name = _NAMES[provider]
    value = _read(path).get(file_name)
    if not value:
        raise SystemExit(f"keys file has no entry for {provider}")
    if not _VALUE.fullmatch(value):
        raise SystemExit(
            f"keys file entry for {provider} holds a space, a comment or a character no key has"
        )
    env = {k: v for k, v in os.environ.items() if k in _KEEP or k.startswith("LC_")}
    env[env_name] = value
    return env


def secrets(keys_file: str | None = None) -> list[str]:
    """Every value in the keys file, for the scan of the data folder before each push."""
    path = Path(keys_file or os.environ["GATE2_KEYS_FILE"])
    return [v for v in _read(path).values() if len(v) >= 12]
