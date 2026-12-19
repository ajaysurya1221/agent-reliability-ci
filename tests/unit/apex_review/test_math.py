"""Checks of the independent review: the rational oracle, the walker and the stored receipt."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from fractions import Fraction as F
from pathlib import Path
from random import Random
from typing import Any, cast

import pytest

from arci.schema import Verdict
from bench import apex_review_math as rm
from bench.slack_stop_state import State
from bench.sparse_arrays import Design
from bench.tuned.archive import read

RECEIPT = Path(rm.__file__).with_suffix(".json")
HOLD = Verdict.INCONCLUSIVE


class Peeking(State):
    """Raises the PASS stake once it has seen that gains outnumber losses in the round."""

    def step_pairs(self, pairs: Sequence[rm.Pair]) -> Verdict:
        gains = sum(a == 0 and b == 1 for a, b in pairs)
        losses = sum(a == 1 and b == 0 for a, b in pairs)
        if gains > losses:
            self.actions = (min(63, self.actions[0] + 8), self.actions[1])
        return super().step_pairs(pairs)


def peeking(n: int, m: int) -> State:
    return Peeking(rm.slack_stop.policy(n, m))


def plain(x: object) -> bool:
    """Integers, strings, booleans and decimals of at most twelve places."""
    if isinstance(x, dict):
        items = cast("dict[object, object]", x).items()
        return all(isinstance(k, str) and plain(v) for k, v in items)
    if isinstance(x, list):
        return all(plain(v) for v in cast("list[object]", x))
    if isinstance(x, float):
        return round(x, 12) == x
    return isinstance(x, (int, str))


def run(pair: rm.Pair, count: int) -> list[rm.Pair]:
    return [pair] * count


def test_factor_follows_the_protocol_formula() -> None:
    assert rm.factor(0, 2, 16, F(0), 0) == F(197, 196)
    assert rm.factor(0, 2, 16, F(0), -1) == F(3, 4)
    assert rm.factor(1, 2, 16, F(0), -1) == F(253, 204)
    assert rm.factor(1, 3, 32, F(1, 10), 1) == 1 - F(1, 2) * F(93, 100) / F(103, 100)
    assert rm.factor(0, 3, 63, F(0), -1) == rm.FLOOR
    for side in (0, 1):
        s = 1 - 2 * side
        for points in (2, 3):
            for units in (2, 17, 62):
                # At the cap of the protocol the least favourable label gives exactly 1/64.
                cap = s * (1 - s * F(points, 100)) * (F(63, units) - 1)
                assert rm.factor(side, points, units, cap, -s) == rm.FLOOR
                assert rm.factor(side, points, units, cap, 0) > rm.FLOOR
    assert {n: tuple(w / rm.GOAL for w in start) for n, start in rm.START.items()} == {
        100: (F(1, 40), F(1, 40)),
        200: (F(1, 72), F(1, 50)),
    }


def test_hidden_arms_are_completed_against_each_direction() -> None:
    assert rm.options((1, 0)) == (-1,)
    assert rm.options((None, 1)) == (0, 1)
    assert rm.options((1, None)) == (-1, 0)
    assert rm.options((None, None)) == (-1, 0, 1)
    bet = ([3, -1, -1, -1], 40, 16)
    pairs: list[rm.Pair] = [(None, 1), (1, None), (None, None), (1, 1)]
    for side, adverse in ((0, (0, -1, -1, 0)), (1, (1, 0, 1, 0))):
        check = rm.Check()
        rows = rm.table(side, 2, bet, 4, check)
        want = F(1)
        for v, d in zip(bet[0], adverse, strict=True):
            want *= rm.factor(side, 2, 16, F(v, 40), d)
        assert rm.settle(side, rows, pairs, check) == want
        assert check.counts["hidden_pairs"] == 3 and not check.bad
        latent: list[rm.Pair] = [(0, 1), (1, 1), (0, 0), (1, 1)]
        assert want <= rm.settle(side, rows, latent, check)


def test_monitor_follows_the_terminal_rule() -> None:
    hi, lo = F(41), F(1)
    quiet = run((1, 1), 100)
    eleven = run((None, 1), 11) + run((1, 1), 89)
    ten = run((None, 1), 10) + run((1, 1), 90)
    assert rm.Monitor(100).close(quiet, (hi, hi)) == (HOLD, True)
    assert rm.Monitor(100).close(quiet, (lo, hi)) == (Verdict.BLOCK, True)
    assert rm.Monitor(100).close(quiet, (hi, lo)) == (Verdict.PASS, True)
    assert rm.Monitor(100).close(quiet, (F(40), lo)) == (Verdict.PASS, True)
    assert rm.Monitor(100).close(quiet, (F(40) - F(1, 10**9), lo)) == (HOLD, False)
    # A sole BLOCK comes before the error rule. More than 5% of arms is strict.
    assert rm.Monitor(100).close(eleven, (lo, hi)) == (Verdict.BLOCK, True)
    assert rm.Monitor(100).close(eleven, (hi, lo)) == (Verdict.ERROR, True)
    assert rm.Monitor(100).close(ten, (hi, lo)) == (Verdict.PASS, True)
    flagged = rm.Monitor(100)
    for pairs in (quiet, quiet, eleven):
        assert flagged.close(pairs, (lo, lo)) == (HOLD, False)
    assert flagged.close(quiet, (hi, lo)) == (HOLD, True)
    # A 20-point move of the baseline between halves withholds a PASS. The limit is inclusive.
    for passes, verdict in ((80, HOLD), (81, Verdict.PASS)):
        moved = rm.Monitor(100)
        later = run((1, 1), passes) + run((0, 0), 100 - passes)
        for pairs in (quiet, quiet, run((1, 1), 80) + run((0, 0), 20)):
            moved.close(pairs, (lo, lo))
        assert moved.close(later, (hi, lo)) == (verdict, True)


def test_worlds_hit_their_means() -> None:
    rng = Random(rm.seed("test", "worlds"))
    seen: set[F] = set()
    for n, m in rm.DESIGNS:
        unit = n * m * rm.GRAIN // 100
        for kind in rm.KINDS:
            for _ in range(40):
                w = rm.world(kind, n, m, rng)
                assert len(w.weights) == n
                assert all(sum(r) == rm.GRAIN and min(r) >= 0 for r in w.weights)
                assert (w.hidden > 0) == (kind == "missing")
                seen.add(F(w.net, unit))
    assert seen == {F(-2), F(0), F(1, 2), F(1), F(2), F(4)}
    assert rm.null_sides(5, 5) == (True, True)
    assert rm.null_sides(6, 5) == (True, False) and rm.null_sides(4, 5) == (False, True)


@pytest.mark.parametrize(("n", "m"), rm.DESIGNS)
def test_exact_campaigns_agree_with_the_state(n: int, m: int) -> None:
    check = rm.Check()
    rng = Random(rm.seed("test", "exact", n, m))
    outcomes = [
        rm.campaign(n, m, rm.world(kind, n, m, rng), rng, check)
        for kind in rm.KINDS
        for _ in range(4)
    ]
    assert not check.bad and not check.failures
    assert rm.FLOOR <= check.least < 1 and check.peak < 1
    rounds = check.counts["rounds"]
    assert rounds >= len(outcomes)
    assert check.counts["wealth"] == check.counts["zero_sum"] == 2 * rounds
    assert check.counts["floor"] == check.counts["factors"] == 2 * n * rounds
    assert check.counts["null_product"] == check.counts["null_mean"] > 0
    assert check.counts["hidden_arms"] > 0 and check.counts["adverse_latent"] > 0
    assert check.counts["frozen"] == 2 * len(outcomes)
    assert set(outcomes) <= {"PASS", "BLOCK", "ERROR", "HELD_CROSSING", "RETIRED", "HORIZON"}


def test_a_wrong_bet_is_caught() -> None:
    n = 100
    check = rm.Check()
    rm.table(0, 2, ([1] + [0] * (n - 1), 100, 16), n, check)
    assert check.bad == {"zero_sum": 1}
    check = rm.Check()
    rm.table(0, 2, ([99 * (n - 1)] + [-99] * (n - 1), 100 * (n - 1), 32), n, check)
    assert check.bad == {"floor": 1} and check.least < 0
    check = rm.Check()
    rm.table(1, 3, ([0] * n, 1, 64), n, check)
    assert check.bad == {"stake": 1, "floor": 1}
    # A law below the margin is not a PASS null: its expected product exceeds one.
    check = rm.Check()
    rows = rm.table(0, 2, ([0] * n, 1, 16), n, check)
    rm.expectation(rows, [(10, 0)] * n, False, check)
    assert check.bad == {"null_mean": 1, "null_product": 1}
    check = rm.Check()
    rm.expectation(rows, [(20, 0)] * n, True, check)
    assert not check.bad and check.counts["null_product_one"] == 1
    rm.expectation(rows, [(40, 0)] * (n // 2) + [(0, 0)] * (n // 2), True, check)
    assert not check.bad and 0 < check.peak < 1
    assert not rm.agrees(F(1, 3), (2, 5)) and rm.agrees(F(2, 5), (4, 10))


def test_a_state_that_reads_the_round_first_is_caught(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rm.slack_stop, "state", peeking)
    rng = Random(rm.seed("test", "peeking"))
    gains = rm.World("complete", [(500, 100, 300, 100)] * 100, 0, 0)
    check = rm.Check()
    rm.fuzz(100, 2, gains, rng, check)
    # The bets read before the round look innocent. The wealth afterwards gives it away.
    assert check.bad["copy_wealth"] > 0 and not check.bad["copy_bets"]
    check = rm.Check()
    rm.campaign(100, 2, gains, rng, check)
    assert check.bad["wealth"] > 0


def test_every_law_sits_exactly_at_the_margin() -> None:
    np: Any = pytest.importorskip("numpy")
    dist = np.array([[300.0, 170, 150, 100, 60, 10], [300.0, 180, 155, 120, 70, 200]])
    for n, m in rm.DESIGNS:
        every = rm.natures(n, m)
        assert set(every) == {*rm.LAWS, *rm.ADVERSARIES}
        for w in every.values():
            for t in (0, 7):
                lose, win = rm.chances(w, t, dist)
                assert lose.shape == win.shape == (6, n)
                assert ((lose.astype(int) - win).sum(1) == n * m * rm.GRAIN // 100).all()
                assert lose.min() >= 0 and win.min() >= 0 and (lose + win).max() <= rm.GRAIN
        assert every["stalk"].choose(dist).tolist() == [0, 0, 1, 1, 2, 2]
        assert every["ladder"].choose(dist).tolist() == [0, 0, 1, 1, 2, 3]
        assert every["switch"].choose(dist).tolist() == [0, 0, 0, 0, 1, 1]
        assert every["burst"].choose(dist).tolist() == [1, 0, 0, 0, 0, 0]
        assert every["wide"].choose(dist).tolist() == [0] * 6
        # Exactly-margin deterministic losses: the same tasks lose and nothing else moves.
        certain = every["few_certain"]
        old, new = rm.fixed(certain, 3, rm.generator("test", "certain", n, m))
        k = n * m // 100
        assert (old & ~new).sum(2).tolist() == [[k] * rm.HORIZON] * 3 and not (new & ~old).any()
        # The bait moves its swaps by 3k + 1 tasks a round once a wealth is high.
        lose, _ = rm.chances(every["bait"], 2, dist)
        assert (lose[0] == every["swap_noise"].loss[0]).all()
        assert (lose[5] == np.roll(every["swap_noise"].loss[0], 2 * (3 * k + 1))).all()


def sound(np: Any, d: Design, old: Any, new: Any, trace: rm.Trace) -> None:
    """The released scorer agrees on the same rounds, and the trace is coherent."""
    released, _ = rm.slack_stop.score(d, old, new, 0)
    assert np.array_equal(released.verdict, trace.verdict)
    assert np.array_equal(released.launches, trace.launches)
    retired = trace.look > 0
    assert (trace.launches % 2 == 1).all() and trace.launches.max() <= 2 * rm.HORIZON + 1
    assert set(np.unique(trace.look).tolist()) <= {0, *rm.LOOKS}
    assert ((trace.distance <= 0) == trace.crossed).all()
    assert (trace.launches[retired] == 2 * trace.look[retired] + 1).all()
    assert not trace.crossed[:, retired].any()
    assert (trace.verdict[~trace.crossed[0] & ~trace.crossed[1]] == 0).all()
    assert (trace.slack >= -1e-12).all() and (trace.plain >= -1e-12).all()
    assert trace.peak <= 1e-12


def test_walker_matches_the_released_scorer_and_the_exact_state() -> None:
    np: Any = pytest.importorskip("numpy")
    rows = range(0, 240, 16)
    for (n, m), name in zip(rm.DESIGNS, ("wide", "swap_noise", "few_tenth", "high"), strict=True):
        every = rm.natures(n, m)
        rng = rm.generator("test", "walker", n, m)
        d = Design("test", n, m)
        old, new = rm.fixed(every[name], 240, rng)
        mean = (every[name].gain[0] - every[name].loss[0]) / rm.GRAIN
        trace = rm.walk(d, old, new, mean=mean)
        sound(np, d, old, new, trace)
        check = rm.Check()
        assert rm.confirm(d, old, new, trace, rows, check, mean) == 0 and check.drift < 1e-7
        # An adversary writes the rounds it plays into the arrays it is given.
        old, new = np.zeros_like(old), np.zeros_like(new)
        trace = rm.walk(d, old, new, nature=every["ladder"], rng=rng)
        sound(np, d, old, new, trace)
        played = old.any(2) | new.any(2)
        assert (played.sum(1) <= (trace.launches - 1) // 2).all() and played.any()
        check = rm.Check()
        assert rm.confirm(d, old, new, trace, rows, check, nature=every["ladder"]) == 0
        assert check.drift < 1e-7
        # A tampered trace does not pass for the exact state.
        trace.distance[0, 0] += 1e-3
        assert rm.confirm(d, old, new, trace, [0], rm.Check(), nature=every["ladder"]) == 1


def test_shared_prefixes_stop_alike() -> None:
    pytest.importorskip("numpy")
    check = rm.Check()
    rm.lookahead(100, 3, 4, check)
    assert not check.bad
    cuts = (rm.HORIZON - 1) * 6
    assert (
        check.counts["shared_prefix_released"] == check.counts["shared_prefix_walker"] == 4 * cuts
    )
    assert check.counts["fast_rows"] == 4 * (cuts + 1)
    assert check.counts["stopped_within_prefix_released"] > 0


def test_a_scorer_that_reads_ahead_is_caught(monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("numpy")
    real = rm.slack_stop.score

    def ahead(d: Design, old: Any, new: Any, checks: int = 1) -> tuple[Any, int]:
        result, audits = real(d, old, new, checks)
        told = old[:, -1].all(1) & ~new[:, -1].any(1) & (result.launches > 5)
        result.launches[told] = 5
        result.verdict[told] = 0
        return result, audits

    monkeypatch.setattr(rm.slack_stop, "score", ahead)
    check = rm.Check()
    rm.lookahead(100, 2, 3, check)
    assert check.bad["shared_prefix_released"] > 0 and check.bad["walker_agrees"] == 1
    assert not check.bad["shared_prefix_walker"]


def test_allowance_parts_add_up() -> None:
    np: Any = pytest.importorskip("numpy")
    n, m = 100, 2
    old = np.zeros((400, rm.HORIZON, n), bool)
    trace = rm.walk(
        Design("test", n, m),
        old,
        old.copy(),
        nature=rm.natures(n, m)["wide"],
        rng=rm.generator("test", "parts"),
    )
    sums: rm.Sums = defaultdict(float)
    rm.tally_trace(n, trace, sums)
    assert sums["campaigns"] == 400 and sum(sums[f"retired/{t}"] for t in rm.LOOKS) > 0
    for i, side in enumerate(rm.SIDES):
        row = rm.split(n, i, sums)
        assert row["allowance"] == 0.025
        assert abs(sum(row["parts"].values()) - row["total"]) < 4e-6
        assert abs(sum(row["retired_by_look"].values()) - row["parts"]["retired"]) < 5e-6
        gap = row["allowance"] - row["total"] - row["compensator"] - row["residual"]
        assert abs(gap) < 2e-6
        assert 0 <= row["compensator_with_zero_shifts"] <= row["compensator"]
        assert row["coin"] <= row["total"] + 1e-6
        assert row["parts"]["crossing"] == round(sums[f"{side}/crossings"] / 400, 6)
    below = rm.alternative(n, sums)
    added = (
        below["added_at_retirement"]
        + below["added_at_round_20"]
        + below["added_when_block_crossed"]
    )
    assert abs(below["most_added"] - added) < 4e-6
    assert (
        abs(sum(below["added_by_retirement_look"].values()) - below["added_at_retirement"]) < 5e-6
    )


def test_stress_cell_is_the_benchmark_cell() -> None:
    pytest.importorskip("numpy")
    from bench import margin_information as mi
    from bench import night_eval_cells as core
    from bench import night_stress as stress

    grid = {stress.stream_key(r): r for r in stress.grid({"cells": core.cells(100, 100)}, 100)}
    for source in rm.SOURCES:
        for n, m in rm.DESIGNS:
            for shape in rm.SHAPES:
                spec, data, mean = rm.stress_cell(source, n, m, shape)
                row = grid["primary", source, n, m, shape, "taskwise"]
                assert spec == {k: v for k, v in row.items() if k != "reps"}
                assert abs(float(mean.sum()) + n * float(F(spec["loss"]))) < 1e-9
                thin = F(*spec["thinning"])
                for j in (0, n // 2, n - 1):
                    discordant = int((data[:, 0, j] != data[:, 1, j]).sum())
                    both = int((data[:, 0, j] & data[:, 1, j]).sum())
                    lose, win, _, _ = mi.task_law(len(data), discordant, both, thin)
                    assert abs(float(win - lose) - float(mean[j])) < 1e-12


@pytest.fixture(scope="module")
def quick() -> dict[str, Any]:
    pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    return rm.report(rm.QUICK)


def test_quick_receipt_holds_together(quick: dict[str, Any]) -> None:
    assert quick["quick"] is True and quick["version"] == rm.VERSION
    assert quick["eligible_for_ci"] is False and quick["plan"] == rm.QUICK._asdict()
    sections = quick["sections"]
    assert list(sections) == list(rm.SECTIONS) and plain(quick)
    for section in sections.values():
        assert section["mismatches"] == 0 and not section["failures"]
    designs = len(rm.DESIGNS)
    assert F(sections["exact"]["least_factor"]) >= rm.FLOOR
    assert sections["exact"]["campaigns"] == designs * len(rm.KINDS) * rm.QUICK.exact
    assert len(sections["laws"]["rows"]) == designs * len(rm.LAWS)
    assert len(sections["adversaries"]["rows"]) == 2 * designs * len(rm.ADVERSARIES)
    assert len(sections["allowance"]["margin"]) == designs * len(rm.SOURCES)
    assert len(sections["allowance"]["below_margin"]) == 2 * designs * len(rm.SOURCES)
    for row in sections["laws"]["rows"]:
        assert row["campaigns"] == rm.QUICK.laws
        if row["law"] == "few_certain":
            assert row["pass_crossings"] == row["block_crossings"] == 0
    for row in sections["allowance"]["margin"]:
        for side in rm.SIDES:
            assert abs(sum(row[side]["parts"].values()) - row[side]["total"]) < 4e-6
    for name in ("laws", "adversaries", "allowance"):
        assert sections[name]["checks"]["walker_agrees"] > 0
        assert sections[name]["checks"]["walker_exact"] > 0
        assert sections[name]["largest_walker_drift"] < 1e-7
    assert sections["laws"]["largest_log_rho"] <= 1e-12
    assert sections["adversaries"]["largest_log_rho"] <= 1e-12
    halves = [
        quick
        | dict(sections={k: v for k, v in sections.items() if (k in ("exact", "laws")) == flag})
        for flag in (False, True)
    ]
    assert rm.join(halves) == quick
    with pytest.raises(ValueError, match="twice"):
        rm.join([halves[0], halves[0]])
    with pytest.raises(ValueError, match="different"):
        rm.join([halves[0], halves[1] | dict(quick=False)])


def test_cli_writes_a_fresh_receipt_once(tmp_path: Path) -> None:
    out = tmp_path / "receipt.json"
    rm.main(["--quick", "--only", "exact", "--out", str(out)])
    doc = read(out)
    assert list(doc["sections"]) == ["exact"] and "quick_integers_sha256" not in doc
    assert doc["sections"]["exact"]["mismatches"] == 0 and plain(doc)
    with pytest.raises(SystemExit, match="overwrite"):
        rm.main(["--quick", "--only", "exact", "--out", str(out)])
    with pytest.raises(ValueError, match="section"):
        rm.report(rm.QUICK, ["exact", "exact"])
    assert rm.integers(dict(a=[1, 2.5, True, "x", dict(b=3)])) == [("/a/0", 1), ("/a/4/b", 3)]


def test_stored_receipt_is_coherent() -> None:
    stored = read(RECEIPT)
    assert stored["version"] == rm.VERSION and stored["domain"] == rm.DOMAIN
    assert stored["quick"] is False and stored["eligible_for_ci"] is False
    assert stored["plan"] == rm.FULL._asdict() and plain(stored)
    assert stored["policy"] == {
        f"{n}:{m}": rm.slack_stop.policy(n, m).digest for n, m in rm.DESIGNS
    }
    sections = stored["sections"]
    assert set(sections) == set(rm.SECTIONS)
    for section in sections.values():
        assert section["mismatches"] == 0
        assert not section["failures"] and not section["mismatch_kinds"]
    designs = len(rm.DESIGNS)

    exact = sections["exact"]
    checks = exact["checks"]
    assert exact["campaigns"] == designs * len(rm.KINDS) * rm.FULL.exact == checks["cap"]
    assert F(exact["least_factor"]) == rm.FLOOR and checks["pinned"] > 0
    assert 0 < exact["largest_null_product_below_one"] < 1
    assert checks["wealth"] == checks["zero_sum"] == checks["stake"] == 2 * checks["rounds"]
    assert checks["floor"] == checks["factors"] > 10**7
    assert checks["verdict"] == checks["crossing"] == checks["rounds"]
    assert checks["first_crossing"] + checks["retirement"] == exact["campaigns"]
    assert checks["null_product"] == checks["null_mean"] > checks["margin_mean"] > 0
    assert checks["hidden_arms"] > 0 and checks["adverse_latent"] > 0
    assert {k for r in exact["rows"] for k in r["outcomes"]} == {
        "PASS",
        "BLOCK",
        "ERROR",
        "HELD_CROSSING",
        "RETIRED",
        "HORIZON",
    }

    fuzz = sections["predictability"]["checks"]
    copies = len(sections["predictability"]["next_rounds"])
    assert (
        fuzz["copy_bets"] == copies * fuzz["prefixes"]
        and fuzz["copy_wealth"] == 2 * fuzz["copy_bets"]
    )
    assert fuzz["replay_bets"] == fuzz["untouched"] == fuzz["repeatable"] == fuzz["prefixes"]
    assert fuzz["replay_stop"] == designs * len(rm.KINDS) * rm.FULL.fuzz
    shared = designs * (rm.HORIZON - 1) * 6 * rm.FULL.bases
    assert fuzz["shared_prefix_released"] == fuzz["shared_prefix_walker"] == shared
    assert fuzz["stopped_within_prefix_released"] == fuzz["stopped_within_prefix_walker"] > 0

    for name, rows in (
        ("laws", designs * len(rm.LAWS)),
        ("adversaries", 2 * designs * len(rm.ADVERSARIES)),
    ):
        section = sections[name]
        assert len(section["rows"]) == rows
        assert section["rates_above_bound"] == 0
        assert section["largest_log_rho"] <= 1e-12
        # No sample holds more wealth than a supermartingale allows. A shortfall beyond
        # 3.5 standard errors occurs only under the law with the heaviest tail.
        assert section["lowest_residual_in_standard_errors"] > -3
        assert section["highest_residual_in_standard_errors"] < 5
        assert section["largest_walker_drift"] < 1e-7
        assert (
            section["checks"]["walker_agrees"]
            == rows // (1 + (name == "adversaries")) * rm.FULL.compared
        )
        for row in section["rows"]:
            walked = "wealth" in row
            assert row["campaigns"] == (rm.FULL.laws if walked else rm.FULL.duels)
            bounds = [str(w / rm.GOAL) for w in rm.START[row["n"]]]
            for kind, bound in zip(("false_pass", "false_block"), bounds, strict=True):
                r = row[kind]
                assert r["bound"] == bound and r["rate"] == round(r["events"] / row["campaigns"], 6)
                assert r["rate"] <= r["upper"] <= r["joint_upper"]
                assert r["upper_within"] == (r["upper"] <= float(F(bound)))
                # Every rate measured on 100,000 campaigns is below its bound beyond chance.
                assert r["joint_upper_within"] or not walked
            assert row["pass_crossings"] >= row["false_pass"]["events"]
            assert row["block_crossings"] >= row["false_block"]["events"]
            if row.get("law") == "few_certain":
                assert row["pass_crossings"] == row["block_crossings"] == 0
            if walked:
                for side in rm.SIDES:
                    w = row["wealth"][side]
                    gap = w["allowance"] - w["total"] - w["compensator"] - w["residual"]
                    assert abs(gap) < 2e-6 and w["compensator"] >= 0
                    short = w["residual"] > 3.5 * w["residual_se"] + 2e-6
                    assert not short or row.get("law") == "wild"
    audit = sections["adversaries"]
    assert F(audit["rational_audit"]["least_factor"]) >= rm.FLOOR
    assert audit["checks"]["null_product"] == audit["checks"]["margin_mean"] > 0
    assert audit["checks"]["wealth"] == audit["checks"]["zero_sum"]

    allowance = sections["allowance"]
    assert len(allowance["margin"]) == designs * len(rm.SOURCES)
    assert len(allowance["below_margin"]) == 2 * designs * len(rm.SOURCES)
    assert allowance["largest_residual_in_standard_errors"] < 3
    assert (
        allowance["lowest_residual_in_standard_errors"]
        < 0
        < allowance["highest_residual_in_standard_errors"]
    )
    assert allowance["checks"]["walker_agrees"] == 3 * designs * len(rm.SOURCES) * rm.FULL.compared
    for row in allowance["margin"]:
        assert row["campaigns"] == rm.FULL.cells and row["shape"] == "uniform_m"
        assert row["largest_log_rho"] <= 1e-12
        for i, side in enumerate(rm.SIDES):
            x = row[side]
            assert x["allowance"] == round(float(rm.START[row["n"]][i] / rm.GOAL), 6)
            assert abs(sum(x["parts"].values()) - x["total"]) < 4e-6
            assert abs(sum(x["retired_by_look"].values()) - x["parts"]["retired"]) < 5e-6
            assert abs(x["residual"]) < 4 * x["residual_se"]
            assert 0 <= x["compensator_with_zero_shifts"] <= x["compensator"]
            # A committed coin keeps the bound: its error is E[min(1, W/40)] at the stop.
            assert x["verdict_rate"] <= x["coin"] < x["allowance"]
    for row in allowance["below_margin"]:
        assert row["campaigns"] == rm.FULL.cells and row["shape"] in ("near_below", "half_m")
        assert row["correct"] <= row["pass_crossing"] <= row["coin"]
        assert abs(row["most_added"] - (row["coin"] - row["pass_crossing"])) < 2e-6
        assert row["block_coin"] < row["block_allowance"]


def test_stored_receipt_matches_this_code(quick: dict[str, Any]) -> None:
    assert rm.fingerprint(quick) == read(RECEIPT)["quick_integers_sha256"]
