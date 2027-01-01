"""Register and run a paired comparison using the released imported-outcomes rule."""

from __future__ import annotations

import errno
import hashlib
import json
import math
import os
import re
import select
import shlex
import signal
import stat
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Generator, Sequence
from contextlib import ExitStack, closing, contextmanager, nullcontext, suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from fractions import Fraction
from functools import partial
from io import BufferedReader
from pathlib import Path
from types import FrameType
from typing import TYPE_CHECKING, Literal, Protocol, TextIO, overload
from xml.etree import ElementTree

import yaml

from arci import centered, centered_v2
from arci._change_history import decide_tuned as _decide_tuned
from arci._change_history import load_registered_rule as _load_research_rule
from arci.change_budget import Budget, BudgetTracker
from arci.change_case_history import CaseHistoryDecision
from arci.change_command import fill_out, quotes_hint
from arci.change_interval import (
    DEFAULT_BLOCK_ABOVE,
    DEFAULT_PASS_BELOW,
    MARGIN_ORDER,
    MAX_PAIRS,
    IntervalDecision,
    IntervalRule,
    build_rule,
    render_interval,
    rule_line,
)
from arci.change_interval import assumptions as interval_assumptions
from arci.change_manifest import (
    CONTINUED,
    REGISTRATION,
    Continuation,
    ManifestCheck,
    copy_campaign,
    earlier_files,
    verify_copy,
    write_manifest,
)
from arci.change_next import NO_ROUND, OVER, UNTOUCHED, Pause, Standing, next_steps
from arci.change_next import terminal as next_lines
from arci.change_provenance import build_provenance, capture_git
from arci.change_random_order import RandomOrderRule, plan_examples
from arci.change_rule import (
    ChangeDecision,
    ChangeRule,
    Cluster,
    assumptions,
    extend_rule,
    render_change,
    rule_fields,
    scope_line,
    task_warning,
)
from arci.change_tuned import (
    CENTERED_V2_WARNING,
    CENTERED_WARNING,
    TunedDecision,
    TunedRule,
    parse_margin,
    render_tuned,
)
from arci.change_tuned import assumptions as tuned_assumptions
from arci.change_tuned import build_rule as build_tuned
from arci.change_tuned import rule_line as tuned_line
from arci.convert import neutral_jsonl, stream_text
from arci.crashes import UNCHECKED, crash_warning
from arci.crashes import warning_lines as crash_lines
from arci.hashing import hash_bytes
from arci.history_rules import (
    KINDS,
    HistoryDecision,
    HistoryKind,
    HistoryRule,
    decide_history,
    kind_of,
    plan_terms,
)
from arci.importers import OutcomeValue, claude_plugin_eval, promptfoo
from arci.low_launches import UNCHECKED as LOW_UNCHECKED
from arci.low_launches import low_warning
from arci.low_launches import warning_lines as low_lines
from arci.outcome_report import TERMINAL_TASK_OVERFLOW, escape_terminal, render_terminal
from arci.outcome_schema import OutcomeDecision, OutcomeInput, OutcomeRule
from arci.outcomes import (
    decide_change,
    decide_interval,
    decide_outcomes,
    input_format,
    load_rule,
    outcome_rule_fields,
    outcome_rule_from_mapping,
    read_outcome_rows,
    rule_from_inventory,
    rule_of,
    rule_sha256,
)
from arci.random_order_replay import load_registered_rule
from arci.schema import Verdict
from arci.suite_schedule import Arm, arm_order
from arci.suite_schema import SUITE_MAX_PAIRS, parse_rational
from arci.suite_stats import (
    SuitePlanError,
    check_rule_plan,
    default_max_rounds,
    earliest_block_round,
    earliest_pass_round,
    never_differs_pass_round,
)

if TYPE_CHECKING:
    from arci.case_campaign import CaseOptions
    from arci.change_against import Against, Copies, Place

ScoredFormat = Literal["junit", "csv", "jsonl"]
ResearchRule = Literal["tuned", "bellman", "sparse", "centered", "centered-v2"]
# The rules of campaigns that can pause and go on (record 0046).
PausableRule = ChangeRule | IntervalRule | HistoryRule
ReleasedRule = OutcomeRule | PausableRule
RegisteredRule = ReleasedRule | TunedRule
ReleasedDecision = OutcomeDecision | ChangeDecision | IntervalDecision | HistoryDecision
RegisteredDecision = ReleasedDecision | TunedDecision
ChangeFormat = ScoredFormat | Literal["promptfoo", "claude-plugin-eval"]
ASSUMPTIONS = """Conditions for the campaign bound:
Every round must rerun the agent with fresh answers. Matching outcomes alone cannot show a cache.
Pairs must be jointly independent across tasks and rounds. Each task's law must stay fixed.
Keep tasks, inputs, versions, grading and retry policy fixed. Grade both sides by the same rule.
Which side runs first must have no effect. Keep the registered order. Never omit or replace rounds.
Label infrastructure failures as errors.
Under these conditions at alpha 1/20, a wrong PASS and a wrong BLOCK each have probability
at most 2.5% over this campaign. PASS means the mean loss on these tasks is below the margin.
A wrong PASS occurs at or above that loss. A wrong BLOCK occurs at or below it."""


@contextmanager
def _directory(path: Path) -> Generator[int, None, None]:
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        yield fd
    finally:
        os.close(fd)


@contextmanager
def _regular(directory: int, name: str) -> Generator[BufferedReader, None, None]:
    # Inspect a FIFO without waiting for a writer.
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    with open(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError(f"{name}: expected a regular file")
        yield stream


class _Cancelled(Exception):
    """Leave the campaign once the active launch has released its process group."""


@dataclass
class _Cancellation:
    signum: int = 0
    received: int = 0  # all signals, also those after the first one
    launch_active: bool = False
    spawned: bool = False  # a command was started, whatever became of it
    terminals: tuple[int, ...] = ()  # those of stdout and stderr that are one

    def request(self, signum: int, frame: FrameType | None) -> None:
        if signum == signal.SIGHUP:
            self._hang_up()
        self.received += 1
        if not self.signum:
            self.signum = signum
            # During spawn and cleanup, leave ownership of the group with _execute.
            if not self.launch_active:
                raise _Cancelled

    def _hang_up(self) -> None:
        """A closed terminal refuses every write. The error would replace the exit status of the
        signal, and 1 means BLOCK."""
        with suppress(OSError), open(os.devnull, "wb") as sink:
            for descriptor in self.terminals:
                os.dup2(sink.fileno(), descriptor)

    @contextmanager
    def listen(self) -> Generator[None, None, None]:
        with ExitStack() as restore:
            for sig in (signal.SIGINT, signal.SIGTERM):
                restore.callback(signal.signal, sig, signal.getsignal(sig))
                signal.signal(sig, self.request)
            yield

    @contextmanager
    def listen_v2(self) -> Generator[None, None, None]:
        signals = {signal.SIGINT, signal.SIGTERM}
        if signal.getsignal(signal.SIGHUP) == signal.SIG_DFL:  # a closed terminal, without nohup
            signals.add(signal.SIGHUP)
            self.terminals = tuple(fd for fd in (1, 2) if os.isatty(fd))
        original_mask = signal.pthread_sigmask(signal.SIG_BLOCK, signals)
        try:
            with ExitStack() as restore:
                for sig in signals:
                    restore.callback(signal.signal, sig, signal.getsignal(sig))
                    signal.signal(sig, self.request)
                try:
                    signal.pthread_sigmask(signal.SIG_SETMASK, original_mask)
                    yield
                finally:
                    signal.pthread_sigmask(signal.SIG_BLOCK, signals)
        finally:
            # A signal received during restoration belongs to this operation.
            # Consume it before unmasking the caller's restored dispositions.
            for sig in (signals - original_mask) & signal.sigpending():
                signal.sigwait({sig})
                if not self.signum:
                    self.signum = sig
            signal.pthread_sigmask(signal.SIG_SETMASK, original_mask)


def silence_broken_pipe(stream: TextIO | None = None) -> None:
    """Keep a failed buffered write, to stdout by default, from being retried at interpreter
    shutdown."""
    with suppress(OSError, ValueError), open(os.devnull, "wb") as sink:
        os.dup2(sink.fileno(), (stream or sys.stdout).fileno())


def _interrupted(cancellation: _Cancellation) -> int:
    """Say so, and give the exit status of the signal. An error here would end in 1, which means
    BLOCK."""
    try:
        print("arci check-change interrupted.", file=sys.stderr, flush=True)
    except OSError:  # a full disk, or 2>&1 | tee and the same signal ended tee
        silence_broken_pipe(sys.stderr)
    return 128 + cancellation.signum


def _has_waitid() -> bool:
    return callable(getattr(os, "waitid", None)) and all(
        hasattr(os, name) for name in ("P_PID", "WEXITED", "WNOWAIT", "WNOHANG")
    )


def _require_exit_observer() -> None:
    if not _has_waitid() and not (
        callable(getattr(select, "kqueue", None))
        and callable(getattr(select, "kevent", None))
        and all(
            hasattr(select, name)
            for name in (
                "KQ_FILTER_PROC",
                "KQ_EV_ADD",
                "KQ_EV_ONESHOT",
                "KQ_NOTE_EXIT",
                "KQ_EV_ERROR",
            )
        )
    ):
        raise ValueError("unsupported platform: cannot wait for a child without reaping it")


def _exited(pid: int, timeout: float, cancellation: _Cancellation | None = None) -> bool:
    """Observe the leader without reaping it."""
    deadline = time.monotonic() + timeout
    if not _has_waitid():
        # Python 3.11 and 3.12 on macOS expose NOTE_EXIT but not waitid.
        with closing(select.kqueue()) as queue:
            event = select.kevent(
                pid,
                filter=select.KQ_FILTER_PROC,
                flags=select.KQ_EV_ADD | select.KQ_EV_ONESHOT,
                fflags=select.KQ_NOTE_EXIT,
            )
            changes = [event]
            while True:
                remaining = max(0.0, deadline - time.monotonic())
                events = queue.control(changes, 1, min(0.05, remaining))
                if events or remaining == 0 or (cancellation and cancellation.signum):
                    break
                changes = []
        if events and events[0].flags & select.KQ_EV_ERROR:
            error = events[0].data
            if error != errno.ESRCH:  # Already exited before registration.
                raise OSError(error, os.strerror(error))
        return bool(events)
    while not os.waitid(os.P_PID, pid, os.WEXITED | os.WNOWAIT | os.WNOHANG):
        remaining = deadline - time.monotonic()
        if remaining <= 0 or (cancellation and cancellation.signum):
            return False
        time.sleep(min(0.01, remaining))
    return True


def _linux_group_has_live_member(pgid: int, *, skip_hidden: bool = False) -> bool:
    # An orphan's new parent may never reap it. Such a member cannot run or write.
    for entry in Path("/proc").iterdir():
        if entry.name.isdecimal():
            try:
                fields = (entry / "stat").read_bytes().rsplit(b")", 1)[1].split()
            except (FileNotFoundError, ProcessLookupError):
                continue
            except PermissionError:  # /proc with hidepid=1 hides the programs of other users
                if skip_hidden:
                    continue
                raise
            if int(fields[2]) == pgid and fields[0] not in (b"Z", b"X"):
                return True
    return False


def group_has_live_member(pgid: int) -> bool:
    """Whether a program of the group is seen to run. The caller has not reaped the leader yet.

    This decides only how long to wait before SIGKILL. So it never raises: no /proc means no wait.
    """
    if sys.platform.startswith("linux"):
        try:
            return _linux_group_has_live_member(pgid, skip_hidden=True)
        except OSError:
            return False
    try:
        os.killpg(pgid, 0)
    except (ProcessLookupError, PermissionError):  # Darwin: EPERM if only the ended leader is left
        return False
    return True


def _signal_group(child: subprocess.Popen[bytes]) -> None:
    # The leader has never been polled or reaped, even if it has already exited.
    try:
        os.killpg(child.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except PermissionError:
        # Darwin can return EPERM for a group containing just its zombie leader.
        # Require both an exited child and an empty group before accepting that case.
        if sys.platform != "darwin" or not _exited(child.pid, 0):
            raise
        # If a live member prevented signalling, the observation below fails closed.
        return


def _confirm_group_stopped(pgid: int) -> None:
    # Observation only from here on; the kernel is free to recycle pgid.
    deadline = time.monotonic() + 5
    while True:
        try:
            os.getpriority(os.PRIO_PGRP, pgid)
        except ProcessLookupError:
            return
        if sys.platform.startswith("linux"):
            # If /proc hides programs of others, the group has to be gone, not only dead.
            with suppress(PermissionError):
                if not _linux_group_has_live_member(pgid):
                    return
        if time.monotonic() >= deadline:
            raise ValueError("could not confirm launch process group stopped")
        time.sleep(0.01)


# POSIX supervision shared with the experimental paired runner.
LaunchCancellation = _Cancellation
LaunchCancelled = _Cancelled
require_exit_observer = _require_exit_observer
leader_exited = _exited
signal_group = _signal_group
confirm_group_stopped = _confirm_group_stopped


def _execute(
    argv: list[str],
    arm: Arm,
    number: int,
    directory: int,
    timeout: float,
    cancellation: _Cancellation,
    fmt: ChangeFormat,
    place: Place | None = None,
) -> tuple[int, bool, str | None]:
    def new_file(name: str, flags: int) -> int:
        return os.open(name, flags, 0o666, dir_fd=directory)

    if signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
        raise ValueError("launch cleanup requires the default SIGCHLD disposition")
    inherited = os.environ if place is None else place.env
    env = {**inherited, "ARCI_CHANGE_ARM": arm, "ARCI_CHANGE_ROUND": str(number)}
    if reader := FOREIGN_READERS.get(fmt):
        env.update(reader.env)
    with (
        open(f"{arm}.stdout", "xb", opener=new_file) as stdout,
        open(f"{arm}.stderr", "xb", opener=new_file) as stderr,
        subprocess.Popen(
            argv,
            stdin=None if place is None else place.stdin,
            stdout=stdout,
            stderr=stderr,
            cwd=None if place is None else place.cwd,
            env=env,
            start_new_session=True,
        ) as child,
    ):
        cancellation.spawned = True
        try:
            timed_out = not _exited(child.pid, timeout, cancellation)
        except ChildProcessError:
            # An external reaper has taken the leader. Its numeric id is no longer ours.
            raise
        except BaseException:
            _signal_group(child)
            raise
        _signal_group(child)
        code = child.wait()
        try:
            _confirm_group_stopped(child.pid)
        except (OSError, ValueError) as exc:
            return code, timed_out, str(exc)
        return code, timed_out, None


@dataclass(frozen=True)
class CapturedResult:
    path: Path
    snapshot: Path
    digest: str  # Scored snapshot, also the original's digest for byte-identical copies.
    original_digest: str | None = None

    def verify(self) -> None:
        _verify_digest(self.path, self.original_digest or self.digest)
        _verify_digest(self.snapshot, self.digest)


def _verify_digest(path: Path, digest: str) -> None:
    with _directory(path.parent) as fd, _regular(fd, path.name) as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
            raise ValueError(f"results changed: {path}")


LaunchResult = tuple[CapturedResult, dict[str, OutcomeValue | None]]


@dataclass
class Carried:
    """The completed rounds that a continued campaign starts from (record 0046)."""

    prefix: list[dict[Arm, CapturedResult]]
    identical: bool
    previous: RegisteredDecision | None
    predecessor: Path | None


@dataclass(frozen=True)
class Resumed:
    """A paused campaign that the next one goes on with, as change_resume verified it."""

    source: Path
    check: ManifestCheck
    rule: PausableRule
    rounds: int
    link: Continuation
    notices: tuple[str, ...]


Timestamp = str | tuple[bool, Fraction]


def _timestamp(value: str) -> Timestamp:
    try:
        instant = datetime.fromisoformat(value)
    except ValueError:
        return hash_bytes(value.encode())
    # fromisoformat validates the spelling but rounds down to microseconds. Retain the
    # full fractions of both the local second and the UTC offset when comparing instants.
    whole_seconds = (
        (instant.toordinal() * 24 + instant.hour) * 60 + instant.minute
    ) * 60 + instant.second
    offset = instant.utcoffset()
    seconds = Fraction(whole_seconds)
    if offset is not None:
        seconds -= int(offset.total_seconds())
    parts = re.fullmatch(
        r"(?:\d{4}-?(?:W\d{2}(?:-?\d)?|\d{2}-?\d{2}))."
        r"[\d:]+(?:[.,](?P<local>\d+))?"
        r"(?:(?P<sign>[+-])[\d:]+(?:[.,](?P<offset>\d+))?|Z)?",
        value,
        re.DOTALL,
    )
    if parts:
        if digits := parts["local"]:
            seconds += Fraction(Decimal("0." + digits))
        if digits := parts["offset"]:
            fraction = Fraction(Decimal("0." + digits))
            seconds += fraction if parts["sign"] == "-" else -fraction
    return offset is not None, seconds


@dataclass
class Campaign:
    root: Path
    commands: dict[Arm, list[str]]
    fmt: ChangeFormat
    timeout: float
    tracker: BudgetTracker | None = None
    stop_reason: str = "error"
    cancellation: _Cancellation = field(default_factory=_Cancellation)
    timestamps: dict[Arm, set[Timestamp]] = field(
        default_factory=lambda: {"baseline": set(), "candidate": set()}
    )
    record: list[str] = field(default_factory=list)
    tasks: frozenset[str] | None = None
    registration: dict[Path, bytes] = field(default_factory=dict)
    earlier_decisions: dict[Path, str] = field(default_factory=dict)
    last_decision: tuple[Path, bytes] | None = None
    captures: list[CapturedResult] = field(default_factory=list)
    run_ids: set[str] = field(default_factory=set)
    tool_version: str | None = None
    plugin_discovery: claude_plugin_eval.PluginEvalResult | None = None
    plugins: dict[Arm, tuple[str, str | None]] = field(default_factory=dict)
    plugin_times: set[Fraction] = field(default_factory=set)
    trace_paths: set[str] = field(default_factory=set)
    source_digests: set[str] = field(default_factory=set)
    completed_pairs: int = 0
    old_passes: int = 0
    new_passes: int = 0
    failure_status: tuple[str, str] | None = None
    # Fails without an answer in a promptfoo export, which the scored rows do not show (0041).
    crashes: dict[Arm, dict[int, dict[str, str]]] = field(
        default_factory=lambda: {"baseline": {}, "candidate": {}}
    )
    unchecked: bool = False  # looking for them failed at least once
    taken_over: int = 0  # rounds of the campaign that this one continues (record 0046)
    copies: Copies | None = None  # --against, record 0047
    place: Place | None = None  # where the launches run without --against, record 0054

    @property
    def scored_format(self) -> ScoredFormat:
        if self.fmt in ("promptfoo", "claude-plugin-eval"):
            return "jsonl"
        return self.fmt

    def promptfoo_snapshot(self, raw: bytes, arm: Arm, digest: str) -> bytes:
        result = promptfoo.read(raw)
        if any(row.round is not None for row in result.rows):
            raise ValueError("promptfoo repeats are not allowed")
        if result.cache is not False:
            raise ValueError("runtimeOptions.cache must be false: use --no-cache")
        if not result.run_id:
            raise ValueError("missing or empty evalId")
        if not result.run_time:
            raise ValueError("missing or empty results.timestamp")
        if not result.tool_version:
            raise ValueError("missing or empty promptfoo tool version")
        if result.run_id in self.run_ids:
            raise ValueError("repeated promptfoo evalId")
        stamp = _timestamp(result.run_time)
        if stamp in self.timestamps[arm]:
            raise ValueError("repeated promptfoo timestamp")
        if self.tool_version is not None and result.tool_version != self.tool_version:
            raise ValueError("promptfoo tool version differs from discovery")
        self.run_ids.add(result.run_id)
        self.timestamps[arm].add(stamp)
        self.tool_version = result.tool_version
        return neutral_jsonl(result, digest, promptfoo.READER)

    def plugin_snapshot(self, raw: bytes, arm: Arm, digest: str) -> bytes:
        if digest in self.source_digests:
            raise ValueError("repeated claude plugin eval file bytes")
        result = claude_plugin_eval.read(raw, arm="with")
        if result.ablation != "none" or result.has_without:
            raise ValueError("check-change requires --ablation none")
        if any(row.round is not None for row in result.rows):
            raise ValueError("check-change requires --runs 1")
        if result.threshold != 0:
            raise ValueError("check-change requires --threshold 0")
        if not result.model or not result.judge_model:
            raise ValueError("check-change requires --model and --judge-model")
        if result.has_baseline_grader:
            raise ValueError("a baseline grader uses an external reference")
        if first := self.plugin_discovery:
            if result.tool_version != first.tool_version:
                raise ValueError("tool version differs from discovery")
            if (result.model, result.judge_model) != (first.model, first.judge_model):
                raise ValueError("--model or --judge-model differs from discovery")
            for task, definition in result.case_digests.items():
                if task not in first.case_digests:
                    raise ValueError("case name absent from discovery")
                if definition != first.case_digests[task]:
                    raise ValueError("case definition differs from discovery")
        if arm in self.plugins and self.plugins[arm] != result.plugin:
            raise ValueError(f"{arm} plugin name or version changed")
        times = {result.started_at, *result.run_times}
        if self.plugin_times & times:
            raise ValueError("repeated claude plugin eval startedAt")
        paths = set(result.trace_paths)
        if self.trace_paths & paths:
            raise ValueError("repeated claude plugin eval tracePath")
        if self.plugin_discovery is None:
            self.plugin_discovery = result
        if arm not in self.plugins:
            identity = json.dumps(result.plugin, ensure_ascii=False)
            self.record[-1] += f", plugin {escape_terminal(identity)}"
        if result.problem_notice is not None:
            self.record.append(result.problem_notice)
        self.plugins[arm] = result.plugin
        self.source_digests.add(digest)
        self.plugin_times.update(times)
        self.trace_paths.update(paths)
        self.tool_version = result.tool_version
        return neutral_jsonl(result, digest, claude_plugin_eval.READER)

    def register(self, name: str, content: str) -> None:
        path = self.root / name
        data = content.encode()
        with path.open("xb") as file:
            file.write(data)
        self.registration[path] = data

    def verify(self) -> None:
        for path, expected in self.registration.items():
            with _directory(path.parent) as directory, _regular(directory, path.name) as stream:
                if stream.read() != expected:
                    raise ValueError(f"registration changed: {path}")
        if self.last_decision is not None:
            path, data = self.last_decision
            with _directory(path.parent) as directory, _regular(directory, path.name) as stream:
                if stream.read() != data:
                    raise ValueError(f"decision changed: {path}")
        for path, digest in self.earlier_decisions.items():
            with _directory(path.parent) as directory, _regular(directory, path.name) as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                    raise ValueError(f"decision changed: {path}")

    def count_round(self, pairs: int, old: int, new: int) -> None:
        self.completed_pairs += pairs
        self.old_passes += old
        self.new_passes += new

    def verify_results(self) -> None:
        for capture in self.captures:
            capture.verify()

    def verify_taken_over(self) -> None:
        """The report compares every file taken over with the earlier manifest, so a campaign
        that it would refuse must not go on and must not get a verdict."""
        if self.taken_over:
            verify_copy(self.root, self.taken_over)

    def crash_notes(
        self, rule: RegisteredRule, decision: RegisteredDecision | None
    ) -> Sequence[str]:
        """The printed lines of record 0041. A fault here never changes the campaign's result."""
        if isinstance(rule, TunedRule) or decision is None or isinstance(decision, TunedDecision):
            return ()
        if decision.verdict is Verdict.ERROR:
            return ()
        if self.unchecked:
            return (UNCHECKED,)
        try:
            warning = crash_warning(
                rule, decision, self._scored, fmt=self.scored_format, recorded=self.crashes
            )
            return crash_lines(warning) if warning else ()
        except Exception:
            return (UNCHECKED,)

    def low_notes(self, rule: RegisteredRule, decision: RegisteredDecision | None) -> Sequence[str]:
        """The printed lines of record 0050. A fault here never changes the campaign's result."""
        if isinstance(rule, TunedRule) or decision is None or isinstance(decision, TunedDecision):
            return ()
        try:
            warning = low_warning(rule, decision, self._scored, fmt=self.scored_format)
            return low_lines(warning) if warning else ()
        except Exception:
            return (LOW_UNCHECKED,)

    def _scored(self, item: OutcomeInput) -> bytes:
        """The bytes of one snapshot that the decision was made from."""
        # As in _verify_digest: a pipe put in place of a snapshot must not block. The decision
        # of an earlier part names the directory where that part ran (record 0046).
        recorded = Path(item.path)
        path = self.root / recorded.parent.name / recorded.name
        with _directory(path.parent) as fd, _regular(fd, path.name) as stream:
            data = stream.read(os.fstat(stream.fileno()).st_size + 1)
        if hash_bytes(data) != item.sha256:
            raise ValueError("results changed")
        return data

    def save_decision(self, number: int, data: bytes) -> None:
        self.verify()
        self.verify_results()
        self.verify_taken_over()
        path = self.root / f"round-{number:03d}" / "decision.json"
        with path.open("xb") as file:
            file.write(data)
        self._keep_decision(path, data)

    def _keep_decision(self, path: Path, data: bytes) -> None:
        if self.last_decision is not None:
            prior_path, prior_data = self.last_decision
            self.earlier_decisions[prior_path] = hash_bytes(prior_data)
        self.last_decision = path, data

    def launch(self, arm: Arm, number: int) -> LaunchResult:
        try:
            if self.copies is None:
                return self._launch(arm, number)
            folder = self.root / (f"round-{number:03d}" if number else "discovery")
            try:
                result = self._launch(arm, number)
            except ValueError as exc:
                raise ValueError(self.copies.explain(arm, number, folder, str(exc))) from exc
            if self.failure_status is not None:
                self.failure_status = ("not comparable", self.failure_status[1])
            self.copies.after(arm, number, result[0].path, result[1])
            return result
        except (OSError, ValueError):
            if self.tracker and self.failure_status is not None:
                reason, status = self.failure_status
                folder = f"round-{number:03d}" if number else "discovery"
                record: dict[str, object] = dict(
                    round=number, arm=arm, reason=reason, status=status
                )
                if not number:
                    record["budget"] = self.tracker.plan_entry()
                self.register(f"{folder}/launch-failure.json", json.dumps(record) + "\n")
            raise

    def _launch(self, arm: Arm, number: int) -> LaunchResult:
        self.failure_status = None
        directory = self.root / (f"round-{number:03d}" if number else "discovery")
        directory.mkdir(exist_ok=True)
        reader = FOREIGN_READERS.get(self.fmt)
        suffix = reader.suffix if reader else {"junit": "xml"}.get(self.fmt, self.fmt)
        path = directory / f"{arm}.{suffix}"
        argv = fill_out(self.commands[arm], str(path))
        label = f"{directory.name}/{arm}"
        with _directory(directory) as fd:
            try:
                os.stat(path.name, dir_fd=fd, follow_symlinks=False)
            except FileNotFoundError:
                pass
            else:
                raise ValueError(f"result existed before launch: {path}")
            self.verify()
            self.verify_results()
            status = description = "could not start"
            group_stopped = False
            try:
                self.cancellation.launch_active = True
                try:
                    if self.tracker:
                        self.tracker.begin_launch()
                        # A signal during a durable debit is deferred like one
                        # during spawn. Retain the debit but do not start a child.
                        if self.cancellation.signum:
                            raise _Cancelled
                        self.failure_status = ("could not start", status)
                    if self.copies is not None:
                        self.copies.before(arm)
                        self.cancellation.launch_active = True  # its helpers end the hold
                    code, timed_out, cleanup_error = _execute(
                        argv,
                        arm,
                        number,
                        fd,
                        self.timeout,
                        self.cancellation,
                        self.fmt,
                        self.place if self.copies is None else self.copies.places[arm],
                    )
                    status = str(code)
                    group_stopped = cleanup_error is None
                finally:
                    self.cancellation.launch_active = False
                    if sig := self.cancellation.signum:
                        description = f"cancelled by {signal.Signals(sig).name} (exit {status})"
                        raise _Cancelled
                if timed_out and (group_stopped or not self.tracker):
                    status = f"timeout (exit {code})"
                    self.failure_status = ("timeout", status)
                    description = status
                    raise ValueError(f"{label}: {status}")
                accepted = reader.exit_codes if reader else (0, 1)
                if code < 0:
                    description = f"terminated by signal {-code} (exit {code})"
                elif code in accepted:
                    description = f"{'success' if code == 0 else 'test failure'} (exit {code})"
                else:
                    description = f"unexpected exit {code}"
                if cleanup_error:
                    self.failure_status = ("cleanup failed", status)
                    description += f" (cleanup failed: {cleanup_error})"
                    raise ValueError(f"{label}: {description}")
                if code not in accepted:
                    self.failure_status = ("unexpected exit", status)
                    hint = "" if path.exists() else quotes_hint(self.commands[arm], str(path))
                    raise ValueError(f"{label}: exit {code}{hint}")
                self.failure_status = ("invalid result", status)
            except (ValueError, _Cancelled):
                # A failed or timed-out launch can still leave a priced export. Only
                # inspect it once cleanup confirms that the group can no longer write.
                if group_stopped and self.tracker and self.fmt == "claude-plugin-eval":
                    with suppress(OSError, ValueError), _regular(fd, path.name) as source:
                        self.tracker.record_cost(claude_plugin_eval.launch_cost(source.read()))
                raise
            finally:
                self.record.append(f"{label}: {description}")
                exit_fd = os.open(
                    f"{arm}.exit", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666, dir_fd=fd
                )
                with os.fdopen(exit_fd, "w") as file:
                    file.write(status + "\n")
                self.verify()
            if not os.path.samestat(os.fstat(fd), directory.lstat()):
                raise ValueError(f"launch directory replaced: {directory}")
            snapshot = path.with_suffix(f".snapshot.{'jsonl' if reader else suffix}")

            def new_snapshot(name: str, flags: int) -> int:
                return os.open(name, flags, 0o600, dir_fd=fd)

            try:
                with _regular(fd, path.name) as source_file:
                    raw = source_file.read()
                if self.tracker:
                    self.tracker.record_cost(
                        claude_plugin_eval.launch_cost(raw)
                        if self.fmt == "claude-plugin-eval"
                        else None
                    )
                original_digest = hash_bytes(raw)
                content = self._convert(raw, arm, number, label)
                snapshot_digest = hash_bytes(content) if reader else original_digest
                with open(snapshot.name, "xb", opener=new_snapshot) as target:
                    target.write(content)
                capture = CapturedResult(path, snapshot, snapshot_digest, original_digest)
            except FileNotFoundError as exc:
                hint = quotes_hint(self.commands[arm], str(path))
                raise ValueError(f"missing results file: {exc.filename}{hint}") from exc

        self.captures.append(capture)
        capture.verify()
        return capture, self._outcomes(content, path, arm, number, label)

    def _convert(self, raw: bytes, arm: Arm, number: int, label: str) -> bytes:
        """The scored bytes of one result file, checked against every earlier file."""
        reader = FOREIGN_READERS.get(self.fmt)
        if reader is None:
            return raw
        try:
            content = reader.snapshot(self, raw, arm, hash_bytes(raw))
        except ValueError as exc:
            raise ValueError(f"{label}: {exc}") from exc
        if number and self.fmt == "promptfoo":
            # Record 0041: a fault in the warning never stops the comparison.
            try:
                self.crashes[arm][number] = promptfoo.crashes(promptfoo.read(raw))
            except Exception:
                self.unchecked = True
        return content

    def _outcomes(
        self, content: bytes, path: Path, arm: Arm, number: int, label: str
    ) -> dict[str, OutcomeValue | None]:
        try:
            source = content.decode("utf-8-sig")
            fmt = self.scored_format
            parsed = read_outcome_rows(
                source, fmt=fmt, path=str(path), arm=arm, position=number, tasks=self.tasks
            )
            if fmt == "junit":
                stamps = {
                    _timestamp(stamp)
                    for suite in ElementTree.fromstring(source).iter()
                    if suite.tag in {"testsuite", "testsuites"}
                    and (stamp := suite.get("timestamp")) is not None
                }
                if self.timestamps[arm] & stamps:
                    raise ValueError("repeated JUnit timestamp")
                self.timestamps[arm].update(stamps)
            if tuple(parsed.rounds) != (number,):
                raise ValueError(f"file round contradicts assigned round {number}")
        except Exception as exc:
            raise ValueError(f"{label}: {exc}") from exc
        return {row.task_id: row.outcome for row in parsed.rows}

    def _restore(self, arm: Arm, number: int) -> LaunchResult:
        """Take over a launch of an earlier part as if it had just finished (record 0046)."""
        directory = self.root / (f"round-{number:03d}" if number else "discovery")
        label = f"{directory.name}/{arm}"
        reader = FOREIGN_READERS.get(self.fmt)
        suffix = reader.suffix if reader else {"junit": "xml"}.get(self.fmt, self.fmt)
        path = directory / f"{arm}.{suffix}"
        snapshot = path.with_suffix(f".snapshot.{'jsonl' if reader else suffix}")
        with _directory(directory) as fd:
            with _regular(fd, snapshot.name) as stream:
                content = stream.read()
            try:
                with _regular(fd, path.name) as stream:
                    raw = stream.read()
            except FileNotFoundError:
                if reader:
                    raise ValueError(f"{label}: the original export was left out") from None
                raw = None
        if raw is None:
            capture = CapturedResult(snapshot, snapshot, hash_bytes(content))
        else:
            if self._convert(raw, arm, number, label) != content:
                raise ValueError(f"{label}: the results do not convert to their scored snapshot")
            capture = CapturedResult(path, snapshot, hash_bytes(content), hash_bytes(raw))
        self.captures.append(capture)
        return capture, self._outcomes(content, path, arm, number, label)

    def carry(self, rule: PausableRule, rounds: int) -> Carried:
        """Rebuild what the campaign knew after its completed rounds, in the registered order."""
        # A reader adds notices to the launch record. It lists only this command's launches.
        self.record = [""]
        try:
            return self._carry(rule, rounds)
        finally:
            self.record = []

    def _carry(self, rule: PausableRule, rounds: int) -> Carried:
        model = (
            IntervalDecision
            if isinstance(rule, IntervalRule)
            else kind_of(rule).decision
            if isinstance(rule, HistoryRule)
            else ChangeDecision
        )
        if tuple(sorted(self._restore("baseline", 0)[1])) != rule.tasks:
            raise ValueError("registered tasks differ from the discovery run")
        self.tasks = frozenset(rule.tasks)
        carried = Carried([], True, None, None)
        for number in range(1, rounds + 1):
            arms = arm_order(_rule_digest(rule), 0, number)
            results: dict[Arm, LaunchResult] = {arm: self._restore(arm, number) for arm in arms}
            pair, identical = count_results(rule, results, self.count_round)
            carried.prefix.append(pair)
            carried.identical &= identical
            path = self.root / f"round-{number:03d}" / "decision.json"
            with _directory(path.parent) as fd, _regular(fd, path.name) as stream:
                data = stream.read()
            self._keep_decision(path, data)
            carried.previous, carried.predecessor = model.model_validate_json(data), path
        return carried


@dataclass(frozen=True)
class _ForeignReader:
    name: str
    tool: str
    versions: tuple[str, ...]
    suffix: str
    exit_codes: tuple[int, ...]
    snapshot: Callable[[Campaign, bytes, Arm, str], bytes]
    env: dict[str, str] = field(default_factory=dict)


FOREIGN_READERS = {
    "promptfoo": _ForeignReader(
        promptfoo.READER,
        "promptfoo",
        promptfoo.TESTED_VERSIONS,
        "json",
        (0, 100),
        Campaign.promptfoo_snapshot,
        {"PROMPTFOO_FAILED_TEST_EXIT_CODE": "100"},
    ),
    "claude-plugin-eval": _ForeignReader(
        claude_plugin_eval.READER,
        "claude plugin eval",
        claude_plugin_eval.TESTED_VERSIONS,
        "json",
        (0,),
        Campaign.plugin_snapshot,
    ),
}


def discover_rule(
    snapshots: Sequence[Path],
    *,
    tasks: Sequence[str],
    digest: str,
    fmt: ScoredFormat,
    margin: str,
    max_rounds: int,
    for_change_rule: bool = False,
) -> OutcomeRule:
    """Register the inventory already parsed from the single discovery snapshot."""
    (snapshot,) = snapshots
    input_format(str(snapshot), fmt)
    _verify_digest(snapshot, digest)
    validate = outcome_rule_fields if for_change_rule else outcome_rule_from_mapping
    return rule_from_inventory(tasks, validate, margin=margin, max_rounds=max_rounds)


def _register(
    discovery: LaunchResult, fmt: ScoredFormat, margin: str, cap: int, *, v2: bool
) -> OutcomeRule:
    capture, outcomes = discovery
    discovered = discover_rule(
        [capture.snapshot],
        tasks=tuple(outcomes),
        digest=capture.digest,
        fmt=fmt,
        margin=margin,
        max_rounds=cap,
        for_change_rule=v2,
    )
    capture.verify()
    if discovered.tasks != tuple(sorted(outcomes)):
        raise ValueError("registered tasks differ from captured discovery ids")
    return discovered.model_copy(update={"fixed_before_runs": True})


def _rule_digest(rule: RegisteredRule) -> str:
    if isinstance(rule, IntervalRule | HistoryRule | TunedRule):
        return rule.digest()
    return rule_sha256(rule)


def _rule_options(
    rule: str | None,
    margin: str | None,
    cap: int | None,
    block_above: str | None,
    pass_below: str | None,
    cluster: Cluster | None,
    floor: str | None,
    critical: Sequence[str],
    critical_margin: str | None,
    example: bool,
    same: bool,
) -> tuple[str, str] | None:
    """Check opt-in rule options before discovery and return the two interval margins if used."""
    if rule is None:
        given = [
            name
            for name, value in (("--block-above", block_above), ("--pass-below", pass_below))
            if value is not None
        ]
        if given:
            verb = "require" if len(given) > 1 else "requires"
            raise ValueError(f"{' and '.join(given)} {verb} --rule interval")
        return None
    if rule in KINDS:  # check_change has refused what this rule does not take
        return None
    if rule in ("tuned", "bellman", "sparse", "centered", "centered-v2"):
        if margin is None or cap is None:
            raise ValueError(f"--rule {rule} requires --margin and --max-rounds")
        if floor is not None or critical or critical_margin is not None:
            raise ValueError(f"--rule {rule} cannot be combined with floor or critical options")
        if block_above is not None or pass_below is not None:
            raise ValueError(f"--rule {rule} uses --margin only, not interval margins")
        if example or same:
            raise ValueError(f"--rule {rule} cannot be combined with --example or --same")
        # Validate CLI spelling before launching discovery. Actual feasibility depends on N.
        if rule in ("bellman", "sparse", "centered", "centered-v2"):
            if cap != 20 or parse_margin(margin) not in ("1/50", "3/100"):
                raise ValueError(f"--rule {rule} requires --max-rounds 20 and --margin .02 or .03")
            if cluster not in (None, "none"):
                raise ValueError(f"--rule {rule} requires independent pairs (--cluster none)")
        else:
            build_tuned("preflight", ("task",), cap, margin=margin, cluster=cluster or "none")
        return None
    if rule != "interval":
        raise ValueError("--rule must be interval, tuned, bellman, sparse, centered or centered-v2")
    refused = [
        name
        for name, value in (
            ("--margin", margin is not None),
            ("--floor", floor is not None),
            ("--critical", bool(critical)),
            ("--critical-margin", critical_margin is not None),
            ("--cluster round", cluster == "round"),
        )
        if value
    ]
    if refused:
        raise ValueError(f"--rule interval cannot be combined with {', '.join(refused)}")
    refused = [name for name, value in (("--example", example), ("--same", same)) if value]
    if refused:
        raise ValueError(f"--rule interval cannot be combined with {' or '.join(refused)}")
    if cap is None:
        raise ValueError("--rule interval requires --max-rounds")
    # An empty value was given, so it is refused by build_rule and never read as absent.
    margins = (
        DEFAULT_BLOCK_ABOVE if block_above is None else block_above,
        DEFAULT_PASS_BELOW if pass_below is None else pass_below,
    )
    # One task stands in for the suite: the margins and the range of --max-rounds are
    # checked here, the pair budget and the plan after discovery.
    try:
        build_rule("margin-check", ("task",), cap, block_above=margins[0], pass_below=margins[1])
    except ValueError as exc:
        # With one margin given, the conflict is with the default of the other.
        if str(exc) != MARGIN_ORDER or (block_above is None) == (pass_below is None):
            raise
        if block_above is None:
            raise ValueError(
                f"--pass-below must be above the default --block-above {DEFAULT_BLOCK_ABOVE}"
            ) from None
        raise ValueError(
            f"--block-above must be below the default --pass-below {DEFAULT_PASS_BELOW}"
        ) from None
    return margins


def _history_problem(
    kind: HistoryKind, margin: str, cap: int, given: dict[str, bool]
) -> str | None:
    """Why this rule refuses its options (records 0049 and 0052), before anything starts."""
    refused = [name for name, value in given.items() if value]
    if refused:
        return f"--rule {kind.name} cannot be combined with {', '.join(refused)}"
    if not kind.first <= cap <= kind.most:
        return f"--rule {kind.name} requires --max-rounds from {kind.first} to {kind.most}"
    try:
        _check_margin_and_cap(margin, cap)
    except ValueError as exc:
        reason = str(exc)
        if reason == _NO_PASS_WITH_TIES:
            return (
                f"--margin {margin} is too small. This rule takes only margins that the standard "
                f"rule takes, and that one could not give PASS within {SUITE_MAX_PAIRS} pairs "
                "if both versions always agree"
            )
        return reason if reason.startswith("--margin") else f"--margin: {reason}"
    return None


def _plan_lines(rule: IntervalRule | HistoryRule, floors: dict[str, int | None]) -> list[str]:
    """The plan lines of records 0030, 0049 and 0052: the rule and its extremes or examples, for the
    interval rule the errored-pair headroom and for the others the first round for a verdict."""

    def when(key: str) -> str:
        value = floors[key]
        return "unreachable within cap" if value is None else f"round {value}"

    interval = isinstance(rule, IntervalRule)
    ties = (
        "PASS with all ties" if interval else "PASS if every task always passes with both versions"
    )
    lines = [rule_line(rule) if interval else kind_of(rule).line(rule)]
    if isinstance(rule, RandomOrderRule):
        lines += plan_examples(rule, floors)
    else:
        lines += [
            f"Earliest BLOCK: {when('earliest_block_round')} (all losses).",
            f"Earliest PASS: {when('earliest_pass_round')} (all gains).",
            f"{ties}: {when('never_differs_pass_round')}. These are extremes, not estimates.",
        ]
    if isinstance(rule, HistoryRule):
        first = rule.first_verdict_round
        early = (
            f"This rule gives no PASS or BLOCK before round {first} "
            f"({1 + 2 * first} launches including discovery)."
        )
        return [lines[0], early, *lines[1:]]
    headroom = floors["errored_headroom"]
    return [
        *lines,
        (
            "Errored pairs: with all ties, PASS is not reached, so no errored pair can be absorbed."
            if headroom is None
            else f"Errored pairs: with all other pairs tied, PASS is still reached by round "
            f"{rule.max_rounds} with at most {headroom} errored pairs. "
            f"More than {rule.max_errored_pairs} errored pairs end the campaign in ERROR."
        ),
    ]


def _ways_to_pass(kind: HistoryKind, tasks: int, cap: int) -> str:
    """What to change in a plan that cannot give PASS to a version that never differs."""
    ways = [f"more rounds (at most {kind.most})"] if cap < kind.most else []
    ways.append("a larger margin")
    if kind.tasks is None:
        ways.append("more tasks")
    elif tasks < kind.tasks:
        ways.append(f"more tasks (at most {kind.tasks})")
    *others, last = ways
    return f"{', '.join(others)} or {last}" if others else last


def _register_own(
    discovery: LaunchResult,
    fmt: ScoredFormat,
    cap: int,
    build: Callable[..., IntervalRule | HistoryRule],
    emit: Callable[[str], None],
    kind: HistoryKind | None = None,
) -> IntervalRule | HistoryRule:
    """Register a rule with a format of its own. build has its margins already.

    kind has the limits of a rule of records 0049 and 0052.
    """
    n = len(discovery[1])
    if kind and kind.tasks is not None and n > kind.tasks:
        raise ValueError(
            f"--rule {kind.name} takes at most {kind.tasks} tasks, but this comparison has {n}. "
            "Compare fewer tasks, or use another rule"
        )
    fewest = kind.first if kind else 0
    if n * cap > MAX_PAIRS:
        rounds = MAX_PAIRS // n
        fits = (
            f"at most {rounds} rounds"
            if rounds >= fewest
            else f"this rule needs at least {fewest} rounds, so at most {MAX_PAIRS // fewest} tasks"
        )
        raise ValueError(
            f"--max-rounds {cap} on {n} tasks exceeds {MAX_PAIRS} registered pairs ({fits})"
        )
    # The released registration checks the captured discovery. Its margin is not used.
    base = _register(discovery, fmt, "1/10", cap, v2=True)
    rule = build(base.suite_id, base.tasks, cap, score=base.score, pass_at_least=base.pass_at_least)
    try:
        rule.check_plan()
    except SuitePlanError:
        emit(
            f"arci check-change plan: {n} tasks, {cap} rounds, "
            f"at most {1 + 2 * cap} launches including discovery."
        )
        for line in _plan_lines(rule, rule.floors()):
            emit(line)
        if kind and isinstance(rule, HistoryRule):  # the standard plan check names no option
            # With a drawn order, PASS may be out of reach in some orders and not in others.
            fails = "can miss" if isinstance(rule, RandomOrderRule) else "cannot reach"
            raise ValueError(
                f"--max-rounds {cap} with --margin {rule.margin} {fails} PASS on {n} tasks "
                f"if both versions always agree. Use {_ways_to_pass(kind, n, cap)}"
            ) from None
        raise
    return rule


def _tuned_plan(rule: TunedRule) -> list[str]:
    floors = rule.floors()
    lines = [tuned_line(rule)]
    if rule.centered:
        stop = (
            centered_v2.stop_limit(len(rule.tasks), rule.margin_j // 2)
            if rule.centered_v2
            else centered.DESIGNS[len(rule.tasks), rule.margin_j // 2][1]
        )
        lines.append(
            f"The {rule.name.capitalize()} policy stops by round {stop}, "
            f"at most {1 + 2 * stop} launches including discovery."
        )
    for label, key in (
        ("Earliest PASS", "earliest_pass_round"),
        ("Earliest BLOCK", "earliest_block_round"),
        ("PASS with all ties", "never_differs_pass_round"),
    ):
        value = floors[key]
        when = "unreachable within cap" if value is None else f"round {value}"
        lines.append(f"{label}: {when}.")
    lines.append("These are extremes. The error tolerance applies to attempted arms at each look.")
    return lines


def _assess_prefix(
    rule: RegisteredRule,
    rule_path: Path,
    fmt: ScoredFormat,
    prefix: list[dict[Arm, CapturedResult]],
    previous: RegisteredDecision | None,
    predecessor: Path | None,
) -> RegisteredDecision:
    paths: dict[Arm, list[Path]] = {"baseline": [], "candidate": []}
    digests: dict[str, str] = {}
    for pair in prefix:
        for arm, capture in pair.items():
            capture.verify()
            paths[arm].append(capture.snapshot)
            digests[str(capture.snapshot)] = capture.digest
    if isinstance(rule, TunedRule):
        decision = _decide_tuned(
            rule, paths["baseline"], paths["candidate"], fmt=fmt, previous=predecessor
        )
    elif isinstance(rule, IntervalRule):
        decision = decide_interval(
            rule, paths["baseline"], paths["candidate"], fmt=fmt, previous=predecessor
        )
    elif isinstance(rule, HistoryRule):
        decision = decide_history(
            rule, paths["baseline"], paths["candidate"], fmt=fmt, previous=predecessor
        )
    elif isinstance(rule, ChangeRule):
        decision = decide_change(
            rule, paths["baseline"], paths["candidate"], fmt=fmt, previous=predecessor
        )
    else:
        decision = decide_outcomes(
            rule_path, paths["baseline"], paths["candidate"], fmt=fmt, previous=predecessor
        )
    if not decision.history:
        raise ValueError(" ".join(decision.reasons))
    if (
        decision.rule_sha256 != _rule_digest(rule)
        or decision.previous_sha256 != (previous.record_sha256 if previous else None)
        or decision.last_round_evaluated != len(prefix)
        or decision.rounds_supplied != len(prefix)
    ):
        raise ValueError("unexpected rule, predecessor or round in decision")
    for item in decision.inputs:
        if digests.pop(item.path, None) != item.sha256:
            raise ValueError("scored bytes differ from captured results")
    if digests:
        raise ValueError("decision omitted captured results")
    return decision


@overload
def run_rounds(
    order: Sequence[tuple[Arm, Arm]],
    launch: Callable[[Arm, int], LaunchResult],
    rule: OutcomeRule,
    rule_path: Path,
    fmt: ScoredFormat,
    save: Callable[[int, bytes], None],
    count: Callable[[int, int, int], None],
) -> tuple[OutcomeDecision, bool]: ...


@overload
def run_rounds(
    order: Sequence[tuple[Arm, Arm]],
    launch: Callable[[Arm, int], LaunchResult],
    rule: ChangeRule,
    rule_path: Path,
    fmt: ScoredFormat,
    save: Callable[[int, bytes], None],
    count: Callable[[int, int, int], None],
) -> tuple[ChangeDecision, bool]: ...


@overload
def run_rounds(
    order: Sequence[tuple[Arm, Arm]],
    launch: Callable[[Arm, int], LaunchResult],
    rule: IntervalRule,
    rule_path: Path,
    fmt: ScoredFormat,
    save: Callable[[int, bytes], None],
    count: Callable[[int, int, int], None],
) -> tuple[IntervalDecision, bool]: ...


@overload
def run_rounds(
    order: Sequence[tuple[Arm, Arm]],
    launch: Callable[[Arm, int], LaunchResult],
    rule: ReleasedRule,
    rule_path: Path,
    fmt: ScoredFormat,
    save: Callable[[int, bytes], None],
    count: Callable[[int, int, int], None],
    tracker: BudgetTracker | None,
    carried: Carried | None = None,
) -> tuple[ReleasedDecision | None, bool]: ...


def run_rounds(
    order: Sequence[tuple[Arm, Arm]],
    launch: Callable[[Arm, int], LaunchResult],
    rule: ReleasedRule,
    rule_path: Path,
    fmt: ScoredFormat,
    save: Callable[[int, bytes], None],
    count: Callable[[int, int, int], None],
    tracker: BudgetTracker | None = None,
    carried: Carried | None = None,
) -> tuple[ReleasedDecision | None, bool]:
    if isinstance(rule, TunedRule):
        raise ValueError("unreleased change rule")
    decision, identical = _run_registered(
        order, launch, rule, rule_path, fmt, save, count, tracker, carried
    )
    if isinstance(decision, TunedDecision):
        raise ValueError("unreleased decision")
    return decision, identical


def count_results(
    rule: RegisteredRule,
    results: dict[Arm, LaunchResult],
    count: Callable[[int, int, int], None],
) -> tuple[dict[Arm, CapturedResult], bool]:
    """Count the passes of one round. Return its captures and whether both sides were equal."""
    a, b = results["baseline"][1], results["candidate"][1]
    count(
        len(rule.tasks),
        sum(v == "pass" for v in a.values()),
        sum(v == "pass" for v in b.values()),
    )
    captures: dict[Arm, CapturedResult] = {arm: result[0] for arm, result in results.items()}
    return captures, len(a) == len(rule.tasks) and a == b


def _run_registered(
    order: Sequence[tuple[Arm, Arm]],
    launch: Callable[[Arm, int], LaunchResult],
    rule: RegisteredRule,
    rule_path: Path,
    fmt: ScoredFormat,
    save: Callable[[int, bytes], None],
    count: Callable[[int, int, int], None],
    tracker: BudgetTracker | None = None,
    carried: Carried | None = None,
) -> tuple[RegisteredDecision | None, bool]:
    start = carried or Carried([], True, None, None)
    prefix, identical = list(start.prefix), start.identical
    previous, predecessor = start.previous, start.predecessor
    for number, arms in enumerate(order[len(prefix) :], len(prefix) + 1):
        if tracker and not tracker.admit_round()[0]:
            return previous, identical
        results: dict[Arm, LaunchResult] = {arm: launch(arm, number) for arm in arms}
        pair, same = count_results(rule, results, count)
        identical &= same
        prefix.append(pair)
        decision = _assess_prefix(rule, rule_path, fmt, prefix, previous, predecessor)
        save(number, (decision.model_dump_json(indent=2) + "\n").encode())
        predecessor = rule_path.parent / f"round-{number:03d}/decision.json"
        if (
            decision.verdict is not Verdict.INCONCLUSIVE
            or number == len(order)
            or (isinstance(decision, TunedDecision) and decision.held)
        ):
            return decision, identical
        previous = decision
    raise ValueError("empty round plan")


def campaign_format_v2(
    cluster: Cluster | None = None,
    floor: str | None = None,
    critical: Sequence[str] = (),
    critical_margin: str | None = None,
    max_launches: int | None = None,
    max_minutes: str | None = None,
    max_cost_usd: str | None = None,
    provenance: bool = False,
) -> bool:
    options = (cluster, floor, critical_margin, max_launches, max_minutes, max_cost_usd)
    return any(option is not None for option in options) or bool(critical) or provenance


_NO_PASS_WITH_TIES = "--margin cannot establish PASS with all ties within 100000 registered pairs"


def _check_margin_and_cap(margin: str, cap: int | None) -> int:
    """Validate --margin and --max-rounds; return the all-ties PASS pair count."""
    if cap is not None and not 1 <= cap <= SUITE_MAX_PAIRS:
        raise ValueError("--max-rounds must be between 1 and 100000")
    if not 0 < parse_rational(margin) < 1:
        raise ValueError("--margin must be in (0, 1)")
    ceiling = OutcomeRule.model_validate(
        {
            "schema_version": "arci-outcomes/1",
            "suite_id": "margin-check",
            "tasks": ["task"],
            "margin": margin,
            "max_rounds": SUITE_MAX_PAIRS,
            "fixed_before_runs": False,
        }
    )
    min_pairs = never_differs_pass_round(rule_of(ceiling))
    if min_pairs is None:
        raise ValueError(_NO_PASS_WITH_TIES)
    return min_pairs


def ledger_warning(limit: int, floors: dict[str, int | None]) -> str | None:
    """Use only the precommitted budget and the registered rule's plan."""
    rounds = (limit - 1) // 2
    earliest = floors["earliest_pass_round"]
    ties = floors["never_differs_pass_round"]
    if earliest is None or earliest > rounds:
        reason = "PASS is unreachable even if the candidate wins every task."
    elif ties is None or ties > rounds:
        reason = "PASS is unreachable with all ties, even if both versions always succeed."
    else:
        return None
    return (
        f"Warning: the ledger ceiling of {limit} launches including discovery allows "
        f"{rounds} complete rounds. {reason} The registered rule still applies."
    )


def _run(
    campaign: Campaign,
    baseline: str,
    candidate: str,
    margin: str,
    cap: int | None,
    plan_only: bool,
    emit: Callable[[str], None],
    cluster: Cluster | None,
    floor: str | None,
    critical: Sequence[str],
    critical_margin: str | None,
    v2: bool,
    interval: tuple[str, str] | None = None,
    ledger_limit: int | None = None,
    single_margin: ResearchRule | None = None,
    history: HistoryKind | None = None,
    plan_note: str = "",
) -> int:
    # The opt-in rules have already validated their options before discovery.
    min_pairs = 0 if interval or single_margin else _check_margin_and_cap(margin, cap)
    _require_exit_observer()
    if campaign.tracker:
        campaign.tracker.start()
    if campaign.copies is not None:
        campaign.copies.start(emit)
    discovery = campaign.launch("baseline", 0)
    if campaign.tracker and campaign.tracker.opening is not None:
        from arci.low_campaign import run

        tasks = list(_register(discovery, "jsonl", margin, 20, v2=True).tasks)
        code = run(
            campaign,
            tasks,
            discovery[0].digest,
            baseline,
            candidate,
            margin,
            emit,
            campaign.tracker.opening,
        )
        _pass_counts(campaign, emit)
        _launch_record(campaign, emit)
        return code
    if cap is None:
        # Each round contributes one pair per task to the all-ties floor.
        n = len(discovery[1])
        cap = max(
            default_max_rounds(n), min_pairs if cluster == "round" else (min_pairs + n - 1) // n
        )
    registered: RegisteredRule
    if single_margin:
        if single_margin in ("bellman", "sparse", "centered", "centered-v2") and len(
            discovery[1]
        ) not in (
            100,
            200,
        ):
            raise ValueError(f"--rule {single_margin} requires 100 or 200 registered tasks")
        base = _register(discovery, campaign.scored_format, "1/10", cap, v2=True)
        registered = build_tuned(
            base.suite_id,
            base.tasks,
            cap,
            margin=margin,
            cluster=cluster or "none",
            score=base.score,
            pass_at_least=base.pass_at_least,
            bellman=single_margin == "bellman",
            sparse=single_margin == "sparse",
            centered=single_margin == "centered",
            centered_v2=single_margin == "centered-v2",
        )
        try:
            registered.check_plan()
        except SuitePlanError:
            for line in _tuned_plan(registered):
                emit(line)
            raise
        fields = registered.rule_fields()
    elif interval:
        build = partial(build_rule, block_above=interval[0], pass_below=interval[1])
        registered = _register_own(discovery, campaign.scored_format, cap, build, emit)
        fields = registered.rule_fields()
    elif history:
        build = partial(history.build, margin=margin)
        registered = _register_own(discovery, campaign.scored_format, cap, build, emit, history)
        fields = registered.rule_fields()
    else:
        registered = _register(discovery, campaign.scored_format, margin, cap, v2=v2)
        if v2:
            registered = extend_rule(
                registered, cluster or "none", floor, critical, critical_margin
            )
        fields = rule_fields(registered)
    rule_path = campaign.root / "rule.yaml"
    campaign.register(rule_path.name, yaml.safe_dump(fields, sort_keys=False))
    rule = (
        _load_research_rule(rule_path)
        if single_margin
        else load_registered_rule(rule_path)
        if v2
        else load_rule(rule_path)
    )
    if rule != registered:
        raise ValueError("registered rule differs from captured discovery rule")
    digest = _rule_digest(rule)
    campaign.register("rule.sha256", digest + "\n")
    order = [arm_order(digest, 0, r) for r in range(1, rule.max_rounds + 1)]
    # Record 0030: a plan of the interval rule has no margin key.
    terms: dict[str, object]
    if isinstance(rule, TunedRule):
        terms = dict(
            rule=rule.name,
            margin=rule.margin,
            cluster=rule.cluster,
            stake=rule.stake,
            max_error_rate=rule.max_error_rate,
        )
    elif isinstance(rule, IntervalRule):
        terms = dict(
            rule="interval",
            block_above=rule.block_above,
            pass_below=rule.pass_below,
            stake_64ths=rule.stake_64ths,
        )
    elif isinstance(rule, HistoryRule):
        terms = plan_terms(rule)
    else:
        terms = dict(margin=rule.margin)
    plan: dict[str, object] = dict(
        baseline=baseline,
        candidate=candidate,
        format=campaign.fmt,
        **terms,
        max_rounds=rule.max_rounds,
        timeout_seconds=campaign.timeout,
        tasks=rule.tasks,
        rule_sha256=digest,
        arm_order=order,
    )
    if campaign.copies is not None:
        plan.update(campaign.copies.plan())
    if campaign.tracker:
        plan["budget"] = campaign.tracker.plan_entry()
    reader = FOREIGN_READERS.get(campaign.fmt)
    if reader:
        plan.update(
            reader=reader.name,
            scored_format=campaign.scored_format,
            tool_version=campaign.tool_version,
        )
    if first := campaign.plugin_discovery:
        plan.update(
            model=first.model,
            judge_model=first.judge_model,
            case_digests=first.case_digests,
            baseline_plugin=first.plugin,
        )
    campaign.register("plan.json", json.dumps(plan, indent=2) + "\n")
    emit(
        f"arci check-change plan: {len(rule.tasks)} tasks, {rule.max_rounds} rounds, "
        f"at most {1 + 2 * rule.max_rounds} launches including discovery."
    )
    floors: dict[str, int | None] | None = None
    if isinstance(rule, TunedRule):
        for line in _tuned_plan(rule):
            emit(line)
    elif isinstance(rule, IntervalRule | HistoryRule):
        floors = rule.floors()
        for line in _plan_lines(rule, floors):
            emit(line)
        if history and floors["never_differs_pass_round"] is None:
            # This is no refusal: the check of the random-order rule must not look at its order.
            ways = _ways_to_pass(history, len(rule.tasks), rule.max_rounds)
            emit(
                "In this order, PASS is out of reach if both versions always agree. What helps: "
                f"{ways}. Do not start again with the same settings to get another order."
            )
        if plan_note:
            emit(plan_note)
    elif isinstance(rule, ChangeRule):
        floors = rule.design.floors(cap)
        emit(
            f"Cluster: {rule.cluster}. PASS threshold 40. "
            f"BLOCK threshold {rule.design.block_threshold}."
        )
        for label, value in zip(
            ("Earliest PASS", "Earliest BLOCK", "PASS with all ties (both pass)"),
            floors.values(),
            strict=True,
        ):
            when = "unreachable within cap" if value is None else f"round {value}"
            emit(f"{label}: {when}.")
        if cap < 3:
            emit("max_rounds below 3: few looks")
    else:
        stats = rule_of(rule)
        warnings = check_rule_plan(stats)
        emit(f"Earliest PASS: round {earliest_pass_round(stats)} (all wins).")
        block = earliest_block_round(stats)
        when = "unreachable within cap" if block is None else f"round {block}"
        emit(f"Earliest BLOCK: {when} (all losses).")
        emit(
            f"PASS with all ties: round {never_differs_pass_round(stats)}. "
            "These are extremes, not estimates."
        )
        for warning in warnings:
            emit(warning)
    if ledger_limit is not None and floors is not None:
        warning = ledger_warning(ledger_limit, floors)
        if warning:
            # The transcript is private until settlement. Send just the
            # pre-score warning to the operator before starting round one.
            print(warning, file=sys.stderr, flush=True)
            emit(warning)
    campaign.verify()
    if plan_only:
        campaign.verify_results()
        return 0

    campaign.tasks = frozenset(rule.tasks)
    return _evaluate(campaign, rule, rule_path, order, emit, in_ledger=ledger_limit is not None)


def _continue(campaign: Campaign, resumed: Resumed, emit: Callable[[str], None]) -> int:
    """Take over the finished rounds of a paused campaign and run the next ones (record 0046)."""
    _require_exit_observer()
    if campaign.tracker is None:
        raise ValueError("a continued campaign needs a budget record")
    root, check, rounds = campaign.root, resumed.check, resumed.rounds
    cap = resumed.rule.max_rounds
    emit(f"arci check-change continues a campaign after round {rounds} of {cap}.")
    emit(f"Campaign: {escape_terminal(str(resumed.source))}")
    emit("The rule, the tasks, the order and both commands come from it:")
    for arm, command in campaign.commands.items():
        emit(f"  {arm}: {escape_terminal(shlex.join(command))}")
    for notice in resumed.notices:
        emit(escape_terminal(notice))
    copy_campaign(resumed.source, check, rounds, root)
    for name in REGISTRATION:
        campaign.registration[root / name] = check.evidence[name]
    for name, data in earlier_files(check).items():
        path = root / name
        path.parent.mkdir(exist_ok=True)
        with path.open("xb") as file:
            file.write(data)
        campaign.registration[path] = data
    campaign.register(CONTINUED, resumed.link.encode())
    campaign.taken_over = rounds
    campaign.verify_taken_over()
    rule_path = root / "rule.yaml"
    rule = load_registered_rule(rule_path)
    if rule != resumed.rule:
        raise ValueError("registered rule differs from the campaign that was continued")
    carried = campaign.carry(resumed.rule, rounds)
    campaign.verify()
    campaign.verify_results()
    digest = _rule_digest(rule)
    order = [arm_order(digest, 0, r) for r in range(1, rule.max_rounds + 1)]
    return _evaluate(campaign, resumed.rule, rule_path, order, emit, carried=carried)


def _place(campaign: Path) -> tuple[str, str] | None:
    """Both directories of the command that continues a campaign, if it can name them."""
    try:
        place = str(Path.cwd()), str(campaign)
    except OSError:  # removed while the campaign ran: only a printed line needs it
        return None
    # A name that the terminal shows in another spelling would make a command that fails.
    return place if all(escape_terminal(p) == p.replace("\\", "\\\\") for p in place) else None


def _standing(
    campaign: Campaign, decision: RegisteredDecision, cap: int, *, continued: bool
) -> Standing:
    critical: list[str] = []
    floor = uneven = False
    if isinstance(decision, ChangeDecision):
        last = decision.history[-1]
        critical = [c.task_id for c in last.critical_block if c.crossed]
        floor = last.floor_block is not None and last.floor_block.crossed
    elif isinstance(decision, CaseHistoryDecision):
        look = decision.history[-1]
        uneven = "spread" in (look.pass_hold, look.block_hold)
    kind = kind_of(decision) if isinstance(decision, HistoryDecision) else None
    pause = None
    # Record 0047: with --against the copies are gone, so there is nothing to continue.
    if campaign.tracker and campaign.tracker.reasons and campaign.copies is None:
        pause = Pause(
            campaign.tracker.plan_entry(),
            continued=continued,
            largest=campaign.tracker.largest,
            place=_place(campaign.root),
        )
    return Standing(
        decision.verdict,
        decision.last_round_evaluated,
        cap,
        [(t.task_id, t.counts.minus, t.counts.plus) for t in decision.tasks],
        critical=critical,
        floor=floor,
        interval=isinstance(decision, IntervalDecision),
        first=kind.first if kind else 1,
        most=kind.most if kind else None,
        uneven=uneven,
        pause=pause,
        over=OVER if continued else "",
        ci=os.environ.get("GITHUB_ACTIONS") == "true" or campaign.copies is not None,
        against=campaign.copies is not None,
    )


def _evaluate(
    campaign: Campaign,
    rule: RegisteredRule,
    rule_path: Path,
    order: Sequence[tuple[Arm, Arm]],
    emit: Callable[[str], None],
    *,
    in_ledger: bool = False,
    carried: Carried | None = None,
) -> int:
    """Run the registered rounds that are left and print the verdict."""
    reader = FOREIGN_READERS.get(campaign.fmt)
    if isinstance(rule, TunedRule):
        decision, identical = _run_registered(
            order,
            campaign.launch,
            rule,
            rule_path,
            campaign.scored_format,
            campaign.save_decision,
            campaign.count_round,
            campaign.tracker,
        )
    else:
        decision, identical = run_rounds(
            order,
            campaign.launch,
            rule,
            rule_path,
            campaign.scored_format,
            campaign.save_decision,
            campaign.count_round,
            campaign.tracker,
            carried,
        )

    warnings = (*campaign.crash_notes(rule, decision), *campaign.low_notes(rule, decision))
    if campaign.cancellation.signum:  # the warnings took the signal for a fault
        raise _Cancelled
    campaign.verify()
    campaign.verify_results()
    campaign.verify_taken_over()
    emit("arci check-change verdict")
    if campaign.tracker and campaign.tracker.reasons:
        campaign.stop_reason = (
            "stopped by budget" if decision else "stopped by budget before any evaluated round"
        )
        emit(f"{campaign.stop_reason}: {', '.join(campaign.tracker.reasons)}")
    elif isinstance(decision, TunedDecision) and decision.stop_reason is not None:
        campaign.stop_reason = decision.stop_reason
    elif decision:
        campaign.stop_reason = {
            Verdict.PASS: "crossing",
            Verdict.BLOCK: "crossing",
            Verdict.INCONCLUSIVE: "cap",
            Verdict.ERROR: "error",
        }[decision.verdict]
    if decision is None:
        if not isinstance(rule, TunedRule) and not in_ledger:
            emit(NO_ROUND)
        emit("VERDICT: INCONCLUSIVE (exit 2)")
        _launch_record(campaign, emit)
        return 2
    n_tasks = len(rule.tasks)
    if isinstance(rule, IntervalRule):
        loss = ""  # no single allowed loss; render_interval names both margins
    else:
        points = 100 * parse_rational(rule.margin)
        loss = rule.margin + (f", {points} points" if points.denominator == 1 else "")
    if isinstance(decision, TunedDecision):
        emit(render_tuned(decision))
    elif isinstance(decision, IntervalDecision):
        emit(render_interval(decision))
    elif isinstance(decision, HistoryDecision):
        emit(kind_of(decision).render(decision))
    elif isinstance(decision, ChangeDecision):
        emit(render_change(decision))
    elif decision.verdict is Verdict.PASS:
        emit(
            f"PASS: on these {n_tasks} tasks the new version is not worse than the old one by "
            f"more than the allowed loss of {loss}. It does not say the new version is better."
        )
    elif decision.verdict is Verdict.BLOCK:
        emit(
            f"BLOCK: on these {n_tasks} tasks the new version is worse than the old one by "
            f"more than the allowed loss of {loss}."
        )
    elif decision.verdict is Verdict.INCONCLUSIVE:
        emit(
            f"INCONCLUSIVE: after {decision.last_round_evaluated} rounds the runs do not decide "
            "either way. That is an answer, not a failure: there is not enough evidence yet."
        )
    else:
        emit(ERROR_SENTENCE)
    # Records 0041 and 0050: printed, never sealed, and the verdict stays as it is.
    for line in warnings:
        emit(line)
    _pass_counts(campaign, emit)
    if not isinstance(decision, TunedDecision) and not in_ledger:
        # Record 0046: printed, never sealed.
        standing = _standing(campaign, decision, rule.max_rounds, continued=carried is not None)
        for line in next_lines(next_steps(standing, escape_terminal)):
            emit(line)
    if isinstance(decision, OutcomeDecision):
        block_text = render_terminal(decision).rstrip("\n")
        emit(_with_scope_line(block_text, decision, n_tasks))
        if re.search(
            r"^\d+" + re.escape(TERMINAL_TASK_OVERFLOW.format(n="")) + "$", block_text, re.M
        ):
            emit(f"Full task table: round-{decision.last_round_evaluated:03d}/decision.json")
    if reader and campaign.tool_version is not None:
        version = escape_terminal(campaign.tool_version)
        emit(
            f"Results from {reader.tool} {version}, read by {reader.name}. "
            f"To check one: arci convert --from {campaign.fmt} "
            "round-001/baseline.json --out check.jsonl"
        )
    _launch_record(campaign, emit)
    emit(
        f"Absolute passes: baseline {sum(t.baseline_successes for t in decision.tasks)}, "
        f"candidate {sum(t.candidate_successes for t in decision.tasks)}."
    )
    if identical and (not isinstance(rule, ChangeRule) or rule.floor is None):
        emit(
            "Warning: identical outcomes for every task in every evaluated round. "
            "A deterministic command can reach PASS even when both sides always fail."
        )
    losses = [t for t in decision.tasks if t.counts.minus >= 2]
    if losses:
        emit("Tasks lost in two or more rounds:")
    for task in losses:
        emit(f"  {escape_terminal(task.task_id)}: {task.counts.minus} losses")
    # Record 0038: printed for every rule, never sealed, and the verdict stays as it is.
    for line in task_warning(decision.tasks, decision.last_round_evaluated, decision.verdict):
        emit(line)
    return decision.exit_code


CANCELLATION_LINE = "ERROR: the campaign was cancelled, so there is no verdict."
ERROR_SENTENCE = "ERROR: the campaign could not be completed, so there is no verdict."


def _with_scope_line(block: str, decision: OutcomeDecision, tasks: int) -> str:
    """The released verdict block with the scope line after its VERDICT line (record 0036)."""
    if decision.verdict is Verdict.ERROR or not decision.last_round_evaluated:
        return block
    lines = block.split("\n")
    for index, line in enumerate(lines):
        if line.startswith("VERDICT: "):
            lines.insert(index + 1, scope_line(tasks))
            break
    return "\n".join(lines)


def _pass_counts(campaign: Campaign, emit: Callable[[str], None]) -> None:
    n = campaign.completed_pairs
    if n:
        emit(
            f"Old version passed {campaign.old_passes} of {n} task runs. "
            f"New version passed {campaign.new_passes} of {n}."
        )


def _launch_record(campaign: Campaign, emit: Callable[[str], None]) -> None:
    reader = FOREIGN_READERS.get(campaign.fmt)
    if (
        reader
        and campaign.tool_version is not None
        and campaign.tool_version not in reader.versions
    ):
        version = escape_terminal(campaign.tool_version)
        emit(f"Notice: {reader.name} was not tested with {reader.tool} version {version}.")
    emit("Launch record (discovery excluded from scoring):")
    for entry in campaign.record:
        emit("  " + entry)


def campaign_index(root: Path, fmt: str) -> list[str]:
    """Format relative file names in the released transcript order."""

    def index_order(path: Path) -> tuple[str, int, Path]:
        folder = path.parts[0]
        if match := re.fullmatch(r"round-([0-9]+)", folder):
            return "round-", int(match[1]), path
        return folder, 0, path

    paths = (p.relative_to(root) for p in root.rglob("*") if not p.is_dir())
    ordered = sorted(paths, key=index_order if fmt in FOREIGN_READERS else None)
    return ["  " + escape_terminal(str(path)) for path in ordered]


def check_change(
    *,
    baseline: str | None,
    candidate: str | None,
    fmt: ChangeFormat,
    margin: str | None,
    max_rounds: int | None,
    timeout_seconds: float,
    out_dir: str | None,
    plan_only: bool,
    cluster: Cluster | None = None,
    floor: str | None = None,
    critical: Sequence[str] = (),
    critical_margin: str | None = None,
    max_launches: int | None = None,
    max_minutes: str | None = None,
    max_cost_usd: str | None = None,
    provenance: bool = False,
    example: bool = False,
    same: bool = False,
    judge_check: Sequence[str] | None = None,
    rule: str | None = None,
    block_above: str | None = None,
    pass_below: str | None = None,
    against: Against | None = None,
    ledger: Path | None = None,
    campaign_id: str | None = None,
    pause_after: int | None = None,
    cases: CaseOptions | None = None,
) -> int:
    problem, plan_note, own = None, "", None
    if cases is None and rule is not None and (kind := KINDS.get(rule)):
        max_rounds = kind.most if max_rounds is None else max_rounds
        problem = _history_problem(
            kind,
            "1/10" if margin is None else margin,
            max_rounds,
            {
                "--floor": floor is not None,
                "--critical": bool(critical),
                "--critical-margin": critical_margin is not None,
                "--cluster round": cluster == "round",
                "--block-above": block_above is not None,
                "--pass-below": pass_below is not None,
                "--example": example,
                "--same": same,
                "--ledger": ledger is not None,
                "--campaign-id": campaign_id is not None,
            },
        )
        if problem is None and (pause_after or 0) >= max_rounds == kind.most:
            problem = (  # a larger --max-rounds would be refused as well
                f"--pause-after must be below {kind.most} with --rule {kind.name}, "
                f"which allows at most {kind.most} rounds"
            )
        if max_launches is not None and max_launches < 1 + 2 * kind.first:
            plan_note = (
                f"Warning: this budget ends before round {kind.first}, so there can be no "
                "PASS or BLOCK with it."
            )
            # Without a round there is nothing to continue, and the Action cannot continue.
            in_action = os.environ.get("GITHUB_ACTIONS") == "true"
            if max_launches > 2 and against is None and not in_action:
                plan_note += " When the campaign pauses, you can continue it."
    elif cases is not None or rule == "random-cases":
        from arci.case_campaign import CaseCourse, options_problem

        problem = options_problem(
            rule,
            cases,
            fmt,
            {
                "--against": against is not None,
                "--max-rounds": max_rounds is not None,
                "--max-launches": max_launches is not None,
                "--max-cost-usd": max_cost_usd is not None,
                "--pause-after": pause_after is not None,
                "--floor": floor is not None,
                "--critical": bool(critical),
                "--critical-margin": critical_margin is not None,
                "--cluster round": cluster == "round",
                "--block-above": block_above is not None,
                "--pass-below": pass_below is not None,
                "--example": example,
                "--same": same,
                "--ledger": ledger is not None,
                "--campaign-id": campaign_id is not None,
            },
        )
        own = CaseCourse(cases)
    elif rule not in (None, "interval", "low-disagreement"):
        problem = (
            "--rule must be interval, case-history, random-order, random-cases or low-disagreement"
        )
    if problem is None and pause_after is not None:
        problem = _pause_problem(pause_after, max_rounds, max_launches, ledger, against)
        max_launches = 1 + 2 * pause_after
    if problem:
        print("arci check-change verdict")
        print(ERROR_SENTENCE)
        print(problem)
        return 3
    return _launch_campaign(
        baseline=baseline,
        candidate=candidate,
        fmt=fmt,
        margin=margin,
        max_rounds=max_rounds,
        timeout_seconds=timeout_seconds,
        out_dir=out_dir,
        plan_only=plan_only,
        cluster=cluster,
        floor=floor,
        critical=critical,
        critical_margin=critical_margin,
        max_launches=max_launches,
        max_minutes=max_minutes,
        max_cost_usd=max_cost_usd,
        provenance=provenance,
        example=example,
        same=same,
        judge_check=judge_check,
        rule=rule,
        block_above=block_above,
        pass_below=pass_below,
        ledger=ledger,
        campaign_id=campaign_id,
        against=against,
        plan_note=plan_note,
        own=own,
    )


def _pause_problem(
    rounds: int,
    cap: int | None,
    max_launches: int | None,
    ledger: Path | None,
    against: Against | None,
) -> str | None:
    if max_launches is not None:
        return "--pause-after and --max-launches set the same budget: use one of them"
    if ledger is not None:
        return "--pause-after cannot be combined with --ledger: that campaign cannot be continued"
    if against is not None:
        return "--pause-after cannot be combined with --against: that campaign cannot be continued"
    if rounds < 1:
        return "--pause-after must be at least 1"
    if cap is None or cap <= rounds:
        return (
            "--pause-after requires a larger --max-rounds: it is the number of rounds that the "
            "whole comparison may use"
        )
    return None


def _launch_campaign(
    *,
    baseline: str | None,
    candidate: str | None,
    fmt: ChangeFormat,
    margin: str | None,
    max_rounds: int | None,
    timeout_seconds: float,
    out_dir: str | None,
    plan_only: bool,
    cluster: Cluster | None = None,
    floor: str | None = None,
    critical: Sequence[str] = (),
    critical_margin: str | None = None,
    max_launches: int | None = None,
    max_minutes: str | None = None,
    max_cost_usd: str | None = None,
    provenance: bool = False,
    example: bool = False,
    same: bool = False,
    judge_check: Sequence[str] | None = None,
    rule: str | None = None,
    block_above: str | None = None,
    pass_below: str | None = None,
    ledger: Path | None = None,
    campaign_id: str | None = None,
    against: Against | None = None,
    plan_note: str = "",
    own: OwnCourse | None = None,
) -> int:
    if rule == "low-disagreement":
        if (
            ledger is None
            or not provenance
            or fmt != "jsonl"
            or cluster not in (None, "none")
            or max_rounds not in (None, 20)
            or margin is None
            or critical
            or judge_check
            or any(
                v is not None
                for v in (
                    floor,
                    critical_margin,
                    max_launches,
                    max_minutes,
                    max_cost_usd,
                    block_above,
                    pass_below,
                )
            )
        ):
            print(
                "ERROR: low-disagreement requires an enrolled ledger, --provenance, "
                "unclustered JSONL, explicit margin and 20 rounds without overrides.",
                file=sys.stderr,
            )
            return 3
        max_rounds = 20
    if (ledger is None) != (campaign_id is None):
        print("ERROR: --ledger and --campaign-id must be used together.", file=sys.stderr)
        return 3
    if ledger is not None:
        if rule not in (None, "interval", "low-disagreement"):
            print("ERROR: historical research rules cannot enter the ledger.", file=sys.stderr)
            return 3
        if plan_only or example or same:
            print("ERROR: the ledger requires an evaluated, non-example campaign.", file=sys.stderr)
            return 3
        if os.name != "posix":
            print("ERROR: ledger campaigns require a supported POSIX runner.", file=sys.stderr)
            return 3
    v2 = example or campaign_format_v2(
        cluster,
        floor,
        critical,
        critical_margin,
        max_launches,
        max_minutes,
        max_cost_usd,
        provenance,
    )
    # Opt-in rules and ledger campaigns require sealed version-2 evidence.
    v2 = v2 or rule is not None or ledger is not None or against is not None
    cancellation = _Cancellation()
    check = _check_change
    if against is not None:
        from arci.change_against import with_copies

        check = with_copies(_check_change, against, cancellation)
    try:
        with cancellation.listen_v2() if v2 else nullcontext():
            code = check(
                baseline=baseline,
                candidate=candidate,
                fmt=fmt,
                margin=margin,
                max_rounds=max_rounds,
                timeout_seconds=timeout_seconds,
                out_dir=out_dir,
                plan_only=plan_only,
                cluster=cluster,
                floor=floor,
                critical=critical,
                critical_margin=critical_margin,
                max_launches=max_launches,
                max_minutes=max_minutes,
                max_cost_usd=max_cost_usd,
                example=example,
                same=same,
                judge_check=judge_check,
                v2=v2,
                cancellation=cancellation,
                rule=rule,
                block_above=block_above,
                pass_below=pass_below,
                ledger=ledger,
                campaign_id=campaign_id,
                plan_note=plan_note,
                own=own,
            )
    except _Cancelled:
        # A version-1 campaign handles its own signals. One gets here if it came while the
        # caller's handlers were replaced or put back.
        return _interrupted(cancellation)
    if v2 and cancellation.signum:
        return 128 + cancellation.signum
    return code


def _refuse_on_judge(runs: Sequence[str]) -> int | None:
    """Run the judge check before anything starts; return the exit code if it refuses."""
    from arci.judge import gate_on_judge

    decision, code = gate_on_judge(runs)
    if code is None:
        return None
    print("arci check-change verdict")
    if decision.verdict is Verdict.ERROR:
        print(ERROR_SENTENCE)
        print(escape_terminal("the judge check could not be completed: " + decision.reasons[0]))
    else:
        print(
            "VERDICT: INCONCLUSIVE (exit 2). No run started: the judge check answered "
            f"{decision.verdict.value}, so the judge is not shown to be stable enough to gate on."
        )
    return code


def _check_change(
    *,
    baseline: str | None,
    candidate: str | None,
    fmt: ChangeFormat,
    margin: str | None,
    max_rounds: int | None,
    timeout_seconds: float,
    out_dir: str | None,
    plan_only: bool,
    cluster: Cluster | None = None,
    floor: str | None = None,
    critical: Sequence[str] = (),
    critical_margin: str | None = None,
    max_launches: int | None = None,
    max_minutes: str | None = None,
    max_cost_usd: str | None = None,
    v2: bool,
    cancellation: _Cancellation,
    example: bool = False,
    same: bool = False,
    judge_check: Sequence[str] | None = None,
    rule: str | None = None,
    block_above: str | None = None,
    pass_below: str | None = None,
    ledger: Path | None = None,
    campaign_id: str | None = None,
    copies: Copies | None = None,
    plan_note: str = "",
    own: OwnCourse | None = None,
) -> int:
    try:
        if copies is not None:
            baseline = candidate = copies.command(
                baseline=baseline,
                candidate=candidate,
                example=example,
                same=same,
                ledger=ledger,
            )
        low = rule == "low-disagreement"
        if low and (
            margin is None or parse_rational(margin) not in (Fraction(1, 50), Fraction(3, 100))
        ):
            raise ValueError("low-disagreement supports only 2 or 3 percentage points")
        interval = _rule_options(
            None if low or own else rule,
            margin,
            max_rounds,
            block_above,
            pass_below,
            cluster,
            floor,
            critical,
            critical_margin,
            example,
            same,
        )
        if margin is None:
            # An absent --margin is the released default. The interval rule never reads it.
            margin = "1/10"
        if example:
            if baseline is not None or candidate is not None or plan_only:
                raise ValueError(
                    "--example supplies both commands and requires an evaluated campaign"
                )
            command = [sys.executable, "-m", "arci.examples.change_fixture"]
            baseline = shlex.join([*command, "old", "{out}"])
            candidate = shlex.join([*command, "old" if same else "new", "{out}"])
            fmt = "jsonl"
        elif same:
            raise ValueError("--same requires --example")
        if baseline is None or candidate is None:
            raise ValueError("--baseline and --candidate are required, or --against with --command")
        budget = None
        environment = None
        if v2:
            try:
                budget = Budget(
                    max_launches,
                    Fraction(max_minutes) if max_minutes is not None else None,
                    Fraction(max_cost_usd) if max_cost_usd is not None else None,
                )
            except ZeroDivisionError as exc:
                raise ValueError("budget denominator must be nonzero") from exc
            budget.validate_format(fmt)
            environment = build_provenance(
                templates=(baseline, candidate),
                fmt=fmt,
                git=capture_git(Path.cwd(), (Path.cwd() / "arci-changes",)),
                env=os.environ,
                now=datetime.now(UTC),
            )

        commands: dict[Arm, list[str]] = {
            "baseline": shlex.split(baseline),
            "candidate": shlex.split(candidate),
        }
        for arm, args in commands.items():
            if not any("{out}" in arg for arg in args):
                raise ValueError(f"--{arm} must contain {{out}}")
        if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
            raise ValueError("--timeout-seconds must be positive and finite")
        if out_dir is not None and os.path.lexists(out_dir):
            Path(out_dir).absolute().mkdir(parents=True)  # raises the usual "File exists"
        single_margin: ResearchRule | None = (
            rule if rule in ("tuned", "bellman", "sparse", "centered", "centered-v2") else None
        )
        history = None if rule is None else KINDS.get(rule)
        early = judge_check or ledger is not None or copies is not None
        if early and interval is None and single_margin is None:
            _check_margin_and_cap(margin, max_rounds)
        if judge_check:
            refused = _refuse_on_judge(judge_check)
            if refused is not None:
                return refused
        if copies is not None and environment is not None:
            # Record 0047: a PASS is worth something only if the old version can lose this much.
            loss = Fraction(interval[1] if interval else margin) if floor is None else None
            copies.prepare(loss)
            environment["against"] = copies.record
            commands = {"baseline": copies.argv, "candidate": copies.argv}
        execute = partial(
            _write_campaign,
            copies=copies,
            commands=commands,
            fmt=fmt,
            timeout_seconds=timeout_seconds,
            cancellation=cancellation,
            baseline=baseline,
            candidate=candidate,
            margin=margin,
            max_rounds=max_rounds,
            plan_only=plan_only,
            cluster=cluster,
            floor=floor,
            critical=critical,
            critical_margin=critical_margin,
            v2=v2,
            interval=interval,
            history=history,
            single_margin=single_margin,
            environment=environment,
            example=example,
            plan_note=plan_note,
            own=own,
        )
        if ledger is not None:
            from arci.ledger_cli import run_with_ledger

            if budget is None or campaign_id is None:
                raise ValueError("missing ledger identity or launch budget")
            _require_exit_observer()
            return run_with_ledger(ledger, campaign_id, budget, out_dir, execute, low=low)
        tracker = BudgetTracker(budget) if budget is not None else None
        root = campaign_directory(out_dir)
    except (ValueError, OSError) as exc:
        print("arci check-change verdict")
        print(ERROR_SENTENCE)
        print(escape_terminal(str(exc)))
        return 3
    return execute(root, tracker, None)[0]


def continue_campaign(
    *,
    resume: Path,
    out_dir: str | None,
    max_launches: int | None = None,
    max_minutes: str | None = None,
    max_cost_usd: str | None = None,
    pause_after: int | None = None,
) -> int:
    """Run the next registered rounds of a paused campaign in a new directory (record 0046)."""
    from arci.change_resume import NotContinued, load, parse_budget

    begun = time.monotonic()
    if out_dir is not None and ".." in Path(out_dir).parts:
        # mkdir would create every folder before a "..", and one of them may lie in the campaign.
        out_dir = os.path.realpath(out_dir)
    cancellation = _Cancellation()
    try:
        with cancellation.listen_v2():
            try:
                budget = parse_budget(pause_after, max_launches, max_minutes, max_cost_usd)
                saved = load(resume, out_dir, budget)
                if cancellation.signum:  # a reader below took the signal for a fault
                    raise _Cancelled
                _require_exit_observer()
                root = campaign_directory(out_dir)
            except (NotContinued, OSError, ValueError) as exc:
                if cancellation.signum:
                    raise _Cancelled from exc
                shown = escape_terminal(str(resume))
                print(f"Not continued: {escape_terminal(str(exc))}", file=sys.stderr)
                print(f"No command was started and {shown} was not changed.", file=sys.stderr)
                return 3
            rule = saved.resumed.rule
            try:
                code, _ = _write_campaign(
                    root,
                    BudgetTracker(budget, largest=saved.largest, begun=begun),
                    None,
                    commands={arm: shlex.split(text) for arm, text in saved.commands.items()},
                    fmt=saved.fmt,
                    timeout_seconds=saved.timeout,
                    cancellation=cancellation,
                    baseline=saved.commands["baseline"],
                    candidate=saved.commands["candidate"],
                    margin="",
                    max_rounds=rule.max_rounds,
                    plan_only=False,
                    cluster=rule.cluster,
                    floor=None,
                    critical=(),
                    critical_margin=None,
                    v2=True,
                    interval=(rule.block_above, rule.pass_below)
                    if isinstance(rule, IntervalRule)
                    else None,
                    history=kind_of(rule) if isinstance(rule, HistoryRule) else None,
                    single_margin=None,
                    environment=saved.environment,
                    example=False,
                    resumed=saved.resumed,
                )
            except OSError:
                # The transcript cannot be written, for example on a full disk.
                print(OVER if cancellation.spawned else UNTOUCHED, file=sys.stderr)
                raise
    except _Cancelled:
        return _interrupted(cancellation)
    return 128 + cancellation.signum if cancellation.signum else code


def campaign_directory(out_dir: str | None) -> Path:
    if out_dir is None:
        parent = Path.cwd() / "arci-changes"
        new = not parent.exists()
        parent.mkdir(exist_ok=True)
        if new:  # git add -A must not add the records
            (parent / ".gitignore").write_text("*\n")
        return Path(tempfile.mkdtemp(dir=parent))
    root = Path(out_dir).absolute()
    root.mkdir(parents=True)
    return root


class OwnCourse(Protocol):
    """A rule whose campaign does not run in rounds (record 0054)."""

    def run(
        self,
        campaign: Campaign,
        emit: Callable[[str], None],
        *,
        baseline: str,
        candidate: str,
        margin: str,
        plan_only: bool,
    ) -> int: ...

    def conditions(self) -> str: ...

    def index(self, lines: list[str]) -> list[str]: ...


def _write_campaign(
    root: Path,
    tracker: BudgetTracker | None,
    destination: Path | None,
    *,
    copies: Copies | None = None,
    commands: dict[Arm, list[str]],
    fmt: ChangeFormat,
    timeout_seconds: float,
    cancellation: _Cancellation,
    baseline: str,
    candidate: str,
    margin: str,
    max_rounds: int | None,
    plan_only: bool,
    cluster: Cluster | None,
    floor: str | None,
    critical: Sequence[str],
    critical_margin: str | None,
    v2: bool,
    interval: tuple[str, str] | None,
    history: HistoryKind | None,
    single_margin: ResearchRule | None,
    environment: dict[str, object] | None,
    example: bool,
    resumed: Resumed | None = None,
    plan_note: str = "",
    own: OwnCourse | None = None,
) -> tuple[int, str | None]:
    """A ledger campaign defers verdict output until settlement and publication."""
    campaign = Campaign(
        root,
        commands,
        fmt,
        timeout_seconds,
        copies=copies,
        tracker=tracker,
        cancellation=cancellation,
    )
    digest: str | None = None
    with (root / "verdict.txt").open("x", encoding="utf-8") as transcript:

        def emit(line: str) -> None:
            print(line, file=transcript, flush=True)
            if destination is None:
                try:
                    print(stream_text(line, sys.stdout), flush=True)
                except BrokenPipeError:
                    if not cancellation.signum:
                        raise
                    silence_broken_pipe()  # such as tee, which the same signal ended

        told = False

        def over() -> None:
            # Record 0046: a started launch belongs to a registered round.
            nonlocal told
            if resumed and not told:
                emit(OVER if cancellation.spawned else UNTOUCHED)
                told = True  # only now: a signal while it is printed must not lose the line

        def run_campaign() -> int:
            try:
                # V1 restores the caller's handlers before writing its index.
                with nullcontext() if v2 else campaign.cancellation.listen():
                    try:
                        if environment is not None:
                            campaign.register(
                                "provenance.json",
                                json.dumps(environment, sort_keys=True, indent=2) + "\n",
                            )
                        code = (
                            _continue(campaign, resumed, emit)
                            if resumed
                            else own.run(
                                campaign,
                                emit,
                                baseline=baseline,
                                candidate=candidate,
                                margin=margin,
                                plan_only=plan_only,
                            )
                            if own
                            else _run(
                                campaign,
                                baseline,
                                candidate,
                                margin,
                                max_rounds,
                                plan_only,
                                emit,
                                cluster,
                                floor,
                                critical,
                                critical_margin,
                                v2,
                                interval,
                                ledger_limit=(
                                    tracker.budget.max_launches if destination and tracker else None
                                ),
                                single_margin=single_margin,
                                history=history,
                                plan_note=plan_note,
                            )
                        )
                        if plan_only:
                            _launch_record(campaign, emit)
                    except (_Cancelled, ValueError, OSError) as exc:
                        # A final evidence check may also fail as a cancelled launch unwinds.
                        if not (sig := campaign.cancellation.signum):
                            raise
                        emit(CANCELLATION_LINE)
                        if not isinstance(exc, _Cancelled):
                            emit(escape_terminal(str(exc)))
                        _launch_record(campaign, emit)
                        over()
                        code = 128 + sig
            except (ValueError, OSError) as exc:
                campaign.stop_reason = "error"
                emit("arci check-change verdict")
                emit(ERROR_SENTENCE)
                _pass_counts(campaign, emit)
                emit("VERDICT: ERROR (exit 3)")
                emit(escape_terminal(str(exc)))
                _launch_record(campaign, emit)
                over()
                code = 3
            return code

        try:
            code = run_campaign()
            if tracker and tracker.started:
                emit("Budget summary: " + json.dumps(tracker.summary(), sort_keys=True))
            if tracker and tracker.opening is not None:
                emit(ASSUMPTIONS)
            elif single_margin is not None:
                if single_margin in ("centered", "centered-v2") and plan_only:
                    emit(
                        CENTERED_V2_WARNING if single_margin == "centered-v2" else CENTERED_WARNING
                    )
                emit(tuned_assumptions(cluster or "none"))
            elif interval:
                emit(interval_assumptions())
            elif history:
                emit(history.conditions())
            elif own:
                emit(own.conditions())
            else:
                emit(assumptions(cluster or "none") if v2 else ASSUMPTIONS)
            emit(f"Files in {escape_terminal(str(destination or root))}:")

            index = campaign_index(root, fmt)
            if own:
                index = own.index(index)
            for position, line in enumerate(index, 1):
                if position < len(index) or destination is not None:
                    emit(line)
                    continue
                # A complete transcript means the terminal accepted the entire index.
                try:
                    print(stream_text(line, sys.stdout), flush=True)
                except BrokenPipeError:
                    silence_broken_pipe()
                    if v2:
                        raise
                    return 3, None
                print(line, file=transcript, flush=True)
            if v2:
                if code > 3:
                    verdict_line, reason = CANCELLATION_LINE, "cancelled"
                elif plan_only and code == 0:
                    # A registered plan has an inventory, but no evaluated verdict.
                    verdict_line, reason = "", "plan only"
                else:
                    verdict = (
                        Verdict.PASS,
                        Verdict.BLOCK,
                        Verdict.INCONCLUSIVE,
                        Verdict.ERROR,
                    )[code]
                    verdict_line, reason = (
                        f"VERDICT: {verdict} (exit {code})",
                        campaign.stop_reason,
                    )
                digest = write_manifest(root, verdict_line=verdict_line, stop_reason=reason)
        except _Cancelled:
            if not v2:
                raise
            emit(CANCELLATION_LINE)
            over()
            return 128 + campaign.cancellation.signum, None
        except (OSError, ValueError) as exc:
            if not v2:
                raise
            if isinstance(exc, BrokenPipeError):
                silence_broken_pipe()
            emit(f"ERROR: campaign finalization failed: {escape_terminal(str(exc))}")
            emit("VERDICT: ERROR (exit 3)")
            over()
            return 3, None
        if digest is not None:
            # Once the footer is written, cancellation must never append to this transcript.
            print(digest, file=transcript, flush=True)
    if digest is not None and destination is None:
        try:
            print(digest, flush=True)
        except BrokenPipeError:
            silence_broken_pipe()
            return 3, None
    if example and code in (0, 1, 2):
        from arci.change_report import change_report

        return change_report(root, None, None, redact_task_ids=False), digest
    return code, digest
