"""Fixed-stake arithmetic and wrong-direction checks under changing means."""

from fractions import Fraction
from itertools import product
from math import prod

import pytest

from arci.centered import capped
from bench.average_loss import STAKES, RunningMean, scale


def test_keep_stakes_fixed_and_shrink_shifts() -> None:
    history = [-18, -18, 2, 18]
    d = scale(history, 2, 18)
    assert d > 22 and min(capped(history, d, 2, (32, 32))) == 28
    assert min(capped(history, d - 1, 2, (32, 32))) < 28
    assert scale([1] * 4, 2, 1) == 5


def test_raw_mixture_at_every_look() -> None:
    trace = RunningMean(3, 3)
    m = Fraction(3, 100)
    reference = {(s, a): Fraction(1) for s in (1, -1) for a in STAKES}
    history = [0] * 3
    for t, ds in enumerate(((1, 0, -1), (-1, -1, 1), (0, -1, 1), (-1, 0, -1))):
        d = scale(history, 3, t)
        shift = [(x - Fraction(sum(history), 3)) / d for x in history]
        assert trace.step([(int(x < 0), int(x > 0)) for x in ds]) == (False, False)
        for s, a in reference:
            reference[s, a] *= prod(
                1 + Fraction(s * a, 64) * (x + m - z) / (1 - s * m)
                for x, z in zip(ds, shift, strict=True)
            )
        for s, side in ((1, trace.passing), (-1, trace.blocking)):
            assert side.value() == sum(reference[s, a] for a in STAKES) / len(STAKES)
        history = [x + y for x, y in zip(history, ds, strict=True)]


def test_missing_is_worst_case_and_has_zero_history() -> None:
    trace = RunningMean(3, 3)
    with pytest.raises(ValueError):
        trace.step([(1, 0)] * 2)
    with pytest.raises(ValueError):
        trace.step([(0, None), (5, 1), (0, 0)])
    trace.step([(None, None), (None, 1), (0, None)])
    assert trace.scores == [0, 0, 0] and trace.round == 1
    for x, y, z, w in product((0, 1), repeat=4):
        complete = RunningMean(3, 3)
        complete.step([(x, y), (z, 1), (0, w)])
        assert trace.passing.value() <= complete.passing.value()
        assert trace.blocking.value() <= complete.blocking.value()


def test_enumerate_changing_means_over_all_looks() -> None:
    # One task, D in {-1,+1}. Unusually large margin makes crossings
    # observable in a short exact enumeration. Count only claims made
    # against the running conditional mean at the same look.
    probabilities = [Fraction(1, 4), Fraction(1, 8), Fraction(0), Fraction(1, 8)] * 2
    wrong = Fraction(0)
    true = Fraction(0)
    for bits in product((0, 1), repeat=len(probabilities)):
        chance = prod(p if x else 1 - p for x, p in zip(bits, probabilities, strict=True))
        if not chance:
            continue
        state = RunningMean(1, 75)
        total = Fraction(0)
        mistake = correct = False
        for bit, p in zip(bits, probabilities, strict=True):
            total += 2 * p - 1 + Fraction(3, 4)
            crossing, _ = state.step([(1 - bit, bit)])
            mistake |= crossing and total <= 0
            correct |= crossing and total > 0
        wrong += chance * mistake
        true += chance * correct
    assert 0 < wrong <= Fraction(1, 40)
    assert true > 0


def test_crossings_are_prefix_specific() -> None:
    state = RunningMean(100, 2)
    assert state.step([(0, 1)] * 100) == (True, False)
    state.step([(1, 0)] * 100)
    assert state.step([(1, 0)] * 100) == (False, True)
