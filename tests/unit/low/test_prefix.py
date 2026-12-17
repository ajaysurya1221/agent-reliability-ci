"""Prefix, missing-arm and terminal semantics on deterministic adversarial fixtures."""

from __future__ import annotations

from collections.abc import Iterator
from fractions import Fraction as F
from itertools import product
from math import comb
from typing import Any

import pytest

from arci import bellman
from arci.centered import Pair
from bench import apex_stop, ledger_policy, low_paths
from bench import low_policy as lp
from bench.ledger_policy import BLOCK, ERROR, INC, PASS
from bench.sparse_arrays import Design

D = Design("fixture", 100, 2)
TERMINAL = lp.RULES["terminal"]
ROWS = (0, 0, 0, 0, 1, 1, 3, 3)


def first_eight(*, drift: bool = False) -> list[list[Pair]]:
    """A path on which only the terminal PASS factor crosses on round nine."""
    out: list[list[Pair]] = []
    for t, loss in enumerate(ROWS):
        tie = (0, 0) if drift and t >= 2 else (1, 1)
        out.append([(1, 0) if j < loss else tie for j in range(100)])
    return out


def guard(rows: list[list[Pair]]) -> Iterator[list[Pair]]:
    yield from rows
    raise AssertionError("policy read after stopping")


def test_cutoff_inclusive_with_integer_neighbours() -> None:
    for n, m in product((100, 200), (2, 3)):
        p = F(m, 100)
        for k in range(n * m // 100):
            b = sum(comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k + 1))
            win = (1 + 63 / F(b)) / 64
            assert lp.terminal(n, m)[k] == win
            x, y = 40 * win.denominator, win.numerator
            assert lp.cutoff(n, m, (x, y)) == k
            assert lp.cutoff(n, m, (x - 1, y)) == k - 1


def test_no_read_after_stopping_or_invalid_input() -> None:
    for cap in (8, 21, True):
        with pytest.raises(ValueError, match="deadline"):
            lp.run(D, guard([]), TERMINAL, cap)
    for balance in (-1, 61, True):
        with pytest.raises(ValueError, match="credit"):
            lp.prefix(D, guard([]), TERMINAL, balance)
    for bad in ([(True, 0)] * 100, [(1, 0)] * 99, [(0, 2)] * 100):
        with pytest.raises(ValueError, match="binary"):
            lp.run(D, [bad], TERMINAL, 9)
    with pytest.raises(ValueError, match="missing admitted"):
        lp.run(D, [], TERMINAL, 9)
    assert lp.prefix(D, guard([[(1, 0)] * 100]), TERMINAL, 60) == 5 + BLOCK


def test_all_opening_balances_read_only_affordable_rounds() -> None:
    pytest.importorskip("numpy")
    # Equal-to-margin losses, rotated to avoid the persistent-loss branch.
    rows: list[list[Pair]] = [
        [(1, 0) if i in (2 * t, 2 * t + 1) else (1, 1) for i in range(100)] for t in range(20)
    ]
    neutral = lp.Rule(0, terminal=False)
    for balance in range(61):
        cap = min(20, (19 + balance) // 2)
        expected = 5 * cap + (INC if cap == 20 else lp.CENSOR)
        assert lp.prefix(D, guard(rows[:cap]), neutral, balance) == expected


def test_missing_prefix_precludes_local_switch_and_history_bit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def forbidden(*args: Any) -> None:
        raise AssertionError("continuation activated with missing opening label")

    monkeypatch.setattr(lp, "actions", forbidden)
    for t in (0, 1):
        rows = first_eight()
        rows[t][0] = (None, 1)
        apex = ledger_policy.prefix(D, guard(rows), 0)
        assert apex == ledger_policy.Outcome(13, PASS)
        assert not lp.compatible(D, rows, 40)
        for rule in lp.RULES.values():
            if rule.history:
                continue  # This arm was committed before either of these pairs.
            assert lp.prefix(D, guard(rows[:6]), rule, 0) == 5 * 6 + PASS


def replay_first_eight() -> F:
    """Independently multiply both ordinary products after the frozen opening."""
    s = apex_stop.state(100, 2, ledger_policy.selected(D))
    for row in first_eight()[:2]:
        s.step_pairs(row)
    p, b = (F(x, y) for x, y in s.wealth_ratios())
    for t in range(2, 8):
        a, z, score = lp.actions(
            100,
            2,
            t,
            0,
            sum(ROWS[:t]),
            0,
            bellman.distance(p.numerator, p.denominator),
            bellman.distance(b.numerator, b.denominator),
        )
        assert score >= TERMINAL.price and 0 < int(a) < 64 and 0 < int(z) < 64
        down = ROWS[t]
        p *= (1 - F(int(a), 64)) ** down * (1 + F(int(a) * 2, 64 * 98)) ** (100 - down)
        b *= (1 + F(int(z) * 98, 64 * 102)) ** down * (1 - F(int(z) * 2, 64 * 102)) ** (100 - down)
        assert 0 < p < 40 and 0 < b < 40
    return p


def test_terminal_is_committed_before_last_row(monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("numpy")
    expected = replay_first_eight()
    assert expected * lp.terminal(100, 2)[0] >= 40 > expected * lp.terminal(100, 2)[1]
    original = lp.cutoff
    committed: list[int] = []

    def record(n: int, m: int, wealth: tuple[int, int]) -> int:
        assert F(*wealth) == expected
        committed.append(original(n, m, wealth))
        return committed[-1]

    def source(pair: Pair) -> Iterator[list[Pair]]:
        yield from first_eight()
        assert committed == [0]
        yield [pair] + [(1, 1)] * 99
        raise AssertionError("read beyond the launch deadline")

    monkeypatch.setattr(lp, "cutoff", record)
    for old, new in product((0, 1, None), repeat=2):
        committed.clear()
        # A counted loss is possible for at least one binary completion.
        adverse = old != 0 and new != 1
        assert lp.prefix(D, source((old, new)), TERMINAL, 0) == 45 + (
            lp.CENSOR if adverse else PASS
        )
        assert committed == [0]
    assert (
        lp.prefix(D, guard([*first_eight(), [(1, 1)] * 100]), lp.RULES["price"], 0)
        == 45 + lp.CENSOR
    )


def test_missing_veto_error_and_block_order() -> None:
    pytest.importorskip("numpy")
    for count, code in ((10, PASS), (11, INC), (90, INC), (91, ERROR)):
        # New-arm successes rule out losses even if the baseline is missing.
        last: list[Pair] = [(None, 1) if j < count else (1, 1) for j in range(100)]
        assert lp.prefix(D, guard([*first_eight(), last]), TERMINAL, 0) == 45 + code
    # At round three 32 missing arms already exceed the cumulative threshold.
    # A proven BLOCK takes precedence, otherwise the campaign returns ERROR.
    for missing, code in ((16, BLOCK), (30, ERROR)):
        row: list[Pair] = [(None, None) if j < missing else (1, 0) for j in range(100)]
        assert lp.prefix(D, guard([*first_eight()[:2], row]), TERMINAL, 0) == 15 + code


def test_terminal_veto_is_not_censor_and_suffix_cannot_change_it() -> None:
    np: Any = pytest.importorskip("numpy")
    paths: list[list[list[Pair]]] = []
    for drift in (True, False):
        prefix = first_eight(drift=drift)
        prefix.append([(0, 0) if drift else (1, 1) for _ in range(100)])
        assert lp.prefix(D, guard(prefix), TERMINAL, 0) == 45 + (INC if drift else PASS)
        for poison in ((1, 0), (0, 1)):
            suffix: list[list[Pair]] = [[poison for _ in range(100)] for _ in range(11)]
            paths.append(prefix + suffix)
    old, new = np.asarray(paths, dtype=bool).transpose(3, 0, 1, 2)
    natural = [ledger_policy.prefix(D, row, 60) for row in paths]
    launches, codes = np.asarray(natural, dtype=np.uint8).T
    table = low_paths.complete(D, old, new, launches, codes, ("terminal",), 11)
    assert table[:, 0].tolist() == [45 + INC, 45 + INC, 45 + PASS, 45 + PASS]


def test_missing_masks_hide_actual_labels_and_later_outcomes() -> None:
    np: Any = pytest.importorskip("numpy")
    paths = [first_eight() + [[(1, 1)] * 100] * 12 for _ in range(4)]
    old, new = np.asarray(paths, dtype=bool).transpose(3, 0, 1, 2)
    x, y = np.zeros_like(old), np.zeros_like(new)
    x[:2, 0, 0] = True
    y[2:, 8, 0] = True
    old[1, 0, 0] = False
    new[3, 8, 0] = False
    result = low_paths.missing(D, old, new, x, y, ("terminal",))
    assert np.array_equal(result[0], result[1]) and np.array_equal(result[2], result[3])
    assert result[:, 2].tolist() == [30 + PASS, 30 + PASS, 45 + lp.CENSOR, 45 + lp.CENSOR]
