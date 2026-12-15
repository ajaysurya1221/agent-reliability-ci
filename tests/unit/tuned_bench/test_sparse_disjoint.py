"""Verify disjoint IDs and label windows, seed separation and summary guardrails."""

from pathlib import Path

import pytest

from bench import sparse_disjoint as check
from bench.sparse_arrays import DESIGNS, seed
from bench.tuned.archive import read
from bench.tuned.worlds import Round
from bench.tuned_history import History


def test_rank_selection_preserves_arms_and_rounds() -> None:
    source = History(
        [str(i + 1) for i in range(500)],
        [
            Round("1" * 200 + "0" * 100 + "1" * 200, "0" * 200 + "1" * 100 + "0" * 200),
            Round("1" * 500, "1" * 500),
        ],
    )
    selected = check.subset(source, 200)
    assert selected.tasks == [str(i) for i in range(201, 401)]
    assert selected.rounds[0] == Round("0" * 100 + "1" * 100, "1" * 100 + "0" * 100)
    assert selected.rounds[1] == Round("1" * 200, "1" * 200)
    assert check.subset(source, 100) == selected.subset(100)
    with pytest.raises(ValueError):
        check.subset(source.subset(399), 200)


def test_streams_are_disjoint() -> None:
    seeds = {check.seed(d) for d in DESIGNS}
    assert len(seeds) == 8
    assert seeds.isdisjoint(seed(stage, d) for stage in ("dev", "confirm") for d in DESIGNS)
    with pytest.raises(ValueError, match="incomplete"):
        check.summarize({})
    with pytest.raises(ValueError, match="workers"):
        check.run(0)


def test_disjoint_report_is_internally_consistent() -> None:
    result = read(Path("bench/sparse_disjoint_results.json"))
    rows = result["scenarios"]
    assert result["paired_draws"] == 32000
    assert check.summarize(rows) == result["endpoints"]
    for d in DESIGNS:
        for c, target in check.TARGETS.items():
            row = rows[f"{d.name}-{c}"]
            local = row["sparse"]
            assert row["task_ranks"] == [201, 200 + d.tasks]
            assert row["seed_sha256"] == check.seed(d)
            assert row["policy"] == "sparse/1:" + result["policy_tables"][f"{d.tasks}:{d.points}"]
            assert local["n"] == 2000
            assert local["paired_wins"] + local["paired_losses"] + row["paired_ties"] == 2000
            delta = local["verdicts"][target] - row["agentstats"]["verdicts"][target]
            assert row["gain"] == delta / 2000
            assert row["mean_limit_met"] == (local["mean_launches"] <= 20)
            assert local["max_launches"] <= 41
