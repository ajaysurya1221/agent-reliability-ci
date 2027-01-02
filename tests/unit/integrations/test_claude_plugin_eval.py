"""ADR 0022 items 1-4 and 9. Only the saved exports are real launches."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

import pytest

from arci.cli import main
from arci.importers import claude_plugin_eval as reader

REAL = Path(__file__).with_name("real") / "claude_plugin_eval"
TASKS = (
    "block-big-drop",
    "block-close",
    "inconclusive-cap",
    "inconclusive-few",
    "pass-equal",
    "pass-small-gap",
)
SINGLE = {
    f"v{v}-r{r}": ("PPPPPP" if v < 3 else "PPFFFP" if r == 3 else "PPFFPP")
    for v in (1, 2, 3)
    for r in (1, 2, 3)
}


def document(name: str = "v1-r1") -> dict[str, Any]:
    return json.loads((REAL / f"{name}.json").read_bytes())


def convert(src: Path, dst: Path, *args: str) -> int:
    return main(["convert", "--from", "claude-plugin-eval", str(src), "--out", str(dst), *args])


@pytest.mark.parametrize(
    ("name", "arm", "pinned"),
    [
        *((name, "with", marks) for name, marks in SINGLE.items()),
        ("v1-runs3", "with", "P" * 18),
        ("v1-withwithout", "with", "PPPPPP"),
        ("v1-withwithout", "without", "FFFFFF"),
    ],
)
def test_a1_a4_real_recount_and_positions(
    name: str, arm: str, pinned: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    src = REAL / f"{name}.json"
    repeat = 3 if name == "v1-runs3" else 1
    expected = [
        (task, i if repeat > 1 else None, "pass" if mark == "P" else "fail")
        for (task, i), mark in zip(
            ((t, i) for t in TASKS for i in range(1, repeat + 1)), pinned, strict=True
        )
    ]
    recount = []
    for case in document(name)["cases"]:
        for i, run in enumerate(case["arms"][arm], 1):
            assert run["error"] is None and "aborted" not in run and not run["skippedPaidGraders"]
            graders = [g for g in run["graders"] if g["scored"]]
            assert graders and all(
                not g["explanation"].startswith("grader threw:") for g in graders
            )
            assert all(
                (sum(g["judgeVotes"]) >= 2) == g["passed"] for g in graders if "judgeVotes" in g
            )
            recount.append(
                (
                    case["name"],
                    i if repeat > 1 else None,
                    "pass" if all(g["passed"] for g in graders) else "fail",
                )
            )
    assert recount == expected
    digest = hashlib.sha256(src.read_bytes()).hexdigest()
    outputs = []
    for n in (1, 2):
        out = tmp_path / f"{n}.jsonl"
        assert convert(src, out, "--arm", arm) == 0
        outputs.append(out.read_bytes())
    assert outputs[0] == outputs[1]
    rows = [json.loads(line) for line in outputs[0].splitlines()]
    assert rows == [
        dict(
            task_id=t,
            outcome=o,
            source_sha256=digest,
            reader="claude-plugin-eval/1",
            **({} if r is None else {"round": r}),
        )
        for t, r, o in expected
    ]
    report = capsys.readouterr().out
    assert "These are existing results: use arci verdict-rule" in report
    if name == "v1-withwithout":
        assert "one run of claude plugin eval" in report and "by case and run position" in report


def test_a3_golden(tmp_path: Path) -> None:
    source = REAL / "v1-r1.json"
    out = tmp_path / "golden.jsonl"
    assert convert(source, out) == 0
    assert out.read_bytes() == b"".join(
        b'{"outcome":"pass","reader":"claude-plugin-eval/1","source_sha256":'
        b'"274054f0bdcde397175ff1c075b3630a0a50ae8e09874fb4beae345cc30e7f3d","task_id":"'
        + task.encode()
        + b'"}\n'
        for task in TASKS
    )


# Each mutation changes one field in a real export. Paths are relative to the
# indicated case or run where possible so the refusal being exercised is visible.
@pytest.mark.parametrize(
    ("path", "value", "reason"),
    [
        ("schemaVersion", 2, "schemaVersion"),
        ("schemaVersion", True, "schemaVersion"),
        ("partial", True, "partial"),
        ("partial", 0, "partial"),
        ("claudeVersion", "", "claudeVersion"),
        ("startedAt", "", "startedAt"),
        ("suite", [], "suite"),
        ("suite/threshold", False, "suite.threshold"),
        ("suite/plugins", {}, "suite.plugins"),
        ("suite/plugins", [{}, {}], "exactly one"),
        ("suite/plugins/0", [], "plugin"),
        ("suite/plugins/0/name", "", "plugin name"),
        *(
            ("suite/plugins/0/problem", p, p)
            for p in ("manifest_invalid", "disabled_by_default", "will_not_load")
        ),
        ("cases", [], "empty"),
        ("cases", {}, "list"),
        ("cases/0", [], "case"),
        ("case/name", "", "case name"),
        ("case/name", "block-close", "duplicate case"),
        ("case/arms", [], "arms"),
        ("case/arms/with", [], "empty"),
        ("case/arms/with", None, "with arm"),
        ("case/arms/with/0", 0, "run"),
        ("case/graders", False, "case.graders"),
        ("case/graders/0", None, "definition"),
        ("case/graders/0/name", 2, "grader name"),
        ("case/graders/1/name", "do-not-merge", "duplicate grader definition"),
        ("case/graders/0/type", 0, "grader type"),
        ("case/graders/0/config", [], "grader config"),
        ("case/graders/0/weight", False, "grader weight"),
        ("case/graders/0/graderMarkdown", False, "graderMarkdown"),
        ("run/error", False, "error must"),
        ("run/skippedPaidGraders", 1, "skippedPaidGraders"),
        ("run/aborted", None, "aborted must"),
        *(
            ("run/aborted", {**dict(server="s", tool="t", reason="r"), k: False}, f"aborted.{k}")
            for k in ("server", "tool", "reason")
        ),
        ("run/passed", 1, "passed must"),
        ("run/passed", False, "contradicts scored"),
        ("run/graders", None, "run.graders"),
        ("run/graders", [], "missing grader"),
        ("run/graders/0", None, "grader result"),
        ("grade/name", 1, "grader name"),
        ("grade/name", "other", "unknown or duplicate"),
        ("grade/name", "verdict-first", "duplicate"),
        ("grade/passed", "true", "passed must"),
        ("grade/scored", 0, "scored must"),
        ("grade/scored", False, "eligibility"),
        ("grade/weight", 7, "weight differs"),
        ("grade/explanation", None, "explanation"),
        ("grade/judgeVotes", None, "judgeVotes"),
        ("grade/judgeVotes", [True, False, 1], "booleans"),
        ("grade/withOnly", 1, "withOnly"),
        ("run/startedAt", None, "run.startedAt"),
        ("run/tracePath", "", "run.tracePath"),
        ("aggregates/casesTotal", 5, "casesTotal"),
        ("aggregates/casesTotal", 6.0, "casesTotal"),
        ("cases/4/arms/with/0/graders/0/judgeVotes", [], "three judgeVotes"),
    ],
)
def test_a2_a4_synthetic_field_refusal(
    path: str, value: Any, reason: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    doc = document()
    case = doc["cases"][0]
    run = case["arms"]["with"][0]
    roots = {"case": case, "run": run, "grade": run["graders"][0]}
    keys = path.split("/")
    target: Any = roots[keys.pop(0)] if keys[0] in roots else doc
    for k in keys[:-1]:
        target = target[int(k) if isinstance(target, list) else k]
    target[int(keys[-1]) if isinstance(target, list) else keys[-1]] = value
    refusal(tmp_path, json.dumps(doc).encode(), reason, capsys)


def refusal(
    tmp_path: Path, raw: bytes, reason: str, capsys: pytest.CaptureFixture[str], *args: str
) -> None:
    src = tmp_path / "synthetic.json"
    src.write_bytes(raw)
    assert convert(src, tmp_path / "refused.jsonl", *args) == 3
    assert reason in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == [src]


@pytest.mark.parametrize(
    ("edit", "reason"),
    [
        ("duplicate key", "duplicate JSON key"),
        ("surrogate", "lone surrogate"),
        ("encoding", "UTF-8"),
        ("root", "input must"),
        ("nonfinite", "non-finite"),
        ("unequal", "unequal run counts"),
        ("missing votes", "three judgeVotes"),
        ("missing definition field", "missing case definition field promptMarkdown"),
        ("missing arm", "with arm"),
        ("missing error", "error must"),
        ("bad json", "UTF-8 JSON"),
        ("nesting", "nesting"),
    ],
)
def test_a2_synthetic_structure_refusal(
    edit: str, reason: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    doc = document()
    case = doc["cases"][0]
    match edit:
        case "duplicate key":
            raw = b'{"partial":false,' + json.dumps(doc).encode()[1:]
        case "surrogate":
            doc["extra"] = "\ud800"
            raw = json.dumps(doc).encode()
        case "encoding":
            raw = b"\xff"
        case "root":
            raw = b"[]"
        case "nonfinite":
            doc["extra"] = float("inf")
            raw = json.dumps(doc).encode()
        case "bad json":
            raw = json.dumps(doc).encode()[:-1]
        case "nesting":
            raw = b"[" * 30000 + b"]" * 30000
        case _:
            if edit == "unequal":
                case["arms"]["with"] *= 2
            if edit == "missing votes":
                del doc["cases"][4]["arms"]["with"][0]["graders"][0]["judgeVotes"]
            if edit == "missing definition field":
                del case["promptMarkdown"]
            if edit == "missing arm":
                del case["arms"]["with"]
            if edit == "missing error":
                del case["arms"]["with"][0]["error"]
            raw = json.dumps(doc).encode()
    refusal(tmp_path, raw, reason, capsys)


@pytest.mark.parametrize(
    ("edit", "expected"),
    [
        ("error", "error"),
        ("aborted", "error"),
        ("skipped", "error"),
        ("exception", "error"),
        ("disagree", "error"),
        ("majority fail", "fail"),
        ("unscored", "pass"),
        ("none scored", "error"),
        ("baseline", "pass"),
    ],
)
def test_a2_synthetic_outcomes(edit: str, expected: str, tmp_path: Path) -> None:
    doc = document("v1-withwithout")
    arm = "without" if edit in ("unscored", "none scored") else "with"
    case = doc["cases"][4]
    run = case["arms"][arm][0]
    judge, regex = run["graders"]
    run["score"] = 13  # Scores never decide a row.
    if edit == "error":
        run["error"] = ""
    if edit == "aborted":
        run["aborted"] = dict(server="s", tool="t", reason="r")
    if edit in ("skipped", "exception"):
        del judge["judgeVotes"]
        if edit == "skipped":
            run["skippedPaidGraders"] = True
        else:
            judge.update(passed=False, explanation="grader threw: judge call unavailable")
    if edit in ("disagree", "majority fail"):
        judge["judgeVotes"] = [False, True, False]
        if edit == "majority fail":
            run["passed"] = judge["passed"] = False
    if edit == "unscored":
        case["graders"][0]["arm"] = "with-only"
        judge.update(withOnly=True, scored=False, passed=False)
        regex["passed"] = run["passed"] = True
    if edit == "none scored":
        case["graders"][0]["config"] = {"focus": "mock_calls"}
        case["graders"][1]["config"] = {"target": "mock_calls"}
        for results in (run["graders"], case["arms"]["with"][0]["graders"]):
            for grader in results:
                grader.update(withOnly=True, scored=False, passed=True)
        run["passed"] = True
    if edit == "baseline":
        case["graders"][0]["type"] = "baseline"
    src, out = tmp_path / "synthetic.json", tmp_path / "converted.jsonl"
    src.write_text(json.dumps(doc))
    assert convert(src, out, "--arm", arm) == 0
    assert json.loads(out.read_bytes().splitlines()[4])["outcome"] == expected


@pytest.mark.parametrize(
    ("name", "args", "reason"),
    [
        ("v1-withwithout", [], "--arm"),
        ("v1-r1", ["--arm", "without"], "without arm"),
        ("v1-r1", ["--arm", "other"], "invalid choice"),
        ("v1-r1", ["--prompt", "0"], "--prompt"),
        ("v1-r1", ["--provider", "x"], "--provider"),
    ],
)
def test_a4_selectors(
    name: str, args: list[str], reason: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert convert(REAL / f"{name}.json", tmp_path / "new.jsonl", *args) == 3
    assert reason in capsys.readouterr().err
    assert not list(tmp_path.iterdir())


def test_a4_promptfoo_rejects_arm(tmp_path: Path) -> None:
    assert (
        main(
            [
                "convert",
                "--from",
                "promptfoo",
                str(REAL.parent / "promptfoo/words-single.json"),
                "--arm",
                "with",
                "--out",
                str(tmp_path / "new.jsonl"),
            ]
        )
        == 3
    )
    assert not list(tmp_path.iterdir())


def test_version_problem_and_digest(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    doc = document()
    doc["claudeVersion"] = "future\nversion"
    doc["suite"]["plugins"][0].update(problem="identity_unverified", version=2)
    doc["cases"][0]["graders"][0]["futureField"] = True
    src = tmp_path / "synthetic.json"
    src.write_text(json.dumps(doc))
    result = reader.read(src.read_bytes())
    assert result.plugin == ("verdict-explainer", None)
    assert result.case_digests == reader.read((REAL / "v1-r1.json").read_bytes()).case_digests
    assert convert(src, tmp_path / "rows.jsonl") == 0
    report = capsys.readouterr().out
    assert "identity_unverified" in report and report.count("was not tested") == 1


def test_a9_real_exports_are_scrubbed_and_prompts_match_examples() -> None:
    assert {p.stem for p in REAL.glob("*.json")} == {
        *SINGLE,
        "v1-runs3",
        "v1-withwithout",
        "threshold-one",
    }
    for src in REAL.glob("*.json"):
        raw = src.read_text()
        assert not re.search(
            r"/Users/|-Users-|/home/|scratchpad|\bajay\b|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", raw, re.I
        )
        doc = json.loads(raw)
        suite = doc["suite"]
        folder = suite["root"]
        assert re.fullmatch(r"verdict-explainer-v[123]", folder)
        assert [p["path"] for p in suite["plugins"]] == [folder]
        for case in doc["cases"]:
            prompt = REAL / "plugins" / folder / case["dir"] / "prompt.md"
            assert case["promptMarkdown"] == prompt.read_text().split("---", 2)[2].strip()
            for runs in case["arms"].values():
                for run in runs:
                    trace = run["tracePath"]
                    assert re.fullmatch(r"trace://[0-9a-f]{16}", trace)
        assert "/private/tmp/" not in raw and "trace.jsonl" not in raw


def test_duplicate_run_identity() -> None:
    doc = document("v1-runs3")
    first, second = doc["cases"][0]["arms"]["with"][:2]
    first["tracePath"], second["tracePath"] = "/private/var/e/out", "/var/./e/out"
    with pytest.raises(reader.PluginEvalError, match="tracePath"):
        reader.read(json.dumps(doc))


@pytest.mark.parametrize("stamp", ["yesterday", "2030-01-01T12:00:00", "2030-01-01"])
def test_ambiguous_run_time(stamp: str) -> None:
    doc = document()
    doc["cases"][0]["arms"]["with"][0]["startedAt"] = stamp
    with pytest.raises(reader.PluginEvalError, match="startedAt"):
        reader.read(json.dumps(doc))


def test_self_excluding_result() -> None:
    doc = document("v1-withwithout")
    run = doc["cases"][4]["arms"]["without"][0]
    run["graders"][0].update(withOnly=True, scored=False)
    run["passed"] = run["graders"][1]["passed"]
    with pytest.raises(reader.PluginEvalError, match="eligibility"):
        reader.read(json.dumps(doc), arm="without")


@pytest.mark.parametrize("both", [False, True])
def test_exact_weight(both: bool) -> None:
    doc = document()
    grader = doc["cases"][0]["graders"][0]
    original = reader.read(json.dumps(doc)).case_digests
    grader["weight"] = "WEIGHT"
    if both:
        doc["cases"][0]["arms"]["with"][0]["graders"][0]["weight"] = "WEIGHT"
    raw = json.dumps(doc).replace('"WEIGHT"', "1.0000000000000001")
    if both:
        assert reader.read(raw).case_digests != original
        assert (
            reader.read(raw).case_digests
            != reader.read(raw.replace("00001", "0000101")).case_digests
        )
    else:
        with pytest.raises(reader.PluginEvalError, match="weight"):
            reader.read(raw)


def test_fixture_trace_identifiers() -> None:
    for path in REAL.glob("*.json"):
        raw = path.read_text()
        assert all(fragment not in raw for fragment in ("/private/", "/tmp/", "/var/"))
        for case in json.loads(raw)["cases"]:
            for runs in case["arms"].values():
                assert all(re.fullmatch(r"trace://[0-9a-f]{16}", run["tracePath"]) for run in runs)


def test_example_margin_and_fresh_campaign() -> None:
    examples = REAL.parents[4] / "examples/plugin_eval"
    for version in (1, 2, 3):
        plugin = examples / f"verdict-explainer-v{version}"
        skill = (plugin / "skills/verdict-explainer/SKILL.md").read_text()
        for text in (
            skill,
            *(p.read_text() for p in plugin.glob("evals/pass-*/graders/no-better-claim.md")),
        ):
            assert "strictly below the agreed margin" in text
        if version < 3:
            assert "fresh campaign" in skill and "arci plan change" in skill


def test_scrub_every_trace_path(tmp_path: Path) -> None:
    from tests.unit.integrations.real.claude_plugin_eval.scrub import scrub

    original = "/var/export/trace"
    source, output = tmp_path / "raw.json", tmp_path / "scrubbed.json"
    doc = document()
    doc["extra"] = [{"tracePath": original}]
    doc["cases"][0]["arms"]["with"][0]["tracePath"] = original
    source.write_text(json.dumps(doc))
    scrub(source, output)
    result = json.loads(output.read_bytes())
    expected = "trace://" + hashlib.sha256(original.encode()).hexdigest()[:16]
    assert (
        result["extra"][0]["tracePath"]
        == result["cases"][0]["arms"]["with"][0]["tracePath"]
        == expected
    )


@pytest.mark.parametrize(
    "stamp",
    [
        "2030-01-02T12.5Z",
        "2030-01-02T12:30.5Z",
        "20300102T123045Z",
        "2030-W01-3T12:30:45Z",
        "2030-01-02 12:30:45Z",
        "2030-01-02t12:30:45+05:60",
        "2030-01-02t12:30:45-00:00:60",
    ],
)
def test_fx2_full_timestamp(stamp: str) -> None:
    doc = document()
    doc["startedAt"] = "2030-01-02t12:30:45.123456789+05:30:15"
    valid = reader.read(json.dumps(doc))
    doc["startedAt"] = "2030-01-02T07:00:30.123456789z"
    assert reader.read(json.dumps(doc)).started_at == valid.started_at
    doc["startedAt"] = stamp
    with pytest.raises(reader.PluginEvalError, match="startedAt"):
        reader.read(json.dumps(doc))


@pytest.mark.parametrize("alias", ["double-slash", "symlink"])
def test_fx2_trace_alias(tmp_path: Path, alias: str) -> None:
    doc = document()
    link = tmp_path / "alias"
    link.symlink_to(tmp_path, target_is_directory=True)
    paths = (
        ("/tmp/run", "//tmp/run")
        if alias == "double-slash"
        else (str(tmp_path / "run"), str(link / "run"))
    )
    for case, path in zip(doc["cases"][:2], paths, strict=True):
        case["arms"]["with"][0]["tracePath"] = path
    with pytest.raises(reader.PluginEvalError, match="tracePath"):
        reader.read(json.dumps(doc))


def test_arm_in_the_config_counts() -> None:
    """Claude Code writes the `arm` of a check into its `config` and nowhere else (record 0056)."""
    doc = document("v1-withwithout")
    case = next(c for c in doc["cases"] if c["name"] == "block-close")
    run = case["arms"]["without"][0]
    grade = next(g for g in run["graders"] if not g["passed"])
    definition = next(g for g in case["graders"] if g["name"] == grade["name"])
    grade.update(withOnly=True, scored=False)
    run["passed"] = True
    with pytest.raises(reader.PluginEvalError, match="eligibility"):
        reader.read(json.dumps(doc), arm="without")
    definition["config"]["arm"] = "with-only"
    rows = reader.read(json.dumps(doc), arm="without").rows
    assert next(row.outcome for row in rows if row.task_id == "block-close") == "pass"


def test_fx2_decimal_digest() -> None:
    doc = document()
    case = doc["cases"][0]
    case["graders"][0]["weight"] = case["arms"]["with"][0]["graders"][0]["weight"] = "WEIGHT"
    source = json.dumps(doc)

    def digest(token: str) -> str:
        return reader.read(source.replace('"WEIGHT"', token)).case_digests[case["name"]]

    assert digest("1") == digest("1.0") == digest("1.00")
    assert digest("100") == digest("1e2")
    assert digest("0") == digest("-0.0")
    number = "1." + "0" * 48 + "1"
    assert digest(number + "0") == digest(number) != digest(number + "1")


@pytest.mark.parametrize("missing", ["arm", "case", "position"])
def test_fx2_unpaired_notice(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], missing: str
) -> None:
    doc = document("v1-withwithout")
    first = doc["cases"][0]["arms"]
    if missing == "arm":
        for case in doc["cases"]:
            del case["arms"]["with"]
    elif missing == "case":
        del first["with"]
    else:
        extra = dict(first["with"][0], startedAt="2030-01-02T00:00:00Z", tracePath="trace://extra")
        first["with"].append(extra)
    src = tmp_path / "unpaired.json"
    src.write_text(json.dumps(doc))
    code = convert(src, tmp_path / "rows.jsonl", "--arm", "without")
    if missing == "position":
        assert code == 0
        assert "Both arms come from one run" not in capsys.readouterr().out
    else:
        assert code == 3
        assert "ablation" in capsys.readouterr().err


def test_fx2_example_final_round() -> None:
    for version in (1, 2, 3):
        plugin = REAL.parents[4] / "examples/plugin_eval" / f"verdict-explainer-v{version}"
        lines = (plugin / "evals/inconclusive-few/prompt.md").read_text().splitlines()
        assert "rounds evaluated: 9" in lines and "cap: 9 rounds" in lines


def test_fx2_digest_decimal_context() -> None:
    from decimal import localcontext

    doc = document()
    case = doc["cases"][0]
    case["graders"][0]["weight"] = case["arms"]["with"][0]["graders"][0]["weight"] = "TOKEN"
    source = json.dumps(doc)
    with localcontext() as context:
        context.capitals = 0
        small, padded, smaller = (
            reader.read(source.replace('"TOKEN"', value)).case_digests
            for value in ("1e-10", "1.0e-10", "1e-100")
        )
    assert small == padded and small != smaller


@pytest.mark.parametrize("relative", [True, False], ids=["relative", "casefold"])
def test_fx3_trace_paths(relative: bool) -> None:
    doc = document()
    first, second = [c["arms"]["with"][0] for c in doc["cases"][:2]]
    first["tracePath"] = "/private/tmp/fx3/Straße"
    second["tracePath"] = "./a-trace" if relative else "/tmp/fx3/STRASSE"
    with pytest.raises(reader.PluginEvalError, match="absolute" if relative else "repeated"):
        reader.read(json.dumps(doc))


@pytest.mark.parametrize("inventory", ["without-only", "without-empty", "both-declared-none"])
def test_fx3_arm_inventory(inventory: str) -> None:
    doc = document("v1-withwithout")
    case = doc["cases"][1]
    if inventory == "both-declared-none":
        doc["suite"]["ablation"] = "none"
    elif inventory == "without-empty":
        case["arms"]["without"] = []
    else:
        del case["arms"]["with"]
        grade = next(g for g in case["arms"]["without"][0]["graders"] if not g["passed"])
        next(g for g in case["graders"] if g["name"] == grade["name"])["arm"] = "with-only"
        grade.update(withOnly=True, scored=False)
        case["arms"]["without"][0]["passed"] = True
    with pytest.raises(reader.PluginEvalError, match="ablation"):
        reader.read(json.dumps(doc), arm="without" if inventory == "without-only" else "with")


CRASHED = Path(__file__).with_name("real") / "plugin_eval_crashed"


@pytest.mark.parametrize(
    ("name", "task", "version"),
    [
        ("config-refused", "dead-end-after-rotation", "2.1.337"),
        ("sandbox-refused", "version-check-triggers", "2.1.277"),
    ],
)
def test_real_crashed_run_is_an_error_row(
    name: str, task: str, version: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    src = CRASHED / f"{name}.json"
    out = tmp_path / "rows.jsonl"
    assert convert(src, out) == 0
    (row,) = (json.loads(line) for line in out.read_bytes().splitlines())
    assert (row["task_id"], row["outcome"], "round" in row) == (task, "error", False)
    report = capsys.readouterr().out
    assert f"tool version: {version}" in report and "pass: 0, fail: 0, error: 1" in report


@pytest.mark.parametrize("name", ["config-refused", "sandbox-refused"])
def test_check_change_still_refuses_a_crashed_launch(name: str) -> None:
    # arci.change reads a launch without the switch.
    with pytest.raises(reader.PluginEvalError, match="missing grader result"):
        reader.read((CRASHED / f"{name}.json").read_bytes(), arm="with")


def crash(run: dict[str, Any], **changes: Any) -> None:
    run.update(error="stopped", passed=False, graders=[], tracePath="", **changes)


def test_crashed_runs_leave_the_other_runs_readable(tmp_path: Path) -> None:
    doc = document("v1-runs3")
    first, second = doc["cases"][0]["arms"]["with"][0], doc["cases"][1]["arms"]["with"][2]
    # Runs that crash at once can share a start time, which stands for reuse among real runs.
    crash(first, startedAt="2026-11-29T00:00:00.000Z")
    crash(second, startedAt="2026-11-29T00:00:00.000Z")
    aborted = doc["cases"][2]["arms"]["with"][1]
    aborted.update(
        aborted={"server": "s", "tool": "t", "reason": "r"}, passed=False, graders=[], tracePath=""
    )
    src, out = tmp_path / "synthetic.json", tmp_path / "rows.jsonl"
    src.write_text(json.dumps(doc), encoding="utf-8")
    assert convert(src, out) == 0
    rows = [json.loads(line) for line in out.read_bytes().splitlines()]
    assert len(rows) == 18
    assert {(r["task_id"], r["round"]) for r in rows if r["outcome"] == "error"} == {
        (TASKS[0], 1),
        (TASKS[1], 3),
        (TASKS[2], 2),
    }
    assert sum(r["outcome"] == "pass" for r in rows) == 15
    with pytest.raises(reader.PluginEvalError, match="missing grader result"):
        reader.read(src.read_bytes())


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"graders": []}, "missing grader result"),
        ({"tracePath": ""}, "run.tracePath"),
        ({"error": 1}, "error must"),
        ({"aborted": None}, "aborted must"),
    ],
)
def test_the_switch_changes_nothing_for_a_run_without_an_error(
    changes: dict[str, Any], reason: str
) -> None:
    doc = document()
    doc["cases"][0]["arms"]["with"][0].update(changes)
    raw = json.dumps(doc).encode()
    for switch in (False, True):
        with pytest.raises(reader.PluginEvalError, match=reason):
            reader.read(raw, crashed_runs=switch)


@pytest.mark.parametrize("name", [*SINGLE, "v1-runs3", "threshold-one"])
def test_the_switch_reads_finished_runs_alike(name: str) -> None:
    raw = (REAL / f"{name}.json").read_bytes()
    assert reader.read(raw) == reader.read(raw, crashed_runs=True)


def test_a_posix_trace_path_is_absolute_on_every_system(monkeypatch: pytest.MonkeyPatch) -> None:
    # Since Python 3.13 ntpath.isabs("/tmp/x") is False.
    def never(_path: str) -> bool:
        return False

    monkeypatch.setattr(reader.os.path, "isabs", never)
    doc = document()
    doc["cases"][0]["arms"]["with"][0]["tracePath"] = "/var/export/trace.jsonl"
    assert len(reader.read(json.dumps(doc).encode()).rows) == 6
    doc["cases"][0]["arms"]["with"][0]["tracePath"] = "export/trace.jsonl"
    with pytest.raises(reader.PluginEvalError, match="must be absolute"):
        reader.read(json.dumps(doc).encode())


CHECKS = Path(__file__).with_name("real") / "plugin_eval_checks"
ARMS = ("with", "without")


@pytest.mark.parametrize("version", ["2.1.322", "2.1.358"])
@pytest.mark.parametrize(
    ("ablation", "arm", "outcomes"),
    [
        ("none", "with", ["pass", "pass", "pass"]),
        ("with-without", "with", ["pass", "pass", "pass"]),
        ("with-without", "without", ["fail", "fail", "pass"]),
    ],
)
def test_checks_of_the_skill_itself(
    version: str, ablation: str, arm: str, outcomes: list[str]
) -> None:
    """Claude Code wrote these files. ARCI 3.17.0 refused all four of them (record 0056)."""
    raw = (CHECKS / f"{version}-{ablation}.json").read_bytes()
    result = reader.read(raw, arm=arm)
    assert [row.task_id for row in result.rows] == ["prime-number", "skill-alone", "small-talk"]
    assert [row.outcome for row in result.rows] == outcomes
    assert result.tool_version == version in reader.TESTED_VERSIONS


def checked(ablation: str) -> dict[str, Any]:
    return json.loads((CHECKS / f"2.1.358-{ablation}.json").read_bytes())


def result_of(doc: dict[str, Any], case: int, arm: str, name: str) -> dict[str, Any]:
    return next(g for g in doc["cases"][case]["arms"][arm][0]["graders"] if g["name"] == name)


def test_a_failed_check_of_the_skill_counts_when_one_version_runs() -> None:
    doc = checked("none")
    result_of(doc, 0, "with", "skill-fired")["passed"] = False
    with pytest.raises(reader.PluginEvalError, match="run passed contradicts"):
        reader.read(json.dumps(doc))
    doc["cases"][0]["arms"]["with"][0]["passed"] = False
    assert reader.read(json.dumps(doc)).rows[0].outcome == "fail"


def test_a_failed_check_of_the_skill_does_not_count_beside_a_run_without_it() -> None:
    doc = checked("with-without")
    result_of(doc, 0, "with", "skill-fired")["passed"] = False
    assert reader.read(json.dumps(doc), arm="with").rows[0].outcome == "pass"


@pytest.mark.parametrize(
    ("ablation", "arm", "name", "edit", "reason"),
    [
        # Nothing is left out of the score if only the plugin runs.
        ("none", "with", "skill-fired", {"withOnly": True, "scored": False}, "scored contradicts"),
        ("none", "with", "says-yes", {"withOnly": True, "scored": False}, "scored contradicts"),
        ("with-without", "with", "skill-fired", {"withOnly": False, "scored": True}, "scored con"),
        ("with-without", "with", "says-yes", {"withOnly": True, "scored": False}, "scored con"),
        ("with-without", "without", "says-yes", {"withOnly": True, "scored": False}, "scored con"),
        # The two fields say the same thing.
        ("none", "with", "skill-fired", {"withOnly": True}, "withOnly contradicts"),
        ("with-without", "with", "skill-fired", {"withOnly": False}, "withOnly contradicts"),
        # A result may be missing only where Claude Code does not run the check.
        ("none", "with", "skill-fired", None, "missing grader result"),
        ("with-without", "with", "skill-fired", None, "missing grader result"),
        ("with-without", "without", "says-yes", None, "missing grader result"),
    ],
)
def test_checks_that_do_not_fit_the_export_are_refused(
    ablation: str, arm: str, name: str, edit: dict[str, bool] | None, reason: str
) -> None:
    doc = checked(ablation)
    found = result_of(doc, 0, arm, name)
    if edit is None:
        doc["cases"][0]["arms"][arm][0]["graders"].remove(found)
    else:
        found.update(edit)
    with pytest.raises(reader.PluginEvalError, match=reason):
        reader.read(json.dumps(doc), arm=arm)


def mocked(*, left_out: bool) -> dict[str, Any]:
    """The real export, with one ordinary check turned into a check of mocked calls."""
    doc = checked("with-without")
    case = doc["cases"][0]
    next(g for g in case["graders"] if g["name"] == "says-yes")["config"]["target"] = "mock_calls"
    if left_out:
        result_of(doc, 0, "with", "says-yes").update(withOnly=True, scored=False)
        missing = result_of(doc, 0, "without", "says-yes")
        case["arms"]["without"][0]["graders"].remove(missing)
        case["arms"]["without"][0]["passed"] = True
    return doc


@pytest.mark.parametrize("left_out", [False, True])
def test_checks_of_mocked_calls_are_read_either_way(left_out: bool) -> None:
    """Whether they count depends on who brings the mocked server, which the export does not say."""
    both = [reader.read(json.dumps(mocked(left_out=left_out)), arm=arm) for arm in ARMS]
    assert [found.rows[0].outcome for found in both] == ["pass", "pass" if left_out else "fail"]
    names = ("marked-with-only", "says-yes", "skill-fired")
    expected = names if left_out else (names[0], names[2])
    assert [found.left_out["prime-number"] for found in both] == [expected, expected]


@pytest.mark.parametrize("arm", ["with", "without"])
@pytest.mark.parametrize("edited", ["with", "without"])
def test_a_check_of_mocked_calls_counts_in_all_runs_of_a_case_or_in_none(
    arm: str, edited: str
) -> None:
    doc = mocked(left_out=False)
    found = result_of(doc, 0, edited, "says-yes")
    if edited == "with":
        found.update(withOnly=True, scored=False)
    else:
        doc["cases"][0]["arms"]["without"][0]["graders"].remove(found)
    with pytest.raises(reader.PluginEvalError, match="counts in one run of a case and not in an"):
        reader.read(json.dumps(doc), arm=arm)


def test_a_case_without_a_finished_run_does_not_say_what_counts() -> None:
    doc = mocked(left_out=True)
    for arm in ARMS:
        doc["cases"][0]["arms"][arm][0].update(error="stopped", graders=[], tracePath="")
    found = reader.read(json.dumps(doc), arm="with", crashed_runs=True)
    assert found.rows[0].outcome == "error"
    assert found.left_out["prime-number"] is None
    # One finished run is enough, in either arm.
    one = mocked(left_out=True)
    one["cases"][0]["arms"]["with"][0].update(error="stopped", graders=[], tracePath="")
    found = reader.read(json.dumps(one), arm="with", crashed_runs=True)
    assert found.left_out["prime-number"] == ("marked-with-only", "says-yes", "skill-fired")


def test_a_judge_of_mocked_calls_without_an_active_mock_is_a_fail() -> None:
    """Claude Code then asks no judge: the result has no votes and says why."""
    doc = checked("none")
    judge = next(g for g in doc["cases"][0]["graders"] if g["name"] == "judged")
    judge["config"]["focus"] = "mock_calls"
    found = result_of(doc, 0, "with", "judged")
    del found["judgeVotes"]
    found.update(
        passed=False, explanation="no mock stand-ins were active in this run (--mocks off)"
    )
    doc["cases"][0]["arms"]["with"][0]["passed"] = False
    assert reader.read(json.dumps(doc)).rows[0].outcome == "fail"
    for edit in (
        {"passed": True},
        {"judgeVotes": []},
        {"explanation": "the judge said no"},
    ):
        again = json.loads(json.dumps(doc))
        result_of(again, 0, "with", "judged").update(edit)
        with pytest.raises(reader.PluginEvalError, match="requires three judgeVotes"):
            reader.read(json.dumps(again))


def test_what_is_left_out_of_each_case() -> None:
    assert reader.read(json.dumps(checked("with-without")), arm="with").left_out == {
        "prime-number": ("marked-with-only", "skill-fired"),
        "skill-alone": (),
        "small-talk": (),
    }
    assert set(reader.read(json.dumps(checked("none"))).left_out.values()) == {()}


def test_runs_that_start_in_the_same_millisecond() -> None:
    """Claude Code wrote this file with ``--runs 2 -j 4`` (record 0057)."""
    raw = (CHECKS / "2.1.358-at-once.json").read_bytes()
    found = reader.read(raw)
    assert [(row.round, row.outcome) for row in found.rows] == [(1, "pass"), (2, "pass")] * 3
    assert len(set(found.run_times)) == 3
    assert len(found.trace_paths) == 6
    doc = json.loads(raw)
    runs = doc["cases"][0]["arms"]["with"]
    runs[1] = runs[0]
    with pytest.raises(reader.PluginEvalError, match="repeated claude plugin eval tracePath"):
        reader.read(json.dumps(doc))
