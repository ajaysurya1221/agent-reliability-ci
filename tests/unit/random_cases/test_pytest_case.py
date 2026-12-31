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


def test_a_rare_letter_is_written_as_this_pytest_writes_it(suite: Path) -> None:
    """pytest 8.4 escapes a letter like this one in the JUnit file, and pytest 9.1 does not."""
    test = "def test_\U00020bb7():\n    pass\n\n\ndef test_b():\n    pass\n"
    (suite / "tests" / "test_one.py").write_text(test, encoding="utf-8")
    first = names(one(suite, None)[1])[0]
    assert first in ("tests.test_one::test_\U00020bb7", "tests.test_one::test_#x20BB7")
    run, text = one(suite, first)
    assert names(text) == [first], run.stdout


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


def write(suite: Path, name: str, text: str) -> None:
    for path in (suite / "tests").iterdir():
        path.unlink()
    (suite / "tests" / name).write_text(text)


def refused(suite: Path, capsys: pytest.CaptureFixture[str], new: str, old: str = PYTEST) -> str:
    """What ARCI says about two commands that it refuses before the first pair."""
    out = suite.parent / "campaign"
    rule = ["--rule", "random-cases", "--margin", "1/4", "--out-dir", str(out)]
    assert main(["check-change", *rule, "--baseline", old, "--candidate", new]) == 3
    text = capsys.readouterr().out
    assert "VERDICT: ERROR (exit 3)" in text
    assert not (out / "pairs").exists()
    return text


def shell(command: str) -> str:
    return f"sh -c {shlex.quote(command)}"


def test_a_first_run_that_stops_early_is_refused(
    suite: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Otherwise the campaign would compare five of eight tests, and nobody would see it."""
    tests = "import pytest\n\n@pytest.mark.parametrize('n', range(8))\ndef test_a(n):\n"
    write(suite, "test_a.py", tests + "    assert n != 4\n")
    (suite / "pytest.ini").write_text("[pytest]\naddopts = -x\n")
    text = refused(suite, capsys, PYTEST)
    assert "the first run has no result for 3 of the 8 tests that pytest found: " in text
    assert "tests.test_a::test_a[5], tests.test_a::test_a[6], tests.test_a::test_a[7]." in text
    assert "--maxfail=0" in text


def test_tests_that_are_left_out_on_purpose_are_no_fault(
    suite: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    tests = "import pytest\n\n@pytest.mark.parametrize('n', range(20))\ndef test_a(n):\n"
    tests += "    if n == 3:\n        pytest.skip()\n    if n == 4:\n        pytest.xfail()\n\n"
    write(suite, "test_many.py", tests + "def test_other():\n    pass\n")
    assert check(suite.parent / "campaign", f"{PYTEST} -k test_a", "--plan-only") == 0
    text = capsys.readouterr().out
    assert "18 tasks; at most" in text
    assert "Left out: 2 of 20 tasks had no pass and no fail in the first run" in text
    assert "test_other" not in text


@pytest.mark.parametrize("fault", ["conftest", "command"])
def test_a_version_in_which_pytest_does_not_start_is_found_first(
    fault: str, suite: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (suite / "conftest.py").write_text(
        "import os\nif os.environ['ARCI_CHANGE_ARM'] == 'candidate':\n    import no_such_module\n"
        if fault == "conftest"
        else ""
    )
    new = PYTEST if fault == "conftest" else PYTEST.replace("-m pytest", "-m pytst")
    text = refused(suite, capsys, new)
    assert "the command of the new version wrote no result file in the set-up check" in text
    assert "check/candidate.stderr" in text


def test_a_test_that_one_version_does_not_have_is_found_first(
    suite: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    text = refused(suite, capsys, f"{PYTEST} -k 'not test_clean_up_fails'")
    assert "1 of 9 tasks of the first run cannot be run alone with the new version" in text
    assert "tests.test_one::test_clean_up_fails" in text


def test_a_test_file_that_one_version_cannot_load_leads_to_the_reason(
    suite: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(
        suite,
        "test_one.py",
        "import os\n\nPROMPT = os.environ['AGENT_PROMPT']\n\ndef test_a():\n    pass\n",
    )
    text = refused(suite, capsys, PYTEST, f"env AGENT_PROMPT=old.txt {PYTEST}")
    assert "cannot be run alone with the new version" in text
    assert "If pytest could not load a test file, check/candidate.stdout has the reason" in text
    said = (suite.parent / "campaign" / "check" / "candidate.stdout").read_text()
    assert "KeyError: 'AGENT_PROMPT'" in said


@pytest.mark.parametrize("end", ["", " 2>&1 | tee log.txt"])
def test_a_command_that_sets_its_own_path_hears_how_to_do_it(
    end: str, suite: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    text = refused(suite, capsys, PYTEST, shell(f"PYTHONPATH=src {PYTEST}{end}"))
    assert "pytest did not find ARCI's plugin" in text
    assert "$PYTHONPATH" in text


def test_a_test_that_fails_twice_is_named(suite: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write(
        suite,
        "test_a.py",
        "import pytest\n\n@pytest.fixture\ndef broken():\n    yield\n    assert False\n\n"
        "def test_a(broken):\n    assert False\n\ndef test_b():\n    pass\n",
    )
    text = refused(suite, capsys, PYTEST)
    assert "duplicate outcome" in text
    assert "pytest writes a test twice if it fails and its clean-up fails too." in text


def test_a_container_without_the_plugin_has_no_list(
    suite: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The own conftest.py of the guide picks the test. Then ARCI says what it cannot check."""
    (suite / "conftest.py").write_text(
        "import os\n\nimport pytest\n\n\n"
        "def pytest_collection_modifyitems(items):\n"
        "    wanted = os.environ.get('ARCI_CHANGE_CASE')\n    if wanted is None:\n        return\n"
        "    name = wanted.replace('::', '.').replace('.', '/', 1).replace('.', '.py::', 1)\n"
        "    items[:] = [item for item in items if item.nodeid == name]\n"
        "    if not items:\n        raise pytest.UsageError('no such test')\n"
    )
    write(suite, "test_a.py", "def test_a():\n    pass\n\ndef test_b():\n    pass\n")
    command = shell(f"unset PYTEST_PLUGINS PYTHONPATH; {PYTEST}")
    assert check(suite.parent / "campaign", command, "--plan-only") == 0
    text = capsys.readouterr().out
    assert "ARCI has no list of the tests from both commands." in text
    assert "with -x or --maxfail, the first run can stop early" in text
    assert "plan: 2 tasks" in text


def test_a_copied_result_file_is_found(suite: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write(suite, "test_a.py", "def test_a():\n    pass\n\ndef test_b():\n    pass\n")
    late = 'if [ "$ARCI_CHANGE_ROUND" -gt 2 ]; then cp last.xml {out}; exit 1; fi; '
    out = suite.parent / "campaign"
    assert check(out, shell(f"{late}{PYTEST} && cp {{out}} last.xml")) == 3
    text = capsys.readouterr().out
    assert "is the same file as pairs/00002/" in text
    assert "The command left an earlier result in place." in text
    assert main(["change-report", str(out)]) == 3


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
