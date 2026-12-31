"""Decide whether a paused campaign can be continued, before anything runs (record 0046).

Everything here only reads. A refusal names the first reason in the order of the record, so that
a user sees why the campaign cannot go on and not a failure further along.
"""

from __future__ import annotations

import json
import os
import platform
import re
import shlex
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from fractions import Fraction
from pathlib import Path
from typing import cast

from arci import __version__
from arci.change import (
    CANCELLATION_LINE,
    FOREIGN_READERS,
    Campaign,
    ChangeFormat,
    PausableRule,
    Resumed,
)
from arci.change_budget import Budget, BudgetTracker
from arci.change_manifest import (
    CONTINUED,
    EARLIER,
    Continuation,
    ManifestCheck,
    carried,
    conclusion,
    read_unverified,
    registered_plan,
)
from arci.change_next import OVER, UNTOUCHED, started_in, usd
from arci.change_provenance import build_provenance, capture_git
from arci.change_report import Verified, verify_campaign
from arci.importers import loads_json
from arci.suite_schedule import Arm

UNSEEN = (
    "ARCI cannot see a change in other folders, ignored files, installed packages, environment "
    "variables or the model behind the agent. If one of them changed, start a new comparison."
)
_RESEARCH = ("tuned", "bellman", "sparse", "centered", "centered-v2", "low-disagreement")
_STOPPED = {
    "crossing": "it already has a verdict",
    "cap": "it used all its registered rounds, and its cap cannot be raised afterwards",
    "error": "it ended in ERROR, and a campaign that ended cannot go on. Its verdict.txt says why",
    "cancelled": "it was cancelled, and a campaign that ended cannot go on",
    "plan only": "it holds only a plan and no evaluated round",
    "stopped by budget before any evaluated round": "it has no evaluated round. Start a new "
    "comparison with a larger budget",
}


_PERHAPS = (
    "It may have run part of the next round, so do not continue the earlier directory again. "
    "Start a new comparison instead."
)
_VERDICTS = {"PASS": "crossing", "BLOCK": "crossing", "INCONCLUSIVE": "cap", "ERROR": "error"}


class NotContinued(ValueError):
    """The reason why a campaign cannot be continued. Nothing was started or written."""


@dataclass(frozen=True)
class Saved:
    """A campaign that can be continued, and the settings that come from it."""

    resumed: Resumed
    commands: dict[Arm, str]
    fmt: ChangeFormat
    timeout: float
    largest: Fraction | None
    environment: dict[str, object]


def parse_budget(
    pause_after: int | None,
    max_launches: int | None,
    max_minutes: str | None,
    max_cost_usd: str | None,
) -> Budget:
    """The budget of this command alone. A continued campaign launches no discovery."""
    if pause_after is not None:
        if max_launches is not None:
            raise NotContinued(
                "--pause-after and --max-launches set the same budget: use one of them"
            )
        if pause_after < 1:
            raise NotContinued("--pause-after must be at least 1")
        max_launches = 2 * pause_after
    if max_launches is not None and max_launches < 2:
        raise NotContinued("one round needs 2 launches, so --max-launches must be at least 2")
    try:
        budget = Budget(
            max_launches,
            Fraction(max_minutes) if max_minutes is not None else None,
            Fraction(max_cost_usd) if max_cost_usd is not None else None,
        )
    except (ValueError, ZeroDivisionError) as exc:
        raise NotContinued(f"the budget is not valid: {exc}") from exc
    if budget.max_minutes == 0:
        raise NotContinued("--max-minutes 0 allows no round")
    return budget


def _inside(path: Path, campaign: Path) -> bool:
    """Whether a path is the campaign directory or would lie in it, under any spelling."""
    resolved = Path(os.path.realpath(path))  # Path.resolve raises on a link that loops
    return any(
        entry == campaign or (entry.exists() and entry.samefile(campaign))
        for entry in (resolved, *resolved.parents)
    )


def _is_campaign(source: Path) -> None:
    if not os.path.lexists(source):
        raise NotContinued("there is no such directory")
    if source.is_symlink():
        raise NotContinued("this is a symbolic link. Give the directory that it points to")
    names = ("manifest.json", "plan.json", "verdict.txt")
    if not any(os.path.lexists(source / name) for name in names):
        inside = any(source.glob("*/verdict.txt"))
        hint = ". It holds campaigns, so give the directory of one of them" if inside else ""
        raise NotContinued(f"this is not a campaign directory{hint}")


def _the_one_before(root: Path, lines: Sequence[str]) -> str:
    """For a continued campaign that ended: whether the directory before it can go on instead."""
    for line in (OVER, UNTOUCHED):
        if line in lines:
            return f". {line}"
    try:
        rounds = Continuation.decode(read_unverified(root, CONTINUED).encode()).rounds
    except (ValueError, RecursionError):
        return ""
    # It was killed. The folder of a round is made just before its first command starts.
    return f". {_PERHAPS if (root / f'round-{rounds + 1:03d}').exists() else UNTOUCHED}"


def _finished(root: Path) -> None:
    """Refuse by the recorded conclusion, before the evidence is verified."""
    lines = read_unverified(root, "verdict.txt").splitlines()
    before = _the_one_before(root, lines)
    if not os.path.lexists(root / "manifest.json"):
        # The plain command never writes a manifest, so its transcript has to do.
        plan = registered_plan(root)
        plain = plan is not None and "budget" not in plan
        verdicts = [m[1] for line in lines if (m := re.match(r"VERDICT: ([A-Z]+) ", line))]
        stop = _VERDICTS.get(verdicts[-1]) if verdicts else None
        if stop is None and CANCELLATION_LINE in lines:
            stop = "cancelled"
        if stop in ("error", "cancelled") or (stop and plain):
            raise NotContinued(_STOPPED[stop] + before)
        if plain:
            ran = (root / "round-001").exists()
            raise NotContinued("it did not finish" if ran else _STOPPED["plan only"])
        raise NotContinued(f"it did not finish: its manifest is missing{before}")
    try:
        _, stop = conclusion(root)
    except (OSError, ValueError, RecursionError) as exc:
        raise NotContinued("its manifest cannot be read") from exc
    if reason := _STOPPED.get(stop):
        raise NotContinued(reason + (before if stop in ("error", "cancelled") else ""))


def _verified(root: Path) -> tuple[Verified, ManifestCheck, PausableRule]:
    plan = registered_plan(root) or {}
    if "against" in plan:
        raise NotContinued("it used --against, and its copies of the two versions are gone")
    if plan.get("rule") in _RESEARCH:
        raise NotContinued("it belongs to a research rule, and those cannot be continued")
    if plan.get("rule") == "random-cases":
        raise NotContinued("a campaign with --rule random-cases cannot be continued")
    try:
        found = verify_campaign(root)
    except (OSError, ValueError, ArithmeticError, RecursionError, RuntimeError) as exc:
        raise NotContinued(
            "its evidence does not verify. `arci change-report` fails on it too"
        ) from exc
    if found.in_ledger:
        raise NotContinued("it belongs to a launch ledger, which accounts for whole campaigns")
    check, rule = found.manifest, found.rule
    if not found.paused or check is None or not isinstance(rule, PausableRule):
        raise NotContinued("it did not pause on a budget with rounds left")
    if found.missing_exports:
        raise NotContinued(
            "the original exports were left out of it, and without them ARCI cannot see a "
            "repeated result. Use the complete directory"
        )
    return found, check, rule


def _records(check: ManifestCheck) -> list[dict[str, object]]:
    """The provenance of every part, the first one first."""
    names = sorted(n for n in check.evidence if EARLIER.fullmatch(n) and "/provenance" in n)
    records = [loads_json(check.evidence[n].decode()) for n in (*names, "provenance.json")]
    return [cast("dict[str, object]", record) for record in records]


def _campaigns(check: ManifestCheck) -> set[Path]:
    """The directory of every part, as its own evidence gives it."""
    found: set[Path] = set()
    for name, data in check.evidence.items():
        if name.endswith("/decision.json"):
            for item in json.loads(data)["inputs"]:
                found.add(Path(item["path"]).parent.parent)
        elif name.endswith("verdict.txt"):
            # A part without a new round has no decision of its own.
            for line in data.decode().splitlines():
                if line.startswith("Files in ") and line.endswith(":"):
                    found.add(Path(line[len("Files in ") : -1]))
    # Only a directory that still holds a finished campaign, never the checkout around it.
    return {path for path in found if os.path.isfile(path / "manifest.json")}


def _git_notices(
    records: list[dict[str, object]], now: dict[str, object] | None
) -> tuple[str, ...]:
    commit = now["commit"] if now else None
    notices: list[str] = []
    recorded: list[Mapping[str, object]] = []
    for record in records:
        if isinstance(git := record.get("git"), dict):
            recorded.append(cast("dict[str, object]", git))
    for git in recorded:
        if git.get("commit") == commit:
            continue
        here = f"this checkout is at {commit}" if commit else "there is no Git commit here"
        if git.get("dirty") is False:
            raise NotContinued(
                f"the finished rounds ran at Git commit {git.get('commit')} and {here}, so the "
                "agent may not be the same. To go back to it: "
                f"git switch --detach {shlex.quote(str(git.get('commit')))}"
            )
        notices.append(
            f"Warning: finished rounds ran at Git commit {git.get('commit')} with uncommitted "
            f"changes or untracked files, and {here}."
        )
    if len(recorded) < len(records):
        notices.append("Warning: no Git commit was recorded for the finished rounds.")
    elif not notices and any(git.get("dirty") is not False for git in recorded):
        notices.append(
            "Warning: finished rounds ran with uncommitted changes or untracked files, so ARCI "
            "cannot tell whether the files are still the same."
        )
    if now and now["dirty"]:
        notices.append(
            "Warning: there are uncommitted changes or untracked files in this checkout now."
        )
    return tuple(dict.fromkeys(notices))


def _environment_notices(records: list[dict[str, object]]) -> tuple[str, ...]:
    current = {
        "ARCI": ("arci_version", __version__),
        "Python": ("python_version", platform.python_version()),
        "operating system": ("system", platform.system()),
        "machine type": ("machine", platform.machine()),
    }
    notices: list[str] = []
    for name, (key, value) in current.items():
        earlier = dict.fromkeys(str(r.get(key)) for r in records if r.get(key) != value)
        if earlier:
            notices.append(
                f"Warning: finished rounds used {name} {' and '.join(earlier)}. This command uses "
                f"{value}."
            )
    return tuple(notices)


def _left_behind(check: ManifestCheck, rounds: int) -> tuple[str, ...]:
    names = sorted(
        name
        for name in check.files
        if name not in check.evidence and name not in check.missing and not carried(name, rounds)
    )
    if not names:
        return ()
    more = f" and {len(names) - 3} more" if len(names) > 3 else ""
    return (
        "Warning: only discovery/ and the finished rounds are taken over. These files are not in "
        f"the new directory: {', '.join(names[:3])}{more}. A command that needs one will fail.",
    )


def _start_directory(check: ManifestCheck, here: Path) -> None:
    recorded = started_in(check.evidence["verdict.txt"].decode().splitlines())
    if recorded is None:
        return
    try:
        elsewhere = os.path.isdir(recorded) and not os.path.samefile(recorded, here)
    except OSError:  # as good as gone: on another machine this path says nothing
        elsewhere = False
    if elsewhere:
        raise NotContinued(
            f"it started in {recorded}, and a command with relative paths would fail here. "
            "Run this command there"
        )


def load(source: Path, out_dir: str | None, budget: Budget) -> Saved:
    """Verify a campaign and return what continues it, or refuse with the reason."""
    _is_campaign(source)
    root, here = source.resolve(), Path.cwd()
    target = Path(out_dir).absolute() if out_dir is not None else here / "arci-changes"
    if _inside(here, root):
        raise NotContinued(
            "the current directory is inside it, and a file written there would break its seal"
        )
    if _inside(target, root):
        raise NotContinued(
            "the new directory would lie inside it and break its seal. Choose another one with "
            "--out-dir"
        )
    _finished(root)
    found, check, rule = _verified(root)
    plan, rounds = found.plan, found.report.rounds
    fmt = cast(ChangeFormat, plan["format"])
    commands: dict[Arm, str] = {
        "baseline": str(plan["baseline"]),
        "candidate": str(plan["candidate"]),
    }
    if not all("{out}" in text for text in commands.values()):
        raise NotContinued("its commands do not contain {out}")
    try:
        # The new directory gets the same files, so a fault shows here, before it exists.
        Campaign(
            root,
            {arm: shlex.split(text) for arm, text in commands.items()},
            fmt,
            0,
            tracker=BudgetTracker(budget),
        ).carry(rule, rounds)
    except (OSError, ValueError) as exc:
        raise NotContinued(f"its results cannot be read again: {exc}") from exc
    # First, because in the wrong place there is another commit or none.
    _start_directory(check, here)
    records = _records(check)
    now = capture_git(here, (root, target, here / "arci-changes", *_campaigns(check)))
    notices = _git_notices(records, now)
    largest = max(check.costs.values(), default=None)
    if budget.max_cost_usd is not None:
        budget_format = FOREIGN_READERS.get(fmt)
        if largest is None or budget_format is None:
            raise NotContinued("--max-cost-usd needs the recorded cost of an earlier launch")
        if 2 * largest > budget.max_cost_usd:
            raise NotContinued(
                f"one more round may cost {usd(2 * largest)} USD, twice the most expensive launch "
                "so far, and --max-cost-usd is below that"
            )
    tracker = BudgetTracker(budget)
    return Saved(
        Resumed(
            source=root,
            check=check,
            rule=rule,
            rounds=rounds,
            link=Continuation(check.digest, rounds, tracker.plan_entry()),
            notices=(
                *notices,
                *_environment_notices(records),
                *_left_behind(check, rounds),
                UNSEEN,
            ),
        ),
        commands,
        fmt,
        float(cast("int | float", plan["timeout_seconds"])),
        largest,
        build_provenance(
            templates=(commands["baseline"], commands["candidate"]),
            fmt=fmt,
            git=now,
            env=os.environ,
            now=datetime.now(UTC),
        ),
    )
