"""Independent conditional wave units and incorrect task replication."""

import json
from fractions import Fraction
from itertools import product
from math import prod
from pathlib import Path

import pytest

from arci import bellman
from bench import paired_pilot_waves as waves


@pytest.mark.parametrize("points", [2, 3])
@pytest.mark.parametrize("sign", [1, -1])
def test_boundary_arbitrary_within_wave_dependence(points: int, sign: int) -> None:
    # Perfectly correlated wave outcomes D=-1 or D=+1. The conditional mean
    # is exactly -margin. Replicating the common factor fails Jensen's test.
    p = Fraction(100 + points, 200)
    for stake in range(1, 33):
        loss, gain = [Fraction(*waves.factor(points, sign, stake, x)) for x in (-4, 4)]
        assert p * loss + (1 - p) * gain == 1
        assert p * loss**4 + (1 - p) * gain**4 > 1
        assert min(gain, loss) >= Fraction(1, 2)


@pytest.mark.parametrize("sign", [1, -1])
def test_incomplete_arms_bound_all_completions(sign: int) -> None:
    observed: list[waves.Pair] = [(1, None), (None, 0), (None, None), (1, 1)]
    conservative = waves.sums(observed, sign)[0]
    for a, b, c, d in product((0, 1), repeat=4):
        actual = waves.sums([(1, a), (b, 0), (c, d), (1, 1)], sign)[0]
        assert sign * conservative <= sign * actual
    with pytest.raises(ValueError):
        waves.sums(observed[:-1], sign)
    with pytest.raises(ValueError):
        waves.sums([(0, 2)] * 4, sign)


@pytest.mark.parametrize("tasks", [100, 200])
@pytest.mark.parametrize("points", [2, 3])
def test_exact_threshold_and_digest(tasks: int, points: int) -> None:
    run = waves.Monitor(tasks, points, 1)
    policy = waves.tables(tasks, points)
    rows = json.loads(Path("bench/paired_pilot_waves_results.json").read_bytes())["cells"]
    for row in rows:
        if row["tasks"] == tasks and row["points"] == points:
            assert row["policy_sha256"] == policy.digest
            assert row["pass_count"] + row["block_count"] + row["unresolved"] == row["draws"]
    wealth = Fraction(1)
    data: list[waves.Pair] = [(1, 0), (0, 1), (1, 1), (0, 0)] * (tasks // 4)
    with pytest.raises(ValueError):
        run.update(data[:-1])
    for remaining in range(20, 0, -1):
        distance = bellman.distance(wealth.numerator, wealth.denominator)
        stake = policy.passing[remaining][distance] or 32
        wealth *= prod(Fraction(*waves.factor(points, 1, stake, d)) for d in waves.sums(data, 1))
        assert run.update(data) == (wealth >= 40)
        assert wealth == Fraction(run.num, run.den)
        if run.crossed:
            break
    assert run.crossed
    with pytest.raises(ValueError):
        run.update(data)


def test_outage_average_bound_and_diagnostics() -> None:
    assert Fraction(41, 1000) < waves.clean_bound(2) < Fraction(42, 1000)
    assert Fraction(53, 1000) < waves.clean_bound(3) < Fraction(54, 1000)
    assert waves.simulated(100, 2, 2, 8) == waves.simulated(100, 2, 2, 8)
    with pytest.raises(ValueError):
        waves.Monitor(120, 2, 1)
    with pytest.raises(ValueError):
        waves.Monitor(100, 2, 1).update_counts(((-1, -1), (0, 26)))
