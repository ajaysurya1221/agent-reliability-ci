"""A real check-change campaign with each command behind the model-server state probe.

The probe needs no ARCI change: each launch's stdout starts with the state line, the manifest
hashes it as launch output, and change-report verifies with or without it and never shows it.
"""

from __future__ import annotations

import json
import shlex
import socket
import sys
from pathlib import Path

import pytest

from arci.change_manifest import verify_manifest
from arci.cli import main

ROOT = Path(__file__).resolve().parents[3]
PROBE = ROOT / "examples/model_server_state/ollama_state.py"
SCRIPT = Path(__file__).with_name("fake_command.py").resolve()
Capture = pytest.CaptureFixture[str]


def unused_port() -> int:
    """A loopback port nothing listens on, so the probe's requests are refused."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def template(mode: str, port: int) -> str:
    return shlex.join(
        [
            sys.executable,
            str(PROBE),
            "--host",
            f"http://127.0.0.1:{port}",
            "--timeout",
            "1",
            "--",
            sys.executable,
            str(SCRIPT),
            mode,
            "50",
            "--junitxml={out}",
        ]
    )


@pytest.mark.parametrize(("mode", "code", "rounds"), [("pass", 0, 4), ("lose50", 1, 1)])
def test_state_line_heads_every_launch(
    tmp_path: Path, capsys: Capture, mode: str, code: int, rounds: int
) -> None:
    port = unused_port()
    root = tmp_path / "campaign"
    argv = [
        "check-change",
        "--baseline",
        template("pass", port),
        "--candidate",
        template(mode, port),
        "--out-dir",
        str(root),
        "--format",
        "csv",
        "--rule",
        "interval",
        "--max-rounds",
        "5",
        "--provenance",
    ]
    assert main(argv) == code
    capsys.readouterr()

    launches = sorted(root.glob("*/*.stdout"))
    expected = ["discovery/baseline.stdout"] + [
        f"round-{r:03d}/{arm}.stdout"
        for r in range(1, rounds + 1)
        for arm in ("baseline", "candidate")
    ]
    assert [path.relative_to(root).as_posix() for path in launches] == sorted(expected)
    for path in launches:
        first, second, *rest = path.read_text("utf-8").splitlines()
        state = json.loads(first)
        assert state["schema"] == "model-server-state/1"
        assert state["arm"] == path.stem
        number = 0 if path.parent.name == "discovery" else int(path.parent.name[len("round-") :])
        assert state["round"] == number
        assert state["host"] == f"http://127.0.0.1:{port}"
        assert state["version"] is None and state["models"] is None
        assert state["errors"][:2] == ["version: connection refused", "models: not tried"]
        # Then the command's own output: it ran in the probe's place with {out} filled in.
        cwd, out, *extra = json.loads(second)
        assert (cwd, extra, rest) == (str(Path.cwd()), [], [])
        assert Path(out) == path.with_suffix(".csv")

    manifest = json.loads((root / "manifest.json").read_text("utf-8"))
    kinds = {entry["path"]: entry["kind"] for entry in manifest["files"]}
    assert {name: kinds[name] for name in expected} == dict.fromkeys(expected, "launch-output")
    assert verify_manifest(root).verdict_line.startswith(
        f"VERDICT: {'PASS' if code == 0 else 'BLOCK'}"
    )

    for kept in (True, False):
        if not kept:
            for path in launches:
                path.unlink()
        markdown, report = tmp_path / f"review-{kept}.md", tmp_path / f"review-{kept}.json"
        assert (
            main(["change-report", str(root), "--markdown", str(markdown), "--json", str(report)])
            == code
        )
        assert main(["change-report", str(root)]) == code
        printed = capsys.readouterr().out
        assert json.loads(report.read_text("utf-8"))["exit_code"] == code
        for text in (printed, markdown.read_text("utf-8"), report.read_text("utf-8")):
            for word in ("model-server-state", "ollama", f":{port}", "connection refused"):
                assert word not in text
