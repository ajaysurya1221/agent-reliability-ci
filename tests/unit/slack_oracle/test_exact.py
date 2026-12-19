"""Small rational implementation checks with no simulation dependencies."""

from __future__ import annotations

from fractions import Fraction
from itertools import product

import pytest

from arci.schema import Verdict
from bench import slack_oracle as oracle


def test_all_incumbent_designs_include_masks_and_terminal_states() -> None:
    r = oracle.audit(("combined_policy",), repeats=9)
    assert r["runs"] == 36 and len(r["rows"]) == 4
    assert r["eligible_for_ci"] is False and r["registration"] is None
    assert set(r["verdicts"]) == {"PASS", "BLOCK", "ERROR", "INCONCLUSIVE"}
    assert r["counts"]["held_crossings"] > 0
    assert r["counts"]["shift_flags"] > 0
    for row in r["rows"]:
        assert Fraction(row["minimum_factor"]) >= Fraction(row["floor"]) > 0
        assert row["counts"]["strict_completions"] > 0
        assert row["counts"]["partial_rounds"] > 0
        assert sum(row["verdicts"].values()) == 9
        assert row["digest"] == oracle.slack_eval.combined_policy.DESIGNS[f"{row['n']}:{row['m']}"]


def test_monitor_thresholds_are_strict_for_errors_and_inclusive_for_shift() -> None:
    tracker = oracle.Reference(100)
    assert tracker.observe([(None, None)] * 5 + [(0, 0)] * 95) == 10
    assert not tracker.flags
    tracker.observe([(None, None)] * 6 + [(0, 0)] * 94)
    assert tracker.flags == [oracle.ERROR]
    for _ in range(2):
        tracker.observe([(1, 1)] * 20 + [(0, 0)] * 80)
    assert tracker.flags == [oracle.ERROR, oracle.SHIFT]


def test_crossing_precedence_for_all_flags() -> None:
    for error, veto in product((False, True), repeat=2):
        assert oracle.verdict((True, True), error, veto) == Verdict.INCONCLUSIVE
        assert oracle.verdict((False, True), error, veto) == Verdict.BLOCK
        for passed in (False, True):
            expected = Verdict.PASS if passed and not veto else Verdict.INCONCLUSIVE
            assert oracle.verdict((passed, False), error, veto) == (
                Verdict.ERROR if error else expected
            )


def test_forecasts_are_frozen_and_must_use_committed_stakes() -> None:
    class Stub:
        actions = (2, 2)
        tasks = 2

        def __init__(self) -> None:
            self.shifts = [4, -4]

        def forecast(self, side: int) -> tuple[list[int], int, int]:
            return self.shifts, 4, 2 + side

    state = Stub()
    saved = oracle.snapshot(state, 0)
    state.shifts[0] = 0
    assert saved == ((4, -4), 4, 2)
    with pytest.raises(ArithmeticError, match="committed"):
        oracle.snapshot(state, 1)


def test_bad_identity_and_unregistered_dispatch_rejected() -> None:
    with pytest.raises(ValueError, match="changed registration"):
        oracle.audit((), 1, dict(protocol={}, registration="f" * 64))
    with pytest.raises(ValueError, match="unregistered"):
        oracle.audit(("slack",), 1)
    with pytest.raises(ValueError, match="scored"):
        oracle.check("slack", 100, 2, 1)
    with pytest.raises(ValueError, match="invalid oracle"):
        oracle.check("combined_policy", 100, 2, 0)
