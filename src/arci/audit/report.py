"""Local, aggregate-only text, HTML and JSON for arci audit."""

from __future__ import annotations

import json
import sys
from decimal import Decimal
from fractions import Fraction
from html import escape
from pathlib import Path
from typing import Any, Literal, cast

from arci.audit.diagnostics import CLEAR, FLAG, NA
from arci.audit.inputs import Arm, InputProblem, Options, read_arm
from arci.audit.summary import summarize
from arci.convert import write_new
from arci.hashing import hash_bytes
from arci.suite_schema import parse_rational


def _rate(value: float | None) -> str:
    return f"{value:.1%}" if value is not None else "unavailable"


def _probability(value: float | str) -> str:
    # The exact comparison supplies decimal text even below float range.
    p = Decimal(str(value))
    if p < Decimal("0.0001"):
        return f"{p:.2e}"
    return f"{p:.{2 - p.adjusted()}f}"


def _budget(plan: dict[str, Any]) -> str:
    if plan["status"] == NA:
        return f"Advisory margin check unavailable. {plan['reason']}"
    margin = Fraction(plan["margin"])
    prefix = f"Advisory margin {margin} ({float(100 * margin):.3g}%) with the default paired rule"
    if plan["status"] == CLEAR:
        return (
            f"{prefix} — reachable on all ties and with the allowed errors if all other "
            "pairs improve. Power remains unknown."
        )
    if plan["reason"].startswith("budget cannot"):
        return f"{prefix} — unreachable on all ties. Plan a larger grid before collecting trials."
    return (
        f"{prefix} — unreachable after exhausting the error allowance, even if "
        "all other pairs improve."
    )


def _sections(report: dict[str, Any]) -> list[tuple[str, list[str]]]:
    sections: list[tuple[str, list[str]]] = []
    for name, arm in report["arms"].items():
        health = arm["integrity"]
        noise = arm["noise"]
        plan = arm["planning"]
        timeout = arm["timeouts"]
        lines = [
            f"Tasks {arm['tasks']} | trials {arm['rows']} | errors {arm['errors']} | "
            f"missing slots {health['missing_slots']}.",
            f"Task versions — {health['version_check']}. "
            f"Varying checksums on {health['varying_checksum_tasks']} of {arm['tasks']} tasks.",
            f"Repeat disagreement — {_rate(noise['rate'])} across "
            f"{noise['graded_pairs']} within-task pairs with two grades.",
            f"Timeout grading — {timeout['status']}. {timeout['known_rows']} rows with metadata.",
        ]
        if timeout["graded_as"] is not None:
            counts = timeout["graded_as"]
            lines.append(
                "Agent timeouts — "
                + ", ".join(f"{counts.get(k, 0)} {k}" for k in ("pass", "fail", "error"))
                + "."
            )
        bounds = noise["leave_one_task_out"]
        if bounds:
            lines.append(
                "Disagreement after omitting one task at a time ranges from "
                f"{_rate(bounds[0])} to {_rate(bounds[1])}. This is a sensitivity check."
            )
        if health["missing_slots"] or arm["errors"]:
            lines.append("Check missing trials and infrastructure errors before comparing grades.")
        if health["varying_checksum_tasks"]:
            lines.append("Verify task revisions before interpreting observed changes.")
        if timeout["count"]:
            lines.append("Check whether the grader intentionally scores timeouts.")
        lines.append(_budget(plan))
        for test in arm["diagnostics"]:
            p = test["p"]
            stat = (
                f" p={_probability(p)}, Holm={_probability(test['adjusted_p'])}."
                if p is not None
                else ""
            )
            lines.append(
                f"{test['name'].replace('_', ' ').capitalize()} — {test['status']}.{stat}"
                f" {test['reason']}"
            )
        lines.append(f"Source SHA-256 {arm['sha256']}")
        sections.append((name.capitalize(), lines))
    if "comparison" in report:
        pair = report["comparison"]
        sensitivity = pair["alignment"]
        expected = pair["noise_floor"]
        comparison = {
            FLAG: "Task scores differ by more than expected from repeat noise.",
            CLEAR: "No evidence that task scores differ beyond expected repeat noise.",
            NA: "Insufficient evidence to compare task differences with repeat noise.",
        }[expected["status"]]
        lines = [
            f"{pair['eligible_tasks']} of {pair['common_tasks']} shared grids are usable. "
            f"{pair['only_baseline']} baseline-only, {pair['only_candidate']} candidate-only.",
            f"{pair['checksum_mismatches']} conflicts, {pair['checksum_unknown']} unverified.",
            f"Alignment — {sensitivity['status']}. Disagreements under recorded order "
            f"{sensitivity['observed']} of {sensitivity['pairs']}. "
            f"Reorderings range from {sensitivity['minimum']} to {sensitivity['maximum']}.",
            f"{comparison} {expected['reason']}",
        ]
        if "p_absolute" in expected:
            lines.append(
                f"{expected['observed_changed']} task scores changed. Random splits predict "
                f"{expected['expected_changed']:.2f} "
                f"(exploratory p={_probability(expected['p_changed_text'])}). "
                f"Total absolute pass differences {expected['absolute_pass_difference']} "
                f"with p={_probability(expected['p_absolute_text'])}."
            )
        sections.append(("Comparison", lines))
    return sections


def render(report: dict[str, Any]) -> tuple[str, bytes]:
    intro = "Diagnostics only. " + report["scope"]
    sections = _sections(report)
    text = ["ARCI audit", intro]
    html = [
        '<!doctype html><html lang="en"><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width,initial-scale=1">',
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
        "style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'\">",
        "<title>ARCI audit</title><style>",
        "body{font:16px/1.55 system-ui;color:#14263e;margin:4vw auto;padding:0 5%;"
        "max-width:860px;overflow-wrap:anywhere}h1,h2{letter-spacing:-.04em}"
        "h2{border-top:2px solid #cbd7e6;padding-top:20px}p{margin:.55rem 0}"
        ".flag{color:#963605;font-weight:650}small{color:#30569d}table{border-collapse:"
        "collapse;width:100%;font-variant-numeric:tabular-nums}td,th{text-align:right;"
        "border-bottom:1px solid #dce6f0;padding:5px}caption{text-align:left}details{"
        "overflow:auto}summary{cursor:pointer;color:#1459aa}</style><main>",
        "<small>AGENT RELIABILITY CI</small><h1>Evaluation audit</h1><p>" + escape(intro) + "</p>",
    ]
    for title, lines in sections:
        text.extend(("", title, *lines))
        html.append("<h2>" + escape(title) + "</h2>")
        for line in lines:
            flagged = (
                "flagged" in line or "unreachable" in line or line.startswith("Task scores differ")
            )
            css = ' class="flag"' if flagged else ""
            html.append(f"<p{css}>{escape(line)}</p>")
        if title.lower() in report["arms"]:
            html.append(
                "<details><summary>Inspect recorded rounds</summary><table>"
                "<caption>Only observed round numbers appear below.</caption><thead>"
                "<tr><th>Round</th><th>Pass</th><th>Fail</th><th>Error</th><th>Missing</th>"
                "</tr></thead><tbody>"
            )
            for row in report["arms"][title.lower()]["rounds"]:
                html.append(
                    "<tr>"
                    + "".join(
                        f"<td>{row[k]}</td>" for k in ("round", "pass", "fail", "error", "missing")
                    )
                    + "</tr>"
                )
            html.append("</tbody></table></details>")
    note = "Slot tests use Holm adjustment at 5%. The conditional noise comparison is exploratory."
    text.append("\n" + note)
    html.append("<p>" + escape(note) + "</p></main></html>")
    return "\n".join(text), "".join(html).encode("utf-8")


def _read(path: Path, options: Options, label: Literal["input", "baseline", "candidate"]) -> Arm:
    try:
        return read_arm(path, options, "candidate" if label == "candidate" else "baseline")
    except InputProblem as exc:
        raise ValueError(f"Invalid audit {label}. {exc}") from None


def _check_paths(paths: list[Path], outputs: list[Path]) -> None:
    try:
        if len(set(p.resolve() for p in outputs)) != len(outputs):
            raise ValueError("choose distinct output paths")
        for path in outputs:
            if path.exists() or path.is_symlink() or not path.parent.is_dir():
                raise ValueError("output needs a new path in an existing directory")
            if any(path.resolve().is_relative_to(p.resolve()) for p in paths):
                raise ValueError("keep reports outside source folders")
    except (OSError, RuntimeError):
        raise ValueError(
            "Check source and report paths for permissions and symlink loops."
        ) from None


def _write(path: Path, data: bytes) -> None:
    try:
        write_new(path, data)
    except (OSError, ValueError):
        raise ValueError(
            "Cannot write the report. Choose a new path in a writable directory."
        ) from None


def run_audit(values: dict[str, object]) -> int:
    source, one, base, cand, out, html = (
        cast(Path | None, values[k])
        for k in ("source", "input", "baseline", "candidate", "json", "html")
    )
    if sum(x is not None for x in (source, one, base)) != 1 or (base is None) != (cand is None):
        raise ValueError("choose one source or both --baseline and --candidate")
    single = source or one
    paths = [single] if single else [p for p in (base, cand) if p is not None]
    outputs = [p for p in (out, html) if p is not None]
    _check_paths(paths, outputs)
    margin = values.get("margin")
    try:
        allowed = parse_rational(str(margin)) if margin is not None else None
    except ValueError:
        raise ValueError("Use a reduced fraction for --margin, such as 1/20.") from None
    if allowed is not None and not 0 < allowed < 1:
        raise ValueError("--margin must be strictly between 0 and 1")
    options = Options(
        cast(str | None, values["from"]),
        cast(int | None, values["prompt"]),
        cast(str | None, values["provider"]),
        cast(str | None, values["score"]),
        cast(str | None, values["score_key"]),
        cast(str | None, values["pass_at_least"]),
    )
    if single is not None:
        arms = {"input": _read(single, options, "input")}
    else:
        assert base is not None and cand is not None
        arms = {
            "baseline": _read(base, options, "baseline"),
            "candidate": _read(cand, options, "candidate"),
        }
    report = summarize(arms, allowed)
    report["selection"] = {
        "prompt": options.prompt,
        "pass_at_least": options.pass_at_least,
        "selectors_sha256": hash_bytes(
            json.dumps(
                [options.provider, options.score, options.score_key], separators=(",", ":")
            ).encode()
        ),
    }
    text, web = render(report)
    if out is not None:
        payload = json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n"
        _write(out, payload.encode())
    if html is not None:
        _write(html, web)
    encoding = sys.stdout.encoding or "utf-8"
    print(text.encode(encoding, errors="replace").decode(encoding))
    return 0
