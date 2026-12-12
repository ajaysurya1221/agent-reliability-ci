"""Print one JSON line about a local Ollama server, then run a command in this process.

Put it in front of each command that ``arci check-change`` launches::

    python3 ollama_state.py -- python -m pytest tests/agent --junitxml={out}

The line goes to stdout, so ARCI keeps it as the first line of the launch's ``.stdout`` file.
Then the command replaces this process, so its process ID, timeout and exit status are the
command's own. The probe only reads: it asks the server for its version and loaded models,
lists processes with ``ps`` and, with ``--log``, counts lines in the server's log. A step that
fails adds a short fixed text to ``errors`` and never stops the command.

The line holds only the fields listed in README.md. It records no command line, file path or
log text, and no environment variable other than the server address and ARCI's arm and round.
Standard library only.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import signal
import socket
import stat
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from collections.abc import Sequence
from contextlib import suppress
from datetime import datetime, timezone
from http.client import HTTPMessage
from typing import IO
from urllib.parse import urlsplit

SCHEMA = "model-server-state/1"
DEFAULT_HOST = "http://127.0.0.1:11434"
DEFAULT_PORT = 11434
DEFAULT_TIMEOUT = 2.0
MAX_TIMEOUT = 3600.0
MAX_BYTES = 1024 * 1024
MAX_MODELS = 64
MAX_TEXT = 200
MODEL_FIELDS = ("name", "model", "digest", "size", "size_vram", "context_length", "expires_at")
_SIZES = frozenset({"size", "size_vram", "context_length"})
PS_COMMAND = ("ps", "-A", "-ww", "-o", "pid=", "-o", "etime=", "-o", "args=")
_ETIME = re.compile(r"(?:(?:(\d+)-)?(\d+):)?(\d+):(\d+)", re.ASCII)
_DIGITS = re.compile(r"\d{1,9}", re.ASCII)
# CPython ignores these at start-up, and an ignored signal stays ignored across exec.
_RESTORED_SIGNALS = ("SIGPIPE", "SIGXFZ", "SIGXFSZ")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Report a redirect as ``HTTP 3xx`` instead of asking another address."""

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: HTTPMessage,
        newurl: str,
    ) -> urllib.request.Request | None:
        return None


# The server is asked directly, never through a proxy named in the environment, and only at
# the recorded address.
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())


def parse_etime(text: str) -> int | None:
    """Seconds from ``ps -o etime`` text: ``mm:ss``, ``hh:mm:ss`` or ``d-hh:mm:ss``."""
    match = _ETIME.fullmatch(text.strip())
    if match is None:
        return None
    days, hours, minutes, seconds = (int(part or 0) for part in match.groups())
    return ((days * 24 + hours) * 60 + minutes) * 60 + seconds


def normalise_host(value: str) -> str | None:
    """The server's scheme, name, port and path, without user name, password, query or fragment.

    None if the address is bad. As in Ollama's own client, an address without a scheme gets
    ``http://`` and port 11434, and an empty host means 127.0.0.1.
    """
    text = value.strip()
    if not text:
        return DEFAULT_HOST
    default_port: int | None = None
    if "://" not in text:
        text = "http://" + text
        default_port = DEFAULT_PORT
    try:
        parts = urlsplit(text)
        port = parts.port
    except ValueError:
        return None
    if parts.scheme not in ("http", "https"):
        return None
    host = parts.hostname or "127.0.0.1"
    if ":" in host:
        host = f"[{host}]"
    if port is None:
        port = default_port
    netloc = host if port is None else f"{host}:{port}"
    return f"{parts.scheme}://{netloc}{parts.path.rstrip('/')}"


def fetch(url: str, timeout: float) -> bytes:
    """GET one URL from the server, all within ``timeout`` seconds. The probe's only network call.

    A socket timeout bounds each wait only, so a server that sends a byte now and then could
    hold the launch. The request runs in a thread instead. If it is not done in time, it is
    left behind, and the exec or the exit ends it.
    """
    result: list[bytes | Exception] = []

    def get() -> None:
        try:
            with OPENER.open(url, timeout=timeout) as response:
                result.append(response.read(MAX_BYTES + 1))
        except Exception as exc:
            result.append(exc)

    worker = threading.Thread(target=get, name="fetch", daemon=True)
    worker.start()
    worker.join(timeout)
    if not result:
        raise TimeoutError
    body = result[0]
    if isinstance(body, Exception):
        raise body
    if len(body) > MAX_BYTES:
        raise ValueError("response too large")
    return body


def _failure(exc: BaseException) -> str:
    """A fixed text for a failed request. Never the exception's message."""
    if isinstance(exc, urllib.error.HTTPError):
        return f"HTTP {exc.code}"
    reason: object = exc.reason if isinstance(exc, urllib.error.URLError) else exc
    # Before Python 3.10, socket.timeout is not a TimeoutError.
    if isinstance(reason, (TimeoutError, socket.timeout)):
        return "timeout"
    if isinstance(reason, ConnectionRefusedError):
        return "connection refused"
    if isinstance(reason, OSError):
        return "cannot connect"
    return "bad response"


def _get(host: str, path: str, timeout: float) -> tuple[object, str | None]:
    try:
        return json.loads(fetch(host + path, timeout)), None
    except Exception as exc:
        return None, _failure(exc)


def _text(value: object) -> str | None:
    return value[:MAX_TEXT] if isinstance(value, str) else None


def _count(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value


def _field(item: dict[str, object], key: str) -> str | int | None:
    return _count(item.get(key)) if key in _SIZES else _text(item.get(key))


def _models(doc: object) -> tuple[list[dict[str, str | int | None]] | None, str | None]:
    """The allowlisted fields of each model in a ``GET /api/ps`` answer."""
    items: object = doc.get("models") if isinstance(doc, dict) else None
    if not isinstance(items, list):
        return None, "models: bad response"
    models: list[dict[str, str | int | None]] = []
    for item in items[:MAX_MODELS]:
        entry: dict[str, object] = item if isinstance(item, dict) else {}
        models.append({key: _field(entry, key) for key in MODEL_FIELDS})
    return models, f"models: more than {MAX_MODELS}" if len(items) > MAX_MODELS else None


def list_processes(timeout: float) -> tuple[list[tuple[int, int | None, str]] | None, str | None]:
    """``(pid, uptime_s, command line)`` of every process. Kept in memory, never recorded."""
    try:
        done = subprocess.run(
            PS_COMMAND,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return None, "processes: timeout"
    except (OSError, subprocess.SubprocessError):
        return None, "processes: ps failed"
    if done.returncode != 0:
        return None, "processes: ps failed"
    rows: list[tuple[int, int | None, str]] = []
    for line in done.stdout.decode("utf-8", "replace").splitlines():
        fields = line.split(None, 2)
        if len(fields) >= 2 and _DIGITS.fullmatch(fields[0]):
            rows.append((int(fields[0]), parse_etime(fields[1]), "".join(fields[2:])))
    return rows, None


def _is_server(command_line: str) -> bool:
    words = command_line.split()
    return len(words) >= 2 and os.path.basename(words[0]) == "ollama" and words[1] == "serve"


def _server(
    rows: list[tuple[int, int | None, str]], server_pid: int | None
) -> tuple[dict[str, int | None] | None, str | None]:
    if server_pid is not None:
        found = [row for row in rows if row[0] == server_pid]
        if not found:
            return None, "server: pid not running"
    else:
        found = [row for row in rows if row[0] != os.getpid() and _is_server(row[2])]
        if not found:
            return None, "server: not found"
        if len(found) > 1:
            return None, "server: several found"
    pid, uptime, _ = found[0]
    return {"pid": pid, "uptime_s": uptime}, None


def _runners(rows: list[tuple[int, int | None, str]]) -> list[dict[str, int | None]]:
    return [
        {"pid": pid, "uptime_s": uptime}
        for pid, uptime, command_line in sorted(rows)
        if pid != os.getpid() and "ollama runner" in command_line
    ]


def _count_log(path: str) -> tuple[dict[str, int] | None, str | None]:
    """Line counts of the server's log. No line of it is kept."""
    try:
        if not stat.S_ISREG(os.stat(path).st_mode):
            return None, "log: not a file"
        lines = chats = hits = 0
        with open(path, "rb") as stream:
            for raw in stream:
                line = raw.lower()
                lines += 1
                chats += b"/api/chat" in line or b"/v1/chat/completions" in line
                hits += b"cache" in line and b"hit" in line
    except OSError:
        return None, "log: cannot read"
    return {"lines": lines, "chat_requests": chats, "cache_hit_lines": hits}, None


def blank() -> dict[str, object]:
    """Every field of the line, empty. Each record has this shape."""
    return {
        "schema": SCHEMA,
        "utc": None,
        "arm": None,
        "round": None,
        "host": None,
        "version": None,
        "server": None,
        "runners": None,
        "models": None,
        "log": None,
        "errors": [],
    }


def snapshot(
    host: str | None = None,
    server_pid: int | None = None,
    log: str | None = None,
    timeout: float = DEFAULT_TIMEOUT,
) -> dict[str, object]:
    """The record for one launch. ``host`` None means ``OLLAMA_HOST`` or the default."""
    record = blank()
    errors: list[str] = []
    record["errors"] = errors
    now = datetime.now(timezone.utc)  # noqa: UP017 (datetime.UTC needs Python 3.11)
    record["utc"] = now.isoformat(timespec="milliseconds").replace("+00:00", "Z")

    arm = os.environ.get("ARCI_CHANGE_ARM")
    if arm in ("baseline", "candidate"):
        record["arm"] = arm
    elif arm is not None:
        errors.append("arm: unknown value")
    number = os.environ.get("ARCI_CHANGE_ROUND")
    if number is not None and _DIGITS.fullmatch(number):
        record["round"] = int(number)
    elif number is not None:
        errors.append("round: bad value")

    address = normalise_host(host if host is not None else os.environ.get("OLLAMA_HOST", ""))
    record["host"] = address
    if address is None:
        errors.append("host: bad value")
    else:
        doc, error = _get(address, "/api/version", timeout)
        version: object = doc.get("version") if isinstance(doc, dict) else None
        if error is None and not isinstance(version, str):
            error = "bad response"
        record["version"] = _text(version) if error is None else None
        if error is not None:
            errors.append(f"version: {error}")
        if error in ("timeout", "connection refused", "cannot connect"):
            # The server did not answer at all, so asking again would only add a wait.
            errors.append("models: not tried")
        else:
            doc, error = _get(address, "/api/ps", timeout)
            if error is None:
                record["models"], error = _models(doc)
                if error is not None:
                    errors.append(error)
            else:
                errors.append(f"models: {error}")

    rows, error = list_processes(timeout)
    if rows is None:
        errors.append(error or "processes: ps failed")
    else:
        record["server"], error = _server(rows, server_pid)
        if error is not None:
            errors.append(error)
        record["runners"] = _runners(rows)

    if log is not None:
        record["log"], error = _count_log(log)
        if error is not None:
            errors.append(error)
    return record


def _positive_int(text: str) -> int:
    if not _DIGITS.fullmatch(text) or int(text) == 0:
        raise argparse.ArgumentTypeError("must be a positive whole number")
    return int(text)


def _seconds(text: str) -> float:
    try:
        value = float(text)
    except ValueError:
        value = math.nan
    if not math.isfinite(value) or value <= 0 or value > MAX_TIMEOUT:
        raise argparse.ArgumentTypeError(
            f"must be a positive number of seconds, at most {MAX_TIMEOUT:g}"
        )
    return value


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ollama_state.py",
        usage="%(prog)s [--host URL] [--server-pid PID] [--log PATH] [--timeout S] "
        "[-- CMD [ARGS...]]",
        description="Print one JSON line about a local Ollama server, then run CMD.",
    )
    parser.add_argument("--host", metavar="URL", help="default: OLLAMA_HOST or " + DEFAULT_HOST)
    parser.add_argument("--server-pid", metavar="PID", type=_positive_int)
    parser.add_argument("--log", metavar="PATH", help="the server's log file, for line counts")
    parser.add_argument(
        "--timeout",
        metavar="S",
        type=_seconds,
        default=DEFAULT_TIMEOUT,
        help="seconds for each request and for ps (default: 2)",
    )
    return parser


def _restore_signals() -> None:
    for name in _RESTORED_SIGNALS:
        number = getattr(signal, name, None)
        if isinstance(number, int):
            signal.signal(number, signal.SIG_DFL)


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    # Everything after the first -- is the command, word for word.
    cut = args.index("--") if "--" in args else len(args)
    options, command = args[:cut], args[cut + 1 :]
    parser = _parser()
    try:
        parsed = parser.parse_args(options)
        if cut < len(args) and not command:
            parser.error("give a command after --")
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 2

    try:
        record = snapshot(parsed.host, parsed.server_pid, parsed.log, parsed.timeout)
    except Exception:
        record = blank()
        record["errors"] = ["probe: failed"]
    with suppress(Exception):
        sys.stdout.write(json.dumps(record, separators=(",", ":")) + "\n")
        sys.stdout.flush()
    if not command:
        return 0
    _restore_signals()
    try:
        os.execvp(command[0], command)
    except OSError as exc:
        # Like a shell: 127 when the command is not found, 126 when it cannot be run.
        with suppress(Exception):
            print(
                f"ollama_state.py: cannot run the command ({type(exc).__name__})", file=sys.stderr
            )
        return 127 if isinstance(exc, FileNotFoundError) else 126


if __name__ == "__main__":
    raise SystemExit(main())
