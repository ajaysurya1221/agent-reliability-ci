"""Complete, adverse and malformed paths for the offline challenger."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest

from arci.launch_ledger import check_windows, limit
from bench.frontier import control, draw, online, study
from bench.ledger_policy import ERROR, INC, Outcome
from bench.sparse_arrays import Design

np: Any = pytest.importorskip("numpy")


def _rows(n: int, seed: int) -> tuple[Any, Any]:
    rng = np.random.default_rng(seed)
    base = np.repeat([1.0, 0.5, 0.0], [4 * n // 5, n // 25, 4 * n // 25])
    a = rng.random((4, 20, n)) < base
    b = rng.random((4, 20, n)) < base * (1 - np.array([0.01, 0.02, 0.027, 0.04])[:, None, None])
    return a, b


@pytest.mark.parametrize("n,m", [(100, 2), (100, 3), (200, 2), (200, 3)])
def test_every_deadline_matches_exact(n: int, m: int) -> None:
    d = Design("oof-B", n, m)
    old, new = _rows(n, 8917 + n + m)
    rows = [draw_rows(a, b) for a, b in zip(old, new, strict=True)]
    full = [online.run(d, r, 20, "prior") for r in rows]
    direct, local, bits = draw.build(d, old, new, np.array(full, np.uint8), online.CANDIDATE, 1)
    for i, r in enumerate(rows):
        assert bool(bits[i]) == online.observable(d, r)
        for h in range(9, 21):
            for path in ("direct", "local"):
                table = direct if path == "direct" else local
                result = online.run(d, r, h, path)
                assert 5 * (result.launches // 2) + result.code == table[i, h - 9]


def draw_rows(a: Any, b: Any) -> list[online.Row]:
    return [
        list(zip(x, y, strict=True))
        for x, y in zip(a.astype(int).tolist(), b.astype(int).tolist(), strict=True)
    ]


def test_missing_precedes_block_and_earns_no_credit() -> None:
    d = Design("oof-D", 100, 2)
    adverse: online.Row = [(None, None)] * 10 + [(1, 0)] * 90
    for path in ("local", "direct", "prior"):
        outcome = online.run(d, [adverse], 9, path)
        assert outcome == Outcome(3, ERROR)
        assert outcome.settle(7) == 7
    stream = online.Stream()
    assert stream.step(d, [adverse]) == Outcome(3, ERROR)
    assert stream.history == [False]
    assert stream.credit == 0


def test_never_reads_unpaid_suffix_or_restarts() -> None:
    d = Design("oof-D", 100, 2)

    def permitted(count: int) -> Iterator[online.Row]:
        for _ in range(count):
            yield [(1, 1)] * 100
        raise AssertionError("read an unobserved suffix")

    for balance in range(61):
        for user in (1, 2, 3, 4, 6, 9, 20, 41):
            stream = online.Stream()
            stream.credit = balance
            cap = limit(balance, user)
            actual = stream.step(d, permitted((cap - 1) // 2), user)
            assert actual.launches <= cap
            if cap < 3:
                assert actual == Outcome(1, INC) and stream.credit == balance
    for mode in ("hybrid", "local", "scaled"):
        stream = online.Stream(mode)
        charges = [stream.step(d, permitted(20)).launches for _ in range(90)]
        assert check_windows(charges) <= 60
    with pytest.raises(ValueError, match="missing"):
        online.run(d, [], 2, "local")
    with pytest.raises(ValueError, match="malformed"):
        online.run(d, [[(True, 1)] * 100], 2, "direct")
    with pytest.raises(ValueError, match="opening"):
        control.opening(100, 2, control.Policy(opening=-26))


def test_prefix_routes_and_normalized_repeat_guard() -> None:
    rng = np.random.default_rng(3766)
    bit = rng.random((6, 200)) < np.linspace(0, 1, 200)
    order = rng.permuted(np.broadcast_to(np.arange(200), bit.shape), axis=1)
    stable = bit & (rng.random(bit.shape) < 0.4)
    direct, local = study.routes(bit, order, stable)
    for row, (bits, cols) in enumerate(zip(bit, order, strict=True)):
        past: list[bool] = []
        identical: list[bool] = []
        for i in cols:
            assert online.route(past, stable=identical) == (
                "direct" if direct[row, i] else "local" if local[row, i] else "prior"
            )
            past.append(bool(bits[i]))
            identical.append(bool(stable[row, i]))
    for n in (100, 200):
        for repeats in range(4):
            r = [(1, 0)] * repeats + [(0, 0)] * (n - repeats)
            assert online.quiet(n, [r, r]) == (repeats <= n // 100)


def test_terminal_binary_actions_certify_entire_bin() -> None:
    for n, m in ((100, 2), (100, 3), (200, 2), (200, 3)):
        for j in (0, 1):
            table = control.final_table(n, m, j, True)
            menu = control.final_menu(n, m, j, True)
            for actions in table:
                for d, a in enumerate(actions):
                    if a < 0:
                        f = menu[-int(a) - 1][-1]
                        assert d < 320 and f**32 >= 2**d
                    else:
                        assert 1 <= a <= 63


def test_chronology_equivalent_and_corruption_rejected() -> None:
    pytest.importorskip("agentstats")
    spec = study.roster("mixed")[0][16]
    d = Design("oof-B", spec["n"], spec["m"])
    size = 33
    tape = draw.generate((spec, 523, size, online.CANDIDATE))[None, :, :]
    order = np.random.default_rng(61).permutation(size)[None, :]
    a, b, _ = draw.sample(spec, d, np.random.default_rng(523), size)
    arms, _, _ = study.replay(tape, order)
    for mode in ("local", "scaled", "hybrid"):
        stream = online.Stream(mode)
        for col in order[0]:
            result = stream.step(d, draw_rows(a[col], b[col]))
            assert result == tuple(field[0, col] for field in arms[mode])
    for col, value in [
        (0, 4),
        (1, 5),
        (2, 65),
        (9, 127),
        (21, 254),
        (33, 0),
        (45, 4),
        (57, 4),
        (69, 4),
    ]:
        broken = tape.copy()
        broken[0, 0, col] = value
        with pytest.raises(ValueError):
            study.replay(broken, order)


def test_nontrivial_mask_conflict(monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("agentstats")
    spec = study.roster("mixed")[0][0]
    a = np.ones((1, 20, 100), bool)
    b = np.zeros_like(a)
    x = np.zeros_like(a)
    x[0, 0, :10] = True

    def sample(*args: Any) -> Any:
        return (a, b, (x, x))

    monkeypatch.setattr(draw, "sample", sample)
    data = draw.generate((spec, 842, 1, online.CANDIDATE))
    arms, _, _ = study.replay(data[None, :, :], np.array([[0]]))
    for name in ("hybrid", "local", "scaled"):
        assert arms[name][1][0, 0] == ERROR
    assert arms["apex"][1][0, 0] == 0


def test_transition_lag_and_roster_shape() -> None:
    grid, reps, banks = study.roster("transition")
    _, orders = next(study.chronologies("transition", 1, 32, reps, banks, len(grid)))
    assert np.array_equal(orders // 24, np.broadcast_to(np.arange(96) // 24, orders.shape))
    assert len(set(orders[:, 24])) > 8
    for section in ("mixed", "single", "homogeneous"):
        grid, reps, banks = study.roster(section)
        seen = []
        for cols, _ in study.chronologies(section, 1, 2, reps, banks, len(grid)):
            seen.extend(cols.tolist())
            assert len({grid[int(c) % 24]["key"] for c in cols}) == 24 // banks
        assert sorted(seen) == list(range(reps * len(grid)))
