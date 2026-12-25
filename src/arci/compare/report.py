"""Write the answer as terminal text, as Markdown without names, and as arci-compare/1 JSON."""

from __future__ import annotations

from fractions import Fraction
from typing import Any, Literal

from arci import __version__
from arci.compare.answer import Answer, Line, Reading, signed, tenths
from arci.compare.grades import WHYS, Side, Table
from arci.outcome_report import escape_terminal

SCHEMA = "arci-compare/1"
SHOWN_TESTS = 10


def _cell(line: Line, side: Literal["old", "new"]) -> str:
    value = line.old if side == "old" else line.new
    if value is None:
        return "none"
    percent = f"{tenths(float(value * 100))}%"
    if line.counts is None:
        return percent
    passes, runs = line.counts[side == "new"]
    return f"{passes}/{runs}  {percent}"


def _change(line: Line) -> str:
    return signed(float(line.change * 100)) if line.change is not None else ""


def headline(table: Table) -> str:
    """What is counted: "Grade: pass or fail. 60 tests, each run once."."""
    count = len(table.tests)
    tests = "1 test" if count == 1 else f"{count} tests"
    if table.runs is None:
        runs = f"{tests}. The planned runs per test are unknown"
    elif table.runs == (1, 1):
        runs = f"{tests}, each run once"
    elif table.runs[0] == table.runs[1]:
        runs = f"{tests}, {table.runs[0]} runs each"
    else:
        old, new = (f"{n} run" if n == 1 else f"{n} runs" for n in table.runs)
        runs = f"{tests}, {old} each in OLD and {new} each in NEW"
    return f"Grade: {table.old.unit}. {runs}."


def remarks(table: Table) -> tuple[str, ...]:
    """What was left out of the comparison, without naming a test."""
    found: list[str] = []
    if table.old.digest == table.new.digest and table.old.name == table.new.name:
        found.append("OLD and NEW are exact copies of each other.")
    for label, extra in zip(("OLD", "NEW"), table.extra, strict=True):
        if extra:
            verb = "run is" if extra == 1 else "runs are"
            found.append(f"{extra} {verb} beyond the planned number in {label} and left out.")
    out = table.left_out
    if out is not None:
        verb = "test is" if out.tests == 1 else "tests are"
        rates = [
            f"{label} averaged {tenths(float(value * 100))}%"
            for label, value in (("OLD", out.old), ("NEW", out.new))
            if value is not None
        ]
        found.append(
            f"{out.tests} {verb} not in the plan and left out"
            + (f"; {' and '.join(rates)} on them." if rates else ".")
        )
    return tuple(found)


def notes(table: Table) -> tuple[str, ...]:
    """What the readers want said, once when it holds for both sides."""
    both = [notice for notice in table.old.notices if notice in table.new.notices]
    return (
        *(f"Both: {notice}" for notice in both),
        *(f"OLD: {notice}" for notice in table.old.notices if notice not in both),
        *(f"NEW: {notice}" for notice in table.new.notices if notice not in both),
    )


def _names(table: Table) -> list[str]:
    return [pair.name for pair in table.tests if pair.old.missing or pair.new.missing]


def _shorten(name: str) -> str:
    shown = escape_terminal(name)
    return shown if len(shown) <= 60 else shown[:57] + "..."


def text(table: Table, answer: Answer) -> str:
    """The report for the terminal. It names the first tests with a missing grade."""
    lines = [headline(table)]
    if table.old.name is not None and table.new.name is not None:
        lines.append(f"OLD is {_shorten(table.old.name)}, NEW is {_shorten(table.new.name)}.")
    else:
        lines += [
            f"{label} is {_shorten(side.name)}."
            for label, side in (("OLD", table.old), ("NEW", table.new))
            if side.name is not None
        ]
    lines += map(escape_terminal, notes(table))
    rows = [
        ("", "OLD", "NEW", "change"),
        *(
            (line.label, _cell(line, "old"), _cell(line, "new"), _change(line))
            for line in answer.lines
        ),
    ]
    widths = [max(len(row[column]) for row in rows) + 3 for column in range(3)]
    lines.append("")
    lines += [
        "".join(f"{cell:{width}}" for cell, width in zip(row, widths, strict=False)) + row[3]
        for row in rows
    ]
    lines += ["", *remarks(table)]
    lines += [answer.sentence]
    if answer.second_sentence is not None:
        lines.append(answer.second_sentence)
    lines += ["", *(f"Next: {step}" for step in answer.next)]
    names = _names(table)
    if names:
        shown = ", ".join(
            f'"{name}"' if "," in name else name for name in map(_shorten, names[:SHOWN_TESTS])
        )
        more = len(names) - SHOWN_TESTS
        lead = "1 test has" if len(names) == 1 else f"{len(names)} tests have"
        lines.append(
            f"{lead} a missing grade: {shown}"
            + (f" and {more} more (--json lists them all)." if more > 0 else ".")
        )
    lines += answer.limits
    return "\n".join(lines) + "\n"


def markdown(table: Table, answer: Answer) -> str:
    """A summary to share. It holds no test name, side name, path or digest."""
    lines = [
        f"### ARCI compare: {answer.main.word}",
        "",
        _sentence_case(answer.sentence.removeprefix("Answer: ")),
    ]
    if answer.second_sentence is not None:
        lines += ["", answer.second_sentence]
    lines += ["", "| | OLD | NEW | Change |", "| --- | ---: | ---: | ---: |"]
    lines += [
        f"| {line.label} | {_cell(line, 'old')} | {_cell(line, 'new')} | {_change(line)} |"
        for line in answer.lines
    ]
    lines += ["", " ".join([headline(table), *notes(table), *remarks(table)]), ""]
    lines += [f"- Next: {step}" for step in answer.next]
    lines += [f"- {limit}" for limit in answer.limits]
    lines += ["", f"Made with `arci compare` {__version__}. It read saved results and ran nothing."]
    return "\n".join(lines) + "\n"


def _sentence_case(value: str) -> str:
    return value[:1].upper() + value[1:]


def _points(value: Fraction | float | None) -> float | None:
    return None if value is None else float(value * 100)


def _reading(reading: Reading) -> dict[str, Any]:
    ends = reading.range
    return {
        "answer": reading.word,
        "reason": reading.reason,
        "change": [_points(end) for end in reading.change],
        "range": None if ends is None else [_points(end) for end in ends],
    }


def _side(side: Side) -> dict[str, Any]:
    return {
        "tool": side.tool,
        "version": side.version,
        "name": side.name,
        "sha256": side.digest,
        "runs": len(side.runs),
        "graded": sum(run.grade is not None for run in side.runs),
        "notices": list(side.notices),
    }


def _line(line: Line) -> dict[str, Any]:
    return {
        "name": line.name,
        "label": line.label,
        "old": _points(line.old),
        "new": _points(line.new),
        "change": _points(line.change),
        "counts": None if line.counts is None else [list(count) for count in line.counts],
        "shown": [_cell(line, "old"), _cell(line, "new"), _change(line)],
    }


def document(table: Table, answer: Answer) -> dict[str, Any]:
    """The whole answer as data. Numbers are points between -100 and 100."""
    out = table.left_out
    missing: list[dict[str, Any]] = []
    for pair in table.tests:
        for side, cell in (("old", pair.old), ("new", pair.new)):
            missing += [
                {"test": pair.name, "side": side, "why": why, "runs": cell.missing[why]}
                for why in WHYS
                if cell.missing.get(why)
            ]
    return {
        "schema": SCHEMA,
        "arci_version": __version__,
        "old": _side(table.old),
        "new": _side(table.new),
        "grade": table.old.grade,
        "unit": table.old.unit,
        "plan": {
            "source": table.source,
            "tests": len(table.tests),
            "runs": None if table.runs is None else list(table.runs),
            "extra_runs": list(table.extra),
            "left_out": None
            if out is None
            else {"tests": out.tests, "old": _points(out.old), "new": _points(out.new)},
        },
        "lines": [_line(line) for line in answer.lines],
        "moved": {"up": answer.up, "down": answer.down},
        "main": _reading(answer.main),
        "undelivered_as_fail": None if answer.second is None else _reading(answer.second),
        "missing": missing,
        "sentences": {
            "headline": headline(table),
            "notes": list(notes(table)),
            "remarks": list(remarks(table)),
            "answer": answer.sentence,
            "second": answer.second_sentence,
            "next": list(answer.next),
            "limits": list(answer.limits),
        },
    }
