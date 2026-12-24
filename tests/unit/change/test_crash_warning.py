"""Record 0041 in fresh runs: check-change, its transcript, and the change report."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from arci.change_manifest import verify_manifest
from arci.change_report import build_report, markdown, verified_report
from arci.cli import main
from arci.crashes import ADVICE, CAVEAT, PROMPTFOO_ADVICE, UNCHECKED
from arci.outcome_schema import OutcomeDecision
from arci.schema import Verdict

Capture = pytest.CaptureFixture[str]
RULES = {
    "default": (),
    "rule-2": ("--cluster", "none"),
    "interval": ("--rule", "interval", "--max-rounds", "10"),
}
# The recorded case: the old version is right on 85 of 100 tasks and the new one on 66. With
# "down" the judge raises on the last 31 tasks for both, so ARCI reads 54 against 66.
FAKE = """
import json, os, sys
mode, fmt, path = sys.argv[1:]
r, old = os.environ["ARCI_CHANGE_ROUND"], os.environ["ARCI_CHANGE_ARM"] == "baseline"
right = {*range(54), *range(69, 100)} if old else set(range(66))
down = set(range(69, 100)) if mode == "down" else set()
rows = [(i, i in right and i not in down, i in down) for i in range(100)]
def failure(crash):
    said = "judge.client.JudgeDown: 503 for a private prompt" if crash else "assert False"
    return f'<failure message="{said}">E   {said}</failure>'
if fmt == "junit":
    cases = "".join(
        f'<testcase classname="t" name="q{i:03d}">{"" if ok else failure(crash)}</testcase>'
        for i, ok, crash in rows
    )
    stamp = f"2026-01-0{int(r) + 1}T00:00:0{int(old)}"
    text = f'<testsuites name="pytest tests"><testsuite timestamp="{stamp}">'
    text += cases + "</testsuite></testsuites>"
else:
    dead = {"pass": False, "assertion": {"type": "llm-rubric"}, "metadata": {"graderError": True}}
    said_no = {"pass": False, "assertion": {"type": "equals"}}
    results = [
        dict(
            promptIdx=0, provider={"id": "agent"}, success=ok, failureReason=int(not ok),
            gradingResult={"componentResults": [] if ok else [dead if crash else said_no]},
            testCase={"description": f"q{i:03d}", "vars": {}},
        )
        for i, ok, crash in rows
    ]
    good = sum(ok for _, ok, _ in rows)
    stats = dict(successes=good, failures=100 - good, errors=0)
    text = json.dumps(dict(
        evalId=f"eval-{r}-{old}", runtimeOptions=dict(cache=False, repeat=1),
        metadata=dict(promptfooVersion="0.126.0"),
        results=dict(version=3, timestamp=f"2026-01-0{int(r) + 1}T00:00:0{int(old)}Z",
                     stats=stats, results=results),
    ))
open(path, "w").write(text)
"""


def campaign(root: Path, mode: str, fmt: str, *options: str) -> int:
    fake = root.parent / "fake.py"
    fake.write_text(FAKE)
    command = f'"{sys.executable}" "{fake}" {mode} {fmt} {{out}}'
    sides = ["--baseline", command, "--candidate", command]
    return main(["check-change", *sides, "--format", fmt, "--out-dir", str(root), *options])


def report(root: Path, folder: Path) -> tuple[int, str, str]:
    folder.mkdir()
    out = folder / "report.json", folder / "report.md"
    code = main(["change-report", str(root), "--json", str(out[0]), "--markdown", str(out[1])])
    return code, out[0].read_text(), out[1].read_text()


@pytest.mark.parametrize("fmt", ["junit", "promptfoo"])
@pytest.mark.parametrize("name", RULES)
def test_a_judge_down_on_both_sides(tmp_path: Path, capsys: Capture, name: str, fmt: str) -> None:
    root = tmp_path / "campaign"
    assert campaign(root, "down", fmt, *RULES[name]) == 0  # the verdict has not changed
    transcript = (root / "verdict.txt").read_text()
    assert capsys.readouterr().out.count(CAVEAT) == transcript.count(CAVEAT) == 1
    lines = transcript.splitlines()
    (at,) = [i for i, line in enumerate(lines) if line.startswith("Warning: ")]
    rounds = len(list(root.glob("round-*")))
    each = 31 * rounds
    ended, kind = (
        ("ended in an exception, not in a failed check", "judge.client.JudgeDown")
        if fmt == "junit"
        else ("got no answer from promptfoo's judge or assertion", "promptfoo judge error")
    )
    assert lines[at] == (
        f"Warning: {2 * each} failures in the rounds used {ended}: {each} in the baseline, "
        f"{each} in the candidate."
    )
    assert lines[at + 1].endswith(f"did not, this would not be a PASS at round {rounds}.")
    assert lines[at + 2] == f"What broke: {kind} ({2 * each})."
    assert lines[at + 3] == (ADVICE if fmt == "junit" else PROMPTFOO_ADVICE)
    assert at > lines.index("arci check-change verdict")
    # Nothing stored holds the warning, and the campaign still verifies.
    for path in root.rglob("*"):
        if path.is_file() and path.name != "verdict.txt":
            assert CAVEAT.encode() not in path.read_bytes(), path
    if (root / "manifest.json").exists():
        assert verify_manifest(root).verdict_line == "VERDICT: PASS (exit 0)"
    code, data, text = report(root, tmp_path / "report")
    assert code == 0 and CAVEAT not in data and "crash" not in data
    (paragraph,) = [line for line in text.splitlines() if line.startswith("**Warning.** ")]
    assert f"{2 * each} failures in the rounds used {ended}" in paragraph and CAVEAT in paragraph
    assert text.index("**Warning.** ") < text.index("| Baseline passed |")
    assert "JudgeDown" not in text and "private prompt" not in transcript + text
    # The public functions other code calls are as before.
    built, counts = verified_report(root)
    assert built == build_report(root) and CAVEAT not in markdown(built, counts)


@pytest.mark.parametrize("fmt", ["junit", "promptfoo"])
def test_the_same_drop_without_a_crash_has_no_warning(
    tmp_path: Path, capsys: Capture, fmt: str
) -> None:
    root = tmp_path / "campaign"
    assert campaign(root, "up", fmt) == 2  # 31 losses and 12 gains a round
    assert CAVEAT not in capsys.readouterr().out + (root / "verdict.txt").read_text()
    assert "**Warning.**" not in report(root, tmp_path / "report")[2]


@pytest.mark.parametrize("fmt", ["junit", "promptfoo"])
@pytest.mark.parametrize("name", RULES)
def test_a_campaign_made_before_this_record_still_verifies(
    tmp_path: Path, name: str, fmt: str
) -> None:
    """3.11.0 wrote no warning. The report adds the one that the campaign's own files show."""
    root = tmp_path / "campaign"
    assert campaign(root, "down", fmt, *RULES[name]) == 0
    text = (root / "verdict.txt").read_text()
    start = text.index("Warning: ")
    end = text.index(CAVEAT) + len(CAVEAT) + 1
    (root / "verdict.txt").write_text(text[:start] + text[end:])
    if (root / "manifest.json").exists():
        from tests.unit.change.test_interval_report import reseal

        reseal(root)
    code, _, shown = report(root, tmp_path / "report")
    assert code == 0 and "**Warning.** " in shown


def test_a_snapshot_changed_before_the_warning_is_an_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import arci.change as change

    original = change.Campaign.crash_notes

    def tampered(self: change.Campaign, *args: object) -> object:
        target = self.root / "round-001/baseline.snapshot.xml"
        target.chmod(0o600)
        target.write_bytes(target.read_bytes() + b"\n")
        notes = original(self, *args)  # pyright: ignore[reportArgumentType]
        assert notes == (UNCHECKED,)
        return notes

    monkeypatch.setattr(change.Campaign, "crash_notes", tampered)
    root = tmp_path / "campaign"
    assert campaign(root, "down", "junit") == 3
    lines = (root / "verdict.txt").read_text().splitlines()
    assert [line for line in lines if line.startswith("VERDICT: ")] == ["VERDICT: ERROR (exit 3)"]


def test_a_fault_in_the_warning_leaves_the_campaign_and_its_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Capture
) -> None:
    import arci.change
    import arci.change_report

    def broken(*_: object, **__: object) -> None:
        raise KeyError(2)

    # Finding the crashes and writing the text can each fail.
    for number, owners in enumerate(
        (
            ((arci.change, "crash_warning"), (arci.change_report, "crash_warning")),
            ((arci.change, "crash_lines"), (arci.change_report, "crash_markdown")),
        )
    ):
        with monkeypatch.context() as patch:
            for owner, name in owners:
                patch.setattr(owner, name, broken)
            root = tmp_path / f"campaign-{number}"
            assert campaign(root, "down", "junit") == 0
            assert UNCHECKED in capsys.readouterr().out
            code, _, text = report(root, tmp_path / f"report-{number}")
            assert code == 0 and "**Warning.**" not in text


def test_a_pipe_in_place_of_a_snapshot_does_not_block(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import arci.change as change

    original = change.Campaign.crash_notes

    def swapped(self: change.Campaign, *args: object) -> object:
        target = self.root / "round-001/baseline.snapshot.xml"
        target.unlink()
        os.mkfifo(target)
        notes = original(self, *args)  # pyright: ignore[reportArgumentType]
        assert notes == (UNCHECKED,)
        return notes

    monkeypatch.setattr(change.Campaign, "crash_notes", swapped)
    root = tmp_path / "campaign"
    assert campaign(root, "down", "junit") == 3
    assert "VERDICT: ERROR (exit 3)" in (root / "verdict.txt").read_text()


def test_an_error_prints_no_warning_even_if_the_check_failed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import arci.change as change

    original, seen = change.Campaign.crash_notes, list[object]()

    def failed(self: change.Campaign, rule: object, decision: object) -> object:
        self.unchecked = True
        assert isinstance(decision, OutcomeDecision)
        error = decision.model_copy(update={"verdict": Verdict.ERROR})
        for value in (decision, error):
            seen.append(original(self, rule, value))  # pyright: ignore[reportArgumentType]
        return ()

    monkeypatch.setattr(change.Campaign, "crash_notes", failed)
    assert campaign(tmp_path / "campaign", "down", "junit") == 0
    assert seen == [(UNCHECKED,), ()]


def test_a_missing_export_leaves_the_report_silent(tmp_path: Path) -> None:
    """A count for the other side alone would say that the PASS stands."""
    root = tmp_path / "campaign"
    assert campaign(root, "down", "promptfoo", *RULES["rule-2"]) == 0
    (root / "round-001/baseline.json").unlink()
    code, _, text = report(root, tmp_path / "report")
    assert code == 0 and "**Warning.**" not in text


def test_promptfoo_snapshots_keep_the_bytes_of_record_0020(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert campaign(root, "down", "promptfoo") == 0
    for side in ("baseline", "candidate"):
        export = root / f"round-001/{side}.json"
        again = tmp_path / f"{side}.jsonl"
        assert main(["convert", "--from", "promptfoo", str(export), "--out", str(again)]) == 0
        snapshot = root / f"round-001/{side}.snapshot.jsonl"
        assert again.read_bytes() == snapshot.read_bytes()
        assert b"crash" not in snapshot.read_bytes()
