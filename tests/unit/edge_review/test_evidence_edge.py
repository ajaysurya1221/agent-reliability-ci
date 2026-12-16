"""The 100/2 diagnostic is a third independent simulation stream on familiar panels."""

from __future__ import annotations

from typing import Any

import pytest

from bench import edge_eval as engine
from bench.next_summary import unpack
from bench.night_eval import digest
from bench.night_select import validate
from bench.tuned.archive import read


def panel_rows() -> list[dict[str, Any]]:
    return [
        dict(
            layout="whole_round_bootstrap" if i < 40 else "independent",
            stage=("primary", "transfer", "challenge")[i % 3],
            reps=20000,
            metrics=dict(K10=dict(correct=16000), policy=dict(correct=18000, mean=18, maximum=41)),
        )
        for i in range(299)
    ]


def test_all_conditions_and_each_panel_contribute() -> None:
    rows = panel_rows()
    first = engine.rank(rows, "policy")
    rows[0]["metrics"]["policy"]["correct"] = 15200
    second = engine.rank(rows, "policy")
    assert first["rank"] < second["rank"]
    assert second["worst"] == pytest.approx(-0.04)
    assert second["bottom_six"] == pytest.approx((0.5 - 0.04) / 6)
    rows[-1]["metrics"]["policy"]["mean"] = 19.61
    assert engine.rank(rows, "policy")["rank"][0]
    rows[-1]["metrics"]["policy"]["maximum"] = 42
    with pytest.raises(ValueError, match="screening"):
        engine.rank(rows, "policy")
    with pytest.raises(ValueError, match="screening"):
        engine.rank(rows[:-1], "policy")


def test_equal_group_counts_are_not_negative() -> None:
    rows = panel_rows()
    for r in rows:
        r["metrics"]["policy"]["correct"] = 16000
    rows[0]["metrics"]["policy"]["correct"] = 16001
    rows[3]["metrics"]["policy"]["correct"] = 16018
    rows[3]["metrics"]["K10"]["correct"] = 16019
    result = engine.rank(rows, "policy")
    assert result["grouped"]["primary"] == 0
    assert not result["rank"][0]


def test_archived_100_2_selection_and_scope() -> None:
    dev, scored = (unpack(engine.HERE / f"edge_{key}.json.gz") for key in ("dev", "scored"))
    validate(dev)
    validate(scored)
    c = read(engine.HERE / "edge_results.json")
    assert c["eligible_for_ci"] is False
    assert c["report"] == scored["report_sha256"]
    assert c["registration"] == scored["registration"]
    choice = c["selection"]
    assert choice == scored["protocol"]["choice"]
    assert choice["report"] == dev["report_sha256"]
    assert choice["seed"] == dev["seed"] != scored["seed"]
    assert dev["protocol"]["policies"] == scored["protocol"]["policies"]
    assert dev["protocol"]["sources"] == scored["protocol"]["sources"]
    ranked = sorted(
        (engine.rank(dev["rows"], name) for name in engine.CONTEST), key=lambda r: r["rank"]
    )
    assert digest(ranked) == digest(choice["ranking"])
    assert ranked[0]["name"] == choice["pick"]
    assert all((r["n"], r["m"]) == (100, 2) for r in scored["rows"])
    assert len(scored["rows"]) == 299 and scored["draws"] == 24_950_000
    assert len(dev["rows"]) == 299 and dev["draws"] == 3_390_000
    for method, item in c["panel_guards"].items():
        assert item["passed"] + len(item["misses"]) == 40
        assert len(item["misses"]) == c["overview"]["panel_noninferiority_misses"][method]
    checks = read(engine.HERE / "edge_oracle.json")
    assert set(checks) == set(engine.NEW)
    for name, value in checks.items():
        assert value["policy"] == choice["policies"][name]
        assert value["paths"] == 512 and value["partial"] > 0
