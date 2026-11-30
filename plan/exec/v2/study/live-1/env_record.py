"""Record the environment before a launch. All Ollama I/O passes through this module."""

import argparse
import base64
import hashlib
import http.client
import json
import platform
import re
import signal
import time
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from types import FrameType
from typing import TypedDict
from urllib.error import HTTPError
from urllib.parse import SplitResult, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

MODELS = ("gemma4:12b-mlx-ctx32k", "qwen3.5:9b-nvfp4-ctx32k", "qwen3.5:4b-mlx-ctx32k")
DEFAULT_HOST = "http://127.0.0.1:11434"


class Attempt(TypedDict):
    request_b64: str
    request_sha256: str
    response_b64: str
    status: int | None
    started: float
    ended: float
    note_lines: list[str]
    fault: str | None


def origin(url: str) -> SplitResult:
    host = urlsplit(url)
    if (
        host.scheme != "http"
        or host.hostname not in ("localhost", "127.0.0.1", "::1")
        or host.port == 0
        or host.username is not None
        or host.path not in ("", "/")
        or host.fragment
        or host.query
    ):
        raise ValueError("expected a loopback HTTP origin")
    return host


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(
        self, req: Request, fp: object, code: int, msg: str, headers: object, newurl: str
    ) -> None:
        return None


def fetch(host: SplitResult, path: str, body: bytes | None, timeout: float):
    request = Request(
        host.geturl().rstrip("/") + path, data=body, headers={"Content-Type": "application/json"}
    )
    try:
        return build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=timeout)
    except HTTPError as exc:
        return exc


def alarm(_signum: int, _frame: FrameType | None) -> None:
    raise TimeoutError("task deadline")


def post(host: SplitResult, body: bytes, deadline: float, attempt: Attempt) -> bytes:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("task deadline")
    raw = bytearray()
    previous = signal.signal(signal.SIGALRM, alarm)
    try:
        signal.setitimer(signal.ITIMER_REAL, remaining)
        with fetch(host, "/api/chat", body, remaining) as response:
            attempt["status"] = response.status
            while chunk := response.read1(65536):
                raw.extend(chunk)
            length = response.headers.get("Content-Length")
            if length is not None and len(raw) != int(length):
                raise http.client.IncompleteRead(b"", None)
    except http.client.IncompleteRead as exc:
        raw.extend(exc.partial)
        raise
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)
        attempt["response_b64"] = base64.b64encode(raw).decode()
    return bytes(raw)


def harness_hashes(root: Path) -> dict[str, str]:
    files = sorted(
        (
            *root.glob("*.py"),
            *root.glob("*.sh"),
            *root.glob("caps.json"),
            root / "tasks.json",
            root / "README.md",
            *(root / "tests").glob("*.py"),
        )
    )
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--host", default=DEFAULT_HOST)
    args = parser.parse_args(argv)
    host = origin(args.host)

    def metadata(path: str):
        with fetch(host, path, None, 10) as response:
            if response.status != 200:
                raise ValueError(f"{path} returned HTTP {response.status}")
            return json.load(response)

    version = metadata("/api/version")["version"]
    models = metadata("/api/tags")["models"]
    digests: dict[str, str] = {}
    for tag in MODELS:
        (digest,) = [row["digest"] for row in models if row["name"] == tag]
        if not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError(f"invalid digest for {tag}")
        digests[tag] = digest
    if not isinstance(version, str) or not version.strip():
        raise ValueError("missing server version")
    root = Path(__file__).resolve().parent
    record = dict(
        utc=datetime.now(UTC).isoformat(),
        interpreter=platform.python_version(),
        server_version=version,
        models=digests,
        harness_sha256=harness_hashes(root),
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x") as stream:
        stream.write(json.dumps(record, indent=2) + "\n")
    # Preflight: the environment must equal the registered one, or nothing is launched.
    expected = json.loads((root / "expected.json").read_bytes())
    drift: list[str] = []
    if platform.python_version() != expected["interpreter"]:
        drift.append(f"interpreter {platform.python_version()} != {expected['interpreter']}")
    if version != expected["server_version"]:
        drift.append(f"server version {version} != {expected['server_version']}")
    for tag, digest in expected["models"].items():
        if digests.get(tag) != digest:
            drift.append(f"model digest of {tag} differs")
    harness = record["harness_sha256"]
    assert isinstance(harness, dict)
    for name, digest in expected["harness_sha256"].items():
        if name == "caps.json" and name not in harness:
            continue
        if harness.get(name) != digest:
            drift.append(f"harness file {name} differs")
    if drift:
        print("environment differs from the registration: " + "; ".join(drift))
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
