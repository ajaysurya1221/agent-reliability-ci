"""Guard registration, count generation, first-stop replay and chronology."""

from fractions import Fraction
from hashlib import sha256
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path

import pytest

from arci.schema import Verdict
from bench import sparse_guard as guard
from bench.tuned.archive import read, write
from bench.tuned.worlds import Round, Sample, Scenario
from bench.tuned_history import History

LOCK = guard.BENCH / "sparse_lock.json"


def test_grid_has_exact_boundary_loss_and_distinct_streams() -> None:
    assert guard.REPS == 20_000
    assert len(set(d.seed for d in guard.GRID)) == len(guard.GRID) == 8
    for design in guard.GRID:
        assert design.seed == sha256(f"arci-sparse-guard-1|{design.name}".encode()).hexdigest()
        loss, gain, both, neither = design.masses
        assert loss + gain + both + neither == 200
        assert loss + both == 160
        assert gain == design.disagreement
        assert loss - gain == 2 * design.points
    assert 0.022 < guard.upper(400, 20_000) < 0.025
    assert guard.upper(500, 20_000) > 0.025


def test_reject_drift_in_lock_and_workers(tmp_path: Path) -> None:
    lock = guard.check_lock(LOCK)
    corrupt = tmp_path / "changed.json"
    write(corrupt, lock | {"100:2": "0" * 64})
    with pytest.raises(ValueError, match="policy"):
        guard.check_lock(corrupt)
    tasks = [f"t{i}" for i in range(100)]
    with pytest.raises(ValueError, match="worker policy"):
        guard.registered(tasks, 2, lock["100:3"])
    rule = guard.registered(tasks, 2, lock["100:2"])
    with pytest.raises(ValueError, match="incomplete"):
        guard.replay(rule, [(0, 0, 80)])
    win = guard.replay(rule, [(0, 100, 0), (100, 0, 100)])
    assert win.verdict == Verdict.PASS and win.round == 1
    loss = guard.replay(rule, [(100, 0, 100), (0, 100, 0)])
    assert loss.verdict == Verdict.BLOCK and loss.round == 1


@pytest.mark.skipif(find_spec("numpy") is None, reason="isolated validator only")
def test_synthetic_counts_match_registered_joint_law(monkeypatch: pytest.MonkeyPatch) -> None:
    np = import_module("numpy")
    monkeypatch.setattr(guard, "REPS", 30)
    design = guard.Boundary(200, 3, 6)
    result = guard.boundary((design, read(LOCK)["200:3"]))
    rng = np.random.Generator(np.random.PCG64(int(design.seed, 16)))
    data = rng.multinomial(200, [0.06, 0.03, 0.74, 0.17], size=(30, 20))
    assert result["draw_sha256"] == sha256(data.astype(np.uint8).tobytes()).hexdigest()
    assert sum(result["verdicts"].values()) == 30
    assert 3 <= result["mean_launches"] <= result["max_launches"] <= 41


def test_chronology_keeps_arm_and_round_order(monkeypatch: pytest.MonkeyPatch) -> None:
    source = History(
        [str(i) for i in range(200)],
        [Round("0" * 200, "1" * 200)] + [Round("1" * 200, "0" * 200)] * 31,
    )

    class RecordedGate:
        def evaluate(
            self, scenario: Scenario, sample: Sample, *, full: bool
        ) -> dict[str, tuple[str, int]]:
            assert full and scenario.cap == 10
            assert scenario.margin in (Fraction(1, 50), Fraction(3, 100))
            assert sample.rounds == tuple(source.subset(scenario.tasks).rounds[:20])
            assert sample.committed == ()
            return {"fresh": ("BLOCK", 10)}

    def history(_blobs: dict[str, bytes], _cell: str) -> History:
        return source

    monkeypatch.setattr(guard, "load", dict)
    monkeypatch.setattr(guard, "history", history)
    monkeypatch.setattr(guard, "Gate", RecordedGate)
    result = guard.chronological(read(LOCK))
    assert len(result["scenarios"]) == 8
    assert result["sparse_mean_launches"] == 3
    for row in result["scenarios"].values():
        assert row["sparse"] == "PASS" and row["sparse_launches"] == 3
        assert row["agentstats"] == "BLOCK" and row["agentstats_launches"] == 20


def test_reject_changed_primary_inputs_and_outputs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(ValueError, match="positive"):
        guard.run(LOCK, tmp_path, 0)
    active = tmp_path / "manifest.json"
    write(active, {"scenarios": {}})
    with pytest.raises(ValueError, match="draw manifest"):
        guard.original_primary(tmp_path, 1)
    active.write_bytes((guard.BENCH / "bellman_manifest.json").read_bytes())
    expected = read(guard.BENCH / "bellman_results.json")

    def replay_primary(*args: object) -> dict[str, object]:
        assert args == (tmp_path, "confirm", 1, guard.BENCH / "bellman_lock.json")
        return expected

    monkeypatch.setattr(guard, "compare", replay_primary)
    assert guard.original_primary(tmp_path, 1)["paired_draws"] == 560_000
    expected["scenarios"] = {}
    with pytest.raises(ValueError, match="no longer reproduced"):
        guard.original_primary(tmp_path, 1)
