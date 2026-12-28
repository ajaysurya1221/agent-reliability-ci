"""Record 0049 on the command line: campaigns, replays, paused campaigns and every refusal."""

from __future__ import annotations

import json
import shlex
import sys
from collections.abc import Sequence
from fractions import Fraction
from pathlib import Path
from random import Random
from typing import Any

import pytest
import yaml

from arci import change, change_resume
from arci.case_history_replay import load_registered_rule
from arci.change_case_history import (
    CaseHistoryDecision,
    CaseHistoryRule,
    assumptions,
    render_case_history,
)
from arci.change_manifest import verify_manifest
from arci.change_next import Pause, Standing, next_steps, terminal
from arci.change_rule import scope_line
from arci.cli import main
from arci.crashes import CAVEAT
from arci.schema import EXIT_CODES, Verdict
from arci.suite_schedule import arm_order
from arci.suite_stats import wealth_text
from tests.unit.change import against_repo, case_history_oracle
from tests.unit.change import test_crash_warning as crash
from tests.unit.change.against_repo import WORSE, Repo
from tests.unit.change.case_history_oracle import Pair
from tests.unit.change.test_continue_campaign import refusal, verdict_text
from tests.unit.change.test_interval_campaign import arguments, calls, replay, verdict_section

Capture = pytest.CaptureFixture[str]
Rounds = Sequence[Sequence[Pair]]
OPTION = ("--rule", "case-history")

# Both versions read their results of a round from one table: a letter for each case.
AGENT = """
import json, os, sys
from pathlib import Path
table, out = map(Path, sys.argv[1:])
arm, r = os.environ["ARCI_CHANGE_ARM"], int(os.environ["ARCI_CHANGE_ROUND"])
with (out.parent.parent.parent / "calls.jsonl").open("a") as calls:
    print(json.dumps([r, arm]), file=calls)
said = {"p": "pass", "f": "fail", "e": "error"}
row = json.loads(table.read_text())[arm][max(r, 1) - 1]
rows = (f"t{i:02d},{said[letter]}\\n" for i, letter in enumerate(row))
out.write_text("task_id,outcome\\n" + "".join(rows))
"""


Laws = Sequence[tuple[float, float]]


def drawn(seed: int, rounds: int, laws: Laws, passing: int, failing: int) -> list[list[Pair]]:
    """One chance of a loss and one of a gain for each case, then cases that never change."""
    rng = Random(seed)
    kinds = ((1, 0), (0, 1), (1, 1), (0, 0))

    def pair(loss: float, gain: float) -> Pair:
        tie = (1 - loss - gain) / 2
        return rng.choices(kinds, (loss, gain, tie, tie))[0]

    return [
        [*(pair(*law) for law in laws), *[(1, 1)] * passing, *[(0, 0)] * failing]
        for _ in range(rounds)
    ]


WORSE_CASES = drawn(8, 40, [*[(1, 0)] * 4, (0, 1), (0.6, 0.1), (0.3, 0.2), (0.2, 0.2)], 8, 4)
SAME_CASES = drawn(47, 40, [(1, 0), (0, 1), (0.3, 0.4), (0.2, 0.2), (0.2, 0.2)], 15, 10)
FEW_ERRORS = [[None if (r, i) in ((1, 0), (2, 5)) else d for i, d in enumerate(row)]
              for r, row in enumerate(WORSE_CASES)]  # fmt: skip
MANY_ERRORS = [WORSE_CASES[0], *[[None] * 4 + list(row[4:]) for row in WORSE_CASES[1:]]]
# In round 4 nothing worked while the new version ran.
DEAD_LAUNCH = [[(pair[0], 0) if r == 4 and pair else pair for pair in row]
               for r, row in enumerate(SAME_CASES, 1)]  # fmt: skip
CAMPAIGNS: dict[str, tuple[Rounds, str, int, Verdict]] = {
    # the pairs, the margin, --max-rounds, the verdict
    "block": (WORSE_CASES, "1/20", 40, Verdict.BLOCK),
    "pass": (SAME_CASES, "1/10", 40, Verdict.PASS),
    "undecided": (WORSE_CASES, "1/10", 7, Verdict.INCONCLUSIVE),
    "few errors": (FEW_ERRORS, "1/20", 40, Verdict.BLOCK),
    "too many errors": (MANY_ERRORS, "1/10", 20, Verdict.ERROR),
    "dead launch": (DEAD_LAUNCH, "1/20", 20, Verdict.INCONCLUSIVE),
}
# Which side waits at which round ends, and why. The other campaigns have no such round.
WAITS: dict[str, dict[tuple[str, str], list[int]]] = {
    "pass": {("pass", "round"): [4, 5]},
    "few errors": {("block", "spread"): [8]},
    "dead launch": {
        ("block", "round"): [4, 5],
        ("block", "spread"): [6, 7, 8, 9],
        ("block", "lead"): list(range(10, 21)),
        ("pass", "spread"): [16, 17, 18, 19, 20],
    },
}


def commands(folder: Path, pairs: Rounds) -> list[str]:
    table = {
        "baseline": ["".join("p" if d is None else "fp"[d[0]] for d in row) for row in pairs],
        "candidate": ["".join("e" if d is None else "fp"[d[1]] for d in row) for row in pairs],
    }
    (folder / "table.json").write_text(json.dumps(table))
    (folder / "agent.py").write_text(AGENT)
    agent = [sys.executable, str(folder / "agent.py"), str(folder / "table.json"), "{out}"]
    return ["--baseline", shlex.join(agent), "--candidate", shlex.join(agent)]


def run(root: Path, pairs: Rounds, *options: str) -> int:
    root.parent.mkdir(exist_ok=True)
    sides = commands(root.parent, pairs)
    fixed = ("--format", "csv", "--out-dir", str(root), *OPTION)
    return main(["check-change", *sides, *fixed, *options])


def run_named(root: Path, name: str, *options: str) -> int:
    pairs, margin, cap, _ = CAMPAIGNS[name]
    return run(root, pairs, "--margin", margin, "--max-rounds", str(cap), *options)


def records(root: Path) -> list[CaseHistoryDecision]:
    found: list[CaseHistoryDecision] = []
    for path in sorted(root.glob("round-*/decision.json")):
        found.append(CaseHistoryDecision.model_validate_json(path.read_bytes()))
        assert found[-1].validate_seal()
    return found


def bare(record: CaseHistoryDecision) -> dict[str, Any]:
    """A decision without its seals and the folders of its inputs."""
    fields = record.model_dump(exclude={"record_sha256", "previous_sha256"})
    for item in fields["inputs"]:
        item["path"] = Path(item["path"]).name
    return fields


def assert_replays(root: Path, folder: Path) -> None:
    """arci verdict gives the record of every round end, the same bytes with its predecessor."""
    paths = sorted(root.glob("round-*/decision.json"))
    for i, path in enumerate(paths):
        sealed = CaseHistoryDecision.model_validate_json(path.read_bytes())
        alone, chained = folder / f"alone-{i}.json", folder / f"chained-{i}.json"
        assert replay(root, alone, i + 1) == sealed.exit_code
        assert bare(CaseHistoryDecision.model_validate_json(alone.read_bytes())) == bare(sealed)
        previous = ["--previous", str(paths[i - 1])] if i else []
        assert replay(root, chained, i + 1, *previous) == sealed.exit_code
        assert chained.read_bytes() == path.read_bytes()


# --- a campaign ------------------------------------------------------------------------


@pytest.mark.parametrize("name", CAMPAIGNS)
def test_a_campaign_agrees_with_the_contract(tmp_path: Path, name: str) -> None:
    pairs, margin, cap, verdict = CAMPAIGNS[name]
    root = tmp_path / "campaign"
    assert run_named(root, name) == EXIT_CODES[verdict]
    found = records(root)
    last = found[-1]
    assert last.verdict is verdict and last.last_round_evaluated == len(found)
    expected = case_history_oracle.campaign(Fraction(margin), cap, pairs[: len(found)])
    assert [
        (
            look.round,
            look.errored_pairs,
            (look.pass_wealth, look.pass_crossed, look.pass_hold),
            (look.block_wealth, look.block_crossed, look.block_hold),
            look.verdict,
        )
        for look in last.history
    ] == [
        (
            look.round,
            look.errored_pairs,
            *(
                (wealth_text(look.wealth[side]), look.crossed[side], look.hold[side])
                for side in case_history_oracle.SIDES
            ),
            look.verdict,
        )
        for look in expected
    ]
    held: dict[tuple[str, str], list[int]] = {}
    for look in expected:
        for side in case_history_oracle.SIDES:
            if hold := look.hold[side]:
                held.setdefault((side, hold), []).append(look.round)
    assert held == WAITS.get(name, {})
    for i, record in enumerate(found):
        assert record.history == last.history[: i + 1]
        assert record.previous_sha256 == (found[i - 1].record_sha256 if i else None)
        assert record.verdict is (verdict if record is last else Verdict.INCONCLUSIVE)
    # Discovery is not scored, and no launch follows the decision.
    order = [arm_order(last.rule_sha256 or "", 0, r) for r in range(1, len(found) + 1)]
    assert calls(root) == [
        [0, "baseline"],
        *([r, arm] for r, arms in enumerate(order, 1) for arm in arms),
    ]
    section = verdict_section(root)
    rendered = render_case_history(last).splitlines()
    assert section[1 : 1 + len(rendered)] == rendered
    assert rendered[0] == f"VERDICT: {verdict} (exit {EXIT_CODES[verdict]})"
    assert "\n".join(section).count("VERDICT:") == 1
    assert assumptions() + f"\nFiles in {root}:\n" in "\n".join(section)
    stop = {"INCONCLUSIVE": "cap", "ERROR": "error"}.get(verdict, "crossing")
    manifest = verify_manifest(root)
    assert (manifest.verdict_line, manifest.stop_reason) == (rendered[0], stop)
    assert_replays(root, tmp_path)


def test_the_registration_and_the_words(tmp_path: Path, capsys: Capture) -> None:
    root = tmp_path / "campaign"
    assert run_named(root, "block") == 1
    out = capsys.readouterr().out
    line = (
        "Case-history rule (arci-change/9), experimental: margin 1/20, 5 points; no PASS or BLOCK "
        "before round 6; 20 tasks; 40 planned rounds."
    )
    assert out.splitlines()[:7] == [
        "arci check-change plan: 20 tasks, 40 rounds, at most 81 launches including discovery.",
        line,
        "This rule gives no PASS or BLOCK before round 6 (13 launches including discovery).",
        "Earliest BLOCK: round 6 (all losses).",
        "Earliest PASS: round 6 (all gains).",
        "PASS if every task always passes with both versions: round 7. "
        "These are extremes, not estimates.",
        "arci check-change verdict",
    ]
    assert out.endswith((root / "verdict.txt").read_text())
    rule = load_registered_rule(root / "rule.yaml")
    assert isinstance(rule, CaseHistoryRule)
    assert yaml.safe_load((root / "rule.yaml").read_text()) == rule.rule_fields()
    assert (rule.margin, rule.max_rounds, rule.max_errored_pairs) == ("1/20", 40, 8)
    digest = rule.digest()
    assert (root / "rule.sha256").read_text() == digest + "\n"
    command = commands(tmp_path, WORSE_CASES)[1]
    assert list(json.loads((root / "plan.json").read_text()).items()) == [
        ("baseline", command),
        ("candidate", command),
        ("format", "csv"),
        ("rule", "case-history"),
        ("margin", "1/20"),
        ("shares", ["1/4", "3/4"]),
        ("max_rounds", 40),
        ("timeout_seconds", 600),
        ("tasks", list(rule.tasks)),
        ("rule_sha256", digest),
        ("arm_order", [list(arm_order(digest, 0, r)) for r in range(1, 41)]),
        ("budget", {}),
    ]
    assert (root / "provenance.json").is_file()
    section = verdict_section(root)
    assert section[1:6] == [
        "VERDICT: BLOCK (exit 1)",
        scope_line(20),
        "BLOCK: on these 20 tasks the new version is worse than the old one by more than the "
        "allowed loss of 1/20, 5 points.",
        line,
        "Mean loss exceeds the registered margin 1/20.",
    ]
    assert "Look at these tasks first:" in section
    # The wealths of the record, written for a reader.
    look = records(root)[-1].history[-1]
    assert (look.pass_wealth, look.block_wealth) == ("1.33060e-05", "1.15267e+02")
    assert any("PASS wealth 0.0000133060, BLOCK wealth 115.267. Each" in line for line in section)


def test_the_defaults_and_plan_only(tmp_path: Path, capsys: Capture) -> None:
    root = tmp_path / "campaign"
    assert run(root, SAME_CASES, "--plan-only") == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith("arci check-change plan: 30 tasks, 40 rounds")
    assert "margin 1/10, 10 points" in lines[1] and "experimental" in lines[1]
    assert lines[6] == "Launch record (discovery excluded from scoring):"
    rule = load_registered_rule(root / "rule.yaml")
    assert isinstance(rule, CaseHistoryRule) and (rule.margin, rule.max_rounds) == ("1/10", 40)
    assert calls(root) == [[0, "baseline"]] and not list(root.glob("round-*"))
    assert verify_manifest(root).stop_reason == "plan only"
    # Six rounds are enough, and then every launch of the plan is needed for a verdict.
    few = tmp_path / "few"
    assert run(few, SAME_CASES, "--max-rounds", "6", "--plan-only") == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].endswith("6 rounds, at most 13 launches including discovery.")
    assert lines[2].endswith("(13 launches including discovery).")


SHORT_BUDGET = "Warning: this budget ends before round 6, so there can be no PASS or BLOCK with it."
CAN_GO_ON = "When the campaign pauses, you can continue it."


@pytest.mark.parametrize(
    ("options", "ci", "note"),
    [
        (["--max-launches", "12"], False, f"{SHORT_BUDGET} {CAN_GO_ON}"),
        (["--max-launches", "3"], False, f"{SHORT_BUDGET} {CAN_GO_ON}"),
        (["--max-launches", "12"], True, SHORT_BUDGET),
        (["--max-launches", "2"], False, SHORT_BUDGET),  # there is no round to continue from
        (["--max-launches", "13"], False, None),
        (["--pause-after", "2"], False, None),  # going on later is the plan
        (["--max-minutes", "5"], False, None),
    ],
)
def test_the_plan_warns_about_a_budget_that_ends_too_early(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, options: list[str], ci: bool, note: str | None
) -> None:
    monkeypatch.setenv("GITHUB_ACTIONS", str(ci).lower())
    root = tmp_path / "campaign"
    assert run(root, SAME_CASES, "--plan-only", *options) == 0
    lines = (root / "verdict.txt").read_text().splitlines()
    assert lines[6] == (note or "Launch record (discovery excluded from scoring):")
    assert "\n".join(lines).count("Warning: this budget") == (note is not None)


@pytest.mark.parametrize(("fmt", "ext"), [("jsonl", "jsonl"), ("junit", "xml")])
def test_other_formats_and_allowed_options(tmp_path: Path, fmt: str, ext: str) -> None:
    root = tmp_path / "campaign"
    options = (*OPTION, "--cluster", "none", "--timeout-seconds", "60", "--provenance")
    assert main(arguments(root, "lose10", *options, fmt=fmt)) == 1
    last = records(root)[-1]
    alone = tmp_path / "alone.json"
    assert replay(root, alone, len(last.history), ext=ext) == 1
    assert bare(CaseHistoryDecision.model_validate_json(alone.read_bytes())) == bare(last)


def test_against(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Capture) -> None:
    repo = Repo(tmp_path / "shop", monkeypatch)
    repo.write({"prompts/system.txt": WORSE})
    root = tmp_path / "out"
    assert against_repo.run(root, *OPTION) == 1
    assert records(root)[-1].verdict is Verdict.BLOCK
    plan = against_repo.record(root, "plan.json")
    assert plan["rule"] == "case-history" and plan["max_rounds"] == 12
    # Too few launches for a PASS or a BLOCK: the plan and the last lines say so.
    capsys.readouterr()
    short = ("--max-launches", "5", "--cluster", "none")
    assert against_repo.run(tmp_path / "short", *OPTION, *short) == 2
    out = capsys.readouterr().out
    assert f"\n{SHORT_BUDGET}\n" in out
    assert "Start a new one with a budget for at least 13 launches. It has its own" in out
    # The margin is known before discovery: an old version that passes 1 of 20 tasks cannot lose 2.
    repo.write({"prompts/system.txt": " ".join(map(str, range(2, 21)))})
    repo.commit("Broken")
    repo.git("branch", "-f", "main")
    repo.write({"prompts/system.txt": WORSE})
    capsys.readouterr()
    assert against_repo.run(tmp_path / "broken", *OPTION) == 3
    assert "Losing all of them would still be within the allowed loss" in capsys.readouterr().out


# --- arci verdict ----------------------------------------------------------------------


def test_replay_prints_the_conditions_and_writes_markdown(tmp_path: Path, capsys: Capture) -> None:
    root = tmp_path / "campaign"
    assert run_named(root, "block") == 1
    last, markdown = records(root)[-1], tmp_path / "report.md"
    capsys.readouterr()
    options = ("--markdown", str(markdown))
    assert replay(root, tmp_path / "r.json", len(last.history), *options) == 1
    out = capsys.readouterr().out
    assert out.startswith(render_case_history(last)) and assumptions() in out
    assert markdown.read_text().startswith("VERDICT: BLOCK (exit 1)\n")
    assert assumptions() in markdown.read_text()


def test_changed_evidence_is_refused_on_replay(tmp_path: Path, capsys: Capture) -> None:
    root, out = tmp_path / "campaign", tmp_path / "out.json"
    assert run_named(root, "undecided") == 2
    first = root / "round-001/decision.json"
    raw = json.loads(first.read_bytes())
    raw["history"][0]["block_wealth"] = "1.00000e+00"
    forged = tmp_path / "forged.json"
    forged.write_text(CaseHistoryDecision.create(**raw).model_dump_json())
    assert replay(root, out, 2, "--previous", str(first)) == 2
    assert replay(root, out, 2, "--previous", str(forged)) == 3
    results = root / "round-001/candidate.snapshot.csv"
    kept = results.read_text()
    results.write_text(kept.replace("pass", "fail"))
    assert replay(root, out, 2, "--previous", str(first)) == 3
    results.write_text(kept)
    path = root / "rule.yaml"
    rule = yaml.safe_load(path.read_text())
    path.write_text(yaml.safe_dump({**rule, "margin": "1/9"}, sort_keys=False))
    assert replay(root, out, 2, "--previous", str(first)) == 3
    for name, value in (
        ("max_errored_pairs", 5),
        ("shares", ["1/2", "1/2"]),
        ("smallest_factors", ["1/4", "1/20"]),
        ("first_verdict_round", 5),
        ("stakes", ["1/4", "1/2"]),
        ("floor", "1/2"),
    ):
        path.write_text(yaml.safe_dump({**rule, name: value}, sort_keys=False))
        capsys.readouterr()
        assert replay(root, out, 2) == 3
        assert "arci-change/9" in capsys.readouterr().err
        # The record of a rule file that cannot be read has the format of this rule.
        record = CaseHistoryDecision.model_validate_json(out.read_bytes())
        assert record.validate_seal() and record.rule is None and name in record.reasons[0]
        assert (record.verdict, record.exit_code) == (Verdict.ERROR, 3)


# --- refusals --------------------------------------------------------------------------

NOT_WITH = "--rule case-history cannot be combined with "
REFUSED = [
    (["--floor", "1/2"], NOT_WITH + "--floor"),
    (["--critical", "t01"], NOT_WITH + "--critical"),
    (["--critical-margin", "1/2"], NOT_WITH + "--critical-margin"),
    (["--cluster", "round"], NOT_WITH + "--cluster round"),
    (["--block-above", ""], NOT_WITH + "--block-above"),
    (["--pass-below", "1/20"], NOT_WITH + "--pass-below"),
    (["--example"], NOT_WITH + "--example"),
    (["--same"], NOT_WITH + "--same"),
    (["--ledger", "l.db", "--campaign-id", "c"], NOT_WITH + "--ledger, --campaign-id"),
    (["--ledger", "l.db"], NOT_WITH + "--ledger"),
    (
        [
            *("--floor", "1/2", "--critical", "t01", "--critical-margin", "1/2"),
            *("--cluster", "round", "--block-above", "0", "--pass-below", "1/2"),
            *("--example", "--same", "--ledger", "l.db", "--campaign-id", "c"),
            *("--max-rounds", "0", "--margin", "x", "--pause-after", "0"),
        ],
        NOT_WITH + "--floor, --critical, --critical-margin, --cluster round, --block-above, "
        "--pass-below, --example, --same, --ledger, --campaign-id",
    ),
    (["--max-rounds", "0"], "--rule case-history requires --max-rounds from 6 to 40"),
    (["--max-rounds", "5"], "--rule case-history requires --max-rounds from 6 to 40"),
    (["--max-rounds", "41"], "--rule case-history requires --max-rounds from 6 to 40"),
    (["--max-rounds", "100001"], "--rule case-history requires --max-rounds from 6 to 40"),
    (["--margin", ""], "--margin: expected a positive rational n/d"),
    (["--margin", "0.05"], "--margin: expected a positive rational n/d"),
    (["--margin", "2/40"], "--margin: rational must be in lowest terms"),
    (["--margin", "1/1"], "--margin must be in (0, 1)"),
    (  # this rule could reach PASS in round 37 of 40 on 2500 tasks
        ["--margin", "1/12500"],
        "--margin 1/12500 is too small. This rule takes only margins that the standard rule takes, "
        "and that one could not give PASS within 100000 pairs if both versions always agree",
    ),
    (["--pause-after", "0"], "--pause-after must be at least 1"),
    (["--pause-after", "40"], "--pause-after must be below 40 with --rule case-history"),
    (["--pause-after", "9", "--max-rounds", "9"], "--pause-after requires a larger --max-rounds"),
]


@pytest.mark.parametrize(("options", "message"), REFUSED)
def test_refused_before_any_launch(
    tmp_path: Path,
    capsys: Capture,
    monkeypatch: pytest.MonkeyPatch,
    options: list[str],
    message: str,
) -> None:
    monkeypatch.chdir(tmp_path)
    root = tmp_path / "campaign"
    assert run(root, SAME_CASES, *options, "--judge-check", "missing.json") == 3
    lines = capsys.readouterr().out.splitlines()
    assert lines[:2] == ["arci check-change verdict", change.ERROR_SENTENCE]
    # The whole line, so that no option is named that was not given.
    assert lines[2:] == [message] if message.startswith(NOT_WITH) else lines[2].startswith(message)
    assert not root.exists() and not calls(root) and not (tmp_path / "l.db").exists()


@pytest.mark.parametrize(
    ("n", "options", "message"),
    [
        (
            2501,
            [],
            "--max-rounds 40 on 2501 tasks exceeds 100000 registered pairs (at most 39 rounds)",
        ),
        (  # six rounds fit exactly
            16666,
            ["--max-rounds", "7"],
            "--max-rounds 7 on 16666 tasks exceeds 100000 registered pairs (at most 6 rounds)",
        ),
        (  # five rounds would fit, but the rule does not take five
            17000,
            ["--max-rounds", "6"],
            "--max-rounds 6 on 17000 tasks exceeds 100000 registered pairs "
            "(this rule needs at least 6 rounds, so at most 16666 tasks)",
        ),
        (
            5,
            ["--max-rounds", "6"],
            "--max-rounds 6 with --margin 1/10 cannot reach PASS on 5 tasks if both "
            "versions always agree. Use more rounds (at most 40), a larger margin or more tasks",
        ),
        (  # more rounds are not possible here
            1,
            ["--margin", "1/20"],
            "--max-rounds 40 with --margin 1/20 cannot reach PASS on 1 tasks if both "
            "versions always agree. Use a larger margin or more tasks",
        ),
    ],
)
def test_refused_after_discovery(
    tmp_path: Path, capsys: Capture, n: int, options: list[str], message: str
) -> None:
    root = tmp_path / "campaign"
    assert run(root, [[(1, 1)] * n], *options) == 3
    lines = capsys.readouterr().out.splitlines()
    assert any(line.startswith(message) for line in lines)
    if n < 2501:
        assert lines[1].startswith("Case-history rule (arci-change/9), experimental")
        assert lines[5].startswith("PASS if every task always passes with both versions: unre")
    assert calls(root) == [[0, "baseline"]]
    assert not (root / "rule.yaml").exists() and not (root / "plan.json").exists()


def test_a_judge_that_is_not_stable_stops_it(tmp_path: Path, capsys: Capture) -> None:
    labels = [str(tmp_path / f"missing-{i}.jsonl") for i in range(3)]
    assert run(tmp_path / "campaign", SAME_CASES, "--judge-check", *labels) == 3
    assert "the judge check could not be completed" in capsys.readouterr().out
    assert not calls(tmp_path / "campaign")


# --- pause and continue ----------------------------------------------------------------


@pytest.fixture
def no_checkout(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Paused campaigns start in the same folder, outside a checkout and GitHub Actions."""

    def captured(*_: object) -> None:
        return None

    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setattr("arci.change.capture_git", captured)
    monkeypatch.setattr(change_resume, "capture_git", captured)


@pytest.mark.usefixtures("no_checkout")
@pytest.mark.parametrize("name", CAMPAIGNS)
def test_continuing_equals_never_pausing(tmp_path: Path, name: str) -> None:
    whole, one = tmp_path / "whole/campaign", tmp_path / "parts/one"
    code = run_named(whole, name)
    assert run_named(one, name, "--pause-after", "1") == 2
    parts = [one]
    # Each kind of budget: rounds, minutes that admit none, and launches.
    budgets = [("--max-minutes", "1/1000000000"), ("--max-launches", "3"), ()]
    for options in budgets:
        parts.append(one.with_name(f"part-{len(parts)}"))
        go_on = ["check-change", "--resume", str(parts[-2]), "--out-dir", str(parts[-1])]
        assert main([*go_on, *options]) == (2 if options else code)
    last = parts[-1]
    assert calls(last) == calls(whole)
    for registered in ("rule.yaml", "rule.sha256"):
        assert (last / registered).read_bytes() == (whole / registered).read_bytes()
    assert [bare(record) for record in records(last)] == [bare(r) for r in records(whole)]
    ended = [line for line in verdict_text(last) if "This campaign is over" not in line]
    assert ended == verdict_text(whole)
    alone = tmp_path / "alone.json"
    assert replay(last, alone, len(records(last))) == code
    assert bare(CaseHistoryDecision.model_validate_json(alone.read_bytes())) == bare(
        records(whole)[-1]
    )


@pytest.mark.usefixtures("no_checkout")
def test_a_paused_campaign_says_how_to_go_on(tmp_path: Path, capsys: Capture) -> None:
    """--max-rounds has a default with this rule, so --pause-after does not need it."""
    root = tmp_path / "campaign"
    assert run(root, WORSE_CASES, "--margin", "1/20", "--pause-after", "2") == 2
    lines = capsys.readouterr().out.splitlines()
    at = lines.index(
        "Paused after 2 of 40 registered rounds. This rule gives no PASS or BLOCK before round 6. "
        "To go on with the same comparison:"
    )
    assert lines[at + 1].endswith(f"arci check-change --resume {root} --pause-after 2")
    # A campaign with a changed result, decision or digest cannot be continued.
    for name in ("round-001/candidate.snapshot.csv", "round-002/decision.json", "rule.sha256"):
        kept = (root / name).read_bytes()
        (root / name).write_bytes(kept + b" ")
        assert "does not verify" in refusal(root, tmp_path / "next", capsys)
        (root / name).write_bytes(kept)
    go_on = ["check-change", "--resume", str(root), "--out-dir", str(tmp_path / "next")]
    assert main([*go_on, "--pause-after", "1"]) == 2 and len(records(tmp_path / "next")) == 3


@pytest.mark.usefixtures("no_checkout")
def test_a_pause_of_a_side_that_has_to_wait(tmp_path: Path, capsys: Capture) -> None:
    """The wealth of PASS is above 40 at round 5. The words say why there is no verdict yet."""
    first, second = tmp_path / "first", tmp_path / "second"
    assert run_named(first, "pass", "--pause-after", "5") == 2
    last = records(first)[-1].history[-1]
    assert float(last.pass_wealth) > 40 and last.pass_crossed and last.pass_hold == "round"
    out = capsys.readouterr().out
    (reason,) = records(first)[-1].reasons
    assert "PASS" in reason and reason.endswith(
        "but this rule gives no PASS or BLOCK before round 6."
    )
    assert f"\n{reason}\n" in out
    assert "\nPaused after 5 of 40 registered rounds. This rule gives no PASS or BLOCK " in out
    go_on = ["check-change", "--resume", str(first), "--out-dir", str(second)]
    assert main([*go_on, "--pause-after", "1"]) == 0
    assert len(records(second)) == 6 and calls(second)[-2:] == calls(second)[11:]


# --- what is printed next to the verdict -----------------------------------------------


@pytest.mark.parametrize("against", [False, True])
def test_a_stop_before_a_verdict_was_possible_says_so(against: bool) -> None:
    early = " This rule gives no PASS or BLOCK before round 6."

    def said(rounds: int, first: int) -> str:
        pause = None if against else Pause({"max_launches": "5"})
        standing = Standing(
            Verdict.INCONCLUSIVE, rounds, 40, [], first=first, pause=pause, against=against
        )
        return "\n".join(terminal(next_steps(standing, str)))

    how = "Stopped" if against else "Paused"
    assert said(5, 6).startswith(f"{how} after 5 of 40 registered rounds.{early} ")
    assert said(6, 6).startswith(f"{how} after 6 of 40 registered rounds. ")
    assert early not in said(6, 6) + said(1, 1)  # the other rules can decide at round 1
    if against:
        assert "Start a new one with a budget for at least 13 launches. It has " in said(5, 6)
        for text in (said(6, 6), said(1, 1)):
            assert "Start a new one with a larger budget. It has " in text


def test_launches_that_differ_a_lot(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert run_named(root, "dead launch") == 2
    section, reasons = verdict_section(root), records(root)[-1].reasons
    assert len(reasons) == 2 and section[5:7] == list(reasons)
    hint = (
        "Look for a launch where many tasks failed, passed or had an error at once. The report "
        "(`arci change-report DIR`) shows how many tasks each version passed in each round, "
        'under "Evidence by round". If no launch stands out, it can be chance, or many launches '
        "were each a little better or worse than the others."
    )
    at = section.index(hint)
    assert section[at - 1].startswith("Old version passed ")
    assert any(line.startswith("All 20 registered rounds are used") for line in section[at:])
    # It is enough if one side waits for this reason.
    early = tmp_path / "early"
    assert run_named(early, "dead launch", "--pause-after", "7") == 2
    last = records(early)[-1].history[-1]
    assert (last.pass_hold, last.block_hold) == (None, "spread")
    assert hint in verdict_section(early)
    # Not for a verdict, and not without such a wait.
    for verdict, uneven in ((Verdict.PASS, True), (Verdict.INCONCLUSIVE, False)):
        standing = Standing(verdict, 20, 20, [("t", 0, 0)], uneven=uneven)
        assert hint not in terminal(next_steps(standing, str))


@pytest.mark.parametrize(
    ("cap", "ci", "example"),
    [
        (6, False, "--max-rounds 18 --pause-after 6."),
        (13, False, "--max-rounds 39 --pause-after 13."),
        (14, False, "--max-rounds 40 --pause-after 14."),
        (39, True, "--max-rounds 40."),
        (40, False, None),
        (40, True, None),
    ],
)
def test_never_more_than_40_rounds(cap: int, ci: bool, example: str | None) -> None:
    standing = Standing(Verdict.INCONCLUSIVE, cap, cap, [("t", 0, 0)], most=40, ci=ci)
    text = "\n".join(terminal(next_steps(standing, str)))
    assert "so this is the answer of this comparison." in text
    assert "Do not repeat it until it passes." in text
    assert (example in text) if example else ("--max-rounds" not in text)


def test_the_campaign_suggests_at_most_40_rounds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)  # the Action cannot pause
    root = tmp_path / "campaign"
    assert run(root, WORSE_CASES, "--max-rounds", "14", "--margin", "1/8") == 2
    text = "\n".join(verdict_section(root))
    assert "for example with --max-rounds 40 --pause-after 14." in text


@pytest.mark.parametrize("fmt", ["junit", "promptfoo"])
def test_a_crash_warning_only_counts(tmp_path: Path, fmt: str) -> None:
    """A changed grade also changes later centres, so the warning says nothing about it."""
    root = tmp_path / "campaign"
    assert crash.campaign(root, "down", fmt, *OPTION) == 0
    section = verdict_section(root)
    (at,) = [i for i, line in enumerate(section) if "failures in the rounds used" in line]
    each = 31 * len(records(root))
    assert section[at].startswith(f"Warning: {2 * each} failures in the rounds used ")
    assert section[at].endswith(f"{each} in the baseline, {each} in the candidate.")
    assert section[at + 1] == "ARCI read each one as a wrong answer."
    assert section[at + 2].startswith("What broke: ") and section[at + 4] == CAVEAT
    if fmt == "junit":  # arci verdict prints the same lines
        out = tmp_path / "report.md"
        options = ("--markdown", str(out))
        assert replay(root, tmp_path / "r.json", len(records(root)), *options, ext="xml") == 0
        text = out.read_text()
        assert "ARCI read each one as a wrong answer." in text and "stands" not in text
