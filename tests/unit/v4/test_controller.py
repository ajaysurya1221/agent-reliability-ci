"""Independent integer and vector comparisons. Use disjoint synthetic unit draws."""

from __future__ import annotations

from importlib import import_module

import pytest

from bench.frontier import draw as original
from bench.frontier import online, study
from bench.sparse_arrays import Design
from bench.v4 import control, draw, scalar
from bench.v4.study import DOMAIN


def test_regenerate() -> None:
    pytest.importorskip("numpy")
    assert control.packed() == control.fit(100) + control.fit(200)


@pytest.mark.parametrize("bet", [0, -1, 64, -999, True])
def test_reject_ordinary(bet: int) -> None:
    with pytest.raises(ValueError):
        scalar.validate_bet(200, 2, 1, bet, False)
    if bet != -1:
        with pytest.raises(ValueError):
            scalar.validate_bet(200, 2, 1, bet, True)


def test_exception_blocks_entire_stream() -> None:
    stream = scalar.Stream(control.OPTIONS["waive"], 3)
    d = Design("oof-D", 200, 2)
    with pytest.raises(ValueError, match="malformed"):
        stream.step(d, [[(0, 0)] * 200, [(0, 0)] * 199])
    with pytest.raises(RuntimeError, match="aborted"):
        stream.step(d, [])
    with pytest.raises(ValueError):
        scalar.Stream(control.OPTIONS["waive"], 0)


@pytest.mark.parametrize("n", [100, 200])
def test_scalar_scores(n: int) -> None:
    np = pytest.importorskip("numpy")
    rng = np.random.default_rng(study.seed(DOMAIN, "unit", "actions", n))
    for variant in control.OPTIONS.values():
        for cap in range(9, 21):
            for t in (2, cap - 2):
                args = [
                    rng.integers(0, high, size=256, dtype=np.int32) for high in (340, 40, 321, 321)
                ]
                vector = control.decide(n, 2, t, args[0], args[1], args[2], args[3], variant, cap)
                for column in range(len(args[0])):
                    loss, gain, dp, db = (int(x[column]) for x in args)
                    exact = control.choose(n, 2, t, loss, gain, dp, db, variant, cap)
                    assert exact == tuple(int(x[column]) for x in vector)


def test_overlapping_all_caps_and_routes() -> None:
    pytest.importorskip("numpy")
    pytest.importorskip("agentstats")
    np = import_module("numpy")
    for i, spec in enumerate(study.roster("mixed")[0]):
        seed = study.seed(DOMAIN, "unit", "paired", i)
        d = Design("oof-" + spec["population"], spec["n"], spec["m"])
        old, new, masks = draw.sample(spec, d, np.random.default_rng(seed), 3)
        rows = [draw.pairs(old, new, masks, k) for k in range(3)]
        ref = original.generate((spec, seed, 3, online.CANDIDATE))
        targets = control.OPTIONS.values() if spec["m"] == 2 else (control.OPTIONS["reference"],)
        for v in targets:
            a, b, flag = draw.build(d, old, new, ref[:, :2], v, i % 12, masks)
            if v == control.OPTIONS["reference"]:
                assert np.array_equal(a, ref[:, 21:33])
                assert np.array_equal(b, ref[:, 33:45])
            for k, tape in enumerate(rows):
                assert online.observable(d, tape[:2]) == flag[k]
                for cap in range(9, 21):
                    for route in ("direct", "local"):
                        data = a if route == "direct" else b
                        result = scalar.run(d, tape, cap, route, v)
                        assert data[k, cap - 9] == 5 * (result.launches // 2) + result.code


def test_missing_veto_and_both_arms_erase_evidence() -> None:
    for variant in control.OPTIONS.values():
        for cap in range(9, 21):
            for route in ("direct", "local", "prior"):
                d = Design("oof-D", 200, 2)
                erased = [[(None, None)] * 200] * 20
                outcome = scalar.run(d, erased, cap, route, variant)
                assert outcome.code == 3 and outcome.launches == 3
                missing = [[(1, 1)] * 199 + [(None, 1)]] * 20
                assert scalar.run(d, missing, cap, route, variant) == online.run(
                    d, missing, cap, route
                )
