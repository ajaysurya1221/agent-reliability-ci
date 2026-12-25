"""``arci compare``: did the average really move between two saved results?"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Sequence
from contextlib import suppress
from importlib import resources
from pathlib import Path
from typing import NoReturn, cast

from arci.compare.answer import Answer, decide
from arci.compare.grades import CompareError, Grade, Table, align
from arci.compare.inputs import Options, read_plan, read_sides
from arci.compare.report import document, markdown, text
from arci.convert import stream_text, write_new
from arci.importers.detect import FORMATS, Format
from arci.outcome_report import escape_terminal

DESCRIPTION = """\
Did the average really move between two saved results?

OLD and NEW are result files or folders that another tool wrote. ARCI matches them test by test,
counts every missing grade both ways and answers better, worse or cannot tell. One file is enough
when it holds both sides, such as a skill-creator benchmark.json. Nothing is run and nothing is
sent."""
EPILOG = """\
Exit codes: 0 for any finished answer, 1 with --require-complete when a planned run has no grade,
3 for input that cannot be compared. Try it: arci compare --example"""


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise CompareError(message)


def _runs(value: str) -> tuple[int, int]:
    match = re.fullmatch(r"([1-9][0-9]{0,4})(?:,([1-9][0-9]{0,4}))?", value)
    if match is None:
        raise argparse.ArgumentTypeError("write a number such as 3, or OLD,NEW such as 1,3")
    return int(match[1]), int(match[2] or match[1])


def _parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="arci compare",
        description=DESCRIPTION,
        epilog=EPILOG,
        allow_abbrev=False,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("old", metavar="OLD", nargs="?", help="the result of the old version")
    parser.add_argument("new", metavar="NEW", nargs="?", help="the result of the new version")
    parser.add_argument("--example", action="store_true", help="compare two made-up results")
    parser.add_argument(
        "--plan", metavar="FILE", help="the planned tests: one name per line, or a task_id column"
    )
    parser.add_argument(
        "--runs", type=_runs, metavar="N", help="planned runs per test, or OLD,NEW such as 1,3"
    )
    parser.add_argument(
        "--grade", choices=("pass", "score"), help="which grade to use when a file holds both"
    )
    parser.add_argument("--old", dest="old_side", metavar="NAME", help="the old side in its file")
    parser.add_argument("--new", dest="new_side", metavar="NAME", help="the new side in its file")
    parser.add_argument(
        "--from", dest="fmt", choices=FORMATS, help="the format, when ARCI cannot tell"
    )
    parser.add_argument("--score", metavar="NAME", help="the scorer to read from an Inspect log")
    parser.add_argument("--score-key", metavar="KEY", help="one key of a nested Inspect score")
    parser.add_argument(
        "--pass-at-least", metavar="N/D", help="the pass mark for a numeric Inspect score"
    )
    parser.add_argument(
        "--require-complete", action="store_true", help="exit 1 when a planned run has no grade"
    )
    parser.add_argument("--json", metavar="PATH", help="write the whole answer; - for the screen")
    parser.add_argument(
        "--markdown", metavar="PATH", help="write a summary without names; - for the screen"
    )
    return parser


def _text(value: object) -> str | None:
    return cast("str | None", value)


def _compare(values: dict[str, object], old: Path, new: Path | None) -> int:
    options = Options(
        fmt=cast("Format | None", values["fmt"]),
        grade=cast("Grade | None", values["grade"]),
        old=_text(values["old_side"]),
        new=_text(values["new_side"]),
        score=_text(values["score"]),
        score_key=_text(values["score_key"]),
        pass_at_least=_text(values["pass_at_least"]),
    )
    for kind in ("json", "markdown"):
        path = _text(values[kind])
        if path not in (None, "-") and Path(path).exists():
            raise CompareError(f"--{kind}: the file exists already. Give a new name or delete it")
    sides = read_sides(old, new, options)
    plan = _text(values["plan"])
    files = [path for path in (old, new) if path is not None]
    planned = read_plan(Path(plan), sides, files) if plan is not None else None
    table = align(*sides, plan=planned, runs=cast("tuple[int, int] | None", values["runs"]))
    complete = cast(bool, values["require_complete"])
    if complete and table.source == "seen":
        raise CompareError(
            "--require-complete needs the planned tests, because a test missing from both files "
            "would go unnoticed. Give them with --plan"
        )
    if complete and table.runs is None:
        raise CompareError("--require-complete needs the planned runs per test. Give --runs")
    answer = decide(table)
    screen = text(table, answer)
    for kind in ("json", "markdown"):
        path = _text(values[kind])
        if path is None:
            continue
        encoding = (sys.stdout.encoding or "utf-8") if path == "-" else "utf-8"
        built = markdown(table, answer) if kind == "markdown" else _json(table, answer, encoding)
        if path == "-":
            screen = built
        else:
            write_new(Path(path), built.encode("utf-8"))
    missing = sum(table.missing().values())
    print(stream_text(screen, sys.stdout), end="", flush=True)
    if complete and missing:
        noun = "run has" if missing == 1 else "runs have"
        print(f"incomplete: {missing} planned {noun} no grade", file=sys.stderr)
        return 1
    return 0


def _json(table: Table, answer: Answer, encoding: str) -> str:
    """The document as text that the target can hold. A name may hold any character."""
    found = document(table, answer)
    shown = json.dumps(found, ensure_ascii=False, indent=2)
    try:
        shown.encode(encoding)
    except UnicodeEncodeError:
        shown = json.dumps(found, indent=2)
    return shown + "\n"


def main(argv: Sequence[str]) -> int:
    parser = _parser()
    try:
        try:
            values = cast("dict[str, object]", vars(parser.parse_args(list(argv))))
        except SystemExit as exc:
            return 0 if exc.code == 0 else 3
        if values["json"] == values["markdown"] == "-":
            raise CompareError("only one of --json and --markdown can go to the screen")
        old, new = _text(values["old"]), _text(values["new"])
        if values["example"]:
            if old is not None:
                raise CompareError("--example brings its own two files")
            folder = resources.files("arci.compare").joinpath("example")
            with (
                resources.as_file(folder.joinpath("old.jsonl")) as first,
                resources.as_file(folder.joinpath("new.jsonl")) as second,
            ):
                return _compare(values, first, second)
        if old is None:
            raise CompareError("give one or two results, or try: arci compare --example")
        return _compare(values, Path(old), None if new is None else Path(new))
    except BrokenPipeError:
        with suppress(OSError, ValueError):
            sys.stdout.close()
        return 0
    except (ValueError, OSError) as exc:
        reason = escape_terminal(str(exc)) or type(exc).__name__
        print(stream_text(f"error: {reason}", sys.stderr), file=sys.stderr)
        return 3
