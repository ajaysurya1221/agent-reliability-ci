"""Cross-check the composed rules on small independent laws and exact reports."""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import replace
from fractions import Fraction as F
from itertools import product
from math import prod
from pathlib import Path

import pytest

from bench.audit_exact.development import MARGIN, METHODS, PILOT, REPLICATES, ROUNDS, TASKS
from bench.audit_exact.replay import Design, Method, Round, Session, lower_change
from bench.audit_exact.terminal import LEVEL


@pytest.mark.parametrize("method", METHODS)
def test_heterogeneous_boundary_both_directions(method: Method) -> None:
    # Task 1 has P(-1)=3/5 and otherwise ties. Task 2 has P(-1)=2/5
    # and otherwise wins. Their mean change is exactly -1/5.
    d = Design(2, 4, F(1, 5), F(1, 3), method)
    masses: dict[str, F] = defaultdict(F)
    for sequence in product(range(4), repeat=4):
        panel = tuple(
            Round(i, (-1 if x % 2 == 0 else 0, -1 if x < 2 else 1))
            for i, x in enumerate(sequence, 1)
        )
        mass = prod(
            (F(3, 5) if x % 2 == 0 else F(2, 5)) * (F(2, 5) if x < 2 else F(3, 5)) for x in sequence
        )
        result = Session(d).finish(panel)
        assert not (result.last.pass_hit and result.last.block_hit)
        masses[result.last.label] += F(mass)
        # An overstatement on any prefix would be retained in the
        # running bound at the actual stopping round.
        if (
            method in ("c1", "c2", "released")
            and lower_change(d, panel[: result.last.round], denominator=10) > -d.margin
        ):
            assert result.last.label == "PASS"
    assert sum(masses.values()) == 1
    assert 0 <= masses["PASS"] <= LEVEL
    assert 0 <= masses["BLOCK"] <= LEVEL
    if method != "released":
        assert masses["PASS"] == masses["BLOCK"] == F(1296, 390625)


@pytest.mark.parametrize("method", ["released", "c1", "c2"])
def test_anytime_prefix_matches_full_history_without_future_rounds(method: Method) -> None:
    d = Design(5, 4, F(1, 10), F(1, 2), method)
    panel = tuple(Round(i, (1, -1, 0, 0, 0)) for i in range(1, 5))
    assert Session(d).finish(panel[:2]).looks == Session(d).finish(panel).looks[:2]
    with pytest.raises(ValueError):
        Session(d).finish(())


def test_hinge_can_differ_from_unadjusted_terminal_product() -> None:
    d = Design(80, 1, F(1, 20), F(1), "hinge")
    panel = (Round(1, (1,) * 9 + (0,) * 71),)
    hinge = Session(d).finish(panel).last
    base = Session(replace(d, method="terminal")).finish(panel).last
    assert hinge.pass_value == base.pass_value
    assert 32 < hinge.pass_value < 33
    assert hinge.label == "PASS"
    assert base.label == "INCONCLUSIVE"


def test_development_receipt_accounts_for_every_admission() -> None:
    path = Path(__file__).resolve().parents[3] / "bench/audit_exact/development.json"
    data = json.loads(path.read_text(encoding="utf8"))
    assert data["stage"] == "synthetic_development"
    assert not any(data[key] for key in ("qualified", "live_authorized", "eligible_for_ci"))
    assert data["campaigns_per_case"] == REPLICATES
    assert data["designs"] == {
        method: Design(TASKS, ROUNDS, MARGIN, PILOT, method).digest for method in METHODS
    }
    assert set(data["cases"]) == {"unchanged", "boundary", "regression", "sparse_boundary"}
    for case in data["cases"].values():
        assert set(case["methods"]) == set(METHODS)
        for method, record in case["methods"].items():
            assert sum(record[k] for k in ("PASS", "BLOCK", "INCONCLUSIVE", "ERROR")) == REPLICATES
            assert record["pairs"] % TASKS == 0
            rounds = record["pairs"] // TASKS
            assert REPLICATES <= rounds <= REPLICATES * ROUNDS
            assert record["launches"] == REPLICATES + 2 * rounds
            if method in ("terminal", "hinge", "simplex"):
                assert rounds == REPLICATES * ROUNDS
