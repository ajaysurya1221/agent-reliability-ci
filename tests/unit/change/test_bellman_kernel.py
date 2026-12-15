"""Independent oracles for exact distance, predictable stakes and terminal decisions."""

import json
from fractions import Fraction as F
from pathlib import Path
from random import Random

import pytest

from arci import bellman as dp
from arci.change_tuned import TunedRule, TunedState, build_rule
from arci.schema import Verdict
from bench.research import main


def make(n: int = 100, m: int = 2) -> TunedRule:
    return build_rule("fixture", tuple(map(str, range(n))), 20, margin=f"{m}/100", bellman=True)


def distance(w: F) -> int:
    ratio = (40 / w) ** 32
    return min(320, ((ratio.numerator - 1) // ratio.denominator).bit_length())


def test_distance_matches_exact_oracle_and_near_powers_of_two() -> None:
    rng = Random(32)
    scale = 2**10000
    for bit in range(12):
        for delta in (-1, 0, 1):
            n, d = 40 * scale + delta, scale << bit
            assert dp.distance(n, d) == min(320, 32 * bit + (delta < 0))
    for _ in range(200):
        n, d = rng.randrange(1, scale), rng.randrange(1, scale)
        assert dp.distance(n, d) == distance(F(n, d))
    with pytest.raises(ValueError):
        dp.distance(0, 1)


@pytest.mark.parametrize(
    ("n", "m", "ties"), [(100, 2, 16), (100, 3, 10), (200, 2, 10), (200, 3, 6)]
)
def test_tables_match_precommitted_lock(n: int, m: int, ties: int) -> None:
    lock = json.loads(Path("bench/bellman_lock.json").read_bytes())
    rule = make(n, m)
    rule.check_plan()
    assert rule.stake == "bellman/1:" + lock[f"{n}:{m}"]
    assert rule.floors()["never_differs_pass_round"] == ties
    tables = dp.tables(n, m)
    for table in (tables.passing, tables.blocking):
        assert len(table) == 21 and not any(table[0])
        for row in table:
            assert len(row) == 321 and all(0 <= a <= 32 for a in row)
    with pytest.raises(ValueError):
        TunedRule.from_mapping(rule.rule_fields() | {"stake": "1/2"})
    with pytest.raises(ValueError):
        TunedRule.from_mapping(rule.rule_fields() | {"schema_version": "arci-change/4"})


def test_wealth_matches_unrounded_oracle_at_each_prefix() -> None:
    # Work entirely with reduced rationals and independently calculated table indices.
    n, m = 100, F(1, 50)
    rule = make()
    policy = dp.tables(100, 2)
    rng = Random(217)
    stops: set[str] = set()
    retired = False
    for _ in range(36):
        state = TunedState(rule)
        p = b = F(1)
        qp = qb = F(1)
        for r in range(20):
            if qp:
                qp = F(policy.passing[20 - r][distance(p)], 64)
            if qb:
                qb = F(policy.blocking[20 - r][distance(b)], 64)
            assert qp or qb
            retired |= not (qp and qb)
            # Vary the partial observations as well as the complete differences.
            losses, gains = rng.randrange(3, 18), rng.randrange(3, 18)
            kl, kg, both = (rng.randrange(2) for _ in range(3))
            t = n - losses - gains - kl - kg - both
            look = state.advance(
                losses, t, gains, known_losses=kl, known_gains=kg, missing_both=both
            )
            assert look.stake == f"PASS {qp}, BLOCK {qb}"
            for d, pl, bl in (
                (-1, losses + kl + both, losses),
                (0, t + kg, t + kl),
                (1, gains, gains + kg + both),
            ):
                p *= (1 + qp * (m + d) / (1 - m)) ** pl
                b *= (1 - qb * (m + d) / (1 + m)) ** bl
            assert state.wealths() == (p, b)
            assert state.crossings == (p >= 40, b >= 40)
            assert not (p >= 40 and b >= 40)
            if look.held or look.verdict != Verdict.INCONCLUSIVE:
                stops.add("futility" if look.held else look.verdict.value)
                if look.held:
                    assert p < 40 and b < 40
                    assert not qp or policy.passing[19 - r][distance(p)] == 0
                    assert not qb or policy.blocking[19 - r][distance(b)] == 0
                with pytest.raises(ValueError):
                    state.step(0, 0)
                break
    assert retired and "futility" in stops


def test_bellman_error_order_and_monitor() -> None:
    rule = make()
    assert TunedState(rule).step(88, 0, missing_both=12) is Verdict.BLOCK
    assert TunedState(rule).step(0, 88, missing_both=12) is Verdict.ERROR
    state = TunedState(rule)
    state.step(0, 0)
    assert state.step(0, 80, known_gains=11) is Verdict.INCONCLUSIVE
    assert state.held and state.flags and state.crossings == (True, False)


def test_bellman_plan_and_refusals(capsys: pytest.CaptureFixture[str]) -> None:
    base = [
        "plan",
        "change",
        "--rule",
        "bellman",
        "--tasks",
        "100",
        "--margin",
        ".02",
        "--max-rounds",
        "20",
        "--differ",
        ".22",
        "--simulations",
        "40",
    ]
    assert main([*base, "--format", "json"]) == 0
    plan = json.loads(capsys.readouterr().out)
    assert plan["schema"] == "arci.plan.change.v5"
    assert plan["rule"]["schema_version"] == "arci-change/5"
    row = plan["scenarios"][0]["rows"][0]
    assert row["stake"] == make().stake and row["max_launches"] == 41
    for extra in (
        ["--cluster", "round"],
        ["--tasks", "50"],
        ["--margin", ".1"],
        ["--max-rounds", "10"],
    ):
        assert main([*base, *extra]) == 3
    assert main(["plan", "change", "--rule=bellman", "--help"]) == 0
    assert "futility" in capsys.readouterr().out
