"""Read one arm of a Claude Code plugin eval JSON export (ADR 0022, crashed runs ADR 0043)."""

from __future__ import annotations

import json
import math
import os
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import Any, cast

from arci.hashing import hash_bytes
from arci.importers import OutcomeValue
from arci.importers.promptfoo import PromptfooRow as ExportRow
from arci.timestamps import parsed_timestamp

READER = "claude-plugin-eval/1"
TESTED_VERSIONS = ("2.1.322", "2.1.358")
PROBLEM_CODES = ("identity_unverified", "archive_not_probed")
UNKNOWN_PROBLEM = "plugin reported a problem ARCI does not recognise"
# Real exports nest 9 levels. Python's own limit differs by version (3.14 parses 30000 nested
# arrays), so the reader bounds depth itself and the refusal is the same everywhere.
MAX_DEPTH = 64


class PluginEvalError(ValueError):
    """A fixed reason for refusing an export."""


@dataclass(frozen=True)
class PluginEvalResult:
    rows: tuple[ExportRow, ...]
    tool_version: str
    started_at: Fraction
    run_times: tuple[Fraction, ...]
    trace_paths: tuple[str, ...]
    plugin: tuple[str, str | None]
    problem: str | None
    case_digests: dict[str, str]
    has_baseline_grader: bool
    arm: str
    has_without: bool
    paired: bool
    ablation: str | None
    model: str | None
    judge_model: str | None
    threshold: int | Decimal
    partial: bool = False
    left_out: dict[str, tuple[str, ...] | None] = field(default_factory=dict[str, Any])

    @property
    def problem_notice(self) -> str | None:
        if self.problem is None:
            return None
        if self.problem in PROBLEM_CODES:
            return f"Notice: plugin problem: {self.problem}"
        return f"Notice: {UNKNOWN_PROBLEM}"


def _object(value: object, key: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise PluginEvalError(f"{key} must be an object")
    return value


def _array(value: object, key: str) -> list[Any]:
    if not isinstance(value, list):
        raise PluginEvalError(f"{key} must be a list")
    return value


def _string(value: object, key: str, *, nonempty: bool = False) -> str:
    if not isinstance(value, str) or (nonempty and not value):
        requirement = "a non-empty string" if nonempty else "a string"
        raise PluginEvalError(f"{key} must be {requirement}")
    return value


def _optional_string(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _boolean(obj: dict[str, Any], key: str) -> bool:
    value = obj.get(key)
    if type(value) is not bool:
        raise PluginEvalError(f"{key} must be a boolean")
    return value


def _number(value: object, key: str) -> int | Decimal:
    if not isinstance(value, int | Decimal) or isinstance(value, bool):
        raise PluginEvalError(f"{key} must be a number")
    return value


def _definitions(case: dict[str, Any]) -> dict[str, dict[str, Any]]:
    definitions: dict[str, dict[str, Any]] = {}
    for entry in _array(case.get("graders"), "case.graders"):
        grade = _object(entry, "grader definition")
        name = _string(grade.get("name"), "grader name")
        if name in definitions:
            raise PluginEvalError("duplicate grader definition name")
        _string(grade.get("type"), "grader type", nonempty=True)
        _number(grade.get("weight"), "grader weight")
        _object(grade.get("config"), "grader config")
        if "graderMarkdown" in grade:
            _string(grade["graderMarkdown"], "graderMarkdown")
        definitions[name] = {
            k: grade[k]
            for k in ("name", "type", "weight", "config", "graderMarkdown", "arm")
            if k in grade
        }
    return definitions


def _set_apart(definition: dict[str, Any]) -> bool | None:
    """Whether Claude Code leaves this check out of the score when it also runs without the plugin.

    Without the plugin it says nothing about the answer. ``None``: the definition does not say.
    """
    config = definition["config"]
    arm = definition.get("arm", config.get("arm"))
    if arm in ("with-only", "both"):
        return arm == "with-only"
    if definition["type"] == "tool_used":
        return config.get("tool") == "Skill"
    # Checks of the calls to mocked servers are left out if the plugin itself brings these servers.
    reads = {"regex": "target", "llm": "focus"}.get(definition["type"])
    return None if reads is not None and config.get(reads) == "mock_calls" else False


def _apart(definitions: dict[str, dict[str, Any]], ablation: object) -> dict[str, bool | None]:
    """Which checks of one case do not count (record 0056)."""
    if ablation != "with-without":
        return dict.fromkeys(definitions, False)
    apart = {name: _set_apart(definition) for name, definition in definitions.items()}
    if False in apart.values():
        return apart
    # With no other check in the case nothing would be left to score, so Claude Code scores them.
    return dict.fromkeys(apart, None if None in apart.values() else False)


def _settled(apart: dict[str, bool | None], runs: list[Any]) -> dict[str, bool | None]:
    """Fill in what the definitions leave open, from all runs of the case in both arms.

    Claude Code decides it once for a case, so two finished runs never disagree. ``None`` stays if
    no run of the case finished.
    """
    unsure = [name for name, left in apart.items() if left is None]
    if not unsure:
        return apart
    found: dict[str, bool] = {}
    for entry in runs:
        run = _object(entry, "run")
        if _crashed(run):
            continue
        counts: dict[str, bool] = {}
        for result in _array(run.get("graders"), "run.graders"):
            grader = _object(result, "grader result")
            counts[_string(grader.get("name"), "grader name")] = _boolean(grader, "scored")
        for name in unsure:
            left = not counts.get(name, False)
            if found.setdefault(name, left) != left:
                raise PluginEvalError("a check counts in one run of a case and not in another")
    return {**apart, **found}


def _scored_graders(
    run: dict[str, Any],
    definitions: dict[str, dict[str, Any]],
    apart: dict[str, bool | None],
    without_plugin: bool,
) -> list[dict[str, Any]]:
    seen: set[str] = set()
    scored: list[dict[str, Any]] = []
    for entry in _array(run.get("graders"), "run.graders"):
        grader = _object(entry, "grader result")
        name = _string(grader.get("name"), "grader name")
        if name in seen or name not in definitions:
            raise PluginEvalError("unknown or duplicate grader result name")
        seen.add(name)
        if _number(grader.get("weight"), "grader weight") != definitions[name]["weight"]:
            raise PluginEvalError("grader weight differs from definition")
        _boolean(grader, "passed")
        if "explanation" in grader:
            _string(grader["explanation"], "grader explanation")
        if "judgeVotes" in grader:
            votes = _array(grader["judgeVotes"], "judgeVotes")
            if any(type(v) is not bool for v in votes):
                raise PluginEvalError("judgeVotes must contain only booleans")
        counts = _boolean(grader, "scored")
        if "withOnly" in grader and _boolean(grader, "withOnly") == counts:
            raise PluginEvalError("withOnly contradicts grader eligibility")
        if counts is apart[name]:
            raise PluginEvalError("scored contradicts grader eligibility for this arm")
        if counts:
            scored.append(grader)
    # Without the plugin Claude Code does not even run a check that it leaves out of the score.
    if any(not without_plugin or apart[name] is False for name in definitions.keys() - seen):
        raise PluginEvalError("missing grader result")
    return scored


def _crashed(run: dict[str, Any]) -> bool:
    """Whether the run says that it did not finish: an error text, or a mock that stopped it."""
    if "error" not in run or (run["error"] is not None and not isinstance(run["error"], str)):
        raise PluginEvalError("error must be a string or null")
    if "aborted" in run:
        aborted = _object(run["aborted"], "aborted")
        for key in ("server", "tool", "reason"):
            _string(aborted.get(key), f"aborted.{key}")
    return run["error"] is not None or "aborted" in run


def _outcome(
    run: dict[str, Any],
    definitions: dict[str, dict[str, Any]],
    apart: dict[str, bool | None],
    without_plugin: bool,
) -> OutcomeValue:
    crashed = _crashed(run)
    skipped = _boolean(run, "skippedPaidGraders")
    passed = _boolean(run, "passed")
    scored = _scored_graders(run, definitions, apart, without_plugin)
    if crashed or skipped or not scored:
        return "error"
    if any(g.get("explanation", "").startswith("grader threw:") for g in scored):
        return "error"
    disagreement = False
    for g in scored:
        if definitions[g["name"]]["type"] in ("llm", "baseline"):
            votes = g.get("judgeVotes", [])
            idle = g.get("explanation", "").startswith("no mock stand-ins were active")
            if idle and "judgeVotes" not in g and not g["passed"]:
                continue  # Nothing to judge, so Claude Code asks no judge and writes a fail.
            if len(votes) != 3:
                raise PluginEvalError("scored judge requires three judgeVotes")
            if g["passed"] != (sum(votes) >= 2):
                disagreement = True
    if disagreement:
        return "error"
    if passed != all(g["passed"] for g in scored):
        raise PluginEvalError("run passed contradicts scored graders")
    return "pass" if passed else "fail"


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise PluginEvalError("duplicate JSON key")
    return obj


def _finite(token: str) -> Decimal:
    # Preserve 0020's overflow refusal while retaining the exact decimal value.
    if not math.isfinite(float(token)):
        raise PluginEvalError("non-finite JSON number")
    return Decimal(token)


def _canonical(value: object) -> str:
    # Decimal must be emitted as a JSON number. Quoting it would collide with strings.
    if isinstance(value, Decimal):
        if value.is_zero():
            return "0"
        # Use ordinary JSON notation down to 1e-6. Explicit E formatting keeps
        # tiny values compact and independent of the ambient decimal context.
        spelling = format(value, "E" if value.adjusted() < -6 else "f")
        coefficient, separator, exponent = spelling.partition("E")
        if "." in coefficient:
            coefficient = coefficient.rstrip("0").rstrip(".")
        return coefficient + separator + exponent
    if isinstance(value, list):
        return "[" + ",".join(_canonical(item) for item in value) + "]"
    if isinstance(value, dict):
        return (
            "{" + ",".join(_canonical(k) + ":" + _canonical(value[k]) for k in sorted(value)) + "}"
        )
    return json.dumps(value, ensure_ascii=False)


def _instant(value: object, field: str) -> Fraction:
    stamp = _string(value, field, nonempty=True)
    try:
        return parsed_timestamp(stamp)
    except ValueError as exc:
        raise PluginEvalError(
            f"{field} must be an unambiguous ISO timestamp with UTC offset"
        ) from exc


def _trace_identities(value: object) -> set[str]:
    path = _string(value, "run.tracePath", nonempty=True)
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", path) or "/" not in path:
        return {path}

    # Since Python 3.13 os.path.isabs refuses "/..." on Windows, where a macOS export may be read.
    if not (path.startswith("/") or os.path.isabs(path)):
        raise PluginEvalError("path-like run.tracePath must be absolute")

    def normalized(raw: str) -> str:
        clean = os.path.normpath(raw).casefold()
        if clean.startswith(("/private/tmp/", "/private/var/")):
            return clean.removeprefix("/private")
        return clean

    return {normalized(path), normalized(os.path.realpath(path))}


def read(
    source: bytes | str,
    *,
    arm: str | None = None,
    crashed_runs: bool = False,
    incomplete: bool = False,
) -> PluginEvalResult:
    """Read one arm. ``crashed_runs`` accepts the bare record that a crashed run leaves behind.

    Claude Code writes such a run without grader results and with an empty trace path. Saved
    results can keep it as an ``error`` row. A fresh comparison needs complete launches, so
    ``arci check-change`` leaves the switch off and refuses the file, as record 0022 says.
    ``incomplete`` also accepts a partial export and cases with fewer runs than others. It numbers
    every run and is for ``arci compare``, which counts what is missing.
    """
    try:
        text = source.decode("utf-8") if isinstance(source, bytes) else source
        doc = json.loads(
            text, object_pairs_hook=_unique, parse_float=_finite, parse_constant=_finite
        )
        _bounded_depth(doc)
        # Includes unknown fields, keys, and strings in the unselected arm.
        json.dumps(doc, ensure_ascii=False, default=str).encode("utf-8")
        return _read_export(_object(doc, "input"), arm, crashed_runs, incomplete)
    except PluginEvalError:
        raise
    except UnicodeEncodeError as exc:
        raise PluginEvalError("lone surrogate in JSON string") from exc
    except RecursionError as exc:
        raise PluginEvalError("JSON nesting is too deep") from exc
    except (ValueError, InvalidOperation) as exc:
        raise PluginEvalError("input is not valid UTF-8 JSON") from exc


def _bounded_depth(doc: object) -> None:
    pending: list[tuple[object, int]] = [(doc, 1)]
    while pending:
        value, depth = pending.pop()
        if isinstance(value, dict):
            children: list[object] = list(cast("dict[str, object]", value).values())
        elif isinstance(value, list):
            children = list(cast("list[object]", value))
        else:
            continue
        if depth > MAX_DEPTH:
            raise PluginEvalError("JSON nesting is too deep")
        pending.extend((child, depth + 1) for child in children)


def _read_export(
    doc: dict[str, Any], arm: str | None, crashed_runs: bool, incomplete: bool
) -> PluginEvalResult:
    if type(doc.get("schemaVersion")) is not int or doc["schemaVersion"] != 1:
        raise PluginEvalError("schemaVersion must be the integer 1")
    partial = _boolean(doc, "partial")
    if partial and not incomplete:
        raise PluginEvalError("partial must be false")
    version = _string(doc.get("claudeVersion"), "claudeVersion", nonempty=True)
    started = _instant(doc.get("startedAt"), "startedAt")
    suite = _object(doc.get("suite"), "suite")
    threshold = _number(suite.get("threshold"), "suite.threshold")
    plugins = _array(suite.get("plugins"), "suite.plugins")
    if len(plugins) != 1:
        raise PluginEvalError("suite.plugins must contain exactly one plugin")
    plugin = _object(plugins[0], "plugin")
    name = _string(plugin.get("name"), "plugin name", nonempty=True)
    problem = plugin.get("problem")
    if problem in ("manifest_invalid", "disabled_by_default", "will_not_load"):
        raise PluginEvalError(f"plugin did not load: {problem}")
    if problem is not None and problem not in PROBLEM_CODES:
        problem = UNKNOWN_PROBLEM
    cases = _array(doc.get("cases"), "cases")
    if not cases:
        raise PluginEvalError("cases must not be empty")
    aggregates = _object(doc.get("aggregates", {}), "aggregates")
    if "casesTotal" in aggregates and (
        type(aggregates["casesTotal"]) is not int or aggregates["casesTotal"] != len(cases)
    ):
        raise PluginEvalError("aggregates.casesTotal differs from case count")
    if arm not in (None, "with", "without"):
        raise PluginEvalError("--arm must be with or without")
    selected = arm or "with"
    count = None
    rows: list[ExportRow] = []
    times: list[Fraction] = []
    paths: set[str] = set()
    repeated_path = False
    paired = True
    digests: dict[str, str] = {}
    left_out: dict[str, tuple[str, ...] | None] = {}
    baseline_grader = has_without = False
    for value in cases:
        case = _object(value, "case")
        task = _string(case.get("name"), "case name", nonempty=True)
        if task in digests:
            raise PluginEvalError("duplicate case name")
        definitions = _definitions(case)
        definition: dict[str, Any] = {"name": task}
        for key in ("promptMarkdown", "timeoutSeconds", "maxTurns"):
            if key not in case:
                raise PluginEvalError(f"missing case definition field {key}")
            definition[key] = case[key]
        digests[task] = hash_bytes(
            _canonical({**definition, "graders": list(definitions.values())}).encode()
        )
        baseline_grader |= any(d["type"] == "baseline" for d in definitions.values())
        arms = _object(case.get("arms"), "arms")
        with_runs = _array(arms.get("with", []), "with arm")
        without_runs = _array(arms.get("without", []), "without arm")
        apart = _settled(_apart(definitions, suite.get("ablation")), [*with_runs, *without_runs])
        left_out[task] = (
            None
            if None in apart.values()
            else tuple(sorted(name for name, left in apart.items() if left))
        )
        if not with_runs and not incomplete:
            raise PluginEvalError("with arm missing or empty for suite.ablation")
        expected_ablation = "with-without" if without_runs else "none"
        if suite.get("ablation") != expected_ablation and not incomplete:
            raise PluginEvalError(
                f"suite.ablation disagrees with arms: expected --ablation {expected_ablation}"
            )
        has_without |= bool(without_runs)
        if arm is None and has_without:
            raise PluginEvalError("select --arm with or without for a with-without export")
        runs = _array(arms.get(selected, [] if incomplete else None), f"{selected} arm")
        if not runs and not incomplete:
            raise PluginEvalError("selected arm is empty")
        if count is not None and len(runs) != count and not incomplete:
            raise PluginEvalError("unequal run counts")
        count = len(runs)
        other = "without" if selected == "with" else "with"
        paired &= len(_array(arms.get(other, []), f"{other} arm")) == count
        for i, entry in enumerate(runs, 1):
            run = _object(entry, "run")
            outcome: OutcomeValue = (
                "error"
                if crashed_runs and _crashed(run)
                else _outcome(run, definitions, apart, selected == "without")
            )
            rows.append(ExportRow(task, outcome, i if count > 1 or incomplete else None))
        for side in ("with", "without"):
            for entry in _array(arms.get(side, []), f"{side} arm"):
                run = _object(entry, "run")
                if crashed_runs and _crashed(run):
                    # Nothing ran, so equal start times and an empty trace path say nothing.
                    continue
                times.append(_instant(run.get("startedAt"), "run.startedAt"))
                identities = _trace_identities(run.get("tracePath"))
                repeated_path |= not paths.isdisjoint(identities)
                paths.update(identities)

    # Runs of one export can start in the same millisecond, for example with `-j` (record 0057).
    if repeated_path:
        raise PluginEvalError("repeated claude plugin eval tracePath within export")

    return PluginEvalResult(
        rows=tuple(rows),
        tool_version=version,
        started_at=started,
        run_times=tuple(times),
        trace_paths=tuple(sorted(paths)),
        plugin=(name, _optional_string(plugin.get("version"))),
        problem=problem,
        case_digests=digests,
        has_baseline_grader=baseline_grader,
        arm=selected,
        has_without=has_without,
        paired=paired,
        ablation=_optional_string(suite.get("ablation")),
        model=_optional_string(suite.get("modelOverride")),
        judge_model=_optional_string(suite.get("judgeModel")),
        threshold=threshold,
        partial=partial,
        left_out=left_out,
    )


def reported_cost(raw: bytes) -> tuple[Fraction, str] | None:
    """Return the exact reported USD total; judgeCostUsd is never added separately."""

    def amount(value: object) -> Fraction:
        number = _number(value, "costUsd")
        if number < 0:
            raise PluginEvalError("negative launch cost")
        return Fraction(number)

    try:
        doc = _object(
            json.loads(
                raw.decode(), object_pairs_hook=_unique, parse_float=_finite, parse_constant=_finite
            ),
            "export",
        )
        if "costUsd" in doc:
            return amount(doc["costUsd"]), "costUsd"
        total: Fraction | None = None
        for case in _array(doc.get("cases"), "cases"):
            arms = _object(_object(case, "case").get("arms"), "arms")
            for side in ("with", "without"):
                for run in _array(arms.get(side, []), "runs"):
                    total = (total or Fraction(0)) + amount(_object(run, "run").get("costUsd"))
        return (total, "runs[].costUsd") if total is not None else None
    except (ValueError, InvalidOperation, RecursionError, OverflowError):
        return None


def launch_cost(raw: bytes) -> Fraction | None:
    cost = reported_cost(raw)
    return cost[0] if cost is not None else None
