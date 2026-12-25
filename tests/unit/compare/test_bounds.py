"""Record 0044: the range for an average over tests that differ from each other."""

from __future__ import annotations

import random
from fractions import Fraction
from itertools import combinations_with_replacement

import pytest

from arci.compare import bounds

# Made with exact fractions and 60-digit decimals by expanding the polynomial, not by this code.
REFERENCE = [
    ("20 unchanged", "0*20", -0.168433470983085, 0.168433470983085),
    ("36 unchanged", "0*36", -0.0973937559144919, 0.0973937559144919),
    ("5 up", "1*5", -0.043647500209963, 1),
    ("6 up", "1*6", 0.0814837471201989, 1),
    ("6 up of 10", "1*6 0*4", 0.0481223894689578, 0.895544772692796),
    ("25 up and 5 down of 100", "1*25 -1*5 0*70", 0.0615691759858241, 0.341072834778685),
    ("4 up and 1 down of 50", "1*4 -1*1 0*45", -0.0700328344825489, 0.208484346093),
    ("9 up and 1 down", "1*9 -1*1", 0.0313385377212459, 0.995),
    ("8 up and 1 down", "1*8 -1*1", -0.0417205320656332, 0.994444444444444),
    ("100 up by a tenth", "1/10*100", 0.0601616380903059, 0.132595023380659),
    ("fifths", "1/5*9 -1/5*11 0*69", -0.0493322175607976, 0.0406305535883044),
    ("30 up and 20 down of 100", "1*30 -1*20 0*50", -0.0903635331467464, 0.284924382690972),
    ("one test", "1/3*1", -0.966666666666667, 0.983333333333333),
    ("all down", "-1*7", -1, -0.180767205549993),
    ("mixed scores", "1/7*3 -2/9*4 5/11*6 0*2 1*1", -0.0810418483618786, 0.464318925556566),
]


def changes(text: str) -> list[float]:
    parts = (part.split("*") for part in text.split())
    return [float(Fraction(value)) for value, count in parts for _ in range(int(count))]


@pytest.mark.parametrize(("name", "text", "low", "high"), REFERENCE)
def test_reference_values(name: str, text: str, low: float, high: float) -> None:
    values = changes(text)
    assert bounds.lower(values) == pytest.approx(low, abs=1e-9), name
    assert bounds.upper(values) == pytest.approx(high, abs=1e-9), name


def test_order_does_not_matter_and_long_runs_do_not_overflow() -> None:
    gains_first = [1.0] * 1100 + [-1.0] * 1100
    shuffled = gains_first[:]
    random.Random(1).shuffle(shuffled)
    assert bounds.lower(gains_first) == bounds.lower(shuffled) == -bounds.upper(gains_first)
    assert -0.06 < bounds.lower(gains_first) < -0.05


def test_many_unchanged_tests_do_not_underflow() -> None:
    assert bounds.lower([0.0] * 2000) == pytest.approx(0.025 ** (1 / 2000) - 1, abs=1e-12)
    assert (
        -0.0011 < bounds.lower([1.0] + [0.0] * 2999) < 0 < bounds.lower([1.0] * 30 + [0.0] * 2970)
    )


def test_the_work_is_bounded_and_a_smaller_group_only_widens() -> None:
    for count in (10, 1000, 10_000, 100_000):
        assert count * bounds._largest_group(count, 1.0, 1e-9) <= max(count, bounds.WORK)  # pyright: ignore[reportPrivateUsage]
    generator = random.Random(2)
    for _ in range(20):
        values = [generator.choice((-1.0, 0.0, 0.0, 0.0, 1.0)) for _ in range(300)]
        full = bounds.lower(values)
        original, bounds.WORK = bounds.WORK, 300 * 8  # pyright: ignore[reportConstantRedefinition]
        try:
            assert bounds.lower(values) <= full + 1e-12
        finally:
            bounds.WORK = original  # pyright: ignore[reportConstantRedefinition]


def test_the_range_moves_with_every_test() -> None:
    """Filling a gap at its worst gives the lowest range, whatever the other tests did."""
    generator = random.Random(3)
    for _ in range(300):
        values = [generator.uniform(-1, 1) for _ in range(generator.randint(1, 12))]
        raised = values[:]
        position = generator.randrange(len(values))
        raised[position] = generator.uniform(raised[position], 1)
        assert bounds.lower(raised) >= bounds.lower(values) - 1e-12
        assert bounds.upper(raised) >= bounds.upper(values) - 1e-12


def _miss_rate(ups: list[float], downs: list[float], ends: dict[tuple[int, int], float]) -> float:
    """The exact chance that the lower end lies above the true average."""
    chances = {(0, 0): 1.0}
    for up, down in zip(ups, downs, strict=True):
        step: dict[tuple[int, int], float] = {}
        for (a, b), chance in chances.items():
            for key, weight in (((a + 1, b), up), ((a, b + 1), down), ((a, b), 1 - up - down)):
                step[key] = step.get(key, 0.0) + chance * weight
        chances = step
    truth = (sum(ups) - sum(downs)) / len(ups)
    return sum(chance for key, chance in chances.items() if ends[key] > truth + 1e-12)


@pytest.mark.parametrize("side", [0.025, 0.1, 0.5])
@pytest.mark.parametrize("count", range(2, 9))
def test_exact_error_rate_over_unlike_tests(count: int, side: float) -> None:
    """Search unlike tests for a case where one end misses more often than its share."""
    ends = {
        (values.count(1), values.count(-1)): 2
        * bounds.lower_mean([(1 + value) / 2 for value in values], side)
        - 1
        for values in combinations_with_replacement((-1, 0, 1), count)
    }
    generator = random.Random(count * 1000 + int(side * 100))
    worst = settled = 0.0
    for trial in range(1500):
        shape = generator.choice((1, 3, 9))
        ups = [generator.random() ** shape for _ in range(count)]
        downs = [generator.random() ** shape for _ in range(count)]
        if trial % 3 == 0:
            # No test ever stays the same.
            downs = [1 - up for up in ups]
        for index in range(count):
            total = ups[index] + downs[index]
            if total > 1:
                ups[index], downs[index] = ups[index] / total, downs[index] / total
        if trial % 2 and trial % 3:
            # A true average of exactly zero, where naming a winner is always wrong.
            most = max(sum(ups), sum(downs))
            least = min(sum(ups), sum(downs))
            heavier = ups if sum(ups) == most else downs
            heavier[:] = [value * least / most for value in heavier]
            settled = max(settled, _miss_rate(ups, downs, ends))
        worst = max(worst, _miss_rate(ups, downs, ends))
    assert worst <= side
    if count >= 6:
        assert settled > 0
