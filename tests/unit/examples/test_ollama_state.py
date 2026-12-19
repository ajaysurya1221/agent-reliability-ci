"""The model-server state probe: its one line, its allowlist and the exec of the command."""

from __future__ import annotations

import ast
import io
import json
import re
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import urllib.response
from collections.abc import Callable, Iterator, Sequence
from email.message import Message
from pathlib import Path

import pytest

from examples.model_server_state import ollama_state

EXAMPLE = Path(ollama_state.__file__).resolve().parent
README = EXAMPLE / "README.md"
Capture = pytest.CaptureFixture[str]
SECRETS = ("/Users/x", "/home/x", "secret", "pw@")
# The real subprocess.run and fetch, kept before a fixture replaces them for the probe.
RUN = subprocess.run
FETCH = ollama_state.fetch

PS_NONE = b"    1  10:00:00 /sbin/init\n  200       00:05 bash\n"
PS_SERVER = (
    b"    1  10:00:00 /sbin/init\n"
    b" 1234 2-01:02:03 /usr/local/bin/ollama serve\n"
    b" 2345       05:07 /usr/local/bin/ollama runner --model "
    b"/home/x/.ollama/models/blobs/sha256-abc --port 40000\n"
    b" 3456       10:00 vim /home/x/notes-on-ollama-serve.txt\n"
    b" 4567       00:01 sh -c ollama serve\n"
    b" 5678    01:00:00 [kworker/0:1]\n"
)
VERSION = b'{"version":"0.12.3"}'
PS_ANSWER = json.dumps(
    {
        "models": [
            {
                "name": "local-model:latest",
                "model": "local-model:latest",
                "size": 4000,
                "digest": "sha256:" + "a" * 64,
                "details": {"parent_model": "/Users/x/secret/model"},
                "path": "/home/x/.ollama/models/blobs/sha256-abc",
                "expires_at": "2026-12-12T10:05:00.000000+00:00",
                "size_vram": 3000,
                "context_length": 32768,
            }
        ]
    }
).encode()


class Executed(Exception):
    """Raised by the fake os.execvp so a test sees the command it was given."""

    def __init__(self, file: str, args: Sequence[str]) -> None:
        super().__init__(file)
        self.file = file
        self.args_ = list(args)


class Fakes:
    def __init__(self) -> None:
        self.answers: dict[str, bytes | BaseException] = {}
        self.urls: list[str] = []
        self.ps: bytes | BaseException | int = PS_NONE
        self.ps_calls: list[list[str]] = []
        self.exec_error: OSError | None = None
        self.signals: list[tuple[int, object]] = []
        self.events: list[str] = []

    def fetch(self, url: str, timeout: float) -> bytes:
        assert timeout > 0
        self.urls.append(url)
        refused = urllib.error.URLError(ConnectionRefusedError())
        answer = self.answers.get(url.rsplit("/api/", 1)[-1], refused)
        if isinstance(answer, BaseException):
            raise answer
        return answer

    def run(self, args: Sequence[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
        self.ps_calls.append(list(args))
        assert kwargs["timeout"] and kwargs["capture_output"] and kwargs["check"] is False
        if isinstance(self.ps, BaseException):
            raise self.ps
        if isinstance(self.ps, int):
            return subprocess.CompletedProcess(args, self.ps, b"", b"ps: bad option")
        return subprocess.CompletedProcess(args, 0, self.ps, b"")

    def execvp(self, file: str, args: Sequence[str]) -> None:
        self.events.append("exec")
        if self.exec_error is not None:
            raise self.exec_error
        raise Executed(file, args)

    def signal(self, number: int, handler: object) -> object:
        self.events.append(f"signal {number}")
        self.signals.append((number, handler))
        return signal.SIG_IGN


@pytest.fixture(autouse=True)
def no_sockets(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: object, **_kwargs: object) -> socket.socket:
        raise OSError("tests open no socket")

    monkeypatch.setattr(socket, "socket", refuse)


@pytest.fixture
def fakes(monkeypatch: pytest.MonkeyPatch) -> Iterator[Fakes]:
    fake = Fakes()
    for name in ("OLLAMA_HOST", "ARCI_CHANGE_ARM", "ARCI_CHANGE_ROUND"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(ollama_state, "fetch", fake.fetch)
    monkeypatch.setattr(subprocess, "run", fake.run)
    monkeypatch.setattr(ollama_state.os, "execvp", fake.execvp)
    monkeypatch.setattr(ollama_state.signal, "signal", fake.signal)
    # The probe skips its own process ID. Pin it to one no fake process table uses, so the test
    # cannot drop a fake process when the real test process happens to have the same ID.
    monkeypatch.setattr(ollama_state.os, "getpid", lambda: 999999)
    yield fake


def one_line(capsys: Capture) -> tuple[dict[str, object], str]:
    captured = capsys.readouterr()
    lines = captured.out.splitlines(keepends=True)
    assert len(lines) == 1 and lines[0].endswith("\n"), captured.out
    assert lines[0].isascii()
    record = json.loads(lines[0])
    assert isinstance(record, dict)
    assert list(record) == list(ollama_state.blank())
    assert record["schema"] == "model-server-state/1"
    return record, captured.out + captured.err


def errors(record: dict[str, object]) -> list[object]:
    value = record["errors"]
    assert isinstance(value, list)
    return value


def run_probe(argv: list[str]) -> list[str]:
    """main() up to the exec; the command it would have run."""
    with pytest.raises(Executed) as raised:
        ollama_state.main(argv)
    assert raised.value.file == raised.value.args_[0]
    return raised.value.args_


@pytest.mark.parametrize(
    ("text", "seconds"),
    [
        ("05:07", 307),
        ("01:02:03", 3723),
        ("2-01:02:03", 2 * 86400 + 3723),
        ("  12:34\n", 754),
        ("00:00", 0),
        ("", None),
        ("abc", None),
        ("1:2:3:4", None),
        ("2-05:07", None),
        ("-01:02:03", None),
        ("\u0663:\u0660\u0660", None),
    ],
)
def test_parse_etime(text: str, seconds: int | None) -> None:
    assert ollama_state.parse_etime(text) == seconds


@pytest.mark.parametrize(
    ("value", "host"),
    [
        ("", "http://127.0.0.1:11434"),
        ("127.0.0.1", "http://127.0.0.1:11434"),
        ("0.0.0.0:8080", "http://0.0.0.0:8080"),
        (":9000", "http://127.0.0.1:9000"),
        ("http://localhost", "http://localhost"),
        (
            "https://user:secret@Example.com:8443/ollama/?token=secret#part",
            "https://example.com:8443/ollama",
        ),
        ("user:pw@10.0.0.5", "http://10.0.0.5:11434"),
        ("[::1]:11434", "http://[::1]:11434"),
        ("ftp://example.com", None),
        ("http://example.com:99999", None),
        ("http://example.com:port", None),
    ],
)
def test_normalise_host(value: str, host: str | None) -> None:
    assert ollama_state.normalise_host(value) == host


def test_no_server_still_runs_the_command_word_for_word(fakes: Fakes, capsys: Capture) -> None:
    command = ["fake-agent", "--", "--host", "x", "--junitxml={out}", "a b"]
    assert run_probe(["--host", "http://127.0.0.1:9", "--", *command]) == command
    record, _ = one_line(capsys)
    assert record["host"] == "http://127.0.0.1:9"
    assert (record["version"], record["server"], record["models"], record["log"]) == (None,) * 4
    assert record["runners"] == []
    assert record["errors"] == [
        "version: connection refused",
        "models: not tried",
        "server: not found",
    ]
    # It did not ask twice a server that did not answer, and asked ps once.
    assert fakes.urls == ["http://127.0.0.1:9/api/version"]
    assert fakes.ps_calls == [list(ollama_state.PS_COMMAND)]


def test_without_a_command_it_prints_and_exits_0(fakes: Fakes, capsys: Capture) -> None:
    assert ollama_state.main([]) == 0
    record, _ = one_line(capsys)
    assert record["host"] == "http://127.0.0.1:11434"
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z", str(record["utc"]))
    assert fakes.events == []


def test_a_running_server_and_the_allowlist(fakes: Fakes, capsys: Capture) -> None:
    fakes.answers = {"version": VERSION, "ps": PS_ANSWER}
    fakes.ps = PS_SERVER
    run_probe(["--", "true"])
    record, output = one_line(capsys)
    assert record["version"] == "0.12.3"
    assert record["server"] == {"pid": 1234, "uptime_s": 2 * 86400 + 3723}
    # Only the process run as `ollama serve` is the server; the runner's model path is dropped.
    assert record["runners"] == [{"pid": 2345, "uptime_s": 307}]
    assert record["models"] == [
        {
            "name": "local-model:latest",
            "model": "local-model:latest",
            "digest": "sha256:" + "a" * 64,
            "size": 4000,
            "size_vram": 3000,
            "context_length": 32768,
            "expires_at": "2026-12-12T10:05:00.000000+00:00",
        }
    ]
    assert record["errors"] == []
    assert fakes.urls == ["http://127.0.0.1:11434/api/version", "http://127.0.0.1:11434/api/ps"]
    for secret in (*SECRETS, "details", "notes", "kworker", "--port"):
        assert secret not in output


def test_model_fields_are_type_checked_and_capped(fakes: Fakes, capsys: Capture) -> None:
    odd = {"name": "n" * 500, "model": 7, "size": True, "size_vram": -1, "context_length": 1.5}
    models = [odd, "not an object", *({"name": f"m{i}"} for i in range(70))]
    fakes.answers = {"version": VERSION, "ps": json.dumps({"models": models}).encode()}
    assert ollama_state.main([]) == 0
    record, _ = one_line(capsys)
    entries = record["models"]
    assert isinstance(entries, list) and len(entries) == 64
    first, second = entries[0], entries[1]
    assert first == {**dict.fromkeys(ollama_state.MODEL_FIELDS), "name": "n" * 200}
    assert second == dict.fromkeys(ollama_state.MODEL_FIELDS)
    assert record["errors"] == ["models: more than 64", "server: not found"]


@pytest.mark.parametrize(
    ("version", "models", "expected"),
    [
        (TimeoutError(), None, ["version: timeout", "models: not tried"]),
        (urllib.error.URLError(TimeoutError()), None, ["version: timeout", "models: not tried"]),
        (
            urllib.error.URLError(OSError("/Users/x/secret")),
            None,
            ["version: cannot connect", "models: not tried"],
        ),
        (
            ConnectionResetError("/Users/x/secret"),
            None,
            ["version: cannot connect", "models: not tried"],
        ),
        (b"<html>/Users/x/secret</html>", [], ["version: bad response"]),
        (b'{"version": 3}', [], ["version: bad response"]),
        (ValueError("response too large"), [], ["version: bad response"]),
    ],
)
def test_failed_requests_give_fixed_errors(
    fakes: Fakes,
    capsys: Capture,
    version: bytes | BaseException,
    models: list[object] | None,
    expected: list[str],
) -> None:
    fakes.answers = {"version": version, "ps": b'{"models": []}'}
    assert ollama_state.main([]) == 0
    record, output = one_line(capsys)
    assert record["version"] is None and record["models"] == models
    assert errors(record) == [*expected, "server: not found"]
    assert "secret" not in output


def test_fetch_reads_at_most_one_mebibyte(monkeypatch: pytest.MonkeyPatch) -> None:
    class Opener:
        def __init__(self, body: bytes) -> None:
            self.body = body
            self.calls: list[tuple[str, float]] = []

        def open(self, url: str, timeout: float) -> io.BytesIO:
            self.calls.append((url, timeout))
            return io.BytesIO(self.body)

    limit = ollama_state.MAX_BYTES
    opener = Opener(b"x" * limit)
    monkeypatch.setattr(ollama_state, "OPENER", opener)
    assert ollama_state.fetch("http://127.0.0.1:9/api/ps", 1.5) == b"x" * limit
    assert opener.calls == [("http://127.0.0.1:9/api/ps", 1.5)]
    monkeypatch.setattr(ollama_state, "OPENER", Opener(b"x" * (limit + 1)))
    with pytest.raises(ValueError, match="too large"):
        ollama_state.fetch("http://127.0.0.1:9/api/ps", 1.5)


def test_an_old_socket_timeout_is_a_timeout(
    fakes: Fakes, capsys: Capture, monkeypatch: pytest.MonkeyPatch
) -> None:
    class OldTimeout(OSError):
        """socket.timeout before Python 3.10: an OSError, not a TimeoutError."""

    monkeypatch.setattr(socket, "timeout", OldTimeout)
    fakes.answers = {"version": urllib.error.URLError(OldTimeout())}
    assert ollama_state.main([]) == 0
    record, _ = one_line(capsys)
    assert record["errors"] == ["version: timeout", "models: not tried", "server: not found"]


class Trickle(io.BytesIO):
    """An answer that does not end until released, like a server that sends a byte now and then."""

    def __init__(self, release: threading.Event) -> None:
        super().__init__()
        self.release = release

    def read(self, size: int | None = -1, /) -> bytes:
        while not self.release.wait(0.01):
            pass
        return b'{"version":"0.12.3"}'


def test_a_slow_answer_never_holds_the_command(
    fakes: Fakes, capsys: Capture, monkeypatch: pytest.MonkeyPatch
) -> None:
    release = threading.Event()

    class Opener:
        def open(self, url: str, timeout: float) -> io.BytesIO:
            return Trickle(release)

    monkeypatch.setattr(ollama_state, "fetch", FETCH)
    monkeypatch.setattr(ollama_state, "OPENER", Opener())
    start = time.monotonic()
    try:
        assert run_probe(["--timeout", "0.2", "--", "true"]) == ["true"]
        elapsed = time.monotonic() - start
    finally:
        release.set()
    # The whole request stops at --timeout, not each wait for a byte.
    assert 0.2 <= elapsed < 5
    record, _ = one_line(capsys)
    assert record["errors"] == ["version: timeout", "models: not tried", "server: not found"]


class Redirect(urllib.response.addinfourl):
    msg = "Found"


def test_a_redirect_is_reported_not_followed(
    monkeypatch: pytest.MonkeyPatch, capsys: Capture
) -> None:
    asked: list[str] = []

    def http_open(_handler: object, request: urllib.request.Request) -> Redirect:
        asked.append(request.full_url)
        headers = Message()
        headers["Location"] = "http://127.0.0.1:10/elsewhere"
        return Redirect(io.BytesIO(b""), headers, request.full_url, 302)

    for name in ("OLLAMA_HOST", "ARCI_CHANGE_ARM", "ARCI_CHANGE_ROUND"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(urllib.request.HTTPHandler, "http_open", http_open)
    monkeypatch.setattr(subprocess, "run", Fakes().run)
    assert ollama_state.main(["--host", "127.0.0.1:9"]) == 0
    record, _ = one_line(capsys)
    assert record["errors"] == ["version: HTTP 302", "models: HTTP 302", "server: not found"]
    # Each answer came from the recorded address; the other address was never asked.
    assert asked == ["http://127.0.0.1:9/api/version", "http://127.0.0.1:9/api/ps"]


def test_http_errors_are_named_by_status(fakes: Fakes, capsys: Capture) -> None:
    def status(code: int) -> urllib.error.HTTPError:
        return urllib.error.HTTPError("http://x/secret", code, "/Users/x/secret", Message(), None)

    fakes.answers = {"version": status(404), "ps": status(500)}
    assert ollama_state.main([]) == 0
    record, output = one_line(capsys)
    assert record["errors"] == ["version: HTTP 404", "models: HTTP 500", "server: not found"]
    assert "secret" not in output


def test_a_bad_ps_answer(fakes: Fakes, capsys: Capture) -> None:
    fakes.answers = {"version": VERSION, "ps": b'{"loaded": []}'}
    assert ollama_state.main([]) == 0
    record, _ = one_line(capsys)
    assert record["models"] is None and record["errors"] == [
        "models: bad response",
        "server: not found",
    ]


def test_the_real_request_skips_proxies_and_fails_without_a_socket(
    monkeypatch: pytest.MonkeyPatch, capsys: Capture
) -> None:
    addresses: list[tuple[str, int]] = []

    def connect(address: tuple[str, int], *_args: object, **_kwargs: object) -> socket.socket:
        addresses.append(address)
        raise OSError("tests open no socket")

    monkeypatch.setattr(socket, "create_connection", connect)
    for name in ("OLLAMA_HOST", "ARCI_CHANGE_ARM", "ARCI_CHANGE_ROUND", "no_proxy", "NO_PROXY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("http_proxy", "http://proxy.invalid:3128")
    monkeypatch.setattr(subprocess, "run", Fakes().run)
    assert ollama_state.main(["--host", "127.0.0.1:9", "--timeout", "0.5"]) == 0
    record, _ = one_line(capsys)
    assert record["errors"] == ["version: cannot connect", "models: not tried", "server: not found"]
    # The request went to the server itself, not to the proxy named in the environment.
    assert addresses == [("127.0.0.1", 9)]
    with pytest.raises(urllib.error.URLError):
        urllib.request.build_opener().open("http://127.0.0.1:9/api/version", timeout=0.5)
    assert addresses[1:] == [("proxy.invalid", 3128)]


@pytest.mark.parametrize(
    ("ps", "error"),
    [
        (FileNotFoundError("/usr/bin/ps"), "processes: ps failed"),
        (subprocess.TimeoutExpired("ps", 2), "processes: timeout"),
        (1, "processes: ps failed"),
    ],
)
def test_ps_failures(fakes: Fakes, capsys: Capture, ps: BaseException | int, error: str) -> None:
    fakes.ps = ps
    run_probe(["--", "true"])
    record, output = one_line(capsys)
    assert record["server"] is None and record["runners"] is None
    assert errors(record)[-1:] == [error]
    assert "bad option" not in output


def test_server_pid_and_several_servers(fakes: Fakes, capsys: Capture) -> None:
    fakes.ps = PS_SERVER
    assert ollama_state.main(["--server-pid", "3456"]) == 0
    record, _ = one_line(capsys)
    assert record["server"] == {"pid": 3456, "uptime_s": 600}
    assert ollama_state.main(["--server-pid", "999"]) == 0
    record, _ = one_line(capsys)
    assert record["server"] is None and "server: pid not running" in str(record["errors"])
    fakes.ps = PS_SERVER + b" 6789 00:02 /opt/ollama/bin/ollama serve\n"
    assert ollama_state.main([]) == 0
    record, _ = one_line(capsys)
    assert record["server"] is None and "server: several found" in str(record["errors"])


def test_log_counts_only(fakes: Fakes, capsys: Capture, tmp_path: Path) -> None:
    log = tmp_path / "secret-dir" / "server.log"
    log.parent.mkdir()
    log.write_bytes(
        b'time=1 level=INFO msg="Listening" models=/home/x/.ollama/models\n'
        b'[GIN] 2026/12/12 - 10:00:00 | 200 | 1.2s | 127.0.0.1 | POST "/api/chat"\n'
        b'[GIN] 2026/12/12 - 10:00:01 | 200 | 1.1s | 127.0.0.1 | POST "/v1/chat/completions"\n'
        b'[GIN] 2026/12/12 - 10:00:02 | 200 | 1ms | 127.0.0.1 | GET "/api/ps"\n'
        b'level=DEBUG msg="prefix cache HIT" path=/Users/x/secret tokens=900\n'
        b"\xff\xfe not text\n"
        b"last line without a newline"
    )
    assert ollama_state.main(["--log", str(log)]) == 0
    record, output = one_line(capsys)
    assert record["log"] == {"lines": 7, "chat_requests": 2, "cache_hit_lines": 1}
    for secret in (*SECRETS, str(tmp_path), "GIN", "prefix"):
        assert secret not in output


def test_log_that_cannot_be_read(fakes: Fakes, capsys: Capture, tmp_path: Path) -> None:
    assert ollama_state.main(["--log", str(tmp_path / "missing.log")]) == 0
    record, output = one_line(capsys)
    assert record["log"] is None and errors(record)[-1:] == ["log: cannot read"]
    assert ollama_state.main(["--log", str(tmp_path)]) == 0
    record, output = one_line(capsys)
    assert record["log"] is None and errors(record)[-1:] == ["log: not a file"]
    assert str(tmp_path) not in output


@pytest.mark.parametrize(
    ("arm", "number", "expected", "problems"),
    [
        ("candidate", "3", ("candidate", 3), []),
        ("baseline", "0", ("baseline", 0), []),
        (None, None, (None, None), []),
        ("/home/x/secret", "-1", (None, None), ["arm: unknown value", "round: bad value"]),
    ],
)
def test_arm_and_round_come_from_arci(
    fakes: Fakes,
    capsys: Capture,
    monkeypatch: pytest.MonkeyPatch,
    arm: str | None,
    number: str | None,
    expected: tuple[str | None, int | None],
    problems: list[str],
) -> None:
    if arm is not None and number is not None:
        monkeypatch.setenv("ARCI_CHANGE_ARM", arm)
        monkeypatch.setenv("ARCI_CHANGE_ROUND", number)
    assert ollama_state.main([]) == 0
    record, output = one_line(capsys)
    assert (record["arm"], record["round"]) == expected
    assert record["errors"] == [
        *problems,
        "version: connection refused",
        "models: not tried",
        "server: not found",
    ]
    assert "secret" not in output


def test_host_from_the_environment_loses_its_secrets(
    fakes: Fakes, capsys: Capture, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OLLAMA_HOST", "http://user:pw@10.0.0.5:8000/?token=secret")
    assert ollama_state.main([]) == 0
    record, output = one_line(capsys)
    assert record["host"] == "http://10.0.0.5:8000"
    assert fakes.urls == ["http://10.0.0.5:8000/api/version"]
    assert "pw" not in output and "secret" not in output
    # --host wins over OLLAMA_HOST; a bad address skips the requests.
    assert ollama_state.main(["--host", "ftp://user:pw@example.com"]) == 0
    record, output = one_line(capsys)
    assert record["host"] is None and errors(record)[:1] == ["host: bad value"]
    assert fakes.urls == ["http://10.0.0.5:8000/api/version"]
    assert "pw" not in output


@pytest.mark.parametrize(
    "argv",
    [
        ["--timeout", "0"],
        ["--timeout", "nan"],
        ["--timeout", "3601"],
        ["--server-pid", "0"],
        ["--server-pid", "x"],
        ["--bogus"],
        ["--"],
        ["--host", "x", "--"],
        ["true"],
    ],
)
def test_argument_errors_exit_2_with_empty_stdout(
    fakes: Fakes, capsys: Capture, argv: list[str]
) -> None:
    assert ollama_state.main(argv) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and "usage: ollama_state.py" in captured.err
    assert fakes.events == [] and fakes.urls == []


@pytest.mark.parametrize(
    ("error", "code"), [(FileNotFoundError(2, "x", "/home/x/cmd"), 127), (PermissionError(), 126)]
)
def test_a_command_that_cannot_start(
    fakes: Fakes, capsys: Capture, error: OSError, code: int
) -> None:
    fakes.exec_error = error
    assert ollama_state.main(["--", "/home/x/cmd"]) == code
    captured = capsys.readouterr()
    assert len(captured.out.splitlines()) == 1
    assert captured.err == f"ollama_state.py: cannot run the command ({type(error).__name__})\n"


def test_ignored_signals_are_restored_before_the_exec(fakes: Fakes) -> None:
    run_probe(["--", "true"])
    restored = [getattr(signal, name) for name in ("SIGPIPE", "SIGXFSZ") if hasattr(signal, name)]
    assert fakes.signals == [(number, signal.SIG_DFL) for number in restored]
    assert fakes.events[-1] == "exec"


def test_a_probe_failure_never_stops_the_command(
    fakes: Fakes, capsys: Capture, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(_timeout: float) -> None:
        raise RuntimeError("/home/x/secret")

    monkeypatch.setattr(ollama_state, "list_processes", broken)
    assert run_probe(["--", "true"]) == ["true"]
    record, output = one_line(capsys)
    assert record["errors"] == ["probe: failed"] and "secret" not in output


def test_a_stdout_that_cannot_be_written(fakes: Fakes, monkeypatch: pytest.MonkeyPatch) -> None:
    class Closed:
        def write(self, _text: str) -> int:
            raise OSError("closed")

        def flush(self) -> None:
            raise OSError("closed")

    monkeypatch.setattr(sys, "stdout", Closed())
    assert run_probe(["--", "true"]) == ["true"]


def test_readme_lists_every_field() -> None:
    readme = README.read_text("utf-8")
    log_fields = ("lines", "chat_requests", "cache_hit_lines")
    for field in (
        *ollama_state.blank(),
        *ollama_state.MODEL_FIELDS,
        "pid",
        "uptime_s",
        *log_fields,
    ):
        assert f"`{field}`" in readme, field
    for option in ("--host", "--server-pid", "--log", "--timeout"):
        assert f"`{option} " in readme, option
    assert " ".join(ollama_state.PS_COMMAND) in readme


def test_the_probe_parses_as_python_3_9() -> None:
    # macOS ships python3 3.9, and the README runs the probe with python3.
    ast.parse((EXAMPLE / "ollama_state.py").read_text("utf-8"), feature_version=(3, 9))


def readme_script() -> str:
    (script,) = re.findall(r"^```python\n(.*?)^```$", README.read_text("utf-8"), re.M | re.S)
    return script


def write_launch(path: Path, line: Callable[[], str], utc: str) -> None:
    arm = path.stem
    number = 0 if path.parent.name == "discovery" else int(path.parent.name.removeprefix("round-"))
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("ARCI_CHANGE_ARM", arm)
        patch.setenv("ARCI_CHANGE_ROUND", str(number))
        record = json.loads(line())
    # Fixed times: the script orders launches by time, and two may share a millisecond.
    record["utc"] = utc
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record) + "\nchild output\n")


def test_readme_script_tabulates_the_rounds(fakes: Fakes, capsys: Capture, tmp_path: Path) -> None:
    def line() -> str:
        assert ollama_state.main([]) == 0
        return capsys.readouterr().out

    campaign = tmp_path / "prompt-comparison"
    fakes.answers = {"version": VERSION, "ps": PS_ANSWER}
    fakes.ps = PS_SERVER
    write_launch(campaign / "discovery/baseline.stdout", line, "2026-12-12T10:00:00.000Z")
    write_launch(campaign / "round-001/candidate.stdout", line, "2026-12-12T10:01:00.000Z")
    # The runner was replaced after the candidate's line, so during the candidate's launch:
    # the baseline's line shows a new process ID, and that launch began on the new cache.
    fakes.ps = PS_SERVER.replace(b" 2345       05:07", b" 2399       00:03")
    write_launch(campaign / "round-001/baseline.stdout", line, "2026-12-12T10:02:00.000Z")
    fakes.answers = {}
    write_launch(campaign / "round-002/baseline.stdout", line, "2026-12-12T10:03:00.000Z")
    (campaign / "round-002/candidate.stdout").write_text("no probe line\n")
    script = tmp_path / "state_table.py"
    script.write_text(readme_script())
    done = RUN(
        [sys.executable, "-I", str(script), str(campaign)],
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    assert done.stderr == ""
    rows = [row.split("\t") for row in done.stdout.splitlines()]
    assert rows[0] == ["utc", "round", "arm", "server", "uptime_s", "runners", "models"]
    assert rows[1:] == [
        [
            "2026-12-12T10:01:00.000Z",
            "1",
            "candidate",
            "1234",
            "176523",
            "2345:307",
            "local-model:latest",
        ],
        [
            "2026-12-12T10:02:00.000Z",
            "1",
            "baseline",
            "1234",
            "176523",
            "2399:3",
            "local-model:latest",
        ],
        ["2026-12-12T10:03:00.000Z", "2", "baseline", "1234", "176523", "2399:3", "-"],
    ]
