"""Exercise the real Bellman engine and the paired-study scoring without live data."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from arci.schema import Verdict
from bench import bellman_compare as bc
from bench.tuned.archive import digest, write
from bench.tuned.competitor import COMPARATOR
from bench.tuned.confirm_arrays import HORIZON, VERSION, seed
from bench.tuned.worlds import Scenario, primary


def test_table_lock_requires_every_registered_digest(tmp_path: Path) -> None:
    tables, lock = bc.check_lock("dev2", None)
    assert set(tables) == {"100:2", "100:3", "200:2", "200:3"}
    assert lock is None
    good = tmp_path / "lock.json"
    write(good, tables)
    assert bc.check_lock("confirm", good) == (tables, digest(good))
    for stage, path in (("dev2", good), ("confirm", None)):
        with pytest.raises(ValueError, match="requires"):
            bc.check_lock(stage, path)
    bad = tmp_path / "bad.json"
    write(bad, tables | {"100:2": "0" * 64})
    with pytest.raises(ValueError, match="does not match"):
        bc.check_lock("confirm", bad)


def test_decisions_use_literal_complete_rounds(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def stub(s: Scenario) -> dict[str, Any]:
        path = tmp_path / (s.name + ".npz")
        path.write_bytes(b"fixture")
        return dict(file_sha256=digest(path), seed_sha256=seed("dev2", s), reps=5, verified_full=3)

    write(
        tmp_path / "manifest.json",
        dict(
            version=VERSION,
            stage="dev2",
            comparator=COMPARATOR,
            horizon=HORIZON,
            scenarios={s.name: stub(s) for s in primary()},
        ),
    )

    def arrays(b: bc.Batch) -> tuple[Any, ...]:
        zero = [0] * 20
        all_tasks = [b.scenario.tasks] * 20
        # Complete ties, all losses, all gains, boundary-like two losses,
        # and ties with a baseline shift. Only the final PASS is vetoed.
        return (
            [zero, all_tasks, zero, [2] * 20, zero],
            [zero, zero, all_tasks, zero, zero],
            [all_tasks, all_tasks, zero, all_tasks, [0, 0, *all_tasks[:18]]],
            [1, -1, 0, 1, 1],
        )

    monkeypatch.setattr(bc, "_arrays", arrays)
    result = bc.compare(tmp_path, "dev2", 1, None)
    assert result["paired_draws"] == 60
    cell = result["scenarios"][primary()[0].name]
    local, external = cell["bellman"], cell["agentstats"]
    assert local["verdicts"] == {"PASS": 2, "BLOCK": 1, "INCONCLUSIVE": 2, "ERROR": 0}
    assert external["verdicts"] == {"PASS": 3, "BLOCK": 1, "INCONCLUSIVE": 1, "ERROR": 0}
    assert local["raw_crossings"] == {"PASS": 3, "BLOCK": 1}
    assert local["stop_reasons"] == {"crossing": 3, "monitor": 1, "futility": 1}
    assert local["launches"][3] == 2
    assert local["launches"][33] == 2
    assert external["launches"] == {20: 5}
    assert (local["paired_wins"], local["paired_losses"]) == (1, 2)
    assert (external["paired_wins"], external["paired_losses"]) == (2, 1)
    (tmp_path / (primary()[0].name + ".npz")).write_bytes(b"tampered")
    with pytest.raises(ValueError, match="checksum"):
        bc.compare(tmp_path, "dev2", 1, None)


def test_combining_batches_and_nearest_rank_p95() -> None:
    s = primary()[0]
    total = bc.Counts()
    for cost, count in ((4, 19), (20, 1)):
        batch = bc.Counts()
        for _ in range(count):
            batch.add(s, Verdict.PASS, cost, "crossing", Verdict.INCONCLUSIVE)
        total.merge(batch)
    out = bc.summarize({row.name: total for row in primary()}, "dev2")["scenarios"][s.name][
        "bellman"
    ]
    assert out["mean_launches"] == 10.6
    assert out["p95_launches"] == 9 and out["max_launches"] == 41
    assert total.local.wins == total.external.losses == 20
    assert total.stops == {"crossing": 20}
    with pytest.raises(ValueError, match="stopping round"):
        total.add(s, Verdict.PASS, 21, "crossing", Verdict.PASS)


def _counts(s: Scenario) -> bc.Counts:
    """Deterministic artificial totals. The boundary may consume all 41 launches."""
    result = bc.Counts()
    n = s.replicates
    result.external.launches[20] = n
    if s.loss == s.margin:
        result.local.launches[41] = n
        for tally in (result.local, result.external):
            tally.outcomes.update(PASS=1500, BLOCK=1500, INCONCLUSIVE=n - 3000)
        result.stops.update(crossing=3000, cap=n - 3000)
    else:
        result.local.launches[19] = n
        target = "PASS" if not s.loss else "BLOCK"
        result.local.outcomes.update({target: 11000, "INCONCLUSIVE": n - 11000})
        result.external.outcomes.update({target: 10000, "INCONCLUSIVE": n - 10000})
        result.local.wins, result.local.losses = 2000, 1000
        result.external.wins, result.external.losses = 1000, 2000
        result.stops.update(crossing=11000, futility=n - 11000)
    return result


def test_gate_scopes_the_cost_to_power_and_calibration_to_boundary() -> None:
    rows = {s.name: _counts(s) for s in primary()}
    assert bc.summarize(rows, "dev2")["primary"]["status"] == "descriptive"
    decision = bc.summarize(rows, "confirm")
    outcome = decision["primary"]
    assert outcome["status"] == "met"
    assert outcome["gain"] == dict(PASS=0.05, BLOCK=0.05)
    assert outcome["lower95"]["PASS"] == pytest.approx(0.040396772, abs=1e-6)
    assert decision["calibration"]["bellman"]["status"] == "met"
    s, boundary = primary()[:2]
    key = rows[s.name]
    key.local.launches.clear()
    key.local.launches[21] = s.replicates
    over = bc.summarize(rows, "confirm")["primary"]
    assert over["status"] == "missed" and not over["mean_launch_limit_met"]
    rows[s.name] = _counts(s)
    rows[boundary.name].local.outcomes.update(PASS=1000, INCONCLUSIVE=-1000)
    bad = bc.summarize(rows, "confirm")
    assert bad["primary"]["status"] == "missed"
    assert bad["calibration"]["bellman"]["status"] == "review"
    assert bad["calibration"]["agentstats"]["status"] == "met"


def test_refuses_missing_draws_and_blocks_single_cell_regressions() -> None:
    rows = {s.name: _counts(s) for s in primary()}
    first = primary()[0]
    cell = rows[first.name]
    cell.local.losses = 2700
    cell.local.outcomes.update(PASS=-1700, INCONCLUSIVE=1700)
    decision = bc.summarize(rows, "confirm")["primary"]
    assert decision["gain"]["PASS"] > 0.02
    assert not decision["worst_cell_guard_met"] and decision["status"] == "missed"
    cell.local.outcomes["PASS"] -= 1
    with pytest.raises(ValueError, match="replicates"):
        bc.summarize(rows, "confirm")
    del rows[first.name]
    with pytest.raises(ValueError, match="incomplete"):
        bc.summarize(rows, "confirm")
