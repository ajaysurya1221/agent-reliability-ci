"""arci check-change --rule random-cases with real commands, from the plan to the verdict."""

from __future__ import annotations

import json
import os
import shlex
import signal
import subprocess
import sys
import time
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest

from arci.case_campaign import CaseCourse, _plain_files  # pyright: ignore[reportPrivateUsage]
from arci.case_replay import load_random_cases
from arci.cli import main

FAKE = Path(__file__).with_name("fake_agent.py")
ROOT = Path(__file__).parents[3]


def command(version: str, fmt: str = "csv", tasks: int = 12, mode: str = "plain") -> str:
    parts = [sys.executable, "-S", str(FAKE), version, fmt, str(tasks), mode]
    return f"{shlex.join(parts)} {{out}}"


def arguments(
    out: Path, new: str = "old", *more: str, fmt: str = "csv", tasks: int = 12, mode: str = "plain"
) -> list[str]:
    """--margin 1/4 needs few pairs."""
    return [
        "check-change",
        *("--rule", "random-cases", "--format", fmt, "--margin", "1/4", "--out-dir", str(out)),
        *("--baseline", command("old", fmt, tasks, mode)),
        *("--candidate", command(new, fmt, tasks, mode)),
        *more,
    ]


def same_seed(size: int) -> str:
    return "2c" * size


def log(out: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in (out / "pairs.jsonl").read_text().splitlines()]


@pytest.fixture(autouse=True)
def _place(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)


# --- whole campaigns


@pytest.mark.parametrize(
    ("new", "fmt", "at_once", "code"),
    [("old", "csv", "1", 0), ("old", "jsonl", "4", 0), ("new", "csv", "4", 1)],
)
def test_a_campaign_ends_with_the_right_verdict(
    new: str,
    fmt: str,
    at_once: str,
    code: int,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("arci.change_random_cases.secrets.token_hex", same_seed)
    out = tmp_path / "campaign"
    assert main(arguments(out, new, "--pairs-at-once", at_once, fmt=fmt)) == code
    text = capsys.readouterr().out
    verdict = ("PASS", "BLOCK")[code]
    assert f"VERDICT: {verdict} (exit {code})" in text
    assert "ARCI draws the task at random, and a coin decides which version runs first." in text
    rows = log(out)
    assert [row["pair"] for row in rows] == list(range(1, len(rows) + 1))
    assert {row["first"] for row in rows} == {"baseline", "candidate"}
    for row in rows:
        folder = out / "pairs" / f"{row['pair']:05d}"
        times = {
            arm: json.loads((folder / f"{arm}.{fmt}.times").read_text())
            for arm in ("baseline", "candidate")
        }
        second = "candidate" if row["first"] == "baseline" else "baseline"
        assert times[row["first"]][1] < times[second][0]  # one after the other
        for arm in times:
            assert row["task"] in (folder / f"{arm}.{fmt}").read_text()
    if new == "new":
        assert "Tasks that failed more often with the new version:" in text
        assert "the new version 0 of" in text
    launches = 3 + 2 * len(rows)
    assert f'"launches": {launches}' in text
    decision = json.loads((out / "decision.json").read_text())
    assert (decision["verdict"], decision["pairs"]) == (verdict, len(rows))
    assert main(["change-report", str(out)]) == code


def test_the_order_in_which_pairs_end_changes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The same draws, once with the first pairs of each group ending last."""
    monkeypatch.setattr("arci.change_random_cases.secrets.token_hex", same_seed)
    for name, mode in (("plain", "plain"), ("late", "late-first")):
        assert main(arguments(tmp_path / name, "new", "--pairs-at-once", "4", mode=mode)) == 1
    plain, late = tmp_path / "plain", tmp_path / "late"
    ends = [
        json.loads((late / "pairs" / f"{n:05d}" / "candidate.csv.times").read_text())[1]
        for n in (2, 5)
    ]
    assert ends[0] > ends[1]
    for name in ("rule.yaml", "pairs.jsonl", "decision.json"):
        assert (plain / name).read_bytes() == (late / name).read_bytes()


def test_one_task_never_runs_twice_at_the_same_time(tmp_path: Path) -> None:
    out = tmp_path / "campaign"
    assert main(arguments(out, "old", "--pairs-at-once", "6", tasks=2, mode="late-first")) == 0
    spans: dict[str, list[tuple[float, float]]] = {}
    for row in log(out):
        folder = out / "pairs" / f"{row['pair']:05d}"
        times = [
            json.loads((folder / f"{arm}.csv.times").read_text())
            for arm in ("baseline", "candidate")
        ]
        spans.setdefault(row["task"], []).append(
            (min(t[0] for t in times), max(t[1] for t in times))
        )
    for each in spans.values():
        each.sort()
        assert all(a[1] <= b[0] for a, b in pairwise(each))
    both = [(a, b) for a in spans["task-00"] for b in spans["task-01"]]
    assert any(a[0] < b[1] and b[0] < a[1] for a, b in both)  # other tasks do overlap


def test_the_plan_alone_starts_no_pair(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "plan"
    assert main(arguments(out, "new", "--plan-only", "--max-pairs", "77")) == 0
    text = capsys.readouterr().out
    assert "at most 77 pairs" in text
    assert "VERDICT" not in text
    assert (out / "rule.yaml").is_file()
    assert not (out / "pairs").exists()
    assert main(["change-report", str(out)]) == 3


def test_old_results_only_save_pairs(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    results = ("pass", "pass", "pass", "fail")
    rows = "".join(f"task-{i:02d},{r},{o}\n" for i in range(14) for r, o in enumerate(results, 1))
    old = tmp_path / "old.csv"
    old.write_text("task_id,round,outcome\n" + rows)
    out = tmp_path / "campaign"
    assert main(arguments(out, "old", "--old-results", str(old), str(old))) == 0
    text = capsys.readouterr().out
    assert "Old results: 96 results from 2 files used. 2 other tasks in them ignored." in text
    rule = load_random_cases((out / "rule.yaml").read_bytes())
    assert rule is not None
    assert rule.old_results == [(7, 9)] * 12  # 6 of 8 in the files and 1 of 1 in the first run
    assert (out / "old-results" / "002.csv").read_bytes() == old.read_bytes()
    assert main(["change-report", str(out)]) == 0


def test_a_time_budget_ends_without_a_verdict(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "campaign"
    assert main(arguments(out, "old", "--max-minutes", "0")) == 2
    text = capsys.readouterr().out
    assert "stopped by budget: minutes" in text
    assert "INCONCLUSIVE: after 0 pairs" in text
    assert main(["change-report", str(out)]) == 2


def test_all_pairs_used_is_inconclusive(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Half of the tasks are broken and the margin is a half: nothing to decide.

    A loss right at the margin may still end in PASS, by chance in about 1 of 375 campaigns. So the
    draws are fixed.
    """
    monkeypatch.setattr("arci.change_random_cases.secrets.token_hex", same_seed)
    out = tmp_path / "campaign"
    args = arguments(out, "new", "--max-pairs", "25", "--pairs-at-once", "4")
    args[args.index("--margin") + 1] = "1/2"
    assert main(args) == 2
    text = capsys.readouterr().out
    assert "A new campaign can register more pairs with --max-pairs." in text
    assert len(log(out)) == 25
    assert main(["change-report", str(out)]) == 2


# --- what can go wrong


@pytest.mark.parametrize(
    ("mode", "reasons"),
    [
        ("runs-all", ["ran 12 other tasks, although ARCI asked for one task", "ARCI_CHANGE_CASE"]),
        ("crash", ["The first pair gave no usable result", "exit 7", "pairs/00001/"]),
        ("empty", ["The first pair gave no usable result", "unreadable result file"]),
        ("no-file", ["The first pair gave no usable result", "no result file"]),
        ("other", ["pairs/00003/", "although ARCI asked for one task", "an earlier run in place"]),
        ("outage", ["An outage would look like two versions that never differ"]),
        ("crash-then-other", ["  pairs/00002/baseline: exit 7", "pairs/00003/", "one task"]),
        ("left-out", ["2 of 12 tasks had no pass and no fail in the first run: task-00, task-01"]),
        ("bad-name", [r"the task id 'task-00\\x00x\\\\y' cannot stand in ARCI_CHANGE_CASE"]),
    ],
)
def test_a_wrong_command_ends_in_an_error(
    mode: str, reasons: list[str], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "campaign"
    # A small margin, so that no verdict comes before the fault.
    args = arguments(out, "old", mode=mode)
    args[args.index("--margin") + 1] = "1/10"
    assert main(args) == 3
    text = capsys.readouterr().out
    assert text.count("VERDICT: ERROR (exit 3)") == 1
    for reason in reasons:
        assert reason in text
    assert main(["change-report", str(out)]) == 3
    assert "## VERDICT: ERROR (exit 3)" in capsys.readouterr().out


def test_a_result_that_changes_later_ends_in_an_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "campaign"
    assert main(arguments(out, "old", mode="overwrite")) == 3
    assert "results changed" in capsys.readouterr().out
    assert main(["change-report", str(out)]) == 3  # these records cannot be verified
    assert "verification failed" in capsys.readouterr().err


def test_a_changed_log_ends_in_an_error(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "campaign"
    assert main(arguments(out, "old", mode="edit-log")) == 3
    assert "the log of the pairs changed" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("mode", "reason"),
    [
        ("deletes", "a later command removed or replaced the result file"),
        ("links", "latest-old.log is a link or another special file"),
        ("backslash", "\\xe9.txt has a backslash in its name"),
    ],
)
def test_what_spoils_the_folder_is_found_at_once(
    mode: str, reason: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Otherwise all pairs would run first, and then the campaign would fail."""
    out = tmp_path / "campaign"
    assert main(arguments(out, "old", mode=mode)) == 3
    text = capsys.readouterr().out
    assert reason in text
    assert "pairs/00002/" in text
    assert sorted(path.name for path in (out / "pairs").iterdir()) == ["00001", "00002"]


def test_a_link_from_the_set_up_check_is_found_before_the_first_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "campaign"
    assert main(arguments(out, "old", mode="links-at-once")) == 3
    assert "latest-old.log is a link or another special file" in capsys.readouterr().out
    assert not (out / "discovery").exists()


@pytest.mark.parametrize("kind", ["file", "folder"])
def test_what_arci_cannot_read_is_found_at_once(
    kind: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Such as files of root from a container. Root may read all, so the refusal is made up."""
    locked = tmp_path / "pair" / "private"
    locked.mkdir(parents=True)
    if kind == "file":
        locked = locked / "key"
        locked.touch()
    _plain_files(tmp_path / "pair")
    name = "open" if kind == "file" else "scandir"
    place = Path if kind == "file" else os
    real = getattr(place, name)

    def refuse(path: Any, *more: Any) -> Any:
        if Path(path) == locked:
            raise PermissionError(13, "Permission denied", str(path))
        return real(path, *more)

    monkeypatch.setattr(place, name, refuse)
    with pytest.raises(ValueError, match=f"cannot read {locked}: Permission denied.*--user"):
        _plain_files(tmp_path / "pair")


@pytest.mark.parametrize(
    ("mode", "seconds", "reasons"),
    [
        ("slow-check", "0.5", ["still ran after 0 seconds", "Then use a larger --timeout-seconds"]),
        ("slow-first", "1", ["discovery/baseline: timeout", "The first run has all tasks and may"]),
    ],
)
def test_a_time_limit_before_the_first_pair(
    mode: str,
    seconds: str,
    reasons: list[str],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("arci.case_campaign._FIRST_RUN", 1)
    out = tmp_path / "campaign"
    assert main(arguments(out, "old", "--timeout-seconds", seconds, mode=mode)) == 3
    text = capsys.readouterr().out
    for reason in reasons:
        assert reason in text
    assert not (out / "pairs").exists()


def test_a_file_that_was_cut_off_costs_its_pair_and_no_more(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """In the set-up check, in the third pair and in an old result."""
    out, old = tmp_path / "campaign", tmp_path / "old.csv"
    old.write_text('task_id,outcome\ntask-00,"pass')
    good = tmp_path / "good.csv"
    good.write_text("task_id,outcome\ntask-01,pass\n")
    more = ["--old-results", str(old), str(good)]
    assert main(arguments(out, "old", *more, mode="open-quote")) == 0
    text = capsys.readouterr().out
    assert f"Old results: {old} left out, ARCI cannot read it: " in text
    assert "Old results: 1 results from 1 files used." in text
    assert [path.name for path in (out / "old-results").iterdir()] == ["001.csv"]
    assert "with 1 errored pair." in text
    assert "pairs/00003/candidate: unreadable result file" in text
    assert main(["change-report", str(out)]) == 0
    capsys.readouterr()
    assert main(arguments(tmp_path / "second", "old", *more[:2])) == 3
    assert "--old-results has no result of a task of this suite" in capsys.readouterr().out


@pytest.mark.parametrize("mode", ["crash-once", "hang-once"])
def test_a_lost_pair_is_counted_and_the_campaign_goes_on(
    mode: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "campaign"
    assert main(arguments(out, "new", "--timeout-seconds", "1.5", mode=mode)) == 1
    text = capsys.readouterr().out
    second = log(out)[1]
    if mode == "hang-once":
        assert second["candidate"]["timed_out"]
        assert second["candidate"]["sha256"] is None
        assert "pairs/00002/candidate: time limit" in text
        assert not survivors(out)
    else:
        assert second["baseline"]["exit"] == second["candidate"]["exit"] == 7
    assert "with 1 errored pair." in text
    assert main(["change-report", str(out)]) == 1
    assert "### Launches without a usable result" in capsys.readouterr().out


def survivors(out: Path) -> list[str]:
    """Commands of this campaign that still run. GNU readline sets COLUMNS=80, so ps needs -ww."""
    found = subprocess.run(["ps", "-wweo", "args"], capture_output=True, text=True, check=True)
    return [line for line in found.stdout.splitlines() if str(out) in line and "-ISc" in line]


def test_ctrl_c_stops_every_command(tmp_path: Path) -> None:
    out = tmp_path / "campaign"
    args = arguments(out, "old", "--pairs-at-once", "4", mode="hang")
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    process = subprocess.Popen(
        [sys.executable, "-m", "arci.cli", *args], stdout=subprocess.PIPE, text=True, env=env
    )
    deadline = time.monotonic() + 30
    while not survivors(out):
        assert time.monotonic() < deadline
        time.sleep(0.05)
    process.send_signal(signal.SIGINT)
    text, _ = process.communicate(timeout=30)
    assert process.returncode == 130
    assert "ERROR: the campaign was cancelled, so there is no verdict." in text
    assert not survivors(out)
    assert main(["change-report", str(out)]) == 3


def three_run(out: Path, args: list[str]) -> subprocess.Popen[str]:
    """A campaign in which three commands of the second group run."""
    # Two pairs with one task would run after each other. This seed draws three tasks.
    code = (
        "import sys\nimport arci.change_random_cases as rule\nfrom arci.cli import main\n"
        "rule.secrets.token_hex = lambda size: '05' * size\nsys.exit(main(sys.argv[1:]))\n"
    )
    process = subprocess.Popen(
        [sys.executable, "-c", code, *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
    )
    deadline = time.monotonic() + 30
    while len(list(out.glob("pairs/*/*.runs"))) < 3:
        assert time.monotonic() < deadline
        time.sleep(0.05)
    return process


def behind_a_shell(args: list[str]) -> list[str]:
    """The shell ends at once after a SIGTERM, and what it has started goes on."""
    return [f"sh -c {shlex.quote(a + '; exit $?')}" if a.endswith("{out}") else a for a in args]


@pytest.mark.parametrize("shell", [False, True])
def test_ctrl_c_gives_a_container_time_to_stop(shell: bool, tmp_path: Path) -> None:
    out = tmp_path / "campaign"
    args = arguments(out, "old", "--pairs-at-once", "3", mode="container")
    process = three_run(out, behind_a_shell(args) if shell else args)
    process.send_signal(signal.SIGINT)
    text, _ = process.communicate(timeout=30)
    assert process.returncode == 130
    assert len(list(out.glob("pairs/*/*.stopped"))) == 3
    # Three before the pairs, two in the first pair and three that ran. The other three never began.
    assert '"launches": 8' in text


def test_a_time_limit_gives_a_container_behind_a_shell_time_to_stop(tmp_path: Path) -> None:
    out = tmp_path / "campaign"
    args = arguments(out, "old", "--timeout-seconds", "1", mode="container")
    assert main(behind_a_shell(args)) == 3  # three lost pairs in a row
    ran = len(list(out.glob("pairs/*/*.runs")))
    assert ran == len(list(out.glob("pairs/*/*.stopped"))) == 6


def test_a_second_signal_ends_the_wait(tmp_path: Path) -> None:
    """A CI service kills ARCI soon after it. Then these commands would go on without ARCI."""
    out = tmp_path / "campaign"
    process = three_run(out, arguments(out, "old", "--pairs-at-once", "3", mode="stubborn"))
    process.send_signal(signal.SIGINT)
    assert process.stderr
    line = process.stderr.readline()
    assert line == (
        "arci check-change: waiting up to 10 seconds until the running commands have stopped. "
        "Ctrl-C ends the wait.\n"
    )
    process.send_signal(signal.SIGTERM)
    begun = time.monotonic()
    process.communicate(timeout=30)
    assert time.monotonic() - begun < 6
    assert process.returncode == 130
    assert (out / "manifest.json").is_file()
    found = subprocess.run(["ps", "-wweo", "args"], capture_output=True, text=True, check=True)
    assert not [line for line in found.stdout.splitlines() if str(out) in line]


# --- refused before anything runs


@pytest.mark.parametrize(
    ("more", "reason"),
    [
        (["--max-rounds", "9"], "It has pairs and no rounds: use --max-pairs."),
        (["--max-launches", "9"], "Each pair is two launches: use --max-pairs."),
        (["--against", "main"], "Prepare the old version in a second folder"),
        (["--pause-after", "9"], "--pause-after"),
        (["--floor", "1/2"], "--floor"),
        (["--critical", "x"], "--critical"),
        (["--cluster", "round"], "--cluster"),
        (["--max-pairs", "0"], "--max-pairs must be from 1 to 20000"),
        (["--max-pairs", "20001"], "--max-pairs must be from 1 to 20000"),
        (["--pairs-at-once", "65"], "--pairs-at-once must be from 1 to 64"),
        (["--max-pairs", "5"], "cannot reach PASS even if both versions always agree"),
        (["--old-results", "missing.csv"], "missing.csv"),
        (["--margin", "0.1"], "--margin: expected a positive rational n/d. Write it as a fraction"),
        (["--margin", "2/20"], "--margin: rational must be in lowest terms"),
    ],
)
def test_options_that_do_not_fit_are_refused(
    more: list[str], reason: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    args = arguments(tmp_path / "campaign", "old")
    if more[0] == "--margin":
        place = args.index("--margin")
        args[place : place + 2] = []
    assert main([*args, *more]) == 3
    seen = capsys.readouterr()
    assert reason in seen.out + seen.err


@pytest.mark.parametrize("fmt", ["promptfoo", "claude-plugin-eval"])
def test_formats_that_run_all_tasks_are_refused(
    fmt: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    args = arguments(tmp_path / "campaign")
    args[args.index("--format") + 1] = fmt
    assert main(args) == 3
    seen = capsys.readouterr()
    assert "It takes junit, csv and jsonl" in seen.out + seen.err


@pytest.mark.parametrize(
    "rule", [None, "interval", "case-history", "random-order", "low-disagreement"]
)
@pytest.mark.parametrize(
    "more", [["--max-pairs", "50"], ["--pairs-at-once", "2"], ["--old-results", "x.csv"]]
)
def test_the_options_belong_to_this_rule(
    more: list[str], rule: str | None, capsys: pytest.CaptureFixture[str]
) -> None:
    args = ["check-change", "--baseline", "true {out}", "--candidate", "true {out}", *more]
    args += ["--rule", rule] if rule else []
    assert main(args) == 3
    seen = capsys.readouterr()
    assert f"{more[0]} can only be used with --rule random-cases" in seen.out + seen.err


def test_the_other_rules_do_not_load_this_one(tmp_path: Path) -> None:
    code = (
        "import sys\nfrom arci.cli import main\n"
        "code = main(sys.argv[1:])\n"
        "print(sorted(m for m in sys.modules if m.startswith('arci.') and "
        "m.split('.')[1] in ('case_campaign', 'case_bets', 'change_random_cases')))\n"
    )
    args = arguments(tmp_path / "campaign", "old", "--plan-only")
    place = args.index("--rule")
    plain = args[:place] + args[place + 2 :]
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    seen = [
        subprocess.run(
            [sys.executable, "-c", code, *given], capture_output=True, text=True, env=env
        )
        for given in (plain, arguments(tmp_path / "other", "old", "--plan-only"))
    ]
    assert seen[0].stdout.splitlines()[-1] == "[]", seen[0].stderr
    assert "case_bets" in seen[1].stdout.splitlines()[-1], seen[1].stderr


def test_other_commands_name_the_right_place(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "plan"
    assert main(arguments(out, "old", "--plan-only")) == 0
    saved = str(out / "discovery" / "baseline.csv")
    rule = str(out / "rule.yaml")
    assert main(["verdict", rule, "--baseline", saved, "--candidate", saved]) == 3
    seen = capsys.readouterr()
    assert "It cannot judge saved results" in seen.out + seen.err
    assert main(["plan", "change", "--pilot", str(out)]) == 3
    seen = capsys.readouterr()
    assert "not available for the random-cases rule" in seen.out + seen.err


def test_the_refused_plan_offers_more_pairs_only_if_there_are_more(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(arguments(tmp_path / "few", "old", "--max-pairs", "5")) == 3
    assert "Use more pairs or a larger margin" in capsys.readouterr().out
    small = ["--margin", "1/9999", "--max-pairs", "20000"]
    args = arguments(tmp_path / "most", "old", *small)
    assert main(args) == 3
    out = capsys.readouterr().out
    assert "both versions always agree. Use a larger margin" in out and "more pairs" not in out


def test_a_campaign_cannot_be_continued(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "campaign"
    assert main(arguments(out, "old", "--max-minutes", "0.0001")) == 2
    assert "VERDICT: INCONCLUSIVE" in capsys.readouterr().out
    before = {path: path.read_bytes() for path in out.rglob("*") if path.is_file()}
    assert main(["check-change", "--resume", str(out)]) == 3
    seen = capsys.readouterr()
    assert "a campaign with --rule random-cases cannot be continued" in seen.out + seen.err
    assert before == {path: path.read_bytes() for path in out.rglob("*") if path.is_file()}


def test_many_files_take_one_line() -> None:
    lines = ["  a.txt", *(f"  old-results/{n:03d}.csv" for n in range(1, 4)), "  pairs/00001/b"]
    course = CaseCourse(None)
    one = "  old-results/001.csv to old-results/003.csv: 3 files"
    assert course.index(lines) == ["  a.txt", "  pairs/00001/b", one]
    lines = ["  old-results/001.csv", "  pairs/00001/b", "  pairs/00002/b", "  z.txt"]
    assert course.index(lines) == [
        "  old-results/001.csv",
        "  z.txt",
        "  pairs/00001 to pairs/00002: 2 files",
    ]


def test_a_suite_in_which_nothing_passes_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    args = arguments(tmp_path / "campaign", tasks=1)
    args[args.index("--baseline") + 1] = command("new", tasks=1)
    assert main(args) == 3
    assert "no task passed with the old version" in capsys.readouterr().out
