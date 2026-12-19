"""Independent checks of development-only assumptions and one-sided forecasts."""

from __future__ import annotations

import json
from fractions import Fraction
from math import exp, fsum, lgamma, log, log1p
from pathlib import Path

import pytest

from bench import ledger_bounds
from bench.v4 import cost, diagnostics, draw, scalar
from bench.v4 import direction_forecast as f


def test_unresolved_only_and_independent_fresh_seeds() -> None:
    pytest.importorskip("numpy")
    work = f.jobs()
    assert f.DOMAIN == "arci-v4-development/direction-forecast/1"
    assert f.DOMAIN not in (cost.DOMAIN, diagnostics.DOMAIN)
    assert f.DRAWS == 100_000 and f.BATCH == 2000 and f.STREAMS == 60_000
    assert f.TAIL * 52 + 6 * cost.PILOT_TAIL <= 0.05
    old = json.loads(Path(f.__file__).with_name("diagnostics-dev.json").read_bytes())
    expected = {
        (row["index"], t["code"], t["denominator"])
        for row in old["sections"]["other"]["routed"]["cells"]
        for t in row["directions"]
        if t["upper"] > 1 / t["denominator"]
    }
    assert {(i, k, d) for i, _, pairs in work for k, d in pairs} == expected
    assert len(expected) == 52 and len(work) == 37
    seeds = {
        cost.seed("other", i, start, domain=f.DOMAIN)
        for i, _, _ in work
        for start in range(0, f.DRAWS, f.BATCH)
    }
    assert len(seeds) == 1850
    assert seeds.isdisjoint(
        cost.seed("other", i, start) for i in range(508) for start in (-1, 0, *cost.LOOKS)
    )
    for _, spec, pairs in work:
        n, m = spec["n"], spec["m"]
        # Each initial capital divided by the common threshold gives its own alpha.
        state = scalar.apex_stop.state(n, m, scalar.selected(scalar.Design(spec["source"], n, m)))
        for k, d in pairs:
            capital = state.wealth_ratios()[0 if k == 2 else 1]
            assert Fraction(*capital) / 40 == Fraction(1, d)
    assert f.pilot()["either_upper"] == pytest.approx(0.003986143097844222)


def test_refuse_unverified_laws() -> None:
    pytest.importorskip("numpy")
    grid = diagnostics.cells("other")
    for spec in (
        dict(grid[58], target=1),
        dict(grid[58], shape="loss3"),
        dict(grid[364], layout="mixture50"),
        dict(grid[364], swap_pairs=1),
        dict(grid[364], thinning=[1, 1]),
    ):
        with pytest.raises(ValueError):
            f.validate(spec)


def test_event_threshold_and_clearance_by_direct_binomial_sum() -> None:
    pytest.importorskip("scipy")
    assert f.DIRECTION == 0.015 / 712
    n = f.STREAMS
    for d, k in ((40, 1345), (72, 718), (50, 1061)):
        assert f.cutoff(d) == k
        assert ledger_bounds.binomial(k, n, f.DIRECTION) <= 1 / d
        assert ledger_bounds.binomial(k + 1, n, f.DIRECTION) > 1 / d
        item = f.forecast(2, d, int(k / n * f.DRAWS) - 100, 0.004)
        p = item["mixed_upper"]
        expected = fsum(
            exp(
                lgamma(n + 1) - lgamma(j + 1) - lgamma(n - j + 1) + j * log(p) + (n - j) * log1p(-p)
            )
            for j in range(k + 1)
        )
        assert item["clear_lower"] == pytest.approx(expected, rel=5e-10)
        assert item["fail_upper"] + item["clear_lower"] == pytest.approx(1)
        assert item["clear_plugin"] >= item["clear_lower"]


def test_route_envelope_bounds_every_smaller_route_weight() -> None:
    pytest.importorskip("scipy")
    for hits in (0, 960, 1200, 1500, f.DRAWS):
        d = 72
        cp = ledger_bounds.binomial(hits, f.DRAWS, f.TAIL)
        for cap in (0.0, 0.004, 1.0):
            row = f.forecast(2, d, hits, cap)
            for r in (0, cap / 2, cap):
                worst = (1 - r) * min(1 / d, cp) + r / d
                assert worst <= row["mixed_upper"] + 1e-14 <= 1 / d + 2e-14
            if cp > 1 / d or cap == 1:
                assert row["clear_lower"] == pytest.approx(f.DIRECTION, rel=0.2)
    with pytest.raises(ValueError):
        f.forecast(1, 40, 1000, 0.1)
    with pytest.raises(ValueError):
        f.forecast(0, 40, 1000, 1.2)


def test_small_disjoint_draw_matches_scalar_uncapped(monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("numpy")
    monkeypatch.setattr(f, "DOMAIN", "arci-v4-development/direction-unit/1")
    monkeypatch.setattr(f, "DRAWS", 17)
    monkeypatch.setattr(f, "BATCH", 11)
    grid = diagnostics.cells("other")
    for i in (58, 502):
        row = f.natural((i, grid[i], []))
        counts = [0, 0, 0]
        for start, n in ((0, 11), (11, 6)):
            d, old, new, _, _ = cost.sample("other", i, grid[i], start, n, domain=f.DOMAIN)
            for j in range(n):
                pairs = draw.pairs(old, new, None, j)
                out = scalar.run(d, pairs, 20, "prior", diagnostics.VARIANT)
                counts[out.code] += 1
        assert counts == row["counts"] and 2 <= row["checked"] <= 17


def test_archived_forecasts_recomputed_from_counts() -> None:
    pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    doc = json.loads(Path(f.__file__).with_name("direction-forecast.json").read_bytes())
    assert doc["stage"] == "development" and doc["domain"] == f.DOMAIN
    for key in ("qualified", "live_authorized", "eligible_for_ci", "eligible_for_selection"):
        assert doc[key] is False
    rows = [{k: v for k, v in r.items() if k != "directions"} for r in doc["cells"]]
    assert len({r["sha256"] for r in rows}) == 37
    assert all(f.DRAWS // f.BATCH <= r["checked"] <= f.DRAWS for r in rows)
    ledger_bounds.match(doc, f.report(f.jobs(), f.pilot(), rows), "forecast")
    rows[0]["counts"][1] -= 1
    with pytest.raises(ValueError):
        f.report(f.jobs(), f.pilot(), rows)
