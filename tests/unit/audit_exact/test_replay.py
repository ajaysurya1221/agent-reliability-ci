"""Synthetic panels and independent released-kernel parity checks."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction as F
from itertools import product
from math import prod

import pytest

from arci.suite_stats import SuiteRule, scored_wealth
from bench.audit_exact.replay import DEFAULT, Design, Method, Round, Session, lower_change
from bench.audit_exact.terminal import simplex_pvalue

PILOT = F(1, 5)
METHODS: tuple[Method, ...] = ("released", "c1", "c2", "terminal", "hinge", "simplex")


def test_registration_and_malformed_panel_refusal() -> None:
    d = Design(2, 2, F(1, 20), PILOT, "terminal")
    assert len({replace(d, method=m).digest for m in METHODS}) == len(METHODS)
    assert d.digest != replace(d, pilot=F(1, 4)).digest
    assert d.digest != replace(d, margin=F(1, 10)).digest
    with pytest.raises(ValueError):
        replace(d, tasks=True)
    with pytest.raises(ValueError):
        replace(d, rounds=0)
    with pytest.raises(ValueError):
        replace(d, margin=F(1))
    with pytest.raises(ValueError):
        replace(d, pilot=F(-1))
    with pytest.raises(ValueError):
        replace(d, max_errors=-1)
    a, b = Round(1, (0, 0)), Round(2, (0, 0))
    for bad in (
        (a,),
        (a, b, b),
        (b, a),
        (a, a),
        (a, Round(2, (1,))),
        (a, Round(2, (True, 0))),
        (a, Round(2, (-2, 0))),
    ):
        session = Session(d)
        with pytest.raises(ValueError):
            session.finish(bad)
        with pytest.raises(RuntimeError):
            session.finish((a, b))


@pytest.mark.parametrize("method", ["terminal", "hinge", "simplex"])
def test_one_read_no_partial_look_or_rescoring(method: Method) -> None:
    plan = Design(12, 2, F(1, 20), PILOT, method)
    panel = (Round(1, (1,) * 12), Round(2, (-1,) * 12))
    session = Session(plan)
    result = session.finish(panel)
    assert len(result.looks) == 1 and result.last.round == 2
    assert not (result.eligible_for_ci or result.qualified or result.live_authorized)
    assert result.last.label == "INCONCLUSIVE"
    if method == "simplex":
        assert result.last.pass_hit and result.last.block_hit
    else:
        assert not result.last.pass_hit and not result.last.block_hit
    with pytest.raises(RuntimeError):
        session.finish(panel)
    with pytest.raises(ValueError):
        lower_change(plan, panel)
    with pytest.raises(ValueError):
        Session(plan).finish(panel[:1])


def test_strict_at_unattainable_terminal_cutoff() -> None:
    # At the BLOCK boundary six all-losses have probability 0.6^6 > 1/40.
    plan = Design(6, 1, F(1, 5), PILOT, "hinge")
    result = Session(plan).finish((Round(1, (-1,) * 6),))
    assert not result.last.block_hit


def test_simplex_merges_round_increments_not_running_wealth() -> None:
    d = Design(2, 3, F(1, 10), PILOT, "simplex")
    panel = (Round(1, (1, 1)), Round(2, (-1, 0)), Round(3, (1, 0)))
    q = d.stake(PILOT)
    a = 1 + q * (1 + d.margin) / (1 - d.margin)
    b = 1 + q * d.margin / (1 - d.margin)
    target = simplex_pvalue((a * a, (1 - q) * b, a * b))
    observed = Session(d).finish(panel).last
    assert observed.pass_value == target
    assert observed.pass_value != simplex_pvalue(
        (a * a, a * a * (1 - q) * b, a**3 * (1 - q) * b * b)
    )


def test_directional_missingness_and_precedence() -> None:
    complete = (Round(1, (-1, 1, 1)), Round(2, (1, -1, 0)))
    masked = (Round(1, (None, 1, 1)), Round(2, (1, None, 0)))
    for method in METHODS:
        d = Design(3, 2, F(1, 20), PILOT, method, max_errors=2)
        full = Session(d).finish(complete).last
        worst = Session(d).finish(masked).last
        # Missing labels are counted as discordances in C2. These two
        # masks replace discordances, leaving that stake history identical.
        if method == "simplex":
            assert worst.pass_value >= full.pass_value
            assert worst.block_value >= full.block_value
        else:
            assert worst.pass_value <= full.pass_value
            assert worst.block_value <= full.block_value
        assert Session(replace(d, max_errors=1)).finish(masked).last.label == "ERROR"
    failed = Design(20, 1, F(1, 20), PILOT, "released")
    row = Round(1, (1,) * 19 + (None,))
    look = Session(failed).finish((row,)).last
    assert look.pass_hit and look.label == "ERROR"
    with pytest.raises(ValueError):
        lower_change(failed, (row,))


def test_released_matches_standalone_exact_kernel() -> None:
    d = Design(2, 2, F(1, 20), PILOT, "released", max_errors=4)
    rule = SuiteRule(F(1, 20), d.margin, DEFAULT, d.tasks, d.rounds, d.max_errors)
    for xs in product((-1, 0, 1, None), repeat=4):
        panel = (Round(1, xs[:2]), Round(2, xs[2:]))
        for look in Session(d).finish(panel).looks:
            ys = xs[: look.round * d.tasks]
            expected = scored_wealth(ys.count(-1), ys.count(0), ys.count(1), ys.count(None), rule)
            assert (look.pass_value, look.block_value) == expected


def test_c1_uses_only_design_and_c2_prefix_is_predictable() -> None:
    d = Design(20, 4, F(1, 20), F(1, 2), "c2")
    tied = (0,) * 20
    noisy = (-1, 1) * 10
    low = (Round(1, tied), Round(2, noisy), Round(3, noisy), Round(4, noisy))
    high = (Round(1, noisy), *low[1:])
    changed = (low[0], Round(2, tied), *low[2:])

    def qs(panel: tuple[Round, ...]) -> list[F]:
        return [look.stakes[0] for look in Session(d).finish(panel).looks]

    assert qs(low)[0] == qs(high)[0]
    assert qs(low)[1] > qs(high)[1]
    assert qs(low)[:2] == qs(changed)[:2]
    assert qs(low)[2] != qs(changed)[2]
    fixed = replace(d, method="c1")
    assert all(
        look.stakes == (fixed.stake(fixed.pilot),) for look in Session(fixed).finish(low).looks
    )
    assert fixed.stake(fixed.pilot) != replace(fixed, rounds=5).stake(fixed.pilot)
    assert fixed.stake(fixed.pilot) != replace(fixed, margin=F(1, 5)).stake(fixed.pilot)


@pytest.mark.parametrize("method", ["released", "c1", "c2"])
def test_inversion_matches_exhaustive_candidate_grid(method: Method) -> None:
    d = Design(10, 4, F(1, 17), F(1, 2), method, max_errors=1)
    panel = (
        Round(1, (0,) * 10),
        Round(2, (-1, 1) * 5),
        Round(3, (1,) * 9 + (None,)),
        Round(4, (-1,) * 10),
    )
    looks = Session(d).finish(panel).looks

    def max_pass(t: F) -> F:
        paths = [F(1)] * len(looks[0].stakes)
        largest = F(1)
        for row, look in zip(panel, looks, strict=False):
            for j, q in enumerate(look.stakes):
                paths[j] *= prod(
                    1 + q * ((value if value is not None else -1) - t) / (1 + t)
                    for value in row.differences
                )
            largest = max(largest, sum(paths, F(0)) / len(paths))
        return largest

    grid = [F(j, 23) for j in range(-22, 23)] + [-d.margin]
    expected = max([F(-1), *(t for t in grid if max_pass(t) >= 40)])
    assert lower_change(d, panel, denominator=23) == expected
    with pytest.raises(ValueError):
        lower_change(d, panel, denominator=0)


def test_no_grid_claim_on_all_losses_and_no_stop_leakage() -> None:
    d = Design(20, 2, F(1, 10), F(1, 2), "released")
    bad = Round(1, (-1,) * 20)
    assert lower_change(d, (bad, Round(2, (1,) * 20))) == -1
    good = Round(1, (1,) * 20)
    assert Session(d).finish((good, Round(2, (-1,) * 20))).last.round == 1
    assert lower_change(d, (good, Round(2, (-1,) * 20))) == lower_change(
        d, (good, Round(2, (1,) * 20))
    )
