"""Record 0052 on the command line: campaigns, replays, paused campaigns and every refusal."""

from __future__ import annotations

import json
from collections.abc import Sequence
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest
import yaml

from arci import change, change_resume
from arci.change_manifest import verify_manifest
from arci.change_random_order import (
    RandomOrderDecision,
    RandomOrderRule,
    assumptions,
    render_random_order,
)
from arci.change_rule import scope_line
from arci.cli import main
from arci.crashes import CAVEAT
from arci.low_launches import ALLOWED, ALONE, COVERED, HALF, LOOK, RIGHT
from arci.random_order_bets import Play
from arci.random_order_offers import UNIT, IllegalBet, Pair
from arci.random_order_replay import load_registered_rule
from arci.schema import EXIT_CODES, Verdict
from arci.suite_schedule import arm_order
from arci.suite_stats import wealth_text
from tests.unit.change import against_repo
from tests.unit.change import test_crash_warning as crash
from tests.unit.change.against_repo import WORSE, Repo
from tests.unit.change.test_case_history_campaign import (
    CAN_GO_ON,
    DEAD_LAUNCH,
    FEW_ERRORS,
    MANY_ERRORS,
    SAME_CASES,
    SHORT_BUDGET,
    WORSE_CASES,
    commands,
)
from tests.unit.change.test_continue_campaign import refusal, verdict_text
from tests.unit.change.test_interval_campaign import arguments, calls, replay, verdict_section

Capture = pytest.CaptureFixture[str]
Rounds = Sequence[Sequence[Pair]]
OPTION = ("--rule", "random-order")
SEED = "08" * 32  # with it, each version runs first at least once in rounds 1 to 3 below
ZERO = "0.00000e+00"  # a wealth can lose everything
CAMPAIGNS: dict[str, tuple[Rounds, str, int, Verdict]] = {
    # the pairs, the margin, --max-rounds, the verdict
    "block": (WORSE_CASES, "1/20", 40, Verdict.BLOCK),
    "pass": (SAME_CASES, "1/10", 40, Verdict.PASS),
    "undecided": (WORSE_CASES, "1/10", 7, Verdict.INCONCLUSIVE),
    "few errors": (FEW_ERRORS, "1/20", 40, Verdict.BLOCK),
    "too many errors": (MANY_ERRORS, "1/10", 20, Verdict.ERROR),
    "dead launch": (DEAD_LAUNCH, "1/20", 20, Verdict.INCONCLUSIVE),
}


@pytest.fixture(autouse=True)
def the_same_draw(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every campaign draws this seed, so that each test plays the same rounds each time."""

    def drawn(size: int) -> str:
        assert size == 32
        return SEED

    monkeypatch.setattr("arci.change_random_order.secrets.token_hex", drawn)


def run(root: Path, pairs: Rounds, *options: str) -> int:
    root.parent.mkdir(exist_ok=True)
    sides = commands(root.parent, pairs)
    fixed = ("--format", "csv", "--out-dir", str(root), *OPTION)
    return main(["check-change", *sides, *fixed, *options])


def run_named(root: Path, name: str, *options: str) -> int:
    pairs, margin, cap, _ = CAMPAIGNS[name]
    return run(root, pairs, "--margin", margin, "--max-rounds", str(cap), *options)


def rule_of(root: Path) -> RandomOrderRule:
    rule = load_registered_rule(root / "rule.yaml")
    assert isinstance(rule, RandomOrderRule)
    return rule


def records(root: Path) -> list[RandomOrderDecision]:
    found: list[RandomOrderDecision] = []
    for path in sorted(root.glob("round-*/decision.json")):
        found.append(RandomOrderDecision.model_validate_json(path.read_bytes()))
        assert found[-1].validate_seal()
    return found


def bare(record: RandomOrderDecision) -> dict[str, Any]:
    """A decision without its seals and the folders of its inputs."""
    fields = record.model_dump(exclude={"record_sha256", "previous_sha256"})
    for item in fields["inputs"]:
        item["path"] = Path(item["path"]).name
    return fields


def assert_replays(root: Path, folder: Path) -> None:
    """arci verdict gives the record of every round end, the same bytes with its predecessor."""
    paths = sorted(root.glob("round-*/decision.json"))
    for i, path in enumerate(paths):
        sealed = RandomOrderDecision.model_validate_json(path.read_bytes())
        alone, chained = folder / f"alone-{i}.json", folder / f"chained-{i}.json"
        assert replay(root, alone, i + 1) == sealed.exit_code
        assert bare(RandomOrderDecision.model_validate_json(alone.read_bytes())) == bare(sealed)
        previous = ["--previous", str(paths[i - 1])] if i else []
        assert replay(root, chained, i + 1, *previous) == sealed.exit_code
        assert chained.read_bytes() == path.read_bytes()


def ran_first(root: Path) -> list[bool]:
    """Whether the old version ran first in each round, from what the commands wrote down."""
    launched = [arm for number, arm in calls(root) if number]
    firsts, seconds = launched[::2], launched[1::2]
    assert all({a, b} == {"baseline", "candidate"} for a, b in zip(firsts, seconds, strict=True))
    return [arm == "baseline" for arm in firsts]


def played(margin: str, cap: int, pairs: Rounds, order: Sequence[bool]) -> list[tuple[str, str]]:
    """Both wealths after each round, from the rounds as they really ran."""
    play, found = Play(len(pairs[0]), cap, Fraction(margin)), list[tuple[str, str]]()
    for old_first, row in zip(order, pairs, strict=True):
        play.advance(old_first, row)
        passing, blocking = (wealth_text(Fraction(w, UNIT)) if w else ZERO for w in play.wealth)
        found.append((passing, blocking))
    return found


# --- a campaign ------------------------------------------------------------------------


@pytest.mark.parametrize("name", CAMPAIGNS)
def test_a_campaign_plays_the_rounds_as_they_ran(tmp_path: Path, name: str) -> None:
    pairs, margin, cap, verdict = CAMPAIGNS[name]
    root = tmp_path / "campaign"
    assert run_named(root, name) == EXIT_CODES[verdict]
    found = records(root)
    last, n = found[-1], len(found)
    assert last.verdict is verdict and last.last_round_evaluated == n
    order = ran_first(root)
    assert len(order) == n and len(set(order)) == 2
    assert [look.old_first for look in last.history] == order
    assert [(look.pass_wealth, look.block_wealth) for look in last.history] == played(
        margin, cap, pairs[:n], order
    )
    lost = [sum(pair is None for row in pairs[: r + 1] for pair in row) for r in range(n)]
    assert [look.errored_pairs for look in last.history] == lost
    for i, record in enumerate(found):
        assert record.history == last.history[: i + 1]
        assert record.previous_sha256 == (found[i - 1].record_sha256 if i else None)
        assert record.verdict is (verdict if record is last else Verdict.INCONCLUSIVE)
    # Discovery is not scored, and no launch follows the decision.
    registered = [arm_order(last.rule_sha256 or "", 0, r) for r in range(1, n + 1)]
    assert calls(root) == [
        [0, "baseline"],
        *([r, arm] for r, arms in enumerate(registered, 1) for arm in arms),
    ]
    section = verdict_section(root)
    rendered = render_random_order(last).splitlines()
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
        "Random-order rule (arci-change/10): margin 1/20, 5 points; no PASS or BLOCK "
        "before round 6; 20 tasks; 40 planned rounds."
    )
    rule = rule_of(root)
    floors = rule.floors()
    assert out.splitlines()[:7] == [
        "arci check-change plan: 20 tasks, 40 rounds, at most 81 launches including discovery.",
        line,
        "This rule gives no PASS or BLOCK before round 6 (13 launches including discovery).",
        "If the old version always passes and the new one always fails: BLOCK at round "
        f"{floors['all_lost_block_round']}.",
        "If the old version always fails and the new one always passes: PASS at round "
        f"{floors['all_won_pass_round']}.",
        f"If both versions always pass: PASS at round {floors['never_differs_pass_round']}. These "
        "are three examples for the order that ARCI drew. A verdict can come earlier or later.",
        "arci check-change verdict",
    ]
    assert out.endswith((root / "verdict.txt").read_text())
    assert yaml.safe_load((root / "rule.yaml").read_text()) == rule.rule_fields()
    assert (rule.margin, rule.max_rounds, rule.max_errored_pairs) == ("1/20", 40, 8)
    assert rule.order_seed == SEED
    digest = rule.digest()
    assert (root / "rule.sha256").read_text() == digest + "\n"
    command = commands(tmp_path, WORSE_CASES)[1]
    assert list(json.loads((root / "plan.json").read_text()).items()) == [
        ("baseline", command),
        ("candidate", command),
        ("format", "csv"),
        ("rule", "random-order"),
        ("margin", "1/20"),
        ("max_rounds", 40),
        ("timeout_seconds", 600),
        ("tasks", list(rule.tasks)),
        ("rule_sha256", digest),
        ("arm_order", [list(arm_order(digest, 0, r)) for r in range(1, 41)]),
        ("budget", {}),
    ]
    assert (root / "provenance.json").is_file()
    section = verdict_section(root)
    assert section[1:5] == [
        "VERDICT: BLOCK (exit 1)",
        scope_line(20),
        "BLOCK: on these 20 tasks the new version is worse than the old one by more than the "
        "allowed loss of 1/20, 5 points.",
        line,
    ]
    assert "Look at these tasks first:" in section


def test_each_campaign_draws_its_own_order(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Also a plan and the campaign that follows it. Without the draw they were all the same."""
    monkeypatch.undo()
    plans = [tmp_path / f"{i}/campaign" for i in range(4)]
    for root in plans:
        assert run(root, SAME_CASES, "--plan-only") == 0
    rules = [rule_of(root) for root in plans]
    assert len({rule.order_seed for rule in rules}) == len({rule.digest() for rule in rules}) == 4
    assert len({rule.model_copy(update={"order_seed": SEED}).digest() for rule in rules}) == 1
    orders = {json.dumps(json.loads((p / "plan.json").read_text())["arm_order"]) for p in plans}
    assert len(orders) == 4  # by chance two are the same once in 10**11 runs


def test_a_plan_whose_order_cannot_reach_pass_says_what_helps(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Capture
) -> None:
    """The check before it must not look at the order, so ARCI starts such a campaign."""
    options = ("--margin", "1/50", "--plan-only")
    assert run(tmp_path / "campaign", [[(1, 1)] * 5], *options) == 0
    lines, usual = capsys.readouterr().out.splitlines(), rule_of(tmp_path / "campaign")
    assert usual.floors()["never_differs_pass_round"] and "What helps" not in "\n".join(lines)
    seed = next(
        seed
        for seed in (f"{i:064x}" for i in range(100))
        if not usual.model_copy(update={"order_seed": seed}).floors()["never_differs_pass_round"]
    )

    def drawn(_: int) -> str:
        return seed

    monkeypatch.setattr("arci.change_random_order.secrets.token_hex", drawn)
    assert run(tmp_path / "other", [[(1, 1)] * 5], *options) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[5].startswith("If both versions always pass: no PASS within 40 rounds. These are ")
    assert lines[6] == (
        "In this order, PASS is out of reach if both versions always agree. What helps: a larger "
        "margin or more tasks (at most 400). Do not start again with the same settings to get "
        "another order."
    )


def test_the_help_says_what_the_rule_does(capsys: Capture) -> None:
    with pytest.raises(SystemExit):
        main(["check-change", "--help"])
    text = " ".join(capsys.readouterr().out.split())
    assert (
        "let ARCI draw at random which version runs first in each round, so that a bad moment of a "
        "service that both versions use hits them equally often on average (random-order; "
        "--max-rounds from 6 to 40, default 40)"
    ) in text


def test_the_defaults_and_plan_only(tmp_path: Path, capsys: Capture) -> None:
    root = tmp_path / "campaign"
    assert run(root, SAME_CASES, "--plan-only") == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith("arci check-change plan: 30 tasks, 40 rounds")
    assert lines[1].startswith("Random-order rule (arci-change/10): margin 1/10, 10 points")
    assert lines[6] == "Launch record (discovery excluded from scoring):"
    assert assumptions() in "\n".join(lines)
    rule = rule_of(root)
    assert (rule.margin, rule.max_rounds) == ("1/10", 40)
    assert calls(root) == [[0, "baseline"]] and not list(root.glob("round-*"))
    assert verify_manifest(root).stop_reason == "plan only"
    # Six rounds are enough, and then every launch of the plan is needed for a verdict.
    few = tmp_path / "few"
    assert run(few, [[(1, 1)] * 60], "--max-rounds", "6", "--margin", "1/5", "--plan-only") == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].endswith("6 rounds, at most 13 launches including discovery.")
    assert lines[2].endswith("(13 launches including discovery).")


@pytest.mark.parametrize(
    ("options", "ci", "note"),
    [
        (["--max-launches", "12"], False, f"{SHORT_BUDGET} {CAN_GO_ON}"),
        (["--max-launches", "12"], True, SHORT_BUDGET),
        (["--max-launches", "2"], False, SHORT_BUDGET),  # there is no round to continue from
        (["--max-launches", "13"], False, None),
        (["--pause-after", "2"], False, None),  # going on later is the plan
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
    assert [look.old_first for look in last.history] == ran_first(root)
    alone = tmp_path / "alone.json"
    assert replay(root, alone, len(last.history), ext=ext) == 1
    assert bare(RandomOrderDecision.model_validate_json(alone.read_bytes())) == bare(last)


def test_against(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Capture) -> None:
    repo = Repo(tmp_path / "shop", monkeypatch)
    repo.write({"prompts/system.txt": WORSE})
    root = tmp_path / "out"
    assert against_repo.run(root, *OPTION) == 1
    assert records(root)[-1].verdict is Verdict.BLOCK
    plan = against_repo.record(root, "plan.json")
    assert plan["rule"] == "random-order" and plan["max_rounds"] == 12
    # Too few launches for a PASS or a BLOCK: the plan and the last lines say so.
    capsys.readouterr()
    short = ("--max-launches", "5", "--cluster", "none")
    assert against_repo.run(tmp_path / "short", *OPTION, *short) == 2
    out = capsys.readouterr().out
    assert f"\n{SHORT_BUDGET}\n" in out
    assert "Start a new one with a budget for at least 13 launches. It has its own" in out


# --- arci verdict ----------------------------------------------------------------------


def test_replay_prints_the_conditions_and_writes_markdown(tmp_path: Path, capsys: Capture) -> None:
    root = tmp_path / "campaign"
    assert run_named(root, "block") == 1
    last, markdown = records(root)[-1], tmp_path / "report.md"
    capsys.readouterr()
    options = ("--markdown", str(markdown))
    assert replay(root, tmp_path / "r.json", len(last.history), *options) == 1
    out = capsys.readouterr().out
    assert out.startswith(render_random_order(last)) and assumptions() in out
    assert markdown.read_text().startswith("VERDICT: BLOCK (exit 1)\n")
    assert assumptions() in markdown.read_text()
    # A campaign draws its own seed and runs in that order. Saved results cannot show either.
    for note in ("do not say which version ran first", "if ARCI drew the order_seed in that file"):
        for text in (out, markdown.read_text()):
            assert note in text
        assert note not in (root / "verdict.txt").read_text()


def test_another_draw_gives_another_result(tmp_path: Path) -> None:
    """The same files under a rule with another order: the wealths differ, so the order counts."""
    root, out = tmp_path / "campaign", tmp_path / "out.json"
    assert run_named(root, "block") == 1
    sealed = records(root)[-1]
    n = len(sealed.history)
    path = root / "rule.yaml"
    raw = yaml.safe_load(path.read_text())
    for i in range(16):
        path.write_text(yaml.safe_dump({**raw, "order_seed": f"{i:064x}"}, sort_keys=False))
        replay(root, out, n)
        record = RandomOrderDecision.model_validate_json(out.read_bytes())
        order = [arm_order(rule_of(root).digest(), 0, r)[0] == "baseline" for r in range(1, n + 1)]
        assert [look.old_first for look in record.history] == order[: len(record.history)]
        if order != ran_first(root):
            break
    else:
        pytest.fail("no other order in 16 draws")
    wealths = [[(a.pass_wealth, a.block_wealth) for a in d.history] for d in (record, sealed)]
    assert wealths[0] != wealths[1]


def test_changed_evidence_is_refused_on_replay(tmp_path: Path, capsys: Capture) -> None:
    root, out = tmp_path / "campaign", tmp_path / "out.json"
    assert run_named(root, "undecided") == 2
    first = root / "round-001/decision.json"
    raw = json.loads(first.read_bytes())
    raw["history"][0]["old_first"] = not raw["history"][0]["old_first"]
    forged = tmp_path / "forged.json"
    forged.write_text(RandomOrderDecision.create(**raw).model_dump_json())
    assert replay(root, out, 2, "--previous", str(first)) == 2
    assert replay(root, out, 2, "--previous", str(forged)) == 3
    results = root / "round-001/candidate.snapshot.csv"
    kept = results.read_text()
    results.write_text(kept.replace("pass", "fail"))
    assert replay(root, out, 2, "--previous", str(first)) == 3
    results.write_text(kept)
    path = root / "rule.yaml"
    rule = yaml.safe_load(path.read_text())
    for name, value in (("margin", "1/9"), ("order_seed", "0" * 64)):
        path.write_text(yaml.safe_dump({**rule, name: value}, sort_keys=False))
        assert replay(root, out, 2, "--previous", str(first)) == 3
    without = {name: value for name, value in rule.items() if name != "order_seed"}
    for name, changed in (
        ("max_errored_pairs", {**rule, "max_errored_pairs": 5}),
        ("first_verdict_round", {**rule, "first_verdict_round": 5}),
        ("order_seed", {**rule, "order_seed": "5E" * 32}),
        ("order_seed", without),
        ("shares", {**rule, "shares": ["1/4", "3/4"]}),
        ("tasks", {**rule, "tasks": [f"t{i:03d}" for i in range(401)]}),
    ):
        path.write_text(yaml.safe_dump(changed, sort_keys=False))
        capsys.readouterr()
        assert replay(root, out, 2) == 3
        assert "arci-change/10" in capsys.readouterr().err
        # The record of a rule file that cannot be read has the format of this rule.
        record = RandomOrderDecision.model_validate_json(out.read_bytes())
        assert record.validate_seal() and record.rule is None and name in record.reasons[0]
        assert (record.verdict, record.exit_code) == (Verdict.ERROR, 3)


# --- refusals --------------------------------------------------------------------------

NOT_WITH = "--rule random-order cannot be combined with "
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
    (["--max-rounds", "5"], "--rule random-order requires --max-rounds from 6 to 40"),
    (["--max-rounds", "41"], "--rule random-order requires --max-rounds from 6 to 40"),
    (["--margin", ""], "--margin: expected a positive rational n/d"),
    (["--margin", "0.05"], "--margin: expected a positive rational n/d"),
    (["--margin", "2/40"], "--margin: rational must be in lowest terms"),
    (["--margin", "1/1"], "--margin must be in (0, 1)"),
    (
        ["--margin", "1/100000"],
        "--margin 1/100000 is too small. This rule takes only margins that the standard rule takes",
    ),
    (["--pause-after", "0"], "--pause-after must be at least 1"),
    (["--pause-after", "40"], "--pause-after must be below 40 with --rule random-order"),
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
            401,
            [],
            "--rule random-order takes at most 400 tasks, but this comparison has 401. "
            "Compare fewer tasks, or use another rule",
        ),
        (
            5,
            ["--max-rounds", "6"],
            "--max-rounds 6 with --margin 1/10 can miss PASS on 5 tasks if both versions "
            "always agree. Use more rounds (at most 40), a larger margin or more tasks (at most "
            "400)",
        ),
        (  # neither more rounds nor more tasks are possible here
            400,
            ["--margin", "1/5000"],
            "--max-rounds 40 with --margin 1/5000 can miss PASS on 400 tasks if both versions "
            "always agree. Use a larger margin",
        ),
    ],
)
def test_refused_after_discovery(
    tmp_path: Path, capsys: Capture, n: int, options: list[str], message: str
) -> None:
    root = tmp_path / "campaign"
    assert run(root, [[(1, 1)] * n], *options) == 3
    lines = capsys.readouterr().out.splitlines()
    assert message in lines
    if n < 401:
        assert lines[1].startswith("Random-order rule (arci-change/10): margin ")
        rounds = 6 if "6" in options else 40
        assert lines[5] == (
            f"If both versions always pass: some orders give no PASS within {rounds} rounds. The "
            "two lines before this one are examples for the order that ARCI drew. A verdict can "
            "come earlier or later."
        )
        assert "In this order" not in "\n".join(lines)  # the refusal says what helps
    assert calls(root) == [[0, "baseline"]]
    assert not (root / "rule.yaml").exists() and not (root / "plan.json").exists()


def test_400_tasks_are_allowed(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert run(root, [[(1, 1)] * 400], "--plan-only") == 0
    assert len(rule_of(root).tasks) == 400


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
def test_continuing_equals_never_pausing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    whole, one = tmp_path / "whole/campaign", tmp_path / "parts/one"
    code = run_named(whole, name)
    assert run_named(one, name, "--pause-after", "1") == 2

    def drawn(_: int) -> str:
        raise AssertionError("a campaign that goes on keeps its order")

    monkeypatch.setattr("arci.change_random_order.secrets.token_hex", drawn)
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
    assert assumptions() in (last / "verdict.txt").read_text()
    alone = tmp_path / "alone.json"
    assert replay(last, alone, len(records(last))) == code
    assert bare(RandomOrderDecision.model_validate_json(alone.read_bytes())) == bare(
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
    # A campaign with a changed result, decision, rule or order cannot be continued.
    for name in (
        "round-001/candidate.snapshot.csv",
        "round-002/decision.json",
        "rule.sha256",
        "rule.yaml",
        "plan.json",
    ):
        kept = (root / name).read_bytes()
        (root / name).write_bytes(kept + b" ")
        assert "does not verify" in refusal(root, tmp_path / "next", capsys)
        (root / name).write_bytes(kept)
    go_on = ["check-change", "--resume", str(root), "--out-dir", str(tmp_path / "next")]
    assert main([*go_on, "--pause-after", "1"]) == 2 and len(records(tmp_path / "next")) == 3


# --- what is printed next to the verdict -----------------------------------------------


def test_the_campaign_suggests_at_most_40_rounds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)  # the Action cannot pause
    root = tmp_path / "campaign"
    # One of 20 cases always loses, and the margin is that loss.
    steady: Rounds = [[(1, 0)] + [(1, 1)] * 19] * 14
    assert run(root, steady, "--max-rounds", "14", "--margin", "1/20") == 2
    text = "\n".join(verdict_section(root))
    assert "for example with --max-rounds 40 --pause-after 14." in text


@pytest.mark.parametrize("fmt", ["junit", "promptfoo"])
def test_a_crash_warning_only_counts(tmp_path: Path, fmt: str) -> None:
    """A changed grade also changes later bets, so the warning says nothing about it."""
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


REPAIR = (
    "If a judge, an API or the test setup was down, repair it and let such results count as errors "
    "and not as fails (in CSV and JSONL, write error; in pytest, skip the test; with promptfoo, "
    "exit 1)."
)
DEAD = "of the {} rounds used, no task passed in one of the two launches, but at least "


@pytest.mark.usefixtures("no_checkout")
def test_a_low_launch_is_named(tmp_path: Path) -> None:
    """Record 0050: nothing worked while the new version ran in round 4. The rule allows that."""
    root = tmp_path / "campaign"
    assert run_named(root, "dead launch", "--pause-after", "9") == 2
    section = verdict_section(root)
    (at,) = [i for i, line in enumerate(section) if line.startswith("Warning: in at least 1 of")]
    assert section[at + 1].startswith("  Candidate: round 4 (0 of 30). Its best round had ")
    assert section[at + 2 : at + 4] == [ALLOWED, ALONE]
    assert section[at + 4].startswith("In 1 " + DEAD.format(9)) and section[at + 4].endswith(HALF)
    assert section[at + 5 : at + 9] == [LOOK, REPAIR, RIGHT, CAVEAT]
    # The campaign can go on, and nothing says that it must not.
    assert "To go on with the same comparison:" in "\n".join(section)
    assert "Do not continue" not in "\n".join(section)


@pytest.mark.usefixtures("no_checkout")
def test_a_round_in_which_both_launches_were_bad_keeps_its_warning(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    pairs = [[(0, 0)] * 30 if r == 4 else row for r, row in enumerate(SAME_CASES, 1)]
    options = ("--margin", "1/20", "--max-rounds", "20", "--pause-after", "9")
    assert run(root, pairs, *options) == 2
    section = verdict_section(root)
    at = section.index("Such launches can hide a PASS or a BLOCK.")
    assert section[at - 2].startswith("  Baseline: round 4 (0 of 30)")
    assert section[at + 2].endswith("and start one new comparison. Do not continue this one.")
    assert ALLOWED not in section and HALF not in "\n".join(section)


@pytest.mark.parametrize(("tasks", "old", "lost"), [(20, 20, 3), (50, 20, 7)])
def test_an_outage_of_one_launch_can_hide_a_loss_and_is_named(
    tmp_path: Path, capsys: Capture, tasks: int, old: int, lost: int
) -> None:
    """The new version always fails some tasks more. The loss is 15 or 14 points, 10 are allowed.

    A service is down in the first launch of each round, whichever version runs. On average over
    both orders the loss of a round is then half of that. That breaks a condition of the limit, and
    PASS comes. No launch is far below the usual, because half of all launches are like that. In
    the second case, the old version passes fewer than half of the tasks without any outage.
    """
    assert run(tmp_path / "plan", [[(1, 1)] * tasks], "--plan-only") == 0
    rule = rule_of(tmp_path / "plan")
    pairs = [
        [
            (0, int(lost <= i < old)) if rule.old_first(r) else (int(i < old), 0)
            for i in range(tasks)
        ]
        for r in range(1, 41)
    ]
    root = tmp_path / "campaign"
    assert run(root, pairs) == 0
    n = len(records(root))
    assert rule_of(root) == rule and ran_first(root) == [rule.old_first(r + 1) for r in range(n)]
    headline = f"in {n} {DEAD.format(n)}10 of the {tasks} tasks passed in the other one."
    advice = [ALLOWED, ALONE, HALF, LOOK, REPAIR, RIGHT, CAVEAT]
    section = verdict_section(root)
    at = section.index(f"Warning: {headline}")
    assert section[at + 1 : at + 8] == advice
    # The report and arci verdict say the same.
    paragraph = " ".join([f"**Warning.** I{headline[1:]}", *advice])
    report, markdown = tmp_path / "report.md", tmp_path / "verdict.md"
    assert main(["change-report", str(root), "--markdown", str(report)]) == 0
    capsys.readouterr()
    assert replay(root, tmp_path / "r.json", n, "--markdown", str(markdown)) == 0
    assert "\n".join(section[at : at + 8]) in capsys.readouterr().out
    for path in (report, markdown):
        assert paragraph in path.read_text().splitlines()


def test_a_low_launch_does_not_break_the_limit_of_a_block(tmp_path: Path) -> None:
    """The other rules need equal launches, so their warning says that such a BLOCK can be wrong."""
    root = tmp_path / "campaign"
    rounds = [
        [pair and (pair[0], 0) for pair in pairs] if number == 4 else pairs
        for number, pairs in enumerate(WORSE_CASES, 1)
    ]
    assert run(root, rounds, "--margin", "1/20") == 1
    section = verdict_section(root)
    (at,) = [i for i, line in enumerate(section) if line.startswith("  Candidate: round 4 (0 of ")]
    assert section[at + 1 : at + 6] == [COVERED, ALONE, LOOK, REPAIR, RIGHT]
    assert "so the BLOCK can be wrong" not in "\n".join(section)


@pytest.mark.parametrize(
    ("down", "every", "lost", "verdict", "advice"),
    [
        # Nothing changed, so the BLOCK comes from the service alone.
        ("candidate", 3, 0, Verdict.BLOCK, [COVERED, ALONE]),
        # The new version always fails 6 of 20 tasks. That is three times the margin.
        ("baseline", 2, 6, Verdict.PASS, [ALLOWED, ALONE, HALF]),
    ],
)
def test_a_service_of_one_version_can_give_a_wrong_verdict(
    tmp_path: Path, down: str, every: int, lost: int, verdict: Verdict, advice: list[str]
) -> None:
    """A service that only one version uses is down in some rounds. The draw does not help then."""

    def works(arm: str, number: int) -> bool:
        return arm != down or number % every > 0

    pairs = [
        [(int(works("baseline", r)), int(works("candidate", r) and i >= lost)) for i in range(20)]
        for r in range(1, 41)
    ]
    root = tmp_path / "campaign"
    assert run(root, pairs) == EXIT_CODES[verdict]
    section = verdict_section(root)
    at = section.index(advice[0])
    assert section[at : at + len(advice) + 1] == [*advice, LOOK]


@pytest.mark.parametrize(("last", "launches"), [(0, 1), (2, 7)])
def test_a_bet_that_must_not_be_paid_gives_no_verdict(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: Capture,
    last: int,
    launches: int,
) -> None:
    """A mistake in choosing a bet ends the campaign with ERROR, in the plan and in a round."""
    advance = Play.advance

    def broken(play: Play, old_first: bool, pairs: Sequence[Pair]) -> None:
        # The plan check plays rounds in which all pairs are the same.
        if (last == 0 or len(set(pairs)) > 1) and play.round >= last:
            raise IllegalBet("a mistake")
        advance(play, old_first, pairs)

    monkeypatch.setattr(Play, "advance", broken)
    root = tmp_path / "campaign"
    assert run_named(root, "block") == 3
    out, err = capsys.readouterr()
    assert "a mistake" in out + err and "Traceback" not in out + err
    assert "VERDICT: PASS" not in out and "VERDICT: BLOCK" not in out
    assert len(calls(root)) == launches
    assert len(records(root)) == last
    if last:
        assert "VERDICT: ERROR (exit 3)\na mistake\n" in (root / "verdict.txt").read_text()
