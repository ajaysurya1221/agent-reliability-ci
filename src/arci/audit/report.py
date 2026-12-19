"""Local, aggregate-only text, HTML and JSON for arci audit."""

from __future__ import annotations

import csv
import json
import sys
from html import escape
from pathlib import Path
from typing import Any, cast

from arci.audit.inputs import Options, read_arm
from arci.audit.summary import summarize
from arci.convert import write_new
from arci.hashing import hash_bytes
from arci.importers import OutcomeError, inspect_eval
from arci.suite_schema import parse_rational


def _number(value: float | None) -> str:
    return f"{value:.5g}" if value is not None else "unavailable"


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
            f"{health['varying_checksum_tasks']} tasks have varying checksums.",
            f"Repeat disagreement — {_number(noise['rate'])} across "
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
                f"{_number(bounds[0])} to {_number(bounds[1])}. This is a sensitivity check."
            )
        if health["missing_slots"] or arm["errors"]:
            lines.append("Check missing trials and infrastructure errors before comparing grades.")
        if health["varying_checksum_tasks"]:
            lines.append("Verify task revisions before interpreting observed changes.")
        if timeout["count"]:
            lines.append("Check whether the grader intentionally scores timeouts.")
        lines.append(
            f"Budget at margin {plan.get('margin', 'unset')} — {plan['status']}. {plan['reason']}"
        )
        for test in arm["diagnostics"]:
            p = test["p"]
            stat = f" p={_number(p)}, Holm={_number(test['adjusted_p'])}." if p is not None else ""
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
        lines = [
            f"{pair['eligible_tasks']} of {pair['common_tasks']} shared grids are usable. "
            f"{pair['only_baseline']} baseline-only, {pair['only_candidate']} candidate-only.",
            f"{pair['checksum_mismatches']} conflicts, {pair['checksum_unknown']} unverified.",
            f"Alignment — {sensitivity['status']}. Disagreements under recorded order "
            f"{sensitivity['observed']} of {sensitivity['pairs']}. "
            f"Reorderings range from {sensitivity['minimum']} to {sensitivity['maximum']}.",
            f"Noise floor — {expected['status']}. {expected['reason']}",
        ]
        if "p_absolute" in expected:
            lines.append(
                f"{expected['observed_changed']} task scores changed. Random splits predict "
                f"{expected['expected_changed']:.2f} (exploratory p={expected['p_changed_text']}). "
                f"Total absolute pass differences {expected['absolute_pass_difference']} "
                f"with p={expected['p_absolute_text']}."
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
            css = ' class="flag"' if "flagged" in line else ""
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
    if len(set(p.resolve() for p in outputs)) != len(outputs):
        raise ValueError("choose distinct output paths")
    for path in outputs:
        if path.exists() or path.is_symlink() or not path.parent.is_dir():
            raise ValueError("output needs a new path in an existing directory")
        if any(path.resolve().is_relative_to(p.resolve()) for p in paths):
            raise ValueError("keep reports outside source folders")
    margin = values.get("margin")
    allowed = parse_rational(str(margin)) if margin is not None else None
    if allowed is not None and not 0 < allowed < 1:
        raise ValueError("margin must be strictly between 0 and 1")
    options = Options(
        cast(str | None, values["from"]),
        cast(int | None, values["prompt"]),
        cast(str | None, values["provider"]),
        cast(str | None, values["score"]),
        cast(str | None, values["score_key"]),
        cast(str | None, values["pass_at_least"]),
    )
    try:
        if single is not None:
            arms = {"input": read_arm(single, options, "baseline")}
        else:
            assert base is not None and cand is not None
            arms = {
                "baseline": read_arm(base, options, "baseline"),
                "candidate": read_arm(cand, options, "candidate"),
            }
    except (OSError, ValueError, OverflowError, RecursionError, csv.Error) as exc:
        if (
            isinstance(exc, inspect_eval.InspectError)
            and str(exc) == inspect_eval.UNREADABLE_COMPRESSION
        ):
            raise ValueError("Use Inspect JSON or a Python with Zstandard support.") from exc
        detail = " Check duplicate task/round pairs." if isinstance(exc, OutcomeError) else ""
        raise ValueError(
            "Invalid audit input. Check format, metadata and selection." + detail
        ) from exc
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
        write_new(out, payload.encode())
    if html is not None:
        write_new(html, web)
    encoding = sys.stdout.encoding or "utf-8"
    print(text.encode(encoding, errors="replace").decode(encoding))
    return 0
