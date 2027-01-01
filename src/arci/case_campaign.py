"""arci check-change --rule random-cases: a campaign of single runs, one drawn task at a time.

docs/design/0054-random-cases-rule.md has the reasons. The folder of a campaign holds discovery/ and
the registration as for every rule, then pairs/00001 and so on with the output of the commands,
pairs.jsonl with one line for each pair, and one decision.json at the end.
"""

from __future__ import annotations

import json
import os
import stat
import time
from collections import Counter
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import cast

import yaml

from arci.case_launches import Ended, Launch, run_group
from arci.case_log import (
    ARMS,
    SUFFIX,
    CaseFormat,
    CaseLog,
    Copies,
    Lost,
    OtherTasks,
    Repeated,
    Run,
    pair_folder,
    read_rows,
)
from arci.case_replay import load_random_cases
from arci.case_text import conditions, plan_lines, progress, render
from arci.change import Campaign, CapturedResult, LaunchCancelled, require_exit_observer
from arci.change_against import Place
from arci.change_command import fill_out
from arci.change_random_cases import (
    MAX_PAIRS,
    MOST_AT_ONCE,
    NAME,
    CaseCampaign,
    Drawn,
    RandomCasesRule,
    build_rule,
)
from arci.hashing import hash_bytes
from arci.importers import OutcomeValue
from arci.outcome_report import escape_terminal
from arci.schema import Verdict
from arci.suite_schedule import Arm
from arci.suite_stats import SuitePlanError

CASE = "ARCI_CHANGE_CASE"
SLOT = "ARCI_CHANGE_SLOT"
LIST = "ARCI_CHANGE_LIST"  # the plugin writes the names of all tests to this file
PLUGIN = "arci_change_case"
NO_SUCH_TASK = "arci-set-up-check::no-such-task"
_CHECK_SECONDS = 300.0
_FIRST_RUN = 24  # the first run has all tasks, so it gets this many times --timeout-seconds
_MOST_LEFT_OUT = 10  # at most 1 in 10 tasks may have no result in the first run
_LONGEST_ID = 4096  # bytes. An environment variable cannot hold much more on every system
_EVERY = 300.0  # seconds between two lines of progress
_SIDE: Mapping[Arm, str] = {"baseline": "old", "candidate": "new"}


@dataclass(frozen=True)
class CaseOptions:
    """The options that only this rule takes."""

    max_pairs: int | None = None
    pairs_at_once: int | None = None
    old_results: tuple[str, ...] = ()

    def given(self) -> list[str]:
        named = {
            "--max-pairs": self.max_pairs is not None,
            "--pairs-at-once": self.pairs_at_once is not None,
            "--old-results": bool(self.old_results),
        }
        return [name for name, value in named.items() if value]


def options_problem(
    rule: str | None, options: CaseOptions | None, fmt: str, refused: Mapping[str, bool]
) -> str | None:
    """Why these options are refused, before anything starts."""
    options = options or CaseOptions()
    if rule != NAME:
        return f"{', '.join(options.given())} can only be used with --rule {NAME}"
    given = [name for name, value in refused.items() if value]
    if given:
        text = f"--rule {NAME} cannot be combined with {', '.join(given)}"
        hints = {
            "--max-rounds": "It has pairs and no rounds: use --max-pairs.",
            "--max-launches": "Each pair is two launches: use --max-pairs.",
            "--against": "Prepare the old version in a second folder, for example with git "
            "worktree add ../old main, and use --baseline \"sh -c 'cd ../old && ...'\" and "
            "--candidate.",
        }
        return " ".join([f"{text}.", *(hint for name, hint in hints.items() if name in given)])
    if fmt not in SUFFIX:
        return (
            f"--rule {NAME} runs single tasks, and ARCI cannot do that yet with --format {fmt}. "
            "It takes junit, csv and jsonl"
        )
    if options.max_pairs is not None and not 1 <= options.max_pairs <= MAX_PAIRS:
        return f"--max-pairs must be from 1 to {MAX_PAIRS}"
    if options.pairs_at_once is not None and not 1 <= options.pairs_at_once <= MOST_AT_ONCE:
        return f"--pairs-at-once must be from 1 to {MOST_AT_ONCE}"
    return None


def _environment(fmt: CaseFormat) -> dict[str, str]:
    """The environment of all launches. For JUnit, pytest finds the plugin that picks one test."""
    env = {name: value for name, value in os.environ.items() if name not in (CASE, SLOT, LIST)}
    if fmt == "junit":
        folder = str(Path(__file__).with_name("pytest_plugin"))
        if os.pathsep in folder:
            raise ValueError(f"the path of ARCI must not contain {os.pathsep!r}: {folder}")
        path, plugins = env.get("PYTHONPATH"), env.get("PYTEST_PLUGINS")
        env["PYTHONPATH"] = f"{folder}{os.pathsep}{path}" if path else folder
        env["PYTEST_PLUGINS"] = f"{plugins},{PLUGIN}" if plugins else PLUGIN
    return env


def _names(tasks: Sequence[str]) -> str:
    shown = ", ".join(tasks[:5])
    return shown + (f" and {len(tasks) - 5} more" if len(tasks) > 5 else "")


def _ignored(side: str, count: int, seconds: float | None = None) -> str:
    """The command does not run the one task that it is asked for."""
    slow = ""
    if seconds is not None:
        slow = " Or it needs longer than this only to start. " + (
            "Then use a larger --timeout-seconds."
            if seconds < _CHECK_SECONDS
            else f"This rule needs a command that starts within {seconds:.0f} seconds."
        )
    left = "" if seconds is not None else " Or it left the result of an earlier run in place."
    found = (
        f"still ran after {seconds:.0f} seconds"
        if seconds is not None
        else f"ran {count} other task{'' if count == 1 else 's'}"
    )
    return (
        f"The command of the {side} version {found}, although ARCI asked for one task. It must run "
        f"only the task that the environment variable {CASE} names, and all tasks if there is no "
        "such variable. With pytest and --format junit this works by itself, but the variables "
        f"{CASE}, PYTEST_PLUGINS and PYTHONPATH must reach pytest. docker run, tox, ssh, sudo and "
        f"env -i do not pass them on by themselves.{slow}{left}"
    )


_OWN_PATH = (
    "pytest did not find ARCI's plugin, probably because the command sets PYTHONPATH itself or "
    "runs Python with -I or -E. Write sh -c 'PYTHONPATH=\"src:$PYTHONPATH\" python -m pytest ...' "
    "and leave out -I and -E."
)


_SHARED = (
    " Or two launches at the same time wrote to one file: give each its own, for example with the "
    f"number in {SLOT}."
)


class CaseCourse:
    """The course of one campaign. It fits arci.change.OwnCourse."""

    def __init__(self, options: CaseOptions | None) -> None:
        self.options = options or CaseOptions()
        self._begun = self._told = time.monotonic()

    def conditions(self) -> str:
        return conditions()

    def index(self, lines: list[str]) -> list[str]:
        """The files of the campaign, with one line for all pairs and one for all old results."""
        for folder in ("old-results", "pairs"):
            files = [line for line in lines if line.startswith(f"  {folder}/")]
            names = sorted({line.split("/")[1].split(":")[0] for line in files})
            if len(files) > 1:
                gone = set(files)
                one = f"  {folder}/{names[0]} to {folder}/{names[-1]}: {len(files)} files"
                lines = [*(line for line in lines if line not in gone), one]
        return lines

    def run(
        self,
        campaign: Campaign,
        emit: Callable[[str], None],
        *,
        baseline: str,
        candidate: str,
        margin: str,
        plan_only: bool,
    ) -> int:
        fmt = cast(CaseFormat, campaign.fmt)
        # The report knows a campaign of this rule by this folder, also if it ends right here.
        (campaign.root / "check").mkdir()
        try:  # the margin is checked before anything runs, the plan after discovery
            build_rule("margin-check", {"task": (1, 1)}, margin=margin)
        except ValueError as exc:
            raise ValueError(
                f"--margin: {exc}. Write it as a fraction in lowest terms, for example 1/10"
            ) from None
        require_exit_observer()
        old_files = [(name, Path(name).read_bytes()) for name in self.options.old_results]
        campaign.place = Place(os.getcwd(), _environment(fmt), stdin=os.open(os.devnull, 0))
        try:
            if campaign.tracker:
                campaign.tracker.start()
            self._check_commands(campaign, fmt, emit)
            _plain_files(campaign.root / "check")
            emit("Set-up check: no task ran when ARCI asked both commands for one that is unknown.")
            found = self._discover(campaign)
            rule = self._register(campaign, emit, found, margin, old_files)
            log = CaseLog(CaseCampaign(rule), fmt, Copies())
            _plain_files(campaign.root / "discovery")
            first = campaign.captures[0].path
            log.copies.add(first.read_bytes(), fmt, f"discovery/{first.name}")
            self._plan(campaign, emit, rule, baseline, candidate)
            campaign.verify()
            if plan_only:
                campaign.verify_results()
                return 0
            return self._pairs(campaign, emit, log)
        finally:
            assert campaign.place.stdin is not None
            os.close(campaign.place.stdin)

    # --- before the first pair

    def _launch(self, campaign: Campaign, arm: Arm, folder: Path, number: int, task: str) -> Launch:
        assert campaign.place is not None
        path = folder / f"{arm}.{SUFFIX[campaign.fmt]}"
        env = {
            **campaign.place.env,
            "ARCI_CHANGE_ARM": arm,
            "ARCI_CHANGE_ROUND": str(number),
            CASE: task,
        }
        return Launch(arm, fill_out(campaign.commands[arm], str(path)), env, folder)

    def _check_commands(
        self, campaign: Campaign, fmt: CaseFormat, emit: Callable[[str], None]
    ) -> None:
        """Ask both commands for a task that does not exist. This finds a command that runs all."""
        folder = campaign.root / "check"
        limit = min(campaign.timeout, _CHECK_SECONDS)
        steps = [self._launch(campaign, arm, folder, 0, NO_SUCH_TASK) for arm in ARMS]
        for launch in steps:
            cast(dict[str, str], launch.env)[LIST] = str(folder / f"{launch.arm}.tasks.json")

        def ended(pair: int, step: int, how: Ended) -> None:
            arm = ARMS[step]
            if how.timed_out:
                raise ValueError(_ignored(_SIDE[arm], 0, limit))
            path = folder / f"{arm}.{SUFFIX[fmt]}"
            if path.is_file():
                try:
                    rows = read_rows(path.read_bytes(), fmt, arm, 0)
                except ValueError:
                    rows = ()  # an empty file, for example
                if ran := [row for row in rows if row.outcome != "error"]:
                    raise ValueError(_ignored(_SIDE[arm], len(ran)))
            if fmt == "junit":
                for output in ("stderr", "stdout"):
                    text = (folder / f"{arm}.{output}").read_bytes()
                    if f'Error importing plugin "{PLUGIN}"'.encode() in text:
                        raise ValueError(_OWN_PATH)

        self._run(campaign, [steps], limit, ended)
        if fmt != "junit":
            return
        # pytest writes this file also if it does not know the test.
        wrote = [arm for arm in ARMS if (folder / f"{arm}.{SUFFIX[fmt]}").is_file()]
        if len(wrote) == 1:
            arm = ARMS[1 - ARMS.index(wrote[0])]
            raise ValueError(
                f"the command of the {_SIDE[arm]} version wrote no result file in the set-up "
                f"check, and the other command did. Read check/{arm}.stderr and .stdout for the "
                "reason"
            )
        if any(not (folder / f"{arm}.tasks.json").is_file() for arm in ARMS):
            emit(
                "ARCI has no list of the tests from both commands. So a test that one version does "
                "not have shows only when it is drawn, and then its pair is lost. Check that the "
                "plan has all your tests: with -x or --maxfail, the first run can stop early."
            )

    def _run(
        self,
        campaign: Campaign,
        pairs: Sequence[Sequence[Launch]],
        timeout: float,
        ended: Callable[[int, int, Ended], None],
        after: Mapping[int, int] | None = None,
    ) -> None:
        """Run a group. A signal waits until its commands are gone, and raises here."""
        campaign.cancellation.launch_active = True
        try:
            starts = campaign.tracker.begin_launch if campaign.tracker else None
            run_group(pairs, timeout, campaign.cancellation, ended, after, starts)
        finally:
            campaign.cancellation.launch_active = False
        if campaign.cancellation.signum:
            raise LaunchCancelled

    def _missing(self, campaign: Campaign, tasks: Collection[str], found: Collection[str]) -> None:
        """Compare the first run with the lists that pytest gave in the check.

        `found` has all its tests, also those that were skipped, and `tasks` those with a result.
        """
        for arm in ARMS:
            try:
                raw = (campaign.root / "check" / f"{arm}.tasks.json").read_bytes()
                listed = set(cast(list[str], json.loads(raw)))
            except (OSError, ValueError, TypeError):
                continue  # no pytest, or a pytest that cannot write there
            if missing := sorted(set(tasks) - listed):
                raise ValueError(
                    f"{len(missing)} of {len(tasks)} tasks of the first run cannot be run alone "
                    f"with the {_SIDE[arm]} version: {_names(missing)}. If pytest could not load "
                    f"a test file, check/{arm}.stdout has the reason. Both commands need the "
                    "same tests, and their names must not change from run to run"
                )
            if arm == "baseline" and (missing := sorted(listed - set(found))):
                raise ValueError(
                    f"the first run has no result for {len(missing)} of the {len(listed)} tests "
                    f"that pytest found: {_names(missing)}. ARCI would not compare them. If pytest "
                    "stops at the first failures (-x or --maxfail, also in addopts), switch that "
                    "off, for example with --maxfail=0. If a hook of your own removes the tests, "
                    "leave them out in both commands, for example with --deselect"
                )

    def _discover(self, campaign: Campaign) -> dict[str, OutcomeValue | None]:
        """The old version runs all tasks once, as in every campaign."""
        one = campaign.timeout
        campaign.timeout = one * _FIRST_RUN
        try:
            return campaign.launch("baseline", 0)[1]
        except ValueError as exc:
            if campaign.failure_status and campaign.failure_status[0] == "timeout":
                raise ValueError(
                    f"{exc}. The first run has all tasks and may take {_FIRST_RUN} times "
                    f"--timeout-seconds, so {_FIRST_RUN * one:.0f} seconds. Use a larger number"
                ) from exc
            if campaign.fmt == "junit" and "duplicate outcome" in str(exc):
                raise ValueError(
                    f"{exc}. pytest writes a test twice if it fails and its clean-up fails too. "
                    "Repair the clean-up, or leave the test out in both commands"
                ) from exc
            raise
        finally:
            campaign.timeout = one

    def _register(
        self,
        campaign: Campaign,
        emit: Callable[[str], None],
        found: Mapping[str, OutcomeValue | None],
        margin: str,
        old_files: Sequence[tuple[str, bytes]],
    ) -> RandomCasesRule:
        for task in found:
            try:
                size = len(os.fsencode(task))
            except UnicodeEncodeError:
                size = 0
            if not size or size > _LONGEST_ID or "\0" in task:
                raise ValueError(
                    f"the task id {task[:80]!r} cannot stand in {CASE}: it must "
                    f"be text of 1 to {_LONGEST_ID} bytes without a NUL"
                )
        old, left_out = first_results(found)
        if left_out:
            text = f"{len(left_out)} of {len(found)} tasks had no pass and no fail in the first run"
            if len(left_out) * _MOST_LEFT_OUT > len(found):
                raise ValueError(
                    f"{text}: {_names(left_out)}. Find the reason, or leave them out in both "
                    "commands, for example with --deselect in pytest"
                )
            emit(escape_terminal(f"Left out: {text}, such as skipped tests: {_names(left_out)}."))
        self._missing(campaign, old, found)
        folder = campaign.root / "old-results"
        total = stored = 0
        others: set[str] = set()
        for name, raw in old_files:
            try:
                used, unknown = add_old_results(old, raw, cast(CaseFormat, campaign.fmt))
            except ValueError as exc:  # such as the rest of a lost run
                emit(escape_terminal(f"Old results: {name} left out, ARCI cannot read it: {exc}"))
                continue
            stored += 1
            folder.mkdir(exist_ok=True)
            with (folder / f"{stored:03d}.{SUFFIX[campaign.fmt]}").open("xb") as file:
                file.write(raw)
            total += used
            others |= unknown
        if old_files:
            if not total:
                raise ValueError("--old-results has no result of a task of this suite")
            emit(
                f"Old results: {total} results from {stored} files used."
                + (f" {len(others)} other tasks in them ignored." if others else "")
            )
        if not any(passes for passes, _ in old.values()):
            raise ValueError(
                "no task passed with the old version, so the new version has nothing to lose"
            )
        rule = build_rule(
            "imported-outcomes",
            {task: (passes, runs) for task, (passes, runs) in old.items()},
            margin=margin,
            max_pairs=self.options.max_pairs,
            pairs_at_once=self.options.pairs_at_once or 1,
        )
        try:
            rule.check_plan()
        except SuitePlanError:
            raise ValueError(
                f"--max-pairs {rule.max_pairs} with --margin {rule.margin} cannot reach PASS even "
                "if both versions always agree. Use "
                + ("" if rule.max_pairs == MAX_PAIRS else "more pairs or ")
                + "a larger margin"
            ) from None
        path = campaign.root / "rule.yaml"
        campaign.register(path.name, yaml.safe_dump(rule.rule_fields(), sort_keys=False))
        if load_random_cases(path.read_bytes()) != rule:
            raise ValueError("registered rule differs from captured discovery rule")
        campaign.register("rule.sha256", rule.digest() + "\n")
        return rule

    def _plan(
        self,
        campaign: Campaign,
        emit: Callable[[str], None],
        rule: RandomCasesRule,
        baseline: str,
        candidate: str,
    ) -> None:
        budget = campaign.tracker.plan_entry() if campaign.tracker else {}
        plan = plan_record(rule, baseline, candidate, campaign.fmt, campaign.timeout, budget)
        campaign.register("plan.json", plan_text(plan).decode())
        emit(
            f"arci check-change plan: {len(rule.tasks)} tasks, at most {rule.max_pairs} pairs of "
            "single runs."
        )
        for line in plan_lines(rule):
            emit(line)

    # --- the pairs

    def _pairs(self, campaign: Campaign, emit: Callable[[str], None], log: CaseLog) -> int:
        state = log.campaign
        path = campaign.root / "pairs.jsonl"
        (campaign.root / "pairs").mkdir()
        stopped = False
        with path.open("xb") as file:
            while not log.over:
                if campaign.tracker and not campaign.tracker.admit_round()[0]:
                    stopped = True
                    break
                group, captured, lost = state.draw(), len(campaign.captures), len(log.lost)
                runs = self._group(campaign, log, group)
                campaign.verify()
                # What makes the campaign fail at its end shows here, before all pairs are paid.
                for capture in campaign.captures[captured:]:
                    _still_there(capture)
                _plain_files(*(campaign.root / pair_folder(drawn.pair) for drawn in group))
                file.write(log.settle(group, runs))
                file.flush()
                for pair, arm, _, why in log.lost[lost:]:
                    campaign.record.append(f"{pair_folder(pair)}/{arm}: {why}")
                self._progress(emit, state)
        campaign.verify()
        campaign.verify_results()
        digest = hash_bytes(path.read_bytes())
        if digest != log.digest:
            raise ValueError(f"the log of the pairs changed: {path}")
        decision = state.decision(digest)
        campaign.register(
            "decision.json", json.dumps(decision.model_dump(mode="json"), indent=2) + "\n"
        )
        campaign.stop_reason = {
            Verdict.PASS: "crossing",
            Verdict.BLOCK: "crossing",
            Verdict.INCONCLUSIVE: "stopped by budget" if stopped else "cap",
            Verdict.ERROR: "error",
        }[decision.verdict]
        emit("arci check-change verdict")
        if stopped:
            emit("stopped by budget: minutes")
        for line in render(state.rule, decision, state.loss):
            emit(line)
        if decision.verdict is Verdict.ERROR and log.lost:
            for line in lost_lines(log.lost):
                emit(line)
        emit("Launch record (discovery excluded from scoring):")
        for entry in campaign.record:
            emit("  " + entry)
        return decision.exit_code

    def _group(
        self, campaign: Campaign, log: CaseLog, group: Sequence[Drawn]
    ) -> dict[tuple[int, Arm], Run]:
        tasks = log.campaign.rule.tasks
        suffix = SUFFIX[log.fmt]
        steps: list[list[Launch]] = []
        for slot, drawn in enumerate(group):
            folder = campaign.root / pair_folder(drawn.pair)
            folder.mkdir()  # a new folder, so there cannot be a result before the launch
            arms = ARMS if drawn.old_first else ARMS[::-1]
            launches = [
                self._launch(campaign, arm, folder, drawn.pair, tasks[drawn.case]) for arm in arms
            ]
            for launch in launches:
                cast(dict[str, str], launch.env)[SLOT] = str(slot)
            steps.append(launches)
        runs: dict[tuple[int, Arm], Run] = {}

        def ended(pair: int, step: int, how: Ended) -> None:
            drawn, launch = group[pair], steps[pair][step]
            path = launch.folder / f"{launch.arm}.{suffix}"
            raw: bytes | None = None
            if not how.timed_out and how.code in (0, 1):
                capture = _capture(path)
                if capture:
                    raw, result = capture
                    campaign.captures.append(result)
            run = runs[drawn.pair, launch.arm] = Run(how.code, how.timed_out, raw)
            try:
                log.read(drawn, launch.arm, run)  # a wrong command must not start any more
            except OtherTasks as exc:
                self._failed(campaign, drawn, launch.arm, "other tasks")
                text = _ignored(_SIDE[launch.arm], len(exc.tasks))
                if len(group) > 1:
                    text += _SHARED
                raise ValueError(f"{drawn_name(drawn, launch.arm)}: {text}") from exc
            except Repeated as exc:
                self._failed(campaign, drawn, launch.arm, "repeated results")
                text = (
                    f"{exc}. The command left an earlier result in place. If the evaluation "
                    f"stopped early, read {drawn_name(drawn, launch.arm)}.stderr for the first "
                    "error."
                )
                raise ValueError(text + (_SHARED if len(group) > 1 else "")) from exc

        # A task that was drawn twice does not run twice at the same time: it could use one port or
        # one file for both. The proof allows a pair to wait for an earlier one.
        last: dict[int, int] = {}
        after: dict[int, int] = {}
        for slot, drawn in enumerate(group):
            if drawn.case in last:
                after[slot] = last[drawn.case]
            last[drawn.case] = slot
        self._run(campaign, steps, campaign.timeout, ended, after)
        return runs

    def _failed(self, campaign: Campaign, drawn: Drawn, arm: Arm, reason: str) -> None:
        record = {"pair": drawn.pair, "arm": arm, "reason": reason}
        campaign.register("launch-failure.json", json.dumps(record) + "\n")

    def _progress(self, emit: Callable[[str], None], state: CaseCampaign) -> None:
        now = time.monotonic()
        if state.pairs == 1 or now - self._told >= _EVERY:
            self._told = now
            emit(progress(state, (now - self._begun) / 60))


def drawn_name(drawn: Drawn, arm: Arm) -> str:
    return f"{pair_folder(drawn.pair)}/{arm}"


def _still_there(capture: CapturedResult) -> None:
    try:
        capture.verify()
    except OSError as exc:
        raise ValueError(
            f"a later command removed or replaced the result file {capture.path}: "
            f"{exc.strerror}. A command must leave the other files in its output folder alone"
        ) from exc


def _plain_files(*folders: Path) -> None:
    """The manifest reads every file at the end. What it refuses is found here, after its pair."""

    def fail(exc: OSError) -> None:
        raise exc

    try:
        for folder in folders:
            for place, names, files in os.walk(folder, onerror=fail):
                for name in [*names, *files]:
                    path = Path(place, name)
                    mode = path.lstat().st_mode
                    if not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
                        raise ValueError(
                            f"{path} is a link or another special file. A command may leave only "
                            "normal files and folders in its output folder"
                        )
                    if "\\" in name:
                        raise ValueError(
                            f"{path} has a backslash in its name. ARCI cannot list such a file. "
                            f"{CASE} can hold a backslash, so do not use it as a file name as it is"
                        )
                    if stat.S_ISREG(mode):
                        path.open("rb").close()
    except OSError as exc:
        raise ValueError(
            f"ARCI cannot read {exc.filename}: {exc.strerror}. It must be able to read all that a "
            "command leaves in its output folder. With docker run, the option --user helps"
        ) from exc


def _capture(path: Path) -> tuple[bytes, CapturedResult] | None:
    """The bytes of a new result file, if there is one."""
    if path.is_symlink() or not path.is_file():
        return None
    raw = path.read_bytes()
    return raw, CapturedResult(path, path, hash_bytes(raw))


def first_results(
    found: Mapping[str, OutcomeValue | None],
) -> tuple[dict[str, tuple[int, int]], list[str]]:
    """The passes and runs of each task in the first run, and the tasks without a pass or fail."""
    graded = {
        task: (int(outcome == "pass"), 1)
        for task, outcome in found.items()
        if outcome in ("pass", "fail")
    }
    return graded, sorted(set(found) - set(graded))


def add_old_results(
    old: dict[str, tuple[int, int]], raw: bytes, fmt: CaseFormat
) -> tuple[int, set[str]]:
    """Count the results of a file. Returns how many it used, and the tasks that are unknown."""
    used = 0
    unknown: set[str] = set()
    for row in read_rows(raw, fmt, "baseline", 1):
        if row.outcome == "error" or row.outcome is None:
            continue
        if row.task_id not in old:
            unknown.add(row.task_id)
            continue
        passes, runs = old[row.task_id]
        old[row.task_id] = passes + (row.outcome == "pass"), runs + 1
        used += 1
    return used, unknown


def plan_record(
    rule: RandomCasesRule,
    baseline: str,
    candidate: str,
    fmt: str,
    timeout: float,
    budget: Mapping[str, str],
) -> dict[str, object]:
    return dict(
        baseline=baseline,
        candidate=candidate,
        format=fmt,
        rule=NAME,
        margin=rule.margin,
        max_pairs=rule.max_pairs,
        pairs_at_once=rule.pairs_at_once,
        timeout_seconds=timeout,
        tasks=list(rule.tasks),
        rule_sha256=rule.digest(),
        budget=dict(budget),
    )


def plan_text(plan: Mapping[str, object]) -> bytes:
    return (json.dumps(plan, indent=2) + "\n").encode()


def lost_lines(lost: Sequence[Lost]) -> list[str]:
    """What went wrong in the launches without a usable result, and where to look."""
    kinds = Counter((_SIDE[each.arm], each.why) for each in lost)
    counted = "; ".join(
        f"{side} version: {why}{f' ({n} times)' if n > 1 else ''}"
        for (side, why), n in sorted(kinds.items())
    )
    lines = [f"Launches without a usable result: {counted}."]
    task, times = Counter(each.task for each in lost).most_common(1)[0]
    if times > 1:
        lines.append(f"{times} of {len(lost)} were of the task {escape_terminal(task)}.")
    last = lost[-1]
    lines.append(f"For the reason, read {pair_folder(last.pair)}/{last.arm}.stderr and .stdout.")
    if any(each.why == "time limit" for each in lost):
        lines.append(
            "If a task can hang, give it a time limit of its own that makes it fail. ARCI's limit "
            "for a launch loses the pair."
        )
    return lines
