"""Record 0049: the case-history rule, its rule file and the replay of a campaign."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Sequence
from copy import deepcopy
from fractions import Fraction
from itertools import product
from math import prod
from pathlib import Path
from random import Random
from time import perf_counter
from typing import Any

import pytest
import yaml

from arci import change_case_history as ch
from arci.case_history_replay import (
    decide_case_history,
    invalid_case_history_decision,
    load_registered_rule,
)
from arci.change_case_history import (
    CaseHistoryDecision,
    CaseHistoryRule,
    CaseHistoryState,
    InvalidCaseHistoryRule,
    build_rule,
)
from arci.change_interval import build_rule as build_interval_rule
from arci.importers import OutcomeError
from arci.outcomes import decide_interval
from arci.schema import EXIT_CODES, Verdict
from arci.suite_stats import SuitePlanError, SuiteRule, scored_wealth, wealth_text
from tests.unit.change.test_interval_replay import GAIN, LOSS, TIE, Cell, Round, rule_file, write

Pair = int | None
SIDES: tuple[tuple[ch.Side, int], ...] = (("pass", 1), ("block", -1))
MARGINS = ("1/50", "1/20", "1/10", "1/3", "7/10")


def rule_for(tasks: int, rounds: int, margin: str = "1/10", **options: Any) -> CaseHistoryRule:
    return build_rule(
        "suite", [f"t{i:04d}" for i in range(tasks)], rounds, margin=margin, **options
    )


def factors(
    s: int,
    start: Fraction,
    margin: Fraction,
    sums: Sequence[int],
    rounds: int,
    pairs: Sequence[int],
) -> list[Fraction]:
    """F_i, written as in the sections "The centre" and "The two wealths" of the contract."""
    centres = [(own - Fraction(sum(sums), len(sums))) / (rounds + 2) for own in sums]
    room = 1 - s * margin
    q = min(start, room / (2 * (room + max(s * c for c in centres))))
    return [1 + s * q * (d + margin - c) / room for d, c in zip(pairs, centres, strict=True)]


def draw(rng: Random, laws: Sequence[tuple[float, float]], errored: float = 0) -> list[Pair]:
    """One round: a (loss, gain) chance for each case, and one chance of an errored pair."""
    return [
        None
        if rng.random() < errored
        else rng.choices((-1, 1, 0), (loss, gain, 1 - loss - gain))[0]
        for loss, gain in laws
    ]


def random_laws(rng: Random, cases: int) -> list[tuple[float, float]]:
    return [
        rng.choice([(0, 0), (0, 0), (1, 0), (0, 1), (0.3, 0.1), (0.1, 0.5)]) for _ in range(cases)
    ]


# --- the wealths -----------------------------------------------------------------


@pytest.mark.parametrize("bits", [1, 128])
def test_whole_numbers_equal_the_formula(monkeypatch: pytest.MonkeyPatch, bits: int) -> None:
    # With one bit nearly every reading falls back to the exact value.
    monkeypatch.setattr(ch, "_BITS", bits)
    rng = Random(49)
    verdicts: set[Verdict] = set()
    for _ in range(40):
        cases, cap = rng.randint(1, 12), rng.randint(1, 12)
        rule = rule_for(cases, cap, rng.choice(MARGINS))
        margin, laws = Fraction(rule.margin), random_laws(rng, cases)
        errored = rng.choice([0, 0, 0.02, 0.2])
        state, sums, errors = CaseHistoryState(rule), [0] * cases, 0
        wealths = {side: [Fraction(1), Fraction(1)] for side, _ in SIDES}
        crossed = dict.fromkeys(wealths, False)
        verdict = Verdict.INCONCLUSIVE
        for t in range(cap):
            pairs = draw(rng, laws, errored)
            look = state.advance(pairs)
            means: dict[ch.Side, Fraction] = {}
            for side, s in SIDES:
                worst = [-s if d is None else d for d in pairs]
                for i, start in enumerate((Fraction(1, 4), Fraction(1, 2))):
                    found = factors(s, start, margin, sums, t, worst)
                    wealths[side][i] *= prod(found, start=Fraction(1))
                    for d in (-1, 0, 1):  # acceptance item 3
                        assert min(factors(s, start, margin, sums, t, [d] * cases)) >= Fraction(
                            1, 2
                        )
                means[side] = sum(wealths[side], Fraction(0)) / 2
                crossed[side] |= means[side] >= 40
                assert state.wealth(side) == means[side]
            errors += pairs.count(None)
            sums = [own + (d or 0) for own, d in zip(sums, pairs, strict=True)]
            if verdict is Verdict.INCONCLUSIVE:
                if errors > rule.max_errored_pairs:
                    verdict = Verdict.ERROR
                elif crossed["block"]:
                    verdict = Verdict.BLOCK
                elif crossed["pass"]:
                    verdict = Verdict.PASS
            assert look == ch.CaseHistoryLook(
                round=t + 1,
                errored_pairs=errors,
                pass_wealth=wealth_text(means["pass"]),
                pass_crossed=crossed["pass"],
                block_wealth=wealth_text(means["block"]),
                block_crossed=crossed["block"],
                verdict=verdict,
            )
        verdicts.add(verdict)
    assert verdicts == set(Verdict)


def test_equal_pasts_give_the_standard_rule() -> None:
    rng = Random(7)
    for _ in range(60):
        cases, before = rng.randint(1, 9), rng.randint(0, 6)
        rule = rule_for(cases, before + 1, rng.choice(MARGINS))
        state = CaseHistoryState(rule)
        # The past of all cases is the same, so the last round may be any round.
        rounds: list[list[Pair]] = [[rng.choice((-1, 0, 1))] * cases for _ in range(before)]
        rounds.append(draw(rng, [(0.3, 0.3)] * cases, 0.1))
        for pairs in rounds:
            state.advance(pairs)
        seen = Counter(d for pairs in rounds for d in pairs)
        standard = SuiteRule(
            Fraction(1, 20),
            Fraction(rule.margin),
            (Fraction(1, 4), Fraction(1, 2)),
            cases,
            rule.max_rounds,
        )
        expected = scored_wealth(seen[-1], seen[0], seen[1], seen[None], standard)
        assert (state.wealth("pass"), state.wealth("block")) == expected


def test_the_expected_wealth_never_grows_while_the_claim_is_false() -> None:
    rng = Random(11)
    exact = 0
    while exact < 40:
        cases = rng.randint(1, 4)
        laws = [
            rng.choice([(0, 0), (10, 0), (0, 10), (rng.randint(0, 5), rng.randint(0, 5))])
            for _ in range(cases)
        ]
        loss = Fraction(sum(down - up for down, up in laws), 10 * cases)
        margin = rng.choice([loss, loss, loss + Fraction(1, 9), loss - Fraction(1, 9)])
        if not 0 < margin < 1:
            continue
        exact += margin == loss
        state = CaseHistoryState(rule_for(cases, 9, str(margin)))
        for _ in range(rng.randint(0, 8)):
            state.advance(draw(rng, random_laws(rng, cases), 0.1))
        after: dict[ch.Side, Fraction] = {side: Fraction(0) for side, _ in SIDES}
        for pairs in product((-1, 1, 0), repeat=cases):
            chance = Fraction(1)
            for d, (down, up) in zip(pairs, laws, strict=True):
                chance *= Fraction({-1: down, 1: up, 0: 10 - down - up}[d], 10)
            if chance:
                moved = deepcopy(state)
                moved.advance(pairs)
                for side in after:
                    after[side] += chance * moved.wealth(side)
        if loss >= margin:
            assert after["pass"] <= state.wealth("pass")
        if loss <= margin:
            assert after["block"] <= state.wealth("block")


# --- errored pairs and the order of the verdicts -----------------------------------


def test_an_errored_pair_never_raises_a_wealth_of_its_round() -> None:
    rng = Random(3)
    for _ in range(40):
        cases = rng.randint(1, 8)
        laws = random_laws(rng, cases)
        state = CaseHistoryState(rule_for(cases, 9, rng.choice(MARGINS)))
        for _ in range(rng.randint(0, 8)):
            state.advance(draw(rng, laws, 0.05))
        pairs = draw(rng, laws)
        clean = deepcopy(state)
        clean.advance(pairs)
        for i in range(cases):
            dirty = deepcopy(state)
            dirty.advance([*pairs[:i], None, *pairs[i + 1 :]])
            assert dirty.sums[i] == state.sums[i]
            for side, _ in SIDES:
                assert dirty.wealth(side) <= clean.wealth(side)


def test_the_order_is_error_then_block_then_pass() -> None:
    rule = rule_for(50, 4)
    assert rule.max_errored_pairs == 2
    for errored, verdict in ((2, Verdict.BLOCK), (3, Verdict.ERROR)):
        look = CaseHistoryState(rule).advance([None] * errored + [-1] * (50 - errored))
        assert look.block_crossed and look.verdict is verdict
    # Both sides at once does not come up in a real campaign, so it is set by hand.
    state = CaseHistoryState(rule)
    for wealth in state.sides.values():
        wealth.crossed = True
    assert state.advance([0] * 50).verdict is Verdict.BLOCK


def test_the_first_decision_stands_and_crossings_stay() -> None:
    state = CaseHistoryState(rule_for(50, 4))
    looks = [state.advance([d] * 50) for d in (1, -1, -1, -1)]
    assert [look.verdict for look in looks] == [Verdict.PASS] * 4
    assert all(look.pass_crossed for look in looks) and looks[-1].block_crossed
    assert state.wealth("pass") < 40


def test_a_round_that_does_not_fit_is_refused() -> None:
    state = CaseHistoryState(rule_for(2, 1))
    bad: list[Any] = [[0], [0, 0, 0], [0, 2], [0, True], [0, 1.0], [0, "1"]]
    for pairs in bad:
        with pytest.raises(ValueError):
            state.advance(pairs)
    assert state.advance([0, None]).round == 1
    with pytest.raises(ValueError, match="more rounds than max_rounds"):
        state.advance([0, 0])


def test_a_thousand_cases_are_fast() -> None:
    rng = Random(1)
    state = CaseHistoryState(rule_for(1000, 40, "123457/1000003"))
    laws = random_laws(rng, 1000)
    slowest = 0.0
    for _ in range(40):
        pairs = draw(rng, laws)
        start = perf_counter()
        state.advance(pairs)
        slowest = max(slowest, perf_counter() - start)
    assert slowest < 1  # about 0.1 seconds on a slow machine


# --- the plan --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("cases", "rounds", "margin"),
    [(12, 40, "1/10"), (12, 20, "1/20"), (1, 40, "1/5"), (83, 40, "1/100"), (2, 2, "9/10")],
)
def test_the_plan_numbers_are_those_of_campaigns_that_never_vary(
    cases: int, rounds: int, margin: str
) -> None:
    rule = rule_for(cases, rounds, margin)
    names = ("earliest_block_round", "never_differs_pass_round", "earliest_pass_round")
    floors = rule.floors()
    assert set(floors) == set(names)
    for d, name in zip((-1, 0, 1), names, strict=True):
        state, first = CaseHistoryState(rule), None
        for _ in range(rounds):
            look = state.advance([d] * cases)
            if look.verdict is not Verdict.INCONCLUSIVE:
                first = look.round
                break
        assert floors[name] == first, name
    assert rule.check_plan() == (("max_rounds below 3: few looks",) if rounds < 3 else ())


def test_a_plan_that_cannot_reach_pass_with_ties_is_refused(tmp_path: Path) -> None:
    rule = rule_for(12, 6)
    assert rule.floors()["never_differs_pass_round"] is None
    with pytest.raises(SuitePlanError, match="never differs"):
        rule.check_plan()
    with pytest.raises(InvalidCaseHistoryRule, match="never differs"):
        load_registered_rule(rule_file(tmp_path / "rule.yaml", rule.rule_fields()))
    rule_for(12, 7).check_plan()


# --- the rule and its file ---------------------------------------------------------


def test_build_rule_fixes_every_field() -> None:
    rule = build_rule("suite", ["b", "a"], 40, margin="1/20", score="s", pass_at_least="1/2")
    assert rule.rule_fields() == dict(
        schema_version="arci-change/9",
        suite_id="suite",
        tasks=["a", "b"],
        alpha="1/20",
        margin="1/20",
        stakes=["1/4", "1/2"],
        smallest_factor="1/2",
        max_rounds=40,
        max_errored_pairs=1,
        score="s",
        pass_at_least="1/2",
        cluster="none",
        fixed_before_runs=True,
    )
    assert {"score", "pass_at_least"}.isdisjoint(rule_for(2, 40).rule_fields())
    assert rule_for(2500, 40).max_errored_pairs == 1000  # the largest plan


@pytest.mark.parametrize(
    ("tasks", "rounds", "margin", "message"),
    [
        (12, 0, "1/10", "--max-rounds must be between 1 and 40"),
        (12, 41, "1/10", "--max-rounds must be between 1 and 40"),
        (12, True, "1/10", "--max-rounds must be between 1 and 40"),
        (2501, 40, "1/10", "registered pairs exceed 100000"),
        (0, 40, "1/10", "tasks must be a non-empty list"),
        (12, 40, "0/1", "margin"),
        (12, 40, "1/1", "margin must be in"),
        (12, 40, "2/20", "margin: rational must be in lowest terms"),
        (12, 40, "0.1", "margin: expected a positive rational n/d"),
        (12, 40, "1/99999999", "margin: expected a positive rational n/d"),
    ],
)
def test_build_rule_refuses(tasks: int, rounds: int, margin: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        rule_for(tasks, rounds, margin)


def test_a_rule_file_loads_to_the_registered_rule(tmp_path: Path) -> None:
    for rule in (rule_for(12, 40), rule_for(20, 9, "1/9", score="s", pass_at_least="-1/2")):
        path = rule_file(tmp_path / "rule.yaml", rule.rule_fields())
        loaded = load_registered_rule(path)
        assert loaded == rule and isinstance(loaded, CaseHistoryRule)
        assert loaded.digest() == rule.digest()


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"max_errored_pairs": 4}, "max_errored_pairs must be 5 for 12 tasks and 40 rounds"),
        ({"max_errored_pairs": 6}, "max_errored_pairs must be 5"),
        ({"max_rounds": 41}, "max_rounds"),
        ({"max_rounds": 0}, "max_rounds"),
        ({"max_rounds": 30}, "max_errored_pairs must be 4"),
        ({"alpha": "1/10"}, "alpha"),
        ({"margin": "1/1"}, "margin must be in"),
        ({"margin": 0.1}, "margin"),
        ({"stakes": ["1/4", "3/4"]}, "stakes"),
        ({"stakes": ["1/4"]}, "stakes"),
        ({"smallest_factor": "1/3"}, "smallest_factor"),
        ({"cluster": "round"}, "cluster"),
        ({"fixed_before_runs": False}, "fixed_before_runs"),
        ({"fixed_before_runs": 1}, "fixed_before_runs"),
        ({"pass_at_least": "2/4"}, "pass_at_least must be in lowest terms"),
        ({"score": None}, "score must not be null"),
        ({"tasks": ["a", "a"]}, "tasks must be unique"),
        ({"suite_id": "no spaces"}, "suite_id"),
        ({"floor": "1/2"}, "unknown rule fields: floor"),
        ({"grid": 200, "critical": []}, "unknown rule fields: critical, grid"),
    ],
)
def test_a_changed_rule_file_is_refused(
    tmp_path: Path, change: dict[str, Any], message: str
) -> None:
    path = rule_file(tmp_path / "rule.yaml", rule_for(12, 40).rule_fields() | change)
    with pytest.raises(InvalidCaseHistoryRule) as caught:
        load_registered_rule(path)
    assert caught.value.reason.startswith("the rule file is not a valid arci-change/9 rule: ")
    assert message in caught.value.reason


def test_a_rule_file_needs_every_field(tmp_path: Path) -> None:
    fields = rule_for(12, 40).rule_fields()
    for name in fields:
        rest = {key: value for key, value in fields.items() if key != name}
        kind = OutcomeError if name == "schema_version" else InvalidCaseHistoryRule
        with pytest.raises(kind, match=name):
            load_registered_rule(rule_file(tmp_path / "rule.yaml", rest))
    path = tmp_path / "twice.yaml"
    path.write_text(yaml.safe_dump(fields) + "max_rounds: 40\n")
    with pytest.raises(OutcomeError, match="duplicate key: max_rounds"):
        load_registered_rule(path)


# --- replay ------------------------------------------------------------------------


def uniform(rule: CaseHistoryRule, cell: Cell, **changes: Cell) -> Round:
    return dict.fromkeys(rule.tasks, cell) | changes


def replay(
    rule: CaseHistoryRule, folder: Path, rounds: Sequence[Round], **options: Any
) -> CaseHistoryDecision:
    baseline, candidate = write(folder, rounds)
    return decide_case_history(rule, baseline, candidate, **options)


def pairs_of(rule: CaseHistoryRule, cells: Round) -> list[Pair]:
    """The differences of one round, written out independently of src."""
    values: dict[Cell, int] = {LOSS: -1, GAIN: 1, TIE: 0, ("fail", "fail"): 0}
    return [values.get(cells[task]) for task in rule.tasks]


def save(path: Path, decision: CaseHistoryDecision) -> Path:
    path.write_text(decision.model_dump_json(indent=2) + "\n")
    return path


def resealed(decision: CaseHistoryDecision, **changes: Any) -> CaseHistoryDecision:
    fields = {name: getattr(decision, name) for name in CaseHistoryDecision.model_fields}
    del fields["record_sha256"]
    return CaseHistoryDecision.create(**(fields | changes))


def refused(decision: CaseHistoryDecision, rule: CaseHistoryRule) -> bool:
    """The sealed ERROR record of a refused replay: the rule and nothing inferred."""
    assert decision.validate_seal() and decision.exit_code == 3
    assert decision.rule == rule and decision.rule_sha256 == rule.digest()
    assert decision.history == () and decision.tasks == () and decision.inputs == ()
    return decision.verdict is Verdict.ERROR and len(decision.reasons) == 1


def test_each_verdict_is_replayed(tmp_path: Path) -> None:
    rule = rule_for(50, 4)
    ties, losses = uniform(rule, TIE), uniform(rule, LOSS)
    near = uniform(rule, TIE, **dict.fromkeys(rule.tasks[:5], LOSS))
    broken = uniform(rule, TIE, t0000=("error", "pass"), t0001=("pass", None))
    cases: list[tuple[str, list[Round], Verdict, int]] = [
        ("pass", [ties] * 3, Verdict.PASS, 2),
        ("block", [losses] * 2, Verdict.BLOCK, 1),
        ("open", [ties], Verdict.INCONCLUSIVE, 1),
        ("cap", [near] * 4, Verdict.INCONCLUSIVE, 4),
        ("error", [broken] * 3, Verdict.ERROR, 2),
    ]
    for name, rounds, verdict, last in cases:
        decision = replay(rule, tmp_path / name, rounds)
        assert decision.validate_seal() and decision.schema_version == "arci-change-decision/9"
        state = CaseHistoryState(rule)
        looks = tuple(state.advance(pairs_of(rule, cells)) for cells in rounds[:last])
        assert decision.history == looks and looks[-1].verdict is verdict, name
        assert (decision.verdict, decision.exit_code) == (verdict, EXIT_CODES[verdict])
        assert (decision.rounds_supplied, decision.last_round_evaluated) == (len(rounds), last)
        assert decision.stopped_at_round == (0 if verdict is Verdict.ERROR else last)
        assert decision.reasons == looks[-1].reasons(rule)
        assert [task.task_id for task in decision.tasks] == list(rule.tasks)
        assert all(task.pairs == last for task in decision.tasks)
        assert CaseHistoryDecision.model_validate_json(decision.model_dump_json()) == decision


def random_campaign(rule: CaseHistoryRule, rounds: int, seed: int) -> list[Round]:
    rng = Random(seed)
    laws = random_laws(rng, len(rule.tasks))
    cells: dict[Pair, tuple[Cell, ...]] = {
        -1: (LOSS,),
        0: (TIE, ("fail", "fail")),
        1: (GAIN,),
        None: ((None, "pass"), ("error", "fail"), ("pass", "error"), (None, None)),
    }
    return [
        {
            task: rng.choice(cells[d])
            for task, d in zip(rule.tasks, draw(rng, laws, 0.01), strict=True)
        }
        for _ in range(rounds)
    ]


def test_replay_is_the_same_record_apart_from_seal_and_paths(tmp_path: Path) -> None:
    def content(decision: CaseHistoryDecision) -> dict[str, Any]:
        raw = json.loads(decision.model_dump_json(exclude={"record_sha256"}))
        for item in raw["inputs"]:
            del item["path"]
        return raw

    for seed in range(6):
        rule = rule_for(12, 40)
        rounds = random_campaign(rule, 9, seed)
        here = replay(rule, tmp_path / f"a{seed}", rounds)
        there = replay(rule, tmp_path / f"b{seed}", rounds)
        assert here.record_sha256 != there.record_sha256 and content(here) == content(there)
        state = CaseHistoryState(rule)
        looks = [state.advance(pairs_of(rule, cells)) for cells in rounds]
        assert list(here.history) == looks[: here.last_round_evaluated]


def test_round_by_round_gives_the_same_inference_as_all_rounds(tmp_path: Path) -> None:
    rule = rule_for(12, 40, "1/5")
    rounds = [uniform(rule, TIE, t0001=LOSS, t0002=GAIN), uniform(rule, TIE, t0001=LOSS)] * 6
    baseline, candidate = write(tmp_path, rounds)
    whole = decide_case_history(rule, baseline, candidate)
    assert whole.verdict is Verdict.PASS and 3 < whole.last_round_evaluated < 12
    previous: CaseHistoryDecision | None = None
    for k in range(1, 13):
        path = save(tmp_path / "previous.json", previous) if previous else None
        decision = decide_case_history(rule, baseline[:k], candidate[:k], previous=path)
        assert decision.previous_sha256 == (previous.record_sha256 if previous else None)
        assert decision.history == whole.history[:k]
        previous = decision
    assert previous is not None
    assert (previous.tasks, previous.round_digests) == (whole.tasks, whole.round_digests)


def test_a_changed_predecessor_is_refused(tmp_path: Path) -> None:
    rule, other = rule_for(12, 40), rule_for(12, 40, "1/9")
    rounds = [uniform(rule, TIE, t0001=LOSS), uniform(rule, TIE, t0002=GAIN), uniform(rule, TIE)]
    b, c = write(tmp_path / "runs", rounds)
    good = decide_case_history(rule, b[:2], c[:2])
    path = save(tmp_path / "good.json", good)
    decision = decide_case_history(rule, b, c, previous=path)
    assert decision.previous_sha256 == good.record_sha256

    first, second = good.history
    wealth = (first, second.model_copy(update={"pass_wealth": second.block_wealth}))
    ab, ac = write(tmp_path / "alt", [uniform(rule, TIE, t0003=LOSS), rounds[1]])
    broken = dict.fromkeys(rule.tasks[:6], ("error", "pass"))
    eb, ec = write(tmp_path / "error", [uniform(rule, TIE) | broken])
    error = decide_case_history(rule, eb, ec)
    assert error.verdict is Verdict.ERROR and error.last_round_evaluated == 1
    interval = decide_interval(build_interval_rule("suite", rule.tasks, 40), b[:2], c[:2])
    bad: dict[str, tuple[CaseHistoryDecision | str, list[Path], list[Path]]] = {
        "rule": (resealed(good, rule=other, rule_sha256=other.digest()), b, c),
        "no rule": (resealed(good, rule=None, rule_sha256=None), b, c),
        "digest": (resealed(good, rule_sha256=other.digest()), b, c),
        "wealth": (resealed(good, history=wealth), b, c),
        "history": (resealed(good, history=(first,)), b, c),
        "verdict": (resealed(good, verdict=Verdict.PASS, exit_code=0), b, c),
        "exit code": (resealed(good, exit_code=0), b, c),
        "reasons": (resealed(good, reasons=("other",)), b, c),
        "stopped": (resealed(good, stopped_at_round=1), b, c),
        "registered": (resealed(good, rounds_registered=39), b, c),
        "supplied": (resealed(good, rounds_supplied=0), b, c),
        "tasks": (resealed(good, tasks=good.tasks[:-1]), b, c),
        "round digests": (resealed(good, round_digests=good.round_digests[::-1]), b, c),
        "inputs": (resealed(good, inputs=good.inputs[:1]), b, c),
        "seal": (good.model_copy(update={"history": wealth}), b, c),
        "other results": (good, ab + b[2:], ac + c[2:]),
        "longer than the prefix": (good, b[:1], c[:1]),
        "an ERROR": (error, eb, ec),
        "not JSON": ("{", b, c),
        "an interval decision": (interval.model_dump_json(), b, c),
    }
    for name, (record, baseline, candidate) in bad.items():
        path = tmp_path / "bad.json"
        if isinstance(record, str):
            path.write_text(record)
        else:
            save(path, record)
        decision = decide_case_history(rule, baseline, candidate, previous=path)
        assert refused(decision, rule), name
        assert "invalid case-history predecessor" in decision.reasons[0], name


def test_malformed_results_give_an_error_record(tmp_path: Path) -> None:
    rule = rule_for(12, 7)
    b, c = write(tmp_path / "runs", [uniform(rule, TIE)] * 8)
    stranger = tmp_path / "stranger.csv"
    stranger.write_text("round,task_id,outcome\n1,other,pass\n")
    for baseline, candidate in (
        (b[:2], c[:1]),
        (b[1:2], c[1:2]),
        (b, c),
        ([], []),
        ([stranger], c[:1]),
        ([tmp_path / "absent.csv"], c[:1]),
    ):
        assert refused(decide_case_history(rule, baseline, candidate), rule)
    decision = invalid_case_history_decision("the reason")
    assert decision.validate_seal() and decision.rule is None
    assert ch.render_replay(decision) == "VERDICT: ERROR (exit 3)\nthe reason"


# --- text --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("cell", "verdict", "sentence"),
    [
        (
            TIE,
            "PASS (exit 0)",
            "PASS: on these 50 tasks the new version is not worse than the old one by more than "
            "the allowed loss of 1/10, 10 points. It does not say the new version is better.",
        ),
        (
            LOSS,
            "BLOCK (exit 1)",
            "BLOCK: on these 50 tasks the new version is worse than the old one by more than the "
            "allowed loss of 1/10, 10 points.",
        ),
    ],
)
def test_the_text_of_a_decision(tmp_path: Path, cell: Cell, verdict: str, sentence: str) -> None:
    rule = rule_for(50, 40)
    decision = replay(rule, tmp_path, [uniform(rule, cell)] * 2)
    last = decision.history[-1]
    lines = [
        f"VERDICT: {verdict}",
        "This covers the 50 tasks you gave. Behaviour that no task tests is not covered.",
        sentence,
        "Case-history rule (arci-change/9), experimental: margin 1/10, 10 points; "
        "stakes 1/4 and 1/2; 50 tasks; 40 planned rounds.",
        *last.reasons(rule),
        f"Rule SHA-256: {rule.digest()}",
        f"Evaluated through round {last.round} of 40. PASS wealth {last.pass_wealth}, "
        f"BLOCK wealth {last.block_wealth}. A verdict needs 40.",
    ]
    assert ch.render_case_history(decision).split("\n") == lines
    assert ch.render_case_history(decision, markdown=True).split("\n") == lines
    full = ch.render_replay(decision)
    assert full.startswith("\n".join(lines)) and full.endswith(ch.assumptions())


def test_the_text_without_a_decision(tmp_path: Path) -> None:
    rule = rule_for(1, 40, "1/8")
    text = ch.render_case_history(replay(rule, tmp_path / "open", [uniform(rule, TIE)] * 3))
    assert "INCONCLUSIVE: after 3 rounds the runs do not decide either way." in text
    assert "margin 1/8; stakes 1/4 and 1/2; 1 task; 40 planned rounds." in text
    assert "No decision: neither wealth has reached 40." in text
    broken = [uniform(rule, ("error", "pass"))] * 2
    text = ch.render_case_history(replay(rule, tmp_path / "error", broken))
    assert text.startswith("VERDICT: ERROR (exit 3)\nERROR: the campaign could not be completed")
    assert "errored pairs exceed max_errored_pairs" in text and "This covers" not in text


def test_text_from_outside_is_escaped(tmp_path: Path) -> None:
    rule = rule_for(1, 40)
    absent = tmp_path / "<b>\x1b[31m.csv"
    decision = decide_case_history(rule, [absent], [absent])
    assert refused(decision, rule)
    assert "\x1b" not in ch.render_case_history(decision)
    assert "<b>" not in ch.render_replay(decision, markdown=True)


def test_a_round_with_many_errored_pairs_is_named(tmp_path: Path) -> None:
    rule = rule_for(20, 40, "1/50")
    broken = uniform(rule, TIE) | dict.fromkeys(rule.tasks[:4], ("error", "pass"))
    rounds = [uniform(rule, TIE), broken, uniform(rule, TIE)]
    decision = replay(rule, tmp_path, rounds)
    assert [look.errored_pairs for look in decision.history] == [0, 4, 4]
    flags = ch.errored_flags(decision.history)
    assert len(flags) == 1 and flags[0].startswith("Round 2 had 4 errored pairs")
    assert ch.render_case_history(decision).endswith(flags[0])


def test_the_conditions_name_what_is_not_covered() -> None:
    words = ch.assumptions()
    for part in (
        "before the first evaluated launch",
        "pairs of all tasks must be independent all together",
        "same side of the margin in every round",
        "tasks that fail together are not covered",
        "at most 2.5%",
    ):
        assert part in words
