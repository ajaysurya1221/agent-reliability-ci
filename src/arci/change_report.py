"""Verify a completed change campaign and render only its public report fields."""

from __future__ import annotations

import json
import os
import re
import sys
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from tempfile import NamedTemporaryFile

from arci.change import ASSUMPTIONS, CANCELLATION_LINE, FOREIGN_READERS
from arci.change_manifest import ManifestCheck, verify_manifest
from arci.change_provenance import CI_FIELDS
from arci.importers import loads_json
from arci.outcome_report import escape_terminal
from arci.outcome_schema import OutcomeDecision, OutcomeRule
from arci.outcomes import decide_outcomes, load_rule, rule_of, rule_sha256
from arci.schema import Verdict
from arci.suite_schedule import arm_order


def _file(path: Path) -> Path:
    if path.is_symlink() or not path.is_file():
        raise ValueError("missing or nonregular evidence file")
    return path


def _object(path: Path) -> dict[str, object]:
    value = loads_json(_file(path).read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("expected an evidence object")
    return value


def _provenance(root: Path) -> dict[str, str]:
    record = _object(root / "provenance.json")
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
    return result


def _replay(
    root: Path, plan: Mapping[str, object]
) -> tuple[OutcomeRule, OutcomeDecision | None, Path | None]:
    rule_path = _file(root / "rule.yaml")
    rule = load_rule(rule_path)
    digest = rule_sha256(rule)
    if (
        not rule.fixed_before_runs
        or digest != _file(root / "rule.sha256").read_text().strip()
        or plan.get("rule_sha256") != digest
        or plan.get("tasks") != list(rule.tasks)
        or plan.get("margin") != rule.margin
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
    directories = list(root.glob("round-*"))
    if len(directories) > rule.max_rounds:
        raise ValueError("too many rounds")
    predecessor: Path | None = None
    last: OutcomeDecision | None = None
    original_root: Path | None = None
    baseline: list[Path] = []
    candidate: list[Path] = []
    for number in range(1, len(directories) + 1):
        directory = root / f"round-{number:03d}"
        if directory.is_symlink() or not directory.is_dir():
            raise ValueError("missing or nonregular round directory")
        if last is not None and last.verdict != Verdict.INCONCLUSIVE:
            raise ValueError("round after crossing")
        path = _file(directory / "decision.json")
        stored = OutcomeDecision.model_validate(_object(path))
        if not stored.validate_seal():
            raise ValueError("invalid decision seal")
        baseline.append(_file(directory / f"baseline.snapshot.{ext}"))
        candidate.append(_file(directory / f"candidate.snapshot.{ext}"))
        replay = decide_outcomes(rule_path, baseline, candidate, fmt=fmt, previous=predecessor)
        if (
            replay.verdict == Verdict.ERROR
            or replay.last_round_evaluated != number
            or len(stored.inputs) != len(replay.inputs)
        ):
            raise ValueError("invalid replay")
        # A downloaded artifact may have moved. Recorded names are compared as text
        # only. All reads above, including the actual predecessor, are from this root.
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
        predecessor, last = path, replay
    return rule, last, original_root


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
    for n in range(decision.stopped_at_round + 1):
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


def _spend(lines: list[str], plan: Mapping[str, object], rounds: int) -> Spend | None:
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
        or caps != plan.get("budget", {})
        or set(caps) - {"max_launches", "max_minutes", "max_cost_usd"}
    ):
        raise ValueError("inconsistent budget registration")
    launches = data.get("launches")
    if type(launches) is not int or launches != 1 + rounds * 2:
        raise ValueError("inconsistent launch count")
    estimates = data.get("admission_estimates_usd")
    reasons = data.get("reasons")
    if (
        not isinstance(estimates, list)
        or not isinstance(reasons, list)
        or any(s not in ("launches", "minutes", "cost") for s in reasons)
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
    if "max_cost_usd" in caps:
        if (
            summary.cost_usd is None
            or plan.get("format") != "claude-plugin-eval"
            or len(estimates) != rounds + bool(reasons)
        ):
            raise ValueError("incomplete cost accounting")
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
class Round:
    round: int
    pairs: int
    losses: int
    gains: int
    pass_wealth: str
    block_wealth: str
    crossed: str


@dataclass(frozen=True)
class Report:
    schema: str
    verdict: str
    exit_code: int
    explanation: str
    margin: str
    baseline_passes: int
    candidate_passes: int
    pairs: int
    rounds: int
    cap: int
    stop_reason: str
    budget: Spend | None
    cost_fields: dict[str, int]
    threshold: str
    history: list[Round]
    losses: dict[str, int]
    assumptions: str
    coverage: str
    provenance: dict[str, str]
    replay: str


def build_report(campaign: Path, *, redact_task_ids: bool = False) -> Report:
    if campaign.is_symlink():
        raise ValueError("expected campaign directory")
    root = campaign.resolve(strict=True)
    transcript = _file(root / "verdict.txt").read_text(encoding="utf-8")
    lines = transcript.splitlines()
    manifest: ManifestCheck | None = None
    provenance: dict[str, str] = {}
    if (root / "manifest.json").exists() or (root / "manifest.json").is_symlink():
        if not lines:
            raise ValueError("missing manifest digest")
        manifest = verify_manifest(root, lines[-1])
        coverage = (
            "Manifest sizes and digests verified. Launch output is optional "
            "and checked when present."
        )
        if (root / "provenance.json").exists():
            provenance = _provenance(root)
    else:
        if (root / "provenance.json").exists() or (
            lines and re.fullmatch("[a-f0-9]{64}", lines[-1])
        ):
            raise ValueError("missing campaign manifest")
        coverage = (
            "Version 1 verifies the rule, decision chain and scored snapshots. "
            "Launch output and file sizes are not covered. Provenance is unavailable."
        )
    plan = _object(root / "plan.json")
    if manifest is None and plan.get("budget"):
        raise ValueError("missing budget campaign manifest")
    rule, decision, original = _replay(root, plan)
    rounds = decision.stopped_at_round if decision else 0
    spend = _spend(lines, plan, rounds) if manifest else None
    verdict = decision.verdict if decision else Verdict.INCONCLUSIVE
    code = decision.exit_code if decision else 2
    line = f"VERDICT: {verdict} (exit {code})"
    if [s for s in lines if s.startswith("VERDICT:")] != [line] or CANCELLATION_LINE in lines:
        raise ValueError("transcript verdict differs from replay")
    stop = "crossing" if verdict != Verdict.INCONCLUSIVE else "cap"
    if manifest:
        if manifest.verdict_line != line:
            raise ValueError("manifest verdict differs from replay")
        if verdict == Verdict.INCONCLUSIVE and rounds < rule.max_rounds:
            if not spend or not spend.reasons:
                raise ValueError("unconfirmed early stop")
            stop = "budget"
        if manifest.stop_reason not in {
            stop,
            "stopped by budget before any evaluated round"
            if not rounds
            else "stopped by budget"
            if stop == "budget"
            else stop,
        } or (bool(spend and spend.reasons) != (stop == "budget")):
            raise ValueError("inconsistent stop reason")
    elif (
        not decision
        or not original
        or not _complete_v1(transcript, root, original, decision, str(plan["format"]))
    ):
        raise ValueError("unfinished campaign")
    elif stop == "cap" and rounds != rule.max_rounds:
        raise ValueError("unconfirmed early stop")
    tasks = decision.tasks if decision else ()
    explanation = {
        Verdict.PASS: f"Main PASS crossed its threshold for a mean loss below {rule.margin}.",
        Verdict.BLOCK: f"Main BLOCK crossed its threshold for a mean loss above {rule.margin}.",
        Verdict.INCONCLUSIVE: f"No wealth crossed its threshold at the {rule.margin} margin.",
    }[verdict]
    history = [
        Round(
            h.round,
            h.pairs,
            h.counts.minus,
            h.counts.plus,
            format(Decimal(h.pass_wealth), ".4g"),
            format(Decimal(h.block_wealth), ".4g"),
            "PASS" if h.pass_crossed else "BLOCK" if h.block_crossed else "none",
        )
        for h in (decision.history if decision else ())
    ]
    return Report(
        "arci-change-report/1",
        verdict.value,
        code,
        explanation,
        rule.margin,
        sum(t.baseline_successes for t in tasks),
        sum(t.candidate_successes for t in tasks),
        history[-1].pairs if history else 0,
        rounds,
        rule.max_rounds,
        stop,
        spend,
        manifest.cost_fields if manifest else {},
        str(rule_of(rule).threshold),
        history,
        {
            f"task-{i:03d}" if redact_task_ids else t.task_id: t.counts.minus
            for i, t in enumerate(tasks, 1)
            if t.counts.minus >= 2
        },
        ASSUMPTIONS,
        coverage,
        provenance,
        "Run `arci verdict` with the registered rule and both arms' scored snapshots "
        "in round order. Exclude discovery.",
    )


def _safe(value: str) -> str:
    # Numeric character references make opaque identifiers inert in GFM table cells,
    # including embedded pipes, links, mentions and HTML tags.
    return "".join(
        c if c.isalnum() or c in " -" else f"&#{ord(c)};" for c in escape_terminal(value)
    )


def markdown(r: Report) -> str:
    lines = [
        f"## VERDICT: {r.verdict} (exit {r.exit_code})",
        "",
        r.explanation,
        "",
        "| Baseline passed | Candidate passed | Pairs | Rounds / cap | Stop |",
        "|---:|---:|---:|---:|---|",
        f"| {r.baseline_passes} | {r.candidate_passes} | {r.pairs} | "
        f"{r.rounds} / {r.cap} | {r.stop_reason} |",
        "",
    ]
    if b := r.budget:
        lines.extend(
            [
                f"Launches: {b.launches}. Elapsed minutes: {b.elapsed_minutes}.",
                "Caps: " + ", ".join(f"{k} = {v}" for k, v in b.caps.items()) + ".",
            ]
        )
        if b.cost_usd is not None:
            lines.append(
                f"Actual USD: {b.cost_usd}. Cost uses top-level costUsd when present, "
                "otherwise the sum of runs' costUsd. judgeCostUsd is excluded from the sum."
            )
        if b.admission_estimates_usd:
            lines.append("Admission estimates (USD): " + ", ".join(b.admission_estimates_usd) + ".")
        if b.reasons:
            lines.append("Exhausted: " + ", ".join(b.reasons) + ".")
    for field, launches in r.cost_fields.items():
        lines.append(f"Reported cost source: `{field}` ({launches} launches).")
    lines += [
        "",
        "### Evidence by round",
        "",
        "| Round | Pairs | Losses | Gains | PASS wealth | BLOCK wealth | Crossing |",
        "|---:|---:|---:|---:|---:|---:|---|",
    ]
    for h in r.history:
        crossing = h.crossed if h.crossed == "none" else f"{h.crossed} at {r.threshold}"
        lines.append(
            f"| {h.round} | {h.pairs} | {h.losses} | {h.gains} | "
            f"{h.pass_wealth} | {h.block_wealth} | {crossing} |"
        )
    lines += ["", "### Tasks lost in two or more rounds", ""]
    lines.extend([f"- {_safe(t)} ({n} losses)" for t, n in r.losses.items()] or ["None."])
    lines += ["", r.assumptions, "", "### Provenance and replay", "", r.coverage, ""]
    lines.extend(f"- {_safe(k)}: {_safe(v)}" for k, v in r.provenance.items())
    return "\n".join([*lines, "", r.replay, ""])


def change_report(
    campaign: Path, markdown_path: Path | None, json_path: Path | None, *, redact_task_ids: bool
) -> int:
    try:
        root = campaign.resolve()
        paths = [p for p in (markdown_path, json_path) if p is not None]
        if any(
            Path(os.path.abspath(p)).is_relative_to(Path(os.path.abspath(campaign)))
            or p.resolve().is_relative_to(root)
            or p.parent.resolve().is_relative_to(root)
            for p in paths
        ):
            print("change-report: output paths must be outside the campaign", file=sys.stderr)
            return 3
        if len({p.resolve() for p in paths}) != len(paths):
            print("change-report: Markdown and JSON need distinct output paths", file=sys.stderr)
            return 3
        report = build_report(campaign, redact_task_ids=redact_task_ids)
        for path in paths:
            content = (
                markdown(report)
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
            sys.stdout.write(markdown(report))
        return report.exit_code
    except (OSError, ValueError, ArithmeticError, RecursionError, RuntimeError):
        print(
            "change-report: verification failed or report destination is invalid", file=sys.stderr
        )
        return 3
