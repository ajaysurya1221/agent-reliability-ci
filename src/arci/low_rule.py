"""Exact, replayable low-disagreement decisions on paid paired prefixes.

Gate 5 uses only the previous campaigns. On a local assignment a quiet
two-round prefix switches to the direct policy with both wealths retained.
The admission deadline is fixed before discovery. Replaying with the number
of rounds actually reached in place of that deadline changes the policy.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from arci import low_rule_tables as policy
from arci.low_rule_apex import Bet, Pair, Prior
from arci.low_rule_data import TABLES_SHA256 as TABLES_SHA256
from arci.schema import Verdict

Route = Literal["prior", "local", "direct"]
Reason = Literal[
    "continue", "crossing", "conflict", "monitor", "futility", "error", "budget", "cap"
]
Row = Sequence[Pair]
Ratio = tuple[int, int]


@dataclass(frozen=True)
class Result:
    verdict: Verdict
    reason: Reason
    rounds: int
    quiet: bool
    stable: bool
    switched: bool

    @property
    def terminal(self) -> bool:
        return self.reason != "continue"


def route(quiet: Sequence[bool], stable: Sequence[bool]) -> Route:
    """Choose the opening route before observing any part of the campaign."""
    # The admission step must fail before discovery if the wheel is damaged.
    policy.tables()
    if (
        len(quiet) != min(16, len(stable))
        or len(stable) > 56
        or any(type(x) is not bool for x in (*quiet, *stable))
        or any(s and not q for q, s in zip(reversed(quiet), reversed(stable), strict=False))
    ):
        raise ValueError("invalid low-disagreement routing history")
    votes = sum(quiet)
    if len(quiet) >= 8 and 4 * votes >= 3 * len(quiet):
        return "direct"
    if len(quiet) < 2 or (votes >= 2 and sum(stable) >= 5):
        return "local"
    return "prior"


def _factor(n: int, m: int, side: int, bet: Bet, deltas: list[int], terminal: bool) -> Ratio:
    stake = bet.stake
    if stake < 0 and terminal and not bet.offsets:
        menu = policy.profile(n, m).menu[side]
        if -stake > len(menu):
            raise ArithmeticError("unknown terminal event")
        u, v, k, num, den = menu[-stake - 1]
        if u * deltas.count(-1) + v * deltas.count(1) <= k:
            return num, den
        return 0, 1
    if not 1 <= stake <= 63 or bet.denominator <= 0 or sum(bet.offsets) != 0:
        raise ArithmeticError("invalid projected stake")
    sign = 1 - 2 * side
    base = 64 * (100 - sign * m) * bet.denominator
    product = 1
    offsets = bet.offsets or (0,) * n
    for (offset, delta), count in Counter(zip(offsets, deltas, strict=True)).items():
        value = 100 * (bet.denominator * delta - offset) + m * bet.denominator
        multiplier = base + sign * stake * value
        if 64 * multiplier < base:
            raise ArithmeticError("task multiplier below the policy floor")
        product *= multiplier**count
    return product, base**n


def _quiet(n: int, first: Row, second: Row) -> bool:
    if any(a is None or b is None for row in (first, second) for a, b in row):
        return False
    flips = sum(a != c for (a, _), (c, _) in zip(first, second, strict=True))
    changed = sum(a != b for row in (first, second) for a, b in row)
    repeats = sum(
        a == c and b == d and a != b for (a, b), (c, d) in zip(first, second, strict=True)
    )
    return 100 * flips <= 4 * n and 100 * changed <= 16 * n and 100 * repeats <= n


def _observable(n: int, m: int, first: Row, alternative: tuple[Bet, Bet]) -> bool:
    """Both candidate openings must have admitted the second round.

    Called only for a quiet prefix with no missing labels. At round one
    the prior has no retirement look and neither path can have a veto.
    """
    delta = [(b or 0) - (a or 0) for a, b in first]
    thresholds = (40, 40) if n == 100 else (72, 50)
    for j, bet in enumerate(alternative):
        x, y = _factor(n, m, j, bet, delta, False)
        if x >= thresholds[j] * y:
            return False
    return True


def _checked(row: object, n: int) -> tuple[Pair, ...]:
    if not isinstance(row, (tuple, list)) or len(row) != n:
        raise ValueError("expected one pair per task")
    out: list[Pair] = []
    for pair in row:
        if (
            not isinstance(pair, (tuple, list))
            or len(pair) != 2
            or any(x is not None and (type(x) is not int or x not in (0, 1)) for x in pair)
        ):
            raise ValueError("expected binary baseline and candidate labels or None")
        out.append((pair[0], pair[1]))
    return tuple(out)


def evaluate(n: int, points: int, cap: int, path: Route, rows: Sequence[Row]) -> Result:
    """Evaluate exactly one prefix. Reject any observations after a terminal stop."""
    if type(n) is not int or type(points) is not int or (n, points) not in policy.DESIGNS:
        raise ValueError("expected 100 or 200 tasks and a 2- or 3-point margin")
    if (
        type(cap) is not int
        or not 9 <= cap <= 20
        or type(path) is not str
        or path not in ("prior", "local", "direct")
        or not isinstance(rows, (tuple, list))
        or not 1 <= len(rows) <= cap
    ):
        raise ValueError("invalid admission deadline, path or paid prefix")
    m = points
    prior = Prior(n, m)
    direct = path == "direct"
    opening = Bet(policy.opening(n, m))
    bets = (opening, opening) if direct else prior.opening()
    wealth: list[Ratio] = [(1, 1), (1, 1)] if n == 100 else [(5, 9), (4, 5)]
    baseline = [0]
    first: Row = ()
    missing = loss = gain = 0
    veto = quiet = stable = switched = False

    def result(t: int, reason: Reason, verdict: Verdict = Verdict.INCONCLUSIVE) -> Result:
        if t != len(rows):
            raise ValueError("paid prefix extends beyond a terminal decision")
        return Result(verdict, reason, t, quiet, stable, switched)

    for t, raw in enumerate(rows, 1):
        row = _checked(raw, n)
        lo = [(b or 0) - (1 if a is None else a) for a, b in row]
        hi = [(1 if b is None else b) - (a or 0) for a, b in row]
        for side, delta in enumerate((lo, hi)):
            x, y = wealth[side]
            u, v = _factor(n, m, side, bets[side], delta, t == cap)
            wealth[side] = x * u, y * v

        if t == 1:
            first = row
        local_switch = False
        if t == 2 and _quiet(n, first, row):
            alternate = prior.opening() if direct else (opening, opening)
            quiet = _observable(n, m, first, alternate)
            stable = quiet and all(a == c for (a, _), (c, _) in zip(first, row, strict=True))
            local_switch = path == "local"
        lost = sum(x is None for pair in row for x in pair)
        missing += lost
        baseline.append(baseline[-1] + sum(a == 1 for a, _ in row))
        half = t // 2
        veto |= lost * 20 > 2 * n or (
            t >= 4 and 5 * abs(t * baseline[half] - half * baseline[t]) >= n * half * (t - half)
        )
        # Cumulative missingness has priority over every crossing, even BLOCK.
        if missing * 20 > 2 * n * t:
            return result(t, "error", Verdict.ERROR)
        passed, blocked = (x >= 40 * y for x, y in wealth)
        if passed and blocked:
            return result(t, "conflict")
        if blocked:
            return result(t, "crossing", Verdict.BLOCK)
        if passed:
            if veto:
                return result(t, "monitor")
            return result(t, "crossing", Verdict.PASS)
        if t == cap:
            return result(t, "cap" if cap == 20 else "budget")

        loss += sum(pair == (1, 0) for pair in row)
        gain += sum(pair == (0, 1) for pair in row)
        if local_switch:
            switched = direct = True
        dp, db = (policy.distance(x, y) for x, y in wealth)
        if not direct:
            next_bets = prior.advance(t, row, loss, gain, dp, db)
            if next_bets is None:
                return result(t, "futility")
            bets = next_bets
        elif t >= 2:
            stakes = policy.choose(n, m, t, loss, gain, dp, db, cap)
            if stakes is None:
                return result(t, "futility")
            bets = Bet(stakes[0]), Bet(stakes[1])
    return result(len(rows), "continue")
