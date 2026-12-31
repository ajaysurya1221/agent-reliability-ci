"""arci change-report for a campaign with the random-cases rule (record 0054).

It plays the campaign again from the result files: the same draws, the same bets, the same log and
the same decision, compared byte for byte. So it needs the result files of all pairs.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import cast

from arci.case_accounts import TARGET
from arci.case_campaign import add_old_results, first_results, plan_record, plan_text
from arci.case_log import (
    ARMS,
    SUFFIX,
    CaseFormat,
    CaseLog,
    Copies,
    Lost,
    Run,
    pair_folder,
    read_rows,
)
from arci.case_replay import load_random_cases
from arci.case_text import UNEVEN, conditions, graded, never_alone, next_lines, render, worse
from arci.change_manifest import ManifestCheck
from arci.change_random_cases import NAME, CaseCampaign, RandomCasesDecision, RandomCasesRule
from arci.change_report import Spend, evidence_object, provenance_fields, replay_spend
from arci.change_rule import markdown_label
from arci.hashing import hash_bytes
from arci.importers import OutcomeValue
from arci.outcome_schema import OutcomeTaskCounts
from arci.schema import Verdict
from arci.suite_schedule import Arm

_ERROR_LINE = "VERDICT: ERROR (exit 3)"
_SUCCESS = (b"0\n", b"1\n")
_SHOWN = 50


@dataclass(frozen=True)
class TaskResult:
    task: str
    pairs: int
    errored: int
    old_passed: int
    new_passed: int


@dataclass(frozen=True)
class LostLaunches:
    version: str
    reason: str
    launches: int


@dataclass(frozen=True)
class CaseReport:
    schema: str
    verdict: str
    exit_code: int
    explanation: str
    stop_reason: str
    rule: str
    rule_sha256: str | None
    margin: str | None
    tasks: int
    tasks_compared: int
    pairs: int
    cap: int | None
    pairs_at_once: int | None
    errored_pairs: int
    threshold: str
    block_threshold: str
    pass_wealth: str | None
    block_wealth: str | None
    estimated_loss: str | None  # rough, and without an error limit
    results: list[TaskResult]  # the tasks that were drawn. Their counts are not pass rates
    always_failed: list[str]  # with both versions, although the old one had passed them before
    lost_launches: list[LostLaunches]
    budget: Spend | None
    assumptions: str
    coverage: str
    provenance: dict[str, str]
    replay: str


@dataclass(frozen=True)
class Found:
    report: CaseReport
    text: str  # the report as Markdown


def verify(root: Path, manifest: ManifestCheck, *, redact: bool) -> Found:
    """Play the campaign again. Raises ValueError if anything differs."""
    evidence = manifest.evidence
    provenance = provenance_fields(evidence["provenance.json"])
    lines = evidence["verdict.txt"].decode().splitlines()
    if [line for line in lines if line.startswith("VERDICT:")] != [manifest.verdict_line]:
        raise ValueError("transcript verdict differs from the manifest")
    base = CaseReport(
        schema="arci-change-report/14",
        verdict="ERROR",
        exit_code=3,
        explanation="The campaign ended before it had a verdict. verdict.txt has the reason.",
        stop_reason="error",
        rule=NAME,
        rule_sha256=None,
        margin=None,
        tasks=0,
        tasks_compared=0,
        pairs=0,
        cap=None,
        pairs_at_once=None,
        errored_pairs=0,
        threshold=str(TARGET),
        block_threshold=str(TARGET),
        pass_wealth=None,
        block_wealth=None,
        estimated_loss=None,
        results=[],
        always_failed=[],
        lost_launches=[],
        budget=None,
        assumptions="",
        coverage="Manifest sizes and digests verified.",
        provenance=provenance,
        replay="Run `arci change-report .` in the campaign directory to verify it.",
    )
    unfinished = "decision.json" not in evidence
    if unfinished and (manifest.stop_reason != "error" or manifest.verdict_line != _ERROR_LINE):
        raise ValueError("the campaign is not complete")  # also a plan, or a campaign cut short
    if "plan.json" not in evidence:
        if not unfinished or ("rule.yaml" in evidence and "pairs.jsonl" in evidence):
            raise ValueError("missing plan")
        return Found(base, _error_markdown(base))

    plan = evidence_object(evidence["plan.json"])
    fmt = cast(CaseFormat, plan.get("format"))
    if fmt not in SUFFIX:
        raise ValueError("invalid format")
    rule = _rule(evidence, plan, fmt)
    log = _replay(root, manifest, rule, fmt, unfinished)
    state = log.campaign
    labels = _labels(rule, redact)
    report = replace(
        base,
        rule_sha256=rule.digest(),
        margin=rule.margin,
        tasks=len(rule.tasks),
        pairs=state.pairs,
        cap=rule.max_pairs,
        pairs_at_once=rule.pairs_at_once,
        errored_pairs=state.errored,
        lost_launches=_lost(log.lost),
    )
    if unfinished:
        return Found(report, _error_markdown(report))

    decision = state.decision(log.digest)
    stored = RandomCasesDecision.model_validate(evidence_object(evidence["decision.json"]))
    if decision != stored:
        raise ValueError("decision differs from the replay")
    paths = [f"check/{arm}" for arm in ARMS] + ["discovery/baseline"]
    paths += [f"{pair_folder(n)}/{arm}" for n in range(1, state.pairs + 1) for arm in ARMS]
    spend = replay_spend(lines, plan, state.pairs, paths, manifest, None)
    if spend is None:
        raise ValueError("missing budget summary")
    early = decision.verdict is Verdict.INCONCLUSIVE and state.pairs < rule.max_pairs
    if early != (spend.reasons == ["minutes"]) or (spend.reasons and not early):
        raise ValueError("unconfirmed early stop")
    stop = {
        Verdict.PASS: "crossing",
        Verdict.BLOCK: "crossing",
        Verdict.INCONCLUSIVE: "stopped by budget" if early else "cap",
        Verdict.ERROR: "error",
    }[decision.verdict]
    if manifest.stop_reason != stop:
        raise ValueError("inconsistent stop reason")
    if manifest.verdict_line != f"VERDICT: {decision.verdict} (exit {decision.exit_code})":
        raise ValueError("manifest verdict differs from the replay")
    compared = sum(graded(t) > 0 for t in decision.tasks)
    report = replace(
        report,
        verdict=decision.verdict.value,
        exit_code=decision.exit_code,
        explanation=" ".join(decision.reasons),
        stop_reason=stop,
        tasks_compared=compared,
        pass_wealth=decision.pass_wealth,
        block_wealth=decision.block_wealth,
        estimated_loss=None if state.loss is None else f"{float(state.loss):.2f}",
        results=[
            TaskResult(
                labels[t.task_id],
                t.pairs,
                t.counts.errored,
                t.baseline_successes,
                t.candidate_successes,
            )
            for t in decision.tasks
        ],
        always_failed=[labels[task] for task in never_alone(rule, decision)],
        budget=spend,
        assumptions=conditions(),
        coverage="Manifest sizes and digests verified. Every draw, payment, log line and the "
        "decision were worked out again from the result files.",
    )
    return Found(report, _markdown(report, rule, state, decision, labels))


def _labels(rule: RandomCasesRule, redact: bool) -> dict[str, str]:
    return {t: f"task-{i:04d}" if redact else t for i, t in enumerate(rule.tasks, 1)}


def _rule(
    evidence: Mapping[str, bytes], plan: Mapping[str, object], fmt: CaseFormat
) -> RandomCasesRule:
    """The registered rule, checked against the plan and against the first run."""
    rule = load_random_cases(evidence["rule.yaml"])
    if rule is None or evidence["rule.sha256"] != (rule.digest() + "\n").encode():
        raise ValueError("rule digest differs")
    baseline, candidate, budget = plan.get("baseline"), plan.get("candidate"), plan.get("budget")
    # The strict reader does not give the limit as the float that was written.
    timeout: object = json.loads(evidence["plan.json"])["timeout_seconds"]
    if (
        not isinstance(baseline, str)
        or not isinstance(candidate, str)
        or not isinstance(budget, dict)
        or not isinstance(timeout, int | float)
        or set(caps := cast("dict[str, str]", budget)) - {"max_minutes"}
        or evidence["plan.json"]
        != plan_text(plan_record(rule, baseline, candidate, fmt, timeout, caps))
    ):
        raise ValueError("plan differs from the rule")
    if evidence["discovery/baseline.exit"] not in _SUCCESS:
        raise ValueError("the first run failed")
    first = evidence[f"discovery/baseline.snapshot.{SUFFIX[fmt]}"]
    found: dict[str, OutcomeValue | None] = {}
    for row in read_rows(first, fmt, "baseline", 0):
        if row.task_id in found:
            raise ValueError("repeated task in the first run")
        found[row.task_id] = row.outcome
    old, _ = first_results(found)
    files = sorted(name for name in evidence if name.startswith("old-results/"))
    if set(files) != {f"old-results/{n:03d}.{SUFFIX[fmt]}" for n in range(1, len(files) + 1)}:
        raise ValueError("old results out of sequence")
    for name in files:
        add_old_results(old, evidence[name], fmt)
    if dict(zip(rule.tasks, rule.old_results, strict=True)) != old:
        raise ValueError("the rule differs from the first run and the old results")
    return rule


def _replay(
    root: Path, manifest: ManifestCheck, rule: RandomCasesRule, fmt: CaseFormat, unfinished: bool
) -> CaseLog:
    log = CaseLog(CaseCampaign(rule), fmt, Copies())
    state = log.campaign
    suffix = SUFFIX[fmt]
    first = f"discovery/baseline.snapshot.{suffix}"
    log.copies.add(manifest.evidence[first], fmt, f"discovery/baseline.{suffix}")
    raw = manifest.evidence.get("pairs.jsonl", b"" if unfinished else None)
    if raw is None or (raw and not raw.endswith(b"\n")):
        raise ValueError("incomplete log of the pairs")
    written = raw.splitlines(keepends=True)
    while state.pairs < len(written):
        if log.over:
            raise ValueError("pairs after the end of the campaign")
        group = state.draw()
        lines = written[state.pairs : state.pairs + len(group)]
        if len(lines) != len(group):
            raise ValueError("incomplete group of pairs")
        runs: dict[tuple[int, Arm], Run] = {}
        for drawn, line in zip(group, lines, strict=True):
            record = evidence_object(line)
            for arm in ARMS:
                name = f"{pair_folder(drawn.pair)}/{arm}.{suffix}"
                runs[drawn.pair, arm] = _run(root, manifest, name, record.get(arm))
        if log.settle(group, runs) != b"".join(lines):
            raise ValueError("the log differs from the replay")
    if hash_bytes(raw) != log.digest:
        raise ValueError("the log differs from the replay")
    if unfinished and log.over:
        raise ValueError("the campaign had a verdict")
    folders = {name.split("/")[1] for name in manifest.files if name.startswith("pairs/")}
    # A campaign that ended in an error may have a last group that is not in the log.
    extra = rule.pairs_at_once if unfinished else 0
    most = state.pairs + extra
    if (
        not all(re.fullmatch(r"[0-9]{5}", f) and 1 <= int(f) <= most for f in folders)
        or not {f"{n:05d}" for n in range(1, state.pairs + 1)} <= folders
    ):
        raise ValueError("folders of pairs out of sequence")
    return log


def _run(root: Path, manifest: ManifestCheck, name: str, record: object) -> Run:
    if not isinstance(record, dict):
        raise ValueError("invalid log line")
    fields = cast("dict[str, object]", record)
    code, timed_out = fields.get("exit"), fields.get("timed_out")
    if type(code) is not int or type(timed_out) is not bool:
        raise ValueError("invalid log line")
    run = Run(code, timed_out, None)
    if not run.usable or name not in manifest.files:
        return run
    if name in manifest.missing:
        raise ValueError(f"missing result file: {name}")
    path = root / name
    if path.is_symlink():
        raise ValueError("a result file is a link")
    return replace(run, raw=path.read_bytes())


def _lost(lost: list[Lost]) -> list[LostLaunches]:
    kinds = Counter(("old" if each.arm == "baseline" else "new", each.why) for each in lost)
    return [LostLaunches(version, why, n) for (version, why), n in sorted(kinds.items())]


# --- the report as Markdown


def _lost_table(r: CaseReport) -> list[str]:
    if not r.lost_launches:
        return []
    return [
        "",
        "### Launches without a usable result",
        "",
        "| Version | Reason | Launches |",
        "|---|---|---:|",
        *(f"| {x.version} | {markdown_label(x.reason)} | {x.launches} |" for x in r.lost_launches),
    ]


def _table(
    heading: str, tasks: Sequence[OutcomeTaskCounts], label: Callable[[str], str]
) -> list[str]:
    lines = [
        "",
        heading,
        "",
        "| Task | Pairs | Old passed | New passed | Errored |",
        "|---|---:|---:|---:|---:|",
        *(
            f"| {label(t.task_id)} | {t.pairs} | {t.baseline_successes} | "
            f"{t.candidate_successes} | {t.counts.errored} |"
            for t in tasks[:_SHOWN]
        ),
    ]
    if (more := len(tasks) - _SHOWN) > 0:
        lines += ["", f"And {more} more. The JSON report has all of them."]
    return lines


def _end(r: CaseReport) -> list[str]:
    provenance = [f"- {markdown_label(k)}: {markdown_label(v)}" for k, v in r.provenance.items()]
    return ["", "### Provenance and replay", "", r.coverage, "", *provenance, "", r.replay, ""]


def _error_markdown(r: CaseReport) -> str:
    lines = [f"## VERDICT: {r.verdict} (exit {r.exit_code})", "", r.explanation]
    if r.pairs:
        lines += ["", f"{r.pairs} of at most {r.cap} pairs were finished before."]
    return "\n".join([*lines, *_lost_table(r), *_end(r)])


def _markdown(
    r: CaseReport,
    rule: RandomCasesRule,
    state: CaseCampaign,
    decision: RandomCasesDecision,
    labels: Mapping[str, str],
) -> str:
    def label(task: str) -> str:
        return markdown_label(labels[task])

    head, *body = render(rule, decision, state.loss, label=label, short=True)
    lines = [f"## {head}"]
    for line in [*body, *next_lines(rule, decision)]:
        lines += ["", line]
    if b := r.budget:
        caps = "".join(f" {k} = {v}." for k, v in b.caps.items())
        lines += ["", f"Launches: {b.launches}. Elapsed minutes: {b.elapsed_minutes}.{caps}"]
        if b.reasons:
            lines[-1] += " Exhausted: minutes."
    lines += _lost_table(r)
    if found := worse(decision.tasks):
        lines += _table("### Tasks that failed more often with the new version", found, label)
    others = [t for t in decision.tasks if t not in found]
    if others:
        lines += _table("### The other tasks that were compared", others, label)
    if found or others:
        lines += ["", UNEVEN]
    return "\n".join([*lines, "", r.assumptions.replace("\n", "\n\n"), *_end(r)])
