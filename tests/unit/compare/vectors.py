"""Whole input files on which the command and the website must give the same answer.

``python -m tests.unit.compare.vectors`` writes vectors.json from the command. The Python test
checks that the file is current, and compare/tests/second-opinion.test.mjs reads it in JavaScript.
"""

from __future__ import annotations

import contextlib
import io
import json
import random
import tempfile
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

from arci.cli import main
from tests.unit.compare import formats
from tests.unit.compare.helpers import named

ROOT = Path(__file__).parents[3]
VECTORS = Path(__file__).with_name("vectors.json")
PUBLIC = "research/compare-check/public/"
PLUGIN = "tests/unit/integrations/real/claude_plugin_eval/"
CHECKS = "tests/unit/integrations/real/plugin_eval_checks/"

Case = dict[str, Any]


def _rows(tests: Mapping[str, str], **more: object) -> str:
    outcomes = {"P": "pass", "F": "fail", "E": "error", "N": None}
    several = any(len(marks) > 1 for marks in tests.values())
    return "".join(
        json.dumps(
            {
                "task_id": name,
                "outcome": outcomes[mark],
                **({"round": number} if several else {}),
                **more,
            }
        )
        + "\n"
        for name, marks in tests.items()
        for number, mark in enumerate(marks, 1)
        if mark != "."
    )


def _jsonl(old: Mapping[str, str], new: Mapping[str, str]) -> list[dict[str, str]]:
    return [
        {"name": "old.jsonl", "text": _rows(old)},
        {"name": "new.jsonl", "text": _rows(new)},
    ]


def _json(*documents: object) -> list[dict[str, str]]:
    names = ("old.json", "new.json") if len(documents) == 2 else ("both.json",)
    return [
        {"name": name, "text": json.dumps(document)}
        for name, document in zip(names, documents, strict=True)
    ]


def _real(*paths: str) -> list[dict[str, str]]:
    return [{"path": path} for path in paths]


def cases() -> Iterator[Case]:
    def case(name: str, files: list[dict[str, str]], **options: Any) -> Case:
        return {"name": name, "files": files, "options": options}

    def pair(name: str, old: str, new: str, **options: Any) -> Case:
        return case(name, _jsonl(named(old), named(new)), **options)

    yield case(
        "the example",
        _real("src/arci/compare/example/old.jsonl", "src/arci/compare/example/new.jsonl"),
    )
    yield pair("better", "F" * 25 + "P" * 75, "P" * 25 + "F" * 5 + "P" * 70)
    yield pair("worse", "P" * 20 + "F" * 5, "F" * 24 + "E")
    yield pair("better whatever is missing", "F" * 30, "P" * 28 + "EN")
    yield pair("a small settled end", "F" * 9 + "P" * 51, "P" * 9 + "F" + "P" * 50)
    yield pair("ahead, but luck is left", "F" * 10 + "P" * 20, "P" * 26 + "EEEE")
    yield pair("behind, but luck is left", "P" * 26 + "EEEE", "F" * 10 + "P" * 20)
    yield pair("luck", "FFFFP" + "P" * 45, "PPPPF" + "P" * 45)
    yield pair("luck with a gap", "PPPFFFFFFF", "PPPPFFFFFE")
    yield pair("only losses", "PPPPPPPP", "FFPPPPPP")
    yield pair("too few tests", "PPF", "PPP")
    yield pair("one test", "F", "P")
    yield pair("nothing changed", "PFPFPFPF", "PFPFPFPF")
    yield pair("no judge at all", "NNNNNNNN", "NNNNNNNN")
    yield pair("never graded twice", "PPPPNNNN", "NNNNPPPP")
    yield pair("a crash NEW caused", "P" * 40 + "F" * 20, "P" * 10 + "E" * 30 + "F" * 20)
    yield pair("one crash", "PPPPPPFF", "PPPPPPFE")
    yield pair("both sides crash", "EEPPPPFF", "PPEEPPFF")
    yield case("absent tests", _jsonl(named("PPPPPPPPFF"), dict(list(named("P" * 10).items())[:6])))
    yield case("no name in both files", _jsonl({"suite/a": "P"}, {"a": "P"}))
    names = list(named("PPPPPPPP"))
    uneven = {name: "FP" if index else "P" for index, name in enumerate(names)}
    yield case("uneven runs", _jsonl(dict.fromkeys(names, "F"), uneven))
    yield case("uneven runs, one planned", _jsonl(dict.fromkeys(names, "F"), uneven), runs=[1, 1])
    yield case("uneven runs, one and two", _jsonl(dict.fromkeys(names, "F"), uneven), runs=[1, 2])
    thrice, gaps = (
        dict.fromkeys(names, "FFF"),
        {n: ("FP", "FPF")[i % 2] for i, n in enumerate(names)},
    )
    odd = {n: ("PF", "F")[i % 2] for i, n in enumerate(names)}
    yield case(
        "both uneven",
        _jsonl(
            {**odd, "t001": "E"},
            {n: odd[n][::-1] + "P" * (i % 3 == 0) for i, n in enumerate(names)},
        ),
    )
    yield case("three runs against one", _jsonl(thrice, dict.fromkeys(names, "F")))
    yield case("three runs with gaps", _jsonl(thrice, gaps))
    yield case("three runs with gaps, planned", _jsonl(thrice, gaps), runs=[3, 3])
    yield case("all rerun once", _jsonl(dict.fromkeys(names, "F"), dict.fromkeys(names, "FP")))
    yield case(
        "a gap in the runs",
        _jsonl(dict.fromkeys(names, "FF"), dict.fromkeys(names, "F.P")),
        runs=[2, 2],
    )
    chance = random.Random("vectors")
    several = [
        {f"t{index}": "".join(chance.choice("PPFFE") for _ in range(5)) for index in range(20)}
        for _ in range(2)
    ]
    yield case("five runs each", _jsonl(several[0], several[1]))
    plan = {"name": "plan.txt", "text": "\n".join([*names[:6], "gone", ""])}
    yield case("a plan", _jsonl(named("FFFFFFPP"), named("PPPPPPFF")), plan=plan)
    yield case(
        "a plan as a table",
        _jsonl(named("FFFFFFPP"), named("PPPPPPFF")),
        plan={"name": "plan.csv", "text": "task_id,owner\n" + "".join(f"{n},me\n" for n in names)},
    )
    yield case(
        "a plan that matches nothing",
        _jsonl(named("FF"), named("PP")),
        plan={"name": "plan.txt", "text": "other\n"},
    )
    result = _jsonl(named("FF"), named("PP"))
    yield case("a result as the plan", result, plan=dict(result[1]))

    def scores(*values: float | None) -> str:
        return "".join(
            json.dumps({"task_id": f"s{index}", "score": value}) + "\n"
            for index, value in enumerate(values)
        )

    yield case(
        "scores",
        [
            {"name": "old.jsonl", "text": scores(*(0.1 * (i % 7) for i in range(30)))},
            {"name": "new.jsonl", "text": scores(*(0.1 * (i % 7) + 0.25 for i in range(30)))},
        ],
    )
    yield case(
        "scores with gaps",
        [
            {"name": "old.jsonl", "text": scores(0.5, 0.25, 1, 0, 0.125, 0.75, None, 0.3)},
            {"name": "new.jsonl", "text": scores(0.75, 0.5, 1, 0.5, 0.5, 1, 0.2, None)},
        ],
    )
    both = "".join(
        json.dumps({"task_id": f"b{i}", "outcome": "pass" if i % 2 else "fail", "score": i / 10})
        + "\n"
        for i in range(8)
    )
    both_files = [{"name": f"{side}.jsonl", "text": both} for side in ("old", "new")]
    yield case("two grades, no choice", both_files)
    yield case("two grades, the pass", both_files, grade="pass")
    yield case("two grades, the score", both_files, grade="score")
    yield case(
        "pass against score",
        [
            {"name": "old.jsonl", "text": _rows({"a": "P"})},
            {"name": "new.jsonl", "text": scores(1)},
        ],
    )
    changed = "".join(
        json.dumps(
            {"task_id": f"c{i}", "outcome": "pass", "task_checksum": "v2" if i < 2 else "v1"}
        )
        + "\n"
        for i in range(9)
    )
    yield case(
        "two checks changed",
        [
            {"name": "old.jsonl", "text": changed.replace("v2", "v1")},
            {"name": "new.jsonl", "text": changed},
        ],
    )
    yield case(
        "a crash and a changed check",
        [
            {
                "name": f"{side}.jsonl",
                "text": _rows({**dict.fromkeys("abcde", mark)}, task_checksum="A")
                + _rows({"f": last}, task_checksum=check),
            }
            for side, mark, last, check in (("old", "F", "E", "A"), ("new", "P", "P", "B"))
        ],
    )
    yield case(
        "every check changed",
        [
            {"name": "old.jsonl", "text": changed.replace("v2", "v1").replace("v1", "v0")},
            {"name": "new.jsonl", "text": changed},
        ],
    )
    names = [f"m{i}" for i in range(7)]
    mixed = "".join(
        json.dumps(
            {"task_id": name, "round": n, "outcome": "fail", "task_checksum": "BA"[n % 2]}
            if name == "m6"
            else {"task_id": name, "round": n, "outcome": "fail"}
        )
        + "\n"
        for name in names
        for n in (1, 2)
    )
    yield case(
        "two checks on one side",
        [
            {"name": "old.jsonl", "text": mixed},
            {"name": "new.jsonl", "text": _rows(dict.fromkeys(names, "PP"))},
        ],
    )
    table = 'task_id,round,outcome\r\n"a, ""b""",1,pass\r\nc,1,\r\nd,1,error\r\n'
    yield case(
        "CSV with quotes and empty grades",
        [
            {"name": "old.csv", "text": table},
            {"name": "new.csv", "text": table.replace("pass", "fail")},
        ],
    )
    for name, text in {
        "CSV without task_id": "id,outcome\na,pass\n",
        "CSV with a short line": "task_id,outcome\na\n",
        "CSV with semicolons": "task_id;outcome\na;pass\n",
        "CSV with a grade under another name": "task_id,Outcome\na,pass\n",
        "a grade under another name": '{"task_id":"a","result":"pass"}\n',
        "a row that is not JSON": '{"task_id":"a","outcome":"pass"}\n{',
        "an unknown outcome": '{"task_id":"a","outcome":"ok"}\n',
        "a score above 1": '{"task_id":"a","score":1.5}\n',
        "a test twice": _rows({"a": "P"}) * 2,
        "a run twice": '{"task_id":"a","round":1,"outcome":"pass"}\n' * 2,
        "a key twice": '{"task_id":"a","task_id":"b","outcome":"pass"}\n',
        "a round on some rows": _rows({"a": "PP"}) + _rows({"b": "P"}),
        "round zero": '{"task_id":"a","round":0,"outcome":"pass"}\n',
        "an empty file": " \n",
        "an outcome that is not a text": '{"task_id":"a","outcome":false}\n',
    }.items():
        suffix = "csv" if name.startswith("CSV") else "jsonl"
        yield case(name, [{"name": f"{side}.{suffix}", "text": text} for side in ("old", "new")])
    yield case(
        "names that need care",
        _jsonl(
            {"é": "P", "z": "F", "\U0001f600": "F", "\uffee": "F", "it's": "F", 'a"b': "F"},
            {"é": "P", "z": "P", "\U0001f600": "P", "\uffee": "E", "it's": "P", 'a"b': "P"},
        ),
    )

    yield case("skill-creator, public file 1", _real(PUBLIC + "jvm-skills.json"))
    yield case("skill-creator, public file 2", _real(PUBLIC + "paperswithcode.json"))
    yield case("skill-creator without a graded run", _real(PUBLIC + "e-stack.json"))
    tests = {str(index): "PFH"[index % 3] for index in range(9)}
    better = dict.fromkeys(tests, "P")
    document = formats.skill_creator({"old_skill": tests, "new_skill": better})
    yield case("skill-creator, two versions", _json(document))
    document = formats.skill_creator({"mpx": tests, "plain": better})
    yield case("skill-creator, unknown sides", _json(document))
    pairs = {"without_skill": tests, "with_skill": better, "old_skill": better, "new_skill": tests}
    yield case("skill-creator, two pairs of sides", _json(formats.skill_creator(pairs)))
    yield case("skill-creator, named sides", _json(document), old="mpx", new="plain")
    document = formats.skill_creator(
        {"without_skill": tests, "with_skill": better}, {"with_skill/3": ["one", "easier", "check"]}
    )
    yield case("skill-creator, a changed check", _json(document))
    document = formats.skill_creator(
        {"without_skill": dict.fromkeys(tests, "PFP"), "with_skill": {**better, "4": "P.P"}}
    )
    yield case("skill-creator, uneven runs", _json(document))
    # Python writes NaN where nothing was graded, and the file is still readable.
    document = formats.skill_creator({"without_skill": tests, "with_skill": better})
    document["runs"][0]["result"]["pass_rate"] = float("nan")
    document["run_summary"] = {"with_skill": {"pass_rate": {"stddev": float("nan")}}}
    yield case("skill-creator with NaN", _json(document))
    first = formats.skill_creator({"with_skill": tests, "without_skill": tests})
    second = formats.skill_creator({"with_skill": better, "without_skill": tests})
    yield case("two benchmarks, no choice", _json(first, second))
    yield case("two benchmarks", _json(first, second), old="with_skill", new="with_skill")

    yield case("plugin eval, with and without", _real(PLUGIN + "v1-withwithout.json"))
    yield case("plugin eval, two versions", _real(PLUGIN + "v1-r3.json", PLUGIN + "v3-r3.json"))
    yield case("plugin eval, three runs", _real(PLUGIN + "v1-runs3.json", PLUGIN + "v1-runs3.json"))
    crashed = "tests/unit/integrations/real/plugin_eval_crashed/config-refused.json"
    yield case("plugin eval that crashed", _real(crashed, crashed))
    arms = {"without": named("FFFFFFFFPP"), "with": named("PPPPPPPPNE")}
    short = formats.plugin_eval(arms)
    yield case("plugin eval that lost a case", _json({**short, "cases": short["cases"][1:]}))
    yield case("plugin eval, a judge down", _json(formats.plugin_eval(arms)))
    yield case("plugin eval that stopped early", _json(formats.plugin_eval(arms, partial=True)))
    changed_case = [
        formats.plugin_eval({"with": named(marks)}, changed=frozenset(names))
        for marks, names in (("FFFFFFFF", ()), ("PPPPPPPP", ("t000",)))
    ]
    yield case("plugin eval, a changed case", _json(*changed_case))
    # 1/3 and 2/3 as files write them: their average is not exactly 1/2, and nothing moved.
    thirds = [
        {
            "name": name,
            "text": "".join(
                json.dumps({"task_id": test, "score": score, "round": number}) + "\n"
                for test in names
                for number, score in enumerate(scores, 1)
            ),
        }
        for name, scores in (
            ("old.jsonl", (0.3333333333333333, 0.6666666666666666)),
            ("new.jsonl", (0.5, 0.5)),
        )
    ]
    yield case("scores with rounded thirds", thirds)
    for version in ("2.1.322", "2.1.358"):
        both = CHECKS + f"{version}-with-without.json"
        yield case(f"plugin eval, a check of the skill, {version}", _real(both))
        yield case(
            f"plugin eval, a check of the skill in files of two kinds, {version}",
            _real(CHECKS + f"{version}-none.json", both),
            new="with",
        )
    # The second check fails everywhere. It counts in the one file and not in the other, so the
    # files hold grades of different things, whatever the plugin did (record 0056).
    skill = {"type": "tool_used", "config": {"tool": "Skill"}}
    calls = {"type": "regex", "config": {"target": "mock_calls", "pattern": "x"}}
    half = {"without": named("F" * 6 + "P" * 6), "with": named("P" * 12)}
    alone = {"with": half["with"]}
    left_out = formats.plugin_eval(half, beside=skill, left_out=True)
    yield case("plugin eval, a check of the skill left out", _json(left_out))
    yield case(
        "plugin eval, a check of the skill counts in one file",
        _json(formats.plugin_eval(alone, beside=skill), left_out),
        new="with",
    )
    counted = formats.plugin_eval(half, beside=calls)
    dropped = formats.plugin_eval(half, beside=calls, left_out=True)
    yield case("plugin eval, mocked calls left out", _json(dropped))
    yield case("plugin eval, mocked calls counted", _json(counted))
    yield case(
        "plugin eval, mocked calls count in one file",
        _json(counted, dropped),
        old="with",
        new="with",
    )
    edited = json.loads(json.dumps(counted))
    edited["cases"][0]["arms"]["with"][0]["graders"][1]["scored"] = False
    yield case("plugin eval, mocked calls count in one run", _json(edited))
    # NEW asks for something else in 12 cases, and all runs of these cases crashed. Nobody can know
    # if the second check would have counted there, but the cases changed.
    failed, rest = named("F" * 30), named("E" * 12 + "P" * 18)
    crashed = formats.plugin_eval(
        {"without": rest, "with": rest},
        beside=calls,
        left_out=True,
        changed=frozenset(list(rest)[:12]),
    )
    before = formats.plugin_eval({"without": failed, "with": failed}, beside=calls, left_out=True)
    yield case(
        "plugin eval, mocked calls in changed cases that crashed",
        _json(before, crashed),
        old="with",
        new="with",
    )
    # Without an active mock, Claude Code asks no judge and writes a fail without votes.
    idle = formats.plugin_eval(
        half, beside={"type": "llm", "config": {"focus": "mock_calls", "criteria": "x"}}
    )
    for one in idle["cases"]:
        for run in (*one["arms"]["without"], *one["arms"]["with"]):
            run["graders"][1]["explanation"] = "no mock stand-ins were active in this run"
    yield case("plugin eval, a judge of mocked calls and no mock", _json(idle))

    yield case(
        "SWE-bench, five errors", _real(PUBLIC + "david-share.json", PUBLIC + "david-share.json")
    )
    yield case(
        "SWE-bench, empty patches", _real(PUBLIC + "metaharness.json", PUBLIC + "metaharness.json")
    )
    reports = [formats.swebench(named(marks)) for marks in ("PPPPPPFF0E.N....", "PPPPPPPPPPPPPPFF")]
    yield case("SWE-bench, every list", _json(*reports))
    yield case("SWE-bench, unnamed tests", _json({**reports[0], "total_instances": 20}, reports[1]))
    yield case(
        "SWE-bench, a count that differs",
        _json({**reports[0], "resolved_instances": 1}, reports[1]),
    )
    yield case(
        "SWE-bench, a failure that did not fail",
        _json({**reports[0], "infra_failure_ids": ["t000"]}, reports[1]),
    )
    yield case(
        "SWE-bench against rows with uneven runs",
        [
            {"name": "old.json", "text": json.dumps(reports[1])},
            {"name": "new.jsonl", "text": _rows({**named("PPPPPPFF"), "t001": "FP"})},
        ],
    )
    listed = {"name": "plan.txt", "text": "\n".join(list(named("P" * 16))[:7])}
    yield case("SWE-bench with a plan", _json(*reports), plan=listed)
    yield case("a list of rows", _json([{"task_id": "a", "outcome": "pass"}], []))
    broken = {"name": "old.json", "text": "<html>404</html>"}
    yield case("a web page", [broken, {**broken, "name": "new.json"}])
    yield case("a spreadsheet", [{**broken, "name": f"{side}.tsv"} for side in ("old", "new")])
    yield case("a file of no known kind", _json({"a": 1}, {"a": 1}))
    yield case("one file with one side", _json(reports[0]))
    yield case("one file with one named side", _json(formats.plugin_eval({"with": arms["with"]})))


def answer(case: Case) -> Case:
    """The command's document without its version and digests, or the reason it refuses."""
    options = case["options"]
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)

        def place(file: Mapping[str, str]) -> str:
            if "path" in file:
                return str(ROOT / file["path"])
            path = folder / file["name"]
            path.write_bytes(file["text"].encode("utf-8"))
            return str(path)

        arguments = [place(file) for file in case["files"]]
        for option in ("grade", "old", "new"):
            if option in options:
                arguments += [f"--{option}", options[option]]
        if "runs" in options:
            arguments += ["--runs", ",".join(map(str, options["runs"]))]
        if "plan" in options:
            arguments += ["--plan", place(options["plan"])]
        shown, refused = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(shown), contextlib.redirect_stderr(refused):
            code = main(["compare", *arguments, "--json", "-"])
    if code:
        return {**case, "refusal": refused.getvalue().removeprefix("error: ").rstrip("\n")}
    document = json.loads(shown.getvalue())
    del document["arci_version"], document["old"]["sha256"], document["new"]["sha256"]
    return {**case, "document": document}


def build() -> str:
    lines = ",\n".join(json.dumps(answer(case), ensure_ascii=False) for case in cases())
    return "[\n" + lines + "\n]\n"


if __name__ == "__main__":
    VECTORS.write_text(build(), encoding="utf-8", newline="\n")
