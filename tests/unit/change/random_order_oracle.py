"""What a bet of the random-order rule may pay, written a second time, for a few cases.

This file uses nothing from src/arci. It does not follow the program either: it goes back to the
definitions and works in exact fractions, which is slow but short.

- The count payoff is a random walk, one step at a time.
- A limit is the maximum over all ways to split a shortfall. It is searched, not solved.
- `most_on_average` goes back to the model itself. It takes every law in quarters for every case and
  for both orders, and gives the largest mean payment that a false claim allows.

A result of a case is a sign: 1 for a win of the side, -1 for a loss and 0 for a tie. Payments are
fractions of the stake, and shortfalls are numbers of cases.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from fractions import Fraction
from functools import cache
from heapq import heapify, heappop, heappush
from itertools import product
from math import comb

Boundary = tuple[int, int]
Interval = tuple[Fraction, Fraction]  # a value lies between the two
Signs = tuple[int, ...]

WIDTH = Fraction(1, 2048)  # how closely a searched maximum is enclosed


# --- the count payoff ---------------------------------------------------------


@cache
def walk(a: int, b: int) -> Fraction:
    """The payoff R(a, b): a fair walk that ends with b - a at a = 0, and with nothing at b = 0."""
    if b <= 0:
        return Fraction(0)
    if a <= 0:
        return Fraction(b - a)
    return (walk(a - 1, b) + walk(a, b - 1)) / 2


@cache
def mean_payoff(n: int, x: Fraction, boundary: Boundary) -> Fraction:
    """The mean payoff if n cases win or lose with the same chance, x cases together on average.

    Above n it goes on as a line with slope one, and below -n as a constant.
    """
    a, b = boundary
    if x > n:
        return mean_payoff(n, Fraction(n), boundary) + x - n
    chance = min(Fraction(1), abs(x) / n)
    return sum(
        (
            comb(n, j)
            * chance**j
            * (1 - chance) ** (n - j)
            * (walk(a - j, b) if x > 0 else walk(a, b - j))
            for j in range(n + 1)
        ),
        Fraction(0),
    )


def largest_product(
    rising: Callable[[Fraction], Fraction],
    falling: Callable[[Fraction], Fraction],
    start: Fraction,
    end: Fraction,
) -> Interval:
    """The maximum of rising(u) * falling(u) from start to end.

    On a short stretch, the product is at most the rising part at its end times the falling part at
    its start. The stretch with the largest such value is cut in half until it is good enough.
    """

    def entry(left: Fraction, right: Fraction) -> tuple[Fraction, Fraction, Fraction]:
        return -rising(right) * falling(left), left, right

    best = max(rising(start) * falling(start), rising(end) * falling(end))
    queue = [entry(start, end)]
    heapify(queue)
    while -queue[0][0] - best > WIDTH:
        _, left, right = heappop(queue)
        middle = (left + right) / 2
        best = max(best, rising(middle) * falling(middle))
        heappush(queue, entry(left, middle))
        heappush(queue, entry(middle, right))
    return best, max(best, -queue[0][0])


@cache
def limit(n: int, y: Fraction, boundary: Boundary, depth: int, omitted: int) -> Interval:
    """The largest mean of a count bet in one order.

    All cases together win y more than was asked. n cases are counted, and `omitted` others have a
    threshold. If those fall short by u cases, each of them misses with a chance of
    u / (depth * omitted), and the counted cases are u better than y. If not all cases are counted,
    cases that always tie are added until there are B of them.
    """
    if omitted or depth == 2:
        n = max(n, boundary[1])
    if not omitted or y >= n:
        exact = mean_payoff(n, y, boundary)
        return exact, exact
    room = Fraction(depth * omitted)
    return largest_product(
        lambda u: mean_payoff(n, y + u, boundary),
        lambda u: (1 - u / room) ** omitted,
        Fraction(0),
        min(room, n - y),
    )


def count_factor(
    n: int,
    offset: Fraction,
    now: Boundary,
    other: Boundary,
    depth: int,
    omitted: tuple[int, int],
    payoff: Fraction,
) -> Interval:
    """The best fair payment for a payoff, in the order that was drawn.

    Small payoffs are paid in proportion. A large one is capped, so that together with the payment
    of the other order at the mirrored shortfall it is not more than twice the stake.
    """
    shift = Fraction((now[1] - now[0]) - (other[1] - other[0]), 2)

    def here(z: Fraction) -> Interval:
        return limit(n, z - offset - shift, now, depth, omitted[0])

    def there(z: Fraction) -> Interval:
        return limit(n, z - offset + shift, other, depth, omitted[1])

    zero = Fraction(0)
    low, high = here(zero)[0] + there(zero)[0], here(zero)[1] + there(zero)[1]
    line = 2 * payoff / high, 2 * payoff / low
    if payoff <= here(zero)[0]:
        return line
    # The distance at which the limit of this order reaches the payoff, between two bounds.
    left, right = zero, max(n, *now) + offset + shift + payoff
    while right - left > WIDTH:
        middle = (left + right) / 2
        if here(middle)[1] < payoff:
            left = middle
        else:
            right = middle
    smallest = left
    while here(right)[0] < payoff:
        right += WIDTH
    cap = 2 - 2 * there(-smallest)[1] / low, 2 - 2 * there(-right)[0] / high
    return min(line[0], cap[0]), min(line[1], cap[1])


# --- complete forecasts -------------------------------------------------------


@cache
def match_chance(ties: int, wins: int, shortfall: Fraction) -> Interval:
    """The largest chance that `ties` cases do not lose and `wins` cases win.

    Together they fall short of this by `shortfall` cases on average. A case that must win falls
    short by two if it loses.
    """
    if shortfall > ties + 2 * wins:
        return Fraction(0), Fraction(0)

    def of_ties(u: Fraction) -> Fraction:
        return (1 - (shortfall - u) / ties) ** ties if ties else Fraction(1)

    def of_wins(u: Fraction) -> Fraction:
        return (1 - u / (2 * wins)) ** wins if wins else Fraction(1)

    start = max(Fraction(0), shortfall - ties)
    end = min(shortfall, Fraction(2 * wins))
    if start == end:
        exact = of_ties(start) * of_wins(start)
        return exact, exact
    return largest_product(of_ties, of_wins, start, end)


# --- the model ----------------------------------------------------------------

QUARTERS = 4
# The chances of a loss, a tie and a win of one case, in quarters.
LAWS = [
    (loss, QUARTERS - loss - win, win)
    for loss in range(QUARTERS + 1)
    for win in range(QUARTERS + 1 - loss)
]


def results(cases: int) -> Iterator[Signs]:
    """All results of a launch pair, in the order that `best_means` reads them."""
    return product((-1, 0, 1), repeat=cases)


def best_means(cases: int, values: Mapping[Signs, int]) -> dict[int, int]:
    """The largest mean value for each sum of the means of the signs, over all laws in quarters.

    The sum is in quarters, and the value is multiplied by 4**cases.
    """
    best: dict[int, int] = {}

    def fix(rest: list[int], total: int) -> None:
        if len(rest) == 1:
            best[total] = max(best.get(total, rest[0]), rest[0])
            return
        third = len(rest) // 3
        losses, ties, wins = rest[:third], rest[third : 2 * third], rest[2 * third :]
        for loss, tie, win in LAWS:
            fix(
                [loss * x + tie * y + win * z for x, y, z in zip(losses, ties, wins, strict=True)],
                total + win - loss,
            )

    fix([values[signs] for signs in results(cases)], 0)
    return best


def most_on_average(
    cases: int, first: Mapping[Signs, int], second: Mapping[Signs, int], allowed: int
) -> Fraction:
    """The largest mean over a fair draw of the order, if the claim of the side is false.

    `first` and `second` hold what every result gives in the two orders. The claim is false if the
    sums of the means of both orders are together at most `allowed` quarters.
    """
    one, two = best_means(cases, first), best_means(cases, second)
    pairs = (one[x] + two[y] for x in one for y in two if x + y <= allowed)
    return Fraction(max(pairs), 2 * QUARTERS**cases)
