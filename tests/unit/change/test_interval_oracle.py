"""Record 0030, acceptance item 6: an oracle ported from the study code, independent of src.

The reference below is a port of `plan/exec/v2/study/gate-1/core.py` (branch `study/gate-1`)
for one stake: its `stake_unit`, `crossed`, `log_wealth`, `endpoints` and the verdict loop of
`evaluate`. It uses plain integers and fractions and imports nothing from the product. The
errored-pair step (record 0030, "Errored pairs") is added on top: d = +1 on the BLOCK side and
d = -1 on the PASS side.
"""

from __future__ import annotations

import math
from fractions import Fraction
from random import Random
from typing import Literal

import pytest

from arci import change_interval as ci
from arci.schema import Verdict

Side = Literal["block", "pass"]
Round = tuple[int, int, int, int]  # losses, ties, gains, errored pairs of one round

# Constants of the study code (gate0.GRID, gate0.BAR, core.UNIT, core.CAP, core.HORIZON).
O_GRID = 200
O_BAR = 40
O_UNIT = 64
O_CAP = 32
O_HORIZON = 37


def o_stake_unit(n: int, planned: int) -> int:
    """core.stake_unit with num = den = 1."""
    limit = O_HORIZON * O_UNIT * O_UNIT
    return max(1, min(O_CAP, math.isqrt(limit // (n * planned))))


def o_crossed(a: int, side: Side, j: int, minus: int, zero: int, plus: int) -> bool:
    """core.crossed for the single stake a/64: full integers, no shortcut."""
    if not -O_GRID < j < O_GRID:
        raise ValueError("margin outside the grid")
    pairs = minus + zero + plus
    scale = O_UNIT * (O_GRID + j if side == "block" else O_GRID - j)
    if side == "block":
        lose, same, win = scale + a * (O_GRID - j), scale - a * j, scale - a * (O_GRID + j)
    else:
        lose, same, win = scale - a * (O_GRID - j), scale + a * j, scale + a * (O_GRID + j)
    return lose**minus * same**zero * win**plus >= O_BAR * scale**pairs


def o_wealth(a: int, side: Side, j: int, minus: int, zero: int, plus: int) -> Fraction:
    """The wealth as a fraction, straight from the table of record 0030."""
    q, m = Fraction(a, O_UNIT), Fraction(j, O_GRID)
    wealth = Fraction(1)
    for d, count in ((-1, minus), (0, zero), (1, plus)):
        factor = 1 - q * (d + m) / (1 + m) if side == "block" else 1 + q * (d + m) / (1 - m)
        wealth *= factor**count
    return wealth


def o_log_wealth(a: int, side: Side, j: int, minus: int, zero: int, plus: int) -> float:
    """core.log_wealth: a floating-point guess of where the exact search starts."""
    m = j / O_GRID
    q = a / O_UNIT
    if side == "block":
        lose, same, win = 1 - q * (m - 1) / (1 + m), 1 - q * m / (1 + m), 1 - q
    else:
        lose, same, win = 1 - q, 1 + q * m / (1 - m), 1 + q * (1 + m) / (1 - m)
    return minus * math.log(lose) + zero * math.log(same) + plus * math.log(win)


def o_endpoints(a: int, minus: int, zero: int, plus: int) -> tuple[int, int]:
    """core.endpoints: (lo, hi), with -200 and 200 when no margin has crossed."""
    bar = math.log(O_BAR)
    low, high = -O_GRID, O_GRID - 1
    while low < high:
        mid = (low + high + 1) // 2
        if o_log_wealth(a, "block", mid, minus, zero, plus) >= bar:
            low = mid
        else:
            high = mid - 1
    lo = low
    while lo > -O_GRID and not o_crossed(a, "block", lo, minus, zero, plus):
        lo -= 1
    while lo < O_GRID - 1 and o_crossed(a, "block", lo + 1, minus, zero, plus):
        lo += 1

    low, high = -O_GRID + 1, O_GRID
    while low < high:
        mid = (low + high) // 2
        if o_log_wealth(a, "pass", mid, minus, zero, plus) >= bar:
            high = mid
        else:
            low = mid + 1
    hi = low
    while hi < O_GRID and not o_crossed(a, "pass", hi, minus, zero, plus):
        hi += 1
    while hi > -O_GRID + 1 and o_crossed(a, "pass", hi - 1, minus, zero, plus):
        hi -= 1
    return lo, hi


def o_limits(a: int, minus: int, zero: int, plus: int, errored: int) -> tuple[int, int]:
    """One look with errored pairs: least favourable to each side's claim."""
    lo, _ = o_endpoints(a, minus, zero, plus + errored)
    _, hi = o_endpoints(a, minus + errored, zero, plus)
    return lo, hi


def o_scan(a: int, minus: int, zero: int, plus: int, errored: int) -> tuple[int, int]:
    """The same limits by a scan of all 399 margins."""
    block = [j for j in range(-199, 200) if o_crossed(a, "block", j, minus, zero, plus + errored)]
    passed = [j for j in range(-199, 200) if o_crossed(a, "pass", j, minus + errored, zero, plus)]
    return (max(block) if block else -O_GRID, min(passed) if passed else O_GRID)


Row = tuple[int, int, int, int, int, int, int, int, int, str]


def o_campaign(
    tasks: int, planned: int, tau_j: int, delta_j: int, max_errored: int, rounds: list[Round]
) -> list[Row]:
    """The verdict loop of core.evaluate for one stake, with the ERROR step of record 0030.

    A row is (round, errored so far, losses, ties, gains, lo_now, hi_now, lo, hi, verdict).
    The first decision stands; the running limits go on.
    """
    a = o_stake_unit(tasks, planned)
    minus = zero = plus = errored = 0
    lo, hi = -O_GRID, O_GRID
    verdict = "INCONCLUSIVE"
    rows: list[Row] = []
    for index, (lost, tied, won, failed) in enumerate(rounds, start=1):
        assert lost + tied + won + failed == tasks
        minus, zero, plus, errored = minus + lost, zero + tied, plus + won, errored + failed
        lo_now, hi_now = o_limits(a, minus, zero, plus, errored)
        lo, hi = max(lo, lo_now), min(hi, hi_now)
        if verdict == "INCONCLUSIVE":
            if errored > max_errored:
                verdict = "ERROR"
            elif lo >= tau_j:
                verdict = "BLOCK"
            elif hi <= delta_j:
                verdict = "PASS"
        rows.append((index, errored, minus, zero, plus, lo_now, hi_now, lo, hi, verdict))
    return rows


def product_campaign(
    tasks: int, planned: int, tau_j: int, delta_j: int, rounds: list[Round]
) -> tuple[ci.IntervalRule, list[Row]]:
    rule = ci.build_rule(
        "oracle",
        [f"t{i:05d}" for i in range(tasks)],
        planned,
        block_above=str(Fraction(tau_j, 200)),
        pass_below=str(Fraction(delta_j, 200)),
    )
    state = ci.IntervalState(rule)
    rows: list[Row] = []
    for lost, tied, won, failed in rounds:
        look = state.advance(lost, tied, won, failed)
        rows.append(
            (
                look.round,
                look.errored_pairs,
                look.losses,
                look.ties,
                look.gains,
                look.lo_now,
                look.hi_now,
                look.lo,
                look.hi,
                look.verdict.value,
            )
        )
    return rule, rows


def split(rng: Random, tasks: int, weights: tuple[float, float, float, float]) -> Round:
    counts = [0, 0, 0, 0]
    for kind in rng.choices(range(4), weights=weights, k=tasks):
        counts[kind] += 1
    return (counts[0], counts[1], counts[2], counts[3])


# --- the reference itself -------------------------------------------------------------------


def test_reference_integers_equal_reference_fractions() -> None:
    rng = Random(30_001)
    for _ in range(600):
        a = rng.choice((1, 2, 7, 17, 24, 31, 32))
        j = rng.choice((-199, -198, -1, 0, 1, 4, 10, 198, 199, rng.randint(-199, 199)))
        minus, zero, plus = (rng.randint(0, 40) for _ in range(3))
        for side in ("block", "pass"):
            exact = o_wealth(a, side, j, minus, zero, plus) >= O_BAR
            assert o_crossed(a, side, j, minus, zero, plus) is exact


def test_reference_endpoints_equal_reference_scan() -> None:
    rng = Random(30_002)
    for _ in range(60):
        a = rng.choice((1, 7, 24, 32))
        minus, zero, plus, errored = (rng.randint(0, 120) for _ in range(4))
        assert o_limits(a, minus, zero, plus, errored) == o_scan(a, minus, zero, plus, errored)


# --- constants and the stake ----------------------------------------------------------------


def test_constants() -> None:
    assert (ci.GRID, ci.THRESHOLD, ci.NO_LOWER, ci.NO_UPPER) == (O_GRID, O_BAR, -O_GRID, O_GRID)


def test_stake_unit_agrees_everywhere_small_and_at_random() -> None:
    for tasks in range(1, 130):
        for planned in range(1, 40):
            assert ci.stake_unit(tasks, planned) == o_stake_unit(tasks, planned)
    rng = Random(30_003)
    for _ in range(3000):
        tasks, planned = rng.randint(1, 100_000), rng.randint(1, 100_000)
        assert ci.stake_unit(tasks, planned) == o_stake_unit(tasks, planned)
    # The values the record states, and both ends of the range.
    assert [ci.stake_unit(*plan) for plan in ((500, 5), (50, 5), (500, 1))] == [7, 24, 17]
    assert ci.stake_unit(1, 1) == 32 and ci.stake_unit(100_000, 1) == 1
    # a is the largest integer in 1..32 with a^2 N K <= 37 * 4096, or 1.
    for tasks, planned in ((1, 148), (1, 149), (37, 4), (37, 5), (148, 1024), (148, 1025)):
        a = ci.stake_unit(tasks, planned)
        fits = [b for b in range(1, 33) if b * b * tasks * planned <= 37 * 4096]
        assert a == (max(fits) if fits else 1)


# --- crossed --------------------------------------------------------------------------------

HAND_COUNTS: tuple[tuple[int, int, int], ...] = (
    (0, 0, 0),
    (1, 0, 0),
    (0, 1, 0),
    (0, 0, 1),
    (5, 0, 0),
    (6, 0, 0),
    (0, 0, 5),
    (0, 0, 6),
    (0, 143, 0),
    (0, 142, 0),
    (250, 0, 0),
    (0, 250, 0),
    (0, 0, 250),
    (30, 190, 30),
    (40, 190, 20),
    (20, 190, 40),
    (3, 1, 2),
    (1000, 0, 1000),
    (0, 2500, 0),
)
HAND_MARGINS = (-199, -198, -100, -11, -10, -4, -1, 0, 1, 4, 5, 10, 11, 100, 198, 199)


@pytest.mark.parametrize("a", [1, 2, 7, 17, 24, 31, 32])
def test_crossed_agrees_on_hand_made_counts(a: int) -> None:
    for minus, zero, plus in HAND_COUNTS:
        for j in HAND_MARGINS:
            for side in ("block", "pass"):
                want = o_crossed(a, side, j, minus, zero, plus)
                assert ci.crossed(side, j, a, minus, zero, plus) is want, (
                    side,
                    j,
                    a,
                    minus,
                    zero,
                    plus,
                )


def test_crossed_agrees_with_fractions_on_small_hand_made_counts() -> None:
    for a in (1, 24, 32):
        for minus, zero, plus in (*HAND_COUNTS[:10], (3, 1, 2), (30, 19, 30)):
            for j in HAND_MARGINS:
                for side in ("block", "pass"):
                    want = o_wealth(a, side, j, minus, zero, plus) >= O_BAR
                    assert ci.crossed(side, j, a, minus, zero, plus) is want


def test_crossed_agrees_on_seeded_random_counts() -> None:
    rng = Random(30_004)
    seen = {True: 0, False: 0}
    for _ in range(4000):
        a = rng.choice((1, 32, rng.randint(1, 32)))
        j = rng.choice((-199, 199, rng.randint(-199, 199), rng.randint(-20, 20)))
        top = rng.choice((3, 30, 300, 1500))
        minus, zero, plus = (rng.choice((0, rng.randint(0, top))) for _ in range(3))
        for side in ("block", "pass"):
            want = o_crossed(a, side, j, minus, zero, plus)
            seen[want] += 1
            assert ci.crossed(side, j, a, minus, zero, plus) is want, (
                side,
                j,
                a,
                minus,
                zero,
                plus,
            )
    assert min(seen.values()) > 500  # both answers are exercised


def test_crossed_agrees_one_pair_either_side_of_the_threshold() -> None:
    """For each stake and margin, the count at which the wealth first reaches 40 and the one
    before it. This is where a truncated product is most likely to be wrong."""
    checked = 0
    for a in (1, 7, 24, 32):
        for j in (-199, -150, -40, -4, 0, 4, 10, 40, 150, 199):
            for side in ("block", "pass"):
                for kind in range(3):
                    scale = O_UNIT * (O_GRID + j if side == "block" else O_GRID - j)
                    if side == "block":
                        tops = (scale + a * (200 - j), scale - a * j, scale - a * (200 + j))
                    else:
                        tops = (scale - a * (200 - j), scale + a * j, scale + a * (200 + j))
                    if tops[kind] <= scale:
                        continue  # this outcome never raises the wealth
                    first = math.ceil(math.log(O_BAR) / math.log(tops[kind] / scale))
                    if first > 20_000:
                        continue
                    for n in range(max(0, first - 2), first + 3):
                        counts = [0, 0, 0]
                        counts[kind] = n
                        want = o_crossed(a, side, j, counts[0], counts[1], counts[2])
                        got = ci.crossed(side, j, a, counts[0], counts[1], counts[2])
                        assert got is want, (side, j, a, counts)
                        checked += 1
    assert checked > 300


def test_crossed_refuses_what_the_reference_refuses() -> None:
    for j in (-200, 200, -201, 1000):
        with pytest.raises(ValueError):
            o_crossed(8, "block", j, 1, 1, 1)
        for side in ("block", "pass"):
            with pytest.raises(ValueError):
                ci.crossed(side, j, 8, 1, 1, 1)
    for a in (0, 33, -1):
        with pytest.raises(ValueError):
            ci.crossed("block", 0, a, 1, 1, 1)
    for counts in ((-1, 0, 0), (0, -1, 0), (0, 0, -1)):
        with pytest.raises(ValueError):
            ci.crossed("pass", 0, 8, *counts)


# --- limits ---------------------------------------------------------------------------------

HAND_LOOKS: tuple[tuple[int, int, int, int], ...] = (
    (0, 0, 0, 0),
    (0, 0, 0, 7),
    (1, 0, 0, 0),
    (0, 1, 0, 0),
    (0, 0, 1, 0),
    (0, 5, 0, 0),
    (50, 0, 0, 0),
    (0, 50, 0, 0),
    (0, 0, 50, 0),
    (250, 0, 0, 0),
    (0, 250, 0, 0),
    (0, 0, 250, 0),
    (0, 0, 0, 250),
    (30, 190, 30, 0),
    (30, 187, 30, 3),
    (45, 190, 15, 0),
    (15, 190, 45, 0),
    (0, 248, 0, 2),
    (0, 247, 0, 3),
    (120, 10, 120, 0),
    (400, 1700, 380, 20),
)


@pytest.mark.parametrize("a", [1, 7, 24, 32])
def test_limits_agree_on_hand_made_looks(a: int) -> None:
    for minus, zero, plus, errored in HAND_LOOKS:
        want = o_limits(a, minus, zero, plus, errored)
        assert ci.limits(a, minus, zero, plus, errored) == want, (a, minus, zero, plus, errored)
        if errored == 0:
            assert ci.limits(a, minus, zero, plus) == want


def test_limits_hand_values() -> None:
    # No pair, or only errored pairs: neither end has a limit.
    for a in (1, 24, 32):
        assert ci.limits(a, 0, 0, 0) == (ci.NO_LOWER, ci.NO_UPPER)
        assert ci.limits(a, 0, 0, 0, 500) == (ci.NO_LOWER, ci.NO_UPPER)
    # All ties at the default pass margin: 1 + a/1216 per pair. At the cap a = 32 that takes
    # 143 pairs; at a = 24, the stake of 50 tasks and five rounds, 189 pairs (so round 4).
    assert (1 + Fraction(32, 1216)) ** 142 < 40 <= (1 + Fraction(32, 1216)) ** 143
    assert (1 + Fraction(24, 1216)) ** 188 < 40 <= (1 + Fraction(24, 1216)) ** 189
    for a, pairs in ((32, 143), (24, 189)):
        assert ci.limits(a, 0, pairs - 1, 0)[1] > 10
        assert ci.limits(a, 0, pairs, 0)[1] <= 10
        assert o_limits(a, 0, pairs - 1, 0, 0)[1] > 10 >= o_limits(a, 0, pairs, 0, 0)[1]
    # Symmetry of the two sides: swapping losses and gains mirrors the interval.
    for minus, zero, plus in ((30, 190, 30), (45, 190, 15), (3, 0, 9), (0, 77, 5)):
        lo, hi = ci.limits(24, minus, zero, plus)
        assert ci.limits(24, plus, zero, minus) == (-hi, -lo)


def test_limits_agree_with_a_scan_on_seeded_random_looks() -> None:
    rng = Random(30_005)
    for _ in range(120):
        a = rng.choice((1, 32, rng.randint(1, 32)))
        top = rng.choice((2, 20, 200))
        minus, zero, plus, errored = (rng.choice((0, rng.randint(0, top))) for _ in range(4))
        want = o_scan(a, minus, zero, plus, errored)
        assert ci.limits(a, minus, zero, plus, errored) == want, (a, minus, zero, plus, errored)


def test_limits_agree_on_seeded_random_looks() -> None:
    rng = Random(30_006)
    missing = 0
    for _ in range(1500):
        a = rng.choice((1, 32, rng.randint(1, 32)))
        top = rng.choice((2, 20, 200, 2000))
        minus, zero, plus = (rng.choice((0, rng.randint(0, top))) for _ in range(3))
        errored = rng.choice((0, 0, rng.randint(0, 5), rng.randint(0, top)))
        want = o_limits(a, minus, zero, plus, errored)
        missing += want[0] == -O_GRID or want[1] == O_GRID
        assert ci.limits(a, minus, zero, plus, errored) == want, (a, minus, zero, plus, errored)
    assert missing > 20  # looks with a missing end are exercised


def test_errored_pairs_move_each_limit_the_unfavourable_way() -> None:
    rng = Random(30_007)
    for _ in range(300):
        a = rng.randint(1, 32)
        minus, zero, plus, errored = (rng.randint(0, 150) for _ in range(4))
        lo, hi = ci.limits(a, minus, zero, plus, errored)
        assert lo == ci.limits(a, minus, zero, plus + errored)[0]
        assert hi == ci.limits(a, minus + errored, zero, plus)[1]
        # Whatever the errored pairs would have been, the interval is no narrower.
        to_loss = rng.randint(0, errored)
        to_tie = rng.randint(0, errored - to_loss)
        to_gain = errored - to_loss - to_tie
        lo_full, hi_full = ci.limits(a, minus + to_loss, zero + to_tie, plus + to_gain)
        assert lo <= lo_full and hi >= hi_full


# --- verdict sequences ----------------------------------------------------------------------

HAND_CAMPAIGNS: tuple[tuple[str, int, int, int, int, list[Round]], ...] = (
    ("all ties", 50, 5, 4, 10, [(0, 50, 0, 0)] * 5),
    ("all losses", 50, 5, 4, 10, [(50, 0, 0, 0)] * 5),
    ("all gains", 50, 5, 4, 10, [(0, 0, 50, 0)] * 5),
    ("all errored", 50, 5, 4, 10, [(0, 0, 0, 50)] * 5),
    ("two errored", 50, 5, 4, 10, [(0, 49, 0, 1), (0, 49, 0, 1), (0, 50, 0, 0), (0, 50, 0, 0)]),
    ("three errored", 50, 5, 4, 10, [(0, 49, 0, 1)] * 3 + [(0, 50, 0, 0)] * 2),
    ("four errored", 50, 5, 4, 10, [(0, 49, 0, 1)] * 4 + [(0, 50, 0, 0)]),
    ("error and block together", 50, 5, 4, 10, [(46, 0, 0, 4)] * 2),
    ("error and pass together", 500, 5, 4, 10, [(0, 480, 0, 20), (0, 494, 0, 6)]),
    ("block then would pass", 50, 5, 4, 10, [(20, 30, 0, 0)] + [(0, 20, 30, 0)] * 4),
    ("pass then would block", 50, 5, 4, 10, [(0, 50, 0, 0)] * 4 + [(50, 0, 0, 0)]),
    ("balanced", 50, 5, 4, 10, [(8, 34, 8, 0)] * 5),
    (
        "slow loss",
        50,
        5,
        4,
        10,
        [(9, 35, 6, 0), (10, 34, 6, 0), (8, 36, 6, 0)] + [(9, 36, 5, 0)] * 2,
    ),
    ("crossing limits", 50, 5, 4, 10, [(25, 25, 0, 0), (0, 25, 25, 0), (0, 0, 50, 0)] * 1),
    ("small suite never passes", 20, 7, 4, 10, [(0, 20, 0, 0)] * 7),
    ("small suite passes at 8", 20, 8, 4, 10, [(0, 20, 0, 0)] * 8),
    ("large suite", 500, 5, 4, 10, [(0, 500, 0, 0)] * 5),
    ("large suite with losses", 500, 5, 4, 10, [(70, 380, 45, 5)] * 5),
    ("large suite with errors", 500, 5, 4, 10, [(0, 480, 0, 20), (0, 500, 0, 0), (0, 495, 0, 5)]),
    ("zero block margin", 115, 4, 0, 10, [(20, 80, 15, 0)] * 4),
    ("zero block margin, losses", 115, 4, 0, 10, [(30, 80, 5, 0)] * 4),
    ("wide margins", 50, 5, 20, 60, [(12, 30, 8, 0)] * 5),
    ("top pass margin", 50, 5, 198, 199, [(50, 0, 0, 0)] * 5),
    ("top pass margin, ties", 50, 5, 198, 199, [(0, 50, 0, 0)] * 5),
    ("one task, stake 32", 1, 30, 4, 10, [(0, 1, 0, 0)] * 30),
    ("one task, losses", 1, 30, 4, 10, [(1, 0, 0, 0)] * 30),
    ("stake 1", 1000, 100, 4, 10, [(100, 800, 100, 0)] * 6),
    ("stake 1, losses", 1000, 100, 4, 10, [(160, 780, 60, 0)] * 6),
)


@pytest.mark.parametrize("case", HAND_CAMPAIGNS, ids=[case[0] for case in HAND_CAMPAIGNS])
def test_state_agrees_on_hand_made_campaigns(
    case: tuple[str, int, int, int, int, list[Round]],
) -> None:
    _, tasks, planned, tau_j, delta_j, rounds = case
    rule, got = product_campaign(tasks, planned, tau_j, delta_j, rounds)
    assert rule.stake_64ths == o_stake_unit(tasks, planned)
    assert rule.max_errored_pairs == -(-tasks * planned // 100)
    assert (rule.block_above_j, rule.pass_below_j) == (tau_j, delta_j)
    assert got == o_campaign(tasks, planned, tau_j, delta_j, rule.max_errored_pairs, rounds)


def test_hand_made_campaigns_reach_every_verdict() -> None:
    """The reference alone: the hand-made list is not vacuous, and the record's values hold."""
    final: dict[str, str] = {}
    first: dict[str, int | None] = {}
    for name, tasks, planned, tau_j, delta_j, rounds in HAND_CAMPAIGNS:
        rows = o_campaign(tasks, planned, tau_j, delta_j, -(-tasks * planned // 100), rounds)
        final[name] = rows[-1][-1]
        first[name] = next((row[0] for row in rows if row[-1] != "INCONCLUSIVE"), None)
    assert set(final.values()) == {"ERROR", "BLOCK", "PASS", "INCONCLUSIVE"}
    assert (final["all ties"], first["all ties"]) == ("PASS", 4)
    assert (final["all losses"], first["all losses"]) == ("BLOCK", 1)
    assert (final["all gains"], first["all gains"]) == ("PASS", 1)
    assert (final["all errored"], first["all errored"]) == ("ERROR", 1)
    assert final["two errored"] == "INCONCLUSIVE"  # four rounds only
    assert (final["four errored"], first["four errored"]) == ("ERROR", 4)
    assert (final["error and block together"], first["error and block together"]) == ("ERROR", 1)
    assert final["error and pass together"] == "ERROR"
    assert (final["block then would pass"], first["block then would pass"]) == ("BLOCK", 1)
    assert (final["pass then would block"], first["pass then would block"]) == ("PASS", 4)
    assert final["small suite never passes"] == "INCONCLUSIVE"
    assert (final["small suite passes at 8"], first["small suite passes at 8"]) == ("PASS", 8)
    assert (final["large suite"], first["large suite"]) == ("PASS", 2)


def test_block_is_checked_before_pass_in_the_reference_and_the_product() -> None:
    """A look where lo >= tau and hi <= delta at once: both must say BLOCK."""
    rng = Random(30_008)
    found = 0
    for _ in range(400):
        tasks = rng.choice((20, 50))
        tau_j = rng.randint(0, 30)
        delta_j = rng.randint(120, 199)
        rounds = [split(rng, tasks, (0.5, 0.3, 0.2, 0.0)) for _ in range(6)]
        want = o_campaign(tasks, 6, tau_j, delta_j, 10**9, rounds)
        both = [row for row in want if row[7] >= tau_j and row[8] <= delta_j]
        decided = next((row for row in want if row[-1] != "INCONCLUSIVE"), None)
        if not both or decided is None or decided[0] != both[0][0]:
            continue
        found += 1
        assert decided[-1] == "BLOCK"
        _, got = product_campaign(tasks, 6, tau_j, delta_j, rounds)
        assert got == o_campaign(tasks, 6, tau_j, delta_j, -(-tasks * 6 // 100), rounds)
    assert found > 20


SEEDED_PLANS: tuple[tuple[int, int, int, int], ...] = (
    (50, 5, 4, 10),
    (115, 4, 4, 10),
    (500, 5, 4, 10),
    (20, 8, 4, 10),
    (12, 12, 4, 10),
    (50, 5, 0, 1),
    (50, 5, 0, 199),
    (30, 6, 198, 199),
    (7, 9, 10, 40),
    (1, 40, 4, 10),
    (300, 40, 2, 6),
)
SEEDED_MIXES: tuple[tuple[float, float, float, float], ...] = (
    (0.15, 0.70, 0.15, 0.00),
    (0.20, 0.68, 0.12, 0.00),
    (0.10, 0.72, 0.18, 0.00),
    (0.15, 0.695, 0.15, 0.005),
    (0.18, 0.66, 0.12, 0.04),
    (0.02, 0.96, 0.02, 0.00),
    (0.50, 0.00, 0.50, 0.00),
    (0.45, 0.05, 0.45, 0.05),
    (0.00, 0.99, 0.00, 0.01),
)


@pytest.mark.parametrize("plan", SEEDED_PLANS, ids=[str(plan) for plan in SEEDED_PLANS])
def test_state_agrees_on_seeded_random_campaigns(plan: tuple[int, int, int, int]) -> None:
    tasks, planned, tau_j, delta_j = plan
    rng = Random(30_100 + tasks * 1000 + planned + tau_j + delta_j)
    verdicts: set[str] = set()
    for mix in SEEDED_MIXES:
        for _ in range(12 if tasks * planned <= 3000 else 2):
            rounds = [split(rng, tasks, mix) for _ in range(planned)]
            rule, got = product_campaign(tasks, planned, tau_j, delta_j, rounds)
            want = o_campaign(tasks, planned, tau_j, delta_j, rule.max_errored_pairs, rounds)
            assert got == want, rounds
            verdicts.add(want[-1][-1])
    assert len(verdicts) >= 2


def test_state_objects_carry_the_schema_verdicts() -> None:
    rule = ci.build_rule("oracle", [f"t{i}" for i in range(50)], 5)
    state = ci.IntervalState(rule)
    looks = [state.advance(0, 50, 0, 0) for _ in range(4)]
    assert [look.verdict for look in looks] == [Verdict.INCONCLUSIVE] * 3 + [Verdict.PASS]
    assert [look.round for look in looks] == [1, 2, 3, 4]
    assert looks[-1].hi <= 10 < looks[-2].hi
