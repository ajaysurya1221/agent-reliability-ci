"""How large can the chance of a wrong verdict get? Small campaigns, with exact fractions only.

    python -m bench.random_cases.lean.exact

This is no part of the proof, and it needs no Lean. It has the formulas of the contract once more,
but nothing of ARCI. In each small campaign, nature may choose the 2N laws of each pair as it likes,
and they may depend on everything that happened before. Each chance in a law is a multiple of
1/`steps`. The search covers all these ways and finds the largest chance of a wrong verdict. It is
never above 1/40.

After that there are campaigns whose chance comes as near to 1/40 as you like, so no smaller limit
holds for all. At the end there are the numbers of the contract for stakes that change. There the
limit fails.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from fractions import Fraction as F
from functools import cache
from itertools import product
from math import ceil, comb, floor, prod
from typing import NamedTuple

S = 10**7
U = 2**56
CAP = 2**30 * U
LIMIT = F(1, 40)
PASS, BLOCK = 1, -1  # s in the contract

# The results of a pair: only the new version passes, both do the same, only the old one, lost.
RESULTS: tuple[int | None, ...] = (1, 0, -1, None)
Last = tuple[int, int | None] | None  # the case and the result of the last pair
Row = tuple[int, ...]


class Offer(NamedTuple):
    draw: Row  # the draw tickets of each case
    cash: Row  # its cash tickets, here the same for each account


class Rule(NamedTuple):
    """A small rule. Only the side whose verdict could be wrong is here.

    The other verdict could only come first and take a wrong one away.
    """

    name: str
    side: int
    margin: F
    pairs: int
    stakes: Row
    weights: Row
    tickets: Callable[[Last], Offer]
    group: int = 1  # so many pairs run at the same time, after the first one
    allowed: int = 1


# --- the rule --------------------------------------------------------------------


def balance(rule: Rule, stake: int, before: int, offer: Offer, case: int, x: int | None) -> int:
    """The payment of the contract, with every rounding."""
    s, m, b = rule.side, rule.margin, stake
    r, c = offer.draw[case], offer.cash[case]
    total_r, total_c, n = sum(offer.draw), sum(offer.cash), len(offer.draw)
    price = S - floor(m * S) if s == PASS else S + ceil(m * S)
    gain = 0 if x is None else 1 + s * x
    kept = floor(F(U * (S - b) * c * total_r, S * total_c * r))
    won = floor(F(U * b * gain * total_r, price * n * r))
    return min(CAP, floor(F(before * (kept + won), U)))


def there(rule: Rule, balances: Row) -> bool:
    total = sum(w * v for w, v in zip(rule.weights, balances, strict=True))
    return total >= 40 * U * sum(rule.weights)


def group_ends(rule: Rule, played: int) -> bool:
    return (played - 1) % rule.group == 0 or played == rule.pairs


def broken(rule: Rule, results: tuple[int | None, ...]) -> bool:
    lost = [x is None for x in results]
    three = any(all(lost[i : i + 3]) for i in range(len(lost) - 2))
    return lost[0] or three or sum(lost) > rule.allowed


def counted(side: int, x: int | None) -> int:
    """A lost pair counts against the verdict of the side."""
    return -side if x is None else x


def wrong(rule: Rule, losses: F, played: int) -> bool:
    """Whether the verdict of the side is wrong for this sum of losses."""
    return rule.side * (rule.margin - losses / played) <= 0


# --- one way of nature, course by course -------------------------------------------

Law = tuple[F, ...]  # the chances of RESULTS
Pair = tuple[int, bool, int | None]  # the case, whether the old version ran first, the result
# From all earlier pairs to the 2N laws: by the case, first for "the old version runs first".
Nature = Callable[[tuple[Pair, ...]], list[tuple[Law, Law]]]


def loss(side: int, laws: list[tuple[Law, Law]]) -> F:
    """Minus the mean of x over all cases and both orders. All 2N laws count alike."""
    terms = [
        p * counted(side, x)
        for both in laws
        for law in both
        for p, x in zip(law, RESULTS, strict=True)
    ]
    return -sum(terms, F(0)) / (2 * len(laws))


def courses(rule: Rule, nature: Nature) -> Iterator[tuple[F, bool]]:
    """All courses of a campaign with their chances, and whether they end in a wrong verdict."""

    def go(past: tuple[Pair, ...], chance: F, v: Row, losses: F) -> Iterator[tuple[F, bool]]:
        played = len(past) + 1
        offer = rule.tickets((past[-1][0], past[-1][2]) if past else None)
        laws = nature(past)
        losses += loss(rule.side, laws)
        for case, both in enumerate(laws):
            for old_first, law in zip((True, False), both, strict=True):
                for p, x in zip(law, RESULTS, strict=True):
                    if not p:
                        continue
                    part = chance * F(offer.draw[case], sum(offer.draw)) * F(1, 2) * p
                    after = tuple(
                        balance(rule, b, old, offer, case, x)
                        for b, old in zip(rule.stakes, v, strict=True)
                    )
                    now = (*past, (case, old_first, x))
                    if group_ends(rule, played):
                        error = broken(rule, tuple(y for _, _, y in now))
                        if error or there(rule, after) or played == rule.pairs:
                            verdict = not error and there(rule, after)
                            yield part, verdict and wrong(rule, losses, played)
                            continue
                    yield from go(now, part, after, losses)

    yield from go((), F(1), (U,) * len(rule.stakes), F(0))


def chance_of_wrong(rule: Rule, nature: Nature) -> F:
    found = list(courses(rule, nature))
    assert sum(p for p, _ in found) == 1
    return sum((p for p, bad in found if bad), F(0))


# --- all ways of nature --------------------------------------------------------------


State = tuple[int, Row, Last, int, int]  # pairs, balances, the last pair, lost in all, in a row


class Found(NamedTuple):
    chance: F
    nature: Nature
    ways: int  # for one pair: so many choices of its 2N laws


def largest(rule: Rule, steps: int) -> Found:
    """The largest chance of a wrong verdict over all laws with chances in steps of 1/`steps`.

    It goes backwards from the last pair. The payment does not depend on the order, and neither do
    these tickets. So the two laws of a case count only as their sum, and that is any way to spread
    2 `steps` parts over the four results.
    """
    n = len(rule.tickets(None).draw)
    whole = 2 * steps
    unit = n * whole  # a loss is a whole number of 1/unit
    # All sums of the two laws of a case, by the sum of x that they give.
    sums: dict[int, list[Row]] = {}
    for a, b, c in product(range(whole + 1), repeat=3):
        if a + b + c <= whole:
            parts = (a, b, c, whole - a - b - c)
            mean = sum(p * counted(rule.side, x) for p, x in zip(parts, RESULTS, strict=True))
            sums.setdefault(mean, []).append(parts)

    # A side cannot get to 40 any more if the best factors for all pairs that are left do not do it.
    def best_factor(stake: int) -> int:
        offers = [rule.tickets(None)]
        offers += [rule.tickets((i, x)) for i in range(n) for x in RESULTS]
        return max(
            balance(rule, stake, U, o, i, x) for o in offers for i in range(n) for x in RESULTS
        )

    top = [best_factor(b) for b in rule.stakes]

    def hopeless(v: Row, left: int) -> bool:
        reach = sum(
            w * F(x) * F(f, U) ** left for w, x, f in zip(rule.weights, v, top, strict=True)
        )
        return reach < 40 * U * sum(rule.weights)

    @cache
    def follow(state: State, case: int, x: int | None) -> State | bool | None:
        """The state after this pair, or True for a verdict, or None if none can come any more."""
        t, v, last, lost, row = state
        offer = rule.tickets(last)
        after = tuple(
            balance(rule, b, old, offer, case, x) for b, old in zip(rule.stakes, v, strict=True)
        )
        lost, row = (lost + 1, row + 1) if x is None else (lost, 0)
        if (t == 0 and x is None) or row == 3 or lost > rule.allowed:
            return None
        if group_ends(rule, t + 1) and there(rule, after):
            return True
        if t + 1 == rule.pairs or hopeless(after, rule.pairs - t - 1):
            return None
        return t + 1, after, (case, x), lost, row

    @cache
    def of_case(state: State, case: int, mean: int, losses: int) -> tuple[F, Row]:
        """The best sum of two laws for this case, if it has to give this sum of x."""
        t = state[0]
        value: list[F] = []
        for x in RESULTS:
            after = follow(state, case, x)
            if after is None:
                value.append(F(0))
            elif after is True:
                value.append(F(wrong(rule, F(losses, unit), t + 1)))
            else:
                assert isinstance(after, tuple)
                value.append(best(after, losses)[0])
        return max(
            (sum((p * v for p, v in zip(parts, value, strict=True)), F(0)) / whole, parts)
            for parts in sums[mean]
        )

    @cache
    def best(state: State, losses: int) -> tuple[F, tuple[Row, ...]]:
        """The largest chance from here on, and the choice for this pair, for this sum of losses."""
        draw = rule.tickets(state[2]).draw
        found: tuple[F, tuple[Row, ...]] = (F(-1), ())
        for means in product(sums, repeat=n):
            now = losses - sum(means)
            chosen = [of_case(state, i, mean, now) for i, mean in enumerate(means)]
            chance = sum(
                (F(r, sum(draw)) * c for r, (c, _) in zip(draw, chosen, strict=True)), F(0)
            )
            found = max(found, (chance, tuple(parts for _, parts in chosen)))
        return found

    start: State = (0, (U,) * len(rule.stakes), None, 0, 0)

    def split(parts: Row) -> tuple[Law, Law]:
        """Two laws in steps of 1/`steps` that have this sum."""
        first: list[int] = []
        for p in parts:
            first.append(min(p, steps - sum(first)))
        return (
            tuple(F(p, steps) for p in first),
            tuple(F(p - q, steps) for p, q in zip(parts, first, strict=True)),
        )

    def nature(past: tuple[Pair, ...]) -> list[tuple[Law, Law]]:
        state, losses = start, 0
        for case, _, x in past:
            parts = best(state, losses)[1]
            losses -= sum(
                p * counted(rule.side, y)
                for row in parts
                for p, y in zip(row, RESULTS, strict=True)
            )
            after = follow(state, case, x)
            if not isinstance(after, tuple):  # no wrong verdict can come any more
                return [split((0, whole, 0, 0))] * n
            state = after
        return [split(parts) for parts in best(state, losses)[1]]

    return Found(best(start, 0)[0], nature, comb(steps + 3, 3) ** (2 * n))


# --- the campaigns -----------------------------------------------------------------


def one_case(_: Last) -> Offer:
    return Offer((1,), (1,))


def even(_: Last) -> Offer:
    return Offer((1, 1), (1, 1))


def uneven(_: Last) -> Offer:
    """Case 1 is drawn nine times as often as case 0."""
    return Offer((1, 9), (1, 1))


def learning(last: Last) -> Offer:
    """The tickets follow from the last pair: its case, and whether the versions differed."""
    if last is None or last[1] == 0:
        return Offer((1, 3), (2, 1))
    return Offer((5, 1), (1, 4)) if last[0] == 0 else Offer((1, 1), (1, 1))


LEARNS = "follow the last pair"
# Each rule with the steps of the chances in its laws, and the largest chance that the search finds.
# The table in README.md has the same names and numbers.
SMALL = (
    (Rule("equal", PASS, F(1, 2), 3, (9_000_000,), (1,), even), 4, F(1, 64)),
    (Rule("one case", PASS, F(1, 2), 6, (9_000_000,), (1,), one_case), 4, F(73, 4096)),
    (Rule("uneven", PASS, F(1, 2), 3, (9_000_000,), (1,), uneven), 2, F(17, 800)),
    (
        Rule(LEARNS, PASS, F(1, 2), 4, (9_000_000, 4_000_000), (3, 1), learning),
        2,
        F(79, 4608),
    ),
    (
        Rule(
            "the same, two pairs at once",
            PASS,
            F(2, 3),
            3,
            (9_999_999, 5_000_000),
            (1, 1),
            learning,
            group=2,
        ),
        2,
        F(27, 2048),
    ),
    (Rule("one case", BLOCK, F(1, 20), 6, (9_900_000,), (1,), one_case), 4, F(5, 256)),
    (Rule("uneven", BLOCK, F(1, 10), 3, (9_900_000,), (1,), uneven), 4, F(359, 16000)),
    (
        Rule(LEARNS, BLOCK, F(1, 10), 4, (9_000_000, 4_000_000), (3, 1), learning),
        2,
        F(11, 768),
    ),
)

NEW, TIE, OLD = ((F(1), F(0), F(0), F(0)), (F(0), F(1), F(0), F(0)), (F(0), F(0), F(1), F(0)))


def search() -> list[tuple[Rule, int, Found]]:
    found: list[tuple[Rule, int, Found]] = []
    print(f"verdict  {'tickets':29}cases  margin  pairs  laws of a pair   largest chance")
    for rule, steps, chance in SMALL:
        top = largest(rule, steps)
        assert top.chance == chance <= LIMIT, (rule, top.chance)
        # Play this way of nature once more, course by course, with the loss of the model.
        assert chance_of_wrong(rule, top.nature) == chance
        side = "PASS" if rule.side == PASS else "BLOCK"
        n = len(rule.tickets(None).draw)
        print(
            f"{side:8} {rule.name:29}{n:4}{rule.margin!s:>9}{rule.pairs:7}{top.ways:15,}"
            f"{top.chance!s:>14} = {float(top.chance):.6f}",
            flush=True,
        )
        found.append((rule, steps, top))
    return found


def example() -> None:
    """The two examples of Cases/Example.lean."""
    rule = Rule("steady", PASS, F(1, 2), 3, (9_000_000,), (1,), even)
    assert chance_of_wrong(rule, lambda _: [(NEW, OLD), (OLD, OLD)]) == F(1, 64)
    rule = Rule("uneven", PASS, F(3, 8), 4, (9_999_999,), (1,), even)
    found = chance_of_wrong(rule, lambda past: [(NEW, TIE if len(past) % 2 else OLD), (OLD, OLD)])
    assert found == F(3, 256)
    print("The two examples in Lean: a wrong PASS has a chance of 1/64 and of 3/256")


def near_offer(side: int, k: int) -> Offer:
    if side == PASS:
        return Offer((k, *(13 * k + 1,) * 3), (1000 * k, 1, 1, 1))
    return Offer((117 * k + 9, k, k, k), (1, *(1000 * k,) * 3))


def near_limit(side: int, k: int) -> F:
    """One pair of 4 cases. A wrong verdict has the chance k/(40k + 3), for each k from 1 on.

    The margin is 1/2, and so is the loss: only the new version passes in case 0, and only the old
    one in the other three. PASS comes if case 0 is drawn, and BLOCK if it is not. This is the
    reason for all k, with R and r as in the contract. The drawn case has X = 2, and D is S/2 for
    PASS and 3S/2 for BLOCK.

    - PASS: R/r = 40 + 3/k. `won` is U R/(2r), rounded down, so at least 20 U. `kept` is
      U/2 * 1000k/(1000k + 3) * R/r, and 1000k (40k + 3) >= 40k (1000k + 3). So it is at least 20 U.
    - BLOCK: R/r = 120 + 9/k. `won` is U R/(6r), so at least 20 U. `kept` is
      U/2 * 1000k/(3000k + 1) * R/r, and 1000 (120k + 9) >= 40 (3000k + 1). So it is at least 20 U.

    So the balance is at least 40 U. In the other cases X = 0, and the balance is below U.
    """
    offer = near_offer(side, k)
    offers: dict[Last, Offer] = {None: offer}
    rule = Rule("near 1/40", side, F(1, 2), 1, (S // 2,), (1,), offers.__getitem__)
    found = chance_of_wrong(rule, lambda _: [(NEW, NEW), *[(OLD, OLD)] * 3])
    assert found == F(k, 40 * k + 3) < LIMIT
    return found


def no_smaller_limit() -> None:
    for side, power in product((PASS, BLOCK), range(61)):
        near_limit(side, 10**power)
    found = float(near_limit(PASS, 10**6))
    print(
        "One pair of 4 cases: PASS and BLOCK can each be wrong with the chance k/(40k + 3).\n"
        f"For k = 10^6 this is {found:.10f}. So no smaller limit holds"
    )


def changing_stakes() -> None:
    """The stakes must stay the same. These are the campaigns of Cases/Changing.lean."""

    def after(margin: F, v: int, stake: int, x: int) -> int:
        rule = Rule("one pair", PASS, margin, 1, (stake,), (1,), one_case)
        return balance(rule, stake, v, one_case(None), 0, x)

    # The first pair has a loss of 2/10 and a tenth at stake, the second one a loss of 0 and nine
    # tenths. So the mean loss is the margin, 1/10.
    m = F(1, 10)
    first = {0: after(m, U, S // 10, 0), -1: after(m, U, S // 10, -1)}
    mean = sum(p * after(m, first[x], 9 * S // 10, 0) for x, p in ((0, F(8, 10)), (-1, F(2, 10))))
    without_rounding = prod((1 + F(1, 9) * (m - F(2, 10)), 1 + F(9, 9) * (m - 0)))
    assert without_rounding == F(979, 900) and 0 <= F(979, 900) * U - mean < 10
    print(f"Stakes that change: the mean balance goes up to {without_rounding} of its start")
    # A margin of 1/2. A loss of 1 at the smallest stake, then a loss of 0 at the largest one.
    v = U
    for pairs in range(2, 13, 2):
        v = after(F(1, 2), after(F(1, 2), v, 1, -1), S - 1, 0)
        assert (v >= 40 * U) == (pairs == 12)
    print(
        f"With them, a wrong PASS can be certain: a wealth of {float(F(v, U)):.4f} after 12 pairs"
    )


def main() -> None:
    found = search()
    example()
    no_smaller_limit()
    changing_stakes()
    print(f"No chance above 1/40 in {len(found)} small campaigns")


if __name__ == "__main__":
    main()
