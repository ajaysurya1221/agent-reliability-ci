"""Record 0046: a paused campaign goes on in a new directory, as if it had never paused."""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time
from collections.abc import Callable
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest

from arci import __version__, change, change_resume
from arci.change_manifest import CONTINUED, Continuation, previous_part, verify_manifest
from arci.change_next import (
    NO_ROUND,
    OVER,
    UNTOUCHED,
    Pause,
    Standing,
    counted,
    next_steps,
    started_in,
    terminal,
    usd,
)
from arci.change_provenance import capture_git
from arci.change_report import (
    ContinuedIntervalReport,
    ContinuedReport,
    build_report,
    verify_campaign,
)
from arci.cli import main
from arci.crashes import CAVEAT
from arci.hashing import hash_bytes
from arci.per_task import warning_lines
from arci.schema import Verdict
from tests.unit.change import test_change_claude_plugin_eval as plugin
from tests.unit.change import test_crash_warning as crash
from tests.unit.change import test_promptfoo_format as foo
from tests.unit.change.test_cli import calls, command
from tests.unit.change.test_interval_report import reseal

Capture = pytest.CaptureFixture[str]
V2 = ("--cluster", "none")
Git = dict[str, object] | None
Change = Callable[[dict[str, Any]], object]


def at(monkeypatch: pytest.MonkeyPatch, git: Git) -> None:
    """Every campaign command sees this checkout."""

    def captured(*_: object) -> Git:
        return git

    monkeypatch.setattr("arci.change.capture_git", captured)
    monkeypatch.setattr(change_resume, "capture_git", captured)


def edit_json(path: Path, change: Change) -> None:
    doc = json.loads(path.read_bytes())
    change(doc)
    path.write_text(json.dumps(doc, indent=2) + "\n")


def seal_with(root: Path, entries: list[dict[str, Any]]) -> None:
    """Put entries into the last manifest and give the transcript its new digest."""
    manifest, transcript = root / "manifest.json", root / "verdict.txt"
    old = hash_bytes(manifest.read_bytes())
    doc = json.loads(manifest.read_bytes())
    names = {entry["path"] for entry in entries}
    kept = [entry for entry in doc["files"] if entry["path"] not in names]
    doc["files"] = sorted(kept + entries, key=lambda entry: str(entry["path"]))
    manifest.write_text(json.dumps(doc, sort_keys=True, indent=2) + "\n")
    new = hash_bytes(manifest.read_bytes())
    transcript.write_text(transcript.read_text().replace(old, new))


@pytest.fixture(autouse=True)
def start_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Campaigns start outside a checkout, and not in GitHub Actions, unless a test says so."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    at(monkeypatch, None)


def start(
    root: Path, *options: str, a: str = "pass", b: str = "lose2", fmt: str = "csv", n: int = 20
) -> int:
    return main(
        [
            "check-change",
            *("--baseline", command(a, n), "--candidate", command(b, n)),
            *("--out-dir", str(root), "--format", fmt),
            *options,
        ]
    )


def go_on(source: Path, root: Path, *options: str) -> int:
    return main(["check-change", "--resume", str(source), "--out-dir", str(root), *options])


def files(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def verdict_text(root: Path) -> list[str]:
    """The transcript from the verdict on, without what differs between two directories."""
    text = (root / "verdict.txt").read_text()
    text = text[text.index("arci check-change verdict\n") : text.index("\nFiles in ")]
    text = re.sub(r"Launch record.*?\n(?!  )", "", text, flags=re.S)
    return [line for line in text.splitlines() if not line.startswith("Budget summary: ")]


def decisions(root: Path) -> list[dict[str, Any]]:
    """Every decision without its seals and the paths of its inputs."""
    found: list[dict[str, Any]] = []
    for path in sorted(root.glob("round-*/decision.json")):
        record = json.loads(path.read_bytes())
        for key in ("record_sha256", "previous_sha256"):
            record.pop(key)
        for item in record["inputs"]:
            item["path"] = Path(item["path"]).name
        found.append(record)
    return found


def refusal(source: Path, root: Path, capsys: Capture, *options: str) -> str:
    """The reason of a refusal that starts nothing and writes nothing."""
    before = files(source) if source.is_dir() else {}
    launched = source.parent / "calls.jsonl"
    count = launched.read_bytes() if launched.exists() else b""
    capsys.readouterr()
    assert go_on(source, root, *options) == 3
    out, err = capsys.readouterr()
    assert not out and not root.exists()
    assert (launched.read_bytes() if launched.exists() else b"") == count
    assert (files(source) if source.is_dir() else {}) == before
    first, second = err.splitlines()
    assert first.startswith("Not continued: ") and second.startswith("No command was started")
    return first.removeprefix("Not continued: ")


# --- the same answer as without a pause ------------------------------------------------

RULES: dict[str, tuple[tuple[str, ...], str, str, int]] = {
    # options, candidate, format, tasks
    "pass": (("--cluster", "none", "--max-rounds", "20"), "pass", "csv", 6),
    "block": (("--cluster", "none", "--max-rounds", "20"), "lose2", "jsonl", 6),
    "undecided": (("--cluster", "none", "--max-rounds", "6"), "lose2", "junit", 20),
    # Differs in round 1 alone, so only the finished rounds show that not every round tied.
    "early": (("--cluster", "none", "--max-rounds", "20"), "single", "csv", 6),
    "round": (("--cluster", "round", "--margin", "1/2", "--max-rounds", "30"), "pass", "csv", 2),
    "critical": (
        (
            *("--floor", "1/2", "--critical", "task-1", "--critical", "task-3"),
            *("--margin", "1/2", "--max-rounds", "30"),
        ),
        "lose2",
        "csv",
        4,
    ),
    "interval": (("--rule", "interval", "--max-rounds", "8"), "lose2", "csv", 20),
}


@pytest.mark.parametrize("pauses", [(1,), (1, 2)])
@pytest.mark.parametrize("name", RULES)
def test_continuing_equals_never_pausing(
    tmp_path: Path, name: str, pauses: tuple[int, ...]
) -> None:
    options, candidate, fmt, n = RULES[name]
    whole = tmp_path / "whole" / "campaign"
    whole.parent.mkdir()
    code = start(whole, "--provenance", *options, b=candidate, fmt=fmt, n=n)
    rounds = len(decisions(whole))
    assert rounds > sum(pauses), "the pause must come before the verdict"

    parent = tmp_path / "parts"
    parent.mkdir()
    root = parent / "part-1"
    assert start(root, "--pause-after", str(pauses[0]), *options, b=candidate, fmt=fmt, n=n) == 2
    seen = [(root, files(root))]
    for number, more in enumerate(pauses[1:], 2):
        root = parent / f"part-{number}"
        assert go_on(seen[-1][0], root, "--pause-after", str(more)) == 2
        seen.append((root, files(root)))
    last = parent / "last"
    assert go_on(root, last) == code

    for old, content in seen:
        assert files(old) == content, "a continued directory stays as it is"
    assert calls(last) == calls(whole)
    for registered in ("rule.yaml", "rule.sha256"):
        assert (last / registered).read_bytes() == (whole / registered).read_bytes()
    assert decisions(last) == decisions(whole)
    assert verdict_text(last) == verdict_text(whole)

    report, unpaused = build_report(last), build_report(whole)
    kind = ContinuedIntervalReport if name == "interval" else ContinuedReport
    assert isinstance(report, kind) and not isinstance(unpaused, kind)
    assert report.schema == f"arci-change-report/{9 if name == 'interval' else 8}"
    own = {"schema", "budget", "parts"}
    assert {k: v for k, v in vars(report).items() if k not in own} == {
        k: v for k, v in vars(unpaused).items() if k not in own
    }
    ends = [sum(pauses[: i + 1]) for i in range(len(pauses))]
    assert [part.rounds for part in report.parts] == [*ends, rounds]
    assert [part.budget.launches for part in report.parts] == [
        1 + 2 * pauses[0],
        *(2 * more for more in pauses[1:]),
        2 * (rounds - sum(pauses)),
    ]
    assert report.parts[-1].budget == report.budget


def test_the_new_directory_names_what_it_continues(tmp_path: Path) -> None:
    one, two, three = (tmp_path / name for name in ("one", "two", "three"))
    assert start(one, "--max-rounds", "9", "--pause-after", "1") == 2
    assert json.loads((one / "plan.json").read_bytes())["budget"] == {"max_launches": "3"}
    assert go_on(one, two, "--max-launches", "3", "--max-minutes", "90") == 2
    assert go_on(two, three, "--pause-after", "2") == 2
    assert not (one / CONTINUED).exists()
    link = Continuation.decode((two / CONTINUED).read_bytes())
    assert link == Continuation(
        hash_bytes((one / "manifest.json").read_bytes()),
        1,
        {"max_launches": "3", "max_minutes": "90"},
    )
    assert Continuation.decode((three / CONTINUED).read_bytes()).rounds == 2
    kept = {"manifest.json", "verdict.txt", "provenance.json"}
    assert {p.name for p in (three / "earlier-001").iterdir()} == kept
    assert {p.name for p in (three / "earlier-002").iterdir()} == kept | {CONTINUED}
    for number, old in ((1, one), (2, two)):
        for path in (three / f"earlier-{number:03d}").iterdir():
            assert path.read_bytes() == (old / path.name).read_bytes()
    before = previous_part(verify_manifest(three))
    assert before and before[1].evidence == verify_manifest(two).evidence


def test_a_part_without_a_new_round(tmp_path: Path) -> None:
    one, two, three = (tmp_path / name for name in ("one", "two", "three"))
    assert start(one, "--max-rounds", "4", "--pause-after", "1") == 2
    assert go_on(one, two, "--max-minutes", "1/1000000000") == 2
    assert not (two / "round-002").exists()
    text = (two / "verdict.txt").read_text()
    assert "stopped by budget: minutes" in text and "Paused after 1 of 4" in text
    assert go_on(two, three) == 2
    report = build_report(three)
    assert isinstance(report, ContinuedReport)
    assert [(p.rounds, p.budget.launches) for p in report.parts] == [(1, 3), (1, 0), (4, 6)]


# --- refusals --------------------------------------------------------------------------


@pytest.fixture
def paused(tmp_path: Path) -> Path:
    root = tmp_path / "paused"
    assert start(root, "--max-rounds", "9", "--pause-after", "2") == 2
    return root


@pytest.mark.parametrize(
    ("options", "a", "b", "code", "reason"),
    [
        (("--max-rounds", "9", *V2), "pass", "pass", 0, "already has a verdict"),
        (("--max-rounds", "4", *V2), "pass", "lose2", 2, "used all its registered rounds"),
        # The same reasons without a budget option, which leaves no manifest.
        (("--max-rounds", "20"), "pass", "pass", 0, "already has a verdict"),
        (("--max-rounds", "4"), "pass", "lose2", 2, "used all its registered rounds"),
        (("--max-rounds", "9"), "exit7", "exit7", 3, "ended in ERROR"),
        (("--max-rounds", "9", "--plan-only"), "pass", "pass", 0, "only a plan"),
        (("--max-rounds", "9", *V2), "exit7", "exit7", 3, "ended in ERROR"),
        (("--max-rounds", "9", *V2, "--plan-only"), "pass", "pass", 0, "only a plan"),
        (("--max-rounds", "9", "--max-launches", "1"), "pass", "pass", 2, "no evaluated round"),
    ],
)
def test_a_finished_campaign_is_refused(
    tmp_path: Path,
    capsys: Capture,
    options: tuple[str, ...],
    a: str,
    b: str,
    code: int,
    reason: str,
) -> None:
    root = tmp_path / "campaign"
    assert start(root, *options, a=a, b=b) == code
    assert reason in refusal(root, tmp_path / "next", capsys)


def test_other_directories_are_refused(tmp_path: Path, paused: Path, capsys: Capture) -> None:
    loop = tmp_path / "loop"
    loop.symlink_to(loop)
    assert go_on(paused, loop / "next") == 3
    loop.unlink()
    empty = tmp_path / "empty"
    empty.mkdir()
    assert "no such directory" in refusal(tmp_path / "missing", tmp_path / "next", capsys)
    for other in (empty, paused / "plan.json"):
        assert refusal(other, tmp_path / "next", capsys) == "this is not a campaign directory"
    # The folder of the campaigns, which is also the current directory.
    assert "It holds campaigns" in refusal(tmp_path, tmp_path / "next", capsys)
    (paused / "manifest.json").unlink()
    assert "did not finish" in refusal(paused, tmp_path / "next", capsys)
    (paused / "manifest.json").write_text("{}")
    assert "manifest cannot be read" in refusal(paused, tmp_path / "next", capsys)
    (paused / "manifest.json").write_text("[" * 200_000)
    assert "manifest cannot be read" in refusal(paused, tmp_path / "next", capsys)
    link = tmp_path / "link"
    link.symlink_to(paused, target_is_directory=True)
    assert "a symbolic link" in refusal(link, tmp_path / "next", capsys)


@pytest.mark.parametrize(
    ("options", "line"),
    [(("--pause-after", "1"), "may have run"), (("--max-minutes", "1/1000000000"), UNTOUCHED)],
)
def test_without_a_manifest_the_folders_say_what_ran(
    tmp_path: Path, paused: Path, capsys: Capture, options: tuple[str, ...], line: str
) -> None:
    """What a killed command leaves: no manifest and no last line about the earlier directory."""
    killed = tmp_path / "killed"
    assert go_on(paused, killed, *options) == 2
    (killed / "manifest.json").unlink()
    reason = refusal(killed, tmp_path / "next", capsys)
    assert reason.startswith("it did not finish: its manifest is missing. ") and line in reason


def test_a_command_that_quotes_the_advice(tmp_path: Path, capsys: Capture) -> None:
    """Only a whole line of the transcript counts, not a command that it repeats."""
    one, two = tmp_path / "one", tmp_path / "two"
    cmds = [command(mode, 20, UNTOUCHED) for mode in ("pass", "exit7")]
    options = ("--format", "csv", "--max-rounds", "9", "--pause-after", "1", "--out-dir", str(one))
    assert main(["check-change", "--baseline", cmds[0], "--candidate", cmds[1], *options]) == 2
    assert go_on(one, two) == 3
    reason = refusal(two, tmp_path / "next", capsys)
    assert OVER in reason and UNTOUCHED not in reason


def test_a_place_inside_the_campaign_is_refused(
    tmp_path: Path, paused: Path, capsys: Capture, monkeypatch: pytest.MonkeyPatch
) -> None:
    for inside in (paused / "next", paused / "a" / ".." / "b"):
        assert "lie inside it" in refusal(paused, inside, capsys)
    for place in (paused, paused / "round-001"):
        monkeypatch.chdir(place)
        assert "current directory is inside" in refusal(paused, tmp_path / "next", capsys)


def test_a_new_directory_leaves_nothing_in_the_old_one(tmp_path: Path, paused: Path) -> None:
    """mkdir makes every folder on the way, also those that a ".." leaves again."""
    before = sorted(paused.rglob("*"))
    detour = paused / "round-001" / "gone" / ".." / ".." / ".." / "next"
    assert go_on(paused, detour, "--pause-after", "1") == 2
    assert sorted(paused.rglob("*")) == before
    assert build_report(tmp_path / "next").rounds == 3


def test_the_check_of_the_campaign_takes_its_minutes(
    tmp_path: Path, paused: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    load = change_resume.load

    def slow(*args: Any) -> object:
        time.sleep(0.5)
        return load(*args)

    monkeypatch.setattr(change_resume, "load", slow)
    assert go_on(paused, tmp_path / "next", "--max-minutes", "1/120") == 2
    assert build_report(tmp_path / "next").rounds == 2


@pytest.mark.parametrize("name", ["round-001/decision.json", "plan.json", "verdict.txt", "extra"])
def test_changed_evidence_is_refused(
    tmp_path: Path, paused: Path, capsys: Capture, name: str
) -> None:
    with (paused / name).open("ab") as stream:
        stream.write(b" ")
    assert "does not verify" in refusal(paused, tmp_path / "next", capsys)


@pytest.mark.parametrize(
    "rule", ["tuned", "bellman", "sparse", "centered", "centered-v2", "low-disagreement"]
)
def test_a_research_campaign_is_refused(
    tmp_path: Path, paused: Path, capsys: Capture, rule: str
) -> None:
    edit_json(paused / "plan.json", lambda d: d.update(rule=rule))
    assert "belongs to a research rule" in refusal(paused, tmp_path / "next", capsys)


def test_a_ledger_campaign_is_refused(tmp_path: Path, capsys: Capture) -> None:
    # A ledger campaign is scored in this staging folder and then renamed.
    stage, root = tmp_path / ".arci-pending-x", tmp_path / "campaign"
    assert start(stage, "--max-rounds", "9", "--pause-after", "2") == 2
    stage.rename(root)
    assert "launch ledger" in refusal(root, tmp_path / "next", capsys)
    capsys.readouterr()
    assert main(["change-report", str(root)]) == 2
    assert "--resume" not in capsys.readouterr().out


@pytest.mark.parametrize(
    ("options", "reason"),
    [
        (("--pause-after", "0"), "at least 1"),
        (("--pause-after", "1", "--max-launches", "2"), "use one of them"),
        (("--max-launches", "1"), "at least 2"),
        (("--max-launches", "0"), "at least 2"),
        (("--max-minutes", "0"), "allows no round"),
        (("--max-minutes", "1/0"), "not valid"),
        (("--max-minutes", "-1"), "not valid"),
        (("--max-cost-usd", "5"), "recorded cost"),
    ],
)
def test_a_budget_without_a_round_is_refused(
    tmp_path: Path, paused: Path, capsys: Capture, options: tuple[str, ...], reason: str
) -> None:
    assert reason in refusal(paused, tmp_path / "next", capsys, *options)


@pytest.mark.parametrize(
    "options",
    [
        ("--baseline", "x {out}"),
        ("--format", "junit"),
        ("--timeout-seconds", "600"),
        ("--margin", "1/10"),
        ("--max-rounds", "9"),
        ("--critical", "task-1"),
        ("--cluster", "none"),
        ("--rule", "interval"),
        ("--provenance",),
        ("--plan-only",),
        ("--example",),
        ("--judge-check", "labels.json"),
        ("--ledger", "x", "--campaign-id", "y"),
    ],
)
def test_every_other_option_is_refused(
    tmp_path: Path, paused: Path, capsys: Capture, options: tuple[str, ...]
) -> None:
    reason = refusal(paused, tmp_path / "next", capsys, *options)
    assert f"cannot be combined with {options[0]}" in reason


@pytest.mark.parametrize(
    ("options", "reason"),
    [
        (("--pause-after", "2"), "requires a larger --max-rounds"),
        (("--pause-after", "9", "--max-rounds", "9"), "requires a larger --max-rounds"),
        (("--pause-after", "0", "--max-rounds", "9"), "at least 1"),
        (("--pause-after", "2", "--max-rounds", "9", "--max-launches", "5"), "same budget"),
        (
            ("--pause-after", "2", "--max-rounds", "9", "--ledger", "x", "--campaign-id", "y"),
            "cannot be combined with --ledger",
        ),
    ],
)
def test_a_pause_that_makes_no_sense_is_refused(
    tmp_path: Path, capsys: Capture, options: tuple[str, ...], reason: str
) -> None:
    assert start(tmp_path / "campaign", *options) == 3
    assert reason in capsys.readouterr().out
    assert not (tmp_path / "campaign").exists() and not (tmp_path / "calls.jsonl").exists()


# --- is it still the same agent? -------------------------------------------------------

A, B = "a" * 40, "b" * 40


@pytest.mark.parametrize("dirty", [False, True])
@pytest.mark.parametrize("now", [None, B])
def test_another_commit_is_refused(
    tmp_path: Path, capsys: Capture, monkeypatch: pytest.MonkeyPatch, now: str | None, dirty: bool
) -> None:
    at(monkeypatch, {"commit": A, "dirty": False})
    one, two = tmp_path / "one", tmp_path / "two"
    assert start(one, "--max-rounds", "9", "--pause-after", "1") == 2
    assert go_on(one, two, "--pause-after", "1") == 2
    # The first part counts too, also when the last one recorded nothing.
    at(monkeypatch, {"commit": now, "dirty": dirty} if now else None)
    for source in (one, two):
        reason = refusal(source, tmp_path / "next", capsys)
        assert f"at Git commit {A}" in reason and f"git switch --detach {A}" in reason
        assert (f"at {B}" if now else "no Git commit here") in reason


@pytest.mark.parametrize(
    ("then", "now", "warnings"),
    [
        ({"commit": A, "dirty": False}, {"commit": A, "dirty": False}, []),
        ({"commit": A, "dirty": False}, {"commit": A, "dirty": True}, ["in this checkout now"]),
        ({"commit": A, "dirty": True}, {"commit": A, "dirty": False}, ["ran with uncommitted"]),
        ({"commit": A, "dirty": True}, {"commit": B, "dirty": False}, [f"{A} with uncommitted"]),
        (None, {"commit": A, "dirty": False}, ["no Git commit was recorded"]),
    ],
)
def test_what_git_shows_is_a_warning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, then: Git, now: Git, warnings: list[str]
) -> None:
    at(monkeypatch, then)
    one, two = tmp_path / "one", tmp_path / "two"
    assert start(one, "--max-rounds", "4", "--pause-after", "1") == 2
    at(monkeypatch, now)
    assert go_on(one, two) == 2
    lines = (two / "verdict.txt").read_text().splitlines()
    found = [line for line in lines if line.startswith("Warning: ") and "identical" not in line]
    assert len(found) == len(warnings)
    assert all(expected in line for expected, line in zip(warnings, found, strict=True))
    assert change_resume.UNSEEN in lines


def checkout(repo: Path) -> Callable[..., None]:
    """A Git repository with one committed file."""
    if shutil.which("git") is None:
        pytest.skip("needs git")
    repo.mkdir()

    def git(*args: str) -> None:
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
        subprocess.run(["git", *identity, *args], cwd=repo, check=True, capture_output=True)

    git("init")
    (repo / "agent.py").write_text("1")
    git("add", ".")
    git("commit", "-m", "x")
    return git


def test_the_default_directories_do_not_hide_another_commit(
    tmp_path: Path, capsys: Capture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ARCI's own directories in a clean checkout are untracked, and no change of the agent."""
    repo = tmp_path / "repo"
    git = checkout(repo)
    monkeypatch.setattr("arci.change.capture_git", capture_git)
    monkeypatch.setattr(change_resume, "capture_git", capture_git)
    monkeypatch.chdir(repo)
    script = shlex.quote(str(tmp_path / "agent.py"))
    (tmp_path / "agent.py").write_text(
        "import os, sys\nfrom pathlib import Path\n"
        "lost = os.environ['ARCI_CHANGE_ARM'] == 'candidate'\n"
        "rows = ''.join(f't{i},{\"fail\" if lost and i < 2 else \"pass\"}\\n' for i in range(20))\n"
        "Path(sys.argv[1]).write_text('task_id,outcome\\n' + rows)\n"
    )
    cmd = f"{shlex.quote(sys.executable)} {script} {{out}}"
    new = ["check-change", "--format", "csv", "--baseline", cmd, "--candidate", cmd]
    new += ["--max-rounds", "9", "--pause-after", "1"]
    runs = repo / "arci-changes"

    def newest() -> Path:
        return max(runs.iterdir(), key=lambda path: path.stat().st_mtime_ns)

    assert main(new) == 2
    assert main([*new, "--out-dir", "kept"]) == 2
    assert json.loads((repo / "kept/provenance.json").read_bytes())["git"]["dirty"] is False
    # Twice, because the second time the first directory is no longer the one that goes on.
    source = repo / "kept"
    for _ in range(2):
        assert main(["check-change", "--resume", str(source), "--pause-after", "1"]) == 2
        source = newest()
        text = (source / "verdict.txt").read_text()
        assert "uncommitted changes" not in text
    # A part whose minutes ran out has no decision that names its directory.
    for name, *budget in (
        ("late", "--max-minutes", "1/1000000000"),
        *[(n, *new[-2:]) for n in "ab"],
    ):
        assert main(["check-change", "--resume", str(source), "--out-dir", name, *budget]) == 2
        source = repo / name
        assert json.loads((source / "provenance.json").read_bytes())["git"]["dirty"] is False
        assert "uncommitted changes" not in (source / "verdict.txt").read_text()
    git("commit", "--allow-empty", "-m", "another agent")
    capsys.readouterr()
    assert main(["check-change", "--resume", str(source)]) == 3
    assert "the finished rounds ran at Git commit" in capsys.readouterr().err


def test_campaign_directories_are_no_changes(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    checkout(repo)
    (repo / "sub").mkdir()
    runs = repo / "sub" / "runs"
    (runs / "one").mkdir(parents=True)
    (runs / "one" / "verdict.txt").write_text("x")

    def dirty(*ignore: Path) -> object:
        found = capture_git(repo / "sub", ignore)
        assert found
        return found["dirty"]

    assert dirty() and not dirty(runs / "one") and not dirty(runs)
    assert dirty(runs / "on") and dirty(runs / "two")
    (runs / "other.py").write_text("x")
    assert dirty(runs / "one")
    (runs / "other.py").unlink()
    (repo / "agent.py").write_text("2")
    assert dirty(runs / "one") and dirty(repo)


def test_another_environment_is_a_warning(
    tmp_path: Path, paused: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(change_resume, "__version__", "99.1")
    monkeypatch.setattr("platform.python_version", lambda: "3.99")
    assert go_on(paused, tmp_path / "next") == 2
    text = (tmp_path / "next" / "verdict.txt").read_text()
    assert "This command uses 99.1." in text and "This command uses 3.99." in text


def test_another_start_directory_is_refused(
    tmp_path: Path, paused: Path, capsys: Capture, monkeypatch: pytest.MonkeyPatch
) -> None:
    other = tmp_path / "other"
    other.mkdir()
    monkeypatch.chdir(other)
    reason = refusal(paused, tmp_path / "next", capsys)
    assert reason.startswith("it started in ") and f"{tmp_path.name}, and a command" in reason
    # The wrong place is the reason, also when the commit there is another one.
    edit_json(paused / "provenance.json", lambda d: d.update(git={"commit": A, "dirty": False}))
    reseal(paused)
    assert "it started in" in refusal(paused, tmp_path / "next", capsys)


@pytest.mark.parametrize("why", ["gone", "unreadable"])
def test_a_start_directory_of_another_machine_says_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, why: str
) -> None:
    place, source = tmp_path / "place", tmp_path / "campaign"
    place.mkdir()
    monkeypatch.chdir(place)
    assert start(source, "--max-rounds", "9", "--pause-after", "1") == 2
    monkeypatch.chdir(tmp_path)
    if why == "gone":
        place.rmdir()
    else:
        real = os.stat

        def denied(path: Any, *args: Any, **kwargs: Any) -> os.stat_result:
            if isinstance(path, str | Path) and Path(path) == place:
                raise PermissionError(13, "Permission denied")
            return real(path, *args, **kwargs)

        monkeypatch.setattr(os, "stat", denied)
    assert go_on(source, tmp_path / "next", "--pause-after", "1") == 2


@pytest.mark.parametrize("name", ["a place, with 'odd' name", "back\\slash"])
def test_the_printed_command_goes_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    place = tmp_path / name
    place.mkdir()
    monkeypatch.chdir(place)
    assert start(Path("one"), "--max-rounds", "9", "--pause-after", "1") == 2
    lines = (place / "one" / "verdict.txt").read_text().splitlines()
    (printed,) = [line for line in lines if line.startswith("  cd ")]
    cd, where, then, arci, *rest = shlex.split(printed)
    assert (cd, then, arci) == ("cd", "&&", "arci")
    monkeypatch.chdir(tmp_path)
    monkeypatch.chdir(where)
    assert main(rest) == 2
    (root,) = (path for path in (place / "arci-changes").iterdir() if path.is_dir())
    assert build_report(root).rounds == 2


def test_a_place_that_a_terminal_cannot_show(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    place = tmp_path / "a\tb"
    place.mkdir()
    monkeypatch.chdir(place)
    assert start(Path("one"), "--max-rounds", "9", "--pause-after", "1") == 2
    text = (place / "one" / "verdict.txt").read_text()
    assert "  arci check-change --resume DIR --pause-after 1\n" in text


def test_the_default_folder_can_be_a_campaign(tmp_path: Path, capsys: Capture) -> None:
    root = tmp_path / "arci-changes"
    assert start(root, "--max-rounds", "9", "--pause-after", "1") == 2
    assert main(["check-change", "--resume", str(root)]) == 3
    assert "Choose another one with --out-dir" in capsys.readouterr().err
    for rounds, name in ((2, "arci-changes-next"), (3, "arci-changes-next-next")):
        lines = (root / "verdict.txt").read_text().splitlines()
        (printed,) = [line for line in lines if line.startswith("  cd ")]
        assert main(shlex.split(printed)[4:]) == 2
        root = tmp_path / name
        assert build_report(root).rounds == rounds


def test_a_task_name_is_not_the_start_directory() -> None:
    lines = [
        "These tasks got worse when each is checked by itself.",
        "  cd / && arci check-change --resume x: 11 losses, 0 wins",
        "Paused after 11 of 20 registered rounds. To go on with the same comparison:",
        "  cd /home/me && arci check-change --resume /home/me/one --pause-after 11",
    ]
    assert started_in(lines) == "/home/me"
    assert started_in(lines[:2]) is None


# --- what a pause must not hide --------------------------------------------------------


def test_a_repeated_junit_timestamp(tmp_path: Path) -> None:
    # Every round after the first repeats the timestamp of round 1.
    one, two = tmp_path / "one", tmp_path / "two"
    options = ("--max-rounds", "9", "--pause-after", "1")
    assert start(one, *options, a="timestamp", b="timestamp", fmt="junit") == 2
    assert go_on(one, two) == 3
    text = (two / "verdict.txt").read_text()
    assert "repeated JUnit timestamp" in text and OVER in text


def promptfoo_campaign(work: Path) -> None:
    """Both versions give the passing export of the old one, each run with its own identity."""
    for number in (1, 2):
        for arm in ("baseline", "candidate"):
            doc = foo.document("e2e-r1-baseline")
            doc["evalId"] += f"-{number}-{arm}"
            doc["results"]["timestamp"] = f"203{number}-01-01T00:00:00.000Z"
            foo.write_export(work, f"r{number}-{arm}", doc)
    assert foo.campaign(work, "--max-rounds", "69", "--pause-after", "1") == 2


def test_a_repeated_promptfoo_result(tmp_path: Path) -> None:
    promptfoo_campaign(tmp_path)
    for arm in ("baseline", "candidate"):
        shutil.copyfile(tmp_path / f"r1-{arm}.json", tmp_path / f"r2-{arm}.json")
    assert go_on(tmp_path / "run", tmp_path / "next") == 3
    text = (tmp_path / "next" / "verdict.txt").read_text()
    assert "repeated promptfoo evalId" in text and OVER in text


def test_another_promptfoo_version(tmp_path: Path) -> None:
    promptfoo_campaign(tmp_path)
    for arm in ("baseline", "candidate"):
        doc = json.loads((tmp_path / f"r2-{arm}.json").read_bytes())
        doc["metadata"]["promptfooVersion"] = "0.0.1"
        foo.write_export(tmp_path, f"r2-{arm}", doc)
    assert go_on(tmp_path / "run", tmp_path / "next") == 3
    text = (tmp_path / "next" / "verdict.txt").read_text()
    assert "promptfoo tool version differs from discovery" in text


def plugin_campaign(
    work: Path, *options: str, rounds: int = 9, prices: dict[str, int] | None = None
) -> int:
    plugin.prepare(work, 2, rounds)
    for arm, price in (prices or {}).items():
        for path in work.glob(f"*-{arm}.json"):
            edit_json(path, lambda d, price=price: d.update(costUsd=price))
    cmd = shlex.join([sys.executable, "-c", plugin.COPY, str(work), "{out}", "0"])
    return main(
        [
            *("check-change", "--format", "claude-plugin-eval", "--baseline", cmd),
            *("--candidate", cmd, "--out-dir", str(work / "campaign"), "--max-rounds", "69"),
            *options,
        ]
    )


OTHER_PLUGIN_RESULTS: dict[str, Change] = {
    "--model or --judge-model differs": lambda d: d["suite"].update(modelOverride="opus"),
    "--judge-model differs from discovery": lambda d: d["suite"].update(judgeModel="opus"),
    "case definition differs from discovery": lambda d: d["cases"][0].update(promptMarkdown="x"),
    "plugin name or version changed": lambda d: d["suite"]["plugins"][0].update(version="9.9"),
    "tool version differs from discovery": lambda d: d.update(claudeVersion="9.9.9"),
}


@pytest.mark.parametrize("message", ["repeated claude plugin eval file", *OTHER_PLUGIN_RESULTS])
def test_another_plugin_result(tmp_path: Path, message: str) -> None:
    change = OTHER_PLUGIN_RESULTS.get(message)
    assert plugin_campaign(tmp_path, "--pause-after", "1") == 2
    for arm in ("baseline", "candidate"):
        path = tmp_path / f"2-{arm}.json"
        if change is None:
            shutil.copyfile(tmp_path / f"1-{arm}.json", path)
            continue
        doc = json.loads(path.read_bytes())
        change(doc)
        path.write_text(json.dumps(doc))
    assert go_on(tmp_path / "campaign", tmp_path / "next") == 3
    assert message in (tmp_path / "next" / "verdict.txt").read_text()


def test_the_cost_estimate_starts_from_the_earlier_launches(
    tmp_path: Path, capsys: Capture
) -> None:
    assert plugin_campaign(tmp_path, "--pause-after", "1") == 2
    source = tmp_path / "campaign"
    largest = max(verify_manifest(source).costs.values())
    estimate = 2 * largest
    low = str(estimate - Fraction(1, 10**6))
    assert "one more round may cost" in refusal(
        source, tmp_path / "next", capsys, "--max-cost-usd", low
    )
    assert go_on(source, tmp_path / "next", "--max-cost-usd", str(estimate)) == 2
    report = build_report(tmp_path / "next")
    assert isinstance(report, ContinuedReport) and report.budget
    # The first round fits, and its own cost leaves no room for a second one.
    assert report.rounds == 2 and report.budget.launches == 2
    assert report.budget.admission_estimates_usd[0] == str(estimate)
    assert report.budget.cost_usd is not None
    new = [
        cost
        for name, cost in verify_manifest(tmp_path / "next").costs.items()
        if name.startswith("round-002/")
    ]
    assert Fraction(report.budget.cost_usd) == sum(new)


def test_the_printed_cost_cap_admits_a_round(tmp_path: Path, capsys: Capture) -> None:
    """The old cap would be refused: a round may cost twice the most expensive launch."""
    options = ("--max-cost-usd", "5")
    assert plugin_campaign(tmp_path, *options, prices={"baseline": 1, "candidate": 3}) == 2
    source = tmp_path / "campaign"
    assert "one more round may cost 6 USD" in refusal(source, tmp_path / "no", capsys, *options)
    assert main(["change-report", str(source)]) == 2
    text = (source / "verdict.txt").read_text()
    for shown in (text, capsys.readouterr().out):
        (line,) = [line for line in shown.splitlines() if " --resume " in line]
        assert line.endswith(" --max-cost-usd 6")
        assert "One more round may cost 6 USD" in shown
    assert go_on(source, tmp_path / "next", "--max-cost-usd", "6") == 2
    report = build_report(tmp_path / "next")
    assert report.rounds == 2 and report.budget and report.budget.cost_usd == "4"


@pytest.mark.parametrize("forgery", [None, "left out", "cheaper"])
def test_the_sealed_costs_of_an_earlier_part_count(tmp_path: Path, forgery: str | None) -> None:
    """The last manifest cannot make an earlier launch cheaper than its own part says."""
    prices = {"baseline": 1, "candidate": 3}
    assert plugin_campaign(tmp_path, "--pause-after", "1", prices=prices) == 2
    root = tmp_path / "next"
    assert go_on(tmp_path / "campaign", root, "--max-cost-usd", "6") == 2
    if forgery is None:
        verify_campaign(root)
        return
    for name in ("discovery/baseline", "round-001/baseline", "round-001/candidate"):
        (root / f"{name}.json").unlink()
    edit_json(root / CONTINUED, lambda d: d["budget"].update(max_cost_usd="4"))
    transcript = root / "verdict.txt"
    (summary,) = [
        json.loads(line.removeprefix("Budget summary: "))
        for line in transcript.read_text().splitlines()
        if line.startswith("Budget summary: ")
    ]
    old = json.dumps(summary, sort_keys=True)
    summary["caps"]["max_cost_usd"] = "4"
    summary["admission_estimates_usd"] = ["0" if forgery == "left out" else "2", "6"]
    transcript.write_text(transcript.read_text().replace(old, json.dumps(summary, sort_keys=True)))
    if forgery == "left out":
        reseal(root)
    else:
        original = (tmp_path / "campaign" / "manifest.json").read_bytes()
        entries = [
            {**entry, "cost_usd": "1"}
            for entry in json.loads(original)["files"]
            if entry["path"].endswith(("baseline.json", "candidate.json"))
        ]
        reseal(root)
        seal_with(root, entries)
    with pytest.raises(ValueError, match=r"estimate|admi"):
        verify_campaign(root)


def test_left_out_exports_are_refused(tmp_path: Path, capsys: Capture) -> None:
    assert plugin_campaign(tmp_path, "--pause-after", "1") == 2
    source = tmp_path / "campaign"
    (source / "round-001/candidate.json").unlink()
    capsys.readouterr()
    assert main(["change-report", str(source)]) == 2
    assert "--resume" not in capsys.readouterr().out
    assert "exports were left out" in refusal(source, tmp_path / "next", capsys)


def test_only_the_original_exports_are_needed(tmp_path: Path, capsys: Capture) -> None:
    source = tmp_path / "campaign"
    assert plugin_campaign(tmp_path, "--pause-after", "1") == 2
    (source / "round-001/candidate-trace.json").write_text("{}")
    reseal(source)
    (source / "round-001/candidate-trace.json").unlink()
    capsys.readouterr()
    assert main(["change-report", str(source)]) == 2
    assert "--resume DIR" in capsys.readouterr().out
    assert go_on(source, tmp_path / "next", "--pause-after", "1") == 2


def test_the_cost_source_counts_every_part(tmp_path: Path, capsys: Capture) -> None:
    assert plugin_campaign(tmp_path, "--pause-after", "1") == 2
    assert go_on(tmp_path / "campaign", tmp_path / "next", "--pause-after", "1") == 2
    for root, said in (
        (tmp_path / "campaign", "(3 launches)."),
        (tmp_path / "next", "(5 launches in all parts)."),
    ):
        capsys.readouterr()
        assert main(["change-report", str(root)]) == 2
        out = capsys.readouterr().out
        assert f"Reported cost source: `costUsd` {said}" in out
    assert "Launches: 2." in out


@pytest.mark.parametrize("fmt", ["junit", "promptfoo"])
@pytest.mark.parametrize("mode", ["down", "fine"])
def test_crashed_checks_of_a_moved_campaign(tmp_path: Path, mode: str, fmt: str) -> None:
    """Record 0041 reads the files of the new directory, also when no new round fits."""
    options = ("--rule", "interval", "--max-rounds", "8", "--pause-after", "1")
    assert crash.campaign(tmp_path / "one", mode, fmt, *options) == 2
    (tmp_path / "one").rename(tmp_path / "moved")
    assert go_on(tmp_path / "moved", tmp_path / "two", "--max-minutes", "1/1000000000") == 2

    def warnings(root: Path) -> list[str]:
        lines = (root / "verdict.txt").read_text().splitlines()
        return [line for line in lines if CAVEAT in line or "exception" in line]

    assert warnings(tmp_path / "two") == warnings(tmp_path / "moved")
    assert bool(warnings(tmp_path / "two")) == (mode == "down")


# --- a launch that fails or is stopped -------------------------------------------------


def test_a_command_that_cannot_start_loses_nothing(tmp_path: Path, capsys: Capture) -> None:
    windows = os.name == "nt"
    tool = tmp_path / ("agent.cmd" if windows else "agent")
    python = shlex.quote(sys.executable)
    launcher = f'@"{sys.executable}" %*\n' if windows else f'#!/bin/sh\nexec {python} "$@"\n'
    tool.write_text(launcher)
    tool.chmod(0o755)
    one, two, three = (tmp_path / name for name in ("one", "two", "three"))
    script = Path(__file__).with_name("fake_command.py")
    cmd = shlex.join([str(tool), str(script), "lose2", "20", "{out}"])
    options = ("--format", "csv", "--max-rounds", "9", "--pause-after", "1", "--out-dir", str(one))
    assert main(["check-change", "--baseline", cmd, "--candidate", cmd, *options]) == 2
    tool.unlink()
    capsys.readouterr()
    assert go_on(one, two) == 3
    text = (two / "verdict.txt").read_text()
    assert "could not start" in text and text.count(UNTOUCHED) == 1 and OVER not in text
    capsys.readouterr()
    assert main(["change-report", str(two)]) == 3
    out = capsys.readouterr().out
    assert UNTOUCHED in out and OVER not in out
    reason = refusal(two, tmp_path / "no", capsys)
    assert "ended in ERROR" in reason and UNTOUCHED in reason and OVER not in reason
    tool.write_text(launcher)
    tool.chmod(0o755)
    assert go_on(one, three, "--pause-after", "1") == 2


@pytest.mark.parametrize("stop", ["fault", "cancel"])
def test_a_fault_while_the_result_is_sealed(
    tmp_path: Path, paused: Path, monkeypatch: pytest.MonkeyPatch, stop: str
) -> None:
    def broken(*_: object, **__: object) -> str:
        if stop == "cancel":
            signal.raise_signal(signal.SIGINT)
        raise OSError(28, "No space left on device")

    monkeypatch.setattr("arci.change.write_manifest", broken)
    code = go_on(paused, tmp_path / "next", "--pause-after", "1")
    assert code == (3 if stop == "fault" else 128 + signal.SIGINT)
    assert (tmp_path / "next" / "verdict.txt").read_text().splitlines()[-1] == OVER


@pytest.mark.parametrize("full_from", ["arci check-change continues", "Budget summary: "])
def test_a_full_disk_does_not_hide_what_to_do(
    tmp_path: Path,
    paused: Path,
    capsys: Capture,
    monkeypatch: pytest.MonkeyPatch,
    full_from: str,
) -> None:
    """The transcript cannot hold the line then, so stderr has it."""
    full: list[str] = []

    def write(*values: Any, file: Any = None, **kwargs: Any) -> None:
        transcript = str(getattr(file, "name", "")).endswith("verdict.txt")
        if transcript and (full or str(values[0]).startswith(full_from)):
            full.append(str(values[0]))
            raise OSError(28, "No space left on device")
        print(*values, file=file, **kwargs)

    monkeypatch.setattr(change, "print", write, raising=False)
    capsys.readouterr()
    assert go_on(paused, tmp_path / "next", "--pause-after", "1") == 3
    said = capsys.readouterr().err
    assert full and (UNTOUCHED if "continues" in full_from else OVER) in said


@pytest.mark.parametrize(
    ("name", "message"),
    [
        ("baseline.stdout", "earlier part differs from its manifest: round-001/baseline.stdout"),
        ("baseline.exit", "earlier part differs from its manifest: round-001/baseline.exit"),
        ("notes.txt", "earlier part differs from its manifest: round-001/notes.txt"),
        ("../earlier-001/notes.txt", "unexpected file in an earlier part: earlier-001/notes.txt"),
    ],
)
def test_a_command_that_changes_a_finished_round(tmp_path: Path, name: str, message: str) -> None:
    """The report would refuse that campaign, so it must not end with a verdict."""
    one, two = tmp_path / "one", tmp_path / "two"
    options = ("--max-rounds", "9", "--pause-after", "1")
    assert start(one, *options, b=f"overwrite-{name}") == 2
    assert go_on(one, two) == 3
    text = (two / "verdict.txt").read_text()
    assert message in text
    assert OVER in text and "VERDICT: PASS" not in text
    # It stops in that round. Further launches could not help any more.
    assert (two / "round-002").exists() and not (two / "round-003").exists()


@pytest.mark.parametrize("stop", ["fault", "cancel"])
def test_a_stop_while_the_rounds_are_taken_over(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stop: str
) -> None:
    """No launch of this part ran, so its launch record is empty and nothing is lost."""
    assert plugin_campaign(tmp_path, "--pause-after", "1") == 2
    root, restore = tmp_path / "next", change.Campaign._restore  # pyright: ignore[reportPrivateUsage]

    def stopped(self: change.Campaign, *args: Any) -> object:
        found = restore(self, *args)
        if self.root == root and args[1]:
            if stop == "cancel":
                signal.raise_signal(signal.SIGINT)
            raise OSError(5, "Input/output error")
        return found

    monkeypatch.setattr(change.Campaign, "_restore", stopped)
    code = go_on(tmp_path / "campaign", root)
    assert code == (3 if stop == "fault" else 128 + signal.SIGINT)
    text = (root / "verdict.txt").read_text()
    assert f"Launch record (discovery excluded from scoring):\n{UNTOUCHED}\n" in text


def test_a_signal_while_the_last_line_is_printed(
    tmp_path: Path, paused: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The line that says what became of the earlier directory is not lost."""
    printed = change.stream_text  # the terminal gets a line after the transcript has it
    seen: list[str] = []

    def fail(*_: object) -> object:
        raise OSError(5, "Input/output error")

    def interrupted(line: str, stream: Any) -> str:
        if line == UNTOUCHED:
            seen.append(line)
            if len(seen) == 1:
                signal.raise_signal(signal.SIGINT)
        return printed(line, stream)

    monkeypatch.setattr("arci.change._execute", fail)
    monkeypatch.setattr(change, "stream_text", interrupted)
    assert go_on(paused, tmp_path / "next") == 128 + signal.SIGINT
    assert len(seen) == 2 and UNTOUCHED in (tmp_path / "next/verdict.txt").read_text()


@pytest.mark.parametrize("swallowed", ["as a fault", "silently"])
def test_a_signal_while_the_campaign_is_read(
    tmp_path: Path, paused: Path, capsys: Capture, monkeypatch: pytest.MonkeyPatch, swallowed: str
) -> None:
    """The readers catch every exception, and so the one that a signal raises."""
    before = files(paused)

    def interrupted(root: Path) -> object:
        try:
            signal.raise_signal(signal.SIGINT)
        except Exception as exc:
            if swallowed == "as a fault":
                raise ValueError("unreadable") from exc
        return verify_campaign(root)

    monkeypatch.setattr(change_resume, "verify_campaign", interrupted)
    capsys.readouterr()
    assert go_on(paused, tmp_path / "next") == 128 + signal.SIGINT
    out, err = capsys.readouterr()
    assert not out and err == "arci check-change interrupted.\n"
    assert not (tmp_path / "next").exists() and files(paused) == before


@pytest.mark.parametrize("broken", ["closed pipe", "full disk"])
def test_a_signal_when_nothing_can_be_printed(
    tmp_path: Path, paused: Path, monkeypatch: pytest.MonkeyPatch, broken: str
) -> None:
    """With 2>&1 | tee, the same Ctrl-C ends tee. An error then would end in 1: BLOCK."""

    def interrupted(_: Path) -> object:
        return signal.raise_signal(signal.SIGINT)

    if broken == "full disk":
        if not Path("/dev/full").exists():
            pytest.skip("this system has no /dev/full")
        writer = os.open("/dev/full", os.O_WRONLY)
    else:
        reader, writer = os.pipe()
        os.close(reader)
    monkeypatch.setattr(change_resume, "verify_campaign", interrupted)
    with os.fdopen(writer, "w") as stream:
        monkeypatch.setattr(sys, "stderr", stream)
        assert go_on(paused, tmp_path / "next") == 128 + signal.SIGINT
    assert not (tmp_path / "next").exists()


@pytest.mark.skipif(os.name != "posix", reason="needs POSIX files")
def test_modes_and_pipes(tmp_path: Path, paused: Path, capsys: Capture) -> None:
    # A command may leave a private file, or an open one in a private folder.
    names = ("round-001/baseline.csv", "round-001/traces", "round-001/traces/deep")
    (paused / names[2]).mkdir(parents=True)
    (paused / names[2] / "trace.txt").write_text("x")
    for name, mode in zip(names, (0o600, 0o700, 0o750), strict=True):
        (paused / name).chmod(mode)
    reseal(paused)
    assert go_on(paused, tmp_path / "next", "--pause-after", "1") == 2
    assert (tmp_path / "next" / names[2] / "trace.txt").read_text() == "x"
    for name in names:
        copied = (tmp_path / "next" / name).stat().st_mode
        assert copied & 0o777 == (paused / name).stat().st_mode & 0o777, name
    # A pipe in place of a file is refused and never waited for.
    for name in ("verdict.txt", "plan.json", "manifest.json"):
        (paused / name).unlink()
        os.mkfifo(paused / name)
        capsys.readouterr()
        assert go_on(paused, tmp_path / "other") == 3
        assert capsys.readouterr().err.startswith("Not continued: ")


def test_a_failed_launch_ends_the_campaign(tmp_path: Path, capsys: Capture) -> None:
    one, two = tmp_path / "one", tmp_path / "two"
    options = ("--max-rounds", "9", "--pause-after", "1")
    assert start(one, *options, a="exit7", b="exit7") == 2
    assert go_on(one, two) == 3
    assert (two / "verdict.txt").read_text().count(OVER) == 1
    capsys.readouterr()
    assert main(["change-report", str(two)]) == 3
    out = capsys.readouterr().out
    assert "Round 2" in out and OVER in out
    assert "ended in ERROR" in refusal(two, tmp_path / "next", capsys)


@pytest.mark.skipif(os.name != "posix", reason="stops the campaign with a POSIX signal")
def test_a_cancelled_continued_campaign(tmp_path: Path, capsys: Capture) -> None:
    stop = tmp_path / "stop"
    script = tmp_path / "agent.py"
    script.write_text(
        "import os, signal, sys, time\n"
        "from pathlib import Path\n"
        "if Path(sys.argv[2]).exists():\n"
        "    os.kill(os.getppid(), signal.SIGTERM)\n"
        "    time.sleep(20)\n"
        "lost = os.environ['ARCI_CHANGE_ARM'] == 'candidate'\n"
        "rows = ''.join(f't{i},{\"fail\" if lost and i < 2 else \"pass\"}\\n' for i in range(20))\n"
        "Path(sys.argv[1]).write_text('task_id,outcome\\n' + rows)\n"
    )
    cmd = shlex.join([sys.executable, str(script), "{out}", str(stop)])
    one, two = tmp_path / "one", tmp_path / "two"
    assert (
        main(
            [
                *("check-change", "--format", "csv", "--baseline", cmd, "--candidate", cmd),
                *("--max-rounds", "9", "--pause-after", "1", "--out-dir", str(one)),
            ]
        )
        == 2
    )
    stop.touch()
    assert go_on(one, two) == 128 + 15
    text = (two / "verdict.txt").read_text()
    assert "the campaign was cancelled" in text and text.count(OVER) == 1
    assert "it was cancelled" in refusal(two, tmp_path / "next", capsys)


# --- the evidence of a continued campaign ----------------------------------------------


@pytest.fixture(scope="module")
def three_parts(tmp_path_factory: pytest.TempPathFactory) -> Path:
    with pytest.MonkeyPatch.context() as patch:
        work = tmp_path_factory.mktemp("parts")
        patch.chdir(work)
        # This fixture runs before start_directory, and the tests also run in GitHub Actions.
        patch.delenv("GITHUB_ACTIONS", raising=False)
        at(patch, None)
        assert start(work / "one", "--max-rounds", "9", "--pause-after", "1") == 2
        assert go_on(work / "one", work / "two", "--pause-after", "2") == 2
        assert go_on(work / "two", work / "three", "--pause-after", "1") == 2
    return work / "three"


def moved(source: Path, tmp_path: Path, *, launch_output: bool = True) -> Path:
    root = tmp_path / "moved"
    shutil.copytree(source, root)
    if not launch_output:
        for path in [*root.rglob("*.stdout"), *root.rglob("*.stderr"), *root.rglob("*.csv")]:
            if ".snapshot." not in path.name:
                path.unlink()
    return root


@pytest.mark.parametrize("launch_output", [True, False])
def test_a_moved_directory_verifies_and_can_be_continued(
    three_parts: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, launch_output: bool
) -> None:
    root = moved(three_parts, tmp_path, launch_output=launch_output)
    monkeypatch.chdir(three_parts.parent)
    assert build_report(root) == build_report(three_parts)
    assert go_on(root, tmp_path / "last", "--pause-after", "1") == 2
    report = build_report(tmp_path / "last")
    assert isinstance(report, ContinuedReport)
    assert [part.rounds for part in report.parts] == [1, 3, 4, 5]
    whole = tmp_path / "whole" / "campaign"
    whole.parent.mkdir()
    assert start(whole, "--max-rounds", "9", "--pause-after", "5") == 2
    assert decisions(tmp_path / "last") == decisions(whole)


def exceed(root: Path) -> None:
    """The record and the summary agree on a cap that the launches do not keep."""
    edit_json(root / CONTINUED, lambda d: d.update(budget={"max_launches": "1"}))
    transcript = root / "verdict.txt"
    text = transcript.read_text()
    assert text.count('"max_launches": "2"') == 1
    transcript.write_text(text.replace('"max_launches": "2"', '"max_launches": "1"'))


def swap(root: Path) -> None:
    a, b, other = (root / name for name in ("earlier-001", "earlier-002", "other"))
    a.rename(other)
    b.rename(a)
    other.rename(b)


FORGERIES: dict[str, Callable[[Path], object]] = {
    "earlier transcript": lambda r: (r / "earlier-001/verdict.txt").write_text("PASS\n"),
    "earlier provenance": lambda r: edit_json(
        r / "earlier-001/provenance.json", lambda d: d.update(system="Other")
    ),
    "earlier manifest": lambda r: edit_json(
        r / "earlier-002/manifest.json", lambda d: d.update(stop_reason="cap")
    ),
    "missing part": lambda r: shutil.rmtree(r / "earlier-001"),
    "missing last part": lambda r: shutil.rmtree(r / "earlier-002"),
    "no parts": lambda r: [shutil.rmtree(p) for p in r.glob("earlier-*")],
    "missing file": lambda r: (r / "earlier-002/continued.json").unlink(),
    "file too many": lambda r: shutil.copy(r / CONTINUED, r / "earlier-001/continued.json"),
    "unknown file": lambda r: (r / "earlier-001/notes.txt").write_text("x"),
    "part too many": lambda r: shutil.copytree(r / "earlier-001", r / "earlier-004"),
    "other spelling": lambda r: (r / "earlier-001").rename(r / "earlier-0001"),
    "swapped parts": swap,
    "no link": lambda r: (r / CONTINUED).unlink(),
    "fewer rounds": lambda r: edit_json(r / CONTINUED, lambda d: d.update(rounds=2)),
    "more rounds": lambda r: edit_json(r / CONTINUED, lambda d: d.update(rounds=4)),
    "true as rounds": lambda r: edit_json(r / CONTINUED, lambda d: d.update(rounds=True)),
    "other digest": lambda r: edit_json(
        r / CONTINUED, lambda d: d.update(manifest_sha256="0" * 64)
    ),
    "smaller budget": lambda r: edit_json(r / CONTINUED, lambda d: d["budget"].update(x="1")),
    "other budget": lambda r: edit_json(
        r / CONTINUED, lambda d: d.update(budget={"max_launches": "1"})
    ),
    "budget exceeded": exceed,
    "extra key": lambda r: edit_json(r / CONTINUED, lambda d: d.update(note="x")),
    "carried exit": lambda r: (r / "round-001/baseline.exit").write_text("1\n"),
    "carried snapshot": lambda r: shutil.copy(
        r / "round-001/baseline.snapshot.csv", r / "round-001/candidate.snapshot.csv"
    ),
    "carried launch output": lambda r: (r / "round-002/baseline.stdout").write_text("x"),
    "added launch output": lambda r: (r / "round-002/notes.txt").write_text("x"),
}


@pytest.mark.parametrize("sealed", [False, True])
@pytest.mark.parametrize("name", FORGERIES)
def test_a_changed_part_is_refused(
    three_parts: Path, tmp_path: Path, name: str, sealed: bool
) -> None:
    """Also when the last manifest is written again: every part is bound to the next one."""
    root = moved(three_parts, tmp_path)
    FORGERIES[name](root)
    if sealed:
        reseal(root)
    with pytest.raises((ValueError, OSError)):
        verify_campaign(root)
    assert main(["change-report", str(root)]) == 3


def test_an_exceeded_budget_is_the_reason(three_parts: Path, tmp_path: Path) -> None:
    root = moved(three_parts, tmp_path)
    exceed(root)
    reseal(root)
    with pytest.raises(ValueError, match="launch cap exceeded"):
        verify_campaign(root)


def test_a_part_that_did_not_pause_is_refused(three_parts: Path, tmp_path: Path) -> None:
    """A finished campaign cannot be passed off as a paused one."""
    done, root = tmp_path / "done", moved(three_parts, tmp_path)
    assert start(done, "--max-rounds", "4", *V2) == 2
    shutil.rmtree(root)
    shutil.copytree(done, root)
    text = (root / "verdict.txt").read_bytes()
    (root / "earlier-001").mkdir()
    for name in ("manifest.json", "verdict.txt", "provenance.json"):
        shutil.copy(root / name, root / "earlier-001" / name)
    link = Continuation(hash_bytes((root / "manifest.json").read_bytes()), 4, {})
    (root / CONTINUED).write_text(link.encode())
    assert text == (root / "verdict.txt").read_bytes()
    reseal(root)
    with pytest.raises(ValueError, match="did not pause"):
        verify_campaign(root)


def released(name: str, root: Path) -> dict[str, Any]:
    """Write a stored campaign of ARCI 3.13.0 and return what is stored about it."""
    path = Path(__file__).with_name("test_continue_campaign_released.json")
    stored = json.loads(path.read_bytes())
    assert stored["arci_version"] == "3.13.0"
    campaign: dict[str, Any] = stored["campaigns"][name]
    for file, text in campaign["files"].items():
        (root / file).parent.mkdir(parents=True, exist_ok=True)
        (root / file).write_bytes(text.encode())
    return campaign


def json_report(root: Path, path: Path) -> dict[str, Any]:
    main(["change-report", str(root), "--json", str(path)])
    return json.loads(path.read_bytes())


@pytest.mark.skipif(os.name != "posix", reason="the stored campaigns have POSIX paths")
def test_a_paused_campaign_of_a_released_version(tmp_path: Path) -> None:
    one, two = tmp_path / "one", tmp_path / "two"
    stored = released("paused", one)
    assert "--resume" not in (one / "verdict.txt").read_text()
    assert json_report(one, tmp_path / "one.json") == stored["report"]
    assert go_on(one, two) == 1
    report = build_report(two)
    assert isinstance(report, ContinuedReport)
    assert report.parts[0].rounds == 1 and report.rounds > 1
    text = (two / "verdict.txt").read_text()
    assert "Warning: finished rounds used ARCI 3.13.0" in text or __version__ == "3.13.0"


@pytest.mark.skipif(os.name != "posix", reason="the stored campaigns have POSIX paths")
def test_the_files_of_a_released_version(tmp_path: Path) -> None:
    """The same command writes what 3.13.0 wrote, with the lines of record 0046 added."""
    old, new = tmp_path / "old", tmp_path / "new"
    stored = released("block", old)
    assert main([*stored["argv"], "--out-dir", str(new)]) == stored["exit"] == 1
    before, after = files(old), files(new)
    assert before.keys() == after.keys()
    volatile = {"verdict.txt", "provenance.json", "manifest.json"}
    volatile |= {name for name in before if name.endswith("/decision.json")}
    assert {n: d for n, d in before.items() if n not in volatile} == {
        n: d for n, d in after.items() if n not in volatile
    }
    assert decisions(old) == decisions(new)

    lines, more = verdict_text(old), verdict_text(new)
    at_line = more.index("Look at these tasks first:")
    assert more[:at_line] + more[at_line + 5 :] == lines
    assert more[at_line + 1 : at_line + 4] == [
        f"  {task}: 2 losses, 0 wins" for task in ("t0", "t1", "t2")
    ]

    provenance = [json.loads(files["provenance.json"]) for files in (before, after)]
    assert provenance[0].keys() == provenance[1].keys()
    assert provenance[0]["template_sha256"] == provenance[1]["template_sha256"]
    manifests = [json.loads(files["manifest.json"]) for files in (before, after)]
    for manifest in manifests:
        manifest["files"] = [
            e if e["path"] not in volatile else e["path"] for e in manifest["files"]
        ]
    assert manifests[0] == manifests[1]

    # The report of the stored campaign is what 3.13.0 wrote, and the new one differs in nothing
    # but the seals, the minutes and the provenance.
    reports = [json_report(old, tmp_path / "old.json"), json_report(new, tmp_path / "new.json")]
    assert reports[0] == stored["report"]
    for report in reports:
        report["budget"].pop("elapsed_minutes")
        report.pop("provenance")
    assert reports[0] == reports[1]


# --- what to do next ---------------------------------------------------------------------


def steps(root: Path, capsys: Capture, *options: str) -> tuple[str, str]:
    """The same lines in the transcript and in the report."""
    capsys.readouterr()
    main(["change-report", str(root), *options])
    return (root / "verdict.txt").read_text(), capsys.readouterr().out


def test_a_block_names_the_tasks(tmp_path: Path, capsys: Capture) -> None:
    root = tmp_path / "campaign"
    options = ("--critical", "task-1", "--critical", "task-3", "--floor", "1/2")
    assert start(root, *options, "--margin", "1/2", "--max-rounds", "30", n=4) == 1
    text, out = steps(root, capsys)
    for line in (
        "Look at these tasks first:",
        "A task in this list did not necessarily get worse.",
    ):
        assert line in text and line in out
    first, second = "15 losses, 0 wins, critical task over its limit", "15 losses, 0 wins"
    assert f"  task-1: {first}\n  task-0: {second}\n" in text
    assert f"- task-1: {first}\n- task-0: {second}\n" in out
    text, out = steps(root, capsys, "--redact-task-ids")
    assert first in out and "task-1:" not in out and "task-0:" not in out


@pytest.mark.parametrize(
    ("tasks", "last"),
    [
        (1, "  t0: 7 losses, 0 wins"),
        (3, "A task in this list did not necessarily get worse."),
        (4, "The other tasks count too. A task in this list did not necessarily get worse."),
    ],
)
def test_a_block_speaks_of_other_tasks_only_if_there_are_some(tasks: int, last: str) -> None:
    counts = [(f"t{i}", 7, 0) for i in range(tasks)]
    assert terminal(next_steps(Standing(Verdict.BLOCK, 7, 20, counts), str))[-1] == last


def test_a_block_by_the_floor_alone() -> None:
    """A task that both versions fail has no loss, so the losses do not say where to look first."""
    standing = Standing(Verdict.BLOCK, 2, 20, [("t0", 0, 0), ("t1", 2, 0)], floor=True)
    first, second, *_ = terminal(next_steps(standing, str))
    assert "below your floor" in first and first.endswith("of each round show them.")
    assert second == "These tasks lost against the old version:"


def test_no_evaluated_round(tmp_path: Path, capsys: Capture) -> None:
    root = tmp_path / "campaign"
    assert start(root, "--max-rounds", "9", "--max-launches", "2") == 2
    for shown in steps(root, capsys):
        assert NO_ROUND in shown


def test_amounts_are_decimals() -> None:
    cost = Fraction("0.011893360000000002")
    for value, shown in (
        (2 * cost, "0.0238"),
        (Fraction(6), "6"),
        (Fraction(1, 10**7), "0.0000001"),
    ):
        assert usd(value) == shown and Fraction(shown) >= value
    for cap, option in (("1/50", "0.0238"), ("1/20", "0.05"), ("15/2", "7.5"), ("100", "100")):
        pause = Pause({"max_minutes": "15/2", "max_cost_usd": cap}, largest=cost)
        lines = terminal(
            next_steps(Standing(Verdict.INCONCLUSIVE, 1, 9, [("t0", 1, 0)], pause=pause), str)
        )
        assert lines[1].endswith(f" --max-minutes 7.5 --max-cost-usd {option}")
        assert ("One more round may cost 0.0238 USD" in lines[2]) == (cap == "1/50")
    third = Pause({"max_minutes": "1/3"})
    lines = terminal(next_steps(Standing(Verdict.INCONCLUSIVE, 1, 9, [], pause=third), str))
    assert lines[1].endswith(" --max-minutes 1/3")


def test_the_report_gives_no_path_and_no_hidden_name(
    three_parts: Path, tmp_path: Path, capsys: Capture
) -> None:
    root = tmp_path / "private-place"
    shutil.copytree(three_parts, root)
    copies = tmp_path / "report.json", tmp_path / "report.md"
    paths = ["--json", str(copies[0]), "--markdown", str(copies[1])]
    assert main(["change-report", str(root), "--redact-task-ids", *paths]) == 2
    written = [path.read_text() for path in copies]
    assert "arci check-change --resume DIR --pause-after 1" in written[1]
    for text in written:
        for hidden in ("private-place", str(three_parts.parent), "fake_command", 'task-0"'):
            assert hidden not in text
        assert "earlier-0" not in text and "cd " not in text


def test_the_cap_and_github_actions(
    tmp_path: Path, capsys: Capture, monkeypatch: pytest.MonkeyPatch
) -> None:
    chance = "its own chance of a wrong verdict"
    for ci in (False, True):
        if ci:
            monkeypatch.setenv("GITHUB_ACTIONS", "true")
            monkeypatch.setenv("GITHUB_RUN_ID", "1")
        cap, pause = tmp_path / f"cap-{ci}", tmp_path / f"pause-{ci}"
        assert start(cap, "--max-rounds", "4", *V2) == 2
        for shown in steps(cap, capsys):
            assert "All 4 registered rounds are used" in shown and chance in shown
            assert "--max-rounds 12" in shown and ("--pause-after" in shown) != ci
        assert start(pause, "--max-rounds", "4", "--pause-after", "1") == 2
        for shown in steps(pause, capsys):
            assert "Paused after 1 of 4 registered rounds." in shown
            assert ("The GitHub Action cannot continue a campaign." in shown) == ci
            assert ("--pause-after 1" in shown) != ci and (chance in shown) == ci


def test_the_lines_change_nothing_else(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Without the lines of this record a campaign has the same files, byte for byte."""
    for options in ((), ("--rule", "interval", "--max-rounds", "8")):
        root = tmp_path / "campaign"
        found: list[dict[str, bytes]] = []
        for silent in (False, True):
            with monkeypatch.context() as patch:
                if silent:
                    patch.setattr("arci.change.next_steps", lambda *_: [])  # pyright: ignore[reportUnknownLambdaType]
                assert start(root, *options, b="lose8") == 1
            found.append(files(root))
            shutil.rmtree(root)
        shown, plain = found
        with_lines, without = (f.pop("verdict.txt").decode().splitlines() for f in found)
        for volatile in ("manifest.json", "provenance.json"):
            assert (shown.pop(volatile, None) is None) == (plain.pop(volatile, None) is None)
        assert shown == plain
        rest = iter(with_lines)
        # The digest line and the elapsed minutes differ in every run.
        stable = [s for s in without if not re.match("Budget summary|[0-9a-f]{64}$", s)]
        assert all(line in rest for line in stable)
        assert len(with_lines) - len(without) == 5


def test_a_start_directory_that_is_gone(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Only the printed command needs it, so it cannot cost the verdict."""

    def gone() -> str:
        raise FileNotFoundError(2, "No such file or directory")

    standing = change._standing  # pyright: ignore[reportPrivateUsage]

    def without(*args: Any, **kwargs: Any) -> object:
        with monkeypatch.context() as patch:
            patch.setattr(os, "getcwd", gone)
            return standing(*args, **kwargs)

    monkeypatch.setattr(change, "_standing", without)
    root = tmp_path / "campaign"
    assert start(root, "--max-rounds", "9", "--pause-after", "1") == 2
    assert (
        "  arci check-change --resume DIR --pause-after 1\n" in (root / "verdict.txt").read_text()
    )
    assert build_report(root).rounds == 1


def test_other_files_of_a_command_may_be_named_earlier(tmp_path: Path) -> None:
    """Only earlier-NNN is reserved. A launch may leave its own notes in the campaign."""
    script = tmp_path / "agent.py"
    script.write_text(
        "import sys\nfrom pathlib import Path\nout = Path(sys.argv[1])\n"
        "(out.parents[1] / 'earlier-notes.txt').write_text('x')\n"
        "out.write_text('task_id,outcome\\n' + ''.join(f't{i},pass\\n' for i in range(6)))\n"
    )
    cmd = shlex.join([sys.executable, str(script), "{out}"])
    one, two = tmp_path / "one", tmp_path / "two"
    options = ("--format", "csv", "--max-rounds", "20", "--pause-after", "1", "--out-dir", str(one))
    assert main(["check-change", "--baseline", cmd, "--candidate", cmd, *options]) == 2
    assert (one / "earlier-notes.txt").exists() and build_report(one).rounds == 1
    assert go_on(one, two, "--pause-after", "1") == 2
    assert build_report(two).rounds == 2
    warning = "These files are not in the new directory: earlier-notes.txt."
    assert warning in (two / "verdict.txt").read_text()


def test_no_option_leaves_no_new_file(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert start(root, "--max-rounds", "4", *V2) == 2
    assert CONTINUED not in files(root) and not list(root.glob("earlier-*"))
    report = build_report(root)
    assert report.schema == "arci-change-report/1" and "parts" not in vars(report)


@pytest.mark.parametrize(
    "change",
    [
        {"rounds": True},
        {"rounds": 0},
        {"rounds": "1"},
        {"schema": "arci-continuation/2"},
        {"budget": {"max_launches": 4}},
        {"budget": []},
    ],
)
def test_a_malformed_link_is_refused(change: dict[str, object]) -> None:
    good = Continuation("a" * 64, 1, {"max_launches": "4"})
    assert Continuation.decode(good.encode().encode()) == good
    doc = {**json.loads(good.encode()), **change}
    with pytest.raises(ValueError):
        Continuation.decode((json.dumps(doc, indent=2) + "\n").encode())


@pytest.mark.parametrize("gains", [0, 1, 2])
def test_both_task_lists_use_the_same_words(gains: int) -> None:
    assert f"  t0: {counted(40, gains)}" in warning_lines([("t0", 40, gains)], 42)
    assert counted(1, gains).startswith("1 loss, ")
