"""The number functions give the same bits on every computer, and they are exact enough.

The digests are part of the format arci-change/11. If one of them has to change, old campaigns can
no longer be verified, so the rule needs a new format number.
"""

from __future__ import annotations

import math
from hashlib import sha256
from random import Random

import pytest

from arci.case_numbers import exact_floats, exp, log, log1p, power


def digest(values: list[float]) -> str:
    return sha256(",".join(v.hex() for v in values).encode()).hexdigest()


def points(low: float, high: float) -> list[float]:
    """Fixed points. Random.random has given the same numbers since Python 3.2."""
    rng = Random(20261231)
    return [low + (high - low) * rng.random() for _ in range(20_000)]


def ulps(found: float, exact: float) -> float:
    return abs(found - exact) / math.ulp(exact)


def test_exp() -> None:
    values = [exp(x) for x in points(-708.0, 40.0)]
    exact = [math.exp(x) for x in points(-708.0, 40.0)]
    assert max(map(ulps, values, exact)) < 3
    assert digest(values) == EXP
    assert exp(0.0) == 1.0
    assert exp(-708.1) == exp(-1e300) == 0.0


def test_log() -> None:
    values = [log(2.0 ** (x - 500)) for x in points(0.0, 1000.0)]
    exact = [math.log(2.0 ** (x - 500)) for x in points(0.0, 1000.0)]
    assert max(map(ulps, values, exact)) < 3
    near = [log(1 + x) for x in points(-1e-3, 1e-3)]
    assert max(map(ulps, near, [math.log(1 + x) for x in points(-1e-3, 1e-3)])) < 3
    assert digest([*near, *(log(x) for x in points(1e-12, 1e5))]) == LOG
    assert log(1.0) == 0.0


def test_log1p() -> None:
    for low, high in ((-0.9999, 1e5), (-1e-9, 1e-9), (-0.5, 0.5)):
        values = [log1p(x) for x in points(low, high)]
        assert max(map(ulps, values, map(math.log1p, points(low, high)))) < 6
    assert digest([log1p(x) for x in points(-0.9999, 3.0)]) == LOG1P
    assert log1p(0.0) == 0.0


def test_power() -> None:
    assert [power(3.0, n) for n in range(5)] == [1.0, 3.0, 9.0, 27.0, 81.0]


@pytest.mark.parametrize(
    "wrong", [{"big": 1e16 + 2.0}, {"bit": 3.0001}, {"least": 5e-324}, {"bit": 4.0}]
)
def test_a_computer_that_rounds_otherwise_is_noticed(wrong: dict[str, float]) -> None:
    assert exact_floats()
    assert not exact_floats(**wrong)


EXP = "2edb245723b7ab0e05ce0b4b1453cfd86b001f630057b2d372184d9c2f57d575"
LOG = "ebf93ab59654baca60bb02b0528c4224f132f5a9e31c3f3c801e074b75462652"
LOG1P = "79c0031ff72e5138d9309084c6b1b68f0b7b08c44f1dec2f4e2846aebddb92d5"
