"""Opt-in Bellman shadow campaigns and exact replay of their paid prefixes."""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from fractions import Fraction
from typing import TYPE_CHECKING

from arci import low_rule
from arci.change_manifest import ManifestCheck
from arci.hashing import canonical_json, hash_bytes, hash_record
from arci.importers import OutcomeValue, loads_json
from arci.low_history import Opening
from arci.outcomes import read_outcome_rows
from arci.per_task import TaskCounts
from arci.schema import EXIT_CODES
from arci.suite_schedule import Arm, arm_order
from arci.suite_schema import parse_rational

if TYPE_CHECKING:
    from arci.change import Campaign
    from arci.change_report import LaunchFailure, Report

Row = list[tuple[int | None, int | None]]
Values = Mapping[str, OutcomeValue | None]


def _file(record: Mapping[str, object]) -> bytes:
    return canonical_json(record) + b"\n"


def _read(manifest: ManifestCheck, name: str) -> bytes:
    try:
        return manifest.evidence[name]
    except KeyError as exc:
        raise ValueError(f"absent required evidence {name}") from exc


def _value(value: str | None) -> int | None:
    if value is None or value == "error":
        return None
    if value not in ("pass", "fail"):
        raise ValueError("invalid task outcome")
    return int(value == "pass")


def _row(tasks: list[str], a: Values, b: Values) -> Row:
    return [(_value(a.get(t)), _value(b.get(t))) for t in tasks]


def _counts(row: Row) -> tuple[int, int]:
    return sum(a == 1 for a, _ in row), sum(b == 1 for _, b in row)


def _registration(
    opening: Opening,
    tasks: list[str],
    margin: str,
    baseline: str,
    candidate: str,
    timeout: str,
    discovery: str,
    provenance: str,
) -> tuple[bytes, str, bytes]:
    if (
        len(tasks) not in (100, 200)
        or tasks != sorted(set(tasks))
        or parse_rational(margin) not in (Fraction(1, 50), Fraction(3, 100))
        or any("{out}" not in cmd for cmd in (baseline, candidate))
        or not math.isfinite(float(timeout))
        or float(timeout) <= 0
    ):
        raise ValueError("invalid low-disagreement design or templates")
    fields = dict(
        schema="arci-low-rule/1",
        rule="low-disagreement",
        **opening.plan(),
        format="jsonl",
        cluster="none",
        margin=margin,
        tasks=tasks,
        max_rounds=20,
        timeout_seconds=timeout,
        discovery_sha256=discovery,
        provenance_sha256=provenance,
        template_sha256=dict(
            baseline=hash_bytes(baseline.encode()), candidate=hash_bytes(candidate.encode())
        ),
        budget={"max_launches": str(1 + 2 * opening.deadline)},
    )
    digest = hash_record(fields)
    plan = dict(
        **fields,
        baseline=baseline,
        candidate=candidate,
        rule_sha256=digest,
        arm_order=[arm_order(digest, 0, r) for r in range(1, 21)],
    )
    # Canonical JSON is a YAML subset. A distinct schema prevents v2 reinterpretation.
    return _file(fields), digest, _file(plan)


def _score(
    opening: Opening, rows: list[Row], margin: str, rule: str, previous: str, old: str, new: str
) -> tuple[low_rule.Result, bytes]:
    result = low_rule.evaluate(
        len(rows[0]),
        int(parse_rational(margin) * 100),
        opening.deadline,
        low_rule.route(opening.quiet, opening.stable),
        rows,
    )
    decision = dict(
        schema="arci-low-decision/1",
        rule_sha256=rule,
        previous_sha256=previous,
        baseline_sha256=old,
        candidate_sha256=new,
        last_round_evaluated=len(rows),
        verdict=result.verdict.value,
        exit_code=EXIT_CODES[result.verdict],
        terminal=result.terminal,
        reason=result.reason,
        switched=result.switched,
        quiet=result.quiet,
        stable=result.stable,
    )
    return result, _file(dict(**decision, seal=hash_record(decision)))


def run(
    campaign: Campaign,
    tasks: list[str],
    discovery_digest: str,
    baseline: str,
    candidate: str,
    margin: str,
    emit: Callable[[str], None],
    opening: Opening,
) -> int:

    if campaign.tracker is None or campaign.tracker.budget.max_launches != 1 + 2 * opening.deadline:
        raise ValueError("admission differs from deadline")

    rule, digest, plan = _registration(
        opening,
        tasks,
        margin,
        baseline,
        candidate,
        str(campaign.timeout),
        discovery_digest,
        hash_bytes(campaign.registration[campaign.root / "provenance.json"]),
    )
    campaign.register("rule.yaml", rule.decode())
    campaign.register("rule.sha256", digest + "\n")
    campaign.register("plan.json", plan.decode())
    campaign.tasks = frozenset(tasks)
    emit(f"Experimental shadow. {len(tasks)} tasks. {opening.deadline} pairs. Discovery charged.")
    rows: list[Row] = []
    previous = hash_bytes(plan)
    for number in range(1, opening.deadline + 1):
        if not campaign.tracker.admit_round()[0]:
            raise ValueError("unexpected admission refusal")
        pair = {arm: campaign.launch(arm, number) for arm in arm_order(digest, 0, number)}
        a, b = pair["baseline"], pair["candidate"]
        rows.append(_row(tasks, a[1], b[1]))
        campaign.count_round(len(tasks), *_counts(rows[-1]))
        result, data = _score(opening, rows, margin, digest, previous, a[0].digest, b[0].digest)
        campaign.save_decision(number, data)
        previous = hash_bytes(data)
        if result.terminal:
            campaign.verify()
            campaign.verify_results()
            campaign.stop_reason = result.reason
            code = EXIT_CODES[result.verdict]
            emit(f"Shadow stop after {number} pairs ({result.reason}). No automatic CI promotion.")
            emit(f"VERDICT: {result.verdict.value} (exit {code})")

            return code
    raise ValueError("missing terminal decision")


def _parse(
    manifest: ManifestCheck, arm: Arm, index: int, tasks: frozenset[str] | None
) -> tuple[Values, str]:
    folder = f"round-{index:03d}" if index else "discovery"
    path = f"{folder}/{arm}.snapshot.jsonl"
    raw = _read(manifest, path)
    parsed = read_outcome_rows(
        raw.decode("utf-8-sig"), fmt="jsonl", path=path, arm=arm, position=index, tasks=tasks
    )
    if parsed.rounds != (index,):
        raise ValueError("invalid snapshot round")
    return {row.task_id: row.outcome for row in parsed.rows}, hash_bytes(raw)


def _text(plan: Mapping[str, object], key: str) -> str:
    text = plan.get(key)
    if not isinstance(text, str):
        raise ValueError("invalid plan text field")
    return text


def _check(
    manifest: ManifestCheck, plan: Mapping[str, object], count: int, expected: Opening | None = None
) -> tuple[Opening, list[str], list[Row], list[low_rule.Result]]:
    opening = Opening.model_validate_json(canonical_json(plan.get("admission")))
    if (expected is not None and opening != expected) or not 1 <= count <= opening.deadline:
        raise ValueError("wrong admission or paid prefix")
    discovery, discovery_hash = _parse(manifest, "baseline", 0, None)
    tasks = sorted(discovery)
    margin = _text(plan, "margin")
    baseline, candidate = _text(plan, "baseline"), _text(plan, "candidate")
    provenance = _read(manifest, "provenance.json")
    environment = loads_json(provenance.decode())
    if (
        not isinstance(environment, dict)
        or environment.get("format") != "jsonl"
        or environment.get("schema") != "arci-provenance/1"
        or environment.get("template_sha256")
        != dict(baseline=hash_bytes(baseline.encode()), candidate=hash_bytes(candidate.encode()))
    ):
        raise ValueError("wrong provenance")
    rule, digest, raw = _registration(
        opening,
        tasks,
        margin,
        baseline,
        candidate,
        _text(plan, "timeout_seconds"),
        discovery_hash,
        hash_bytes(provenance),
    )
    if (
        _read(manifest, "rule.yaml") != rule
        or _read(manifest, "rule.sha256") != (digest + "\n").encode()
        or _read(manifest, "plan.json") != raw
    ):
        raise ValueError("inconsistent shadow registration")
    rows: list[Row] = []
    history: list[low_rule.Result] = []
    previous = hash_bytes(raw)
    inventory = {
        "rule.yaml",
        "rule.sha256",
        "plan.json",
        "provenance.json",
        "verdict.txt",
        "discovery/baseline.snapshot.jsonl",
        "discovery/baseline.exit",
    }
    for number in range(1, count + 1):
        a, old = _parse(manifest, "baseline", number, frozenset(tasks))
        b, new = _parse(manifest, "candidate", number, frozenset(tasks))
        rows.append(_row(tasks, a, b))
        result, data = _score(opening, rows, margin, digest, previous, old, new)
        directory = f"round-{number:03d}/"
        inventory.update(
            directory + s
            for s in (
                "decision.json",
                "baseline.snapshot.jsonl",
                "candidate.snapshot.jsonl",
                "baseline.exit",
                "candidate.exit",
            )
        )
        if _read(manifest, directory + "decision.json") != data or result.terminal != (
            number == count
        ):
            raise ValueError("decision or stopping time differs from replay")
        previous = hash_bytes(data)
        history.append(result)
    last = history[-1]
    if (
        inventory != manifest.evidence.keys()
        or manifest.stop_reason != last.reason
        or manifest.verdict_line
        != f"VERDICT: {last.verdict.value} (exit {EXIT_CODES[last.verdict]})"
    ):
        raise ValueError("unexpected evidence, verdict or stop reason")
    return opening, tasks, rows, history


def verified_vote(
    manifest: ManifestCheck, opening: Opening, attempts: int, code: int
) -> tuple[bool, bool] | None:
    from arci.change_report import launch_history

    if code == 3 and (
        attempts < 3
        or attempts % 2 == 0
        or f"round-{attempts // 2:03d}/decision.json" not in manifest.evidence
    ):
        # Interrupted work cannot produce a routing observation. Halt the stream.
        return None
    plan = loads_json(_read(manifest, "plan.json").decode())
    if not isinstance(plan, dict):
        raise ValueError("invalid shadow plan")
    paths, failure = launch_history(manifest, plan, attempts // 2)
    if failure or len(paths) != attempts:
        raise ValueError("invalid paid history")
    last = _check(manifest, plan, attempts // 2, opening)[-1][-1]
    if EXIT_CODES[last.verdict] != code:
        raise ValueError("unexpected settled verdict")
    return last.quiet, last.stable


def report(
    manifest: ManifestCheck,
    plan: dict[str, object],
    lines: list[str],
    paths: list[str],
    count: int,
    failure: LaunchFailure | None,
    coverage: str,
    provenance: dict[str, str],
    redact: bool,
) -> tuple[Report, tuple[TaskCounts, ...]]:
    from arci.change import ASSUMPTIONS, CANCELLATION_LINE
    from arci.change_report import Round, ShadowReport, replay_spend

    if failure is not None:
        raise ValueError("an interrupted shadow has no completed decision")
    opening, tasks, rows, history = _check(manifest, plan, count)
    spend = replay_spend(lines, plan, count, paths, manifest, None)
    if (
        spend is None
        or spend.reasons
        or CANCELLATION_LINE in lines
        or [s for s in lines if s.startswith("VERDICT:")] != [manifest.verdict_line]
    ):
        raise ValueError("inconsistent shadow verdict or spend")
    counts = tuple(
        (f"task-{i:03d}" if redact else task, column.count((1, 0)), column.count((0, 1)))
        for i, (task, column) in enumerate(zip(tasks, zip(*rows, strict=True), strict=True), 1)
    )
    last = history[-1]
    rounds: list[Round] = []
    losses = gains = old = new = 0
    for i, (result, row) in enumerate(zip(history, rows, strict=True), 1):
        a, b = _counts(row)
        old += a
        new += b
        losses += row.count((1, 0))
        gains += row.count((0, 1))
        rounds.append(
            Round(i, i * len(tasks), losses, gains, "", "", "none", result.verdict.value, {}, {})
        )
    return ShadowReport(
        rule="low-disagreement",
        policy_sha256=opening.enrollment.policy_sha256,
        deadline=opening.deadline,
        schema="arci-change-report/1",
        verdict=last.verdict.value,
        exit_code=EXIT_CODES[last.verdict],
        explanation="Low-disagreement shadow. No deployment authorization.",
        margin=_text(plan, "margin"),
        baseline_passes=old,
        candidate_passes=new,
        pairs=count * len(tasks),
        rounds=count,
        cap=20,
        stop_reason=last.reason,
        budget=spend,
        cost_fields=manifest.cost_fields,
        threshold="40",
        block_threshold="40",
        cluster="none",
        floor=None,
        critical_margin=None,
        critical_losses={},
        flags=[
            "Reconcile opening history and campaign identity with the independent ledger archive."
        ],
        history=rounds,
        losses={t: loss for t, loss, _ in counts if loss >= 2},
        assumptions=ASSUMPTIONS
        + ("\nAt 200 tasks the PASS limit is 1/72 and BLOCK is 1/50." if len(tasks) == 200 else ""),
        coverage=coverage,
        provenance=provenance,
        replay="Verify the manifest and every paid prefix with arci change-report.",
    ), counts
