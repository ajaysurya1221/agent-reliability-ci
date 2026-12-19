"""Seeded projections for the single-margin tuned check-change rule.

Aggregate rules draw counts. Centering requires stable task positions across
rounds. The campaign kernel decides every round, including partial pairs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
from functools import lru_cache
from random import Random

from arci import centered_v2
from arci.change_tuned import TunedRule, TunedState
from arci.plan_change_interval import Law, Rounds, binomial_weights, pick_count, stream_seed
from arci.schema import Verdict


@dataclass(frozen=True)
class Estimate:
    counts: dict[Verdict, int]
    mean_rounds: Fraction
    p95_rounds: int
    stops: tuple[int, ...] = ()
    inconclusive_counts: dict[str, int] = field(default_factory=dict)


def _unresolved(state: TunedState, limit: int) -> str:
    """Partition unresolved paths by the stopping rule that actually fired."""
    passed, blocked = state.crossings
    if passed and blocked:
        return "conflict"
    if passed:
        return "monitor"
    return "policy_limit" if state.round == limit else "futility"


class CenteredRounds:
    """Draw the pooled law with K fixed losing tasks and K fixed gaining tasks.

    Subtract both deterministic groups' mass before drawing the remaining
    tasks. Randomize the two kinds of tie evenly, then mask arms independently.
    """

    def __init__(self, n: int, law: Law, errors: Fraction, swaps: int) -> None:
        loss, tie, gain = law
        if not 0 <= 2 * swaps <= n or min(loss, gain) * n < swaps:
            raise ValueError("infeasible --swaps count for the paired law")
        self._fixed = [(1, 0)] * swaps + [(0, 1)] * swaps
        self._free = n - 2 * swaps
        denominator = self._free or 1
        self._loss = float((n * loss - swaps) / denominator)
        self._pass_tie = float((n * (loss + tie / 2) - swaps) / denominator)
        self._fail_tie = float((n * (loss + tie) - swaps) / denominator)
        self._errors = float(errors)

    def draw(self, rng: Random) -> list[tuple[int | None, int | None]]:
        pairs: list[tuple[int | None, int | None]] = [*self._fixed]
        for _ in range(self._free):
            x = rng.random()
            if x < self._loss:
                pairs.append((1, 0))
            elif x < self._pass_tie:
                pairs.append((1, 1))
            elif x < self._fail_tie:
                pairs.append((0, 0))
            else:
                pairs.append((0, 1))
        if self._errors:
            return [
                (
                    None if rng.random() < self._errors else old,
                    None if rng.random() < self._errors else new,
                )
                for old, new in pairs
            ]
        return pairs


class ErrorRounds:
    """Independent per-arm errors, independent of the latent paired outcomes.

    Given exactly one arm failed to return, either arm is equally likely to
    be the missing one. A latent loss always leaves a possible loss, a latent
    gain always leaves a possible gain, and a tie gives one of each with equal
    probability. Thus the model needs no assumption about the two kinds of ties.
    """

    def __init__(self, tasks: int, law: Law, error_rate: Fraction) -> None:
        loss, tie, gain = law
        self._tasks = tasks
        self._both = binomial_weights(tasks, float(error_rate**2))
        self._single = float(2 * error_rate / (1 + error_rate))
        self._known_loss = float(loss + tie / 2)
        self._gain = float(gain)
        self._loss = float(loss / (1 - gain)) if gain < 1 else 0.0
        # Counts left for the next binomial vary. Bound storage on large suites.
        self._weights = lru_cache(maxsize=512)(binomial_weights)

    def draw(self, rng: Random) -> tuple[int, int, int, int, int]:
        both = pick_count(self._both, rng.random())
        single = pick_count(self._weights(self._tasks - both, self._single), rng.random())
        known_losses = pick_count(self._weights(single, self._known_loss), rng.random())
        clean = self._tasks - both - single
        gains = pick_count(self._weights(clean, self._gain), rng.random())
        losses = pick_count(self._weights(clean - gains, self._loss), rng.random())
        return losses, gains, known_losses, single - known_losses, both


def estimate(
    rule: TunedRule,
    law: Law,
    error_rate: Fraction,
    simulations: int,
    seed: int,
    *,
    swaps: int = 0,
) -> Estimate:
    """Simulate one cap from the start. A different cap can change the first stake."""
    if simulations < 1 or not 0 <= error_rate <= 1:
        raise ValueError("invalid simulation count or error rate")
    n, cap = len(rule.tasks), rule.max_rounds
    if swaps and not rule.centered:
        raise ValueError("--swaps requires --rule centered")
    rng = Random(stream_seed(seed, n, cap))
    centered = CenteredRounds(n, law, error_rate, swaps) if rule.centered else None
    clean = Rounds(n, law)
    noisy = ErrorRounds(n, law, error_rate) if error_rate else None
    counts = dict.fromkeys(Verdict, 0)
    stops = [0] * (cap + 1)
    unresolved: dict[str, int] = {"conflict": 0, "monitor": 0, "futility": 0, "policy_limit": 0}
    limit = centered_v2.stop_limit(n, rule.margin_j // 2) if rule.centered_v2 else cap
    for _ in range(simulations):
        state = TunedState(rule)
        for r in range(1, cap + 1):
            if centered is not None:
                verdict = state.step_pairs(centered.draw(rng))
            elif noisy is None:
                losses, gains = clean.draw(rng.random(), rng.random())
                verdict = state.step(losses, gains)
            else:
                losses, gains, known_losses, known_gains, both = noisy.draw(rng)
                verdict = state.step(
                    losses,
                    gains,
                    known_losses=known_losses,
                    known_gains=known_gains,
                    missing_both=both,
                )
            if state.held or verdict is not Verdict.INCONCLUSIVE or r == cap:
                counts[verdict] += 1
                stops[r] += 1
                if rule.centered_v2 and verdict is Verdict.INCONCLUSIVE:
                    unresolved[_unresolved(state, limit)] += 1
                break
    total = sum(r * count for r, count in enumerate(stops))
    # Nearest-rank 95th percentile including ERROR and caps reached without a verdict.
    rank = (95 * simulations + 99) // 100
    for r, count in enumerate(stops):
        rank -= count
        if rank <= 0:
            return Estimate(
                counts,
                Fraction(total, simulations),
                r,
                tuple(stops),
                unresolved if rule.centered_v2 else {},
            )
    raise AssertionError("missing simulated stop")
