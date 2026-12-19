"""Run local production decision kernels (and explicitly named research challengers)."""

from __future__ import annotations

from collections.abc import Callable
from fractions import Fraction as F
from functools import lru_cache
from math import isqrt

from arci import change_interval, change_tuned
from arci.change_rule import Design, RoundState
from arci.schema import Verdict
from arci.suite_gate import RoundIncrement, walk_rounds
from arci.suite_stats import SuitePlanError, SuiteRule, check_rule_plan, default_max_errored_pairs
from bench.tuned.worlds import Counts, Sample, Scenario, counts
from bench.tuned_policy import precompute

Result = tuple[str, int]
Campaign = Callable[[list[Counts], Sample], Result]
POLICIES = ("v1", "v3", "A", "B", "C", "round-old", "round", "round-adaptive")


@lru_cache(maxsize=128)
def policy(method: str, n: int, margin: F, k: int) -> Campaign:
    tasks = tuple(f"t{i}" for i in range(n))
    tolerance = default_max_errored_pairs(n, k)
    if method == "v1":
        old = SuiteRule(F(1, 20), margin, (F(1, 4), F(1, 2)), n, k, tolerance)
        check_rule_plan(old)

        def run_old(data: list[Counts], sample: Sample) -> Result:
            final = walk_rounds(
                old,
                (
                    RoundIncrement(
                        x.losses, n - x.losses - x.gains - x.errors, x.gains, x.errors, 0
                    )
                    for x in data
                ),
            )[-1]
            return final.verdict, final.round

        return run_old
    if method == "v3":
        interval = change_interval.build_rule(
            "bench", tasks, k, pass_below=str(margin), block_above=str(margin - F(1, 200))
        )
        interval.check_plan()

        def run_interval(data: list[Counts], sample: Sample) -> Result:
            state = change_interval.IntervalState(interval)
            for r, x in enumerate(data[:k], 1):
                look = state.advance(x.losses, n - x.losses - x.gains - x.errors, x.gains, x.errors)
                if look.verdict != Verdict.INCONCLUSIVE:
                    return look.verdict, r
            return Verdict.INCONCLUSIVE, k

        return run_interval
    if method == "round-old":
        design = Design(n, margin, "round")
        design.check_plan(k, tolerance)

        def run_cluster(data: list[Counts], sample: Sample) -> Result:
            state = RoundState(design)
            for r, x in enumerate(data[:k], 1):
                verdict = state.advance(x.losses, x.gains, 0, x.errors, {}, tolerance)
                if verdict != Verdict.INCONCLUSIVE:
                    return verdict, r
            return Verdict.INCONCLUSIVE, k

        return run_cluster
    if method not in ("A", "B", "C", "round", "round-adaptive"):
        raise ValueError(f"unknown method {method}")
    tuned = change_tuned.build_rule(
        "bench",
        tasks,
        k,
        margin=str(margin),
        cluster="round" if method.startswith("round") else "none",
    )
    choose = precompute(n, margin, k) if method == "C" else None
    if choose is None:
        tuned.check_plan()

    def run_tuned(data: list[Counts], sample: Sample) -> Result:
        state = change_tuned.TunedState(tuned, challenger=method == "B")
        second = F(0)
        for r, x in enumerate(data[:k], 1):
            if choose is not None:
                state.stake = choose.from_ratios(r, *state.wealth_ratios())
            elif method == "round-adaptive":
                # Predictable plug-in stake using prior RMS displacement.
                state.stake = (
                    F(9, 10)
                    if not second
                    else F(
                        max(1, min(95, isqrt(int(10_000 * F(37, 5) * (r - 1) / (k * second))))), 100
                    )
                )
                second += (F(x.gains - x.losses, n) + margin) ** 2
            verdict = state.step(
                x.losses,
                x.gains,
                known_losses=x.known_losses,
                known_gains=x.known_gains,
                missing_both=x.missing_both,
                baseline_successes=sample.rounds[r - 1].old.count("1"),
            )
            if state.held or verdict != Verdict.INCONCLUSIVE:
                return verdict, r
        return Verdict.INCONCLUSIVE, k

    if method in ("C", "B", "round-adaptive"):
        from bench.tuned.worlds import Round

        ties = Sample((Round("1" * n, "1" * n),) * k, ())
        if run_tuned([counts(ties.rounds[0])] * k, ties)[0] != Verdict.PASS:
            raise SuitePlanError(f"{method} cannot establish PASS with all ties")
    return run_tuned


def evaluate(s: Scenario, sample: Sample, methods: dict[str, int]) -> dict[str, Result]:
    data = [counts(row) for row in sample.rounds]
    answers: dict[str, Result] = {}
    for name, k in methods.items():
        method = name.split("@")[0]
        if len(data) < k:
            raise ValueError("draw shorter than registered cap")
        answers[name] = policy(method, s.tasks, s.margin, k)(data, sample)
    return answers
