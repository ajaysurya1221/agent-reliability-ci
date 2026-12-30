"""What one round of the random-order rule may pay, and the check before every payment.

docs/STATISTICS_RANDOM_ORDER.md defines the rule. Each side, PASS and BLOCK, has an account. Before
a round starts, each side fixes a bet: what it gets for every possible result, for both orders. The
bet is fair if it gives back at most the stake on average while the claim of the side is false,
whatever each of the two launches of a round does to the results.

This file holds everything that this guarantee needs. `pay` works out each limit from the forecasts
of the bet and refuses a bet that the proof does not cover. So a mistake in random_order_bets.py,
which chooses the bets, can cost strength but never the error limit.

Words that are used in both files:

- A case wins for a side if it changed in the direction that the side claims, loses if it changed in
  the other direction, and ties if both versions got the same result. For PASS, a win is a case that
  only the new version got right. A lost pair counts as a loss for both sides.
- Order 0: the old version ran first. Order 1: the new version ran first.
- A set of cases is a whole number with one bit for each case.
- Money is a whole number of units of 1/UNIT. Sums of cases are whole multiples of 1/SCALE.

Only whole numbers are used. What a bet pays is rounded down, and an expected value that limits it
is enclosed from both sides. So every implementation gets the same balances.
"""

from __future__ import annotations

from fractions import Fraction
from functools import lru_cache
from math import comb
from typing import Literal, NamedTuple

SCALE = 1 << 14  # sums of cases are whole multiples of 1/SCALE
UNIT = 1 << 48  # the balance that each side starts with
TARGET = 40 * UNIT  # the balance that gives a verdict
PROTECTION = UNIT // 4  # what a case that is expected to win in one order only gives for a tie

_CASE = UNIT // SCALE  # the money for one step of 1/SCALE

Pair = tuple[int, int] | None  # the old and the new result, 1 for a pass; None if lost
Order = Literal[0, 1]
Boundary = tuple[int, int]  # A >= 0 and B >= 1 of the count payoff
Signs = tuple[int, int]  # the cases that are expected to win, and those that may lose


# --- bets ---------------------------------------------------------------------


class CountBet(NamedTuple):
    """A bet on how many more cases of a set win than lose.

    `use` is the set that is counted. Without `need`, no other case may lose. With `need`, there is
    one set for each order: these cases must win in that order, where a tie gives a part of the
    money, and all other cases that are not counted are free to do anything.
    """

    use: int
    need: tuple[int, int] | None
    limits: tuple[Boundary, Boundary]


class CaseList(NamedTuple):
    """A forecast of the result of every case, and what it pays if it comes true.

    The cases in `up` win, those in `free` may do anything, and all others do not lose.
    """

    up: int
    free: int
    pay: int


class Total(NamedTuple):
    """A forecast for an order that was not seen yet, and what it pays if it comes true.

    In `mask`, there are 2 * half - |mask| more wins than losses, and no other case loses.
    """

    mask: int
    half: int
    pay: int


Forecast = CaseList | Total | Signs


class OrderBet(NamedTuple):
    """One forecast for each order."""

    forecasts: tuple[CaseList | Total, CaseList | Total]


class SlackBet(NamedTuple):
    """A list of cases for each order, as in CaseList, that allows a few misses.

    What it pays and how many misses it allows is not part of the bet. Both follow from the lists.
    """

    lists: tuple[Signs, Signs]


Bet = CountBet | OrderBet | SlackBet


class Choice(NamedTuple):
    """`cash` is not at risk. Of the rest, `share` goes on `other` and everything else on `bet`."""

    cash: int
    bet: Bet
    share: int = 0
    other: Bet | None = None


class IllegalBet(RuntimeError):
    """The proof does not cover this bet, so it is not paid. This is a mistake in ARCI."""


def offsets(cases: int, margin: Fraction) -> tuple[int, int]:
    """The margin as a sum over all cases, for PASS and for BLOCK.

    Each one is rounded down on its own, which is always against the claim of the side. So the sizes
    may differ by one step.
    """
    total = margin * cases * SCALE
    return total // 1, -total // 1


# --- the count payoff ---------------------------------------------------------


@lru_cache(maxsize=8192)
def race(a: int, b: int) -> int:
    """UNIT times R(a, b), rounded down.

    R(a, b) is the expected positive part of b - a plus a + b fair signs. A count bet pays in
    proportion to R(A - wins, B - losses).
    """
    if b <= 0:
        return 0
    if a <= 0:
        return (b - a) * UNIT
    if b > a:
        return (b - a) * UNIT + race(b, a)
    n = a + b
    total, weight = 0, 1
    for j in range(b):
        total += (b - j) * weight
        weight = weight * (n - j) // (j + 1)
    return (total * (2 * UNIT)) >> n


@lru_cache(maxsize=256)
def _negative_axis(a: int, b: int) -> tuple[int, ...]:
    """2**(a + b) times R(a, b - j) for j = 0 to b losses, exactly.

    The second differences are binomial coefficients, so the whole row costs little more than one
    value.
    """
    row = [0] * (b + 1)
    if b:
        row[b - 1] = 1 << b
        coefficient = 1
        for j in range(b - 2, -1, -1):
            k = b - j - 1
            coefficient = coefficient * (a + k - 1) // k
            row[j] = 2 * row[j + 1] - row[j + 2] + (coefficient << (j + 1))
    return tuple(row)


@lru_cache(maxsize=256)
def _polynomial(n: int, a: int, b: int) -> tuple[int, ...]:
    """The terms of the mean over n cases that are not zero, highest power first."""
    row = _negative_axis(a, b)
    return tuple(comb(n, j) * row[j] for j in range(min(n + 1, b) - 1, -1, -1))


@lru_cache(maxsize=64)
def _derivatives(n: int, a: int, b: int) -> tuple[tuple[int, int], ...]:
    """The same for the mean and for its slope, over n - 1 cases."""
    row = _negative_axis(a, b)
    terms: list[tuple[int, int]] = []
    for j in range(b - 1, -1, -1):
        c = comb(n - 1, j)
        terms.append((c * row[j], c * (row[j] - row[j + 1])))
    return tuple(terms)


@lru_cache(maxsize=16384)
def _axis_bin(n: int, x: int, a: int, b: int) -> tuple[int, int]:
    """UNIT times the mean of R(a, b - Z), rounded down and up.

    Z counts the losses of n independent cases that lose x / SCALE cases together on average. Equal
    chances and no wins are the worst that can happen at a given mean.
    """
    if b == 0:
        return 0, 0
    if not a and b >= n:
        exact = b * UNIT - x * _CASE
        return exact, exact
    row = _negative_axis(a, b)
    base = n * SCALE
    if x == base:
        if b <= n:
            return 0, 0
        num = row[n] * UNIT
        den = 1 << (a + b)
    elif x == 0:
        num = row[0] * UNIT
        den = 1 << (a + b)
    else:
        y = base - x
        terms = _polynomial(n, a, b)
        num, power = 0, 1
        for term in terms:
            num = x * num + power * term
            power *= y
        num *= UNIT * y ** (n + 1 - len(terms))
        den = (base**n) << (a + b)
    return num // den, (num + den - 1) // den


def _enclose(n: int, x: int, a: int, b: int) -> tuple[int, int]:
    """The largest mean of the count payoff if n cases win x / SCALE more than they lose.

    Rounded down and up. More wins than losses are the same payoff seen from the other side.
    Outside of -n to n the function goes on as a constant and as a line, which keeps it convex.
    """
    if x <= 0:
        return _axis_bin(n, min(-x, n * SCALE), a, b)
    low, high = _axis_bin(n, min(x, n * SCALE), b, a)
    line = (b - a) * UNIT + x * _CASE
    return line + low, line + high


# --- cases that are not counted -----------------------------------------------

# A case that is not counted has a threshold: 0 if it must not lose, 1 if it must win. If it falls
# short of that on average, part of the money is gone. `depth` says how much of a case one certain
# miss is: 1 for the threshold 0, and 2 for the threshold 1.


def _right_of_cut(n: int, x: int, a: int, b: int, depth: int, den: int = 1) -> bool:
    """Whether depth / den times the slope is at most the value, at -x / SCALE."""
    if not x:
        return True
    if x == n * SCALE:
        return False
    base = n * SCALE
    y = base - x
    of_value, of_slope = den * base, depth * base + den * x
    score, power = 0, 1
    for value, slope in _derivatives(n, a, b):
        score = score * x + (of_value * value - of_slope * slope) * power
        power *= y
    return score >= 0


@lru_cache(maxsize=1024)
def _cut(n: int, a: int, b: int, depth: int) -> int:
    """How far left of 0 a shortfall costs no more in the counted cases than in the others."""
    left, right = 0, n * SCALE
    while right - left > 1:
        middle = (left + right) // 2
        if _right_of_cut(n, middle, a, b, depth):
            left = middle
        else:
            right = middle
    return left


@lru_cache(maxsize=16384)
def bound(n: int, x: int, boundary: Boundary, depth: int, omitted: int) -> tuple[int, int]:
    """The largest mean of a count bet in one order, rounded down and up.

    n cases are counted, and x / SCALE is by how much all cases together win more than was asked.
    `omitted` counts the other cases that have a threshold in this order. The opponent may put a
    shortfall into the counted cases or into the others, and this is the maximum over both. For
    depth 2, B has to be at least A + 2.
    """
    a, b = boundary
    if not omitted:
        return _enclose(max(n, b) if depth == 2 else n, x, a, b)
    n = max(n, b)  # cases that always tie change nothing, and the formulas below need n >= b
    room = depth * omitted * SCALE
    if x <= -n * SCALE - room:
        return 0, 0
    if a == 0 and b == n:
        # The count payoff is a line here, so the maximum has a closed form.
        height = b * SCALE + x
        if height >= depth * SCALE:
            return height * _CASE, height * _CASE
        top = depth * UNIT * (room + height) ** (omitted + 1)
        bottom = (room + depth * SCALE) ** (omitted + 1)
        return top // bottom, (top + bottom - 1) // bottom
    if x >= 0 or (b - a) * SCALE + x >= depth * SCALE or -x <= _cut(n, a, b, depth):
        return _enclose(n, x, a, b)
    # The best split of the shortfall lies between two neighbouring steps. Each of the two factors
    # is taken at the step that makes the product too small, and then too large.
    near, far = max(0, -x - room), min(-x, n * SCALE)
    while far - near > 1:
        middle = (near + far) // 2
        if _right_of_cut(n, middle, a, b, room + x + middle, omitted * SCALE):
            near = middle
        else:
            far = middle
    low = _axis_bin(n, far, a, b)[0]
    high = _axis_bin(n, near, a, b)[1]
    den = room**omitted
    return (
        low * (room + x + near) ** omitted // den,
        (high * (room + x + far) ** omitted + den - 1) // den,
    )


@lru_cache(maxsize=16384)
def offer(
    n: int,
    offset: int,
    now: Boundary,
    other: Boundary,
    depth: int,
    omitted: tuple[int, int],
    wins: int,
    losses: int,
    halvings: int = 0,
) -> int:
    """What a count bet pays for one UNIT, in the order that was drawn.

    `now` and the first entry of `omitted` belong to this order, `other` and the second entry to the
    order that was not drawn. `offset` includes the wins that the thresholds ask for on average over
    both orders. Each halving stands for a tie where a win was needed.
    """
    raw = race(now[0] - wins, now[1] - losses) >> halvings
    if not raw:
        return 0
    # Unequal boundaries move the two orders in opposite directions, so this is free on average.
    shift = (now[1] - now[0] - other[1] + other[0]) * (SCALE // 2)
    here_low, here_high = bound(n, -offset - shift, now, depth, omitted[0])
    there_low, there_high = bound(n, -offset + shift, other, depth, omitted[1])
    lower, upper = here_low + there_low, here_high + there_high
    if not lower:
        return UNIT
    linear = 2 * UNIT * raw // upper
    if raw <= here_low:
        return linear
    # A larger payoff is capped: `z` is the sum at which this order could bring it on average, and
    # then the other order is as far on the other side. `z` is approached from below, because the
    # bound never rises faster than its argument. So the cap is safe after any number of steps, but
    # another number of steps gives other balances.
    z, value = 0, here_high
    for _ in range(10):
        step = (raw - value) // _CASE
        if step <= 0:
            break
        z += step
        value = bound(n, z - offset - shift, now, depth, omitted[0])[1]
    top = bound(n, -z - offset + shift, other, depth, omitted[1])[1]
    reflected = 2 * UNIT - (2 * UNIT * top + lower - 1) // lower
    return min(linear, max(2 * UNIT * here_low // upper, reflected))


def pay_count(cases: int, offset: int, bet: CountBet, order: Order, good: int, bad: int) -> int:
    """What a legal count bet pays for one UNIT."""
    n = bet.use.bit_count()
    wins, losses = (good & bet.use).bit_count(), (bad & bet.use).bit_count()
    now, other = bet.limits[order], bet.limits[1 - order]
    omitted = cases - n
    if bet.need is None:
        if bad & ~bet.use:
            return 0
        return offer(n, offset, now, other, 1, (omitted, omitted), wins, losses)

    need, opposite = bet.need[order], bet.need[1 - order]
    ties = need & ~(good | bad)
    # A win that is only needed in this order may be missing because the disturbance is over. Such a
    # tie keeps more of the money, and the other order pays for that with a lower maximum.
    protected = (ties & ~opposite).bit_count()
    paid = 0
    if not bad & need:
        paid = offer(
            n,
            offset + SCALE * (need.bit_count() + opposite.bit_count() - omitted),
            now,
            other,
            2,
            (need.bit_count(), opposite.bit_count()),
            wins,
            losses,
            ties.bit_count() + protected,
        )
    if opposite & ~need:
        paid = min(paid, 2 * UNIT - PROTECTION)
    if not protected:
        return paid
    # The numerator can be negative. Floor division rounds down then as well.
    return PROTECTION + ((paid - PROTECTION) << protected) // 3**protected


# --- complete forecasts -------------------------------------------------------


@lru_cache(maxsize=4096)
def pattern_bound(ties: int, wins: int, gap: int) -> int:
    """UNIT times the largest chance that a forecast comes true, rounded up.

    The forecast has `ties` cases that must not lose and `wins` cases that must win. On average the
    results fall short of it by gap / SCALE cases.
    """
    if gap >= (ties + 2 * wins) * SCALE:
        return 0
    if gap <= wins * SCALE:
        num, den = (2 * wins * SCALE - gap) ** wins, (2 * wins * SCALE) ** wins
    else:
        both = ties + wins
        num = ((ties + 2 * wins) * SCALE - gap) ** both
        den = (both * SCALE) ** both << wins
    return (UNIT * num + den - 1) // den


@lru_cache(maxsize=1024)
def tolerance(cases: int, gap: int) -> tuple[int, int, int]:
    """For a SlackBet: how many misses still pay in full, the limit behind it, and the payment."""
    scale = 32 * cases * SCALE
    den = scale**cases
    misses = (den // (scale - 3 * gap) ** cases).bit_length() - 1
    high = max(0, scale - 9 * gap) ** cases
    ceiling = ((high * UNIT << misses) + den - 1) // den
    return misses, ceiling, 2 * UNIT * UNIT // (UNIT + ceiling)


def gap_of(offset: int, forecasts: tuple[Forecast, Forecast]) -> int:
    """By how much both orders together must fall short if the claim is false, in 1/SCALE."""
    asked = 0
    for forecast in forecasts:
        if isinstance(forecast, Total):
            asked += 2 * forecast.half - forecast.mask.bit_count()
        else:
            asked += forecast[0].bit_count() - forecast[1].bit_count()
    return 2 * offset + SCALE * asked


def ceiling_of(cases: int, forecast: Forecast, gap: int) -> int:
    """UNIT times the most that one unit of payment can return at this gap, rounded up."""
    if isinstance(forecast, Total):
        return max(
            UNIT - UNIT * gap // (2 * forecast.half * SCALE),
            UNIT - UNIT * gap // (SCALE + gap),
        )
    up, free = forecast[0], forecast[1]
    return pattern_bound(cases - (up | free).bit_count(), up.bit_count(), gap)


def pay_order(cases: int, offset: int, bet: OrderBet, order: Order, good: int, bad: int) -> int:
    """What a legal bet on two forecasts pays for one UNIT."""
    forecast = bet.forecasts[order]
    if isinstance(forecast, Total):
        if bad & ~forecast.mask:
            return 0
        total = forecast.mask.bit_count()
        total += (good & forecast.mask).bit_count() - (bad & forecast.mask).bit_count()
        return forecast.pay * min(total, 2 * forecast.half) // (2 * forecast.half)
    if not (forecast.up & ~good or bad & ~forecast.free):
        return forecast.pay
    # Ties in place of wins still pay a little, as long as this fits under the same limit. The limit
    # was rounded up, so one unit less is surely not above it.
    ceiling = ceiling_of(cases, forecast, gap_of(offset, bet.forecasts))
    ties = (forecast.up & ~(good | bad)).bit_count()
    bonus = max(0, ceiling - 1) * ((1 << ties) - 1) >> ties
    return forecast.pay * bonus // UNIT


def pay_slack(cases: int, offset: int, bet: SlackBet, order: Order, good: int, bad: int) -> int:
    """What a legal bet with room for misses pays for one UNIT. Each further miss halves it."""
    up, free = bet.lists[order]
    allowed, _, pay = tolerance(cases, gap_of(offset, bet.lists))
    # A loss where a win was expected counts twice.
    misses = (up & ~good).bit_count() + (bad & ~free).bit_count()
    return pay >> max(0, misses - allowed)


# --- the check and the payment ------------------------------------------------


def _require(condition: bool, reason: str) -> None:
    if not condition:
        raise IllegalBet(f"the random-order rule chose a bet that it must not pay: {reason}")


def check(cases: int, offset: int, bet: Bet) -> None:
    """Raise IllegalBet unless the proof covers this bet.

    Sums and limits are worked out here from the forecasts. A bet cannot bring its own, so the
    choosing code cannot pass on a wrong one.
    """
    everyone = (1 << cases) - 1
    if isinstance(bet, CountBet):
        _require(not bet.use & ~everyone, "it counts a case that does not exist")
        _require(all(a >= 0 and b >= 1 for a, b in bet.limits), "a boundary is out of range")
        if bet.need is not None:
            needed = bet.need[0] | bet.need[1]
            _require(not needed & ~everyone, "it needs a case that does not exist")
            _require(not needed & bet.use, "a case is counted and needed")
            _require(all(b - a >= 2 for a, b in bet.limits), "the boundaries are too close")
        return
    forecasts = bet.lists if isinstance(bet, SlackBet) else bet.forecasts
    for forecast in forecasts:
        if isinstance(forecast, Total):
            _require(not forecast.mask & ~everyone, "it forecasts a case that does not exist")
            size = forecast.mask.bit_count()
            _require(1 <= forecast.half <= size, "a forecast total is out of range")
        else:
            up, free = forecast[0], forecast[1]
            _require(not (up | free) & ~everyone, "it forecasts a case that does not exist")
            _require(not up & free, "a case is expected to win and free to lose")
    gap = gap_of(offset, forecasts)
    _require(gap > 0, "the forecasts do not speak against the margin")
    if isinstance(bet, OrderBet):
        first, second = bet.forecasts
        u, v = first.pay, second.pay
        x, y = ceiling_of(cases, first, gap), ceiling_of(cases, second, gap)
        _require(u >= 0 and v >= 0, "a payment is negative")
        # The mean is largest if one order comes true for sure and the other falls short alone.
        most = 2 * UNIT * UNIT
        _require(UNIT * u + y * v <= most and x * u + UNIT * v <= most, "it pays too much")


def _value(cases: int, offset: int, bet: Bet, order: Order, good: int, bad: int) -> int:
    check(cases, offset, bet)
    if isinstance(bet, CountBet):
        return pay_count(cases, offset, bet, order, good, bad)
    if isinstance(bet, OrderBet):
        return pay_order(cases, offset, bet, order, good, bad)
    return pay_slack(cases, offset, bet, order, good, bad)


def pay(cases: int, offset: int, choice: Choice, order: Order, good: int, bad: int) -> int:
    """What one UNIT of balance becomes in this round.

    `good` are the cases that won and `bad` those that lost, including the lost pairs. Raises
    IllegalBet, and pays nothing, for a bet that the proof does not cover. The three divisions round
    down one after the other. One division at the end would give other balances.
    """
    cash, bet, share, other = choice
    _require(0 <= cash <= UNIT and 0 <= share <= UNIT, "a share is out of range")
    paid = _value(cases, offset, bet, order, good, bad)
    if share:
        if other is None:
            raise IllegalBet("the random-order rule gave a share to a bet that does not exist")
        second = _value(cases, offset, other, order, good, bad)
        paid = (paid * (UNIT - share) + second * share) // UNIT
    return cash + (UNIT - cash) * paid // UNIT
