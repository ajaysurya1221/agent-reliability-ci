"""Analytic probes, independent of the screen and confirmation random domains."""

from fractions import Fraction as F

import pytest

from bench.frontier import payoff
from bench.low_limits import tail
from bench.v4 import reserve
from bench.v4.robust_lab import mixture as m

QUIET = ((3, 0),) * 7
NOISY = ((5, 2),) * 7


def test_joint_mass_and_posterior() -> None:
    for i, cell in enumerate(m.CELLS):
        law = m.law(cell)
        gap = m.UNIT - sum(law.values())
        assert 0 <= gap < 20301
        assert m.error_ticks(i) == 2 * gap * m.UNIT
        for (loss, gain), p in law.items():
            assert m.support()[loss, gain][i] == p
            assert min(loss, gain) >= 0 and loss + gain <= 200
    posterior = m.posterior(QUIET)
    assert posterior == tuple(m.law(c)[3, 0] ** 7 for c in m.CELLS)
    assert sum(posterior[:3]) > sum(posterior[3:])
    noisy = m.posterior(NOISY)
    assert sum(noisy[:3]) < sum(noisy[3:])


def test_outside_coverage() -> None:
    for prefix in (QUIET[:-1], QUIET * 3, ((-1, 0),) * 7, ((1, 200),) * 7, ((True, 1),) * 7):
        with pytest.raises(ValueError):
            m.posterior(prefix)
    with pytest.raises(ValueError, match="no modeled PASS"):
        m.analyze(((200, 0),) * 7, F(1, 4))
    with pytest.raises(ValueError):
        m.analyze(QUIET, F(1))


def test_exact_terminal_costs() -> None:
    prices = [event.cost for event in m.events()]
    assert len(prices) == 32
    for event in m.events():
        if event.u == 1:
            assert event.v == 0 and event.cost == tail(200, 2, event.bound)
        else:
            assert (event.u, event.v) == (3, -2)
            exact = payoff.terminal(200, 2, "pass", event.bound).normalizer
            assert event.cost - F(1, 1 << 48) < exact <= event.cost
        x, y = event.cost.as_integer_ratio()
        assert m.affordable(x, y, prices) == sum(p <= event.cost for p in prices)
        assert m.affordable(x * 2 - 1, y * 2, prices) == sum(
            p <= F(2 * x - 1, 2 * y) for p in prices
        )


def test_terminal_selector_uses_no_future_observation() -> None:
    weights = m.posterior(QUIET)
    for point in ((0, 0), (4, 1), (200, 0)):
        post = m.update(weights, point)
        choices = m.continuation(weights, point, 890)
        for count, index in enumerate(choices):

            def reward(event: m.Event, post: m.Weights = post) -> int:
                return 10000 * sum(post[k] * event.hits[k] for k in m.PASS) - 890 * m.UNIT * sum(
                    post
                )

            values = [0, *map(reward, m.events()[:count])]
            assert index == values.index(max(values)) - 1
        if not sum(post):
            assert set(choices) == {-1}


def test_priced_action_stays_within_wealth() -> None:
    pytest.importorskip("numpy")
    pytest.importorskip("scipy.optimize")
    wealth = F(1, 8)
    seen = set()
    for name, table in m.tables(m.posterior(QUIET), wealth):
        a = m.Action(name, wealth, 0, table)
        reference = reserve.Purchase(wealth, table)
        assert a.cushion + (1 - a.cushion) * table.normalizer == wealth
        for loss, gain in ((0, 0), (4, 1), (100, 100), (200, 0), (0, 200)):
            assert F(*a.capital((loss, gain))) == reference.value(loss, gain)
        seen.add(name.split("-")[0])
        with pytest.raises(ValueError):
            a.capital((-1, 0))
        with pytest.raises(ValueError):
            m.Action("outside", table.normalizer / 2, 0, table)
        with pytest.raises(ValueError):
            m.Action("wrong", wealth, 1, table)
    assert seen == {"mixture", "RESERVE"}


def test_constant_wealth_independent_calculation() -> None:
    # A hold after the first paid pair. Force a fixed affordable terminal
    # event everywhere. Sum the exact submasses independently in both steps.
    event = next(e for e in m.events() if (e.u, e.bound) == (1, 0))
    index = m.events().index(event)
    w = m.posterior(QUIET)
    table = {point: (index,) * (len(m.events()) + 1) for point in m.support()}
    a = m.Action("hold", F(1, 2), 0, None)
    result = m.score(a, w, 890, table)
    for i, cell in enumerate(m.CELLS):
        masses = m.law(cell)
        first = sum(masses.values())
        second = sum(p for (loss, _), p in masses.items() if loss == 0)
        assert result.hit[i] == first * second and result.extra[i] == first
    expected = 10000 * sum(w[i] * result.hit[i] for i in m.PASS)
    expected -= 890 * m.UNIT * sum(w[i] * (m.UNIT + result.extra[i]) for i in range(6))
    assert result.utility == expected


def test_guard_checks_each_law_and_conservative_direction() -> None:
    unit = m.DEN // 10
    old = m.Score("base", (unit,) * 6, (0,) * 6, 0)
    improved = old._replace(hit=(2 * unit,) * 6)
    assert m.protects(improved, old)
    assert not m.protects(improved, old, adverse=True)
    safe = improved._replace(hit=tuple(2 * unit if i in m.PASS else 0 for i in range(6)))
    assert m.protects(safe, old, adverse=True)
    for k in m.PASS:
        near = tuple(unit + m.error_ticks(i) - 1 if i == k else x for i, x in enumerate(safe.hit))
        assert not m.protects(safe._replace(hit=near), old)
        enough = tuple(unit + m.error_ticks(i) if i == k else x for i, x in enumerate(safe.hit))
        assert m.protects(safe._replace(hit=enough), old)


def test_mixture_retires_or_preserves_conditionals() -> None:
    pytest.importorskip("numpy")
    pytest.importorskip("scipy.optimize")
    result = m.analyze(QUIET, F(1, 8))
    assert result["fee"] == 890
    base = result["baseline"]
    assert isinstance(base, dict)
    for mode in ("protected", "adverse_guard"):
        alternative = result[mode]
        assert isinstance(alternative, dict)
        assert alternative["value"] >= base["value"]
        if alternative["action"] == base["action"]:
            continue
        for k, c in enumerate(m.CELLS):
            row = alternative["cells"][c.key]
            old = base["cells"][c.key]
            if k in m.PASS:
                assert row["score_ticks"] >= old["score_ticks"] + old["mass_gap_ticks"]
            elif mode == "adverse_guard":
                assert row["score_ticks"] + row["mass_gap_ticks"] <= old["score_ticks"]
