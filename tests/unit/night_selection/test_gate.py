"""Numerical witnesses for the actual six-decimal agentstats 0.14.0 gate."""

from __future__ import annotations

from typing import Any

import pytest

from bench.night_k10 import score
from bench.sparse_arrays import Design
from bench.tuned.competitor import Gate
from bench.tuned.fast_validator import reference


def test_rounded_interval_boundaries_and_zero_variance() -> None:
    np = pytest.importorskip("numpy")
    pytest.importorskip("agentstats")
    gate = Gate()
    d = Design("edge", 100, 2)

    def arm(counts: list[int]) -> Any:
        a = np.zeros((10, 100), dtype=bool)
        j = 0
        for i, c in enumerate(counts):
            a[(j + np.arange(c)) % 10, i] = True
            j += c
        return a

    # Distances 35 and -36 against fixed-case half widths 35.000300 and
    # 35.999818 successes. Both interval endpoints round to the margin.
    a = np.stack(
        [
            arm(x)
            for x in (
                [7] * 3 + [8] * 89 + [9] * 8,
                [9] * 21 + [8] * 73 + [9] * 6,
                [10] * 81 + [0] * 19,
            )
        ]
    )
    b = np.stack(
        [
            arm(x)
            for x in (
                [9] * 3 + [8] * 80 + [9] * 17,
                [7] * 21 + [8] * 65 + [7] * 8 + [8] * 6,
                [10] * 79 + [0] * 21,
            )
        ]
    )
    expected = [reference(gate, x, y, d.margin) for x, y in zip(a, b, strict=True)]
    assert expected[:2] == [1, 0]
    result = score(d, a, b, gate)
    assert result.verdict.tolist() == expected
    assert result.launches.tolist() == [20] * 3


@pytest.mark.parametrize(("n", "m"), [(100, 2), (100, 3), (200, 2), (200, 3)])
def test_compares_every_reference_on_independent_and_shared_draws(n: int, m: int) -> None:
    np = pytest.importorskip("numpy")
    pytest.importorskip("agentstats")
    gate = Gate()
    rng = np.random.default_rng(455 + n + m)
    d = Design("mixed", n, m)
    a = rng.random((16, 10, n)) < 0.8
    b = rng.random((16, 10, n)) < 0.8 - m / 100
    a[::2, 0, :] = False
    b[1::3, 1, :] = True
    wanted = [reference(gate, x, y, d.margin) for x, y in zip(a, b, strict=True)]
    assert score(d, a, b, gate).verdict.tolist() == wanted
