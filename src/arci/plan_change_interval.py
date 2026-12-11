"""Monte Carlo projection for the interval rule of check-change (record 0031).

A campaign is simulated from the counts of losses, ties and gains of each round. Every
round end is decided by the kernel's exact test, so no wealth is computed here. Floats
appear only where a round's counts are drawn.
"""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from itertools import accumulate
from random import Random

from arci.change_interval import IntervalRule, crossed
from arci.schema import Verdict

Law = tuple[Fraction, Fraction, Fraction]  # P(loss), P(tie), P(gain) of one task pair

# Weights below this share of the largest one are left out of a table of binomial weights.
_TAIL = 1e-18
# The verdicts kept for reuse never change an answer; the limit only bounds memory.
_MAX_KEPT = 1_000_000


def pair_law(differ: Fraction, loss: Fraction) -> Law:
    """The law of one pair when a share `differ` of pairs differs between two runs of one
    setup and the new setup has the true mean loss `loss`.

    The loss adds to the losing pairs: a pair is a loss with probability differ/2 + loss
    and a gain with probability differ/2. So the gains do not depend on the loss.
    """
    if differ < 0 or loss < 0 or differ + loss > 1:
        raise ValueError("differ and loss must be non-negative and sum to at most 1")
    return differ / 2 + loss, 1 - differ - loss, differ / 2


def stream_seed(seed: int, tasks: int, max_rounds: int) -> int:
    """The seed of the random stream of one cap. Caps do not share a stream."""
    text = f"arci plan change interval:{seed}:{tasks}:{max_rounds}"
    return int.from_bytes(sha256(text.encode("ascii")).digest()[:8], "big")


class RoundEnds:
    """Round-end verdicts of one rule on cumulative counts, without errored pairs."""

    def __init__(self, rule: IntervalRule) -> None:
        self.tasks = len(rule.tasks)
        self.max_rounds = rule.max_rounds
        self.stake = rule.stake_64ths
        self._block_j = rule.block_above_j
        self._pass_j = rule.pass_below_j
        self._kept: dict[tuple[int, int, int], Verdict] = {}

    def verdict(self, round_number: int, losses: int, gains: int) -> Verdict:
        """BLOCK before PASS, as in the kernel. Both sides are monotone in the margin, so
        the running limits reach a margin exactly when the wealth at that margin crosses."""
        key = (round_number, losses, gains)
        verdict = self._kept.get(key)
        if verdict is None:
            ties = self.tasks * round_number - losses - gains
            if crossed("block", self._block_j, self.stake, losses, ties, gains):
                verdict = Verdict.BLOCK
            elif crossed("pass", self._pass_j, self.stake, losses, ties, gains):
                verdict = Verdict.PASS
            else:
                verdict = Verdict.INCONCLUSIVE
            if len(self._kept) < _MAX_KEPT:
                self._kept[key] = verdict
        return verdict

    def campaign(self, rounds: Iterable[tuple[int, int]]) -> tuple[Verdict, int]:
        """(verdict, rounds used) for the (losses, gains) of each round in order.

        The first decision stops the campaign. Without one the verdict is INCONCLUSIVE
        after the last round given.
        """
        losses = gains = used = 0
        for round_losses, round_gains in rounds:
            if used == self.max_rounds:
                raise ValueError("more rounds than max_rounds")
            used += 1
            losses += round_losses
            gains += round_gains
            verdict = self.verdict(used, losses, gains)
            if verdict is not Verdict.INCONCLUSIVE:
                return verdict, used
        return Verdict.INCONCLUSIVE, used


def binomial_weights(n: int, p: float) -> tuple[int, list[float]]:
    """(lowest count, running sums of weights) of Binomial(n, p), not normalised.

    The weights start at 1 for the mode and follow the ratio of neighbouring terms. Only
    sums, products and quotients of doubles are used, so every platform builds the same table.
    """
    if n == 0 or p <= 0.0:
        return 0, [1.0]
    if p >= 1.0:
        return n, [1.0]
    mode = min(n, int((n + 1) * p))
    odds = p / (1.0 - p)
    above: list[float] = []
    weight, k = 1.0, mode
    while k < n:
        weight *= (n - k) / (k + 1) * odds
        if weight < _TAIL:
            break
        above.append(weight)
        k += 1
    below: list[float] = []
    weight, k = 1.0, mode
    while k > 0:
        weight *= k / (n - k + 1) / odds
        if weight < _TAIL:
            break
        below.append(weight)
        k -= 1
    below.reverse()
    return mode - len(below), list(accumulate([*below, 1.0, *above]))


def pick_count(table: tuple[int, list[float]], uniform: float) -> int:
    """The count at the quantile `uniform`. Not decreasing in p for one uniform."""
    low, sums = table
    return low + min(bisect_right(sums, uniform * sums[-1]), len(sums) - 1)


class Rounds:
    """Counts of one round of independent pairs with one law, from two uniforms."""

    def __init__(self, tasks: int, law: Law) -> None:
        loss, tie, gain = law
        if min(law) < 0 or loss + tie + gain != 1:
            raise ValueError("a pair law holds three non-negative shares that sum to 1")
        self._tasks = tasks
        self._gains = binomial_weights(tasks, float(gain))
        self._loss_share = float(loss / (1 - gain)) if gain < 1 else 0.0
        self._losses: dict[int, tuple[int, list[float]]] = {}

    def draw(self, gain_uniform: float, loss_uniform: float) -> tuple[int, int]:
        """(losses, gains). The gains are drawn first, so they depend on P(gain) alone."""
        gains = pick_count(self._gains, gain_uniform)
        rest = self._tasks - gains
        table = self._losses.get(rest)
        if table is None:
            table = self._losses[rest] = binomial_weights(rest, self._loss_share)
        return pick_count(table, loss_uniform), gains


@dataclass(frozen=True)
class Estimate:
    """Counts over the simulated campaigns of one rule and one law."""

    simulations: int
    passes: int
    blocks: int
    inconclusive: int
    rounds: int  # rounds used, summed over the campaigns

    def reaches(self, target: Fraction) -> bool:
        """Is the estimated BLOCK share at least `target`?"""
        return self.blocks * target.denominator >= target.numerator * self.simulations


class Simulator:
    """Seeded campaigns of one rule. Each cap is its own rule, stake and random stream.

    Every law is simulated on the same uniforms, two for each round of each campaign.
    Laws with equal P(gain) then share the gains of every round, and the losses of a round
    do not fall when P(loss) rises. So on each campaign a larger loss can only turn a
    verdict towards BLOCK, and the estimated BLOCK share does not fall as the loss grows.
    """

    def __init__(self, rule: IntervalRule, simulations: int, seed: int) -> None:
        if simulations < 1:
            raise ValueError("simulations must be positive")
        self.ends = RoundEnds(rule)
        self.simulations = simulations
        self._seed = stream_seed(seed, self.ends.tasks, self.ends.max_rounds)

    def estimate(self, law: Law) -> Estimate:
        rng = Random(self._seed)
        draw = Rounds(self.ends.tasks, law).draw
        cap = self.ends.max_rounds
        counts = {Verdict.PASS: 0, Verdict.BLOCK: 0, Verdict.INCONCLUSIVE: 0}
        rounds = 0
        for _ in range(self.simulations):
            # Every campaign uses 2 * cap uniforms, stopped early or not, so that all
            # laws see the same uniforms in the same round.
            uniforms = [rng.random() for _ in range(2 * cap)]
            verdict, used = self.ends.campaign(
                draw(uniforms[2 * r], uniforms[2 * r + 1]) for r in range(cap)
            )
            counts[verdict] += 1
            rounds += used
        return Estimate(
            self.simulations,
            counts[Verdict.PASS],
            counts[Verdict.BLOCK],
            counts[Verdict.INCONCLUSIVE],
            rounds,
        )


def smallest_reaching(reaches: Callable[[int], bool], low: int, high: int) -> int | None:
    """The smallest j in low..high with reaches(j), by bisection, or None.

    The answer has reaches(j) true and reaches(j - 1) false whenever j > low, whether or
    not reaches is monotone. With a monotone reaches it is the smallest such j.
    """
    if low > high or not reaches(high):
        return None
    while low < high:
        mid = (low + high) // 2
        if reaches(mid):
            high = mid
        else:
            low = mid + 1
    return low
