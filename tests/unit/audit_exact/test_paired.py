"""Cross-check the paired development accounting without consuming new data."""

from __future__ import annotations

import json
from fractions import Fraction as F
from hashlib import sha256
from math import comb, sqrt
from random import Random
from statistics import stdev

import pytest

from bench.audit_exact import paired as p


@pytest.mark.parametrize("file", p.PROFILES)
def test_plugin_means_and_independent_arms(file: str) -> None:
    rates = p.profile(file)
    assert len(rates) == 89
    assert sum(rates) == F(364, 5)
    assert set(rates) == {F(i, 5) for i in range(6)}
    for loss in p.LOSSES.values():
        new = p.shifted(rates, loss)
        assert all(0 <= b <= a for a, b in zip(rates, new, strict=True))
        assert (sum(rates) - sum(new)) / 89 == loss
        seed = f"{p.PROFILE_SEED}/{file}/test"
        rng = Random(seed)
        panel = next(p.plugin_panels(seed, rates, loss))
        for row in panel:
            for outcome, a, b in zip(row.differences, rates, new, strict=True):
                candidate = F(rng.randrange(b.denominator), b.denominator) < b
                baseline = F(rng.randrange(a.denominator), a.denominator) < a
                assert outcome == int(candidate) - int(baseline)
    with pytest.raises(ValueError):
        p.shifted(rates, F(1))


def test_outward_intervals_against_binomial_tails() -> None:
    n = 9
    for k in range(n + 1):
        low, high = p.limits(n, k)
        assert 0 <= low < high <= p.GRID

        def tail(x: int, terms: range) -> F:
            q = F(x, p.GRID)
            return sum((comb(n, j) * q**j * (1 - q) ** (n - j) for j in terms), F(0))

        if k > 0:
            assert tail(low, range(k, n + 1)) <= F(1, 80) < tail(low + 1, range(k, n + 1))
        if k < n:
            assert tail(high, range(k + 1)) <= F(1, 80) < tail(high - 1, range(k + 1))


def test_paired_error_uses_shared_draws_and_does_not_force_zero_interval() -> None:
    example = p.contrast(10, 3, 2)
    assert example["difference_pp"] == 10
    assert example["mcse_pp"] == round(100 * stdev([1] * 3 + [-1] * 2 + [0] * 5) / sqrt(10), 5)
    assert p.contrast(2048, 0, 0)["pointwise_95_pp"] == [-0.22, 0.22]
    with pytest.raises(ValueError):
        p.contrast(4, 2, 3)


def test_paired_receipt_matches_original_and_every_shared_total() -> None:
    receipt = json.loads((p.HERE / "paired.json").read_text(encoding="utf8"))
    previous = json.loads((p.HERE / "development.json").read_text(encoding="utf8"))
    assert receipt["stage"] == "paired_synthetic_development"
    for key in ("held_out", "eligible_for_ci", "qualified", "live_authorized"):
        assert receipt[key] is False
    for key in ("campaigns_per_case", "designs", "pilot", "fixed_q", "tasks", "rounds", "margin"):
        assert receipt[key] == previous[key]
    n = receipt["campaigns_per_case"]
    assert receipt["launch_cap"] == 11
    assert set(receipt["synthetic"]) == set(previous["cases"])
    assert set(receipt["plugin"]) == set(p.PROFILES)
    for name, case in receipt["synthetic"].items():
        assert case["methods"] == previous["cases"][name]["methods"]
        assert receipt["loss"][name] == previous["cases"][name]["loss"]
    all_cases = list(receipt["synthetic"].values())
    for file, source in receipt["plugin"].items():
        assert source["source_sha256"] == p.PROFILES[file]
        assert set(source["cases"]) == set(p.LOSSES)
        rates = p.profile(file)
        assert source["task_counts_by_passes"] == [rates.count(F(i, 5)) for i in range(6)]
        for case in source["cases"].values():
            assert set(case["methods"]) == set(p.PROFILE_METHODS)
            all_cases.append(case)
    assert len({case["panels_sha256"] for case in all_cases}) == len(all_cases) == 10
    for case in all_cases:
        results = case["methods"]
        expected = {
            f"{m}-{reference}"
            for reference in ("released", "c1")
            for m in results
            if m not in ("released", reference)
        }
        assert set(case["paired"]) == expected
        for method, tally in results.items():
            assert sum(tally[v] for v in ("PASS", "BLOCK", "ERROR", "INCONCLUSIVE")) == n
            assert tally["pairs"] % 89 == 0
            assert tally["launches"] == n + 2 * (tally["pairs"] // 89)
            assert case["mean_launches"][method] == round(tally["launches"] / n, 5)
            assert 3 * n <= tally["launches"] <= 11 * n
        assert results["simplex"]["launches"] == n * 11
        for pair, events in case["paired"].items():
            first, second = pair.split("-")
            assert set(events) == {"PASS", "BLOCK"}
            for event, stats in events.items():
                x, y = results[first][event], results[second][event]
                a, b = stats["first_only"], stats["second_only"]
                assert 0 <= a <= min(x, n - y)
                assert 0 <= b <= min(y, n - x)
                assert a - b == x - y
                assert stats == p.contrast(n, a, b)


def test_original_stream_and_one_heterogeneous_stream_match_digest() -> None:
    receipt = json.loads((p.HERE / "paired.json").read_text(encoding="utf8"))
    file = "forge-opus-4.6.jsonl"
    for panels, case in (
        (p.synthetic_panels("unchanged", F(0)), receipt["synthetic"]["unchanged"]),
        (
            p.plugin_panels(f"{p.PROFILE_SEED}/{file}/boundary", p.profile(file), p.MARGIN),
            receipt["plugin"][file]["cases"]["boundary"],
        ),
    ):
        digest = sha256()
        for panel in panels:
            for row in panel:
                digest.update(bytes(1 + v for v in row.differences if v is not None))
        assert digest.hexdigest() == case["panels_sha256"]
