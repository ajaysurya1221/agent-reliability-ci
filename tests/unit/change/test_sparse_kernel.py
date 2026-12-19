"""Check the low-disagreement gate against independent rational products."""

import json
from fractions import Fraction as F
from pathlib import Path
from random import Random

import pytest

from arci import sparse
from arci.change_tuned import TunedRule, TunedState, build_rule
from arci.schema import Verdict


def make(n: int = 100, points: int = 2) -> TunedRule:
    return build_rule("test", tuple(map(str, range(n))), 20, margin=f"{points}/100", sparse=True)


def distance(value: F) -> int:
    x = (40 / value) ** 32
    return min(320, ((x.numerator - 1) // x.denominator).bit_length())


@pytest.mark.parametrize("n,points", list(sparse.PRICES))
def test_registration_and_product_at_each_prefix(n: int, points: int) -> None:
    rule = make(n, points)
    policy = sparse.tables(n, points)
    lock = json.loads(Path("bench/sparse_lock.json").read_bytes())
    assert rule.stake == "sparse/1:" + lock[f"{n}:{points}"]
    assert rule.sparse and not rule.bellman and rule.adaptive
    rule.check_plan()
    assert all(
        0 <= a <= 32
        for table in (policy.passing, policy.rare_pass, policy.blocking, policy.rare_block)
        for row in table
        for a in row
    )
    with pytest.raises(ValueError):
        TunedState(rule, challenger=True)

    rng = Random(n + points)
    m = F(points, 100)
    for i in range(12):
        p, b = (F(1), F(1)) if n == 100 else (F(5, 9), F(4, 5))
        state = TunedState(rule)
        assert state.wealths() == (p, b)
        loss = gain = 0
        prev_p = prev_b = True
        for t in range(20):
            # Choose a stake from the prefix, before the RNG draws the round.
            pass_table = policy.passing
            block_table = policy.blocking
            if t:
                if F(loss + gain, n * t) < F(2, 100):
                    pass_table = policy.rare_pass
                if F(gain, n * t) < F(1, 100):
                    block_table = policy.rare_block
                if t >= 6:
                    diff = abs(F(loss - gain, n * t) - m)
                    assert diff > m * (F(1, 4) if t >= 8 else F(3, 20))
            qp = F(pass_table[20 - t][distance(p)], 64) if prev_p else F(0)
            qb = F(block_table[20 - t][distance(b)], 64) if prev_b else F(0)
            assert qp or qb
            prev_p, prev_b = bool(qp), bool(qb)
            floor = 0 if i % 2 else n // 50
            down, g = (
                rng.randrange(floor, floor + 3) + i % 3 * (n * points // 100),
                rng.randrange(floor, floor + 2),
            )
            kl, kg, both = (rng.randrange(2) for _ in range(3))
            ties = n - down - g - kl - kg - both
            v = state.step(down, g, known_losses=kl, known_gains=kg, missing_both=both)
            assert state.stake == qp and state.block_stake == qb
            loss += down
            gain += g
            for d, pl, bl in (
                (-1, down + kl + both, down),
                (0, ties + kg, ties + kl),
                (1, g, g + kg + both),
            ):
                p *= (1 + qp * (m + d) / (1 - m)) ** pl
                b *= (1 - qb * (m + d) / (1 + m)) ** bl
            pn, bn = state.wealth_ratios()
            assert pn[0] * p.denominator == p.numerator * pn[1]
            assert bn[0] * b.denominator == b.numerator * bn[1]
            assert state.crossings == (p >= 40, b >= 40)
            assert not (p >= 40 and b >= 40)
            if state.held or v != Verdict.INCONCLUSIVE:
                with pytest.raises(ValueError):
                    state.step(0, 0)
                break


def test_sparse_rule_rejections_and_monitors() -> None:
    tasks = tuple(map(str, range(100)))
    with pytest.raises(ValueError, match="only one"):
        build_rule("test", tasks, 20, margin=".02", sparse=True, bellman=True)
    for n in [20, 50, 99, 101, 201]:
        with pytest.raises(ValueError, match="--rule sparse"):
            make(n)
    r = make()
    assert TunedState(r).step(88, 0, missing_both=12) is Verdict.BLOCK
    assert TunedState(r).step(0, 88, missing_both=12) is Verdict.ERROR
    s = TunedState(r)
    s.step(0, 0)
    assert s.step(0, 80, known_gains=11) is Verdict.INCONCLUSIVE
    assert s.held and s.flags and s.crossings == (True, False)


def test_zero_stakes_and_near_margin_stop_are_irreversible() -> None:
    p = sparse.tables(100, 2)

    def actions(
        t: int, loss: int, prior: tuple[int, int] = (1, 1), x: int = 120, y: int = 120
    ) -> tuple[int, int]:
        return p.actions(
            completed=t,
            pairs=100 * t,
            points=2,
            losses=loss,
            gains=0,
            prior=prior,
            distances=(x, y),
        )

    assert all(actions(5, 10))
    assert actions(6, 12) == (0, 0)
    assert all(actions(6, 14))
    assert actions(8, 20) == (0, 0)
    assert all(actions(8, 21))
    assert actions(3, 5, (1, 0))[1] == 0
    assert actions(3, 5, (0, 1))[0] == 0
    assert actions(3, 5, (1, 0), x=320) == (0, 0)
    s = TunedState(make(200, 3))
    while not s.held:
        assert s.step(6, 0) is Verdict.INCONCLUSIVE
    assert s.round <= 6 and s.crossings == (False, False)
    with pytest.raises(ValueError):
        s.step(0, 200)
