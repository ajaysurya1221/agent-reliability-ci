"""Scripted HTTP exchanges over in-memory byte streams."""

import hashlib
import http.client
import io
import json
import sys
import time
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any
from unittest.mock import Mock, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def pin_stage(harness: Path, monkeypatch: pytest.MonkeyPatch, wheel: Path | None = None) -> None:
    from env_record import harness_hashes

    for name in ("README.md", "tasks.json"):
        if not (harness / name).exists():
            (harness / name).write_bytes((Path(__file__).resolve().parents[1] / name).read_bytes())
    expected: dict[str, object] = {"harness_sha256": harness_hashes(harness)}
    if wheel is not None:
        expected["rc_wheel_sha256"] = hashlib.sha256(wheel.read_bytes()).hexdigest()
    path = harness / "expected.json"
    path.write_text(json.dumps(expected))
    monkeypatch.setenv("LIVE2_EXPECTED_SHA256", hashlib.sha256(path.read_bytes()).hexdigest())


def register_fixture(
    root: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    kind: str,
    cap: int,
    tasks: str,
    options: list[str],
    wheel: Path | None = None,
) -> None:
    import campaign_config

    monkeypatch.setattr(campaign_config, "MODELS", ("fixture",))
    monkeypatch.setenv("LIVE2_ROOT", str(root))
    harness = root / "harness"
    harness.mkdir(exist_ok=True)
    row = dict(
        label="fixture",
        model="fixture",
        kind=kind,
        cap=cap,
        tasks=tasks,
        arci="rc" if wheel else "3.0.0",
        options=options,
    )
    (harness / "caps.json").write_text(json.dumps([row]))
    pin_stage(harness, monkeypatch, wheel)
    campaign = root / "campaigns" / "fixture" / "campaign"
    baseline = fixture_command("base", tasks)
    candidate = fixture_command(campaign_config.CANDIDATE_ARMS[kind], tasks)
    command = [
        "check-change",
        "--format",
        "jsonl",
        "--baseline",
        baseline,
        "--candidate",
        candidate,
        "--max-rounds",
        str(cap),
        "--timeout-seconds",
        "7200",
        "--out-dir",
        "/stage/campaigns/fixture/campaign",
        *options,
    ]
    (campaign.parent / "command.json").write_text(json.dumps(command))
    if wheel:
        path = campaign / "provenance.json"
        provenance = json.loads(path.read_bytes()) if path.exists() else {}
        provenance.update(
            format="jsonl",
            template_sha256={
                side: hashlib.sha256(cmd.encode()).hexdigest()
                for side, cmd in (("baseline", baseline), ("candidate", candidate))
            },
        )
        path.write_text(json.dumps(provenance))


def fixture_command(arm: str, tasks: str) -> str:
    return (
        f"/bin/python /stage/harness/live2_agent.py --model fixture --arm {arm} --tasks {tasks} "
        "--out '{out}' --receipts /stage/campaigns/fixture/receipts --campaign=fixture"
    )


@pytest.fixture(autouse=True)
def isolated_identity(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LIVE2_CAMPAIGN", "fixture")
    for name in ("ARCI_CHANGE_ROUND", "ARCI_CHANGE_ARM"):
        monkeypatch.delenv(name, raising=False)


@dataclass
class Reply:
    body: bytes
    status: int = 200
    delay: float = 0
    truncate: bool = False


def answer(text: str) -> Reply:
    return Reply(
        json.dumps(
            {"model": "fixture", "done": True, "message": {"role": "assistant", "content": text}}
        ).encode()
    )


def batch(*calls: tuple[str, dict[str, str]]) -> Reply:
    message = {
        "role": "assistant",
        "content": "",
        "tool_calls": [{"function": {"name": name, "arguments": args}} for name, args in calls],
    }
    return Reply(json.dumps({"model": "fixture", "done": True, "message": message}).encode())


@contextmanager
def server(
    replies: list[Reply], *, get_paths: tuple[str, ...] = ()
) -> Generator[tuple[str, list[bytes]], None, None]:
    received: list[bytes] = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            pass

        def do_POST(self) -> None:
            assert self.path == "/api/chat"
            self.reply()

        def do_GET(self) -> None:
            assert self.path == get_paths[len(received)]
            self.reply()

        def reply(self) -> None:
            data = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            reply = replies[len(received)]
            received.append(data)
            self.send_response(reply.status)
            self.send_header("Content-Length", str(len(reply.body) + int(reply.truncate)))
            self.end_headers()
            self.wfile.write(reply.body)

    # Same HTTP handler and stdlib client parser, with byte streams replacing TCP.
    def connect(connection: http.client.HTTPConnection) -> None:
        incoming = io.BytesIO()
        outgoing = io.BytesIO()

        def respond(_mode: str) -> io.BytesIO:
            delay = replies[len(received)].delay
            incoming.seek(0)
            peer = Mock()
            peer.makefile.return_value = incoming
            peer.sendall.side_effect = outgoing.write
            Handler(peer, ("127.0.0.1", 0), Mock())

            class ResponseStream(io.BytesIO):
                def readline(self, size: int | None = -1, /) -> bytes:
                    if self.tell() == 0:
                        time.sleep(delay)
                    return super().readline(-1 if size is None else size)

            return ResponseStream(outgoing.getvalue())

        client = Mock()
        client.makefile.side_effect = respond
        client.sendall.side_effect = incoming.write
        connection.sock = client

    with patch.object(http.client.HTTPConnection, "connect", connect):
        yield "http://127.0.0.1:1", received
