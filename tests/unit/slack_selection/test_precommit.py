"""The same candidate must serve all settings of a design, even hard ones."""

from __future__ import annotations

from copy import deepcopy

import pytest

from bench.night_eval_stats import Row
from bench.slack_select import DESIGN_KEYS, REQUIRED, evaluate, priority, select


def screen() -> Row:
    rows: list[Row] = []
    for ix, d in enumerate(DESIGN_KEYS):
        n, m = map(int, d.split(":"))
        for j in range(271):
            stress = j < 108
            hist = 108 <= j < 144
            stage, _, shape = REQUIRED[(j - 108) % 12].split("/")
            rows.append(
                dict(
                    n=n,
                    m=m,
                    target=None if j >= 144 else 1,
                    study="stress" if stress or j >= 235 else "core",
                    layout="whole_round_bootstrap" if hist else "taskwise",
                    shape=shape,
                    stage=stage,
                    metrics=dict(
                        K10=dict(accuracy=0.6, mean=20),
                        a=dict(accuracy=0.63 if ix < 2 else 0.61, mean=19),
                        b=dict(accuracy=0.63 if ix >= 2 else 0.61, mean=19),
                    ),
                )
            )
    return dict(
        protocol=dict(mode="development", candidates=["a", "b"]),
        rows=rows,
        seed="seed",
        registration="registration",
        report_sha256="report",
    )


def test_development_choices() -> None:
    dev = screen()
    choice = select(dev)
    assert choice["maps"] == 16 and choice["eligible_for_ci"] is False
    assert list(choice["selected"].values()) == ["a", "a", "b", "b"]
    assert choice["stress"] == pytest.approx(0.03)
    dev["rows"].reverse()
    dev["protocol"]["candidates"].reverse()
    assert choice == select(dev)


def test_boundary_cost_can_change_the_selection() -> None:
    dev = screen()
    high = dev["rows"][270]
    assert high["target"] is None
    high["metrics"]["a"]["accuracy"] = None
    high["metrics"]["a"]["mean"] = 19.9
    picked = select(dev)
    assert picked["selected"][DESIGN_KEYS[0]] == "b"
    assert picked["peak"] == 19


def test_incomplete_or_scored_input_fails() -> None:
    dev = screen()
    bad = deepcopy(dev)
    bad["protocol"]["mode"] = "scored"
    with pytest.raises(ValueError, match="development"):
        select(bad)
    dev["rows"].pop()
    with pytest.raises(ValueError, match="development"):
        select(dev)
    with pytest.raises(ValueError, match="incomplete"):
        evaluate(dev["rows"][1:], dict.fromkeys(DESIGN_KEYS, "a"))


def test_priority_order() -> None:
    x = dict(peak=19.5, stress=0.02, weakest_endpoint=0.002, utility=0.01)
    for alternative in (
        dict(peak=20.0, stress=0.04),
        dict(stress=0.005, weakest_endpoint=0.01),
        dict(weakest_endpoint=0.001),
    ):
        assert priority(x) > priority(x | alternative | dict(utility=1.0))
    assert priority(x | dict(utility=0.02)) > priority(x)
