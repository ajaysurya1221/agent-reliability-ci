"""The study packs are evidence about registered simulations only."""

from __future__ import annotations

from importlib.util import find_spec

import pytest

from bench import slack_eval as study
from bench import slack_replay as replay
from bench import slack_summary as review
from bench.tuned.archive import read


def test_pinned_comparison_and_exact_audit() -> None:
    full = study.unpack(review.SCORED)
    dev = study.unpack(review.DEV)
    assert (dev["report_sha256"], full["report_sha256"]) == review.EXPECTED
    for r in (dev, full):
        assert r["report_sha256"] == study.digest(
            {k: v for k, v in r.items() if k != "report_sha256"}
        )
        assert r["eligible_for_ci"] is False
    assert dev["seed"] != full["seed"]
    assert full["protocol"]["sources"] == dev["protocol"]["sources"]
    assert full["protocol"]["choice"]["report"] == dev["report_sha256"]
    assert study.digest(replay.extract(full)) == replay.PIN
    assert read(replay.LOCK) == replay.extract(full)
    review.population(full)
    exact = read(review.HERE / "slack_oracle.json")
    assert exact["registration"] == dev["registration"]
    assert exact["runs"] == 2048 and len(exact["rows"]) == 16
    assert exact["counts"]["partial_rounds"] > 0 and exact["counts"]["held_crossings"] > 0
    for row in exact["rows"]:
        assert row["digest"] == dev["protocol"]["policies"][row["method"]][f"{row['n']}:{row['m']}"]


def test_bounds_and_boundary_membership() -> None:
    full = study.unpack(review.SCORED)
    summary = read(review.OUTPUT)
    assert summary["eligible_for_ci"] is False and summary["live_authorized"] is False
    assert summary["scored"] == full["report_sha256"]
    groups = summary["groups"]
    assert groups["stress/all"]["cells"] == 432 and groups["stress/closest"]["cells"] == 288
    assert groups["stress/all"]["draws"] == 25_920_000
    assert summary["checks"] == review.checks(full["rows"], groups)
    assert sum(v["cells"] for v in summary["boundary_maximum_observed_rates"].values()) == 188
    assert summary["checks"]["directional_checks"] == 648
    assert summary["historical"]["cells"] == 144
    assert summary["independent"]["cells"] == 320
    assert summary["stress"]["cells"] == 432
    with pytest.raises(ValueError, match="incomplete"):
        review.checks(full["rows"][:-1], groups)
    with pytest.raises(ValueError, match="missing or duplicate"):
        review.population(full | dict(rows=[*full["rows"][:-1], full["rows"][0]]))


@pytest.mark.skipif(find_spec("agentstats") is None, reason="pinned validator only")
def test_reconstruct_both_phases() -> None:
    result = review.summary(study.unpack(review.DEV), study.unpack(review.SCORED))
    assert study.digest(result) == study.digest(read(review.OUTPUT))
