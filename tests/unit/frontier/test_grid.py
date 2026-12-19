"""Cross-check analytical value iteration against direct outcome enumeration."""

from __future__ import annotations

from math import exp2, floor, fsum, log2
from typing import Any

import pytest

from bench.frontier import payoff
from bench.frontier.design import horizon, two_rounds

np: Any = pytest.importorskip("numpy")
fft: Any = pytest.importorskip("scipy.fft")


def test_fully_priced_event_is_unavailable() -> None:
    certain = payoff.terminal(200, 2, "pass", 600)
    with pytest.raises(ValueError, match="bounded purchase"):
        horizon.reserve_kernel([certain], [(0, 0)], np.ones(1), 4)


@pytest.mark.parametrize("side", ["pass", "block"])
def test_transition_operators(side: str) -> None:
    rate = 4
    n = horizon.BITS * rate + 1
    support = [(0, 1), (2, 0), (5, 1), (19, 2), (110, 0)]
    loss, gain = np.array(support).T
    probabilities = (0.1, 0.4, 0.3, 0.1, 0.1)
    mass = np.array(probabilities)
    # Deliberately nonlinear continuation to expose shifts and wrong rounding.
    values = [((n - i) / n) ** 2 for i in range(n + 1)]

    def interpolate(index: float) -> float:
        if index <= 0:
            return 1.0
        if index >= n:
            return 0.0
        k = floor(index)
        return values[k] + (index - k) * (values[k + 1] - values[k])

    length, spec = horizon.product_kernel(side, loss, gain, mass, rate)
    padded = np.zeros(length)
    padded[:n] = 1
    padded[n : 2 * n + 1] = values
    scores = fft.irfft(fft.rfft(padded) * spec, n=length)[:, 2 * n : 3 * n]
    for stake in (1, 16, 49, 63):
        shifts = []
        for a, b in support:
            u, v = two_rounds.product(side, stake, a, b)
            shifts.append(rate * log2(u / v))
        for i in range(n):
            truth = fsum(p * interpolate(i - s) for p, s in zip(probabilities, shifts, strict=True))
            assert scores[stake - 1, i] == pytest.approx(truth, abs=1e-11)

    b = 1 if side == "pass" else -18
    table = payoff.terminal(200, 2, side, b)
    indices, kernel = horizon.reserve_kernel([table], support, mass, rate)
    scores = kernel @ values
    assert len(indices) > 1
    cost = float(table.normalizer)
    for i in range(n):
        w = exp2(-i / rate)
        if w < cost:
            assert i not in indices
            continue
        got = 0.0
        for (a, g), p in zip(support, probabilities, strict=True):
            after = 1 - (1 - w) * (1 - table.rows[g][a] / table.scale) / (1 - cost)
            got += p * interpolate(-rate * log2(after)) if after > 0 else 0
        assert scores[i] == pytest.approx(got, abs=1e-11)
