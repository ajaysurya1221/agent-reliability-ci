"""Record 0044: what each format's reader calls a grade, a missing run and a planned test."""

from __future__ import annotations

import csv
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from arci.compare.grades import CompareError, Side
from arci.compare.inputs import Options, read_plan, read_sides
from arci.importers.detect import detect
from tests.unit.compare import formats
from tests.unit.compare.helpers import answer, compare, jsonl, named, write

ROOT = Path(__file__).parents[3]
REAL = ROOT / "tests/unit/integrations/real"
OLD = {"a": "PF", "b": "FF", "c": "PP"}
NEW = {"a": "PP", "b": "EN", "c": "PF"}


def marks(side: Side) -> dict[str, str]:
    """The side as marks again: H for a grade between 0 and 1."""
    found: dict[str, dict[int, str]] = {}
    for run in side.runs:
        mark = (
            {"crashed": "E", "no grade": "N"}[run.why or ""]
            if run.grade is None
            else {"0": "F", "1": "P"}.get(str(run.grade), "H")
        )
        found.setdefault(run.test, {})[run.number] = mark
    return {
        test: "".join(numbered.get(number, ".") for number in range(1, max(numbered) + 1))
        for test, numbered in sorted(found.items())
    }


def checks(side: Side) -> dict[str, set[str]]:
    found: dict[str, set[str]] = {}
    for run in side.runs:
        if run.check is not None:
            found.setdefault(run.test, set()).add(run.check)
    return found


def plugin(tests: dict[str, str]) -> dict[str, Any]:
    return formats.plugin_eval({"with": tests})


def cell(tests: dict[str, str]) -> dict[str, Any]:
    return formats.promptfoo({(0, "p"): tests})


def pair(tmp_path: Path, kind: str) -> tuple[Path, Path]:
    old, new = tmp_path / "old", tmp_path / "new"
    if kind == "jsonl":
        return jsonl(old.with_suffix(".jsonl"), OLD), jsonl(new.with_suffix(".jsonl"), NEW)
    if kind == "harbor":
        return formats.harbor_job(old, OLD), formats.harbor_job(new, NEW)
    build: dict[str, Any] = {
        "claude-plugin-eval": plugin,
        "promptfoo": cell,
        "inspect": formats.inspect_log,
        "waza": formats.waza,
    }
    make = build[kind]
    return formats.dump(old, make(OLD)), formats.dump(new, make(NEW))


@pytest.mark.parametrize(
    "kind", ["jsonl", "harbor", "claude-plugin-eval", "promptfoo", "inspect", "waza"]
)
def test_every_repeating_format_gives_the_same_marks(kind: str, tmp_path: Path) -> None:
    old, new = pair(tmp_path, kind)
    assert detect(old) == kind
    first, second = read_sides(old, new, Options())
    names = {test.split(" #")[0]: value for test, value in marks(first).items()}
    assert names == OLD
    assert {test.split(" #")[0]: value for test, value in marks(second).items()} == NEW
    assert first.name is None and second.name is None


def test_planned_runs_come_from_the_tools_that_record_them(tmp_path: Path) -> None:
    planned = {}
    for kind in ("jsonl", "harbor", "claude-plugin-eval", "promptfoo", "inspect", "waza"):
        (tmp_path / kind).mkdir()
        old, new = pair(tmp_path / kind, kind)
        planned[kind] = read_sides(old, new, Options())[0].planned
    # runsPerCase says 3 whatever --runs said, so a plugin eval states nothing.
    assert planned == {
        "jsonl": None,
        "harbor": None,
        "claude-plugin-eval": None,
        "promptfoo": 2,
        "inspect": 2,
        "waza": 2,
    }
    job = formats.harbor_job(tmp_path / "stated", {"a": "PF", "b": "P"}, attempts=2)
    assert read_sides(job, job, Options())[0].planned == 2


# --- JSONL and CSV


def test_scores_and_passes_in_neutral_rows(tmp_path: Path) -> None:
    rows: list[dict[str, object]] = [
        {"task_id": "a", "score": 0.4},
        {"task_id": "b", "score": 1},
        {"task_id": "c", "score": None},
        {"task_id": "d", "outcome": "error"},
    ]
    source = write(tmp_path / "scores.jsonl", rows)
    side, _ = read_sides(source, source, Options())
    assert side.grade == "score"
    assert [(run.test, run.grade, run.why) for run in side.runs] == [
        ("a", pytest.approx(0.4), None),
        ("b", 1, None),
        ("c", None, "no grade"),
        ("d", None, "crashed"),
    ]
    table = tmp_path / "scores.csv"
    with table.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["task_id", "score", "outcome"])
        writer.writerows([["a", "0.4", ""], ["b", "1", ""], ["c", "", ""], ["d", "", "error"]])
    assert read_sides(table, table, Options())[0].runs == side.runs


def test_a_file_with_both_grades_needs_a_choice(tmp_path: Path) -> None:
    source = write(
        tmp_path / "both.jsonl",
        [
            {"task_id": "a", "outcome": "fail", "score": 0.9},
            {"task_id": "b", "outcome": "pass", "score": 1},
        ],
    )
    with pytest.raises(CompareError, match="OLD: the file holds outcome and score; choose one"):
        read_sides(source, source, Options())
    assert marks(read_sides(source, source, Options(grade="pass"))[0]) == {"a": "F", "b": "P"}
    assert marks(read_sides(source, source, Options(grade="score"))[0]) == {"a": "H", "b": "P"}


@pytest.mark.parametrize(
    ("line", "reason"),
    [
        ("[]", "line 1 is not a JSON object"),
        ("{", "line 1 is not a JSON object"),
        ('{"outcome":"pass"}', "task_id must be a text"),
        ('{"task_id":" ","outcome":"pass"}', "task_id must be a text"),
        ('{"task_id":7,"outcome":"pass"}', "task_id must be a text"),
        ('{"task_id":"a","outcome":"ok"}', "outcome must be pass, fail, error or empty"),
        ('{"task_id":"a","score":1.01}', "score must be a number from 0 to 1"),
        ('{"task_id":"a","score":-0.1}', "score must be a number from 0 to 1"),
        ('{"task_id":"a","score":true}', "score must be a number from 0 to 1"),
        ('{"task_id":"a","score":"high"}', "score must be a number from 0 to 1"),
        ('{"task_id":"a","score":NaN}', "line 1 is not a JSON object"),
        ('{"task_id":"a","outcome":"pass","round":0}', "round must be a whole number from 1"),
        ('{"task_id":"a","outcome":"pass","round":1.5}', "round must be a whole number from 1"),
        ('{"task_id":"a","outcome":"pass","task_checksum":3}', "task_checksum must be a text"),
        ('{"task_id":"a","task_id":"b","outcome":"pass"}', "line 1 is not a JSON object"),
        (
            '{"task_id":"a","outcome":"pass"}\n{"task_id":"a","outcome":"fail"}',
            "a test appears twice; number its runs",
        ),
        (
            '{"task_id":"a","outcome":"pass","round":1}\n{"task_id":"b","outcome":"fail"}',
            "give every row a round, or none",
        ),
    ],
)
def test_neutral_refusals(line: str, reason: str, tmp_path: Path) -> None:
    source = tmp_path / "rows.jsonl"
    source.write_text(line, encoding="utf-8")
    with pytest.raises(CompareError, match=f"^OLD: .*{reason}"):
        read_sides(source, source, Options())


def test_the_same_test_and_run_twice_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    row = {"task_id": "a", "round": 1, "outcome": "pass"}
    source = write(tmp_path / "rows.jsonl", [row, row])
    assert compare(source, source) == 3
    assert "run 1 of the test 'a' appears twice" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("name", "content", "reason"),
    [
        ("a.jsonl", '{"task_id":"a","result":"pass"}\n', "It has: task_id, result"),
        ("a.csv", "task_id,Outcome\na,pass\n", "It has: task_id, Outcome"),
        ("a.csv", "task_id;outcome\na;pass\n", "must be separated by commas"),
        ("a.csv", "sep=;\ntask_id;outcome\na;pass\n", "must be separated by commas"),
        ("a.csv", "id,outcome\na,pass\n", "one header line with a task_id column"),
        ("a.csv", 'id,outcome\n"a;b",pass\n', "one header line with a task_id column"),
    ],
)
def test_a_grade_under_another_name_is_no_missing_grade(
    name: str, content: str, reason: str, tmp_path: Path
) -> None:
    source = tmp_path / name
    source.write_text(content, encoding="utf-8")
    with pytest.raises(CompareError, match=re.escape(reason)):
        read_sides(source, source, Options())


def test_exact_copies_are_named(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source = jsonl(tmp_path / "a.jsonl", named("PF"))
    data = answer(capsys, source, source)
    assert data["sentences"]["remarks"] == ["OLD and NEW are exact copies of each other."]
    other = jsonl(tmp_path / "b.jsonl", named("PP"))
    assert answer(capsys, source, other)["sentences"]["remarks"] == []


def test_a_plan_in_another_encoding(tmp_path: Path) -> None:
    source = jsonl(tmp_path / "a.jsonl", named("PF"))
    sides = read_sides(source, source, Options())
    plan = tmp_path / "plan.txt"
    plan.write_text("t000\n", encoding="utf-16")
    with pytest.raises(CompareError, match="--plan: the file is not valid UTF-8"):
        read_plan(plan, sides, [source])


def test_a_changed_task_checksum_is_a_different_check(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def rows(checksum: str) -> list[dict[str, object]]:
        return [
            {"task_id": f"t{i}", "outcome": "pass", "task_checksum": checksum if i == 0 else "same"}
            for i in range(8)
        ]

    old = write(tmp_path / "old.jsonl", rows("v1"))
    data = answer(capsys, old, write(tmp_path / "new.jsonl", rows("v2")))
    assert data["missing"] == [
        {"test": "t0", "side": side, "why": "different check", "runs": 1} for side in ("old", "new")
    ]
    assert "1 test has runs with a different task or check" in data["sentences"]["answer"]


# --- one file with both sides


def test_known_side_names_give_the_order(tmp_path: Path) -> None:
    old = {str(i): "F" for i in range(6)}
    new = {str(i): "P" for i in range(6)}
    for first, second in (("without_skill", "with_skill"), ("old_skill", "new_skill")):
        source = formats.dump(
            tmp_path / "benchmark.json", formats.skill_creator({second: new, first: old})
        )
        sides = read_sides(source, None, Options())
        assert [side.name for side in sides] == [first, second]
        assert [marks(side) for side in sides] == [old, new]
    source = formats.dump(
        tmp_path / "eval.json", formats.plugin_eval({"with": new, "without": old})
    )
    assert [side.name for side in read_sides(source, None, Options())] == ["without", "with"]


def test_other_side_names_are_never_guessed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    tests = {str(i): "F" for i in range(6)}
    source = formats.dump(
        tmp_path / "benchmark.json", formats.skill_creator({"mpx": tests, "plain": tests})
    )
    assert compare(source) == 3
    error = capsys.readouterr().err
    assert "'mpx', 'plain'" in error and "--old NAME --new NAME" in error
    data = answer(capsys, source, "--old", "plain", "--new", "mpx")
    assert (data["old"]["name"], data["new"]["name"]) == ("plain", "mpx")
    assert compare(source, "--old", "plain") == 3
    assert "Say which with --new NAME" in capsys.readouterr().err
    assert compare(source, "--old", "plain", "--new", "plain") == 3
    assert "name the same side" in capsys.readouterr().err
    assert compare(source, "--old", "other", "--new", "mpx") == 3
    assert "'other' is not one of the sides" in capsys.readouterr().err


def test_a_file_with_one_side_needs_a_second_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = jsonl(tmp_path / "rows.jsonl", {"a": "P"})
    assert compare(source) == 3
    assert "give two files" in capsys.readouterr().err
    assert compare(source, source, "--old", "x") == 3
    assert "--old does not apply" in capsys.readouterr().err


def test_two_benchmarks_compare_the_named_side_of_each(tmp_path: Path) -> None:
    first = formats.skill_creator({"with_skill": {"1": "F"}, "without_skill": {"1": "F"}})
    second = formats.skill_creator({"with_skill": {"1": "P"}, "without_skill": {"1": "F"}})
    old = formats.dump(tmp_path / "one.json", first)
    new = formats.dump(tmp_path / "two.json", second)
    with pytest.raises(CompareError, match=r"^OLD: the file holds these sides"):
        read_sides(old, new, Options())
    sides = read_sides(old, new, Options(old="with_skill", new="with_skill"))
    assert [marks(side) for side in sides] == [{"1": "F"}, {"1": "P"}]


def test_promptfoo_cells_by_prompt_or_provider(tmp_path: Path) -> None:
    source = formats.dump(
        tmp_path / "results.json",
        formats.promptfoo({(0, "one"): {"a": "P"}, (0, "two"): {"a": "F"}, (1, "one"): {"a": "F"}}),
    )
    sides = read_sides(source, None, Options(old="1", new="two"))
    assert [side.name for side in sides] == ["1 one", "0 two"]
    with pytest.raises(CompareError, match="'0' is not one of the sides"):
        read_sides(source, None, Options(old="0", new="two"))


# --- skill-creator


def test_the_benchmark_hides_what_its_folder_shows(tmp_path: Path) -> None:
    tests = {"without_skill": {"1": "PPP", "2": "FFF"}, "with_skill": {"1": "PNP", "2": "EPH"}}
    file = formats.dump(tmp_path / "benchmark.json", formats.skill_creator(tests))
    folder = formats.skill_folder(tmp_path / "iteration-1", tests)
    assert detect(file) == detect(folder) == "skill-creator"
    _, seen = read_sides(file, None, Options())
    assert marks(seen) == {"1": "P.P", "2": ".PH"} and not seen.lists_all
    assert "leaves out runs without a grade" in seen.notices[0]
    _, whole = read_sides(folder, None, Options())
    assert marks(whole) == {"1": "PNP", "2": "NPH"}
    assert whole.lists_all and whole.listed == {"1", "2"}


def test_changed_expectations_are_a_different_check(tmp_path: Path) -> None:
    source = formats.dump(
        tmp_path / "benchmark.json",
        formats.skill_creator(
            {"without_skill": {"1": "P", "2": "P"}, "with_skill": {"1": "P", "2": "P"}},
            {"with_skill/1": ["check 0", "check 1", "check 2", "an easier one"]},
        ),
    )
    old, new = read_sides(source, None, Options())
    assert checks(old)["1"] != checks(new)["1"] and checks(old)["2"] == checks(new)["2"]
    # Two spaces instead of one can be what a check is about.
    spaced = formats.skill_creator({"without_skill": {"1": "P"}, "with_skill": {"1": "P"}})
    spaced["runs"][0]["expectations"][0]["text"] = "check  0"
    old, new = read_sides(formats.dump(tmp_path / "spaced.json", spaced), None, Options())
    assert checks(old) != checks(new)


def test_a_folder_without_a_stated_id_keeps_its_own_name(tmp_path: Path) -> None:
    """A position in the listing would pair eval-15 of one folder with eval-99 of another."""
    folders: list[Path] = []
    for version, last in (("old", "eval-15"), ("new", "eval-99")):
        folder = formats.skill_folder(tmp_path / version, {"with_skill": {"10": "P", "11": "P"}})
        formats.skill_folder(folder, {"with_skill": {last.removeprefix("eval-"): "P"}})
        (folder / last / "eval_metadata.json").write_text("{}", encoding="utf-8")
        (folder / "eval-words").mkdir()
        run = folder / "eval-words" / "with_skill"
        run.mkdir()
        formats.dump(run / "grading.json", {"summary": {"pass_rate": 1}})
        folders.append(folder)
    old, new = read_sides(folders[0], folders[1], Options())
    assert set(marks(old)) == {"10", "11", "15", "eval-words"}
    assert set(marks(new)) == {"10", "11", "99", "eval-words"}


@pytest.mark.parametrize("content", ['{"eval_id":"' + "x" * 201 + '"}', '{"eval_id":[]}', "{"])
def test_a_folder_with_an_unusable_id_is_refused(content: str, tmp_path: Path) -> None:
    folder = formats.skill_folder(tmp_path / "old", {"with_skill": {"1": "P"}})
    (folder / "eval-1" / "eval_metadata.json").write_text(content, encoding="utf-8")
    with pytest.raises(CompareError, match="eval-1"):
        read_sides(folder, folder, Options())


def test_skill_and_eval_id_cannot_run_together(tmp_path: Path) -> None:
    document = formats.skill_creator({"with_skill": {"u": "P"}, "without_skill": {"u": "P"}})
    document["runs"][0]["skill"] = "s/t"
    with pytest.raises(CompareError, match="skill must be a short text without a slash"):
        read_sides(formats.dump(tmp_path / "one.json", document), None, Options())
    # "s/u" alone would be the same name as the eval u of the skill s.
    slashed = formats.skill_creator({"with_skill": {"s/u": "P"}, "without_skill": {"s/u": "P"}})
    with pytest.raises(CompareError, match="without a slash"):
        read_sides(formats.dump(tmp_path / "slash.json", slashed), None, Options())
    document["runs"][0]["skill"] = "s"
    old, new = read_sides(formats.dump(tmp_path / "two.json", document), None, Options())
    assert (set(marks(old)), set(marks(new))) == ({"u"}, {"s/u"})
    document["runs"][0].update(skill=None, eval_id="x" * 201)
    with pytest.raises(CompareError, match="at most 200 letters"):
        read_sides(formats.dump(tmp_path / "long.json", document), None, Options())


def test_skill_creator_refusals(tmp_path: Path) -> None:
    empty = formats.dump(tmp_path / "empty.json", formats.skill_creator({}))
    with pytest.raises(CompareError, match=r"holds no graded run\. Its iteration folder"):
        read_sides(empty, None, Options())
    document = formats.skill_creator({"with_skill": {"1": "P"}, "without_skill": {"1": "P"}})
    document["runs"][0]["result"]["pass_rate"] = "91%"
    with pytest.raises(CompareError, match=r"runs\[0\]: pass_rate must be a number"):
        read_sides(formats.dump(tmp_path / "text.json", document), None, Options())
    with pytest.raises(CompareError, match="skill-creator gives a score per run"):
        read_sides(empty, None, Options(grade="pass"))


# --- SWE-bench


def test_swebench_lists(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    tests = {"a": "P", "b": "F", "c": "0", "d": "E", "e": "N", "f": "."}
    source = formats.dump(tmp_path / "report.json", formats.swebench(tests))
    side, _ = read_sides(source, source, Options())
    assert marks(side) == {"a": "P", "b": "F", "c": "F", "d": "E", "e": "N"}
    assert side.lists_all and side.listed == set(tests) and side.planned == 1
    data = answer(capsys, source, source)
    assert Counter(entry["why"] for entry in data["missing"]) == {
        "crashed": 2,
        "no grade": 2,
        "absent": 2,
    }
    short = formats.dump(tmp_path / "short.json", formats.swebench(tests, total=9))
    side, _ = read_sides(short, short, Options())
    assert not side.lists_all and side.listed == set(tests)
    assert "counts 9 instances and names 6" in side.notices[0]
    # A report without a total still names an instance that has no result.
    unsaid = {key: value for key, value in formats.swebench(tests).items() if "total" not in key}
    source = formats.dump(tmp_path / "unsaid.json", unsaid)
    assert "f" in read_sides(source, source, Options())[0].listed


def test_openhands_reports_rebuilt_from_the_public_table(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with (ROOT / "compare/fixture/coverage.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    mark = {"resolved": "P", "unresolved": "F", "unsubmitted": "."}
    files = [
        formats.dump(
            tmp_path / f"{month}.json",
            formats.swebench({row["task_id"]: mark[row[month]] for row in rows}),
        )
        for month in ("april", "june")
    ]
    data = answer(capsys, *files)
    alone, shared, undelivered = data["lines"]
    assert alone["counts"] == [[371, 452], [408, 500]]
    assert shared["counts"] == [[371, 452], [371, 452]] and data["moved"] == {"up": 18, "down": 18}
    assert undelivered["counts"] == [[371, 500], [408, 500]]
    assert Counter((m["side"], m["why"]) for m in data["missing"]) == {("old", "absent"): 48}
    assert data["main"]["answer"] == "cannot tell"
    assert data["main"]["change"] == pytest.approx([-2.2, 7.4])
    assert data["undelivered_as_fail"]["answer"] == "better"


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"schema_version": 1}, "only schema_version 2 is read"),
        ({"resolved_ids": None}, "counts resolved_instances and does not name them"),
        (
            {"resolved_ids": None, "resolved_instances": None},
            "needs resolved_ids and unresolved_ids",
        ),
        ({"submitted_ids": None, "submitted_instances": 3}, "submitted_instances differs"),
        ({"resolved_instances": 9}, "resolved_instances differs"),
        ({"unresolved_ids": ["a", "b"], "unresolved_instances": 2}, "in two lists"),
        ({"completed_ids": ["a"], "completed_instances": 1}, "completed_ids differs"),
        ({"submitted_ids": ["a"], "submitted_instances": 1}, "submitted_ids contradicts"),
        ({"total_instances": 1}, "total_instances is smaller"),
        ({"error_ids": ["x", "x"], "error_instances": 2}, "names an instance twice"),
        ({"error_ids": [3], "error_instances": 1}, "non-empty strings"),
        ({"error_ids": None, "error_instances": 1}, "counts error_instances and does not name"),
        ({"error_instances": "0"}, "error_instances must be a whole number"),
        ({"infra_failure_ids": ["a"]}, "infra_failure_ids names an instance that did not fail"),
        ({"infra_failure_ids": ["x"]}, "infra_failure_ids names an instance that did not fail"),
    ],
)
def test_swebench_refusals(change: dict[str, object], reason: str, tmp_path: Path) -> None:
    report = {**formats.swebench({"a": "P", "b": "F"}), **change}
    source = formats.dump(tmp_path / "report.json", report)
    with pytest.raises(CompareError, match=reason):
        read_sides(source, source, Options(fmt="swebench"))


# --- the readers that refuse incomplete files elsewhere


def test_a_partial_plugin_eval_with_uneven_runs(tmp_path: Path) -> None:
    tests = {"a": "PP", "b": "P", "c": ""}
    source = formats.dump(
        tmp_path / "eval.json", formats.plugin_eval({"with": tests}, partial=True)
    )
    side, _ = read_sides(source, source, Options())
    assert marks(side) == {"a": "PP", "b": "P"}
    # An eval that stopped early may not list the cases it never reached.
    assert not side.lists_all and side.listed == {"a", "b", "c"}
    assert "stopped early" in side.notices[0]
    whole = formats.dump(tmp_path / "whole.json", formats.plugin_eval({"with": tests}))
    assert read_sides(whole, whole, Options())[0].lists_all


def test_a_changed_plugin_case_is_a_different_check(tmp_path: Path) -> None:
    old = formats.dump(tmp_path / "old.json", formats.plugin_eval({"with": {"a": "P"}}))
    new = formats.dump(
        tmp_path / "new.json", formats.plugin_eval({"with": {"a": "P"}}, prompt="Do less")
    )
    first, second = read_sides(old, new, Options())
    assert checks(first) != checks(second)


def test_plugin_scores_when_asked_for(tmp_path: Path) -> None:
    document = formats.plugin_eval({"with": {"a": "F"}})
    document["cases"][0]["arms"]["with"][0]["score"] = 0.5
    source = formats.dump(tmp_path / "eval.json", document)
    assert marks(read_sides(source, source, Options(grade="score"))[0]) == {"a": "H"}
    assert marks(read_sides(source, source, Options())[0]) == {"a": "F"}


@pytest.mark.parametrize("status", ["cancelled", "error"])
def test_an_inspect_log_that_stopped_early(status: str, tmp_path: Path) -> None:
    source = formats.dump(
        tmp_path / "log.json", formats.inspect_log({"a": "PF", "b": "E.", "c": ".."}, status=status)
    )
    side, _ = read_sides(source, source, Options())
    assert marks(side) == {"a": "PF", "b": "E"}
    assert side.lists_all and side.listed == {"a", "b", "c"} and side.planned == 2


def test_different_inspect_scorers_cannot_be_compared(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    old = formats.dump(tmp_path / "old.json", formats.inspect_log({"a": "P"}))
    new = formats.dump(tmp_path / "new.json", formats.inspect_log({"a": "P"}, scorer="other"))
    assert compare(old, new) == 3
    assert "runs with a different task or check" in capsys.readouterr().err


def test_harbor_rewards_and_unfinished_trials(tmp_path: Path) -> None:
    job = formats.harbor_job(tmp_path / "job", {"a": "PHF", "b": "PU"})
    side, _ = read_sides(job, job, Options())
    # The unfinished trial comes first, because a later one may have replaced it.
    assert marks(side) == {"a": "PHF", "b": "EP"} and side.grade == "score"
    assert marks(read_sides(job, job, Options(grade="pass"))[0])["a"] == "PFF"


def test_real_harbor_job(tmp_path: Path) -> None:
    job = REAL / "harbor/2026-03-11__06-58-11"
    side, _ = read_sides(job, job, Options())
    assert len(side.runs) == 4 and checks(side).keys() == {"dna-insert", "query-optimize"}


def test_a_promptfoo_assertion_that_changed(tmp_path: Path) -> None:
    old = formats.dump(tmp_path / "old.json", formats.promptfoo({(0, "p"): {"a": "P"}}))
    new = formats.dump(
        tmp_path / "new.json", formats.promptfoo({(0, "p"): {"a": "P"}}, expected="no")
    )
    first, second = read_sides(old, new, Options())
    assert checks(first) != checks(second) and checks(first).keys() == checks(second).keys()


def test_one_waza_file_holds_the_skill_on_and_off(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = REAL / "waza/baseline-0.42.9.json"
    old, new = read_sides(source, None, Options())
    assert (old.name, new.name) == ("without", "with")
    assert marks(old) == {"bird-atlas": "PP", "late-fee": "FF", "river-maps": "FF"}
    assert marks(new) == {"bird-atlas": "PP", "late-fee": "FF", "river-maps": "PP"}
    assert checks(old) == checks(new) and old.planned == new.planned == 2
    # Each side of two files can be such an arm.
    with pytest.raises(CompareError, match=r"^OLD: the file holds these sides: 'without', 'with'"):
        read_sides(source, REAL / "waza/version-a.json", Options())
    first, second = read_sides(source, REAL / "waza/version-a.json", Options(old="with"))
    assert marks(first) == marks(second)
    assert compare(source, source, "--grade", "score") == 3
    assert "a Waza result gives pass or fail per run" in capsys.readouterr().err


def test_waza_files_name_what_is_missing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    side, _ = read_sides(REAL / "waza/shapes.json", REAL / "waza/shapes.json", Options())
    assert marks(side) == {
        "1-passes": "PP",
        "3-second-try": "PP",
        "4-agent-error": "EE",
        "5-check-error": "NN",
        "6-check-too-slow": "NN",
        "7-check-raises": "FF",
        "8-pattern-broken": "NN",
    }
    # The task whose hook failed has no run, and the file still names it.
    assert "2-hook-fails" in side.listed and not side.lists_all
    assert ["more than one try" in line for line in side.notices] == [True, False]
    assert ["a check raised an error" in line for line in side.notices] == [False, True]
    old, new = read_sides(REAL / "waza/stopped.json", None, Options())
    assert set(marks(old)) == {"bird-atlas", "late-fee"} and old.planned == 2
    assert "stopped early" in old.notices[0] and old.notices == new.notices
    data = answer(capsys, REAL / "waza/stopped.json")
    assert data["missing"] == [{"test": "river-maps", "side": "old", "why": "absent", "runs": 2}]


def test_a_changed_waza_check_is_a_different_check(tmp_path: Path) -> None:
    tests = {"a": "PP", "b": "PF"}
    old = formats.dump(tmp_path / "old.json", formats.waza(tests))
    new = formats.dump(tmp_path / "new.json", formats.waza(tests, changed=frozenset("b")))
    first, second = read_sides(old, new, Options())
    assert checks(first)["a"] == checks(second)["a"] and checks(first)["b"] != checks(second)["b"]


def test_inspect_options_do_not_apply_elsewhere(tmp_path: Path) -> None:
    source = jsonl(tmp_path / "rows.jsonl", {"a": "P"})
    with pytest.raises(CompareError, match="are for Inspect logs"):
        read_sides(source, source, Options(score="match"))


def test_unknown_files_say_how_to_go_on(tmp_path: Path) -> None:
    source = tmp_path / "file.json"
    for content, reason in (
        ("{}", "name its format with --from"),
        ("7", "name its format with --from"),
        ('{"results": 3}', "name its format with --from"),
        ("[]", "name its format with --from"),
        ('[{"task_id": "a", "outcome": "pass"}]', "one JSON list. Write one object per line"),
        ("<html>404</html>", "not readable JSON. It may be cut off, compressed or a web page"),
        ('{"runs": [', "not readable JSON"),
        (" ", "the file is empty"),
        ('{"n_total_trials": 3, "stats": {}}', "summary of a Harbor job. Give the folder"),
    ):
        source.write_text(content, encoding="utf-8")
        with pytest.raises(CompareError, match=re.escape(reason)):
            read_sides(source, source, Options())
    table = tmp_path / "results.tsv"
    table.write_text("task_id\toutcome\na\tpass\n", encoding="utf-8")
    with pytest.raises(CompareError, match="save the table as a CSV file with commas"):
        read_sides(table, table, Options())
    # The content decides. JSON lines are read whatever the file is called.
    table.write_text('{"task_id":"a","outcome":"pass"}\n' * 2, encoding="utf-8")
    assert detect(table) == "jsonl"
    folder = tmp_path / "folder"
    folder.mkdir()
    with pytest.raises(CompareError, match="neither a Harbor job nor a skill-creator iteration"):
        read_sides(folder, folder, Options())
    lines = tmp_path / "rows.txt"
    lines.write_text(json.dumps({"task_id": "a", "outcome": "pass"}) + "\n" * 2, encoding="utf-8")
    assert marks(read_sides(lines, lines, Options(fmt="jsonl"))[0]) == {"a": "P"}
