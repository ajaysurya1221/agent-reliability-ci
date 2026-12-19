"""Primal checks for the empirical whole-stream mixture bounds."""

from fractions import Fraction
from itertools import combinations, product

import pytest

from bench.frontier.design.portfolio import Point, bounds, upper


def brute(points: tuple[Point, ...], joint: bool) -> Fraction:
    # In two dimensions a linear maximum occurs at a vertex or on an
    # edge intersecting the vertical axis (or diagonal for joint slack).
    scores = [min(x, y) if joint else y for x, y in points if joint or x >= 0]
    for (a, b), (c, d) in combinations(points, 2):
        left, right = (a - b, c - d) if joint else (a, c)
        if left * right < 0:
            scores.append((left * d - right * b) / (left - right))
    return max(scores)


def test_dual_matches_independent_primal() -> None:
    pts = tuple((Fraction(a), Fraction(b)) for a, b in product((-3, 0, 1, 5), repeat=2))
    for points in combinations(pts, 3):
        assert upper(points, joint=True) == brute(points, True)
        if max(x for x, _ in points) < 0:
            with pytest.raises(ValueError, match="infeasible"):
                upper(points)
        else:
            assert upper(points) == brute(points, False)
    with pytest.raises(ValueError, match="no policies"):
        upper(())


def test_development_bound() -> None:
    assert bounds() == {
        "joint_slack_pp": Fraction(236521, 2054556),
        "block_slack_given_gain_pp": Fraction(236521, 1822716),
        "embedded_vs_raw_given_block_pp": Fraction(-96725, 174528),
    }
