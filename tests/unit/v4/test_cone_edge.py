"""Compare edge-family enclosures with unrestricted small-n rational grids."""

from fractions import Fraction as F
from itertools import combinations_with_replacement, product
from math import prod

import pytest

from bench.frontier.payoff import terminal
from bench.v4.cone_edge import counterexamples, enclose


@pytest.mark.parametrize(("side", "cut"), [("pass", 0), ("block", -9)])
def test_complete_trinomial_grid(side: str, cut: int) -> None:
    # Each of four tasks can put positive mass on all three outcomes.
    laws = [(i, j, 6 - i - j) for i in range(7) for j in range(7 - i)]
    paths: list[tuple[int, ...]] = []
    for path in product(range(3), repeat=4):
        loss, gain = path.count(0), path.count(1)
        score = 3 * loss - 2 * gain if side == "pass" else 4 * gain - 3 * loss
        if score <= cut:
            paths.append(path)
    best = 0
    for tasks in combinations_with_replacement(laws, 4):
        net = sum(x - y for x, y, _ in tasks)
        if (side == "pass" and net < 12) or (side == "block" and net > 12):
            continue
        hits = sum(prod(t[k] for t, k in zip(tasks, p, strict=True)) for p in paths)
        best = max(best, hits)
    complete = enclose(4, 2, side, cut)
    start = enclose(4, 2, side, cut, max_splits=0)
    assert start.lower <= complete.lower <= complete.upper <= start.upper
    assert complete.upper - complete.lower <= F(1, 1000)
    assert 0 < F(best, 6**4) <= complete.upper
    if side == "block":
        assert F(best, 6**4) == complete.lower == F(125, 216)
    else:
        assert complete.upper < terminal(4, 50, side, cut).normalizer


def test_all_invalid_prices_have_rational_witnesses() -> None:
    rows = counterexamples()
    assert len(rows) == 4
    for side, cut, prob, estimated in rows:
        assert prob > estimated
        assert prob <= terminal(200, 2, side, cut).normalizer
    assert rows[0][2] / rows[0][3] > F(109, 100)


def test_no_large_suite_price_or_silent_timeout() -> None:
    with pytest.raises(ValueError, match="unsupported"):
        enclose(200, 4, "pass", 0)
    limited = enclose(6, 2, "pass", 0, max_splits=1)
    assert limited.splits == 1
    assert limited.upper - limited.lower > F(1, 1000)
