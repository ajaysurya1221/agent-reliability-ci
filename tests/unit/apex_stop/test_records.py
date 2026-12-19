"""Checks of the shortlist record and of the exact oracle and its receipt."""

from __future__ import annotations

import json
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from random import Random

import pytest

from arci import bellman
from bench import apex_oracle, apex_shortlist, apex_stop
from bench.apex_stop_state import PREVIOUS, parse
from bench.slack_stop_model import LOOKS

DESIGNS = ((100, 2), (100, 3), (200, 2), (200, 3))
ROOT = Path(apex_stop.__file__).resolve().parents[1]
SHORTLIST = ROOT / "bench/apex_shortlist.json"
RECEIPT = ROOT / "bench/apex_oracle.json"


def test_shortlist_rule_reproduces_the_registered_lists() -> None:
    doc = json.loads(SHORTLIST.read_bytes())
    assert doc["eligible_for_ci"] is False and doc["domain"] == "apex-tuning/3"
    assert doc["rule"]["limit"] == apex_shortlist.LIMIT == 19.6
    assert set(doc["designs"]) == {f"{n}:{m}" for n, m in DESIGNS}
    for n, m in DESIGNS:
        key = f"{n}:{m}"
        row = doc["designs"][key]
        picks = apex_shortlist.choose(row["scan"])
        assert picks == row["picks"] and 1 <= len(picks) <= 11
        names = [p["name"] for p in picks]
        assert "plus(0,0)" in names and any(parse(v)[0] == "shift" for v in names)
        assert set(row["candidates"]) == {PREVIOUS, *names}
        assert row["scan"]["reps"] >= 20000 and row["scan"]["settings"] == row["fresh"]["settings"]
        assert row["fresh"]["draws"] >= 20000 * row["fresh"]["settings"]
        kept = [PREVIOUS]
        for name in names:
            found = row["candidates"][name]
            assert found["peak"]["reps"] >= 20000
            assert found["locked"] == (found["peak"]["mean"] <= 19.6)
            if found["locked"]:
                kept.append(name)
            kind, early, late = parse(name)
            if kind == "shift" and min(early, late) >= 0:
                assert found["historical_min_over_slack"]["gain"] >= 0
        assert doc["candidates"][key] == kept == list(apex_stop.candidates(n, m))
    # The grid itself needs the historical panels, which the numerical package loads.
    pytest.importorskip("numpy")
    for n, m in DESIGNS:
        rows = apex_shortlist.settings(n, m)
        assert len(rows) == doc["designs"][f"{n}:{m}"]["fresh"]["settings"]
        assert len({r["key"] for r in rows}) == len(rows)
    assert sum(len(apex_shortlist.settings(n, m)) for n, m in DESIGNS) == 1084


def test_shortlist_rule_on_a_small_surface() -> None:
    size = len(apex_shortlist.SHIFTS)
    zero = apex_shortlist.SHIFTS.index(0)

    def flat(value: float) -> list[list[float]]:
        return [[value] * size for _ in range(size)]

    table = dict(peak=flat(19.9), no_swap=flat(0.1), historical_short=flat(0))
    table["peak"][zero + 2][zero + 1] = 19.35
    table["no_swap"][zero + 2][zero + 1] = 0.4
    table["peak"][zero + 1][zero + 1] = 19.45
    table["no_swap"][zero + 1][zero + 1] = 0.9
    table["peak"][zero + 3][zero] = 19.45
    table["no_swap"][zero + 3][zero] = 0.9
    table["peak"][zero + 5][zero + 4] = 19.2
    table["no_swap"][zero + 5][zero + 4] = 2.0
    table["historical_short"][zero + 5][zero + 4] = 1
    table["peak"][zero - 4][zero] = 19.0
    table["no_swap"][zero - 4][zero] = -0.3
    empty = dict(peak=flat(19.9), no_swap=flat(0.1), historical_short=flat(0))
    picks = apex_shortlist.choose(dict(shift=table, plus=empty))
    assert picks == [
        dict(name="plus(0,0)", reason="plain plus"),
        dict(name="shift(2,1)", reason="shift at 19.4"),
        dict(name="shift(1,1)", reason="shift at 19.5; shift at 19.6; uniform"),
    ]


def test_oracle_distance_equals_the_integer_reference() -> None:
    rng = Random(20261216)
    for _ in range(400):
        den = rng.randrange(1, 10**40)
        num = rng.randrange(1, 10**40)
        assert apex_oracle.distance(F(num, den)) == bellman.distance(num, den)
    for k in range(0, 321, 7):
        # Exactly on a grid point from below and above.
        edge = F(40) / F(2 ** (k // 32)) / F(round(2 ** ((k % 32) / 32) * 10**30), 10**30)
        for w in (edge, edge * F(10**28 + 1, 10**28), edge * F(10**28 - 1, 10**28)):
            assert apex_oracle.distance(w) == bellman.distance(w.numerator, w.denominator)
    assert apex_oracle.distance(F(40)) == 0 and apex_oracle.distance(F(1, 10**9)) == 320
    assert apex_oracle.distance(F(1)) == bellman.distance(1, 1) == 171


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_oracle_rebuilds_every_candidate_from_the_locks(n: int, m: int) -> None:
    for name in apex_stop.candidates(n, m):
        p = apex_stop.policy(n, m, name)
        own = apex_oracle.rule(n, m, name)
        assert tuple(tuple(own.cuts[t]) for t in LOOKS) == p.base.cuts
        assert tuple(own.effects) == p.base.effects
        assert tuple(tuple(v) for v in own.futility.values()) == p.futility
        assert own.forecast == p.base.config.forecast
    with pytest.raises(ValueError, match="unknown candidate"):
        apex_oracle.rule(n, m, "minus(1,1)")


def test_oracle_receipt_covers_the_lock() -> None:
    doc = json.loads(RECEIPT.read_bytes())
    assert doc["lock_sha256"] == apex_stop.LOCK_SHA256 and doc["mismatches"] == 0
    assert doc["domain"] == "apex-tuning/3/oracle" and doc["eligible_for_ci"] is False
    source = Path(apex_oracle.__file__).read_bytes().replace(b"\r\n", b"\n")
    assert doc["oracle_sha256"] == sha256(source).hexdigest()
    # The receipt was made with the candidate code as it is now, file by file.
    assert set(doc["inputs_sha256"]) == set(apex_stop.INPUTS) and len(apex_stop.INPUTS) == 8
    for ref in apex_stop.INPUTS:
        raw = (ROOT / ref).read_bytes().replace(b"\r\n", b"\n")
        assert doc["inputs_sha256"][ref] == sha256(raw).hexdigest(), ref
    assert doc["inputs_sha256"] == apex_oracle.inputs()
    assert doc["inputs_sha256"]["bench/apex_stop_lock.json"] == doc["lock_sha256"]
    expected = {
        (n, m, name): apex_stop.policy(n, m, name).digest
        for n, m in DESIGNS
        for name in apex_stop.candidates(n, m)
    }
    assert {(r["n"], r["m"], r["name"]): r["digest"] for r in doc["rows"]} == expected
    assert F(doc["minimum_factor"]) >= F(1, 64)
    for row in doc["rows"]:
        counts = row["counts"]
        assert row["mismatches"] == 0 and row["settings"] == 14 and row["runs"] >= 14
        assert counts["rounds"] > row["runs"] and counts["looks"] > 0
        assert counts["campaigns_with_replaced_later_rounds"] == counts["fast_campaigns"]
        assert counts["campaigns_with_replaced_coming_round"] == 2 * counts["fast_campaigns"]
        assert counts["replaced_coming_rounds_scalar"] >= row["runs"]
        assert (counts.get("unit_capital_runs", 0) > 0) == (row["n"] == 200)
        assert (counts.get("futility_looks", 0) > 0) == row["name"].startswith("plus")
    total = doc["counts"]
    assert total["stop_look"] and total["stop_futility"] and total["stop_crossing"]
    assert total["stop_horizon"] and doc["runs"] == sum(r["runs"] for r in doc["rows"])


def test_oracle_runs_on_fresh_campaigns() -> None:
    pytest.importorskip("numpy")
    rows = apex_oracle.check(100, 3, 1, 40)
    assert [r["name"] for r in rows] == list(apex_stop.candidates(100, 3))
    assert all(r["mismatches"] == 0 and r["runs"] == 14 for r in rows)
    with pytest.raises(ValueError, match="exact campaign"):
        apex_oracle.audit(0, 10)
