"""The replication is a new paired study. It cannot certify a release."""

from __future__ import annotations

import pytest

from bench import combined_eval as study
from bench import combined_policy as rule
from bench import combined_summary as card
from bench import edge_predict, next_best, next_eval, next_replay
from bench.night_eval import digest
from bench.night_eval_stats import Row
from bench.tuned.archive import read


def test_single_dispatch_and_digest_closure() -> None:
    assert digest(rule.sources()) == next_replay.COMBINED_SOURCES
    assert digest(rule.decision()) == next_replay.COMBINED_SELECTION
    assert rule.choose(100, 2) is edge_predict
    for n, m in ((100, 3), (200, 2), (200, 3)):
        assert rule.choose(n, m) is next_best
    for n, m in ((100, 1), (50, 2), (100, True), (200, 4)):
        with pytest.raises(ValueError, match="unsupported"):
            rule.choose(n, m)


def test_mismatched_lock_and_worker_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(rule.DESIGNS, "100:2", "1" * 64)
    with pytest.raises(ValueError, match="unregistered"):
        rule.choose(100, 2)
    monkeypatch.setattr(study.run, "runtime", lambda: {"test": True})
    with pytest.raises(ValueError, match="worker"):
        study.guard(dict(runtime={}))
    monkeypatch.setattr(study, "register", lambda: dict(registration="abc"))
    with pytest.raises(ValueError, match="changed"):
        study.verify(dict(registration="xyz"))


def grid() -> list[Row]:
    """Reuse only the historical setting definitions in stdlib-only checkouts."""
    cells: list[Row] = card.unpack(card.HERE / "next_scored.json.gz")["protocol"]["cells"]
    for cell in cells:
        if cell["study"] == "stress":
            cell["reps"] = 12_000
        else:
            cell["reps"] = 20_000 if cell["layout"] == "independent" else 150_000
    return cells


def test_validator_regenerates_identical_cell_inventory() -> None:
    pytest.importorskip("numpy")
    assert grid() == next_eval.grid("post_lock", study.COUNTS, "all", next_eval.DESIGN_KEYS)


def test_replication_family_and_draws() -> None:
    cells = grid()
    assert len(cells) == 1084
    assert sum(s["reps"] for s in cells) == 35_792_000
    assert next_eval.allocation(cells, 2, 1)["family_sizes"] == dict(
        power=1151, cost=4336, error=2544
    )
    assert len(set(card.REQUIRED)) == 12


def fixtures() -> tuple[list[Row], Row]:
    rows = grid()
    for row in rows:
        row["paired"] = dict(combined=dict(K10=dict(lower=0.0)))
        row["metrics"] = dict(
            combined=dict(
                upper=20.0,
                maximum=41,
                wrong_upper={
                    key: 0.0 for key, side in (("PASS", 1), ("BLOCK", -1)) if row["target"] != side
                },
            )
        )
    return rows, {k: dict(lower=0.01) for k in card.REQUIRED}


def test_strict_endpoints_and_guards_keep_equal_cost() -> None:
    rows, groups = fixtures()
    good = card.checks(rows, groups)
    assert not any(
        good[k]
        for k in (
            "missed_endpoints",
            "guard_misses",
            "cap_misses",
            "cost_misses",
            "directional_misses",
        )
    )
    assert good["directional_checks"] == 648
    key = "challenge/endpoint/swap50"
    groups[key]["lower"] = 0.0
    rows[0]["paired"]["combined"]["K10"]["lower"] = -0.01
    rows[-1]["metrics"]["combined"].update(maximum=42, upper=20.00001)
    bad = card.checks(rows, groups)
    assert bad["guard_misses"] == [card.label(rows[0])]
    assert bad["cost_misses"] == bad["cap_misses"] == [card.label(rows[-1])]
    assert bad["missed_endpoints"] == [key]
    with pytest.raises(ValueError, match="incomplete"):
        card.checks(rows[:-1], groups)


def test_boundary_requires_both_directions_taskwise_only() -> None:
    rows, groups = fixtures()
    for row in rows:
        if row["layout"] == "whole_round" and row["target"] is None:
            row["metrics"]["combined"]["wrong_upper"].update(BLOCK=0.5, PASS=0.5)
    boundary = next(
        r for r in rows if r["n"] == 200 and r["layout"] == "taskwise" and r["target"] is None
    )
    bounds = boundary["metrics"]["combined"]["wrong_upper"]
    bounds.update(PASS=1 / 72, BLOCK=1 / 50)
    assert card.checks(rows, groups)["directional_misses"] == []
    bounds["PASS"] += 1e-9
    assert card.checks(rows, groups)["directional_misses"] == [(card.label(boundary), "PASS")]
    del bounds["BLOCK"]
    with pytest.raises(ValueError, match="directional"):
        card.checks(rows, groups)


def test_counts_replay_and_scope() -> None:
    doc = card.unpack(card.INPUT)
    computed = card.summary(doc)
    assert digest(computed) == digest(read(card.OUTPUT))
    assert computed["live_authorized"] is computed["eligible_for_ci"] is False
    p = doc["protocol"]
    assert p["cells"] == grid()
    assert p["sources"] == rule.sources()
    assert p["policies"] == rule.decision()
    assert doc["seed"] not in {
        card.unpack(card.HERE / f"{name}.json.gz")["seed"]
        for name in ("edge_dev", "edge_scored", "next_development", "next_scored", "night_scored")
    }
    assert len({r["draw_sha256"] for r in doc["rows"]}) == 1084
    sample = card.sample_indices(doc["rows"])
    assert len(set(sample)) == 20
    assert sum(doc["rows"][i]["reps"] for i in sample) == 824_000
    sampled = {card.label(doc["rows"][i]) for i in sample}
    assert computed["peak_cost_cell"] in sampled
    assert (
        min(computed["observed_losses"], key=lambda k: computed["observed_losses"][k]["lower"])
        in sampled
    )
    for row in doc["rows"]:
        next_eval.validate(row, p)
    doc["rows"][0]["joint"]["combined"]["K10"][0] += 1
    with pytest.raises(ValueError, match="unmodified"):
        card.summary(doc)
