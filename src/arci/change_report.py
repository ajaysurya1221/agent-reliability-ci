"""Verify a completed change campaign and render only its public report fields."""

from __future__ import annotations

import json
import os
import re
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, field, replace
from decimal import Decimal
from fractions import Fraction
from functools import cache
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from typing import TYPE_CHECKING, cast

from arci._change_history import conditions, effective_limit
from arci._change_history import decide_tuned as _decide_tuned
from arci._change_history import load_registered_rule as _load_research_rule
from arci.change import (
    ASSUMPTIONS,
    CANCELLATION_LINE,
    FOREIGN_READERS,
    PausableRule,
    RegisteredDecision,
    RegisteredRule,
    silence_broken_pipe,
)
from arci.change_case_history import (
    FIRST_VERDICT,
    CaseHistoryDecision,
    CaseHistoryRule,
    Hold,
    omitted_pairs,
    past_crossing,
    readable_wealth,
)
from arci.change_interval import (
    GRID,
    NO_LOWER,
    NO_UPPER,
    IntervalDecision,
    IntervalLook,
    IntervalRule,
    points,
    rule_text,
)
from arci.change_interval import assumptions as interval_assumptions
from arci.change_manifest import (
    EXPORT,
    Continuation,
    ManifestCheck,
    previous_part,
    runs_single_tasks,
    verify_manifest,
)
from arci.change_next import OVER, UNTOUCHED, Pause, Standing, next_steps
from arci.change_next import markdown as next_markdown
from arci.change_provenance import CI_FIELDS
from arci.change_random_order import THRESHOLD, RandomOrderDecision
from arci.change_rule import (
    ChangeDecision,
    ChangeLook,
    ChangeRule,
    Component,
    assumptions,
    errored_round_flags,
    markdown_label,
    scope_line,
)
from arci.change_tuned import (
    CENTERED_V2_WARNING,
    CENTERED_WARNING,
    SPARSE_WARNING,
    TunedDecision,
    TunedRule,
)
from arci.change_tuned import assumptions as tuned_assumptions
from arci.convert import neutral_jsonl
from arci.crashes import crash_warning
from arci.crashes import warning_markdown as crash_markdown
from arci.hashing import hash_bytes, hash_record
from arci.history_rules import (
    KINDS,
    HistoryDecision,
    HistoryRule,
    decide_history,
    kind_of,
    plan_terms,
)
from arci.importers import loads_json, promptfoo
from arci.low_launches import low_warning
from arci.low_launches import warning_markdown as low_markdown
from arci.outcome_report import escape_terminal
from arci.outcome_schema import OutcomeDecision, OutcomeInput, OutcomeTaskCounts
from arci.outcomes import (
    decide_change,
    decide_interval,
    decide_outcomes,
    read_outcome_rows,
    rule_of,
    rule_sha256,
)
from arci.per_task import TaskCounts, warning_markdown
from arci.random_order_replay import load_registered_rule
from arci.schema import Verdict
from arci.suite_schedule import Arm, arm_order

if TYPE_CHECKING:
    from arci.case_report import CaseReport


def _read_file(path: Path) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise ValueError("missing or nonregular evidence file")
    return path.read_bytes()


def evidence_object(data: bytes) -> dict[str, object]:
    value = loads_json(data.decode())
    if not isinstance(value, dict):
        raise ValueError("expected an evidence object")
    return value


def _against_fields(record: object) -> dict[str, str]:
    """What a report shows of an --against campaign: commits and a count, no name and no path."""
    if record is None:
        return {}
    if not isinstance(record, dict):
        raise ValueError("invalid against record")
    found = cast("dict[str, object]", record)
    ids = [found.get(key) for key in ("old_commit", "head_commit", "old_tree", "new_tree")]
    count = found.get("uncommitted_files")
    if not all(isinstance(v, str) and re.fullmatch("[0-9a-f]{40}|[0-9a-f]{64}", v) for v in ids):
        raise ValueError("invalid against record")
    if type(count) is not int or count < 0 or ids[2] == ids[3]:
        raise ValueError("invalid against record")
    return {
        "old_commit": str(ids[0]),
        "head_commit": str(ids[1]),
        "uncommitted_files": str(count),
    }


def provenance_fields(data: bytes) -> dict[str, str]:
    record = evidence_object(data)
    if record.get("schema") != "arci-provenance/1":
        raise ValueError("invalid provenance schema")
    fields = (
        "arci_version",
        "system",
        "release",
        "machine",
        "python_implementation",
        "python_version",
    )
    result: dict[str, str] = {}
    for key in fields:
        value = record.get(key)
        if not isinstance(value, str):
            raise ValueError("invalid provenance field")
        result[key] = value
    ci = record.get("ci", {})
    if not isinstance(ci, dict):
        raise ValueError("invalid CI metadata")
    for key in CI_FIELDS:
        if key in ci:
            if not isinstance(ci[key], str):
                raise ValueError("invalid CI field")
            result[key] = ci[key]
    return result | _against_fields(record.get("against"))


@dataclass(frozen=True)
class LaunchFailure:
    round: int
    arm: str
    reason: str
    status: str

    def explain(self) -> str:
        when = f"Round {self.round}" if self.round else "Discovery"
        if self.reason == "unexpected exit":
            detail = f"unexpected exit {self.status}"
        elif self.reason == "not comparable":
            detail = "ARCI could not compare the versions. verdict.txt has the reason"
        elif self.reason in {"invalid result", "cleanup failed"}:
            detail = f"{self.reason} (exit {self.status})"
        else:
            detail = self.status
        return f"{when} {self.arm} launch failed: {detail}."


def launch_history(
    manifest: ManifestCheck, plan: Mapping[str, object], rounds: int
) -> tuple[list[str], LaunchFailure | None]:
    order = plan.get("arm_order")
    if not isinstance(order, list) or rounds > len(order):
        raise ValueError("unexpected round")
    paths: list[str] = []
    failure = None
    reader = FOREIGN_READERS.get(str(plan.get("format")))
    accepted = reader.exit_codes if reader else (0, 1)
    successes = {(str(code) + "\n").encode() for code in accepted}
    for number in range(rounds + 1):
        folder = f"round-{number:03d}" if number else "discovery"
        arms = order[number - 1] if number else ["baseline"]
        if number and arms not in (["baseline", "candidate"], ["candidate", "baseline"]):
            raise ValueError("invalid launch order")
        failed = manifest.evidence.get(f"{folder}/launch-failure.json")
        for arm in arms:
            path = f"{folder}/{arm}"
            paths.append(path)
            exit_bytes = manifest.evidence.get(path + ".exit")
            if failed is not None and (record := evidence_object(failed)).get("arm") == arm:
                reason, status = record.get("reason"), record.get("status")
                if (
                    number != rounds
                    or f"{folder}/decision.json" in manifest.evidence
                    or type(record.get("round")) is not int
                    or record["round"] != number
                    or not isinstance(status, str)
                    or not isinstance(reason, str)
                    or exit_bytes != (status + "\n").encode()
                ):
                    raise ValueError("invalid failed launch")
                numeric = re.fullmatch(r"-?[0-9]+", status)
                finished = reason in ("invalid result", "not comparable")
                if not (
                    (reason == "unexpected exit" and numeric and int(status) not in accepted)
                    or (finished and numeric and int(status) in accepted)
                    or (reason == "cleanup failed" and numeric)
                    or (reason == "could not start" and status == reason)
                    or (reason == "timeout" and re.fullmatch(r"timeout \(exit -?[0-9]+\)", status))
                ):
                    raise ValueError("invalid launch failure status")
                failure = LaunchFailure(number, arm, reason, status)
                break
            if exit_bytes not in successes:
                raise ValueError("missing or unsuccessful launch")
        if failed is not None and failure is None:
            raise ValueError("failed launch outside registered order")
    if {p + ".exit" for p in paths} != {p for p in manifest.evidence if p.endswith(".exit")}:
        raise ValueError("inconsistent launch history")
    return paths, failure


def _replay(
    root: Path,
    plan: Mapping[str, object],
    rounds: int,
    read: Callable[[Path], bytes],
    *,
    redact_task_ids: bool,
    research: bool,
    boundaries: Sequence[int] = (),
) -> tuple[
    RegisteredRule,
    RegisteredDecision | None,
    Path | None,
    list[Round],
]:
    rule_path = root / "rule.yaml"
    rule = (_load_research_rule if research else load_registered_rule)(rule_path, read=read)
    if isinstance(rule, TunedRule):
        rule.check_plan()
        digest = rule.digest()
        terms = (
            plan.get("rule") == rule.name
            and plan.get("margin") == rule.margin
            and plan.get("cluster") == rule.cluster
            and plan.get("stake") == rule.stake
            and plan.get("max_error_rate") == rule.max_error_rate
            and not {"block_above", "pass_below", "stake_64ths"}.intersection(plan)
        )
    elif isinstance(rule, IntervalRule):
        # Record 0030: the plan has no margin key and names the rule, both margins and the
        # stake. Each is checked against the rule. Its history comes from the last decision.
        digest = rule.digest()
        terms = (
            "margin" not in plan
            and plan.get("rule") == "interval"
            and plan.get("block_above") == rule.block_above
            and plan.get("pass_below") == rule.pass_below
            and type(plan.get("stake_64ths")) is int
            and plan.get("stake_64ths") == rule.stake_64ths
        )
    elif isinstance(rule, HistoryRule):
        digest = rule.digest()
        terms = all(plan.get(key) == value for key, value in plan_terms(rule).items())
    else:
        digest = rule_sha256(rule)
        terms = plan.get("margin") == rule.margin
    if (
        not rule.fixed_before_runs
        or digest != read(root / "rule.sha256").decode().strip()
        or plan.get("rule_sha256") != digest
        or plan.get("tasks") != list(rule.tasks)
        or not terms
        or type(plan.get("max_rounds")) is not int
        or plan.get("max_rounds") != rule.max_rounds
        or plan.get("arm_order")
        != [list(arm_order(digest, 0, n)) for n in range(1, rule.max_rounds + 1)]
    ):
        raise ValueError("campaign registration mismatch")
    fmt = plan.get("format")
    if isinstance(fmt, str) and fmt in FOREIGN_READERS:
        fmt = plan.get("scored_format")
        if fmt != "jsonl":
            raise ValueError("invalid scored format")
    if not isinstance(fmt, str) or fmt not in ("junit", "jsonl", "csv"):
        raise ValueError("unknown snapshot format")
    ext = "xml" if fmt == "junit" else fmt
    if isinstance(rule, PausableRule | TunedRule):
        discovery = root / "discovery" / f"baseline.snapshot.{ext}"
        parsed = read_outcome_rows(
            read(discovery).decode("utf-8-sig"),
            fmt=fmt,
            path=str(discovery),
            arm="baseline",
            position=0,
            tasks=None,
        )
        if parsed.rounds != (0,) or tuple(sorted(row.task_id for row in parsed.rows)) != rule.tasks:
            raise ValueError("discovery snapshot differs from campaign registration")
    if rounds > rule.max_rounds:
        raise ValueError("too many rounds")
    predecessor: Path | None = None
    last: RegisteredDecision | None = None
    history: list[Round] = []
    labels = _labels(rule, redact_task_ids)
    original_root: Path | None = None
    baseline: list[Path] = []
    candidate: list[Path] = []
    for number in range(1, rounds + 1):
        directory = root / f"round-{number:03d}"
        if last is not None and (
            last.verdict != Verdict.INCONCLUSIVE or (isinstance(last, TunedDecision) and last.held)
        ):
            raise ValueError("round after crossing")
        path = directory / "decision.json"
        model = (
            TunedDecision
            if isinstance(rule, TunedRule)
            else IntervalDecision
            if isinstance(rule, IntervalRule)
            else kind_of(rule).decision
            if isinstance(rule, HistoryRule)
            else ChangeDecision
            if isinstance(rule, ChangeRule)
            else OutcomeDecision
        )
        stored = model.model_validate(evidence_object(read(path)))
        if not stored.validate_seal():
            raise ValueError("invalid decision seal")
        baseline.append(directory / f"baseline.snapshot.{ext}")
        candidate.append(directory / f"candidate.snapshot.{ext}")
        replay = (
            _decide_tuned(rule, baseline, candidate, fmt=fmt, previous=predecessor, read=read)
            if isinstance(rule, TunedRule)
            else decide_interval(
                rule, baseline, candidate, fmt=fmt, previous=predecessor, read=read
            )
            if isinstance(rule, IntervalRule)
            else decide_history(rule, baseline, candidate, fmt=fmt, previous=predecessor, read=read)
            if isinstance(rule, HistoryRule)
            else decide_change(rule, baseline, candidate, fmt=fmt, previous=predecessor, read=read)
            if isinstance(rule, ChangeRule)
            else decide_outcomes(
                rule_path,
                baseline,
                candidate,
                fmt=fmt,
                previous=predecessor,
                registered=rule,
                read=read,
            )
        )
        if (
            replay.last_round_evaluated != number
            or not replay.history
            or len(stored.inputs) != len(replay.inputs)
        ):
            raise ValueError("invalid replay")
        # A downloaded artifact may have moved. Recorded names are compared as text
        # only. All reads above, including the actual predecessor, are from this root.
        # Record 0046: each part of a continued campaign was scored in its own directory.
        if number - 1 in boundaries:
            original_root = None
        for local, recorded in zip(replay.inputs, stored.inputs, strict=True):
            if original_root is None:
                original_root = Path(recorded.path).parent.parent
            if str(original_root / Path(local.path).relative_to(root)) != recorded.path:
                raise ValueError("inconsistent snapshot name")
            if local.model_copy(update={"path": recorded.path}) != recorded:
                raise ValueError("snapshot differs from sealed input")
        if replay.model_dump(exclude={"record_sha256", "inputs"}) != stored.model_dump(
            exclude={"record_sha256", "inputs"}
        ):
            raise ValueError("sealed decision differs from replay")
        if not isinstance(replay, IntervalDecision):
            history.append(_round(replay, labels, last))
        predecessor, last = path, replay
    return rule, last, original_root, history


def _complete_v1(
    transcript: str, root: Path, original: Path, decision: OutcomeDecision, fmt: str
) -> bool:
    # The released final index is flushed one line at a time. A verdict heading
    # alone can survive cancellation. Check the full index even for a moved artifact.
    footer = f"\n{ASSUMPTIONS}\nFiles in {escape_terminal(str(original))}:\n"
    before, found, index = transcript.rpartition(footer)
    if not found or not index.endswith("\n") or "arci check-change verdict\n" not in before:
        return False
    suffix = "xml" if fmt == "junit" else fmt
    raw, snapshot = ("json", "jsonl") if fmt in FOREIGN_READERS else (suffix, suffix)
    names = {"plan.json", "rule.yaml", "rule.sha256", "verdict.txt"}
    for n in range(decision.last_round_evaluated + 1):
        folder = f"round-{n:03d}" if n else "discovery"
        if n:
            names.add(f"{folder}/decision.json")
        for arm in ("baseline", "candidate") if n else ("baseline",):
            for extension in (raw, f"snapshot.{snapshot}", "exit", "stdout", "stderr"):
                names.add(f"{folder}/{arm}.{extension}")
    names.update(str(p.relative_to(root)) for p in root.rglob("*") if not p.is_dir())

    def order(name: str) -> tuple[str, int, Path]:
        folder = Path(name).parts[0]
        match = re.fullmatch(r"round-([0-9]+)", folder)
        if fmt in FOREIGN_READERS and match:
            return "round-", int(match[1]), Path(name)
        return folder, 0, Path(name)

    return index.splitlines() == ["  " + escape_terminal(s) for s in sorted(names, key=order)]


@dataclass(frozen=True)
class Spend:
    launches: int
    elapsed_minutes: str
    cost_usd: str | None
    caps: dict[str, str]
    admission_estimates_usd: list[str]
    reasons: list[str]


def _amount(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]+(?:/[1-9][0-9]*)?", value):
        raise ValueError("invalid budget amount")
    return str(Fraction(value))


def replay_spend(
    lines: list[str],
    plan: Mapping[str, object],
    rounds: int,
    paths: Sequence[str],
    manifest: ManifestCheck,
    failure: LaunchFailure | None,
    link: Continuation | None = None,
    prior: Mapping[str, Fraction] | None = None,
) -> Spend | None:
    """Check the budget summary against the launches of this part (all of them without a link).

    prior holds the costs that the verified earlier part gives for the launches before.
    """
    # Integration emits one BudgetTracker.summary() JSON object after the last admission.
    entries = [
        s.removeprefix("Budget summary: ") for s in lines if s.startswith("Budget summary: ")
    ]
    if not entries and not plan.get("budget"):
        return None
    if len(entries) != 1:
        raise ValueError("missing or repeated budget summary")
    data = loads_json(entries[0])
    if not isinstance(data, dict):
        raise ValueError("invalid budget summary")
    caps = data.get("caps")
    if (
        not isinstance(caps, dict)
        or caps != (link.budget if link else plan.get("budget", {}))
        or set(caps) - {"max_launches", "max_minutes", "max_cost_usd"}
    ):
        raise ValueError("inconsistent budget registration")
    if manifest.costs.keys() - {path + ".json" for path in paths}:
        raise ValueError("cost for an unrecorded launch")
    # A continued campaign launches no discovery, and earlier launches are not its own.
    discovery = 0 if link else 1
    before = 1 + 2 * link.rounds if link else 0
    known = prior or {}
    earlier = [known[p + ".json"] for p in paths[:before] if p + ".json" in known]
    paths = paths[before:]
    launches = data.get("launches")
    if type(launches) is not int or launches != len(paths):
        raise ValueError("inconsistent launch count")
    estimates = data.get("admission_estimates_usd")
    reasons = data.get("reasons")
    if (
        not isinstance(estimates, list)
        or not isinstance(reasons, list)
        or reasons != [s for s in ("launches", "minutes", "cost") if s in reasons]
    ):
        raise ValueError("invalid admission record")
    spent = data.get("cost_usd")
    summary = Spend(
        launches,
        _amount(data.get("elapsed_minutes")),
        None if spent is None else _amount(spent),
        {key: _amount(v) for key, v in caps.items()},
        [_amount(v) for v in estimates],
        reasons,
    )
    admitted = (failure.round if failure else rounds) - (link.rounds if link else 0)
    if "max_launches" in caps and (
        not caps["max_launches"].isdigit()
        or max(launches, discovery + 2 * admitted) > int(caps["max_launches"])
    ):
        raise ValueError("launch cap exceeded")
    if admitted and "max_minutes" in caps and Fraction(caps["max_minutes"]) == 0:
        raise ValueError("round admitted with zero time budget")
    prices = [manifest.costs.get(path + ".json") for path in paths]
    if failure and failure.reason == "cleanup failed":
        # The manifest may observe a price after the tracker stopped. That export
        # could still be changing, so the campaign cannot attest to the final cost.
        prices[-1] = None
    priced = [price for price in prices if price is not None]
    actual_cost = str(sum(priced)) if len(priced) == launches else None
    if summary.cost_usd != actual_cost:
        raise ValueError("inconsistent actual spend")
    if "max_cost_usd" in caps:
        if (
            plan.get("format") != "claude-plugin-eval"
            or len(estimates) != admitted + bool(reasons)
            or (summary.cost_usd is None and failure is None)
        ):
            raise ValueError("incomplete cost accounting")
        spent_before = Fraction(0)
        largest = max(earlier, default=Fraction(0))
        for count in range(launches + 1):
            if count:
                price = prices[count - 1]
                if price is None:
                    if failure is not None and count == launches:
                        break
                    raise ValueError("missing launch cost")
                spent_before += price
                largest = max(largest, price)
            # Rounds are admitted after discovery, if there is one, and after each round.
            look, partial = divmod(count - discovery, 2)
            if not partial and 0 <= look < len(estimates):
                if Fraction(estimates[look]) != 2 * largest:
                    raise ValueError("inconsistent admission estimate")
                if look < admitted and spent_before + 2 * largest > Fraction(caps["max_cost_usd"]):
                    raise ValueError("round admitted over cost budget")
    elif estimates:
        raise ValueError("unexpected admission estimate")
    if reasons:
        exhausted = []
        if "max_launches" in caps and launches + 2 > Fraction(caps["max_launches"]):
            exhausted.append("launches")
        if "max_minutes" in caps and Fraction(summary.elapsed_minutes) >= Fraction(
            caps["max_minutes"]
        ):
            exhausted.append("minutes")
        if "max_cost_usd" in caps and Fraction(summary.cost_usd or 0) + Fraction(
            estimates[-1]
        ) > Fraction(caps["max_cost_usd"]):
            exhausted.append("cost")
        # Time can advance between the admission check and emission of the summary.
        if any(s not in exhausted for s in reasons) or set(exhausted) - {"minutes"} - set(reasons):
            raise ValueError("invalid budget stop")
    return summary


@dataclass(frozen=True)
class ReportComponent:
    wealth: str
    crossed: bool


@dataclass(frozen=True)
class Round:
    round: int
    pairs: int
    losses: int
    gains: int
    pass_wealth: str
    block_wealth: str
    crossed: str  # Main wealths that reached threshold through this round.
    verdict: str
    components: dict[str, ReportComponent]
    critical_block: dict[str, ReportComponent]


@dataclass(frozen=True)
class TunedRound(Round):
    stake: str
    errored_pairs: int
    errored_arms: int
    held: bool
    flags: tuple[str, ...]


@dataclass(frozen=True)
class CaseHistoryRound(Round):
    """The wealths have the six digits of the decision record. They are cut off, not rounded.

    A hold says why a side that has reached 40 still had to wait at this round end. The two
    *_this_round fields count the tasks that passed in this round alone.
    """

    errored_pairs: int
    pass_hold: Hold | None
    block_hold: Hold | None
    baseline_passes_this_round: int
    candidate_passes_this_round: int


@dataclass(frozen=True)
class RandomOrderRound(Round):
    """The wealths are cut off after six digits, as above. old_first says which version ran first.

    The two *_this_round fields count the tasks that passed in this round alone.
    """

    errored_pairs: int
    old_first: bool
    baseline_passes_this_round: int
    candidate_passes_this_round: int


def _labels(rule: RegisteredRule, redact: bool) -> dict[str, str]:
    return {task: f"task-{i:03d}" if redact else task for i, task in enumerate(rule.tasks, 1)}


def _wealth(value: str) -> str:
    return format(Decimal(value), ".4g")


def _crossed(passed: bool, blocked: bool) -> str:
    names = [name for name, crossed in (("PASS", passed), ("BLOCK", blocked)) if crossed]
    return ", ".join(names) or "none"


def _passed_this_round(
    decision: HistoryDecision, previous: RegisteredDecision | None
) -> tuple[int, int]:
    """How many tasks passed with the old and with the new version in the last round alone."""
    before = previous.tasks if previous else ()
    old = sum(t.baseline_successes for t in decision.tasks)
    new = sum(t.candidate_successes for t in decision.tasks)
    return (
        old - sum(t.baseline_successes for t in before),
        new - sum(t.candidate_successes for t in before),
    )


def _round(
    decision: OutcomeDecision | ChangeDecision | HistoryDecision | TunedDecision,
    labels: dict[str, str],
    previous: RegisteredDecision | None,
) -> Round:
    if isinstance(decision, TunedDecision):
        t = decision.history[-1]
        return TunedRound(
            t.round,
            len(decision.tasks) * t.round,
            t.losses,
            t.gains,
            _wealth(t.pass_wealth),
            _wealth(t.block_wealth),
            _crossed(t.pass_crossed, t.block_crossed),
            t.verdict.value,
            {},
            {},
            t.stake,
            t.errored_pairs,
            t.errored_arms,
            t.held,
            t.flags,
        )
    if isinstance(decision, OutcomeDecision):
        h = decision.history[-1]
        return Round(
            h.round,
            h.pairs,
            h.counts.minus,
            h.counts.plus,
            _wealth(h.pass_wealth),
            _wealth(h.block_wealth),
            "PASS" if h.pass_crossed else "BLOCK" if h.block_crossed else "none",
            h.verdict.value,
            {},
            {},
        )
    if isinstance(decision, CaseHistoryDecision):
        c = decision.history[-1]
        return CaseHistoryRound(
            c.round,
            len(decision.tasks) * c.round,
            sum(t.counts.minus for t in decision.tasks),
            sum(t.counts.plus for t in decision.tasks),
            readable_wealth(c.pass_wealth),
            readable_wealth(c.block_wealth),
            _crossed(c.pass_crossed, c.block_crossed),
            c.verdict.value,
            {},
            {},
            c.errored_pairs,
            c.pass_hold,
            c.block_hold,
            *_passed_this_round(decision, previous),
        )
    if isinstance(decision, RandomOrderDecision):
        d = decision.history[-1]
        return RandomOrderRound(
            d.round,
            len(decision.tasks) * d.round,
            sum(t.counts.minus for t in decision.tasks),
            sum(t.counts.plus for t in decision.tasks),
            readable_wealth(d.pass_wealth),
            readable_wealth(d.block_wealth),
            # Nothing is played after a verdict, so only the last round end can have a crossing.
            _crossed(*(Decimal(w) >= THRESHOLD for w in (d.pass_wealth, d.block_wealth))),
            d.verdict.value,
            {},
            {},
            d.errored_pairs,
            d.old_first,
            *_passed_this_round(decision, previous),
        )
    look = decision.history[-1]

    def display(c: Component) -> ReportComponent:
        return ReportComponent(wealth=_wealth(c.wealth), crossed=c.crossed)

    components = {"Main PASS": display(look.main_pass), "Main BLOCK": display(look.main_block)}
    if look.floor_pass and look.floor_block:
        components.update(
            {"Floor PASS": display(look.floor_pass), "Floor BLOCK": display(look.floor_block)}
        )
    return Round(
        look.round,
        len(decision.tasks) * look.round,
        sum(t.counts.minus for t in decision.tasks),
        sum(t.counts.plus for t in decision.tasks),
        _wealth(look.main_pass.wealth),
        _wealth(look.main_block.wealth),
        _crossed(look.main_pass.crossed, look.main_block.crossed),
        look.verdict.value,
        components,
        {labels[c.task_id]: display(c) for c in look.critical_block},
    )


@dataclass(frozen=True)
class Report:
    schema: str
    verdict: str
    exit_code: int
    explanation: str
    margin: str | None
    baseline_passes: int
    candidate_passes: int
    pairs: int
    rounds: int
    cap: int | None
    stop_reason: str
    budget: Spend | None
    cost_fields: dict[str, int]
    threshold: str | None
    block_threshold: str | None
    cluster: str | None
    floor: str | None
    critical_margin: str | None
    critical_losses: dict[str, int]
    flags: list[str]
    history: list[Round]
    losses: dict[str, int]
    assumptions: str
    coverage: str
    provenance: dict[str, str]
    replay: str


@dataclass(frozen=True)
class ShadowReport(Report):
    """The original study horizon and shorter ledger deadline are both retained."""

    rule: str
    policy_sha256: str
    deadline: int


@dataclass(frozen=True)
class TunedReport(Report):
    evidence_sha256: str
    effective_limit: int
    rule: str
    stake: str
    max_error_rate: str


@dataclass(frozen=True)
class CaseHistoryReport(Report):
    """arci-change-report/10 (record 0049): version 1 and the rule.

    history has the errored pairs and why a side had to wait. shares is how the money is split.
    terms is the line that names the rule in the transcript.
    """

    rule: str
    shares: list[str]
    tasks: int
    terms: str


@dataclass(frozen=True)
class RandomOrderReport(Report):
    """arci-change-report/12 (record 0052): version 1 and the rule.

    history has the errored pairs and which version ran first. terms is the line that names the
    rule in the transcript.
    """

    rule: str
    tasks: int
    terms: str


HistoryReport = CaseHistoryReport | RandomOrderReport


@dataclass(frozen=True)
class IntervalRound:
    """One round end of an interval campaign. Every count is cumulative.

    The four limits are grid indices j for a mean loss of j / grid, as in the decision
    record: -grid means no lower limit yet and grid means no upper limit yet. lo and hi
    are the running limits, lo_now and hi_now those of this round end alone. The four
    *_points fields give the same limits in percentage points, as in the Markdown, and
    are null where there is no limit yet.
    """

    round: int
    pairs: int
    losses: int
    ties: int
    gains: int
    errored_pairs: int
    lo_now: int
    hi_now: int
    lo: int
    hi: int
    lower_points_now: str | None
    upper_points_now: str | None
    lower_points: str | None
    upper_points: str | None
    verdict: str


@dataclass(frozen=True)
class IntervalReport:
    """arci-change-report/2 (record 0030): the fields of version 1 and the interval."""

    schema: str
    verdict: str
    exit_code: int
    explanation: str
    margin: None
    rule: str
    block_above: str
    pass_below: str
    grid: int
    stake_64ths: int
    tasks: int
    interval: str | None
    limits_crossed: bool
    baseline_passes: int
    candidate_passes: int
    pairs: int
    rounds: int
    cap: int | None
    stop_reason: str
    budget: Spend | None
    cost_fields: dict[str, int]
    threshold: str | None
    block_threshold: str | None
    cluster: str | None
    floor: str | None
    critical_margin: str | None
    critical_losses: dict[str, int]
    flags: list[str]
    history: list[IntervalRound]
    losses: dict[str, int]
    assumptions: str
    coverage: str
    provenance: dict[str, str]
    replay: str


@dataclass(frozen=True)
class Part:
    """One command of a campaign that was continued (record 0046)."""

    rounds: int  # completed when this part stopped, those of earlier parts included
    budget: Spend
    manifest_sha256: str


@dataclass(frozen=True)
class ContinuedReport(Report):
    """arci-change-report/8 (record 0046): version 1 and the parts. budget is the last part's."""

    parts: list[Part]


@dataclass(frozen=True)
class ContinuedIntervalReport(IntervalReport):
    """arci-change-report/9 (record 0046): version 2 and the parts. budget is the last part's."""

    parts: list[Part]


@dataclass(frozen=True)
class ContinuedCaseHistoryReport(CaseHistoryReport):
    """arci-change-report/11 (record 0049): version 10 and the parts. budget is the last part's."""

    parts: list[Part]


@dataclass(frozen=True)
class ContinuedRandomOrderReport(RandomOrderReport):
    """arci-change-report/13 (record 0052): version 12 and the parts. budget is the last part's."""

    parts: list[Part]


Continued = (
    ContinuedReport
    | ContinuedIntervalReport
    | ContinuedCaseHistoryReport
    | ContinuedRandomOrderReport
)


@dataclass(frozen=True)
class Verified:
    """A verified campaign: its report and what record 0046 needs to continue it."""

    report: Report | IntervalReport
    counts: tuple[TaskCounts, ...]
    manifest: ManifestCheck | None = None
    plan: Mapping[str, object] = field(default_factory=dict[str, object])
    rule: RegisteredRule | None = None
    recorded: Path | None = None  # where the last round was scored
    parts: tuple[Part, ...] = ()
    omitted: tuple[str, ...] = ()  # the errored pairs that the per-task warning leaves out

    @property
    def paused(self) -> bool:
        """Stopped on a budget after a complete round, with rounds left and no verdict."""
        return (
            isinstance(self.rule, PausableRule)
            and self.report.rounds > 0
            and self.report.stop_reason.startswith("stopped by budget (")
        )

    @property
    def in_ledger(self) -> bool:
        # Nothing in a campaign names its ledger. It was scored in the ledger's staging folder.
        return self.recorded is not None and self.recorded.name.startswith(".arci-pending-")

    @property
    def missing_exports(self) -> bool:
        """The original exports show what a repeated result would repeat."""
        return self.plan.get("format") in FOREIGN_READERS and any(
            EXPORT.fullmatch(name) for name in (self.manifest.missing if self.manifest else ())
        )

    def pause(self) -> Pause | None:
        if "against" in self.plan:  # its copies of the two versions are gone
            return None
        spend = self.report.budget
        if not self.paused or self.in_ledger or self.missing_exports or spend is None:
            return None
        costs = self.manifest.costs.values() if self.manifest else ()
        return Pause(spend.caps, continued=len(self.parts) > 1, largest=max(costs, default=None))

    @property
    def over(self) -> str:
        """What the transcript says about the earlier directory after an ERROR."""
        if len(self.parts) < 2 or self.manifest is None:
            return ""
        lines = self.manifest.evidence["verdict.txt"].decode().splitlines()
        return UNTOUCHED if UNTOUCHED in lines else OVER


def _points_or_none(j: int) -> str | None:
    return None if j in (NO_LOWER, NO_UPPER) else points(j)


def _interval_round(look: IntervalLook, tasks: int) -> IntervalRound:
    return IntervalRound(
        round=look.round,
        pairs=tasks * look.round,
        losses=look.losses,
        ties=look.ties,
        gains=look.gains,
        errored_pairs=look.errored_pairs,
        lo_now=look.lo_now,
        hi_now=look.hi_now,
        lo=look.lo,
        hi=look.hi,
        lower_points_now=_points_or_none(look.lo_now),
        upper_points_now=_points_or_none(look.hi_now),
        lower_points=_points_or_none(look.lo),
        upper_points=_points_or_none(look.hi),
        verdict=look.verdict.value,
    )


def _interval_flags(looks: Sequence[IntervalLook]) -> list[str]:
    flags: list[str] = []
    if looks and looks[-1].limits_crossed:
        last = looks[-1]
        flags.append(
            f"The two limits have crossed (lower {points(last.lo)}, upper {points(last.hi)} "
            "points). The conditions for the bound probably do not hold."
        )
    # A look holds the errored pairs so far. errored_round_flags wants those of each round
    # alone, and reads only the round and its errored pairs, as in the campaign transcript.
    alone: list[IntervalLook] = []
    before = 0
    for look in looks:
        alone.append(look.model_copy(update={"errored_pairs": look.errored_pairs - before}))
        before = look.errored_pairs
    return flags + errored_round_flags(cast("Sequence[ChangeLook]", alone))


def build_report(campaign: Path, *, redact_task_ids: bool = False) -> Report | IntervalReport:
    return verified_report(campaign, redact_task_ids=redact_task_ids)[0]


def verified_report(
    campaign: Path, *, redact_task_ids: bool = False, crashes: list[str] | None = None
) -> tuple[Report | IntervalReport, tuple[TaskCounts, ...]]:
    """The verified report and the per-task counts of its warning (record 0038).

    The counts hold (label, losses, wins) for every registered task through the evaluated
    rounds. The Markdown prints the warning from them; the JSON report never holds them. A caller
    that passes crashes gets the Markdown lines of the warnings of records 0041 and 0050 in it.
    """
    return _verified_report(
        campaign, redact_task_ids=redact_task_ids, research=False, crashes=crashes
    )


def _crash_lines(
    plan: Mapping[str, object],
    rule: RegisteredRule,
    decision: RegisteredDecision | None,
    read: Callable[[Path], bytes],
) -> list[str]:
    """The Markdown warning of record 0041, from the files the replay has just verified.

    Nothing depends on it, so a fault here leaves it out and the report stands.
    """
    if isinstance(rule, TunedRule) or decision is None or isinstance(decision, TunedDecision):
        return []

    def load(item: OutcomeInput) -> bytes:
        return read(Path(item.path))

    try:
        recorded: dict[Arm, dict[int, dict[str, str]]] = {"baseline": {}, "candidate": {}}
        if plan.get("format") == "promptfoo":
            for item in decision.inputs:
                # The manifest does not cover the export beside a snapshot. It counts only if it
                # converts to the verified snapshot byte for byte, which names its digest. With
                # one export missing, a count for the others alone would mislead.
                export = _read_file(Path(item.path).with_name(f"{item.arm}.json"))
                result = promptfoo.read(export)
                if neutral_jsonl(result, hash_bytes(export), promptfoo.READER) != load(item):
                    return []
                recorded[item.arm][item.rounds[0]] = promptfoo.crashes(result)
        fmt = decision.inputs[0].format
        warning = crash_warning(rule, decision, load, fmt=fmt, recorded=recorded)
        return crash_markdown(warning) if warning else []
    except Exception:
        return []


def _low_lines(
    rule: RegisteredRule, decision: RegisteredDecision | None, read: Callable[[Path], bytes]
) -> list[str]:
    """The Markdown warning of record 0050. As above, a fault here leaves it out."""
    if isinstance(rule, TunedRule) or decision is None or isinstance(decision, TunedDecision):
        return []
    try:
        fmt = decision.inputs[0].format
        warning = low_warning(rule, decision, lambda item: read(Path(item.path)), fmt=fmt)
        return low_markdown(warning) if warning else []
    except Exception:
        return []


def _verified_report(
    campaign: Path,
    *,
    redact_task_ids: bool,
    research: bool,
    crashes: list[str] | None = None,
) -> tuple[Report | IntervalReport, tuple[TaskCounts, ...]]:
    found = verify_campaign(
        campaign, redact_task_ids=redact_task_ids, research=research, crashes=crashes
    )
    return found.report, found.counts


def verify_campaign(
    campaign: Path,
    *,
    redact_task_ids: bool = False,
    research: bool = False,
    crashes: list[str] | None = None,
) -> Verified:
    if campaign.is_symlink():
        raise ValueError("expected campaign directory")
    root = campaign.resolve(strict=True)
    manifest = verify_manifest(root) if os.path.lexists(root / "manifest.json") else None
    return _verify(root, manifest, redact_task_ids, research, crashes)


def _earlier_part(
    root: Path, manifest: ManifestCheck, redact_task_ids: bool
) -> tuple[Continuation, Verified] | None:
    """Verify the campaign that this one continues, and so the one before it (record 0046)."""
    found = previous_part(manifest)
    if found is None:
        return None
    link, check = found
    earlier = _verify(root, check, redact_task_ids, False, None)
    if not earlier.paused or earlier.in_ledger or earlier.report.rounds != link.rounds:
        raise ValueError("the earlier part did not pause where this one goes on")
    return link, earlier


def _verify(
    root: Path,
    manifest: ManifestCheck | None,
    redact_task_ids: bool,
    research: bool,
    crashes: list[str] | None,
) -> Verified:
    provenance: dict[str, str] = {}
    read: Callable[[Path], bytes] = cache(_read_file)
    link: Continuation | None = None
    before: tuple[Part, ...] = ()
    prior: Mapping[str, Fraction] = {}
    if manifest:
        evidence = manifest.evidence
        if found := _earlier_part(root, manifest, redact_task_ids):
            link, before = found[0], found[1].parts
            # A price in the last manifest could contradict the sealed one.
            prior = found[1].manifest.costs if found[1].manifest else {}

        def read_verified(path: Path) -> bytes:
            try:
                return evidence[path.relative_to(root).as_posix()]
            except KeyError as exc:
                raise ValueError("missing verified evidence") from exc

        read = read_verified
        coverage = (
            "Manifest sizes and digests verified. Launch output is optional "
            "and checked when present."
        )
        if "provenance.json" in evidence:
            provenance = provenance_fields(evidence["provenance.json"])
    else:
        coverage = (
            "Version 1 verifies the rule, decision chain and scored snapshots. "
            "Launch output and file sizes are not covered. Provenance is unavailable."
        )
    transcript = read(root / "verdict.txt").decode()
    lines = transcript.splitlines()
    if manifest is None and (
        os.path.lexists(root / "provenance.json")
        or (lines and re.fullmatch("[a-f0-9]{64}", lines[-1]))
    ):
        raise ValueError("missing campaign manifest")
    if manifest:
        directories = {p.split("/", 1)[0] for p in manifest.evidence if p.startswith("round-")}
    else:
        directories = {
            p.name
            for p in root.iterdir()
            if re.fullmatch(r"round-[0-9]+", p.name) and p.is_dir() and not p.is_symlink()
        }
    if directories != {f"round-{n:03d}" for n in range(1, len(directories) + 1)}:
        raise ValueError("round directories out of sequence")
    if manifest and "discovery/launch-failure.json" in manifest.evidence:
        record = evidence_object(manifest.evidence["discovery/launch-failure.json"])
        if (
            directories
            or not provenance
            or "budget" not in record
            or any(k in manifest.evidence for k in ("plan.json", "rule.yaml", "rule.sha256"))
            or manifest.stop_reason != "error"
            or manifest.verdict_line != "VERDICT: ERROR (exit 3)"
            or [line for line in lines if line.startswith("VERDICT:")] != [manifest.verdict_line]
            or CANCELLATION_LINE in lines
        ):
            raise ValueError("inconsistent discovery failure")
        plan = {
            "budget": record["budget"],
            "arm_order": [],
            "format": evidence_object(read(root / "provenance.json")).get("format"),
        }
        paths, failure = launch_history(manifest, plan, 0)
        spend = replay_spend(lines, plan, 0, paths, manifest, failure)
        if not failure or not spend or spend.reasons:
            raise ValueError("incomplete discovery failure")
        report = Report(
            schema="arci-change-report/1",
            verdict="ERROR",
            exit_code=3,
            explanation=failure.explain(),
            margin=None,
            baseline_passes=0,
            candidate_passes=0,
            pairs=0,
            rounds=0,
            cap=None,
            stop_reason="error",
            budget=spend,
            cost_fields=manifest.cost_fields,
            threshold=None,
            block_threshold=None,
            cluster=None,
            floor=None,
            critical_margin=None,
            critical_losses={},
            flags=[],
            history=[],
            losses={},
            assumptions="",
            coverage=coverage,
            provenance=provenance,
            replay="Run `arci change-report .` to verify the discovery failure.",
        )
        return Verified(report, (), manifest)
    plan = evidence_object(read(root / "plan.json"))
    if manifest is None and plan.get("budget"):
        raise ValueError("missing budget campaign manifest")
    paths, failure = launch_history(manifest, plan, len(directories)) if manifest else ([], None)
    completed = len(directories) - int(failure is not None)
    if plan.get("rule") == "low-disagreement":
        if manifest is None or not provenance:
            raise ValueError("low-disagreement requires sealed provenance")
        from arci.low_campaign import report as low_report

        return Verified(
            *low_report(
                manifest,
                plan,
                lines,
                paths,
                completed,
                failure,
                coverage,
                provenance,
                redact_task_ids,
            ),
            manifest,
            plan,
        )
    rule, decision, original, history = _replay(
        root,
        plan,
        completed,
        read,
        redact_task_ids=redact_task_ids,
        research=research,
        boundaries=[part.rounds for part in before],
    )
    if isinstance(rule, PausableRule | TunedRule) and (
        not manifest or not provenance or "budget" not in plan
    ):
        raise ValueError("incomplete version-2 campaign")
    rounds = decision.last_round_evaluated if decision else 0
    if link and rounds < link.rounds:
        raise ValueError("missing rounds of an earlier part")
    spend = (
        replay_spend(lines, plan, rounds, paths, manifest, failure, link, prior)
        if manifest
        else None
    )
    parts = (*before, Part(rounds, spend, manifest.digest)) if manifest and spend else ()

    def verified(report: Report | IntervalReport, labels: Mapping[str, str]) -> Verified:
        if link and isinstance(report, IntervalReport):
            report = ContinuedIntervalReport(
                **vars(replace(report, schema="arci-change-report/9")), parts=list(parts)
            )
        elif link and isinstance(report, CaseHistoryReport):
            report = ContinuedCaseHistoryReport(
                **vars(replace(report, schema="arci-change-report/11")), parts=list(parts)
            )
        elif link and isinstance(report, RandomOrderReport):
            report = ContinuedRandomOrderReport(
                **vars(replace(report, schema="arci-change-report/13")), parts=list(parts)
            )
        elif link and isinstance(report, Report):
            report = ContinuedReport(
                **vars(replace(report, schema="arci-change-report/8")), parts=list(parts)
            )
        counts = _task_counts(tasks, labels)
        history_rule = isinstance(report, HistoryReport)
        omitted = omitted_pairs(tasks, rounds, report.verdict) if history_rule else ()
        return Verified(report, counts, manifest, plan, rule, original, parts, tuple(omitted))

    verdict = decision.verdict if decision else Verdict.INCONCLUSIVE
    code = decision.exit_code if decision else 2
    early_stop = decision.stop_reason if isinstance(decision, TunedDecision) else None
    if failure:
        if early_stop or verdict != Verdict.INCONCLUSIVE or failure.round > rule.max_rounds:
            raise ValueError("failed launch after campaign stop")
        verdict, code = Verdict.ERROR, 3
    line = f"VERDICT: {verdict} (exit {code})"
    if [s for s in lines if s.startswith("VERDICT:")] != [line] or CANCELLATION_LINE in lines:
        raise ValueError("transcript verdict differs from replay")
    stop = "crossing" if verdict != Verdict.INCONCLUSIVE else "cap"
    if verdict == Verdict.ERROR:
        stop = "error"
    if manifest:
        if manifest.verdict_line != line:
            raise ValueError("manifest verdict differs from replay")
        if early_stop:
            stop = early_stop
        elif verdict == Verdict.INCONCLUSIVE and rounds < rule.max_rounds:
            if not spend or not spend.reasons:
                raise ValueError("unconfirmed early stop")
            stop = "budget"
        expected_reasons = {stop}
        if stop == "budget":
            expected_reasons.add(
                "stopped by budget" if rounds else "stopped by budget before any evaluated round"
            )
        if manifest.stop_reason not in expected_reasons or bool(spend and spend.reasons) != (
            stop == "budget"
        ):
            raise ValueError("inconsistent stop reason")
    elif (
        not isinstance(decision, OutcomeDecision)
        or not original
        or not _complete_v1(transcript, root, original, decision, str(plan["format"]))
    ):
        raise ValueError("unfinished campaign")
    elif stop == "cap" and rounds != rule.max_rounds:
        raise ValueError("unconfirmed early stop")
    tasks = decision.tasks if decision else ()
    if crashes is not None and not failure:
        crashes.extend(_crash_lines(plan, rule, decision, read))
        crashes.extend(_low_lines(rule, decision, read))
    if isinstance(rule, IntervalRule):
        if (
            not manifest
            or spend is None
            or (decision is not None and not isinstance(decision, IntervalDecision))
        ):
            raise ValueError("incomplete interval campaign")
        looks = decision.history if decision else ()
        if not looks:
            explanation = "Stopped by budget before any evaluated round."
        elif verdict == Verdict.ERROR:
            explanation = (
                f"At round {rounds}, {looks[-1].errored_pairs} errored pairs "
                f"exceeded the registered tolerance of {rule.max_errored_pairs}."
            )
        else:
            explanation = " ".join(looks[-1].reasons(rule))
        if failure:
            explanation = failure.explain()
        stop_text = stop
        if stop == "budget":
            base = "stopped by budget" if rounds else "stopped by budget before any evaluated round"
            stop_text = f"{base} ({', '.join(spend.reasons)})"
        labels = _labels(rule, redact_task_ids)
        interval_report = IntervalReport(
            schema="arci-change-report/2",
            verdict=verdict.value,
            exit_code=code,
            explanation=explanation,
            margin=None,
            rule="interval",
            block_above=rule.block_above,
            pass_below=rule.pass_below,
            grid=GRID,
            stake_64ths=rule.stake_64ths,
            tasks=len(rule.tasks),
            interval=looks[-1].interval() if looks else None,
            limits_crossed=bool(looks) and looks[-1].limits_crossed,
            baseline_passes=sum(t.baseline_successes for t in tasks),
            candidate_passes=sum(t.candidate_successes for t in tasks),
            pairs=len(rule.tasks) * rounds,
            rounds=rounds,
            cap=rule.max_rounds,
            stop_reason=stop_text,
            budget=spend,
            cost_fields=manifest.cost_fields,
            threshold="40",
            block_threshold="40",
            cluster=rule.cluster,
            floor=None,
            critical_margin=None,
            critical_losses={},
            flags=_interval_flags(looks),
            history=[_interval_round(look, len(rule.tasks)) for look in looks],
            losses={labels[t.task_id]: t.counts.minus for t in tasks if t.counts.minus >= 2},
            assumptions=interval_assumptions(),
            coverage=coverage,
            provenance=provenance,
            replay="Run `arci change-report .` to verify the failed launch and completed rounds."
            if failure
            else "From the campaign directory, run `arci change-report .` to verify the "
            "budget stop."
            if not rounds
            else "Run `arci verdict` with the registered rule and both arms' scored snapshots "
            "in round order. Exclude discovery.",
        )
        return verified(interval_report, labels)
    if isinstance(rule, TunedRule):
        if (
            not manifest
            or spend is None
            or (decision is not None and not isinstance(decision, TunedDecision))
        ):
            raise ValueError("incomplete tuned campaign")
        last = decision.history[-1] if decision else None
        explanation = (
            " ".join(last.reasons(rule))
            if last
            else "Stopped by budget before any evaluated round."
        )
        stop_text = stop
        if stop == "budget":
            base = "stopped by budget" if rounds else "stopped by budget before any evaluated round"
            stop_text = f"{base} ({', '.join(spend.reasons)})"
        labels = _labels(rule, redact_task_ids)
        limit = effective_limit(rule)
        if stop == "futility" and rounds == limit:
            stop_text = "policy_limit" if limit < rule.max_rounds else "cap"
            explanation = f"Reached the effective limit of {limit} rounds."
        tuned_report = TunedReport(
            # Include every byte used by replay even if two histories aggregate identically.
            evidence_sha256=hash_record(
                {name: hash_bytes(data) for name, data in manifest.evidence.items()}
            ),
            effective_limit=limit,
            schema={
                "tuned": "arci-change-report/3",
                "bellman": "arci-change-report/4",
                "sparse": "arci-change-report/5",
                "centered": "arci-change-report/6",
                "centered-v2": "arci-change-report/7",
            }[rule.name],
            rule=rule.name,
            stake=rule.stake,
            max_error_rate=rule.max_error_rate,
            margin=rule.margin,
            verdict=verdict.value,
            exit_code=code,
            explanation=failure.explain() if failure else explanation,
            baseline_passes=sum(t.baseline_successes for t in tasks),
            candidate_passes=sum(t.candidate_successes for t in tasks),
            pairs=len(rule.tasks) * rounds,
            rounds=rounds,
            cap=rule.max_rounds,
            stop_reason=stop_text,
            budget=spend,
            cost_fields=manifest.cost_fields,
            threshold="40",
            block_threshold="40",
            cluster=rule.cluster,
            floor=None,
            critical_margin=None,
            critical_losses={},
            flags=list(last.flags) if last else [],
            history=history,
            losses={labels[t.task_id]: t.counts.minus for t in tasks if t.counts.minus >= 2},
            assumptions=(
                CENTERED_V2_WARNING + "\n"
                if rule.centered_v2
                else CENTERED_WARNING + "\n"
                if rule.centered
                else ""
            )
            + (SPARSE_WARNING + "\n" if rule.sparse else "")
            + tuned_assumptions(rule.cluster)
            + "\n"
            + conditions(rule),
            coverage=coverage,
            provenance=provenance,
            replay="Run `python -m bench.research change-report .` to verify the campaign.",
        )
        return verified(tuned_report, labels)
    explanation = {
        Verdict.ERROR: (
            f"At round {rounds}, {sum(t.counts.errored for t in tasks)} errored pairs "
            f"exceeded the registered tolerance of {rule.max_errored_pairs}."
        ),
        Verdict.PASS: f"Main PASS crossed its threshold for a mean loss below {rule.margin}.",
        Verdict.BLOCK: f"Main BLOCK crossed its threshold for a mean loss above {rule.margin}.",
        Verdict.INCONCLUSIVE: f"No wealth crossed its threshold at the {rule.margin} margin.",
    }[verdict]
    labels = _labels(rule, redact_task_ids)
    critical_losses: dict[str, int] = {}
    flags: list[str] = []
    if isinstance(rule, ChangeRule | HistoryRule):
        if spend is None:
            raise ValueError("missing version-2 budget summary")
        if not rounds:
            explanation = "Stopped by budget before any evaluated round."
    if isinstance(rule, ChangeRule):
        losses = {t.task_id: t.counts.minus for t in tasks}
        critical_losses = {labels[t]: losses.get(t, 0) for t in rule.critical}
        if isinstance(decision, ChangeDecision):
            if verdict != Verdict.ERROR:
                explanation = " ".join(decision.history[-1].reasons(rule, labels.__getitem__))
            flags = errored_round_flags(decision.history)
    elif isinstance(decision, HistoryDecision):
        explanation = " ".join(decision.reasons)
        flags = kind_of(decision).flags(decision.history)
    if failure:
        explanation = failure.explain()
    stop_text = stop
    if stop == "budget":
        named = ", ".join(spend.reasons) if spend else ""
        base = "stopped by budget" if rounds else "stopped by budget before any evaluated round"
        stop_text = f"{base} ({named})" if named else base
    threshold = "40" if isinstance(rule, ChangeRule | HistoryRule) else str(rule_of(rule).threshold)
    report = Report(
        schema="arci-change-report/1",
        verdict=verdict.value,
        exit_code=code,
        explanation=explanation,
        margin=rule.margin,
        baseline_passes=sum(t.baseline_successes for t in tasks),
        candidate_passes=sum(t.candidate_successes for t in tasks),
        pairs=history[-1].pairs if history else 0,
        rounds=rounds,
        cap=rule.max_rounds,
        stop_reason=stop_text,
        budget=spend,
        cost_fields=manifest.cost_fields if manifest else {},
        threshold=threshold,
        block_threshold=str(rule.design.block_threshold)
        if isinstance(rule, ChangeRule)
        else threshold,
        cluster=rule.cluster if isinstance(rule, ChangeRule | HistoryRule) else None,
        floor=rule.floor if isinstance(rule, ChangeRule) else None,
        critical_margin=rule.critical_margin
        if critical_losses and isinstance(rule, ChangeRule)
        else None,
        critical_losses=critical_losses,
        flags=flags,
        history=history,
        losses={labels[t.task_id]: t.counts.minus for t in tasks if t.counts.minus >= 2},
        assumptions=assumptions(rule.cluster)
        if isinstance(rule, ChangeRule)
        else kind_of(rule).conditions()
        if isinstance(rule, HistoryRule)
        else ASSUMPTIONS,
        coverage=coverage,
        provenance=provenance,
        replay="Run `arci change-report .` to verify the failed launch and completed rounds."
        if failure
        else "From the campaign directory, run `arci change-report .` to verify the budget stop."
        if not rounds
        else "Run `arci verdict` with the registered rule and both arms' scored snapshots "
        "in round order. Exclude discovery.",
    )
    if isinstance(rule, CaseHistoryRule):
        report = CaseHistoryReport(
            **vars(replace(report, schema="arci-change-report/10")),
            rule="case-history",
            shares=list(rule.shares),
            tasks=len(rule.tasks),
            terms=kind_of(rule).line(rule),
        )
    elif isinstance(rule, HistoryRule):
        report = RandomOrderReport(
            **vars(replace(report, schema="arci-change-report/12")),
            rule="random-order",
            tasks=len(rule.tasks),
            terms=kind_of(rule).line(rule),
        )
    return verified(report, labels)


def _task_counts(
    tasks: Sequence[OutcomeTaskCounts], labels: Mapping[str, str]
) -> tuple[TaskCounts, ...]:
    return tuple((labels[t.task_id], t.counts.minus, t.counts.plus) for t in tasks)


def _limit(j: int) -> str:
    return "none yet" if j in (NO_LOWER, NO_UPPER) else points(j)


def _interval_terms(r: IntervalReport) -> list[str]:
    """The interval and the rule, in the words the campaign transcript uses."""
    lines: list[str] = []
    if r.interval is not None:
        lines.append(f"95% interval for the mean pass-rate loss (old minus new): {r.interval}.")
    # A report of this kind always has the cap of its rule.
    lines.append(
        rule_text(
            _grid_index(r.block_above),
            _grid_index(r.pass_below),
            r.stake_64ths,
            r.tasks,
            cast(int, r.cap),
        )
    )
    return lines


def _grid_index(margin: str) -> int:
    return int(Fraction(margin) * GRID)


def _interval_evidence(r: IntervalReport) -> list[str]:
    lines = [
        "| Round | Pairs | Losses | Ties | Gains | Errored | Lower limit | Upper limit "
        "| Lower, this round | Upper, this round | Verdict |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for h in r.history:
        lines.append(
            f"| {h.round} | {h.pairs} | {h.losses} | {h.ties} | {h.gains} | {h.errored_pairs} | "
            f"{_limit(h.lo)} | {_limit(h.hi)} | {_limit(h.lo_now)} | {_limit(h.hi_now)} | "
            f"{h.verdict} |"
        )
    lines += [
        "",
        "Limits are percentage points of mean pass-rate loss (old minus new). Counts are "
        "totals through the round. The lower and upper limits include earlier complete "
        "round ends.",
    ]
    return lines


# Short forms of the reasons in the decision record (CaseHistoryLook.reasons).
_HOLDS: dict[Hold, str] = {
    "round": f"this rule gives no PASS or BLOCK before round {FIRST_VERDICT}",
    "lead": "all rounds together did not show a loss {side} the margin",
    "spread": "whole launches went up and down together, more than expected from separate tasks",
}


def _at_rounds(rounds: Sequence[int]) -> str:
    """Rounds in rising order, with three or more in a row put together: "rounds 3 to 5 and 8"."""
    runs: list[list[int]] = []
    for number in rounds:
        if runs and number == runs[-1][-1] + 1:
            runs[-1].append(number)
        else:
            runs.append([number])
    shown: list[str] = []
    for run in runs:
        shown += [f"{run[0]} to {run[-1]}"] if len(run) > 2 else map(str, run)
    *first, last = shown
    listed = f"{', '.join(first)} and {last}" if first else last
    return f"round{'' if len(rounds) == 1 else 's'} {listed}"


def _waits(history: Sequence[CaseHistoryRound], threshold: str | None) -> list[str]:
    """When and why a side that had reached the threshold got no verdict yet."""
    held: dict[tuple[str, Hold], list[int]] = {}
    for h in history:
        if h.pass_hold:
            held.setdefault(("PASS", h.pass_hold), []).append(h.round)
        if h.block_hold:
            held.setdefault(("BLOCK", h.block_hold), []).append(h.round)
    if not held:
        return []
    return [
        "",
        f"A side that has reached {threshold}, at that round or before it, can still have to wait "
        "for its verdict:",
        "",
        *(
            f"- {name} at {_at_rounds(at)}: "
            f"{_HOLDS[hold].format(side='below' if name == 'PASS' else 'above')}."
            for (name, hold), at in held.items()
        ),
    ]


def _case_history_evidence(r: CaseHistoryReport) -> list[str]:
    history: list[CaseHistoryRound] = []
    lines = [
        "| Round | Old passed, this round | New passed, this round | Pairs | Losses | Gains "
        "| Errored | PASS wealth | BLOCK wealth | Verdict |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for h in r.history:
        if not isinstance(h, CaseHistoryRound):
            raise ValueError("unexpected case history")
        history.append(h)
        lines.append(
            f"| {h.round} | {h.baseline_passes_this_round} | {h.candidate_passes_this_round} | "
            f"{h.pairs} | {h.losses} | {h.gains} | {h.errored_pairs} | "
            f"{h.pass_wealth} | {h.block_wealth} | {h.verdict} |"
        )
    waits = _waits(history, r.threshold)
    looks = [
        (h.pass_wealth, "PASS" in h.crossed, h.block_wealth, "BLOCK" in h.crossed) for h in history
    ]
    return [
        *lines,
        "",
        "Each wealth measures the evidence for one verdict. It starts at 1, and a verdict needs "
        f'{r.threshold}. The two columns "this round" are for that round alone. The other counts '
        "are totals through the round.",
        *past_crossing(r.verdict, looks),
        *waits,
        *([""] if waits and r.flags else []),
    ]


def _random_order_evidence(r: RandomOrderReport) -> list[str]:
    lines = [
        "| Round | Ran first | Old passed, this round | New passed, this round | Pairs | Losses "
        "| Gains | Errored | PASS wealth | BLOCK wealth | Verdict |",
        "|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for h in r.history:
        if not isinstance(h, RandomOrderRound):
            raise ValueError("unexpected random-order history")
        lines.append(
            f"| {h.round} | {'old' if h.old_first else 'new'} | {h.baseline_passes_this_round} | "
            f"{h.candidate_passes_this_round} | {h.pairs} | {h.losses} | {h.gains} | "
            f"{h.errored_pairs} | {h.pass_wealth} | {h.block_wealth} | {h.verdict} |"
        )
    return [
        *lines,
        "",
        '"Ran first" is the version whose launch came first in that round. A random draw before '
        "round 1 decided it.",
        "Each wealth measures the evidence for one verdict. It starts at 1, and a verdict needs "
        f'{r.threshold}. The two columns "this round" are for that round alone. The other counts '
        "are totals through the round.",
        *(
            f"In round {h.round} both wealths have reached {r.threshold}. "
            "Then the verdict is BLOCK."
            for h in r.history
            if h.crossed == _crossed(True, True) and h.verdict == Verdict.BLOCK
        ),
    ]


def _reasons(r: CaseHistoryReport) -> str:
    """The explanation. If both sides wait, each reason is an item of a list."""
    reasons = re.split(" (?=No decision: )", r.explanation)
    return "\n".join(f"- {reason}" for reason in reasons) if len(reasons) > 1 else r.explanation


def _scope(r: Report | IntervalReport) -> list[str]:
    """The scope paragraph under the verdict heading (record 0036); never in the JSON."""
    if r.verdict == Verdict.ERROR.value or not r.rounds:
        return []
    # Every campaign kind records tasks x rounds pairs, so the quotient is the task count.
    tasks = r.tasks if isinstance(r, IntervalReport) else r.pairs // r.rounds
    return [scope_line(tasks), ""]


def _warning(r: Report | IntervalReport, tasks: Sequence[TaskCounts]) -> list[str]:
    """The per-task warning section (record 0038); never for ERROR or before a round."""
    if r.verdict == Verdict.ERROR.value or not r.rounds or not tasks:
        return []
    return ["", *warning_markdown(tasks, r.rounds, label=markdown_label)]


def _next(
    r: Report | IntervalReport,
    tasks: Sequence[TaskCounts],
    pause: Pause | None,
    in_ledger: bool,
    over: str,
) -> list[str]:
    """The next steps under the explanation (record 0046); never in the JSON."""
    if isinstance(r, TunedReport | ShadowReport) or r.cap is None or in_ledger:
        return []
    critical: list[str] = []
    floor = uneven = False
    if isinstance(r, Report) and r.history:
        last = r.history[-1]
        critical = [task for task, c in last.critical_block.items() if c.crossed]
        floor = "Floor BLOCK" in last.components and last.components["Floor BLOCK"].crossed
        if isinstance(last, CaseHistoryRound):
            uneven = "spread" in (last.pass_hold, last.block_hold)
    kind = KINDS[r.rule] if isinstance(r, HistoryReport) else None
    standing = Standing(
        Verdict(r.verdict),
        r.rounds,
        r.cap,
        tasks,
        critical=critical,
        floor=floor,
        interval=isinstance(r, IntervalReport),
        first=kind.first if kind else 1,
        most=kind.most if kind else None,
        uneven=uneven,
        pause=pause,
        over=over,
        ci=any(key in r.provenance for key in (*CI_FIELDS, "old_commit")),
        against="old_commit" in r.provenance,
    )
    return next_markdown(next_steps(standing, markdown_label))


def _parts_table(parts: Sequence[Part], stop_reason: str) -> list[str]:
    lines = [
        "",
        "### Parts",
        "",
        "This campaign was paused and continued. The launches, minutes, USD and caps above are "
        "those of the last part. A reported cost source counts the launches of all parts. Every "
        "part is verified.",
        "",
        "| Part | Rounds | Launches | Minutes | USD | Caps | Stop |",
        "|---:|---|---:|---:|---:|---|---|",
    ]
    done = 0
    for number, part in enumerate(parts, 1):
        b = part.budget
        rounds = f"{done + 1} to {part.rounds}" if part.rounds > done else "none"
        caps = ", ".join(f"{k} = {v}" for k, v in b.caps.items()) or "none"
        stop = stop_reason if number == len(parts) else f"budget ({', '.join(b.reasons)})"
        lines.append(
            f"| {number} | {rounds} | {b.launches} | {b.elapsed_minutes} | "
            f"{'not reported' if b.cost_usd is None else b.cost_usd} | {caps} | {stop} |"
        )
        done = part.rounds
    return lines


def markdown(
    r: Report | IntervalReport,
    tasks: Sequence[TaskCounts] = (),
    crashes: Sequence[str] = (),
    pause: Pause | None = None,
    *,
    in_ledger: bool = False,
    over: str = "",
    omitted: Sequence[str] = (),
) -> str:
    """The report as Markdown. tasks, from verified_report, adds the per-task warning.

    crashes, from verified_report too, adds the warnings of records 0041 and 0050 under the
    explanation, where a shortened pull request comment still shows them. pause adds how to continue
    the campaign, and over what an ERROR means for the campaign that this one continued. omitted
    says how many errored pairs the per-task warning leaves out. The JSON report never holds any of
    them.
    """
    heading = f"## VERDICT: {r.verdict} (exit {r.exit_code})"
    if isinstance(r, TunedReport):
        code = 3 if r.verdict == "ERROR" else 2
        heading = (
            f"## Research only. Statistical result {r.verdict}. "
            f"Ineligible for CI (exit {code}). Stop reason {r.stop_reason}."
        )
    lines = [
        heading,
        "",
        *_scope(r),
        markdown_label(r.explanation)
        if not isinstance(r, IntervalReport)
        and r.history
        and any(c.crossed for c in r.history[-1].critical_block.values())
        else _reasons(r)
        if isinstance(r, CaseHistoryReport)
        else r.explanation,
        "",
        *crashes,
        *(line for notice in omitted for line in (notice, "")),
        *_next(r, tasks, pause, in_ledger, over),
        "| Baseline passed | Candidate passed | Pairs | Rounds / cap | Stop |",
        "|---:|---:|---:|---:|---|",
        f"| {r.baseline_passes} | {r.candidate_passes} | {r.pairs} | "
        f"{r.rounds} / {r.cap if r.cap is not None else 'unregistered'} | {r.stop_reason} |",
        "",
    ]
    if isinstance(r, ShadowReport):
        lines.append(f"Low-disagreement shadow. Ledger deadline {r.deadline} pairs.")
    if isinstance(r, IntervalReport):
        lines.extend(_interval_terms(r))
    elif isinstance(r, HistoryReport):
        lines.append(r.terms)
    elif isinstance(r, TunedReport):
        terms = (
            f"{r.rule.capitalize()} rule with margin {r.margin}, cluster {r.cluster}, "
            f"policy `{r.stake}` "
            if r.rule in ("bellman", "sparse", "centered", "centered-v2")
            else f"Tuned rule with margin {r.margin}, cluster {r.cluster}, stake {r.stake} "
        )
        lines.append(
            terms + f"and threshold 40 in each direction. Error tolerance {r.max_error_rate} "
            "of attempted arms at each complete round."
        )
    elif r.cluster is not None:
        lines.append(
            f"Cluster: {r.cluster}. Main margin {r.margin}. PASS threshold {r.threshold}. "
            f"BLOCK threshold {r.block_threshold}."
        )
        if r.floor:
            lines.append(f"Candidate pass-rate floor: {r.floor}.")
        if r.critical_margin:
            lines.append(f"Critical-task loss margin: {r.critical_margin}.")
    if b := r.budget:
        lines.append(f"Launches: {b.launches}. Elapsed minutes: {b.elapsed_minutes}.")
        if b.caps:
            lines.append("Caps: " + ", ".join(f"{k} = {v}" for k, v in b.caps.items()) + ".")
        if b.cost_usd is not None:
            lines.append(
                f"Actual USD: {b.cost_usd}. Cost uses top-level costUsd when present, "
                "otherwise the sum of runs' costUsd. judgeCostUsd is excluded from the sum."
            )
        if b.admission_estimates_usd:
            lines.append("Admission estimates (USD): " + ", ".join(b.admission_estimates_usd) + ".")
        if b.reasons:
            lines.append("Exhausted: " + ", ".join(b.reasons) + ".")
    for source, launches in r.cost_fields.items():
        which = " in all parts" if isinstance(r, Continued) else ""
        lines.append(f"Reported cost source: `{source}` ({launches} launches{which}).")
    if isinstance(r, Continued):
        lines.extend(_parts_table(r.parts, r.stop_reason))
    lines += ["", "### Evidence by round", ""]
    if isinstance(r, IntervalReport):
        lines.extend(_interval_evidence(r))
    elif isinstance(r, CaseHistoryReport):
        lines.extend(_case_history_evidence(r))
    elif isinstance(r, RandomOrderReport):
        lines.extend(_random_order_evidence(r))
    elif isinstance(r, TunedReport):
        lines += [
            "| Round | Pairs | Losses | Gains | Errored arms | Stake | "
            "PASS wealth | BLOCK wealth | Verdict |",
            "|---:|---:|---:|---:|---:|---:|---:|---:|---|",
        ]
        for row in r.history:
            if not isinstance(row, TunedRound):
                raise ValueError("unexpected tuned history")
            lines.append(
                f"| {row.round} | {row.pairs} | {row.losses} | {row.gains} | {row.errored_arms} "
                f"| {row.stake} | {row.pass_wealth} | {row.block_wealth} | {row.verdict} |"
            )
    elif r.cluster is not None:
        lines += ["| Round | Pairs | Losses | Gains | Verdict |", "|---:|---:|---:|---:|---|"]
        for h in r.history:
            lines.append(f"| {h.round} | {h.pairs} | {h.losses} | {h.gains} | {h.verdict} |")
        if any(h.components or h.critical_block for h in r.history):
            lines += [
                "",
                "| Round | Component | Wealth | Threshold | Ever crossed |",
                "|---:|---|---:|---:|---|",
            ]
        for h in r.history:
            entries = [
                (name, c, r.threshold if name.endswith("PASS") else r.block_threshold)
                for name, c in h.components.items()
            ]
            entries.extend(
                (f"Critical BLOCK {markdown_label(t)}", c, r.block_threshold)
                for t, c in h.critical_block.items()
            )
            for name, component, threshold in entries:
                lines.append(
                    f"| {h.round} | {name} | {component.wealth} | {threshold} | "
                    f"{'yes' if component.crossed else 'no'} |"
                )
    else:
        lines += [
            "| Round | Pairs | Losses | Gains | PASS wealth | BLOCK wealth | Crossing |",
            "|---:|---:|---:|---:|---:|---:|---|",
        ]
        for h in r.history:
            crossing = h.crossed if h.crossed == "none" else f"{h.crossed} at {r.threshold}"
            lines.append(
                f"| {h.round} | {h.pairs} | {h.losses} | {h.gains} | "
                f"{h.pass_wealth} | {h.block_wealth} | {crossing} |"
            )
    lines.extend(r.flags)
    lines += ["", "### Tasks lost in two or more rounds", ""]
    lines.extend([f"- {markdown_label(t)} ({n} losses)" for t, n in r.losses.items()] or ["None."])
    lines.extend(_warning(r, tasks))
    if r.critical_losses:
        lines += ["", "### Critical tasks", ""]
        lines.extend(
            f"- {markdown_label(task)} ({n} losses)" for task, n in r.critical_losses.items()
        )
        lines.append("A missing veto is not evidence that the task did not regress.")
    lines += ["", r.assumptions, "", "### Provenance and replay", "", r.coverage, ""]
    lines.extend(f"- {markdown_label(k)}: {markdown_label(v)}" for k, v in r.provenance.items())
    return "\n".join([*lines, "", r.replay, ""])


def _same_destination(first: Path, second: Path) -> bool:
    a, b = first.resolve(), second.resolve()
    if a == b or (a.exists() and b.exists() and a.samefile(b)):
        return True
    if a.exists() or b.exists() or not a.parent.samefile(b.parent):
        return False
    # Probe the destination filesystem's case and Unicode equivalence when
    # neither entry exists yet, without touching either requested destination.
    with TemporaryDirectory(dir=a.parent) as directory:
        probe = Path(directory)
        (probe / a.name).touch(exist_ok=False)
        return (probe / b.name).exists()


def _report_and_text(
    campaign: Path, redact_task_ids: bool
) -> tuple[Report | IntervalReport | CaseReport, Callable[[], str]]:
    """The verified report, and a function that gives it as Markdown."""
    if runs_single_tasks(campaign):
        from arci.case_report import verify

        try:
            case = verify(campaign, verify_manifest(campaign), redact=redact_task_ids)
        except (KeyError, TypeError) as exc:
            raise ValueError("a file or a field is missing") from exc
        return case.report, lambda: case.text
    crashes: list[str] = []
    found = verify_campaign(campaign, redact_task_ids=redact_task_ids, crashes=crashes)
    return found.report, lambda: markdown(
        found.report,
        found.counts,
        crashes,
        found.pause(),
        in_ledger=found.in_ledger,
        over=found.over,
        omitted=found.omitted,
    )


def _is_special(path: Path) -> bool:
    """The report takes the place of the entry. For root this would replace /dev/null, or the link
    /dev/stdout, which can lead to a normal file."""
    return (path.exists() and not path.is_file()) or path.parent.resolve() == Path("/dev")


def change_report(
    campaign: Path, markdown_path: Path | None, json_path: Path | None, *, redact_task_ids: bool
) -> int:
    try:
        root = campaign.resolve()
        paths = [p for p in (markdown_path, json_path) if p is not None]

        def inside_campaign(path: Path) -> bool:
            # Check both the entry being replaced and the target of a final symlink.
            # samefile also recognizes alternate spellings on case-insensitive volumes.
            for entry in (path.parent.resolve() / path.name, path.resolve()):
                if entry.is_relative_to(root) or any(
                    ancestor.exists() and ancestor.samefile(root)
                    for ancestor in (entry, *entry.parents)
                ):
                    return True
            return Path(os.path.abspath(path)).is_relative_to(Path(os.path.abspath(campaign)))

        for option, path in (("--markdown", markdown_path), ("--json", json_path)):
            if path and _is_special(path):
                print(f"change-report: {option} needs a normal file: {path}", file=sys.stderr)
                return 3
        if any(inside_campaign(p) for p in paths):
            print("change-report: output paths must be outside the campaign", file=sys.stderr)
            return 3
        if markdown_path and json_path and _same_destination(markdown_path, json_path):
            print("change-report: Markdown and JSON need distinct output paths", file=sys.stderr)
            return 3
        report, rendered = _report_and_text(campaign, redact_task_ids)
        for path in paths:
            content = (
                rendered()
                if path == markdown_path
                else json.dumps(asdict(report), indent=2)
                .replace("&", "\\u0026")
                .replace("<", "\\u003c")
                .replace(">", "\\u003e")
                + "\n"
            )
            # Replace the directory entry: an existing hardlink cannot modify evidence.
            with NamedTemporaryFile(
                dir=path.parent, delete=False, mode="w", encoding="utf-8"
            ) as stream:
                tmp = Path(stream.name)
                try:
                    stream.write(content)
                    stream.close()
                    os.replace(tmp, path)
                finally:
                    tmp.unlink(missing_ok=True)
        if not paths:
            sys.stdout.write(rendered())
            sys.stdout.flush()
        return report.exit_code
    except BrokenPipeError:
        silence_broken_pipe()
        return 3
    except (OSError, ValueError, ArithmeticError, RecursionError, RuntimeError):
        print(
            "change-report: verification failed or report destination is invalid", file=sys.stderr
        )
        return 3
