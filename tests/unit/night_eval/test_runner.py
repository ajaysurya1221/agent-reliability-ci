"""Seed separation, fail-closed registration and deterministic interruption recovery."""

from __future__ import annotations

from pathlib import Path

import pytest

from bench import night_eval as run
from bench import night_eval_cells as engine
from bench import night_eval_stats as stats
from bench.tuned.archive import read

SEED = "fa" * 32


def fixture_plan() -> run.Row:
    specs = [
        dict(
            stage="synthetic",
            layout="independent",
            shape=f"loss{i}",
            n=100,
            m=2,
            source="noise35",
            target=1,
            reps=1000,
            full_agentstats=False,
        )
        for i in (0, 1)
    ]
    protocol = dict(
        candidates=["v21"],
        methods=["v21", "v7", "v7_20", "K10"],
        cells=specs,
        batch=1000,
        allocation=stats.allocation(specs, 4, 1),
    )
    return dict(protocol=protocol, registration=run.digest(protocol))


def fake_cell(spec: run.Row) -> run.Row:
    def record(launches: int) -> run.Row:
        hist = [0] * 42
        hist[launches] = spec["reps"]
        return dict(PASS=spec["reps"], BLOCK=0, INC=0, launch_hist=hist)

    return dict(
        **spec,
        draw_sha256=run.digest(spec),
        methods={k: record(20 if k == "K10" else 5) for k in ("v21", "v7", "v7_20", "K10")},
        joint={"v21": {k: [0] * 8 + [spec["reps"]] for k in ("v7", "v7_20", "K10")}},
        scalar_checks={"K10": 1},
    )


def test_refuse_arbitrary_modules_and_tampered_registration(tmp_path: Path) -> None:
    assert engine.methods(("v21",)) == engine.REFERENCES
    assert engine.methods(("night_stop", "night_best"))[-2:] == ("night_stop", "night_best")
    for names in ((), ("v21", "v21"), ("other",), ("../v21",)):
        with pytest.raises(ValueError):
            engine.methods(names)
    doc = fixture_plan()
    doc["protocol"]["cells"][0]["reps"] += 1
    with pytest.raises(ValueError, match="digest"):
        run.verify_registration(doc)
    for bad in ("1", "00" * 32, "FF" * 32, "x" * 64):
        with pytest.raises(ValueError):
            run.checkpoint(tmp_path / "bad", "ba" * 32, bad)
    assert not (tmp_path / "bad").exists()
    with pytest.raises(SystemExit):
        run.main(["--register", "--out", str(tmp_path / "pin.json"), "--seed", SEED])
    assert not (tmp_path / "pin.json").exists()


def test_checkpoint_separates_seed_and_registration_and_protects_old_data(tmp_path: Path) -> None:
    doc = fixture_plan()
    reg = doc["registration"]
    checkpoint = tmp_path / "records"
    run_id = run.checkpoint(checkpoint, reg, SEED)
    row = fake_cell(doc["protocol"]["cells"][0])
    run.save(checkpoint, 0, run_id, row)
    assert run.restore(checkpoint, run_id, doc["protocol"]) == {0: row}
    with pytest.raises(FileExistsError):
        run.save(checkpoint, 0, run_id, row)
    for other, seed in ((reg, "ca" * 32), ("cb" * 32, SEED)):
        with pytest.raises(ValueError, match="different"):
            run.checkpoint(checkpoint, other, seed)
    path = checkpoint / "cell-0000.json"
    payload = read(path)
    payload["row"]["draw_sha256"] = "a" * 64
    path.write_bytes(run.dump(payload))
    with pytest.raises(ValueError, match="modified"):
        run.restore(checkpoint, run_id, doc["protocol"])


def test_crash_and_resume_reproduce_uninterrupted_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    doc = fixture_plan()
    calls: list[str] = []

    def simulate(spec: run.Row, **kwargs: object) -> run.Row:
        assert kwargs["seed"] == SEED
        calls.append(spec["shape"])
        if len(calls) == 2:
            raise RuntimeError("simulated interruption")
        return fake_cell(spec)

    def verified(pin: run.Row) -> run.Row:
        return pin["protocol"]

    def guard(protocol: run.Row) -> None:
        assert protocol == doc["protocol"]

    monkeypatch.setattr(run, "verify_registration", verified)
    monkeypatch.setattr(run, "guard", guard)
    monkeypatch.setattr(engine, "simulate", simulate)
    folder = tmp_path / "check"
    with pytest.raises(RuntimeError, match="interruption"):
        run.evaluate(doc, SEED, folder, 1)
    assert len(list(folder.glob("cell-*.json"))) == 1
    resumed = run.evaluate(doc, SEED, folder, 1)
    assert calls == ["loss0", "loss1", "loss1"]
    fresh = run.evaluate(doc, SEED, tmp_path / "fresh", 1)
    assert resumed == fresh
    assert resumed["eligible_for_ci"] is False
    assert resumed["draws"] == 2000 and resumed["scalar_checks"] == {"K10": 2}
    assert len(resumed["breakdown"]["synthetic"]["paired"]["v21"]) == 3


def test_complete_grid_counts_without_numpy(monkeypatch: pytest.MonkeyPatch) -> None:
    class Size:
        tasks: list[int]

        def __init__(self, n: int) -> None:
            self.tasks = list(range(n))

    monkeypatch.setattr(
        engine.v21_compare,
        "sources",
        lambda: {
            "oa-tool": Size(500),
            "an-tool": Size(500),
            "clinc": Size(200),
            "a": Size(200),
            "b": Size(200),
            "c": Size(100),
            "d": Size(100),
        },
    )
    plan = engine.cells(50000, 30000)
    assert len(plan) == 508
    assert sum(row["full_agentstats"] for row in plan) == 20
    assert sum(row["target"] is None for row in plan) == 44
    assert sum(row["reps"] for row in plan) == 18_120_000
    assert sum(row["full_agentstats"] for row in engine.cells(20, 10)) == 2
    alpha = stats.allocation(plan, 7, 1)
    assert alpha["family_sizes"]["error"] == 552 * 7
    assert alpha["family_sizes"]["cost"] == 508 * 7
    # Count the decisions independently of the allocator. Each cell and
    # group contributes one directed comparison per candidate and rival.
    power = [r for r in plan if r["target"] is not None]
    assert len(power) == 464
    groups = {k for r in power for k in stats.group_keys(r)}
    assert len(groups) == 153
    assert alpha["family_sizes"]["power"] == (464 + 153) * 6
    multi = stats.allocation(plan, 9, 2)
    assert multi["family_sizes"]["power"] == (464 + 153) * 2 * 8
    for category, count in multi["family_sizes"].items():
        assert count * multi["per_test"][category] == pytest.approx(stats.ALPHA[category])
    by_stage: dict[str, set[str]] = {}
    for row in plan:
        by_stage.setdefault(row["stage"], set()).update(stats.group_keys(row))
    for name, keys in by_stage.items():
        assert all(keys.isdisjoint(other) for stage, other in by_stage.items() if name != stage)
    assert "heterogeneous/boundary/layout/independent" in by_stage["heterogeneous"]
    assert "synthetic/boundary/layout/independent" in by_stage["synthetic"]
    assert "primary/layout/whole_round_bootstrap" in by_stage["primary"]
    assert "synthetic" in groups and "synthetic/boundary" not in groups


def test_unplanned_cells_and_duplicate_draws_cannot_pass() -> None:
    p = fixture_plan()["protocol"]
    rows = [fake_cell(spec) for spec in p["cells"]]
    with pytest.raises(ValueError, match="incomplete"):
        stats.analyze(rows[:1], p)
    with pytest.raises(ValueError, match="unexpected"):
        stats.analyze(rows[::-1], p)
    rows[1]["draw_sha256"] = rows[0]["draw_sha256"]
    with pytest.raises(ValueError, match="duplicate"):
        stats.analyze(rows, p)
