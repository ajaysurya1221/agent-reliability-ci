"""Verify taskwise empirical laws and the separate stress reporting family."""

from __future__ import annotations

from fractions import Fraction
from pathlib import Path

import pytest

from bench import night_stress as stress
from bench.night_eval_stats import Row
from bench.sparse_arrays import Design


def test_loss_and_tails_follow_exact_marginal_means() -> None:
    for n in (100, 200):
        for m in (2, 3):
            d = Design("example", n, m)
            rate = Fraction(1707, 2000)
            noise = Fraction(1, 20)
            for shape, q in stress.QUARTERS.items():
                spec = stress.law(d, shape, rate, noise)
                p = Fraction(*spec["thinning"])
                delta = q * Fraction(m, 400)
                assert p * rate == delta == Fraction(spec["loss"])
                assert spec["target"] == (1 if q < 4 else -1 if q > 4 else None)
                swaps = (2 * m * n // 100) if shape.startswith("swap_") else 0
                assert spec["swap_pairs"] == swaps
                # After both orientations have been averaged, the initial
                # loss and gain each have mass u, and both pass with rate r-u.
                u = noise / 2 + Fraction(swaps, n)
                remaining_gain = u * (1 - p)
                new_loss = u + (rate - u) * p
                assert new_loss - remaining_gain == delta
                assert float(new_loss + remaining_gain) == spec["expected_disagreement"]
    with pytest.raises(ValueError, match="infeasible"):
        stress.law(Design("none", 100, 3), "swap_plus_m", Fraction(1), Fraction(0))


def test_group_multiplicity_does_not_pool_dependence_or_boundaries() -> None:
    plan: list[Row] = []
    for n in (100, 200):
        for m in (2, 3):
            for source in range(7 if n == 100 else 5):
                for layout in stress.LAYOUTS:
                    for shape, q in stress.QUARTERS.items():
                        plan.append(
                            dict(
                                stage="primary" if source < 2 else "transfer",
                                n=n,
                                m=m,
                                source=f"panel{source}",
                                layout=layout,
                                shape=shape,
                                target=None if q == 4 else (1 if q < 4 else -1),
                            )
                        )
    by_key: dict[str, set[tuple[str, bool, str]]] = {}
    for r in plan:
        for key in stress.groups(r):
            by_key.setdefault(key, set()).add((r["layout"], r["target"] is None, r["stage"]))
    assert all(len(values) == 1 for values in by_key.values())
    assert sum("boundary" in k for k in by_key) == 63
    assert len(plan) == 576 and len(by_key) == 87 + 63
    size = stress.allocation(plan, 8)["family_sizes"]
    assert size == dict(power=(432 + 87) * 7, error=(432 + 2 * 144) * 8, cost=2 * 576 * 8)
    multi = stress.allocation(plan, 10, 3)["family_sizes"]
    assert multi == dict(power=(432 + 87) * 9 * 3, error=720 * 10, cost=1152 * 10)


def test_weak_cost_evidence_stays_unresolved_and_boundary_has_no_power() -> None:
    def verdict(n: int, cost: int) -> Row:
        hist = [0] * 42
        hist[cost] = n
        return dict(PASS=n, BLOCK=0, INC=0, launch_hist=hist)

    cells: list[Row] = []
    rows: list[Row] = []
    for i, (layout, size) in enumerate(zip(stress.LAYOUTS, (10, 5000, 5000), strict=True)):
        row = dict(
            stage="primary",
            n=100,
            m=2,
            shape="half_m" if i == 2 else "uniform_m",
            source="fixture",
            layout=layout,
            reps=size,
            target=1 if i == 2 else None,
        )
        cells.append(row)
        rows.append(
            dict(
                **row,
                draw_sha256=stress.run.digest(row),
                methods={"v21": verdict(size, 19 if i == 2 else 21), "K10": verdict(size, 20)},
                joint={"v21": {"K10": [0] * 8 + [size]}},
            )
        )
    p = dict(
        cells=cells,
        allocation=stress.allocation(cells, 2),
        candidates=["v21"],
        methods=["v21", "K10"],
    )
    report = stress.analyze(rows, p)
    x, y, z = report["rows"]
    assert not x["paired"] and not y["paired"]
    assert set(y["metrics"]["v21"]["wrong_upper"]) == {"BLOCK", "PASS"}
    assert z["paired"]["v21"]["K10"]["ties"] == 5000
    assert x["metrics"]["v21"]["empirical_overrun"]
    assert not x["metrics"]["v21"]["supported_overrun"]
    assert y["metrics"]["v21"]["supported_overrun"]
    assert z["metrics"]["v21"]["budget_clear"]
    assert z["metrics"]["K10"]["lower"] == z["metrics"]["K10"]["upper"] == 20
    assert report["overview"]["v21"]["taskwise"]["empirical_overruns"] == 1
    with pytest.raises(ValueError, match="duplicate"):
        stress.analyze([rows[0], rows[0], rows[2]], p)


def test_registration_separates_seed_and_candidate(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def identity(doc: Row) -> Row:
        return doc

    monkeypatch.setattr(stress.run, "verify_registration", identity)
    for candidate in ("night_stop", "v21", "untrusted"):
        with pytest.raises(ValueError, match="night_best"):
            stress.registration(dict(candidates=[candidate]), 2000)
    for count in (-1, 0, 1, 101, 1999, 50001):
        with pytest.raises(ValueError, match="draws"):
            stress.registration(dict(candidates=["night_best"]), count)
    with pytest.raises(SystemExit):
        stress.main(
            [
                "--register",
                "--registration",
                "main.json",
                "--out",
                str(tmp_path / "lock.json"),
                "--seed",
                "ab" * 32,
            ]
        )
    assert not (tmp_path / "lock.json").exists()
    with pytest.raises(ValueError, match="seed"):
        stress.evaluate({}, "0" * 64, 1)


def test_multiple_candidates_are_explicitly_training_only(monkeypatch: pytest.MonkeyPatch) -> None:
    def identity(doc: Row) -> Row:
        return doc

    def fake_grid(main: Row, reps: int) -> list[Row]:
        return [
            dict(
                stage="primary",
                source="fixture",
                layout=layout,
                n=100,
                m=2,
                shape="half_m",
                target=1,
                reps=reps,
            )
            for layout in stress.LAYOUTS
        ]

    monkeypatch.setattr(stress.run, "verify_registration", identity)
    monkeypatch.setattr(stress, "grid", fake_grid)
    names = ("night_shrink", "night_stop", "v21")
    main = dict(candidates=list(names), methods=list(stress.engine.methods(names)))
    lock = stress.registration(main, 500, development=True)
    assert lock["protocol"]["mode"] == "training"
    assert lock["protocol"]["candidates"] == list(names)
    with pytest.raises(ValueError, match="5000 development"):
        stress.registration(main, 5001, development=True)
    release = dict(candidates=["night_best"], methods=list(stress.engine.methods(("night_best",))))
    final = stress.registration(release, 50000)
    assert final["protocol"]["mode"] == "post_lock"
    assert final["protocol"]["batch"] == 2000
    with pytest.raises(ValueError, match="night_best"):
        stress.registration(main, 2000)
    with pytest.raises(ValueError, match="unsupported"):
        stress.registration(dict(candidates=["other"]), 500, development=True)
    lock["protocol"]["cells"][0]["shape"] = "other"
    with pytest.raises(ValueError, match="mismatch"):
        stress.evaluate(lock, "12" * 32, 1)


def test_validator_keeps_orientation_and_interpolates_task_covariance() -> None:
    np = pytest.importorskip("numpy")
    # Both tasks have one success per empirical pair and move in lockstep.
    # A uniform arm orientation means the old marginal is 1/2. Pairing must
    # be preserved even when the two tasks draw their indices independently.
    data = np.array([[[1, 1], [0, 0]]], dtype=bool)
    for layout, expected in zip(stress.LAYOUTS, (0.5, 0.75, 1.0), strict=True):
        spec = dict(n=2, layout=layout, swap_pairs=0, thinning=[0, 1])
        rng = np.random.default_rng(413)
        a, b = stress.draw(spec, data, rng, 1000)
        assert (a != b).all()
        assert abs(a.mean() - 0.5) < 0.015
        assert abs((a[:, :, 0] == a[:, :, 1]).mean() - expected) < 0.015
    assert data.tolist() == [[[True, True], [False, False]]]


def test_checkpoint_resume_uses_only_missing_cells(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def identity(doc: Row) -> Row:
        return doc

    def grid(main: Row, reps: int) -> list[Row]:
        return [
            dict(
                stage="primary",
                source="panel",
                n=100,
                m=2,
                layout=layout,
                target=1,
                shape="half_m",
                reps=reps,
            )
            for layout in stress.LAYOUTS
        ]

    calls: list[str] = []

    def simulate(spec: Row, **kw: object) -> Row:
        assert kw["mode"] == "smoke"
        calls.append(spec["layout"])
        if len(calls) == 2:
            raise RuntimeError("interrupt")

        def summary(k: int) -> Row:
            hist = [0] * 42
            hist[k] = spec["reps"]
            return dict(BLOCK=0, INC=0, PASS=spec["reps"], launch_hist=hist)

        return dict(
            **spec,
            methods=dict(v21=summary(13), K10=summary(20)),
            joint={"v21": {"K10": [0] * 8 + [spec["reps"]]}},
            draw_sha256=stress.run.digest(spec),
        )

    monkeypatch.setattr(stress.run, "verify_registration", identity)
    monkeypatch.setattr(stress, "grid", grid)
    monkeypatch.setattr(stress, "simulate", simulate)
    main = dict(candidates=["v21"], methods=["v21", "K10"])
    lock = stress.registration(main, 12)
    with pytest.raises(RuntimeError, match="interrupt"):
        stress.evaluate(lock, "ab" * 32, 1, tmp_path)
    assert len(list(tmp_path.glob("cell-*.json"))) == 1
    with pytest.raises(ValueError, match="different"):
        stress.evaluate(lock, "cd" * 32, 1, tmp_path)
    resumed = stress.evaluate(lock, "ab" * 32, 1, tmp_path)
    assert calls == ["taskwise", "mixture50", "mixture50", "whole_round"]
    assert resumed == stress.evaluate(lock, "ab" * 32, 1)
    assert resumed == stress.evaluate(lock, "ab" * 32, 2, tmp_path)


def test_validator_selects_stable_columns_before_thinning() -> None:
    np = pytest.importorskip("numpy")
    data = np.zeros((2, 2, 100), dtype=bool)
    data[:, :, :80] = True
    law = stress.law(Design("fixture", 100, 3), "swap_plus_m", Fraction(4, 5), Fraction(0))
    spec = dict(n=100, layout="mixture50", **law)
    a, b = stress.draw(spec, data, np.random.default_rng(77), 200)
    assert a[:, :, :80].all() and not a[:, :, 80:].any()
    assert not b[:, :, :6].any() and not b[:, :, 86:].any()
    assert abs(a.mean() - b.mean() - 0.03) < 0.002
    assert abs((a != b).mean() - law["expected_disagreement"]) < 0.002
    data[:] = True
    with pytest.raises(ValueError, match="stable"):
        stress.draw(spec, data, np.random.default_rng(77), 10)
