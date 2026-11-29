"""Scripted /api/chat server. The test owns its ephemeral loopback port."""

import http.client
import io
import json
import os
import sys
import threading
import time
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from unittest.mock import Mock, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture(autouse=True)
def isolated_identity(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NOTE0_CAMPAIGN", "fixture")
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
    in_process = os.environ.get("NOTE0_IN_PROCESS") == "1"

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
            if not in_process:
                time.sleep(reply.delay)
            self.send_response(reply.status)
            self.send_header("Content-Length", str(len(reply.body) + int(reply.truncate)))
            self.end_headers()
            self.wfile.write(reply.body)

    if in_process:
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
        return

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as httpd:
        thread = threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        try:
            yield f"http://127.0.0.1:{httpd.server_port}", received
        finally:
            httpd.shutdown()
            thread.join()
