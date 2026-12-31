"""The random-cases rule with pytest: ARCI's plugin runs the one test that was drawn."""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from arci.cli import main
from arci.importers import junit
from arci.pytest_plugin.arci_change_case import case_id

FOLDER = Path(__file__).parents[3] / "src" / "arci" / "pytest_plugin"

SUITE = '''
import os
import pathlib

import pytest


@pytest.mark.parametrize("value", ["plain", "a/b.py::c", "[x]", "é", "\\x07", "two words"])
def test_value(value):
    assert value in ("plain", "é") or os.environ["ARCI_CHANGE_ARM"] == "baseline"


class TestGroup:
    def test_inside(self):
        """An agent under test may run pytest itself, and that run must not look for ARCI."""
        import subprocess, sys

        for name in ("ARCI_CHANGE_CASE", "PYTEST_PLUGINS"):
            assert name not in os.environ
        inner = pathlib.Path(os.environ["INNER"])
        subprocess.run([sys.executable, "-m", "pytest", "-q", inner], check=True)

    @pytest.mark.skip
    def test_left_out(self):
        pass


def test_clean_up_fails(broken):
    assert os.environ["ARCI_CHANGE_ARM"] == "baseline"


@pytest.fixture
def broken():
    yield
    assert os.environ["ARCI_CHANGE_ARM"] == "baseline"
'''


@pytest.fixture
def suite(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A folder with two test files, and commands that run in it."""
    folder = tmp_path / "suite"
    (folder / "tests").mkdir(parents=True)
    (folder / "tests" / "test_one.py").write_text(SUITE, encoding="utf-8")
    (folder / "tests" / "test_two.py").write_text("def test_value():\n    pass\n")
    (folder / "pytest.ini").write_text("[pytest]\n")
    inner = tmp_path / "inner"
    inner.mkdir()
    (inner / "test_inner.py").write_text("def test_a():\n    pass\n\ndef test_b():\n    pass\n")
    (inner / "pytest.ini").write_text("[pytest]\n")
    monkeypatch.setenv("INNER", str(inner))
    for name in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS", "PYTEST_XDIST_WORKER"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(folder)
    return folder


PYTEST = f"{shlex.quote(sys.executable)} -B -m pytest -q -p no:cacheprovider --junitxml={{out}}"


def check(out: Path, command: str = PYTEST, *more: str) -> int:
    rule = ["--rule", "random-cases", "--margin", "1/4", "--out-dir", str(out)]
    return main(["check-change", *rule, "--baseline", command, "--candidate", command, *more])


def one(suite: Path, case: str | None, *more: str) -> tuple[subprocess.CompletedProcess[str], str]:
    out = suite / "one.xml"
    out.unlink(missing_ok=True)
    env = os.environ | {"PYTHONPATH": str(FOLDER), "PYTEST_PLUGINS": "arci_change_case"}
    env["ARCI_CHANGE_ARM"] = "baseline"
    if case is not None:
        env["ARCI_CHANGE_CASE"] = case
    command = [sys.executable, "-B", "-m", "pytest", "-p", "no:cacheprovider", f"--junitxml={out}"]
    run = subprocess.run([*command, *more], env=env, capture_output=True, text=True, check=False)
    return run, out.read_text(encoding="utf-8") if out.exists() else ""


def names(text: str) -> list[str]:
    found = junit.read(text, path="x", arm="baseline", position=1, tasks=None, seen=set())
    return [row.task_id for row in found.rows]


@pytest.mark.parametrize("more", [[], ["--junitprefix=my.prefix"]])
def test_every_name_in_the_junit_file_finds_its_test(suite: Path, more: list[str]) -> None:
    """Without the variable the plugin does nothing. With it, the same name comes back alone."""
    run, text = one(suite, None, *more)
    assert run.returncode == 0, run.stdout
    everything = names(text)
    assert len(everything) == 10
    # The names with the odd characters, the class and the second file need no run each.
    for name in everything[1:5] + everything[6:8] + everything[9:]:
        run, text = one(suite, name, *more)
        assert names(text) == [name], run.stdout
        assert "9 deselected" in run.stdout


@pytest.mark.parametrize(
    ("nodeid", "prefix", "name"),
    [
        ("tests/test_a.py::test_b", None, "tests.test_a::test_b"),
        ("tests/test_a.py::T::test_b[x::y/z.py]", None, "tests.test_a.T::test_b[x::y/z.py]"),
        ("test_a.py::test_b[\x07-\ufffe]", None, "test_a::test_b[#x07-#xFFFE]"),
        ("test_a.py::test_b", "p.q", "p.q.test_a::test_b"),
    ],
)
def test_the_name_is_worked_out_as_pytest_does(nodeid: str, prefix: str | None, name: str) -> None:
    assert case_id(nodeid, prefix) == name


def test_an_unknown_test_runs_nothing(suite: Path) -> None:
    run, text = one(suite, "tests.test_one::test_missing")
    assert run.returncode == 4
    assert "arci: 0 of the 10 tests that pytest collected are named" in run.stderr
    assert "<testcase" not in text


def test_a_campaign_with_pytest(suite: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The new version fails five of nine tests, one of them also in its clean-up."""
    out = suite.parent / "campaign"
    assert check(out, PYTEST, "--pairs-at-once", "4") == 1
    text = capsys.readouterr().out
    assert "Set-up check: no task ran" in text
    rows = [json.loads(line) for line in (out / "pairs.jsonl").read_text().splitlines()]
    assert not [row for row in rows if "pass" not in row["baseline"]["result"]]
    good = {"tests.test_one::test_value[plain]", "tests.test_one::test_value[\\xe9]"}
    good |= {"tests.test_one.TestGroup::test_inside", "tests.test_two::test_value"}
    for row in rows:
        assert row["candidate"]["result"] == ("pass" if row["task"] in good else "fail")
    assert main(["change-report", str(out)]) == 1


def test_a_command_that_drops_the_plugin_is_found_before_the_first_run(
    suite: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = suite.parent / "campaign"
    keep = " ".join(f'{name}="${name}"' for name in ("PATH", "INNER", "ARCI_CHANGE_ARM"))
    command = f"sh -c {shlex.quote(f'env -i {keep} {PYTEST}')}"
    assert check(out, command) == 3
    text = capsys.readouterr().out
    assert "VERDICT: ERROR (exit 3)" in text
    assert re.search(r"ran \d+ .*although ARCI asked for", text)
    assert "PYTHONPATH" in text
    assert not (out / "pairs").exists()
