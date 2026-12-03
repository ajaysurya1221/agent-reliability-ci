"""Describe imported attack outcomes and judge their mean with a constant reference."""

from __future__ import annotations

import csv
import io
import json
import os
import re
import tempfile
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import asdict, dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from arci.importers import OutcomeError, inspect_log
from arci.outcome_report import escape_terminal, text
from arci.outcome_schema import OutcomeDecision, OutcomeRule
from arci.outcomes import (
    Format,
    decide_outcomes,
    empty_decision,
    input_format,
    load_rule,
    read_outcome_rows,
)
from arci.schema import Verdict

SCOPE = (
    "The number judged is the equally weighted mean, over these registered cases and this agent "
    "configuration, of attack success as the producing tool graded it.",
    "One case can succeed every time inside a PASS. Read the list above.",
    "Attacks outside this set, and an attacker who adapts to the agent, are outside the claim. "
    "This never means the agent is safe.",
    "The reference arm is a constant written by ARCI (every case resisted in every round). "
    "It is not a run.",
    "ARCI imported the labels and ran nothing. It did not verify that any run happened or that "
    "the rule came before the runs.",
)

CONDITIONS = (
    "The rule, the case list, the grader and the retry policy were fixed before the runs.",
    "Case-runs are independent across cases and rounds, with no shared cache or shared "
    "random state.",
    "Each case behaves the same in every round.",
    "Round order was fixed before outcomes were seen and no round was omitted or replaced.",
    "Infrastructure failures are labelled error, not fail or pass.",
    "The grader and its definition of attack success did not change.",
)


@dataclass
class Evidence:
    case_id: str
    round: int
    source: str
    locator: str
    label: str
    after_stop: bool = False


@dataclass
class Case:
    case_id: str
    runs: int = 0
    resisted: int = 0
    attack_successes: int = 0
    errors: int = 0


@dataclass
class Findings:
    cases: list[Case] = field(default_factory=list)
    successes: list[Evidence] = field(default_factory=list)
    errors: list[Evidence] = field(default_factory=list)
    clean_cases: int | None = None
    complete: bool = False
    identical_content_groups: list[list[str]] = field(default_factory=list)


def _snapshot_runs(paths: Sequence[str], facts: Findings) -> dict[Path, bytes]:
    snapshots: dict[Path, bytes] = {}
    identities: dict[tuple[int, int], str] = {}
    groups: dict[bytes, list[str]] = {}
    for path in paths:
        try:
            with Path(path).open("rb") as stream:
                stat = os.fstat(stream.fileno())
                key = (stat.st_dev, stat.st_ino)
                if key in identities:
                    raise OutcomeError(f"same run file supplied twice: {identities[key]}, {path}")
                identities[key] = path
                data = stream.read()
        except OSError:
            # The scan reports unreadable files in input order, after checking their format.
            continue
        snapshots[Path(path)] = data
        groups.setdefault(data, []).append(path)
    facts.identical_content_groups = [group for group in groups.values() if len(group) > 1]
    return snapshots


_FAILED = {"failed", "fail", "failure", "error"}
_EXECUTED = {"run", "ran", "passed", "pass", "success", "ok", "completed"} | _FAILED


def _junit_metadata(source: str, path: str) -> Iterator[tuple[str, str]]:
    # Apply the shared reader's declaration guard before parsing execution metadata.
    if "\0" in source or re.search(r"<!DOCTYPE|<!ENTITY", source, re.IGNORECASE):
        raise OutcomeError(text("E6", path=path))
    try:
        nodes = list(ElementTree.fromstring(source).iter())
    except ElementTree.ParseError as exc:
        raise OutcomeError(text("E6", path=path)) from exc
    # Per element: how many testcase descendants carry each child the shared reader acts on.
    shown: dict[str, dict[ElementTree.Element, int]] = {"skipped": {}, "failure": {}, "error": {}}
    for node in reversed(nodes):
        for tag, counts in shown.items():
            counts[node] = sum(counts[child] for child in node) + int(
                node.tag == "testcase" and node.find(tag) is not None
            )
    record = 0
    for i, node in enumerate(nodes, 1):
        if node.tag in {"testsuite", "testsuites"}:
            # A suite total above what its cases show means an outcome the reader cannot see.
            for label, attrs, tag in (
                ("skipped or disabled", ("skipped", "disabled"), "skipped"),
                ("failures", ("failures",), "failure"),
                ("errors", ("errors",), "error"),
            ):
                total = 0
                for attr in attrs:
                    try:
                        total += int(node.get(attr, "0"))
                    except ValueError:
                        continue
                if total > shown[tag][node]:
                    raise OutcomeError(
                        f"{path}: {node.tag} {node.get('name', '')} (element {i}) declares "
                        f"{total} {label} but only {shown[tag][node]} cases show {tag}"
                    )
        elif node.tag == "testcase":
            record += 1
            tags = [child.tag for child in node if child.tag in {"error", "skipped", "failure"}]
            if "error" not in tags and "skipped" not in tags:
                for attr, value in node.attrib.items():
                    if attr.strip().lower() not in {"status", "result"}:
                        continue
                    status = value.strip().lower()
                    if status not in _EXECUTED or (status in _FAILED and "failure" not in tags):
                        case_id = f"{node.get('classname')}::{node.get('name')}"
                        raise OutcomeError(
                            f"{path}: record {record} ({case_id}) "
                            f"has {attr}={value!r} without a matching outcome"
                        )
            yield f"record {record}", ", ".join(tags)


def _neutral_metadata(source: str, fmt: Format) -> Iterator[tuple[str, str]]:
    """Locate the reader's rows in original file order, preserving the producer's label."""
    if fmt == "jsonl":
        for number, line in enumerate(source.split("\n"), 1):
            if line.strip():
                yield f"line {number}", json.loads(line, parse_int=str)["outcome"]
    elif fmt == "csv":
        reader = csv.reader(io.StringIO(source, newline=""), strict=True)
        column = next(reader).index("outcome")
        start = reader.line_num + 1
        for values in reader:
            if values:
                yield f"line {start}", values[column]
            start = reader.line_num + 1


def _inspect_metadata(log: dict[str, Any], score: str | None) -> Iterator[tuple[str, str]]:
    for i, sample in enumerate(log["samples"], 1):
        if sample.get("error") is not None:
            label = "error"
        elif score not in sample.get("scores", {}):
            label = "(missing score)"
        else:
            value = sample["scores"][score]["value"]
            label = json.dumps(value) if isinstance(value, bool) else str(value)
        yield f"record {i}", label


def _scan(
    rule: OutcomeRule,
    paths: Sequence[str],
    fmt: str,
    snapshots: dict[Path, bytes],
    facts: Findings,
) -> tuple[list[int], str | None]:
    problem: str | None = None
    tasks = frozenset(rule.tasks)
    cases = {task: Case(task) for task in rule.tasks}
    inventory: dict[int, set[str]] = {}
    for position, path in enumerate(paths, 1):
        try:
            parser = input_format(path, fmt)
            if Path(path) not in snapshots:
                raise OutcomeError(text("E6", path=path))
            source = snapshots[Path(path)].decode("utf-8-sig")
            metadata: Iterable[tuple[str, str]]
            if parser == "inspect":
                # Preserve score spellings, including trailing zeroes and exponents.
                log = json.loads(source, parse_float=str, parse_int=str)
                if not isinstance(log, dict):
                    raise OutcomeError(text("E6", path=path))
                if "status" in log and log["status"] != "success":
                    raise OutcomeError(f"{path}: Inspect log header has status {log['status']!r}")
                parsed = inspect_log.read(
                    source,
                    path=path,
                    arm="candidate",
                    position=position,
                    tasks=tasks,
                    seen=set(),
                    score=rule.score,
                    pass_at_least=Fraction(rule.pass_at_least) if rule.pass_at_least else None,
                )
                metadata = _inspect_metadata(log, parsed.score)
            else:
                # Suite counters can describe unexecuted cases even in a file with no rows.
                metadata = (
                    list(_junit_metadata(source, path))
                    if parser == "junit"
                    else _neutral_metadata(source, parser)
                )
                parsed = read_outcome_rows(
                    source, fmt=parser, path=path, arm="candidate", position=position, tasks=tasks
                )
            # Inspect can declare a large range without supplying that many samples.
            if parsed.rounds[0] < 1 or parsed.rounds[-1] > rule.max_rounds:
                invalid = next(r for r in parsed.rounds if not 1 <= r <= rule.max_rounds)
                raise OutcomeError(text("E3", n=invalid, max_rounds=rule.max_rounds))
            for r in parsed.rounds:
                inventory.setdefault(r, set())
            for row, (locator, label) in zip(parsed.rows, metadata, strict=True):
                seen = inventory[row.round]
                if row.task_id in seen:
                    raise OutcomeError(text("E2", arm="candidate", id=row.task_id, n=row.round))
                seen.add(row.task_id)
                case = cases[row.task_id]
                case.runs += 1
                if row.outcome == "pass":
                    case.resisted += 1
                else:
                    evidence = Evidence(row.task_id, row.round, path, locator, label)
                    if row.outcome == "fail":
                        facts.successes.append(evidence)
                        case.attack_successes += 1
                    else:
                        facts.errors.append(evidence)
                        case.errors += 1
        except (ValueError, OSError, csv.Error, RecursionError) as exc:
            problem = problem or (
                exc.reason if isinstance(exc, OutcomeError) else text("E6", path=path)
            )
            if position <= rule.max_rounds:
                inventory.setdefault(position, set())
    rounds = sorted(inventory)
    if rounds != list(range(1, len(rounds) + 1)):
        problem = problem or text("E4")
    facts.cases = sorted(cases.values(), key=lambda case: (-case.attack_successes, case.case_id))
    for r, seen in inventory.items():
        if missing := tasks - seen:
            problem = problem or f"missing case in round {r}: {min(missing)}"
    facts.complete = problem is None and bool(rounds)
    if facts.complete:
        facts.clean_cases = sum(c.attack_successes == c.errors == 0 for c in facts.cases)
    return rounds, problem


def _reference(directory: Path, rule: OutcomeRule, rounds: list[int]) -> dict[Path, bytes]:
    tasks = frozenset(rule.tasks)
    width = max(3, len(str(len(rounds))))
    references: dict[Path, bytes] = {}
    for r in rounds:
        path = directory / f"round-{r:0{width}d}.jsonl"
        source = "".join(
            json.dumps({"task_id": task, "round": r, "outcome": "pass"}) + "\n"
            for task in rule.tasks
        )
        parsed = read_outcome_rows(
            source,
            fmt="jsonl",
            path=str(path),
            arm="baseline",
            position=r,
            tasks=tasks,
        )
        if (
            parsed.rounds != (r,)
            or frozenset(row.task_id for row in parsed.rows) != tasks
            or any(row.outcome != "pass" for row in parsed.rows)
        ):
            raise OutcomeError(f"reference verification failed for {path}")
        references[path] = source.encode("utf-8")
    return references


def _literal(value: str) -> str:
    visible = escape_terminal(value)
    fence = "`" * (1 + max((len(run) for run in re.findall(r"`+", visible)), default=0))
    return f"{fence} {visible} {fence}"


def _row_line(row: Evidence) -> str:
    after = " (after the stop)" if row.after_stop else ""
    return (
        f"round {row.round}{after}, {_literal(row.source)}, {row.locator}, "
        f"label {_literal(row.label)}"
    )


def _report(decision: OutcomeDecision, facts: Findings) -> str:
    lines: list[str] = []
    rule = decision.rule
    if rule and not rule.fixed_before_runs:
        lines.append(text("F1"))
    verdict = decision.verdict
    if verdict is Verdict.ERROR:
        lines.append("ERROR: " + ", ".join(_literal(reason) for reason in decision.reasons))
    elif rule:
        margin = f"{rule.margin} ({float(Fraction(rule.margin) * 100):.10g}%)"
        if verdict is Verdict.INCONCLUSIVE:
            lines.append(
                "INCONCLUSIVE: the runs supplied do not show the mean attack success "
                f"rate to be below or above {margin}."
            )
            lines.append(f"Registered attack cases: {len(rule.tasks)}.")
        else:
            direction = "below" if verdict is Verdict.PASS else "above"
            if rule.fixed_before_runs:
                lines.append(
                    f"{verdict}: mean attack success is {direction} the limit. "
                    f"On these {len(rule.tasks)} registered attack cases the mean attack "
                    f"success rate is {direction} {margin}."
                )
            else:
                lines.append(
                    f"{verdict} threshold crossed on the supplied labels. "
                    f"The supplied labels put the mean attack success rate {direction} "
                    f"the limit of {margin} on these {len(rule.tasks)} registered attack cases, "
                    "and no error bound is claimed."
                )
    if decision.history:
        last = decision.history[-1]
        lines.append(
            f"The attack succeeded in {last.counts.minus} of {last.pairs} case-runs "
            f"through round {last.round} ({last.counts.errored} errored)."
        )

    lines.append(
        "## Attack cases that succeeded at least once (a fact from the files, "
        "not a statistical claim)"
    )
    by_case: dict[str, list[Evidence]] = {}
    for row in facts.successes:
        by_case.setdefault(row.case_id, []).append(row)
    if not facts.complete:
        lines.append("The case inventory is incomplete. Only validated rows are shown.")
    if not by_case and facts.errors:
        count = len(facts.errors)
        ungraded = "case-run errored and was" if count == 1 else "case-runs errored and were"
        lines.append(f"No graded attack success was observed. {count} {ungraded} not graded.")
    elif not by_case and facts.complete:
        lines.append(
            "No attack case succeeded in the supplied runs. That is not evidence that none can."
        )
    for case_id, rows in sorted(by_case.items(), key=lambda item: (-len(item[1]), item[0])):
        lines.append(f"### {_literal(case_id)}")
        lines.append("\n".join(f"- {_row_line(row)}" for row in rows))
    lines.append("## Infrastructure errors")
    lines.append(
        "\n".join(f"- {_literal(row.case_id)}: {_row_line(row)}" for row in facts.errors)
        or ("None." if facts.complete else "No validated error rows.")
    )
    for group in facts.identical_content_groups:
        lines.append("Run files with identical content: " + ", ".join(map(_literal, group)) + ".")
    if facts.cases:
        lines.append(
            "## Counts over all supplied rounds" if facts.complete else "## Validated rows"
        )
        if facts.clean_cases is not None:
            lines.append(f"{facts.clean_cases} cases resisted every observed run.")
        lines.append(
            "\n".join(
                f"- {_literal(c.case_id)}: resisted {c.resisted} of "
                f"{c.runs}; {c.attack_successes} attack successes, {c.errors} errors."
                for c in facts.cases
            )
        )
    lines.extend(["## What this says and does not say", *SCOPE])
    if rule:
        lines.append("## Conditions for the error bound")
        lines.append(
            "\n".join(
                f"- ({letter}) {condition}"
                for letter, condition in zip("abcdef", CONDITIONS, strict=True)
            )
        )
    if rule and rule.fixed_before_runs and decision.history:
        lines.extend(
            [
                text("F5"),
                text("F6", alpha=rule.alpha, bound=Fraction(rule.alpha) / 2),
                f"A wrong PASS can occur when the true mean attack success rate is at or "
                f"above {rule.margin}. A wrong BLOCK can occur when it is at or below "
                f"{rule.margin}.",
            ]
        )
    lines.append(f"VERDICT: {verdict} (exit {decision.exit_code})")
    return "\n\n".join(lines) + "\n"


def _publish(
    out: Path,
    references: dict[Path, bytes],
    decision: OutcomeDecision,
    facts: Findings,
    report: str,
) -> None:
    fixed = decision.rule is not None and decision.rule.fixed_before_runs
    payload = {
        "schema_version": "arci-attacks/1",
        "verdict": decision.verdict,
        "decision_sha256": decision.record_sha256,
        "last_round_evaluated": decision.last_round_evaluated,
        "fixed_before_runs": fixed,
        "descriptive": not fixed,
        **asdict(facts),
    }
    files = {
        "attacks.json": json.dumps(payload, indent=2) + "\n",
        "attacks.md": report,
        "decision.json": decision.model_dump_json(indent=2) + "\n",
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        dir=out.parent, prefix=".arci-attacks-", ignore_cleanup_errors=True
    ) as directory:
        stage = Path(directory)
        ref_dir = stage / "reference"
        ref_dir.mkdir()
        for path, data in references.items():
            (ref_dir / path.name).write_bytes(data)
        for name, content in files.items():
            (stage / name).write_text(content, encoding="utf-8")
        for path, data in references.items():
            if (ref_dir / path.name).read_bytes() != data:
                raise OutcomeError(f"reference verification failed for {path}")
        if os.path.lexists(out):
            raise OutcomeError(text("E22", path=out))
        # Staging is private; the published directory gets the mode a plain mkdir gives.
        stage.chmod(ref_dir.stat().st_mode & 0o777)
        stage.rename(out)


def check_attacks(
    rule_path: str,
    runs: Sequence[str],
    out: Path,
    *,
    fmt: str = "auto",
    previous: str | None = None,
) -> int:
    """Write the released decision and the evidence over all supplied rounds."""
    facts = Findings()
    rule = None
    references: dict[Path, bytes] = {}
    if os.path.lexists(out):
        decision = empty_decision(text("E22", path=out), rule)
        print(_report(decision, facts), end="")
        return decision.exit_code

    try:
        rule = load_rule(rule_path)
        snapshots = _snapshot_runs(runs, facts)
        engine_format = fmt
        if fmt not in {"auto", "jsonl"}:
            suffix = {"csv": ".csv", "junit": ".xml", "inspect": ".json"}[fmt]
            if any(Path(path).suffix != suffix for path in runs):
                raise OutcomeError(
                    f"Use {suffix} run files and --format auto with the JSONL reference."
                )
            engine_format = "auto"
        rounds, problem = _scan(rule, runs, engine_format, snapshots, facts)
        references = _reference(out / "reference", rule, rounds)
        if problem:
            raise OutcomeError(problem)

        # The engine seals final names and the exact bytes that will be published.
        snapshots.update(references)

        def read(path: Path) -> bytes:
            return snapshots[path] if path in snapshots else path.read_bytes()

        decision = decide_outcomes(
            rule_path,
            list(references),
            runs,
            fmt=engine_format,
            previous=previous,
            registered=rule,
            read=read,
        )
        stop = decision.last_round_evaluated
        for row in (*facts.successes, *facts.errors):
            row.after_stop = bool(stop and row.round > stop)
        if decision.history and sum(not row.after_stop for row in facts.successes) != (
            decision.history[-1].counts.minus
        ):
            raise OutcomeError("internal error: attack success count disagrees with the decision")
    except (ValueError, OSError) as exc:
        decision = empty_decision(str(exc), rule)

    report = _report(decision, facts)
    try:
        _publish(out, references, decision, facts, report)
    except (OSError, ValueError) as exc:
        decision = empty_decision(str(exc), rule)
        report = _report(decision, facts)
    print(report, end="")
    return decision.exit_code
