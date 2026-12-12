"""Record 0036: the line under every check-change verdict that names the tasks it covers."""

from __future__ import annotations

import json
import os
import re
import shutil
from collections.abc import Callable, Sequence
from pathlib import Path

import pytest

from arci.change import ERROR_SENTENCE
from arci.change_interval import IntervalDecision, IntervalRule, render_interval
from arci.change_interval import render_replay as render_interval_replay
from arci.change_manifest import verify_manifest
from arci.change_report import IntervalReport, build_report
from arci.change_rule import (
    ChangeDecision,
    ChangeRule,
    digest,
    render_change,
    render_replay,
    scope_line,
)
from arci.change_rule import from_mapping as change_from_mapping
from arci.cli import main
from arci.outcomes import decide_change, load_registered_rule
from arci.per_task import CAVEAT
from arci.schema import Verdict
from tests.unit.action.test_change_mode import outputs
from tests.unit.action.test_interval_inputs import campaign as action_campaign
from tests.unit.action.test_interval_inputs import real
from tests.unit.change.test_cli import run as run_default
from tests.unit.change.test_interval_campaign import run as run_interval
from tests.unit.change.test_interval_kernel import decide, decision_with, look_with, rule_for
from tests.unit.change.test_interval_replay import GAIN, LOSS, TIE, Round, uniform, v2_rule, write
from tests.unit.change.test_interval_report import reseal

ROOT = Path(__file__).resolve().parents[3]
Capture = pytest.CaptureFixture[str]
SENTENCE = "Behaviour that no task tests is not covered."
# A folder that holds campaigns written by an earlier release, one per kind, each in
# <kind>/c with the Markdown that release printed for it in <kind>/report-381.md.
OLD_CAMPAIGNS = "ARCI_OLD_CAMPAIGNS"
NAMES = {0: "PASS", 1: "BLOCK", 2: "INCONCLUSIVE", 3: "ERROR"}


def verdict_line(verdict: Verdict | str, code: int) -> str:
    return f"VERDICT: {verdict} (exit {code})"


# --- the wording ---------------------------------------------------------------------


def test_the_wording_is_the_one_in_the_record() -> None:
    assert scope_line(20) == f"This covers the 20 tasks you gave. {SENTENCE}"
    assert scope_line(1) == f"This covers the 1 task you gave. {SENTENCE}"
    assert scope_line(60) == f"This covers the 60 tasks you gave. {SENTENCE}"
    for tasks in (1, 2, 20, 60, 500):
        line = scope_line(tasks)
        assert line.isascii() and "\n" not in line
        assert "only" not in re.findall(r"[a-z]+", line.lower())
        # Never a second verdict line, a heading, a list item, a table row or a quote.
        assert not line.startswith(("VERDICT:", "#", "-", "|", ">", "*"))


# --- rule 2: render_change --------------------------------------------------------------


def change_decision(folder: Path, rule: ChangeRule, rounds: Sequence[Round]) -> ChangeDecision:
    baseline, candidate = write(folder, rounds)
    return decide_change(rule, baseline, candidate)


def change_cases(tmp_path: Path) -> tuple[ChangeRule, dict[Verdict, ChangeDecision]]:
    tasks = rule_for(50, 5)
    rule = v2_rule(tasks)
    errored = {task: ("pass", None) for task in rule.tasks[: rule.max_errored_pairs + 1]}
    rounds: dict[Verdict, list[Round]] = {
        Verdict.PASS: [uniform(tasks, GAIN)] * 5,
        Verdict.BLOCK: [uniform(tasks, LOSS)],
        Verdict.INCONCLUSIVE: [uniform(tasks, TIE)],
        Verdict.ERROR: [uniform(tasks, TIE, **errored)],
    }
    decisions = {
        verdict: change_decision(tmp_path / verdict.value, rule, cells)
        for verdict, cells in rounds.items()
    }
    for verdict, decision in decisions.items():
        assert decision.verdict is verdict and decision.history
    return rule, decisions


def test_rule_2_prints_the_line_after_the_verdict(tmp_path: Path) -> None:
    rule, decisions = change_cases(tmp_path)
    for verdict, decision in decisions.items():
        for markdown in (False, True):
            for text in (
                render_change(decision, markdown=markdown),
                render_replay(decision, markdown=markdown),
            ):
                lines = text.split("\n")
                assert lines[0] == verdict_line(verdict, decision.exit_code)
                if verdict is Verdict.ERROR:
                    assert "This covers" not in text
                else:
                    assert lines[1] == scope_line(len(rule.tasks))
                    assert lines[2] == decision.reasons[0] or markdown
                    assert text.count("This covers") == 1
        # Printed, never sealed.
        assert decision.validate_seal()
        assert "This covers" not in decision.model_dump_json()


def test_rule_2_prints_no_line_without_a_rule_or_an_evaluated_round() -> None:
    rule = v2_rule(rule_for(50, 5))
    for verdict, code in ((Verdict.ERROR, 3), (Verdict.INCONCLUSIVE, 2)):
        alone = ChangeDecision.create(
            rounds_registered=0, verdict=verdict, exit_code=code, reasons=("why",)
        )
        assert render_replay(alone) == f"{verdict_line(verdict, code)}\nwhy"
        early = ChangeDecision.create(
            rule=rule,
            rule_sha256=digest(rule),
            rounds_registered=5,
            verdict=verdict,
            exit_code=code,
            reasons=("no rounds",),
        )
        for markdown in (False, True):
            assert "This covers" not in render_replay(early, markdown=markdown)


def test_rule_2_with_one_task_says_task(tmp_path: Path) -> None:
    rule = change_from_mapping(
        dict(
            schema_version="arci-change/2",
            suite_id="suite",
            tasks=["t000"],
            margin="9/10",
            fixed_before_runs=True,
            max_rounds=4,
            cluster="none",
            critical=[],
            floor=None,
            critical_margin="0",
        )
    )
    decision = change_decision(tmp_path, rule, [{"t000": TIE}])
    assert decision.verdict is Verdict.INCONCLUSIVE
    assert render_change(decision).split("\n")[1] == f"This covers the 1 task you gave. {SENTENCE}"


# --- rule 3: render_interval -------------------------------------------------------------


def test_rule_3_prints_the_line_before_the_interval() -> None:
    rule = rule_for(50, 5)
    decisions = {
        Verdict.PASS: decide(rule, [(0, 50, 0, 0)] * 4),
        Verdict.BLOCK: decide(rule, [(50, 0, 0, 0)]),
        Verdict.INCONCLUSIVE: decide(rule, [(3, 44, 3, 0)] * 5),
    }
    for verdict, decision in decisions.items():
        assert decision.verdict is verdict
        for markdown in (False, True):
            for text in (
                render_interval(decision, markdown=markdown),
                render_interval_replay(decision, markdown=markdown),
            ):
                lines = text.split("\n")
                assert lines[0] == verdict_line(verdict, decision.exit_code)
                assert lines[1] == scope_line(50)
                assert lines[2].startswith("95% interval for the mean pass-rate loss")
                assert lines[3].startswith("Interval rule (arci-change/3): ")
                assert text.count("This covers") == 1
        assert "This covers" not in decision.model_dump_json()
        assert all("This covers" not in reason for reason in decision.reasons)
    one = decide(rule_for(1, 5), [(0, 1, 0, 0)])
    assert one.verdict is Verdict.INCONCLUSIVE
    assert render_interval(one).split("\n")[1] == f"This covers the 1 task you gave. {SENTENCE}"


def test_rule_3_prints_no_line_for_error_or_before_a_round() -> None:
    rule = rule_for(50, 5)
    errored = decide(rule, [(0, 50 - rule.max_errored_pairs - 1, 0, rule.max_errored_pairs + 1)])
    assert errored.verdict is Verdict.ERROR and errored.history
    sealed = decision_with(
        rule, look_with(12, 200, Verdict.BLOCK), verdict=Verdict.ERROR, exit_code=3, reasons=("x",)
    )
    failed = IntervalDecision.create(
        rounds_registered=0, verdict=Verdict.ERROR, exit_code=3, reasons=("bad",)
    )
    early = IntervalDecision.create(
        rule=rule,
        rule_sha256=rule.digest(),
        rounds_registered=5,
        verdict=Verdict.INCONCLUSIVE,
        exit_code=2,
        reasons=("no rounds",),
    )
    for decision in (errored, sealed, failed, early):
        for markdown in (False, True):
            assert "This covers" not in render_interval_replay(decision, markdown=markdown)


# --- real campaigns --------------------------------------------------------------------

# name: (how to run it, its exit code, its number of tasks)
RUNS: dict[str, tuple[Callable[[Path], int], int, int]] = {
    "default": (lambda root: run_default(root, "pass", "pass"), 0, 20),
    "default-error": (
        lambda root: run_default(root, "pass", "errors2", "--max-rounds", "4"),
        3,
        20,
    ),
    "rule-2": (lambda root: run_default(root, "pass", "lose10", "--cluster", "none"), 1, 20),
    "rule-2-failed": (lambda root: run_default(root, "exit7", "exit7", "--cluster", "none"), 3, 20),
    "rule-2-discovery": (
        lambda root: run_default(root, "missing-discovery", "pass", "--cluster", "none"),
        3,
        20,
    ),
    "interval": (lambda root: run_interval(root, "lose10", "--max-rounds", "5"), 1, 50),
    "interval-pass": (lambda root: run_interval(root, "pass", "--max-rounds", "5"), 0, 50),
    "interval-budget": (
        lambda root: run_interval(root, "pass", "--max-rounds", "5", "--max-launches", "1"),
        2,
        50,
    ),
}
DECIDED = ("default", "rule-2", "interval", "interval-pass")
UNDECIDED = ("default-error", "rule-2-failed", "rule-2-discovery", "interval-budget")

Campaigns = Callable[[str], Path]


@pytest.fixture(scope="module")
def campaigns(tmp_path_factory: pytest.TempPathFactory) -> Campaigns:
    made: dict[str, Path] = {}

    def campaign(name: str) -> Path:
        if name not in made:
            how, code, _ = RUNS[name]
            root = tmp_path_factory.mktemp(name) / "campaign"
            assert how(root) == code
            made[name] = root
        return made[name]

    return campaign


def report(root: Path, folder: Path) -> tuple[int, str, str]:
    folder.mkdir(parents=True, exist_ok=True)
    paths = folder / "report.json", folder / "report.md"
    code = main(["change-report", str(root), "--json", str(paths[0]), "--markdown", str(paths[1])])
    return code, paths[0].read_text(), paths[1].read_text()


def after_verdict(lines: list[str]) -> list[str]:
    (at,) = [i for i, line in enumerate(lines) if line.startswith("VERDICT: ")]
    return lines[at : at + 2]


@pytest.mark.parametrize("name", DECIDED)
def test_a_campaign_prints_the_line_after_its_verdict(
    campaigns: Campaigns, name: str, capsys: Capture
) -> None:
    root = campaigns(name)
    _, code, tasks = RUNS[name]
    transcript = (root / "verdict.txt").read_text()
    verdict = verdict_line(NAMES[code], code)
    assert after_verdict(transcript.splitlines()) == [verdict, scope_line(tasks)]
    assert transcript.count("This covers") == 1
    # The same campaign again prints the same lines on stdout.
    capsys.readouterr()
    again = root.parent / "again"
    assert RUNS[name][0](again) == code
    assert capsys.readouterr().out.endswith((again / "verdict.txt").read_text())
    # Printed, never stored: no record, plan, rule or manifest holds it.
    for path in root.rglob("*"):
        if path.is_file() and path.name != "verdict.txt":
            assert b"This covers" not in path.read_bytes(), path
    if (root / "manifest.json").exists():
        assert verify_manifest(root).verdict_line == verdict


@pytest.mark.parametrize("name", UNDECIDED)
def test_no_line_for_error_or_before_a_round(campaigns: Campaigns, name: str) -> None:
    root = campaigns(name)
    transcript = (root / "verdict.txt").read_text()
    assert "This covers" not in transcript
    code, data, text = report(root, root.parent / "report")
    assert code == RUNS[name][1]
    assert "This covers" not in text and "This covers" not in data


def test_a_refusal_message_still_follows_the_error_verdict(tmp_path: Path, capsys: Capture) -> None:
    # The Action shows a refused interval campaign by its first line after the error sentence
    # that is not the ERROR verdict. That line must stay the refusal message.
    root = tmp_path / "campaign"
    capsys.readouterr()
    assert run_interval(root, "pass", "--max-rounds", "2001") == 3
    assert not list(root.glob("round-*"))
    for text in (capsys.readouterr().out, (root / "verdict.txt").read_text()):
        lines = text.splitlines()
        at = lines.index(ERROR_SENTENCE)
        assert lines[at + 1] == verdict_line(Verdict.ERROR, 3)
        assert lines[at + 2].startswith("--max-rounds 2001 on 50 tasks exceeds ")
        shown = next(line for line in lines[at + 1 :] if line != verdict_line(Verdict.ERROR, 3))
        assert shown == lines[at + 2]
        assert "This covers" not in text


@pytest.mark.parametrize("name", DECIDED)
def test_the_report_gives_the_line_as_its_own_paragraph(campaigns: Campaigns, name: str) -> None:
    root = campaigns(name)
    _, code, tasks = RUNS[name]
    got, data, text = report(root, root.parent / "report")
    assert got == code
    lines = text.splitlines()
    assert lines[0] == "## " + verdict_line(NAMES[code], code)
    assert lines[1:5] == ["", scope_line(tasks), "", json.loads(data)["explanation"]]
    assert text.count("This covers") == 1 and "This covers" not in data
    built = build_report(root)
    assert built.pairs // built.rounds == tasks and built.pairs % built.rounds == 0
    if isinstance(built, IntervalReport):
        assert built.tasks == tasks


def test_check_change_example_prints_the_line_twice(tmp_path: Path, capsys: Capture) -> None:
    capsys.readouterr()
    assert main(["check-change", "--example", "--out-dir", str(tmp_path / "example")]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert lines.count(scope_line(20)) == 2
    at = lines.index("VERDICT: BLOCK (exit 1)")
    assert lines[at + 1] == scope_line(20)
    heading = lines.index("## VERDICT: BLOCK (exit 1)")
    assert lines[heading + 1 : heading + 3] == ["", scope_line(20)]


@pytest.mark.parametrize("name", ["rule-2", "interval"])
def test_arci_verdict_prints_the_line_on_replay(
    campaigns: Campaigns, name: str, tmp_path: Path, capsys: Capture
) -> None:
    root = campaigns(name)
    tasks = RUNS[name][2]
    rule = load_registered_rule(root / "rule.yaml")
    assert isinstance(rule, ChangeRule | IntervalRule)
    k = len(list(root.glob("round-*/decision.json")))
    capsys.readouterr()
    markdown = tmp_path / "replay.md"
    code = main(
        [
            "verdict",
            str(root / "rule.yaml"),
            "--baseline",
            *(str(root / f"round-{i:03d}/baseline.snapshot.csv") for i in range(1, k + 1)),
            "--candidate",
            *(str(root / f"round-{i:03d}/candidate.snapshot.csv") for i in range(1, k + 1)),
            "--json",
            str(tmp_path / "replay.json"),
            "--markdown",
            str(markdown),
        ]
    )
    assert code == 1
    for text in (capsys.readouterr().out, markdown.read_text()):
        assert text.splitlines()[:2] == ["VERDICT: BLOCK (exit 1)", scope_line(tasks)]
    assert "This covers" not in (tmp_path / "replay.json").read_text()


# --- campaigns written before this change ------------------------------------------------


def strip_line(root: Path, tasks: int) -> None:
    """Make the transcript an earlier release would have written: no scope line."""
    transcript = root / "verdict.txt"
    text = transcript.read_text()
    assert text.count(scope_line(tasks) + "\n") == 1
    transcript.write_text(text.replace(scope_line(tasks) + "\n", ""))


@pytest.mark.parametrize("name", DECIDED)
def test_a_campaign_without_the_line_still_verifies(
    campaigns: Campaigns, name: str, tmp_path: Path
) -> None:
    _, code, tasks = RUNS[name]
    old = tmp_path / "old"
    shutil.copytree(campaigns(name), old)
    expected = report(old, tmp_path / "new-report")
    strip_line(old, tasks)
    if (old / "manifest.json").exists():
        reseal(old)
        assert verify_manifest(old).verdict_line.startswith("VERDICT: ")
    assert "This covers" not in (old / "verdict.txt").read_text()
    # Same exit status, same JSON, same Markdown: nothing reads the line back.
    assert report(old, tmp_path / "old-report") == expected
    assert expected[0] == code


def with_scope_paragraph(released: str, tasks: int) -> str:
    heading, rest = released.split("\n\n", 1)
    assert heading.startswith("## VERDICT: ")
    return f"{heading}\n\n{scope_line(tasks)}\n\n{rest}"


def without_warning(text: str) -> str:
    """The Markdown without the per-task warning section of record 0038."""
    start = text.find("\n\n### Tasks that got worse on their own\n")
    if start < 0:
        return text
    end = text.index(CAVEAT + "\n", start) + len(CAVEAT)
    return text[:start] + text[end:]


def test_campaigns_from_an_earlier_release_still_verify(tmp_path: Path) -> None:
    # Those campaigns hold the absolute paths they were made in, so they are not kept in the
    # repository. The stripped and resealed campaigns above run every time instead.
    folder = os.environ.get(OLD_CAMPAIGNS)
    if not folder:
        pytest.skip(f"set {OLD_CAMPAIGNS} to a folder of campaigns from an earlier release")
    source = Path(folder)
    # A folder that was named but is not there is a mistake, not a reason to skip.
    assert source.is_dir(), f"{OLD_CAMPAIGNS} names no folder: {folder}"
    for kind, code in (("v1", 0), ("v2", 1), ("int", 1), ("intpass", 0)):
        root = tmp_path / kind
        # A copy, so the originals are never written to.
        shutil.copytree(source / kind / "c", root)
        got, data, text = report(root, tmp_path / f"{kind}-report")
        assert got == code, kind
        assert "This covers" not in (root / "verdict.txt").read_text()
        assert "This covers" not in data
        built = build_report(root)
        tasks = built.pairs // built.rounds
        released = source / kind / "report-381.md"
        if released.is_file():
            assert without_warning(text) == with_scope_paragraph(released.read_text(), tasks), kind


# --- the Action -------------------------------------------------------------------------


@pytest.mark.parametrize("inputs", [{}, {"RULE": "interval", "MAX_ROUNDS": "8"}])
def test_the_job_summary_gives_the_line_under_the_verdict(
    tmp_path: Path, inputs: dict[str, str]
) -> None:
    code, summary = action_campaign(tmp_path, real(tmp_path, "new", **inputs))
    assert code == "1"
    assert summary == Path(outputs(tmp_path / "outputs")["report"]).read_text()
    assert summary.splitlines()[:3] == ["## VERDICT: BLOCK (exit 1)", "", scope_line(20)]


# --- the docs ---------------------------------------------------------------------------


def test_the_recipe_samples_show_the_printed_line() -> None:
    recipe = (ROOT / "docs/recipes/check-change.md").read_text()
    samples = re.findall(r"^```text\n(VERDICT: [^\n]*)\n([^\n]*)\n", recipe, re.MULTILINE)
    # The two interval runs of "Read the output", both on 60 tasks.
    assert samples == [
        ("VERDICT: PASS (exit 0)", scope_line(60)),
        ("VERDICT: BLOCK (exit 1)", scope_line(60)),
    ]
    flat = " ".join(recipe.split())
    assert f"`{scope_line(20)}`" in flat
    assert "(#what-is-not-covered)" in recipe and "\n### What is not covered\n" in recipe
    assert "A PASS says nothing about tasks outside the registered list" in flat
