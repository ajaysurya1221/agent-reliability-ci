"""Low-disagreement integer decision regressions and paid-prefix contract."""

from __future__ import annotations

import base64
import zlib
from fractions import Fraction
from typing import Any

import pytest

from arci import low_rule as rule
from arci import low_rule_tables as policy
from arci.low_rule_apex import Prior
from arci.low_rule_data import PACKED
from arci.schema import Verdict


def test_gate_five_uses_only_bounded_completed_history() -> None:
    assert rule.route((), ()) == "local"
    assert rule.route([False], [False]) == "local"
    assert rule.route([True] * 2, [True] * 2) == "prior"
    assert rule.route([True] * 7, [False] * 7) == "prior"
    assert rule.route([True] * 5 + [False] * 3, [True] * 5 + [False] * 3) == "local"
    assert rule.route([True] * 6 + [False] * 2, [False] * 8) == "direct"
    q = [False] * 14 + [True] * 2
    assert rule.route(q, [True] * 5 + [False] * 51) == "local"
    assert rule.route(q, [True] * 4 + [False] * 52) == "prior"
    assert rule.route([True] + [False] * 15, [True] * 40 + [False] * 16) == "prior"


@pytest.mark.parametrize(
    ("quiet", "stable"),
    [
        ((False,), (True,)),
        ((), (False,)),
        ((True,) * 17, (True,) * 17),
        ((False,) * 16, (False,) * 57),
        ((True,), (1,)),
        ((0,), (False,)),
    ],
)
def test_impossible_history_rejected(quiet: Any, stable: Any) -> None:
    with pytest.raises(ValueError, match="history"):
        rule.route(quiet, stable)


@pytest.mark.parametrize(
    ("n", "margin", "prior", "local", "direct"),
    [(100, 2, 5, 6, 6), (100, 3, 4, 5, 4), (200, 2, 4, 5, 4), (200, 3, 3, 4, 3)],
)
def test_opening_capital_and_paid_prefixes(
    n: int,
    margin: int,
    prior: int,
    local: int,
    direct: int,
) -> None:
    tests: dict[rule.Route, int] = {"prior": prior, "local": local, "direct": direct}
    row = [(1, 1)] * n
    for route, stop in tests.items():
        for k in range(1, stop + 1):
            result = rule.evaluate(n, margin, 20, route, [row] * k)
            assert result.rounds == k
            assert result.quiet == result.stable == (k >= 2)
            assert result.switched == (route == "local" and k >= 2)
            assert result.terminal == (k == stop)
            assert result.verdict == (Verdict.PASS if k == stop else Verdict.INCONCLUSIVE)
            assert result.reason == ("crossing" if k == stop else "continue")
        with pytest.raises(ValueError, match="extends"):
            rule.evaluate(n, margin, 20, route, [row] * (stop + 1))


def test_quiet_switch_does_not_always_cast_a_vote() -> None:
    # Direct would have stopped after the first round. Local can still switch.
    row = [(1, 0)] * 14 + [(1, 1)] * 86
    assert rule.evaluate(100, 2, 20, "direct", [row]).verdict == Verdict.BLOCK
    result = rule.evaluate(100, 2, 20, "local", [row, [(1, 1)] * 100])
    assert result.switched and not result.quiet and not result.stable
    # One flipped baseline still permits a quiet vote but no stable vote.
    second = [(0, 0)] + [(1, 1)] * 99
    result = rule.evaluate(100, 2, 20, "local", [[(1, 1)] * 100, second])
    assert result.switched and result.quiet and not result.stable


def test_repeat_and_missing_prevent_local_switch() -> None:
    for row in ([(1, 0)] * 2 + [(1, 1)] * 98, [(1, None)] + [(1, 1)] * 99):
        paid = rule.evaluate(100, 2, 20, "local", [row, row])
        assert paid == rule.evaluate(100, 2, 20, "prior", [row, row])
        assert not (paid.quiet or paid.switched or paid.stable)


@pytest.mark.parametrize("path", ("prior", "direct", "local"))
def test_error_overrides_block_at_strict_tolerance(path: rule.Route) -> None:
    boundary = [(None, 0)] * 10 + [(1, 0)] * 90
    excess = [(None, 0)] * 11 + [(1, 0)] * 89
    assert rule.evaluate(100, 2, 9, path, [boundary]).verdict == Verdict.BLOCK
    error = rule.evaluate(100, 2, 9, path, [excess])
    assert error.terminal and error.reason == "error" and error.verdict == Verdict.ERROR


def test_admission_deadline_does_not_shrink_to_observed_length() -> None:
    row = [(1, 0)] * 2 + [(1, 1)] * 98
    paid = rule.evaluate(100, 2, 9, "direct", [row] * 2)
    assert paid.terminal and paid.reason == "futility" and paid.verdict == Verdict.INCONCLUSIVE
    assert not rule.evaluate(100, 2, 20, "direct", [row] * 2).terminal
    with pytest.raises(ValueError, match="extends"):
        rule.evaluate(100, 2, 9, "direct", [row] * 3)


def test_monitor_makes_crossing_terminal_and_inconclusive() -> None:
    rows = [[(1, 1)] * 100] * 2 + [[(0, 0)] * 100] * 4
    result = rule.evaluate(100, 2, 20, "local", rows)
    assert result.terminal and result.reason == "monitor" and result.verdict == Verdict.INCONCLUSIVE
    with pytest.raises(ValueError, match="extends"):
        rule.evaluate(100, 2, 20, "local", [*rows, rows[-1]])


def test_horizon_budget_and_final_crossing() -> None:
    near = [(1, 0)] * 4 + [(1, 1)] * 96
    assert rule.evaluate(100, 3, 20, "direct", [near] * 20).reason == "cap"
    assert rule.evaluate(100, 3, 9, "prior", [[(1, 0)] * 2 + [(1, 1)] * 98] * 9).reason == "budget"
    final = rule.evaluate(100, 2, 9, "prior", [[(1, 0)] * 3 + [(1, 1)] * 97] * 9)
    assert final.terminal and final.verdict == Verdict.BLOCK and final.reason == "crossing"


@pytest.mark.parametrize(
    ("n", "m", "cap", "path", "rows"),
    [
        (101, 2, 9, "local", [[(1, 1)] * 101]),
        (100, 1, 9, "prior", [[(1, 1)] * 100]),
        (100, 2, 8, "direct", [[(1, 1)] * 100]),
        (100, 2, 21, "local", [[(1, 1)] * 100]),
        (100, 2, 9, "unknown", [[(1, 1)] * 100]),
        (100, 2, 9, "direct", []),
        (100, 2, 9, "prior", [[(1, 1)] * 99]),
        (100, 2, 9, "direct", [[(1, 1)] * 100] * 10),
        (100, 2, 9, "local", [[(True, 1)] * 100]),
        (100, 2, 9, "local", [[(1, 1.0)] * 100]),
        (100, 2, 9, "local", [[(2, 1)] * 100]),
        (100, 2, 9, "local", [[(0,)] * 100]),
        (100, 2, 9, "local", [[None] * 100]),
    ],
)
def test_invalid_admission_or_pair_rejected(n: int, m: int, cap: int, path: Any, rows: Any) -> None:
    with pytest.raises(ValueError):
        rule.evaluate(n, m, cap, path, rows)


def test_table_identity_menu_cardinality_and_corruption() -> None:
    assert rule.TABLES_SHA256 == "eb59579b54debcf9381e6b360c8915f333f7d74095838456ddb87f3f31eccafb"
    raw = zlib.decompress(base64.b64decode(PACKED))
    for index in (0, 4 * policy.STRIDE, len(raw) - 1):
        with pytest.raises(ValueError, match="digest"):
            policy.decode(raw[:index] + bytes((raw[index] ^ 1,)) + raw[index + 1 :])
    count = 0
    for n, m in policy.DESIGNS:
        table = policy.profile(n, m)
        assert len(table.effects) == 3900
        assert len(table.cuts) == 8 and all(len(row) == 288 for row in table.cuts)
        assert len(table.futility) == 10
        first = table.menu[0][0]
        assert first[:3] == (1, 0, 0) and Fraction(*first[-2:]) == Fraction(100, 100 - m) ** n
        for side in table.menu:
            count += len(side)
            assert all(num >= den > 0 for _, _, _, num, den in side)
    assert count == 316


def test_final_selector_uses_event_rather_than_packed_stake() -> None:
    assert policy.choose(200, 2, 8, 10, 0, 60, 300, 9) == (-3, 55)
    assert policy.choose(200, 2, 8, 32, 0, 300, 3, 9) == (61, -48)
    assert policy.choose(200, 2, 8, 50, 10, 300, 60, 9) == (61, 35)
    assert policy.choose(200, 2, 8, 50, 10, 300, 60, 10) == (58, 28)


def test_projected_bets_preserve_floor_and_zero_sum() -> None:
    for n, m in policy.DESIGNS:
        prior = Prior(n, m)
        row = [(1, 0)] * 12 + [(0, 1)] * 12 + [(0, 0)] * (n - 24)
        bets = prior.advance(1, row, 12, 12, 140, 170)
        assert bets is not None
        for j, bet in enumerate(bets):
            assert sum(bet.offsets) == 0 and len(bet.offsets) == n
            assert 1 <= bet.stake <= 63
            sign = 1 - 2 * j
            base = (100 - sign * m) * bet.denominator
            for value in bet.offsets:
                assert sign * bet.stake * 100 * value <= (63 - bet.stake) * base


def test_exact_distance_at_power_of_two_boundary() -> None:
    scale = 1 << 300
    for i in range(10):
        num = 40 * scale
        den = scale << i
        assert policy.distance(num, den) == 32 * i
        assert policy.distance(num - 1, den) == 32 * i + 1
        assert policy.distance(num + 1, den) == 32 * i
    assert policy.distance(1, scale) == 320


def test_reject_unreadable_bundle_at_route_admission(monkeypatch: pytest.MonkeyPatch) -> None:
    policy.tables.cache_clear()
    monkeypatch.setattr(policy, "PACKED", b"corrupt table")
    with pytest.raises(ValueError, match="encoding"):
        rule.route((), ())
