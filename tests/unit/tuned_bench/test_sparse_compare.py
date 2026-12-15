"""Lock the individual budget checks and paired macro calculation."""

from math import log, sqrt
from typing import Any

import pytest

from bench.sparse_arrays import CONDITIONS, DESIGNS, reps
from bench.sparse_compare import METHODS, TARGETS, summarize


def data() -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    for d in DESIGNS:
        for c in CONDITIONS:
            n = reps("confirm", c)
            row: dict[str, Any] = {}
            target = TARGETS.get(c, "PASS")
            for method in METHODS:
                wins = 2000 if method == "sparse" else 0
                row[method] = dict(
                    n=n,
                    verdicts={target: wins, "INCONCLUSIVE": n - wins},
                    paired_wins=wins,
                    paired_losses=0,
                    mean_launches=18.0,
                    max_launches=41,
                    mean_limit_met=True,
                )
            rows[f"{d.name}-{c}"] = row
    return rows


def test_macro_counts_and_separate_diagnostics() -> None:
    rows = data()
    rows["oa-tool-n100-m2-boundary"]["sparse"].update(mean_limit_met=False, mean_launches=39)
    out = summarize(rows, "confirm")
    assert out["status"] == "met" and out["max_mean_launches_all_conditions"] == 39
    for endpoint in ("PASS", "BLOCK"):
        r = out["endpoints"][endpoint]
        assert r["gain"] == 0.1 and r["paired_wins"] == 16000
        assert r["lower95"] == pytest.approx(0.1 - sqrt(2 * log(40) / 160000))
        assert r["ahead"] == 8 and not r["tied"] and not r["behind"]


@pytest.mark.parametrize(
    "bad", [{"mean_limit_met": False, "mean_launches": 20.001}, {"max_launches": 43}]
)
def test_one_power_overrun_rejects_macro(bad: dict[str, Any]) -> None:
    rows = data()
    rows["oa-tool-n100-m2-loss_2m"]["sparse"].update(bad)
    out = summarize(rows, "confirm")
    assert out["status"] == "missed"
    assert out["endpoints"]["PASS"]["power_budget_met"]
    assert not out["endpoints"]["BLOCK"]["power_budget_met"]


def test_missing_grid_and_paired_inconsistency_fail_closed() -> None:
    rows = data()
    rows["oa-tool-n100-m2-unchanged"]["sparse"]["paired_losses"] = 1
    with pytest.raises(ValueError, match="paired counts"):
        summarize(rows, "confirm")
    del rows["an-tool-n200-m3-incident"]
    with pytest.raises(ValueError, match="incomplete grid"):
        summarize(rows, "confirm")
