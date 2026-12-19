"""Independent checks for upper charge envelopes and their uncertainty accounting."""

from fractions import Fraction
from itertools import combinations, product
from math import exp, fsum, log, log1p, prod
from pathlib import Path

import pytest

from bench.v4 import cost


def test_pilot_and_focal_prng_domains_are_disjoint() -> None:
    assert cost.DOMAIN == "arci-v4-cost-development/1"
    assert sum(cost.SIZES.values()) == 1084
    assert cost.GATES == (3, 4, 5)
    keys = {
        cost.seed(section, i, offset)
        for section, width in cost.SIZES.items()
        for i in range(width)
        for offset in (-1, 0, *cost.LOOKS)
    }
    assert len(keys) == 1084 * (2 + len(cost.LOOKS))
    assert cost.PILOT_TAIL * 6 + cost.FOCAL_TAIL * 1084 * 3 * len(cost.RATES) <= 0.05
    assert all(0 < rate < 1 / 21 for rate in cost.RATES)


def test_prefix_kl_covers_heterogeneous_independent_flags() -> None:
    # Exhaustively compute the lower-tail failure probability under unlike rates.
    alpha = 0.1
    probs = (0.0, 0.05, 0.3, 0.35, 0.61, 0.68, 0.79, 0.93)
    n = len(probs)
    truth = fsum(probs) / n
    missed = 0.0
    for bits in product((False, True), repeat=n):
        if cost.upper(sum(bits), n, alpha) < truth:
            missed += prod(p if b else 1 - p for p, b in zip(probs, bits, strict=True))
    assert missed <= alpha
    assert cost.upper(0, n, alpha) == pytest.approx(1 - alpha ** (1 / n))
    assert cost.upper(n, n, alpha) == 1.0
    for k, size in ((-1, 2), (1, 0), (5, 4)):
        with pytest.raises(ValueError):
            cost.upper(k, size)


def test_without_replacement_domination_including_focal_exclusion() -> None:
    # Exact mixture over all t-subsets and all independent Bernoulli outcomes.
    roster = [Fraction(p, 10) for p in (0, 1, 1, 2, 3, 4, 10)]
    for focal in range(len(roster)):
        others = roster[:focal] + roster[focal + 1 :]
        p = float(sum(roster) / len(others))
        for t in range(1, len(others) + 1):
            subsets = list(combinations(others, t))
            mass = [Fraction(0)] * (t + 1)
            for subset in subsets:
                for bits in product((False, True), repeat=t):
                    values = [x if b else 1 - x for b, x in zip(bits, subset, strict=True)]
                    mass[sum(bits)] += prod(values, start=Fraction(1)) / len(subsets)
            for k in range(1, t + 2):
                assert float(sum(mass[k:])) <= cost.tail(t, k, p)


def test_route_upper_cold_start_and_monotonicity() -> None:
    for width in cost.SIZES.values():
        h, js = cost.routes(width, 0.0, 0.0)
        assert h == pytest.approx(0.0, abs=2e-12)
        assert js == pytest.approx((2 / width,) * 3, abs=2e-12)
        h, (three, four, five) = cost.routes(width, 0.25, 0.024)
        assert 0 < h < 0.001 and three > four > five > 2 / width
    for args in ((56, 0.0, 0.0), (100, 0.3, 0.4), (57, 1.1, 0.2)):
        with pytest.raises(ValueError):
            cost.routes(*args)


def test_confidence_limits_cover_optional_checkpoints() -> None:
    # At any mean, the candidate test's expectation is <= 1 after normalization.
    for p in (0.0, 0.1, 0.5, 0.9, 1.0):
        mean = (1 - p) * 3 + p * 41
        for r in cost.RATES:
            expectation = (1 - p) * (1 + r * 17) + p * (1 - r * 21)
            assert 0 < expectation <= exp(r * (20 - mean)) + 1e-14
    n = cost.LOOKS[-1]
    for value in (3, 13, 19, 20, 22, 41):
        logs = [n * log1p(r * (20 - value)) for r in cost.RATES]
        upper = cost.bounds([logs], n)[0]
        assert value <= upper <= 41
        assert (upper <= 20) == (value < 20)
        if upper < 41:
            assert max(
                v + n * r * (upper - 20) for v, r in zip(logs, cost.RATES, strict=True)
            ) >= -log(cost.FOCAL_TAIL)


def test_local_envelope_is_restricted_to_common_three_point_policy() -> None:
    np = pytest.importorskip("numpy")
    from bench.sparse_arrays import Design

    paths = np.ones((2, 20, 200), dtype=bool)
    with pytest.raises(ValueError, match="common policy"):
        cost.local(Design("an-tool", 200, 2), paths, paths)
    charges = cost.local(Design("an-tool", 200, 3), paths, paths)
    assert all(5 <= c <= 41 and c % 2 == 1 for c in charges)


def test_replay_rejects_tampering_and_never_overwrites(tmp_path: Path) -> None:
    evidence = tmp_path / "cost.json"
    cost.save_or_check({"digest": "test"}, evidence, None)
    original = evidence.read_bytes()
    cost.save_or_check({"digest": "test"}, None, evidence)
    with pytest.raises(ValueError, match="differs"):
        cost.save_or_check({"digest": "different"}, None, evidence)
    with pytest.raises(FileExistsError):
        cost.save_or_check({"digest": "different"}, evidence, None)
    assert evidence.read_bytes() == original
