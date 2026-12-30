"""Record 0052: arci change-report, arci plan change --pilot and the GitHub Action."""

from __future__ import annotations

import dataclasses
import json
import shutil
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

from arci.change_manifest import stage_evidence
from arci.change_random_order import RandomOrderDecision, assumptions, rule_line
from arci.change_report import (
    ContinuedRandomOrderReport,
    RandomOrderReport,
    Report,
    build_report,
    markdown,
    verify_campaign,
)
from arci.change_rule import scope_line
from arci.cli import main
from arci.schema import EXIT_CODES, Verdict
from arci.suite_schedule import arm_order
from tests.unit.action.test_change_mode import ACTION, outputs, run_step
from tests.unit.action.test_interval_inputs import BARE, VALIDATE, real, stub
from tests.unit.action.test_interval_inputs import campaign as in_action
from tests.unit.change import test_crash_warning as crash
from tests.unit.change.test_continue_campaign import FORGERIES, at, edit_json, go_on, moved
from tests.unit.change.test_interval_campaign import arguments, calls
from tests.unit.change.test_interval_report import (
    ABSENT,
    MISMATCH,
    copy,
    reseal,
    rewrite_rule,
    written,
)
from tests.unit.change.test_random_order_campaign import (
    CAMPAIGNS,
    OPTION,
    SEED,
    WORSE_CASES,
    Rounds,
    played,
    ran_first,
    records,
    rule_of,
    run,
    run_named,
)

Capture = pytest.CaptureFixture[str]
Campaigns = Callable[[str], Path]

# One of 20 cases always loses, and the margin is that loss. So neither wealth reaches 40.
STEADY: Rounds = [[(1, 0)] + [(1, 1)] * 19] * 40
MARGIN = ("--margin", "1/20")
REPORT_1 = [f.name for f in dataclasses.fields(Report)]


@pytest.fixture(scope="module", autouse=True)
def outside() -> Iterator[None]:
    """Every campaign here runs outside a checkout and GitHub Actions, and draws one seed."""

    def drawn(_: int) -> str:
        return SEED

    with pytest.MonkeyPatch.context() as patch:
        patch.delenv("GITHUB_ACTIONS", raising=False)
        patch.setattr("arci.change_random_order.secrets.token_hex", drawn)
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


def report_of(root: Path) -> RandomOrderReport:
    report = build_report(root)
    assert isinstance(report, RandomOrderReport)
    return report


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
    assert list(data) == [*REPORT_1, "rule", "tasks", "terms"]
    history, budget = data.pop("history"), data.pop("budget")
    k = len(history)
    rows = WORSE_CASES[:k]
    lost = [sum(row[i] == (1, 0) for row in rows) for i in range(20)]
    assert (budget["launches"], budget["caps"], budget["reasons"]) == (1 + 2 * k, {}, [])
    assert data.pop("provenance")["arci_version"]
    assert data.pop("coverage").startswith("Manifest sizes and digests verified.")
    assert data == {
        "schema": "arci-change-report/12",
        "verdict": "BLOCK",
        "exit_code": 1,
        "explanation": records(root)[-1].reasons[0],
        "margin": "1/20",
        "baseline_passes": sum(pair[0] for row in rows for pair in row if pair),
        "candidate_passes": sum(pair[1] for row in rows for pair in row if pair),
        "pairs": 20 * k,
        "rounds": k,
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
        "losses": {f"t{i:02d}": n for i, n in enumerate(lost) if n >= 2},
        "assumptions": assumptions(),
        "replay": "Run `arci verdict` with the registered rule and both arms' scored "
        "snapshots in round order. Exclude discovery.",
        "rule": "random-order",
        "tasks": 20,
        "terms": rule_line(rule_of(root)),
    }
    assert list(history[-1])[-4:] == [
        "errored_pairs",
        "old_first",
        "baseline_passes_this_round",
        "candidate_passes_this_round",
    ]
    assert [type(look["old_first"]) for look in history] == [bool] * k


@pytest.mark.parametrize("name", CAMPAIGNS)
def test_every_round_says_what_ran_first(campaigns: Campaigns, tmp_path: Path, name: str) -> None:
    pairs, margin, cap, verdict = CAMPAIGNS[name]
    root = campaigns(name)
    code, data, text = written(root, tmp_path)
    assert (code, data["verdict"]) == (EXIT_CODES[verdict], verdict)
    stop = {"INCONCLUSIVE": "cap", "ERROR": "error"}.get(verdict, "crossing")
    assert (data["margin"], data["cap"], data["stop_reason"]) == (margin, cap, stop)
    k = len(data["history"])
    order = ran_first(root)  # written by the commands themselves
    assert [look["old_first"] for look in data["history"]] == order and k == data["rounds"]
    lines = text.splitlines()
    table = lines.index("### Evidence by round") + 2
    assert lines[table : table + 2] == [
        "| Round | Ran first | Old passed, this round | New passed, this round | Pairs | Losses "
        "| Gains | Errored | PASS wealth | BLOCK wealth | Verdict |",
        "|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    wealths = played(margin, cap, pairs[:k], order)
    for r, (shown, first, wealth) in enumerate(
        zip(data["history"], order, wealths, strict=True), 1
    ):
        seen = [pair for row in pairs[:r] for pair in row]
        now = pairs[r - 1]
        assert (shown["round"], shown["pairs"]) == (r, len(seen))
        assert (shown["losses"], shown["gains"], shown["errored_pairs"]) == (
            seen.count((1, 0)),
            seen.count((0, 1)),
            seen.count(None),
        )
        assert [float(shown[f"{side}_wealth"]) for side in ("pass", "block")] == [
            float(value) for value in wealth
        ]
        crossed = [
            side
            for side, value in zip(("PASS", "BLOCK"), wealth, strict=True)
            if float(value) >= 40
        ]
        assert shown["crossed"] == (", ".join(crossed) or "none")
        assert shown["verdict"] == (verdict if r == k else "INCONCLUSIVE")
        # In an errored pair of these campaigns the old version passed and the new one has an error.
        passed = [f"{arm}_passes_this_round" for arm in ("baseline", "candidate")]
        assert [shown[name] for name in passed] == [
            sum(pair is None or pair[0] for pair in now),
            sum(pair is not None and pair[1] for pair in now),
        ]
        cells = [shown[cell] for cell in (*passed, "pairs", "losses", "gains", "errored_pairs")]
        cells += [shown["pass_wealth"], shown["block_wealth"], shown["verdict"]]
        row = [r, "old" if first else "new", *cells]
        assert lines[table + 1 + r] == f"| {' | '.join(map(str, row))} |"
    assert len(set(order)) == 2


def test_the_markdown_of_a_block(campaigns: Campaigns, tmp_path: Path, capsys: Capture) -> None:
    root = campaigns("block")
    _, data, text = written(root, tmp_path)
    capsys.readouterr()
    assert main(["change-report", str(root)]) == 1
    assert capsys.readouterr().out == text
    lines = text.splitlines()
    assert lines[:8] == [
        "## VERDICT: BLOCK (exit 1)",
        "",
        scope_line(20),
        "",
        data["explanation"],
        "",
        "Look at these tasks first:",
        "",
    ]
    assert (
        "Random-order rule (arci-change/10), experimental: margin 1/20, 5 points; no PASS or BLOCK "
        "before round 6; 20 tasks; 40 planned rounds."
    ) in lines
    assert (
        '"Ran first" is the version whose launch came first in that round. A random draw before '
        "round 1 decided it."
    ) in lines
    assert assumptions() in text
    for absent in ("Main margin", "Threshold", "Crossing", "Cluster", "Critical"):
        assert absent not in text


def test_both_wealths_in_one_round(campaigns: Campaigns) -> None:
    """The proof allows either verdict then, and ARCI takes BLOCK."""
    found = verify_campaign(campaigns("block"))
    note = "both wealths have reached 40. Then the verdict is BLOCK."
    assert note not in markdown(found.report, found.counts)
    *before, last = found.report.history
    both = dataclasses.replace(last, pass_wealth="41.0000", crossed="PASS, BLOCK")
    changed = dataclasses.replace(found.report, history=[*before, both])
    assert f"In round {last.round} {note}" in markdown(changed, found.counts).splitlines()


def test_errored_pairs(campaigns: Campaigns, tmp_path: Path) -> None:
    _, data, text = written(campaigns("too many errors"), tmp_path)
    assert data["explanation"] == (
        "At round 3, 8 errored pairs exceeded the registered tolerance of 4."
    )
    assert "## VERDICT: ERROR (exit 3)" in text and scope_line(20) not in text
    _, data, text = written(campaigns("few errors"), tmp_path)
    assert [flag[:7] for flag in data["flags"]] == ["Round 2", "Round 3"]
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
    assert code == 2 and data["schema"] == "arci-change-report/12"
    assert (data["rounds"], data["cap"]) == (2, 40)
    assert data["stop_reason"] == "stopped by budget (launches)"
    assert data["explanation"] == records(campaigns("budget"))[-1].reasons[0]
    lines = text.splitlines()
    assert (
        "Paused after 2 of 40 registered rounds. This rule gives no PASS or BLOCK before round 6. "
        "To go on with the same comparison:"
    ) in lines
    assert "arci check-change --resume DIR --pause-after 2" in lines


def test_a_budget_without_a_round(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert run(root, WORSE_CASES, "--max-launches", "1") == 2
    code, data, text = written(root, tmp_path)
    assert (code, data["schema"], data["rounds"]) == (2, "arci-change-report/12", 0)
    assert data["explanation"] == "Stopped by budget before any evaluated round."
    assert data["stop_reason"] == "stopped by budget before any evaluated round (launches)"
    assert (data["history"], data["tasks"], data["pairs"]) == ([], 20, 0)
    assert data["assumptions"] == assumptions() and data["cluster"] == "none"
    assert rule_line(rule_of(root)) in text.splitlines()


def test_a_failed_launch(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert main(arguments(root, "exit7", *OPTION)) == 3
    code, data, _ = written(root, tmp_path)
    assert (code, data["schema"], data["verdict"]) == (3, "arci-change-report/12", "ERROR")
    assert data["explanation"].startswith("Round 2 ") and "unexpected exit 7" in data["explanation"]
    assert (data["rounds"], len(data["history"]), data["stop_reason"]) == (1, 1, "error")


def test_the_report_names_the_errored_pairs_of_listed_tasks(tmp_path: Path) -> None:
    """Above the list, and only in the Markdown."""
    start = "The list of tasks that got worse on their own leaves out errored pairs. "
    rounds: Rounds = [[None if r == 3 else (1, 0)] + [(1, 1)] * 99 for r in range(20)]
    root = tmp_path / "open"
    assert run(root, rounds, "--margin", "1/100", "--max-rounds", "20") == 2
    _, data, text = written(root, tmp_path, "--redact-task-ids")
    lines = text.splitlines()
    (at,) = [i for i, line in enumerate(lines) if line.startswith(start)]
    assert lines[at].startswith(start + "The tasks in it had 1. ") and lines[at + 1] == ""
    assert at < lines.index("### Tasks that got worse on their own")
    assert start not in json.dumps(data)


def test_a_moved_campaign_and_redacted_names(campaigns: Campaigns, tmp_path: Path) -> None:
    root = campaigns("block")
    staged = tmp_path / "evidence"
    stage_evidence(root, staged, include_launch_output=False)
    assert not (staged / "round-001/baseline.stdout").exists()
    assert report_of(staged) == report_of(root)
    _, data, text = written(staged, tmp_path, "--redact-task-ids")
    assert data["losses"] and all(name.startswith("task-0") for name in data["losses"])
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


def test_a_low_launch_is_named(campaigns: Campaigns, tmp_path: Path) -> None:
    _, data, text = written(campaigns("dead launch"), tmp_path)
    assert "**Warning.** In at least 1 of the 20 rounds used, the candidate" in text
    assert "Candidate: round 4 (0 of 30)." in text and "Warning" not in json.dumps(data)


def test_a_plan_has_no_report(tmp_path: Path, capsys: Capture) -> None:
    root = tmp_path / "campaign"
    assert run(root, WORSE_CASES, "--plan-only") == 0
    capsys.readouterr()
    assert main(["change-report", str(root)]) == 3 and capsys.readouterr().out == ""


# --- changed evidence ------------------------------------------------------------------


def order_of(seed: str, root: Path) -> list[list[str]]:
    rule = rule_of(root).model_copy(update={"order_seed": seed})
    return [list(arm_order(rule.digest(), 0, r)) for r in range(1, rule.max_rounds + 1)]


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("rule", ABSENT),
        ("rule", "case-history"),
        ("margin", ABSENT),
        ("margin", "1/10"),
        ("margin", 0.05),
        ("max_rounds", 39),
        ("max_rounds", 40.0),
        ("tasks", ["t00"]),
        ("rule_sha256", "0" * 64),
        ("arm_order", ABSENT),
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


@pytest.mark.parametrize("change", ["first", "last", "all", "another draw", "one short"])
def test_an_order_that_does_not_fit_the_digest_is_refused(
    campaigns: Campaigns, tmp_path: Path, change: str
) -> None:
    """The order in plan.json is that of the rule in rule.yaml, in every round of the plan.

    Only the order is wrong here: the launches of each round are complete, and the campaign is
    sealed again. So nothing but the check against the digest can refuse it.
    """
    root = copy(campaigns("budget"), tmp_path)
    reseal(root)
    assert report_of(root) == report_of(campaigns("budget"))  # the helper itself breaks nothing
    order = order_of(SEED, root)
    assert json.loads((root / "plan.json").read_text())["arm_order"] == order
    if change == "first":
        order[0].reverse()
    elif change == "last":  # a round that never ran
        order[-1].reverse()
    elif change == "all":
        for arms in order:
            arms.reverse()
    elif change == "another draw":
        order = order_of("0" * 64, root)
    else:
        order.pop()
    edit_json(root / "plan.json", lambda plan: plan.update(arm_order=order))
    reseal(root)
    refused(root, MISMATCH)


def test_a_rule_with_another_draw_is_refused(campaigns: Campaigns, tmp_path: Path) -> None:
    root = copy(campaigns("block"), tmp_path)
    rewrite_rule(root, order_seed="0" * 64)
    reseal(root)
    refused(root, MISMATCH)
    # Also with a digest and a plan that agree: the sealed decisions name the old rule.
    digest, order = rule_of(root).digest(), order_of("0" * 64, root)
    (root / "rule.sha256").write_text(digest + "\n")
    edit_json(root / "plan.json", lambda plan: plan.update(rule_sha256=digest, arm_order=order))
    reseal(root)
    refused(root, "sealed decision differs from replay")


@pytest.mark.parametrize(
    "changes",
    [
        {"max_errored_pairs": 9},
        {"max_rounds": 41},
        {"max_rounds": 5},
        {"alpha": "1/10"},
        {"order_seed": "5E" * 32},
        {"order_seed": "5e" * 31},
        {"order_seed": 5},
        {"first_verdict_round": 5},
        {"shares": ["1/4", "3/4"]},
        {"cluster": "round"},
        {"floor": "1/2"},
        {"fixed_before_runs": False},
        {"schema_version": "arci-change/2"},
        {"schema_version": "arci-change/9"},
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
    k = len(records(source))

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
            path.write_text(RandomOrderDecision.create(**raw).model_dump_json(indent=2) + "\n")

        return write

    def flip(raw: dict[str, Any]) -> None:
        raw["history"][0]["old_first"] = not raw["history"][0]["old_first"]

    control = copy(source, tmp_path)
    decision(k, lambda raw: None)(control)
    reseal(control)
    assert report_of(control) == report_of(source)

    forged("wealth", decision(k, lambda raw: raw["history"][0].update(pass_wealth="1.0e+00")))
    forged("order", decision(k, flip))
    forged("previous", decision(k, lambda raw: raw.update(previous_sha256="0" * 64)))
    forged("verdict", decision(k, lambda raw: raw.update(verdict="PASS", exit_code=0)))
    other = {"schema_version": "arci-change-decision/9"}
    last = f"round-{k:03d}"
    forged("schema", lambda r: edit_json(r / last / "decision.json", lambda d: d.update(other)))
    forged("one too many", lambda r: shutil.copytree(r / last, r / f"round-{k + 1:03d}"))
    forged("one missing", lambda r: shutil.rmtree(r / "round-005"))
    forged("last missing", lambda r: shutil.rmtree(r / last))
    old, new = (f"round-003/{arm}.snapshot.csv" for arm in ("baseline", "candidate"))
    forged("result", lambda r: shutil.copy(r / old, r / new))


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
    assert (code, data["schema"], data["rounds"]) == (2, "arci-change-report/13", 4)
    assert "Paused after 4 of 40 registered rounds. This rule gives no PASS or BLOCK " in text
    assert "arci check-change --resume DIR --pause-after 1" in text.splitlines()

    last, whole = tmp_path / "last", campaigns("block")
    assert go_on(parts / "three", last) == 1
    code, data, text = written(last, tmp_path)
    names = [f.name for f in dataclasses.fields(RandomOrderReport)]
    assert code == 1 and list(data) == [*names, "parts"]
    k = len(records(whole))
    assert [(p["rounds"], p["budget"]["launches"]) for p in data["parts"]] == [
        (1, 3),
        (3, 4),
        (4, 2),
        (k, 2 * (k - 4)),
    ]
    lines = text.splitlines()
    assert "### Parts" in lines and rule_line(rule_of(whole)) in lines
    assert [*calls(parts / "three"), *calls(last)] == calls(whole)
    report = build_report(last)
    assert isinstance(report, ContinuedRandomOrderReport)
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

    assert error() == "error: pilot projection is not available for the random-order rule\n"
    # A rule file that cannot be read is refused as for the other rules, and quotes no value.
    rewrite_rule(root, max_errored_pairs=9)
    assert error() == "error: rule.max_errored_pairs: invalid campaign rule\n"
    rewrite_rule(root, max_errored_pairs=8, order_seed="private")
    assert error() == "error: rule.order_seed: invalid campaign rule\n"
    rewrite_rule(root, private=1)
    assert error() == "error: rule.<extra field>: unknown rule field\n"


# --- the GitHub Action -----------------------------------------------------------------


def test_the_action_names_the_rule_and_does_not_require_a_cap(tmp_path: Path) -> None:
    description = ACTION["inputs"]["rule"]["description"]
    assert "random-order (arci-change/10, not recommended yet)" in description
    assert "opt-in" in description
    assert "ARCI draws at random which version runs first in each round" in description
    rounds = ACTION["inputs"]["max-rounds"]["description"]
    assert "rule: random-order it can be from 6 to 40, and 40 is the default" in rounds
    summary = tmp_path / "summary"
    env = dict(MODE="check-change", MANIFEST="", BASELINE="old", CANDIDATE="new", OUT_DIR="new")
    env |= {"RULE": "random-order", "MAX_ROUNDS": "", "GITHUB_STEP_SUMMARY": str(summary)}
    assert run_step(VALIDATE, tmp_path, env) == 0
    assert run_step(VALIDATE, tmp_path, env | {"MAX_ROUNDS": "12"}) == 0 and not summary.exists()
    assert run_step(VALIDATE, tmp_path, env | {"RULE": "random"}) == 3


def test_the_action_passes_the_rule_through(tmp_path: Path) -> None:
    given = {"RULE": "random-order", "MARGIN": "1/20", "MAX_ROUNDS": "30"}
    assert run_step("campaign", tmp_path, stub(tmp_path) | given) == 0
    argv = json.loads((tmp_path / "argv").read_text())
    assert argv[10:] == ["--margin", "1/20", "--max-rounds", "30", *OPTION]


@pytest.mark.parametrize(
    ("candidate", "inputs", "verdicts"),
    [
        ("old", {"MARGIN": "1/5", "MAX_ROUNDS": "20"}, {Verdict.PASS}),
        ("new", {}, {Verdict.BLOCK}),
    ],
)
def test_the_action_publishes_the_verified_report(
    tmp_path: Path, candidate: str, inputs: dict[str, str], verdicts: set[Verdict]
) -> None:
    env = real(tmp_path, candidate, RULE="random-order", **inputs)
    code, summary = in_action(tmp_path, env)
    assert code in {str(EXIT_CODES[verdict]) for verdict in verdicts}
    report = Path(outputs(tmp_path / "outputs")["report"])
    assert summary == report.read_text()
    margin = "1/5, 20 points" if inputs else "1/10, 10 points"
    assert f"\nRandom-order rule (arci-change/10), experimental: margin {margin}; " in summary
    assert "| Round | Ran first |" in summary and "Refused before" not in summary
    gate = {"CAMPAIGN_CODE": code, "REPORT": str(report), "ALLOW_INCONCLUSIVE": "false"}
    assert run_step("change_gate", tmp_path, env | gate) == int(code)


@pytest.mark.parametrize(
    ("inputs", "message", "launched"),
    [
        (
            {"FLOOR": "1/2", "CRITICAL": "a\nb", "BLOCK_ABOVE": "1/50", "CLUSTER": "round"},
            "--rule random-order cannot be combined with --floor, --critical, --cluster round, "
            "--block-above",
            False,
        ),
        ({"MAX_ROUNDS": "41"}, "--rule random-order requires --max-rounds from 6 to 40", False),
        ({"MARGIN": "2/40"}, "--margin: rational must be in lowest terms", False),
        (
            {"MAX_ROUNDS": "6", "MARGIN": "1/50"},
            "--max-rounds 6 with --margin 1/50 cannot reach PASS on 20 tasks if both versions "
            "always agree. Use more rounds (at most 40), a larger margin or more tasks (at most "
            "400)",
            True,
        ),
    ],
)
def test_a_refusal_reaches_the_job_summary(
    tmp_path: Path, inputs: dict[str, str], message: str, launched: bool
) -> None:
    env = real(tmp_path, RULE="random-order", **inputs)
    code, summary = in_action(tmp_path, env)
    assert code == "3" and (tmp_path / "campaign").exists() == launched
    assert summary == (
        BARE + "\nRefused before any evaluated launch:\n\n```text\n" + message + "\n```\n"
    )
    assert "report" not in outputs(tmp_path / "outputs")
