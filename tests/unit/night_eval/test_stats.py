"""Finite-sample bounds and matched tables. The core suite needs no SciPy."""

from __future__ import annotations

from math import log, sqrt

import pytest

from bench import night_eval_stats as stats


def test_exact_point_and_tail_limits() -> None:
    n = 10000
    alpha = 0.015 / 3556
    assert stats.cp_upper(0, n, 0.025) == pytest.approx(1 - 0.025 ** (1 / n))
    assert stats.cp_upper(n, n, alpha) == 1
    for invalid in [(-1, n, alpha), (n + 1, n, alpha), (0, 0, alpha), (0, n, 0)]:
        with pytest.raises(ValueError):
            stats.cp_upper(*invalid)
    hist = [0] * 42
    hist[20] = n
    constant = stats.costs(hist, "K10", alpha)
    assert constant["upper"] == constant["mean"] == 20
    assert constant["above20"] == 0 and constant["budget_clear"]
    hist[20] = 0
    hist[19] = n
    costs = stats.costs(hist, "v21", alpha)
    bounds = costs["upper_components"]
    assert bounds["hoeffding"] == pytest.approx(19 + 38 * sqrt(log(3 / alpha) / (2 * n)))
    assert bounds["empirical_bernstein"] == pytest.approx(
        19 + 7 * 38 * log(6 / alpha) / (3 * (n - 1))
    )
    # Sixteen units of tails have probability one, the other 22 units have no hits.
    assert bounds["exact_binomial_tails"] == pytest.approx(
        19 + 22 * (1 - (alpha / (3 * 19)) ** (1 / n))
    )
    assert costs["upper"] == min(bounds.values()) and costs["budget_clear"]


def test_invalid_histograms_and_rare_delays() -> None:
    hist = [0] * 42
    hist[3], hist[21], hist[41] = 94, 4, 2
    out = stats.costs(hist, "v8", None)
    assert [out[k] for k in ("minimum", "p50", "p95", "p99", "maximum", "above20")] == [
        3,
        3,
        21,
        41,
        41,
        6,
    ]
    with pytest.raises(ValueError):
        stats.costs(hist, "K10", 0.02)
    hist[4] = 1
    with pytest.raises(ValueError):
        stats.costs(hist, "v21", 0.02)


def test_paired_power_and_nominal_noninferiority() -> None:
    ties = stats.paired(0, 0, 50000, 1e-6, iid=True)
    assert ties["lower"] < 0 and ties["noninferior"] and not ties["superior"]
    ahead = stats.paired(5000, 1000, 50000, 1e-6, iid=True)
    assert ahead["superior"] and ahead["delta"] == 0.08 and ahead["ties"] == 44000
    lost = stats.paired(1000, 5000, 50000, 1e-6, iid=True)
    assert not lost["noninferior"] and not lost["superior"]
    # Independent nonidentical cells use only the bounded-range result.
    group = stats.paired(1000, 5000, 50000, 1e-6, iid=False)
    assert group["lower"] == pytest.approx(-0.08 - sqrt(2 * log(1e6) / 50000))
    assert set(group["lower_components"]) == {"hoeffding"}
    with pytest.raises(ValueError):
        stats.paired(10, 11, 20, 0.01, iid=True)


def test_matched_tables_reject_reversed_methods() -> None:
    h = [0] * 42
    h[5] = 10
    row: stats.Row = dict(
        reps=10,
        methods={
            "v21": dict(PASS=4, BLOCK=4, INC=2, launch_hist=h),
            "v8": dict(PASS=5, BLOCK=2, INC=3, launch_hist=h),
        },
        joint={"v21": {"v8": [1, 2, 1, 0, 1, 1, 1, 0, 3]}},
    )
    stats.validate(row, ("v8", "v21"), ("v21",))
    row["joint"]["v21"]["v8"] = [1, 0, 1, 2, 1, 0, 1, 1, 3]
    with pytest.raises(ValueError, match="unmatched"):
        stats.validate(row, ("v8", "v21"), ("v21",))


def test_grouped_power_uses_the_target_for_each_row() -> None:
    h = [0] * 42
    h[5] = 10
    row: stats.Row = dict(
        reps=10,
        methods={
            "v21": dict(PASS=4, BLOCK=4, INC=2, launch_hist=h),
            "v8": dict(PASS=5, BLOCK=2, INC=3, launch_hist=h),
        },
        joint={"v21": {"v8": [1, 2, 1, 0, 1, 1, 1, 0, 3]}},
        metrics={m: dict(mean=5, upper=6, budget_clear=True) for m in ("v21", "v8")},
    )
    aggregate = stats.summary(
        [row | {"target": 1}, row | {"target": -1}], stats.ALPHA, individual=False
    )
    paired = aggregate["paired"]["v21"]["v8"]
    assert (paired["wins"], paired["losses"], paired["ties"]) == (4, 3, 13)
    assert paired["delta"] == 0.05
    with pytest.raises(ValueError, match="mixed boundary"):
        stats.summary([row | {"target": 1}, row | {"target": None}], stats.ALPHA, individual=False)
