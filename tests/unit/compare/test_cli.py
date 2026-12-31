"""Record 0044: the command, its exit codes, its files and what it never prints."""

from __future__ import annotations

import io
import json
import os
import random
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from tests.unit.compare import formats
from tests.unit.compare.helpers import answer, compare, jsonl, named, write

EXAMPLE = """\
Grade: pass or fail. 60 tests, each run once.

                                   OLD            NEW            change
Each file alone, graded runs       35/60  58.3%   28/30  93.3%   +35.0
Same 30 tests, graded in both      20/30  66.7%   28/30  93.3%   +26.7
Crashed or absent counts as fail   35/60  58.3%   28/60  46.7%   -11.7

Answer: cannot tell. 30 of 60 tests crashed in NEW. Depending on how those would have gone, NEW is \
anywhere from 11.7 points behind to 38.3 points ahead. With luck included: -32.7 to +55.5 (95%).
If the crashes count as fails: cannot tell either. Range -32.7 to +10.0 (95%).

Next: Find out why they crashed. If NEW caused it, use the second answer, which counts them \
as fails. If an outage hit them at random, rerun those 30 tests. If you cannot tell, \
run both versions again.
"""


def test_the_example_prints_what_the_recipe_shows(capsys: pytest.CaptureFixture[str]) -> None:
    assert compare("--example") == 0
    shown = capsys.readouterr().out
    assert shown.startswith(EXAMPLE)
    assert "One bug behind all 30 crashes can make the second range too narrow." in shown
    assert "a test missing from both files would not show here." in shown


@pytest.fixture
def sides(tmp_path: Path) -> Callable[[str, str], tuple[Path, Path]]:
    def make(old: str, new: str) -> tuple[Path, Path]:
        return (
            jsonl(tmp_path / "old.jsonl", named(old)),
            jsonl(tmp_path / "new.jsonl", named(new)),
        )

    return make


Sides = Callable[[str, str], tuple[Path, Path]]


@pytest.mark.parametrize(
    ("old", "new", "sentence"),
    [
        (
            "F" * 25 + "P" * 5 + "P" * 40 + "F" * 30,
            "P" * 25 + "F" * 5 + "P" * 40 + "F" * 30,
            "Answer: better on these 100 tests. NEW is 20.0 points ahead; range +6.1 to +34.2 "
            "(95%).",
        ),
        (
            "FFFFP" + "P" * 45,
            "PPPPF" + "P" * 45,
            "Answer: cannot tell. 4 tests went up and 1 went down, which luck can explain. Range "
            "-7.1 to +20.9 (95%).",
        ),
        (
            "PPF",
            "PPP",
            "Answer: cannot tell. 3 tests are too few. At least 6 are needed, however often each "
            "is run.",
        ),
        ("PFPFPF", "PFPFPF", "Answer: cannot tell. No test changed. Range -46.0 to +46.0 (95%)."),
        (
            "P" * 20 + "F" * 5,
            "F" * 20 + "F" * 4 + "E",
            "Answer: worse on these 25 tests, whatever the missing grades would have been. NEW is "
            "76.0 to 80.0 points behind; range ",
        ),
        (
            "F" * 9 + "P" * 51,
            "P" * 9 + "F" + "P" * 50,
            # The end is +0.06. One digit would show 0.0 next to a settled answer.
            "Answer: better on these 60 tests. NEW is 13.3 points ahead; range +0.06 to +28.75 ",
        ),
    ],
)
def test_answers(
    old: str, new: str, sentence: str, sides: Sides, capsys: pytest.CaptureFixture[str]
) -> None:
    assert compare(*sides(old, new)) == 0
    assert sentence in capsys.readouterr().out


# --- the table of edge cases


def test_no_shared_name(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    old = jsonl(tmp_path / "old.jsonl", {"suite/a": "P"})
    assert compare(old, jsonl(tmp_path / "new.jsonl", {"a": "P"})) == 3
    assert capsys.readouterr().err == (
        "error: no test name is in both files. OLD has 'suite/a', NEW has 'a'\n"
    )


def test_nothing_graded_on_both_sides(sides: Sides, capsys: pytest.CaptureFixture[str]) -> None:
    for old, new, reason in (
        # At best four tests went up and none went down, which six tests are needed for.
        ("PPPPNNNN", "NNNNPPPP", "luck"),
        ("PPPPPPNNNNNN", "NNNNNNPPPPPP", "missing grades"),
        ("NNNNNNNN", "NNNNNNNN", "missing grades"),
    ):
        data = answer(capsys, *sides(old, new))
        assert (data["main"]["answer"], data["main"]["reason"]) == ("cannot tell", reason)
        assert data["lines"][1]["shown"] == ["none", "none", ""]


def test_a_file_against_itself(sides: Sides, capsys: pytest.CaptureFixture[str]) -> None:
    old, _ = sides("PPFFPPFF", "P")
    assert answer(capsys, old, old)["main"]["reason"] == "no test changed"


def test_all_checks_changed(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    files = [
        write(
            tmp_path / f"{version}.jsonl",
            [{"task_id": "a", "outcome": "pass", "task_checksum": version}],
        )
        for version in ("one", "two")
    ]
    assert compare(*files) == 3
    assert (
        "every test in both files has runs with a different task or check"
        in capsys.readouterr().err
    )


def test_uneven_runs_ask_for_the_planned_number(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    old = jsonl(tmp_path / "old.jsonl", dict.fromkeys(named("P" * 8), "F"))
    new = jsonl(tmp_path / "new.jsonl", {n: "FP" if n != "t000" else "P" for n in named("P" * 8)})
    assert compare(old, new) == 0
    shown = capsys.readouterr().out
    assert "cannot tell yet. OLD has 1 run per test, NEW has 1 to 2 runs per test" in shown
    assert "better" not in shown and "Range" not in shown
    data = answer(capsys, old, new, "--runs", "1")
    assert data["plan"]["extra_runs"] == [0, 7]
    assert "7 runs are beyond the planned number in NEW" in data["sentences"]["remarks"][0]
    assert answer(capsys, old, new, "--runs", "1,2")["plan"]["runs"] == [1, 2]


def test_uneven_promptfoo_repeats_are_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = formats.dump(
        tmp_path / "results.json", formats.promptfoo({(0, "p"): {"a": "PP", "b": "P"}})
    )
    assert compare(source, source) == 3
    assert "a test has fewer repeats than the others" in capsys.readouterr().err


def test_a_stated_plan_cannot_be_overruled(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = formats.dump(tmp_path / "log.json", formats.inspect_log({"a": "PF"}))
    assert compare(source, source, "--runs", "1") == 3
    assert "OLD itself says that 2 runs per test were planned" in capsys.readouterr().err


def test_one_side_with_scores_and_one_without(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    old = jsonl(tmp_path / "old.jsonl", {"a": "P"})
    new = write(tmp_path / "new.jsonl", [{"task_id": "a", "score": 0.5}])
    assert compare(old, new) == 3
    assert "choose one grade that both files hold with --grade" in capsys.readouterr().err


def test_plan(tmp_path: Path, sides: Sides, capsys: pytest.CaptureFixture[str]) -> None:
    old, new = sides("FFFFFFPP", "PPPPPPFF")
    names = list(named("PPPPPP"))
    plan = tmp_path / "plan.txt"
    plan.write_text("\n".join([*names, "", "  gone  "]), encoding="utf-8")
    data = answer(capsys, old, new, "--plan", plan)
    assert data["plan"] == {
        "source": "plan",
        "tests": 7,
        "runs": [1, 1],
        "extra_runs": [0, 0],
        "left_out": {"tests": 2, "old": 100.0, "new": 0.0},
    }
    assert {entry["test"] for entry in data["missing"]} == {"gone"}
    rows = write(tmp_path / "plan.jsonl", [{"task_id": name} for name in names])
    assert answer(capsys, old, new, "--plan", rows)["main"]["answer"] == "better"
    table = tmp_path / "plan.csv"
    table.write_text("task_id\n" + "\n".join(names), encoding="utf-8")
    assert answer(capsys, old, new, "--plan", table)["plan"]["tests"] == 6


def test_a_result_is_not_a_plan(
    tmp_path: Path, sides: Sides, capsys: pytest.CaptureFixture[str]
) -> None:
    old, new = sides("PPPPPP", "PPPPPP")
    copy = tmp_path / "copy.jsonl"
    copy.write_bytes(new.read_bytes())
    for plan in (old, new, copy):
        assert compare(old, new, "--plan", plan) == 3
        assert "--plan is one of the two results" in capsys.readouterr().err


def test_require_complete(tmp_path: Path, sides: Sides, capsys: pytest.CaptureFixture[str]) -> None:
    old, new = sides("PPPPPP", "PPPPPE")
    plan = tmp_path / "plan.txt"
    plan.write_text("\n".join(named("PPPPPP")), encoding="utf-8")
    assert compare(old, new, "--require-complete") == 3
    assert "needs the planned tests" in capsys.readouterr().err
    assert compare(old, new, "--require-complete", "--plan", plan) == 1
    captured = capsys.readouterr()
    assert captured.err == "incomplete: 1 planned run has no grade\n"
    assert captured.out.startswith("Grade:")
    assert compare(old, old, "--require-complete", "--plan", plan) == 0
    # A report that lists its own plan needs no --plan.
    report = formats.dump(tmp_path / "report.json", formats.swebench(named("PPPPP.")))
    assert compare(report, report, "--require-complete") == 1
    uneven = jsonl(
        tmp_path / "uneven.jsonl",
        {name: "PP" if name == "t000" else "P" for name in named("PPPPPP")},
    )
    capsys.readouterr()
    assert compare(uneven, uneven, "--require-complete", "--plan", plan) == 3
    assert "needs the planned runs per test" in capsys.readouterr().err


def test_control_characters_in_names_are_escaped(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    name = "bad\x1b[31m\u202ename"
    source = write(tmp_path / "rows.jsonl", [{"task_id": name, "outcome": "error"}])
    assert compare(source, source) == 0
    shown = capsys.readouterr().out
    assert "\x1b" not in shown and "\u202e" not in shown and "bad\\x1b[31m\\u202ename" in shown
    other = write(tmp_path / "other.jsonl", [{"task_id": "x", "outcome": "pass"}])
    assert compare(source, other) == 3
    assert "\x1b" not in capsys.readouterr().err


@pytest.mark.parametrize("name", ["half \ud800", "\U0001f600 é"])
def test_json_holds_any_name_on_any_screen(
    name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "rows.jsonl"
    source.write_text(json.dumps({"task_id": name, "outcome": "error"}) + "\n", encoding="utf-8")
    target = tmp_path / "answer.json"
    assert compare(source, source, "--json", target) == 0
    assert json.loads(target.read_text("utf-8"))["missing"][0]["test"] == name
    for encoding in ("cp1252", "utf-8"):
        raw = io.BytesIO()
        screen = io.TextIOWrapper(raw, encoding=encoding)
        monkeypatch.setattr("sys.stdout", screen)
        assert compare(source, source, "--json", "-") == 0
        screen.flush()
        assert json.loads(raw.getvalue().decode(encoding))["missing"][0]["test"] == name


@pytest.mark.parametrize("content", [b"", b"  \n ", b"\xff\xfe"])
def test_empty_and_unreadable_files(
    content: bytes, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = tmp_path / "rows.jsonl"
    source.write_bytes(content)
    assert compare(source, source) == 3
    error = capsys.readouterr().err
    assert error.startswith("error: OLD: ") and error.count("\n") == 1


def test_usage_errors(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    for arguments, reason in (
        ((), "arci compare --example"),
        (("--example", "x"), "brings its own two files"),
        (("a", "b", "c"), "unrecognized arguments: c"),
        (("a", "--runs", "0"), "OLD,NEW such as 1,3"),
        (("a", "b", "--json", "-", "--markdown", "-"), "only one of --json and --markdown"),
        (("--example", "--json", str(tmp_path / "none" / "x.json")), "cannot create output file"),
    ):
        assert compare(*arguments) == 3
        assert reason in capsys.readouterr().err
    assert compare("--help") == 0
    assert "Nothing is run and nothing is" in capsys.readouterr().out


# --- files


def test_written_files(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    data, page = tmp_path / "answer.json", tmp_path / "answer.md"
    assert compare("--example", "--json", data, "--markdown", page) == 0
    screen = capsys.readouterr().out
    assert screen.startswith(EXAMPLE)
    document = json.loads(data.read_text(encoding="utf-8"))
    assert document["schema"] == "arci-compare/1"
    assert document["sentences"]["answer"] in screen
    assert document["sentences"]["answer"].removeprefix("Answer: ")[1:] in page.read_text("utf-8")
    assert compare("--example", "--json", data) == 3
    assert "--json: the file exists already" in capsys.readouterr().err
    # Nothing is written when one of the two targets is taken.
    other = tmp_path / "other.json"
    assert compare("--example", "--json", other, "--markdown", page) == 3
    assert "--markdown: the file exists already" in capsys.readouterr().err
    assert not other.exists()


def test_the_schema_of_the_json(capsys: pytest.CaptureFixture[str]) -> None:
    document = answer(capsys, "--example")
    assert list(document) == [
        "schema",
        "arci_version",
        "old",
        "new",
        "grade",
        "unit",
        "plan",
        "lines",
        "moved",
        "main",
        "undelivered_as_fail",
        "missing",
        "sentences",
    ]
    assert list(document["old"]) == [
        "tool",
        "version",
        "name",
        "sha256",
        "runs",
        "graded",
        "notices",
    ]
    assert list(document["main"]) == ["answer", "reason", "change", "range"]
    assert document["main"]["range"] == pytest.approx([-32.68104723325542, 55.41498223157332])
    assert len(document["missing"]) == 30
    assert document["missing"][0] == {
        "test": "account-change",
        "side": "new",
        "why": "crashed",
        "runs": 1,
    }


PLANTED = "planted-secret"


def planted(tmp_path: Path) -> dict[str, tuple[object, ...]]:
    """One comparison per format whose every name, path and version holds the planted word."""
    folder = tmp_path / PLANTED
    folder.mkdir()
    old = {f"{PLANTED}-{index}": "P" for index in range(6)}
    new = {name: "E" if name.endswith("0") else "F" for name in old}

    def two(name: str, make: Callable[[dict[str, str]], Any]) -> tuple[Path, Path]:
        return tuple(  # type: ignore[return-value]
            formats.dump(folder / f"{name}-{side}.json", make(tests))
            for side, tests in (("old", old), ("new", new))
        )

    def log(tests: dict[str, str]) -> dict[str, Any]:
        document = formats.inspect_log(tests, scorer=PLANTED)
        document["eval"]["packages"]["inspect_ai"] = PLANTED
        return document

    def results(tests: dict[str, str]) -> dict[str, Any]:
        document = formats.promptfoo({(0, "p"): tests})
        document["metadata"]["promptfooVersion"] = PLANTED
        return document

    logs = two("log", log)
    return {
        "jsonl": (jsonl(folder / "old.jsonl", old), jsonl(folder / "new.jsonl", new)),
        "plan": (
            jsonl(folder / "o.jsonl", {**old, f"{PLANTED}-extra": "P"}),
            jsonl(folder / "n.jsonl", new),
            "--plan",
            write(folder / "plan.jsonl", [{"task_id": name} for name in old]),
        ),
        "skill-creator": (
            formats.dump(folder / "b.json", formats.skill_creator({PLANTED: old, "plain": new})),
            "--old",
            PLANTED,
            "--new",
            "plain",
        ),
        "claude-plugin-eval": two("eval", lambda tests: formats.plugin_eval({"with": tests})),
        "swebench": two("report", formats.swebench),
        "promptfoo": (
            formats.dump(
                folder / "results.json",
                formats.promptfoo({(0, PLANTED): old, (1, PLANTED): new}),
            ),
            "--old",
            "0",
            "--new",
            "1",
        ),
        "promptfoo version": two("version", results),
        "inspect": (*logs, "--score", PLANTED),
        "harbor": (
            formats.harbor_job(folder / "job-old", old),
            formats.harbor_job(folder / "job-new", new),
        ),
        "waza": two("waza", formats.waza),
        "waza --baseline": (formats.dump(folder / "arms.json", formats.waza(new, old)),),
    }


def test_markdown_holds_no_name_path_or_digest(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for kind, arguments in planted(tmp_path).items():
        assert compare(*arguments, "--json", "-") == 0, kind
        whole = capsys.readouterr().out
        assert PLANTED in whole
        assert compare(*arguments, "--markdown", "-") == 0
        page = capsys.readouterr().out
        assert page.startswith("### ARCI compare: "), kind
        assert PLANTED not in page and str(tmp_path) not in page, kind
        assert not re.search(r"[0-9a-f]{16}", page), kind


# --- damaged input


def corrupted(raw: bytes, generator: random.Random) -> bytes:
    data = bytearray(raw)
    for _ in range(generator.randint(1, 4)):
        kind = generator.randrange(5)
        position = generator.randrange(len(data) + 1) if data else 0
        if kind == 0 and data:
            data[position % len(data)] = generator.randrange(256)
        elif kind == 1:
            del data[position : position + generator.randint(1, 40)]
        elif kind == 2:
            data[position:position] = generator.choice(
                [b"null", b"-1", b"[]", b"{}", b'"', b"1e999", b"\x00", b"true", b",", b"9" * 50]
            )
        elif kind == 3:
            data[position:position] = data[position : position + generator.randint(1, 200)]
        else:
            del data[position:]
    return bytes(data)


@pytest.mark.parametrize(
    "kind",
    [
        "jsonl",
        "csv",
        "skill-creator",
        "claude-plugin-eval",
        "swebench",
        "promptfoo",
        "inspect",
        "harbor",
        "waza",
    ],
)
def test_damaged_files_end_in_an_answer_or_one_line(
    kind: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    old = {f"t{index}": "PF" for index in range(3)}
    make: dict[str, Callable[[], Path]] = {
        "jsonl": lambda: jsonl(tmp_path / "f.jsonl", old),
        "skill-creator": lambda: formats.dump(
            tmp_path / "f.json", formats.skill_creator({"without_skill": old, "with_skill": old})
        ),
        "claude-plugin-eval": lambda: formats.dump(
            tmp_path / "f.json", formats.plugin_eval({"with": old, "without": old})
        ),
        "swebench": lambda: formats.dump(
            tmp_path / "f.json", formats.swebench({"a": "P", "b": "F", "c": ".", "d": "E"})
        ),
        "promptfoo": lambda: formats.dump(tmp_path / "f.json", formats.promptfoo({(0, "p"): old})),
        "inspect": lambda: formats.dump(tmp_path / "f.json", formats.inspect_log(old)),
        "harbor": lambda: formats.harbor_job(tmp_path / "job", {"a": "P"}),
        "waza": lambda: formats.dump(tmp_path / "f.json", formats.waza(old, old)),
    }
    if kind == "csv":
        source = target = tmp_path / "f.csv"
        source.write_text("task_id,round,outcome\na,1,pass\na,2,fail\nb,1,pass\n", "utf-8")
    else:
        source = target = make[kind]()
        if kind == "harbor":
            target = source / "a__000" / "result.json"
    one_file = kind in ("skill-creator", "claude-plugin-eval", "waza")
    arguments = (source,) if one_file else (source, source)
    raw = target.read_bytes()
    generator = random.Random(f"damage {kind}")
    ends = {0: 0, 3: 0}
    # Run once with 2,000 per format before the release: ARCI_DAMAGED_FILES=2000.
    for _ in range(int(os.environ.get("ARCI_DAMAGED_FILES", "300"))):
        target.write_bytes(corrupted(raw, generator))
        code = compare(*arguments)
        captured = capsys.readouterr()
        ends[code] += 1
        assert "Traceback" not in captured.err
        if code == 3:
            assert captured.err.startswith("error: ") and captured.err.count("\n") == 1
            assert captured.out == ""
    assert ends[3] > 0


def test_startup_does_not_import_the_comparison() -> None:
    script = (
        "import sys; from arci.cli import main; main([]); "
        "print([name for name in sys.modules if name.startswith('arci.compare')])"
    )
    done = subprocess.run(
        [sys.executable, "-c", script], capture_output=True, text=True, check=True
    )
    assert done.stdout.strip() == "[]"
