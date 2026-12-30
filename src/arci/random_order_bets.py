"""What the random-order rule bets, and the state of a campaign.

docs/STATISTICS_RANDOM_ORDER.md defines the rule. Everything here only chooses. A forecast may be
wrong, and an estimate may be rough: random_order_offers.py works out what each bet may pay and
refuses a bet that the proof does not cover. So nothing here needs to be right for the error limit
of 2.5%. It does decide how soon a verdict comes. The shares, limits and constants below were tuned
on simulated campaigns, and another number gives another rule with other balances.

Two things make the choice legal. It uses only complete earlier rounds, and it fixes what is paid in
both orders. So `Play.advance` makes its choices before it looks at the draw or at the results.
"""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from fractions import Fraction
from functools import lru_cache
from math import comb, isqrt
from struct import unpack
from typing import Any, Literal

from arci.random_order_offers import (
    SCALE,
    TARGET,
    UNIT,
    Boundary,
    CaseList,
    Choice,
    CountBet,
    Order,
    OrderBet,
    Pair,
    Signs,
    SlackBet,
    Total,
    ceiling_of,
    gap_of,
    offer,
    offsets,
    pay,
    pay_count,
    tolerance,
)

Side = Literal[0, 1]  # PASS and BLOCK

MIN_ROUNDS, MAX_ROUNDS = 6, 40

_LOG = 8192  # steps for each doubling of the balance, to choose a bet
_STATES = 32  # steps for each doubling in the plan for few cases
_GRAIN = _LOG // _STATES
_LIMIT = 14 * _STATES  # the plan gives up on a balance that needs more doublings than this
_LEARN = 5  # rounds before the plan is made
_SMALL = 7  # the most active cases that it is made for

_LEVELS = 16  # chances of success are planned in 16ths
_LEAST_CASH = UNIT // 64  # held back in a bet on two complete forecasts


# --- the plan for few active cases --------------------------------------------


@lru_cache(maxsize=1)
def _grid() -> tuple[int, ...]:
    """The money after each step of a doubling. It takes some milliseconds, so not at import."""
    one = 1 << 100
    root = 2 * one
    for _ in range(_LOG.bit_length() - 1):
        root = isqrt(root * one)
    x = one
    row: list[int] = []
    for _ in range(_LOG):
        row.append(x * UNIT // one)
        x = x * root // one
    return tuple(row)


def _log(money: int) -> int:
    """About _LOG times the number of doublings from UNIT to `money`."""
    k = money.bit_length() - UNIT.bit_length()
    scaled = money >> k if k >= 0 else money << -k
    return k * _LOG + bisect_right(_grid(), scaled) - 1


def _plan_count(n: int, rounds: int, differing: int) -> int:
    """How many of n cases differ in a round, in 16ths, as if half of them did in 8 more rounds."""
    return (16 * (differing + 4 * n) + (rounds + 8) // 2) // (rounds + 8)


def _small_law(n: int, offset: int, count: int) -> Iterator[tuple[int, int, int]]:
    """A guess of how often each number of wins and losses comes, in units of 2**-22."""
    den = n * 16
    lead = min(den - 4, max(0, (-32 * offset + SCALE // 2) // SCALE))
    count = min(den - 2, max(lead + 2, count))
    win, lose, tie = count + lead, count - lead, 2 * (den - count)
    base = (2 * den) ** n
    for a in range(n + 1):
        for b in range(n + 1 - a):
            num = comb(n, a) * comb(n - a, b) * win**a * lose**b * tie ** (n - a - b)
            weight = (num << 22) // base
            if weight:
                yield a, b, weight


def _transitions(
    n: int, offset: int, count: int, omitted: int
) -> Iterator[tuple[Boundary, tuple[tuple[int, int], ...]]]:
    """For each bet on the menu, how far it moves the balance and how often.

    The order of the menu matters: the plan takes the first of two bets that are equally good.
    """
    law = list(_small_law(n, offset, count))
    menu = [(a, b) for b in range(1, n + 1) for a in range(n // 2 + 1)]
    menu.extend((0, n + j) for j in (1, 2, 3, 4, 6, 8, 12, 16, 32))
    for boundary in menu:
        moves: dict[int, int] = {}
        for wins, losses, p in law:
            paid = offer(n, offset, boundary, boundary, 1, (omitted, omitted), wins, losses)
            # The bet will hold 1/128 back, which also keeps the logarithm away from 0.
            j, rest = divmod(_log((127 * paid + UNIT) // 128), _GRAIN)
            moves[j] = moves.get(j, 0) + p * (_GRAIN - rest)
            if rest:
                moves[j + 1] = moves.get(j + 1, 0) + p * rest
        yield boundary, tuple((64 * (_STATES - j), weight) for j, weight in moves.items())


@lru_cache(maxsize=8)
def _plan(
    n: int, offset: int, count: int, horizon: int, omitted: int
) -> tuple[tuple[Boundary, ...], ...]:
    """The best bet on the menu for each number of rounds left and each distance to the target.

    A verdict is worth 64 plus the rounds that it saves. All states of a round are digits of one
    whole number in base 2**64 and are updated together, which is many times faster than one by one.
    No digit ever reaches 2**63, so its highest bit is free to compare two scores.
    """
    boundaries: list[Boundary] = []
    laws: list[tuple[tuple[int, int], ...]] = []
    for boundary, moves in _transitions(n, offset, count, omitted):
        boundaries.append(boundary)
        laws.append(moves)
    shifts = {shift for moves in laws for shift, _ in moves}
    unit, mass_bits = 1 << 21, 22 + _GRAIN.bit_length() - 1
    word = (1 << 64) - 1
    hit = unit * ((1 << (64 * _STATES)) - 1) // word
    packed = 64 * hit  # the lowest digits are the states that have reached the target
    policy: list[tuple[Boundary, ...]] = [()]
    for left in range(1, horizon + 1):
        width = min(_LIMIT, left * _STATES)
        ones = ((1 << (64 * width)) - 1) // word
        high = ones << 63
        shifted = {shift: packed >> shift for shift in shifts}
        best = code = 0
        # From the last bet to the first, so that the first one wins a tie.
        for i in range(len(laws) - 1, -1, -1):
            score = sum(shifted[shift] * weight for shift, weight in laws[i])
            top = ((score | high) - best) & high
            mask = (top << 1) - (top >> 63)
            best ^= (best ^ score) & mask
            code ^= (code ^ (i * ones)) & mask
        chosen: tuple[int, ...] = unpack(f"<{width}Q", code.to_bytes(8 * width, "little"))
        scores = (best >> mass_bits) & (ones * ((1 << (64 - mass_bits)) - 1))
        packed = (64 + left) * hit + (scores << (64 * _STATES))
        policy.append(tuple(boundaries[i] for i in chosen))
    return tuple(policy)


# --- the count bet ------------------------------------------------------------


@dataclass(frozen=True)
class _Sums:
    """Sums over the rounds that one side learns from. `lead` is wins minus losses of a round.

    `first` is 1 for a round in which the old version ran first and -1 for the others.
    """

    rounds: int
    lead: int
    lead_squared: int
    first: int
    first_lead: int
    passes: int
    passes_squared: int


def _forecast(
    sums: _Sums, n: int, offset: int, count: int, fixed: int
) -> tuple[int, int, int, int]:
    """How much the order will move the lead, and how much the lead varies by chance.

    Returns the move, one standard deviation, the caution (0 to SCALE) and by how much the lead was
    larger than the least one that is still worth a verdict. `count` is about how many cases differ
    in a round, and `fixed` how many have won in every round.
    """
    t, first = sums.rounds, sums.first
    lead, tilt = sums.lead, sums.first_lead
    expected = max(0, -2 * offset)
    free = max(1, n - fixed)
    c = count - fixed * SCALE

    def variance() -> int:
        """Never below a floor, because a few quiet rounds prove little."""
        own = c * SCALE - (expected - fixed * SCALE) ** 2 // free
        return max(3 * SCALE * SCALE // 10, c * SCALE // 4, own)

    base = variance()
    # With both orders seen, the lead is judged by the average of the two orders. Otherwise an
    # unequal number of the two orders would look like a real lead.
    extra_lead = 0
    d = t * t - first * first
    if d:
        average, slope = t * lead - first * tilt, t * tilt - first * lead
        noise = (d * sums.lead_squared - average * lead - slope * tilt) * SCALE * SCALE
        noise //= d * max(1, t - 2)
        miss = SCALE * average - d * expected
        excess = miss * miss - 3 * d * t * max(base, noise)
        if excess > 0:
            extra_lead = miss * excess // (d * miss * miss)
            expected += extra_lead
            base = variance()
    order = tilt * SCALE - first * expected
    squares = (
        sums.lead_squared * SCALE * SCALE - 2 * lead * expected * SCALE + t * expected * expected
    )
    residual = squares - order * order // (t + 2)
    threshold = t * base + base * isqrt(2 * t * SCALE * SCALE) // (4 * SCALE)
    extra = min(8 * base, max(0, (residual - threshold) // (t + 4)))
    # Large swings in how many tasks both versions pass say that the conditions change.
    swings = 0
    if t >= 2:
        swings = (sums.passes_squared * t - sums.passes**2) * SCALE**3 // (t * base)
        swings -= (t - 1) * SCALE
    excess = 2 * (squares * SCALE // base - t * SCALE) + 3 * swings
    excess -= isqrt(26 * t * SCALE * SCALE)
    caution = max(0, min(SCALE, excess // (5 * (t + 3))))

    # The move is pulled towards zero while there is little evidence that the order matters. The
    # odds need an exponential, which repeated squaring gives in whole numbers.
    odds = 3 * isqrt((t + 2) * SCALE * SCALE // 2)
    odds = odds * (SCALE + 3 * max(0, swings) // (t + 3)) // SCALE
    argument = min(24 * SCALE, order**2 * SCALE // (2 * (t + 2) * (base + extra)))
    unit = SCALE << 12
    weight = unit + argument
    for _ in range(12):
        weight = weight * weight // unit
    shrink = weight * SCALE // (weight + odds * (unit // SCALE))
    move = order * shrink // ((t + 2) * SCALE)
    spread = max(SCALE * SCALE // 4, 3 * base // 5, base - move**2 // free) + extra
    return move, isqrt(spread), caution, extra_lead


def _shape(
    missing: int,
    left: int,
    rounds: int,
    signal: int,
    count: int,
    spread: int,
    caution: int,
    fixed: int,
) -> tuple[int, int]:
    """How far away the boundaries are, and how long the count may run, in 1/SCALE.

    A near boundary means a large bet. The distance is the smaller of two: one lets the balance grow
    fast on average, and the other still reaches the target in the rounds that are left. `missing`
    is the natural logarithm of target / balance.
    """
    rate = max(1, missing // left)
    growth = 9 * SCALE // 8 + spread * SCALE // max(1, abs(signal)) + 3 * caution // 2
    if fixed:
        growth -= 7 * SCALE // 20
    deadline = isqrt((7 * SCALE + SCALE * SCALE // missing) * SCALE * SCALE // (8 * rate))
    deadline -= 5 * rate * isqrt(rate * SCALE) // (2 * SCALE)
    level = min(growth, deadline) if left > 1 else 3 * SCALE // 2 - 4 * missing
    level = min(7 * SCALE, max(level, 9 * SCALE * SCALE // (20 * missing)))
    slack = min(SCALE, max(0, deadline - growth))
    length = (5 * level - 3 * SCALE + 5 * slack) // 8 + 5 * SCALE // (4 * max(1, rounds))
    # A signal that is larger than chance should not be cut off by the end of the count.
    extension = 3 * min(spread, max(0, abs(signal) - spread)) // 4
    return level * spread // SCALE, count + length * spread // SCALE + extension


def _boundaries(distance: int, length: int, cap: int, needs_wins: int) -> Boundary:
    """The legal boundary with about this distance B - A and this length A + B."""
    whole = (distance + SCALE // 2) // SCALE
    a = max(0, 1 - whole, (length - whole * SCALE + SCALE) // (2 * SCALE))
    a = min(a, cap - 2)
    b = min(cap, max(1, a + whole))
    if needs_wins:
        b = max(b, a + 2)
    return a, b


# --- the bet on complete forecasts --------------------------------------------


def _price(x: int, y: int, a: int, b: int) -> tuple[int, int, int]:
    """The least balance that can become a in one order and b in the other, and the payments.

    x and y are the limits of the two forecasts, which both have to come true.
    """
    if a == b:
        both = 2 * UNIT * UNIT // (UNIT + max(x, y))
        return (UNIT * a + both - 1) // both, both, both
    if not a or not b:
        return (a + b + 1) // 2, 2 * UNIT if a else 0, 2 * UNIT if b else 0
    # Rounding both payments up costs at most 40 units more than the exact solution.
    pa, pb = UNIT * a, UNIT * b
    low = (max(pa + y * b, x * a + pb) - 1) // (2 * UNIT)
    high = min(max(a, b), low + 41)
    while high - low > 1:
        w = (high + low) // 2
        u, v = (pa + w - 1) // w, (pb + w - 1) // w
        if max(UNIT * u + y * v, x * u + UNIT * v) <= 2 * UNIT * UNIT:
            high = w
        else:
            low = w
    return high, (pa + high - 1) // high, (pb + high - 1) // high


@lru_cache(maxsize=1024)
def _routes(x: int, y: int, left: int) -> tuple[tuple[int, ...], tuple[tuple[int, int], ...]]:
    """What a chance of j/16 to reach the target costs, for j = 0 to 16, and the payments.

    This assumes that the two forecasts come true in all rounds that are left. The payments of level
    j are at index j - 1.
    """
    if left == 0:
        return (0,) + (TARGET,) * _LEVELS, ()
    later = _routes(x, y, left - 1)[0]
    cost = [0]
    payments: list[tuple[int, int]] = []
    for j in range(1, _LEVELS + 1):
        start, end = max(0, 2 * j - _LEVELS), min(2 * j, _LEVELS)
        w, u, v = min(_price(x, y, later[i], later[2 * j - i]) for i in range(start, end + 1))
        cost.append(w)
        payments.append((u, v))
    return tuple(cost), tuple(payments)


def _reallocate(x: int, y: int, u: int, v: int, budget: int, balance: int) -> tuple[int, int]:
    """Use money beyond the budget to raise the product of the two payments."""
    if x == y or balance < budget:
        return u, v
    if x < y:
        second, first = _reallocate(y, x, v, u, budget, balance)
        return first, second
    least_u = (budget * u + balance - 1) // balance
    least_v = (budget * v + balance - 1) // balance

    def most(x: int, y: int, u: int) -> int:
        """The largest payment in the other order if this one pays u."""
        a = 2 * UNIT - (u * x + UNIT - 1) // UNIT
        return min(a, UNIT * (2 * UNIT - u) // y) if y else a

    corner = 2 * UNIT * UNIT * (UNIT - y) // (UNIT * UNIT - x * y)
    peak = UNIT * UNIT // x
    new = max(least_u, min(most(y, x, least_v), corner, peak))
    other = most(x, y, new)
    return (new, other) if new * other > u * v else (u, v)


def _guard(
    cash: int, balance: int, budget: int, planned: tuple[int, int], paid: tuple[int, int]
) -> int:
    """Hold back less if the plan could not go on after a full match otherwise."""
    if cash and budget <= balance:
        for least, most in zip(planned, paid, strict=True):
            if most > UNIT:
                required = (budget * least + balance - 1) // balance
                cash = min(cash, UNIT * (most - required) // (most - UNIT))
    return cash


def _follow(
    cases: int, offset: int, patterns: tuple[Signs, Signs], balance: int, left: int, cash: int = 0
) -> Choice | None:
    """The bet that both forecasts come true. None if they do not speak for this side."""
    gap = gap_of(offset, patterns)
    if gap <= 0:
        return None
    x, y = (ceiling_of(cases, pattern, gap) for pattern in patterns)
    cost, payments = _routes(x, y, left)
    level = max(1, bisect_right(cost, balance) - 1)
    u, v = payments[level - 1]
    budget = cost[level]
    bet: OrderBet | SlackBet | None = None
    paid = u, v
    if balance >= budget:
        allowed, ceiling, full = tolerance(cases, gap)
        if ceiling <= _LEAST_CASH and allowed and balance * full >= budget * max(u, v):
            bet, paid = SlackBet(patterns), (full, full)
    if bet is None:
        paid = _reallocate(x, y, u, v, budget, balance)
        bet = OrderBet((CaseList(*patterns[0], paid[0]), CaseList(*patterns[1], paid[1])))
    return Choice(_guard(max(_LEAST_CASH, cash), balance, budget, (u, v), paid), bet)


def _one_order(cases: int, offset: int, seen: Order, pattern: Signs) -> OrderBet | None:
    """The bet if only one order was seen so far: the same cases will differ in the other one."""
    up, down = pattern
    changed = up | down
    h, a = changed.bit_count(), up.bit_count()
    # Without `extra` the forecast is that every change turns around. Over both orders, that is no
    # loss at all. For BLOCK, the unseen order has to bring a few more wins to get above the margin.
    extra = min(a, max(1, (-2 * offset + SCALE // 2) // SCALE)) if offset < 0 else 0
    half = h - a + extra
    known = CaseList(up, down, 0)
    unseen: CaseList | Total
    if not extra:
        unseen = CaseList(down, up, 0)
    elif half < h:
        unseen = Total(changed, half, 0)
    else:
        unseen = CaseList(changed, 0, 0)
    gap = gap_of(offset, (known, unseen))
    if gap <= 0:
        return None
    limit = max(ceiling_of(cases, known, gap), ceiling_of(cases, unseen, gap))
    paid = 2 * UNIT * UNIT // (UNIT + limit)
    known, unseen = known._replace(pay=paid), unseen._replace(pay=paid)
    return OrderBet((unseen, known) if seen else (known, unseen))


def _support(cases: int, offset: int, left: int, bet: CountBet) -> tuple[int, OrderBet | None]:
    """A share for a second bet, so that a tight campaign can still be won if every case wins."""
    everyone = (1 << cases) - 1
    all_win = everyone, 0
    gap = gap_of(offset, (all_win, all_win))
    if gap <= 0:
        return 0, None
    limit = ceiling_of(cases, all_win, gap)
    goal = _routes(limit, limit, left - 1)[0][-1]
    most = 2 * UNIT * UNIT // (UNIT + limit)
    base = pay_count(cases, offset, bet, 0, everyone, 0)
    if not base < goal <= most:
        return 0, None
    share = (UNIT * (goal - base) + most - base - 1) // (most - base)
    return share, OrderBet((CaseList(everyone, 0, most), CaseList(everyone, 0, most)))


# --- the state ----------------------------------------------------------------


@dataclass
class _Past:
    """What a campaign remembers since it last began to learn. Only the choice of bets uses it.

    Entries with two values belong to PASS and BLOCK, or to the two orders. The signs are those of
    PASS: a win is a case that only the new version got right.
    """

    # Cases that did the same in every round: both right, both wrong, won for each side, and won
    # for PASS in one order but lost in the other.
    ones: int
    zeros: int
    always: list[int]
    flip: list[int]
    # The last complete result of each order, when it was last seen, and the round after which
    # neither has changed any more.
    patterns: list[Signs | None] = field(default_factory=lambda: [None, None])
    last: list[int] = field(default_factory=lambda: [0, 0])
    since: int = 0
    shock: bool = False  # the first round was too lopsided to be chance
    restart: Signs | None = None  # a new result that may repeat after a disturbance is over
    # Sums over the rounds.
    rounds: int = 0
    differing: int = 0
    lead: int = 0
    lead_squared: int = 0
    first: int = 0
    first_lead: int = 0
    passes: int = 0
    passes_squared: int = 0
    # The plan for few active cases of each side, with the number of cases that it is made for.
    expanded: bool = False
    plans: list[tuple[int, tuple[tuple[Boundary, ...], ...]] | None] = field(
        default_factory=lambda: [None, None]
    )


Forecasts = tuple[Signs | None, Signs | None]


@dataclass(frozen=True)
class _Report:
    """One round as sets of cases. The signs are those of PASS."""

    first: int  # 1 if the old version ran first, else -1
    wins: int
    losses: int
    ones: int
    zeros: int
    lost: int


def _is_graded(pair: Any) -> bool:
    """Two whole numbers, each 0 or 1. True and 1.0 equal 1, but they are refused."""
    return pair in ((0, 0), (0, 1), (1, 0), (1, 1)) and [type(x) for x in pair] == [int, int]


class Play:
    """One campaign. Every round holds one pair for each case, always in the same order of cases.

    The balances depend only on the arguments and on the rounds, so a campaign can be played again
    from its results, and nothing else has to be saved.
    """

    wealth: list[int]  # PASS and BLOCK, in whole units of 1/UNIT
    round: int  # rounds played so far

    def __init__(self, cases: int, rounds: int, margin: Fraction) -> None:
        if not (cases >= 1 and MIN_ROUNDS <= rounds <= MAX_ROUNDS and 0 < margin < 1):
            raise ValueError("cases, rounds or margin out of range")
        self.cases, self.rounds = cases, rounds
        self.wealth = [UNIT, UNIT]
        self.round = 0
        self._offsets = offsets(cases, margin)
        self._everyone = (1 << cases) - 1
        # With few rounds and a small margin, even a perfect campaign has little to win.
        self._weak = 2 * rounds * self._offsets[1] ** 2 < cases * SCALE * SCALE
        self._reserve = 0  # held back after a round with many lost pairs
        self._began_again = False
        self._past = self._forget()

    def advance(self, old_first: bool, pairs: Sequence[Pair]) -> None:
        """Play one complete round, with the pairs as (old, new) in both orders.

        Raises ValueError, and changes nothing, for a round that does not fit, and after a balance
        has reached TARGET: the verdict stands, and the proof stops both accounts there.
        """
        if max(self.wealth) >= TARGET:
            raise ValueError("a balance has reached the target, so the campaign is over")
        if self.round >= self.rounds:
            raise ValueError("more rounds than planned")
        if len(pairs) != self.cases:
            raise ValueError("a round must hold one pair for every case")
        if type(old_first) is not bool:
            raise ValueError("old_first must be True or False")
        if not all(pair is None or _is_graded(pair) for pair in pairs):
            raise ValueError("a pair must be two results of 0 or 1, or None")

        # The choices come first. They must not depend on this round, not even on the draw.
        forecasts = self._repeats()
        choices = self._stake(0, forecasts), self._stake(1, forecasts)

        report = self._read(old_first, pairs)
        order: Order = 0 if old_first else 1
        sides = (report.wins, report.losses), (report.losses, report.wins)
        # Both payments are known before a balance changes, so a refused bet leaves no half round.
        paid = [
            UNIT
            if choice is None
            else pay(self.cases, offset, choice, order, good, bad | report.lost)
            for offset, choice, (good, bad) in zip(self._offsets, choices, sides, strict=True)
        ]
        self.wealth = [w * factor // UNIT for w, factor in zip(self.wealth, paid, strict=True)]
        self.round += 1
        excess = max(0, 2 * report.lost.bit_count() - self.cases)
        self._reserve = 7 * UNIT * excess // (8 * self.cases)
        # A round without any result teaches nothing. It still counts as a round.
        if report.lost != self._everyone:
            self._learn(report, forecasts)

    @staticmethod
    def _read(old_first: bool, pairs: Sequence[Pair]) -> _Report:
        sets: dict[Pair, int] = {}
        for i, pair in enumerate(pairs):
            sets[pair] = sets.get(pair, 0) | 1 << i
        return _Report(
            first=1 if old_first else -1,
            wins=sets.get((0, 1), 0),
            losses=sets.get((1, 0), 0),
            ones=sets.get((1, 1), 0),
            zeros=sets.get((0, 0), 0),
            lost=sets.get(None, 0),
        )

    def _forget(self) -> _Past:
        """The past of a campaign that has learned nothing. The balances and rounds stay."""
        everyone = self._everyone
        return _Past(everyone, everyone, [everyone, everyone], [everyone, everyone])

    # --- choosing ---

    def _repeats(self) -> Forecasts | None:
        """The results that are expected to repeat, one for each order, or None.

        One of the two is None if that order was not seen yet.
        """
        past = self._past
        t = past.rounds
        if t <= past.since:
            return None
        span = t - past.since
        if past.restart is not None:
            return past.restart, past.restart
        a, b = past.patterns
        same_cases = a is None or b is None or (a[0] | a[1]) == (b[0] | b[1])
        if past.shock and not past.since and same_cases:
            return a, b
        early = a is not None and b is not None and a != b and same_cases
        if span < (3 if early else 4) or (past.since and span < 12):
            return None
        a, b = a or b, b or a
        if a is None or b is None:
            return None
        # Every case must have done the same so far, or be part of a pattern.
        if self._everyone & ~(past.ones | past.zeros | a[0] | a[1] | b[0] | b[1]):
            return None
        if a != b and abs(past.first) > t - 4 and (a[0] | a[1]) != (b[0] | b[1]):
            return None
        return a, b

    def _stake(self, side: Side, forecasts: Forecasts | None) -> Choice | None:
        """The bet of one side for this round. None keeps the balance as it is."""
        balance, left = self.wealth[side], self.rounds - self.round
        if balance << left < TARGET:
            return None  # a balance can at most double in a round, so this one is too late
        # If one round without a gain is the end, holding money back only does harm.
        urgent = balance << (left - 1) < TARGET
        choice = self._choose(side, forecasts, urgent)
        if choice is None:
            return None
        return choice._replace(cash=0 if urgent else max(self._reserve, choice.cash))

    def _choose(self, side: Side, forecasts: Forecasts | None, urgent: bool) -> Choice | None:
        past, offset = self._past, self._offsets[side]
        balance, left = self.wealth[side], self.rounds - self.round
        everyone = self._everyone
        if urgent and past.rounds and past.always[side] == everyone:
            all_win = everyone, 0
            choice = _follow(self.cases, offset, (all_win, all_win), balance, left)
            if choice is not None:
                return choice
        if forecasts is None:
            return self._count(side, urgent)
        first, second = (
            pattern if pattern is None or side == 0 else (pattern[1], pattern[0])
            for pattern in forecasts
        )
        if first is not None and second is not None:
            settled = past.rounds > 6 or past.shock or past.restart is not None
            cash = 0 if settled else UNIT // 4
            return _follow(self.cases, offset, (first, second), balance, left, cash)
        if first is not None:
            bet = _one_order(self.cases, offset, 0, first)
        elif second is not None:
            bet = _one_order(self.cases, offset, 1, second)
        else:
            return None
        if bet is None:
            return None
        cash = UNIT // 8
        if past.rounds == 1:
            if past.zeros and past.ones:
                cash = 3 * UNIT // 4
            else:
                full = bet.forecasts[0].pay
                tight = balance * full ** (left - 1) < TARGET * UNIT ** (left - 1)
                cash = UNIT // 4 if tight else UNIT // 2
        return Choice(cash, bet)

    def _count(self, side: Side, urgent: bool) -> Choice:
        """The bet on the number of wins, if no complete result is expected to repeat."""
        past, offset = self._past, self._offsets[side]
        everyone, t, left = self._everyone, past.rounds, self.rounds - self.round
        points = max(1, _log(TARGET) - _log(self.wealth[side]))
        missing = max(1, points * 11357 // _LOG)  # 11357 is about SCALE times the logarithm of 2
        active = everyone ^ (past.ones | past.zeros)
        n = active.bit_count() if t else self.cases

        # Cases that have always turned around with the order. A few may be chance, so they count
        # only if they are many, or many and mostly in the same direction.
        switch = past.flip[0] | past.flip[1]
        h = switch.bit_count()
        slope = past.flip[0].bit_count() - past.flip[1].bit_count()
        early = h >= 4 and h * h >= 4 * n and 4 * abs(slope) >= 3 * h
        quick = early and t >= 3 and abs(past.first) <= t - 2
        confirmed = t >= 6 and abs(past.first) <= t - 4 and h >= 2 and h * h >= 2 * n
        if not (quick or confirmed):
            h = switch = slope = 0

        # Cases that have always won. They already count as fixed for the spread before the bet
        # needs them to win again: that takes more evidence than independent cases would give.
        sign = 1 - 2 * side
        wins = past.always[side]
        k = wins.bit_count()
        others = n - h
        lead = past.lead - past.first * slope
        fixed = k if t >= 2 and k >= 2 and k * k >= others and offset + k * SCALE > 0 else 0
        if (
            t < 4
            or not fixed
            or k * (2 * t * others) ** t < 4 * others * (past.differing - t * h + sign * lead) ** t
        ):
            k = wins = 0

        planned = self._planned(side, points, active, n)
        if planned is not None and not (wins or h):
            return planned

        # What is left after the cases that turn around. 1/4 of a round in which each 6th case
        # differs is added, so that a quiet first round does not count for too much.
        count = 24 * (past.differing - t * h) + self.cases - h
        count = count * SCALE // (24 * t + 6)
        sums = _Sums(
            rounds=t,
            lead=sign * lead,
            lead_squared=past.lead_squared - 2 * slope * past.first_lead + t * slope * slope,
            first=past.first,
            first_lead=sign * (past.first_lead - t * slope),
            passes=past.passes,
            passes_squared=past.passes_squared,
        )
        move, spread, caution, extra_lead = _forecast(sums, others, offset, count, fixed)
        spread = min(spread, self.cases * SCALE)
        if not t:
            spread = isqrt(4 * self.cases * SCALE * SCALE // 25)
        signal = max(1, abs(offset) + extra_lead)
        distance, length = _shape(missing, left, t, signal, count - k * SCALE, spread, caution, k)
        if not t:
            length = self.cases * SCALE
        cap = self.cases + 10

        def limits(credit: int, longer: int, needs_wins: int) -> tuple[Boundary, Boundary]:
            middle = offset + credit + distance
            return (
                _boundaries(middle - move, longer, cap, needs_wins),
                _boundaries(middle + move, longer, cap, needs_wins),
            )

        cash = UNIT // 128 + (UNIT // (10 * (t + 2)) if left > 3 else 0)
        if not t and not self._weak:
            cash = UNIT // 4
        if past.shock and not h and t <= 5 and extra_lead <= 0:
            cash = 3 * UNIT // 4
        if not t and self._weak:
            most = self.cases * SCALE * SCALE
            cash = UNIT - (UNIT - cash) * (2 * self.rounds * self._offsets[1] ** 2) // most

        both = limits(k * SCALE, length, wins or h)
        if wins or h:
            need = wins | (switch & past.flip[side]), wins | (switch & past.flip[1 - side])
            bet = CountBet(everyone ^ (wins | switch), need, both)
            if t > 7:
                return Choice(cash, bet)
            # Early on, a part stays on a bet that no single case can spoil.
            plain = CountBet(everyone, None, limits(0, length + k * SCALE, 0))
            return Choice(cash, bet, UNIT // 4 ** max(1, t - 3), plain)
        few = t > _LEARN and n <= _SMALL and not past.expanded
        bet = CountBet(active if few else everyone, None, both)
        if urgent and not t:
            share, other = _support(self.cases, offset, left, bet)
            return Choice(0, bet, share, other)
        return Choice(cash, bet)

    def _planned(self, side: Side, points: int, active: int, n: int) -> Choice | None:
        """The bet from the plan for few active cases, if there is one for this many cases.

        The plan is made once, after 5 rounds, and even if this round does not use it.
        """
        past, left = self._past, self.rounds - self.round
        offset, t = self._offsets[side], past.rounds
        if t == _LEARN and 1 <= n <= _SMALL and past.plans[side] is None:
            count = _plan_count(n, t, past.differing)
            past.plans[side] = n, _plan(n, offset, count, left, self.cases - n)
        plan = past.plans[side]
        if plan is None or plan[0] != n:
            return None
        row = plan[1][left]
        boundary = row[min(len(row), max(1, (points + _GRAIN // 2) // _GRAIN)) - 1]
        both = boundary, boundary
        # The first bet pays nothing if a case that was always the same loses, and a lost pair is a
        # loss. So three eighths of the money go on the second bet, which counts all cases. With a
        # smaller share the verdict comes a little sooner while nothing is lost, but then one lost
        # pair can take back several doublings.
        return Choice(
            UNIT // 128,
            CountBet(active, None, both),
            3 * UNIT // 8,
            CountBet(self._everyone, None, both),
        )

    # --- learning ---

    def _learn(self, report: _Report, forecasts: Forecasts | None) -> None:
        """Remember one round. `forecasts` are those that were made before this round."""
        wins, losses, lost = report.wins, report.losses, report.lost
        differing = wins | losses
        lead = wins.bit_count() - losses.bit_count()
        # The lead of this round is not more than twice the margin, as if nothing had changed.
        calm = abs(lead) * SCALE <= 2 * self._offsets[0]
        expected = None if forecasts is None else forecasts[0] or forecasts[1]
        known = expected[0] | expected[1] if expected else 0
        within = expected is not None and not differing & ~known
        fewer = within and differing != known

        past, snapshot = self._past, None
        if not self._began_again and past.rounds >= 3 and not lost:
            switch = past.flip[0] | past.flip[1]
            h = switch.bit_count()
            active = (self._everyone ^ (past.ones | past.zeros)).bit_count()
            if h >= 4 and h * h >= 3 * active and 4 * (differing & switch).bit_count() <= h:
                # Most cases that turned around with the order tie now, so the disturbance is over
                # and the past would mislead. This happens at most once in a campaign.
                if past.shock and not past.since and within and calm:
                    snapshot = wins, losses
                past = self._past = self._forget()
                self._began_again = True

        past.rounds += 1
        if past.rounds > _LEARN and (past.ones & ~report.ones or past.zeros & ~report.zeros):
            past.expanded = True
        past.ones &= report.ones
        past.zeros &= report.zeros
        past.always[0] &= wins
        past.always[1] &= losses
        past.flip[0] &= wins if report.first == 1 else losses
        past.flip[1] &= losses if report.first == 1 else wins
        past.differing += (differing | lost).bit_count()

        if snapshot is not None:
            past.restart = snapshot
        if past.restart is not None:
            if lost or past.restart != (wins, losses):
                past.restart = None
        elif fewer and calm and not past.since and not lost:
            past.restart = wins, losses  # this may be the new normal

        if lost:
            past.patterns = [None, None]
            past.last = [0, 0]
            past.since = past.rounds
        else:
            self._remember(report, lead)
        past.lead += lead
        past.lead_squared += lead * lead
        past.first_lead += lead * report.first
        past.first += report.first
        passes = 2 * report.ones.bit_count() + (differing | lost).bit_count()
        past.passes += passes
        past.passes_squared += passes * passes

    def _remember(self, report: _Report, lead: int) -> None:
        """Compare a round without lost pairs with the last one of the same order."""
        past = self._past
        if past.rounds == 1 and lead and lead * lead >= 4 * past.differing:
            surprise = min(abs(lead) * SCALE, abs(lead * SCALE + 2 * self._offsets[0]))
            if self._weak or surprise**2 >= 9 * SCALE * SCALE * past.differing:
                past.shock = True
        order = 0 if report.first == 1 else 1
        signs = report.wins, report.losses
        if past.patterns[order] != signs:
            past.since = max(past.since, past.last[order])
            past.patterns[order] = signs
        past.last[order] = past.rounds
