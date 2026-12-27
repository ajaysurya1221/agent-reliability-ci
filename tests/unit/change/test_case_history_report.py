"""Record 0049: arci change-report, arci plan change --pilot and the GitHub Action."""

from __future__ import annotations

import dataclasses
import json
import shutil
from collections.abc import Callable, Iterator
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest

from arci.case_history_replay import load_registered_rule
from arci.change_case_history import CaseHistoryDecision, CaseHistoryRule, assumptions, rule_line
from arci.change_manifest import stage_evidence
from arci.change_report import (
    CaseHistoryReport,
    ContinuedCaseHistoryReport,
    Report,
    build_report,
    markdown,
    verify_campaign,
)
from arci.change_rule import scope_line
from arci.cli import main
from arci.schema import EXIT_CODES, Verdict
from arci.suite_schedule import arm_order
from arci.suite_stats import wealth_text
from tests.unit.action.test_change_mode import ACTION, outputs, run_step
from tests.unit.action.test_interval_inputs import BARE, VALIDATE, real, stub
from tests.unit.action.test_interval_inputs import campaign as in_action
from tests.unit.change import case_history_oracle
from tests.unit.change import test_crash_warning as crash
from tests.unit.change.test_case_history_campaign import (
    CAMPAIGNS,
    OPTION,
    WORSE_CASES,
    Rounds,
    records,
    run,
    run_named,
)
from tests.unit.change.test_continue_campaign import FORGERIES, at, edit_json, go_on, moved
from tests.unit.change.test_interval_campaign import arguments
from tests.unit.change.test_interval_report import (
    ABSENT,
    MISMATCH,
    copy,
    reseal,
    rewrite_rule,
    written,
)

Capture = pytest.CaptureFixture[str]
Campaigns = Callable[[str], Path]

# One of 20 cases always loses, and the margin is that loss. So neither wealth ever grows.
STEADY: Rounds = [[-1] + [0] * 19] * 40
MARGIN = ("--margin", "1/20")
REPORT_1 = [f.name for f in dataclasses.fields(Report)]


@pytest.fixture(scope="module", autouse=True)
def outside() -> Iterator[None]:
    """Every campaign here runs outside a checkout and GitHub Actions."""
    with pytest.MonkeyPatch.context() as patch:
        patch.delenv("GITHUB_ACTIONS", raising=False)
        at(patch, None)
        yield


@pytest.fixture(scope="module")
def campaigns(tmp_path_factory: pytest.TempPathFactory) -> Campaigns:
    """Each campaign runs once. A test that changes one works on a copy."""
    made: dict[str, Path] = {}

    def campaign(name: str) -> Path:
        if name not in made:
            root = made[name] = tmp_path_factory.mktemp("made") / "campaign"
            if name == "steady":
                run(root, STEADY, *MARGIN)
            elif name == "budget":
                run(root, WORSE_CASES, *MARGIN, "--max-launches", "5")
            else:
                run_named(root, name)
        return made[name]

    return campaign


def report_of(root: Path) -> CaseHistoryReport:
    report = build_report(root)
    assert isinstance(report, CaseHistoryReport)
    return report


def rule_of(root: Path) -> CaseHistoryRule:
    rule = load_registered_rule(root / "rule.yaml")
    assert isinstance(rule, CaseHistoryRule)
    return rule


def refused(root: Path, match: str | None = None) -> None:
    with pytest.raises(ValueError, match=match):
        build_report(root)
    assert main(["change-report", str(root)]) == 3


# --- the report ------------------------------------------------------------------------


def test_the_json_report_of_a_block(campaigns: Campaigns, tmp_path: Path) -> None:
    root = campaigns("block")
    code, data, _ = written(root, tmp_path)
    assert code == 1
    # Version 1 comes first and unchanged, then what is new.
    assert list(data) == [*REPORT_1, "rule", "stakes", "tasks", "terms"]
    history, budget = data.pop("history"), data.pop("budget")
    assert (budget["launches"], budget["caps"], budget["reasons"]) == (45, {}, [])
    assert data.pop("provenance")["arci_version"]
    assert data.pop("coverage").startswith("Manifest sizes and digests verified.")
    assert data == {
        "schema": "arci-change-report/10",
        "verdict": "BLOCK",
        "exit_code": 1,
        "explanation": "Mean loss exceeds the registered margin 1/20.",
        "margin": "1/20",
        "baseline_passes": 402,
        "candidate_passes": 359,
        "pairs": 440,
        "rounds": 22,
        "cap": 40,
        "stop_reason": "crossing",
        "cost_fields": {},
        "threshold": "40",
        "block_threshold": "40",
        "cluster": "none",
        "floor": None,
        "critical_margin": None,
        "critical_losses": {},
        "flags": [],
        "losses": {"t00": 22, "t01": 22, "t02": 22, "t04": 10, "t05": 5},
        "assumptions": assumptions(),
        "replay": "Run `arci verdict` with the registered rule and both arms' scored "
        "snapshots in round order. Exclude discovery.",
        "rule": "case-history",
        "stakes": ["1/4", "1/2"],
        "tasks": 20,
        "terms": rule_line(rule_of(root)),
    }
    assert history[-1] == {
        "round": 22,
        "pairs": 440,
        "losses": 81,
        "gains": 38,
        "pass_wealth": "0.000530448",
        "block_wealth": "47.0878",
        "crossed": "BLOCK",
        "verdict": "BLOCK",
        "components": {},
        "critical_block": {},
        "errored_pairs": 0,
    }


@pytest.mark.parametrize("name", CAMPAIGNS)
def test_every_round_agrees_with_the_contract(
    campaigns: Campaigns, tmp_path: Path, name: str
) -> None:
    pairs, margin, cap, verdict = CAMPAIGNS[name]
    code, data, text = written(campaigns(name), tmp_path)
    assert (code, data["verdict"]) == (EXIT_CODES[verdict], verdict)
    stop = {"INCONCLUSIVE": "cap", "ERROR": "error"}.get(verdict, "crossing")
    assert (data["margin"], data["cap"], data["stop_reason"]) == (margin, cap, stop)
    looks = case_history_oracle.campaign(Fraction(margin), cap, pairs[: data["rounds"]])
    assert len(data["history"]) == len(looks) and looks[-1].verdict is verdict
    for shown, look in zip(data["history"], looks, strict=True):
        seen = [d for row in pairs[: look.round] for d in row]
        crossed = [side.upper() for side in ("pass", "block") if look.crossed[side]]
        assert shown["round"] == look.round and shown["pairs"] == len(seen)
        assert (shown["losses"], shown["gains"], shown["errored_pairs"]) == (
            seen.count(-1),
            seen.count(1),
            look.errored_pairs,
        )
        assert (shown["crossed"], shown["verdict"]) == (", ".join(crossed) or "none", look.verdict)
        for side in ("pass", "block"):
            # The six digits of the record. Rounded up, a wealth below 40 could look like 40.
            assert Decimal(shown[f"{side}_wealth"]) == Decimal(wealth_text(look.wealth[side]))
        cells = ("round", "pairs", "losses", "gains", "errored_pairs")
        row = [*cells, "pass_wealth", "block_wealth", "verdict"]
        assert f"| {' | '.join(str(shown[cell]) for cell in row)} |" in text.splitlines()


def test_the_markdown_of_a_block(campaigns: Campaigns, tmp_path: Path, capsys: Capture) -> None:
    root = campaigns("block")
    _, _, text = written(root, tmp_path)
    capsys.readouterr()
    assert main(["change-report", str(root)]) == 1
    assert capsys.readouterr().out == text
    lines = text.splitlines()
    assert lines[:8] == [
        "## VERDICT: BLOCK (exit 1)",
        "",
        scope_line(20),
        "",
        "Mean loss exceeds the registered margin 1/20.",
        "",
        "Look at these tasks first:",
        "",
    ]
    assert "| 402 | 359 | 440 | 22 / 40 | crossing |" in lines
    assert (
        "Case-history rule (arci-change/9), experimental: margin 1/20, 5 points; stakes 1/4 and "
        "1/2; 20 tasks; 40 planned rounds."
    ) in lines
    table = lines.index("### Evidence by round") + 2
    assert lines[table : table + 3] == [
        "| Round | Pairs | Losses | Gains | Errored | PASS wealth | BLOCK wealth | Verdict |",
        "|---:|---:|---:|---:|---:|---:|---:|---|",
        "| 1 | 20 | 4 | 2 | 0 | 0.417837 | 0.934591 | INCONCLUSIVE |",
    ]
    assert lines[table + 23 : table + 26] == [
        "| 22 | 440 | 81 | 38 | 0 | 0.000530448 | 47.0878 | BLOCK |",
        "",
        "Each wealth starts at 1, and a verdict needs 40. Counts are totals through the round.",
    ]
    assert "- t04 (10 losses)" in lines and "### Tasks that got worse on their own" in lines
    assert assumptions() in text
    for absent in ("Main margin", "Threshold", "Crossing", "Cluster", "Critical"):
        assert absent not in text


def test_errored_pairs(campaigns: Campaigns, tmp_path: Path) -> None:
    _, data, text = written(campaigns("too many errors"), tmp_path)
    assert data["explanation"] == (
        "At round 3, 8 errored pairs exceeded the registered tolerance of 4."
    )
    assert "## VERDICT: ERROR (exit 3)" in text and scope_line(20) not in text
    _, data, text = written(campaigns("few errors"), tmp_path)
    ending = (
        "had 1 errored pairs, more than three times the campaign median. If these errors reflect "
        "dependence across rounds, the campaign's error bound does not apply."
    )
    assert data["flags"] == [f"Round 2 {ending}", f"Round 3 {ending}"]
    assert set(data["flags"]) <= set(text.splitlines())


@pytest.mark.parametrize(
    ("name", "cap", "example"),
    [
        ("undecided", 7, "--max-rounds 21 --pause-after 7."),
        ("undecided", 14, "--max-rounds 40 --pause-after 14."),
        ("steady", 40, None),
    ],
)
def test_never_suggests_more_than_40_rounds(
    campaigns: Campaigns, name: str, cap: int, example: str | None
) -> None:
    found = verify_campaign(campaigns(name))
    assert found.report.verdict == "INCONCLUSIVE" and found.report.stop_reason == "cap"
    text = markdown(dataclasses.replace(found.report, rounds=cap, cap=cap), found.counts)
    assert f"All {cap} registered rounds are used, so this is the answer" in text
    assert (example in text) if example else ("--max-rounds" not in text)


def test_a_budget_stop(campaigns: Campaigns, tmp_path: Path) -> None:
    code, data, text = written(campaigns("budget"), tmp_path)
    assert code == 2 and data["schema"] == "arci-change-report/10"
    assert (data["rounds"], data["cap"]) == (2, 40)
    assert data["stop_reason"] == "stopped by budget (launches)"
    assert data["explanation"] == "No decision: neither wealth has reached 40."
    lines = text.splitlines()
    assert "Paused after 2 of 40 registered rounds. To go on with the same comparison:" in lines
    assert "arci check-change --resume DIR --pause-after 2" in lines
    assert "Exhausted: launches." in lines
    # A summary with other launches than those of the rounds is refused.
    root = copy(campaigns("budget"), tmp_path)
    transcript = root / "verdict.txt"
    summary = transcript.read_text()
    assert summary.count('"launches": 5') == 1
    transcript.write_text(summary.replace('"launches": 5', '"launches": 3'))
    reseal(root)
    refused(root, "inconsistent launch count")


def test_a_budget_without_a_round(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert run(root, WORSE_CASES, "--max-launches", "1") == 2
    code, data, text = written(root, tmp_path)
    assert (code, data["schema"], data["rounds"]) == (2, "arci-change-report/10", 0)
    assert data["explanation"] == "Stopped by budget before any evaluated round."
    assert data["stop_reason"] == "stopped by budget before any evaluated round (launches)"
    assert (data["history"], data["tasks"], data["pairs"]) == ([], 20, 0)
    assert rule_line(rule_of(root)) in text.splitlines()


def test_a_failed_launch(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert main(arguments(root, "exit7", *OPTION)) == 3
    code, data, _ = written(root, tmp_path)
    assert (code, data["schema"], data["verdict"]) == (3, "arci-change-report/10", "ERROR")
    assert data["explanation"].startswith("Round 2 ") and "unexpected exit 7" in data["explanation"]
    assert (data["rounds"], len(data["history"]), data["stop_reason"]) == (1, 1, "error")


def test_a_moved_campaign_and_redacted_names(campaigns: Campaigns, tmp_path: Path) -> None:
    root = campaigns("block")
    staged = tmp_path / "evidence"
    stage_evidence(root, staged, include_launch_output=False)
    assert not (staged / "round-001/baseline.stdout").exists()
    assert report_of(staged) == report_of(root)
    _, data, text = written(staged, tmp_path, "--redact-task-ids")
    assert list(data["losses"]) == ["task-001", "task-002", "task-003", "task-005", "task-006"]
    assert "t00" not in text and "t00" not in json.dumps(data)


@pytest.mark.parametrize("fmt", ["junit", "promptfoo"])
def test_a_crash_warning_only_counts(tmp_path: Path, fmt: str) -> None:
    root = tmp_path / "campaign"
    assert crash.campaign(root, "down", fmt, *OPTION) == 0
    code, stored, text = crash.report(root, tmp_path / "report")
    assert code == 0 and "failures in the rounds used" in text
    assert "ARCI read each one as a wrong answer." in text
    assert "would not be" not in text and "stands" not in text
    assert "wrong answer" not in stored


def test_a_plan_has_no_report(tmp_path: Path, capsys: Capture) -> None:
    root = tmp_path / "campaign"
    assert run(root, WORSE_CASES, "--plan-only") == 0
    capsys.readouterr()
    assert main(["change-report", str(root)]) == 3 and capsys.readouterr().out == ""


# --- changed evidence ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("rule", ABSENT),
        ("rule", "interval"),
        ("margin", ABSENT),
        ("margin", "1/10"),
        ("margin", 0.05),
        ("stakes", ABSENT),
        ("stakes", ["1/4"]),
        ("stakes", ["1/2", "1/4"]),
        ("stakes", "1/4"),
        ("max_rounds", 39),
        ("max_rounds", 40.0),
        ("tasks", ["t00"]),
        ("rule_sha256", "0" * 64),
        ("arm_order", [["baseline", "candidate"]] * 40),
    ],
)
def test_each_plan_key_is_checked_against_the_rule(
    campaigns: Campaigns, tmp_path: Path, key: str, value: object
) -> None:
    root = copy(campaigns("budget"), tmp_path)

    def change(plan: dict[str, Any]) -> None:
        assert repr(plan.pop(key)) != repr(value)
        if value is not ABSENT:
            plan[key] = value

    edit_json(root / "plan.json", change)
    reseal(root)
    refused(root, MISMATCH if key != "arm_order" else None)


def test_a_changed_rule_is_refused(campaigns: Campaigns, tmp_path: Path) -> None:
    root = copy(campaigns("block"), tmp_path)
    reseal(root)
    assert report_of(root) == report_of(campaigns("block"))  # the helper itself breaks nothing
    rewrite_rule(root, margin="1/19")
    reseal(root)
    refused(root, MISMATCH)
    # Also with a digest and a plan that agree: the sealed decisions name the old rule.
    digest = rule_of(root).digest()
    (root / "rule.sha256").write_text(digest + "\n")
    order = [list(arm_order(digest, 0, r)) for r in range(1, 41)]
    edit_json(
        root / "plan.json",
        lambda plan: plan.update(margin="1/19", rule_sha256=digest, arm_order=order),
    )
    reseal(root)
    refused(root, "sealed decision differs from replay")


@pytest.mark.parametrize(
    "changes",
    [
        {"max_errored_pairs": 9},
        {"max_rounds": 41},
        {"alpha": "1/10"},
        {"stakes": ["1/2", "1/4"]},
        {"smallest_factor": "1/4"},
        {"cluster": "round"},
        {"floor": "1/2"},
        {"fixed_before_runs": False},
        {"schema_version": "arci-change/2"},
        {"schema_version": "arci-change/3"},
        {"schema_version": "arci-outcomes/1"},
    ],
)
def test_an_invalid_or_relabelled_rule_file_is_refused(
    campaigns: Campaigns, tmp_path: Path, changes: dict[str, object], capsys: Capture
) -> None:
    root = copy(campaigns("budget"), tmp_path)
    capsys.readouterr()  # what the campaign printed, if this test is the first to need it
    rewrite_rule(root, **changes)
    reseal(root)
    refused(root)
    out, err = capsys.readouterr()
    assert out == ""
    assert err == "change-report: verification failed or report destination is invalid\n"


def test_forged_rounds_are_refused(campaigns: Campaigns, tmp_path: Path) -> None:
    source = campaigns("block")

    def forged(name: str, change: Callable[[Path], object]) -> None:
        root = tmp_path / name
        shutil.copytree(source, root)
        change(root)
        reseal(root)
        refused(root)

    def decision(number: int, change: Callable[[dict[str, Any]], object]) -> Callable[[Path], None]:
        """A record that is changed and sealed again."""

        def write(root: Path) -> None:
            path = root / f"round-{number:03d}/decision.json"
            raw = json.loads(path.read_bytes())
            change(raw)
            raw.pop("record_sha256")
            path.write_text(CaseHistoryDecision.create(**raw).model_dump_json(indent=2) + "\n")

        return write

    control = copy(source, tmp_path)
    decision(22, lambda raw: None)(control)
    reseal(control)
    assert report_of(control) == report_of(source)

    forged("wealth", decision(22, lambda raw: raw["history"][0].update(pass_wealth="1.0e+00")))
    forged("crossed", decision(22, lambda raw: raw["history"][20].update(block_crossed=True)))
    forged("previous", decision(22, lambda raw: raw.update(previous_sha256="0" * 64)))
    forged("verdict", decision(22, lambda raw: raw.update(verdict="PASS", exit_code=0)))
    other = {"schema_version": "arci-change-decision/3"}
    forged("schema", lambda r: edit_json(r / "round-022/decision.json", lambda d: d.update(other)))
    forged("one too many", lambda r: shutil.copytree(r / "round-022", r / "round-023"))
    forged("one missing", lambda r: shutil.rmtree(r / "round-010"))
    forged("last missing", lambda r: shutil.rmtree(r / "round-022"))
    old, new, listed = (
        f"{name}.snapshot.csv"
        for name in ("round-003/baseline", "round-003/candidate", "discovery/baseline")
    )
    forged("result", lambda r: shutil.copy(r / old, r / new))
    fewer = "\n".join((source / listed).read_text().splitlines()[:-1]) + "\n"
    forged("discovery", lambda r: (r / listed).write_text(fewer))


def test_without_a_manifest(campaigns: Campaigns, tmp_path: Path) -> None:
    root = copy(campaigns("block"), tmp_path)
    (root / "manifest.json").unlink()
    refused(root, "missing campaign manifest")
    # Also when everything that points at the manifest is gone.
    (root / "provenance.json").unlink()
    transcript = root / "verdict.txt"
    transcript.write_text("".join(transcript.read_text().splitlines(keepends=True)[:-1]))
    refused(root, "incomplete version-2 campaign")


# --- a continued campaign --------------------------------------------------------------


@pytest.fixture(scope="module")
def parts(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The folder of a campaign in three parts that is still paused. The third part is last."""
    work = tmp_path_factory.mktemp("parts")
    assert run_named(work / "one", "block", "--pause-after", "1") == 2
    assert go_on(work / "one", work / "two", "--pause-after", "2") == 2
    assert go_on(work / "two", work / "three", "--pause-after", "1") == 2
    return work


def test_the_report_of_a_continued_campaign(
    campaigns: Campaigns, parts: Path, tmp_path: Path
) -> None:
    code, data, text = written(parts / "three", tmp_path)
    assert (code, data["schema"], data["rounds"]) == (2, "arci-change-report/11", 4)
    assert "Paused after 4 of 40 registered rounds. To go on with the same comparison:" in text
    assert "arci check-change --resume DIR --pause-after 1" in text.splitlines()

    last = tmp_path / "last"
    assert go_on(parts / "three", last) == 1
    code, data, text = written(last, tmp_path)
    whole = campaigns("block")
    assert code == 1 and list(data) == [f.name for f in dataclasses.fields(CaseHistoryReport)] + [
        "parts"
    ]
    assert [(p["rounds"], p["budget"]["launches"]) for p in data["parts"]] == [
        (1, 3),
        (3, 4),
        (4, 2),
        (22, 36),
    ]
    lines = text.splitlines()
    assert "### Parts" in lines and rule_line(rule_of(whole)) in lines
    assert "| 22 | 440 | 81 | 38 | 0 | 0.000530448 | 47.0878 | BLOCK |" in lines
    report = build_report(last)
    assert isinstance(report, ContinuedCaseHistoryReport)
    assert report.parts[-1].budget == report.budget
    # Everything else is the same as without a pause.
    own = {"schema", "budget", "parts"}
    assert {k: v for k, v in vars(report).items() if k not in own} == {
        k: v for k, v in vars(report_of(whole)).items() if k not in own
    }


@pytest.mark.parametrize("name", FORGERIES)
def test_a_changed_part_is_refused(parts: Path, tmp_path: Path, name: str) -> None:
    root = moved(parts / "three", tmp_path)
    assert report_of(root) == report_of(parts / "three")
    FORGERIES[name](root)
    reseal(root)
    with pytest.raises((ValueError, OSError)):
        verify_campaign(root)
    assert main(["change-report", str(root)]) == 3


# --- arci plan change --pilot ----------------------------------------------------------


def test_a_campaign_of_this_rule_is_no_pilot(
    campaigns: Campaigns, tmp_path: Path, capsys: Capture
) -> None:
    root = copy(campaigns("block"), tmp_path)

    def error() -> str:
        capsys.readouterr()
        assert main(["plan", "change", "--pilot", str(root), "--max-rounds", "5"]) == 3
        out, err = capsys.readouterr()
        assert out == ""
        return err

    assert error() == "error: pilot projection is not available for the case-history rule\n"
    # A rule file that cannot be read is refused as for the other rules, and quotes no value.
    rewrite_rule(root, max_errored_pairs=9)
    assert error() == "error: rule.max_errored_pairs: invalid campaign rule\n"
    rewrite_rule(root, private=1)
    assert error() == "error: rule.<extra field>: unknown rule field\n"


# --- the GitHub Action -----------------------------------------------------------------


def test_the_action_names_the_rule_and_does_not_require_a_cap(tmp_path: Path) -> None:
    description = ACTION["inputs"]["rule"]["description"]
    assert (
        "case-history (arci-change/9, not recommended yet)" in description
        and "opt-in" in description
    )
    assert "at most 40, which is the default" in ACTION["inputs"]["max-rounds"]["description"]
    summary = tmp_path / "summary"
    env = dict(MODE="check-change", MANIFEST="", BASELINE="old", CANDIDATE="new", OUT_DIR="new")
    env |= {"RULE": "case-history", "MAX_ROUNDS": "", "GITHUB_STEP_SUMMARY": str(summary)}
    assert run_step(VALIDATE, tmp_path, env) == 0
    assert run_step(VALIDATE, tmp_path, env | {"MAX_ROUNDS": "12"}) == 0 and not summary.exists()
    assert run_step(VALIDATE, tmp_path, env | {"RULE": "Case-history"}) == 3
    assert summary.read_text() == (
        BARE + "\nRefused before any launch: rule must be interval, case-history or unset\n"
    )


def test_the_action_passes_the_rule_through(tmp_path: Path) -> None:
    given = {"RULE": "case-history", "MARGIN": "1/20", "MAX_ROUNDS": "30"}
    assert run_step("campaign", tmp_path, stub(tmp_path) | given) == 0
    argv = json.loads((tmp_path / "argv").read_text())
    assert argv[10:] == ["--margin", "1/20", "--max-rounds", "30", *OPTION]


@pytest.mark.parametrize(
    ("candidate", "inputs", "verdict", "cap"),
    [
        ("old", {"MARGIN": "1/20", "MAX_ROUNDS": "12"}, Verdict.PASS, 12),
        ("new", {}, Verdict.BLOCK, 40),
    ],
)
def test_the_action_publishes_the_verified_report(
    tmp_path: Path, candidate: str, inputs: dict[str, str], verdict: Verdict, cap: int
) -> None:
    env = real(tmp_path, candidate, RULE="case-history", **inputs)
    code, summary = in_action(tmp_path, env)
    assert code == str(EXIT_CODES[verdict])
    report = Path(outputs(tmp_path / "outputs")["report"])
    assert summary == report.read_text()
    assert summary.startswith(f"## VERDICT: {verdict} (exit {code})\n")
    margin = "1/20, 5 points" if inputs else "1/10, 10 points"
    assert f"\nCase-history rule (arci-change/9), experimental: margin {margin}; " in summary
    rounds = len(records(tmp_path / "campaign"))
    assert f"| {rounds} / {cap} | crossing |" in summary and "Refused before" not in summary
    gate = {"CAMPAIGN_CODE": code, "REPORT": str(report), "ALLOW_INCONCLUSIVE": "false"}
    assert run_step("change_gate", tmp_path, env | gate) == int(code)


@pytest.mark.parametrize(
    ("inputs", "message", "launched"),
    [
        (
            {"FLOOR": "1/2", "CRITICAL": "a\nb", "BLOCK_ABOVE": "1/50", "CLUSTER": "round"},
            "--rule case-history cannot be combined with --floor, --critical, --cluster round, "
            "--block-above",
            False,
        ),
        ({"MAX_ROUNDS": "41"}, "--rule case-history requires --max-rounds from 1 to 40", False),
        ({"MARGIN": "2/40"}, "--margin: rational must be in lowest terms", False),
        # The command-line parser takes this for an option. Python 3.14 reads -1/20 as a value.
        ({"MARGIN": "-x"}, "the value given for --margin is not valid", False),
        ({"MAX_ROUNDS": "forty"}, "the value given for --max-rounds is not valid", False),
        (
            {"MAX_ROUNDS": "2"},
            "--max-rounds 2 with --margin 1/10 cannot reach PASS on 20 tasks, even if both "
            "versions always agree. Use more rounds (at most 40), a larger margin or more tasks",
            True,
        ),
    ],
)
def test_a_refusal_reaches_the_job_summary(
    tmp_path: Path, inputs: dict[str, str], message: str, launched: bool
) -> None:
    env = real(tmp_path, RULE="case-history", **inputs)
    code, summary = in_action(tmp_path, env)
    assert code == "3" and (tmp_path / "campaign").exists() == launched
    assert summary == (
        BARE + "\nRefused before any evaluated launch:\n\n```text\n" + message + "\n```\n"
    )
    assert "report" not in outputs(tmp_path / "outputs")
    gate = {"CAMPAIGN_CODE": code, "REPORT": "", "ALLOW_INCONCLUSIVE": "true"}
    assert run_step("change_gate", tmp_path, env | gate) == 3
