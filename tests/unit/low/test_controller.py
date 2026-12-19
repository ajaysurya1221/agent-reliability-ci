"""Run the actual scalar ledger against a separate batch replay on artificial arms."""

from __future__ import annotations

from typing import Any

import pytest

from bench import apex_oof, apex_stop, ledger_policy, low_paths, low_policy, low_replay, low_select
from bench.sparse_arrays import Design


@pytest.mark.parametrize(("n", "m"), [(100, 2), (100, 3), (200, 2), (200, 3)])
def test_all_opening_deadlines_and_hidden_labels(n: int, m: int) -> None:
    np: Any = pytest.importorskip("numpy")
    d = Design("unlabelled", n, m)
    rng = np.random.default_rng(100 * n + m)
    spec = dict(n=n, m=m, family="loss_curve", population="D", quarters=3)
    a, b, _, _ = apex_oof.draw(spec, rng, 6)
    x, y = np.zeros_like(a), np.zeros_like(b)
    x[1, 0, 0] = True
    y[2, 1, 0] = True
    x[3, 2, : n // 3] = True
    y[4, 8, : n // 8] = True
    names = low_select.FINALISTS
    table = low_paths.missing(d, a, b, x, y, names)
    assert np.array_equal(table, low_paths.missing(d, a ^ x, b ^ y, x, y, names))
    for i in range(len(a)):
        rows = [
            [
                (None if u else int(old), None if v else int(new))
                for old, new, u, v in zip(*arms, strict=True)
            ]
            for arms in zip(a[i], b[i], x[i], y[i], strict=True)
        ]
        for j, key in enumerate(names):
            rule = low_policy.RULES[key]
            block = table[i, 2 + 12 * j : 14 + 12 * j].copy()
            assert bool(block[0] & 128) == low_policy.compatible(d, rows[:2], rule.width)
            block[0] &= 127
            for cap in range(9, 21):
                assert block[cap - 9] == low_policy.run(d, rows[:cap], rule, cap)


def test_history_switch_and_exact_bank_on_one_pass() -> None:
    np: Any = pytest.importorskip("numpy")
    d = Design("hidden", 100, 3)
    name = ledger_policy.selected(d)
    rng = np.random.default_rng(23891)
    a, b, _, _ = apex_oof.draw(
        dict(n=100, m=3, family="loss_curve", population="D", quarters=3), rng, 52
    )
    # A burst of volatile campaigns disables the fitted model. The ledger persists.
    b[30:40] = ~a[30:40]
    result = apex_stop.score_many(d, a, b, (name,), checks=1)[name][0]
    base = np.stack((result.launches, result.verdict + 1), axis=1).astype(np.uint8)[None, :, :]
    packed = low_paths.complete(d, a, b, base[0, :, 0], base[0, :, 1], ("steady",), 4)[None, :, :]
    bits = packed[:, :, 0] >= 128
    packed[:, :, 0] &= 127
    order = np.arange(len(a))[None, :]
    route = low_replay.eligible(bits, order)[0]
    costs, codes, _ = low_replay.project(packed, order, bits, base)
    stream = low_policy.Stream("steady")
    assert route[16] and not route[40]
    for i, enabled in enumerate(route):
        assert stream.enabled == enabled
        rows = [
            list(zip(old.astype(int).tolist(), new.astype(int).tolist(), strict=True))
            for old, new in zip(a[i], b[i], strict=True)
        ]
        debit = int(costs[0, i])
        # Cutting off the iterator here would break any policy reading a hidden suffix.
        assert stream.step(d, iter(rows[: debit // 2])) == (debit, codes[0, i])
        assert stream.recent[-1] == bits[0, i]
        assert 0 <= stream.credit <= 60


def test_selection_order_and_rejection() -> None:
    def summary(score: int, launches: int) -> dict[str, Any]:
        pair = dict(
            prior=dict(correct=100, draws=500),
            candidate=dict(correct=score, draws=500, launches=launches),
        )
        return {
            k: dict(
                groups={"all": pair},
                max_excess=60,
                cells=[dict(launches=dict(candidate=2010, prior=2000))],
                active=400,
                streams=100,
            )
            for k in ("low", "stress", "historical", "other")
        }

    data = {k: summary(120, 9000) for k in low_select.FINALISTS}
    assert low_select.select(data) == "steady"
    data["guard"] = summary(120, 8999)
    assert low_select.select(data) == "guard"
    data["flex"] = summary(121, 9500)
    assert low_select.select(data) == "flex"
    for entry in data.values():
        entry["historical"]["cells"][0]["launches"]["candidate"] = 2026
    with pytest.raises(ValueError, match="no finalist"):
        low_select.select(data)
