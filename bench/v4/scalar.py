"""Exact reference for research campaigns. No live execution or persistent state."""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from typing import TYPE_CHECKING, Literal

from arci import bellman, centered
from arci.launch_ledger import limit
from arci.schema import Verdict
from bench import apex_stop, v21
from bench.frontier import control
from bench.frontier.online import CANDIDATE, observable, quiet, route
from bench.ledger_policy import BLOCK, CODES, ERROR, INC, PASS, Outcome, selected
from bench.sparse_arrays import Design
from bench.v4.control import Variant, choose

if TYPE_CHECKING:
    from bench.v4.wager import Mode, Plan

Route = Literal["prior", "local", "direct"]
Row = Sequence[centered.Pair]


def validate_bet(n: int, m: int, j: int, bet: int, terminal: bool) -> None:
    if type(bet) is int and 1 <= bet <= 63:
        return
    if terminal and type(bet) is int and -len(control.final_menu(n, m, j, True)) <= bet <= -1:
        return
    raise ValueError("invalid stake or event identifier")


def _bet(
    n: int, m: int, j: int, stake: int, deltas: list[int], p: control.Policy
) -> tuple[int, int]:
    if type(stake) is not int or stake == 0 or stake > 63:
        raise ValueError("invalid bet")
    if stake > 0:
        return centered.factor([0] * n, 1, m, stake, 1 - 2 * j, deltas)
    u, v, k, f = control.final_menu(n, m, j, p.terminal)[-stake - 1]
    return (
        (f.numerator, f.denominator) if u * deltas.count(-1) + v * deltas.count(1) <= k else (0, 1)
    )


def _checked(it: Iterator[Row], n: int) -> Row:
    pairs = next(it, None)
    if (
        pairs is None
        or len(pairs) != n
        or any(len(row) != 2 for row in pairs)
        or any(
            x is not None and (type(x) is not int or x not in (0, 1)) for row in pairs for x in row
        )
    ):
        raise ValueError("missing or malformed paired outcomes")
    return tuple(pairs)


def run(
    d: Design,
    rows: Iterable[Row],
    cap: int,
    path: Route,
    variant: Variant,
    overlay: Mode | None = None,
) -> Outcome:
    """One committed path. Compare products as integers, never rounded capital."""
    if type(cap) is not int or not 0 <= cap <= 20 or path not in ("prior", "direct", "local"):
        raise ValueError("unknown deadline or path")
    policy = CANDIDATE
    n, m = d.tasks, d.points
    state = apex_stop.state(n, m, selected(d))
    it = iter(rows)
    special = path == "direct"
    first: list[Row] = []
    baseline = [0]
    missing = loss = gain = 0
    veto = False
    wealth = list(state.wealth_ratios())
    bets = control.opening(n, m, policy)
    plan: Plan | None = None
    if overlay is not None and overlay not in ("lp", "reserve", "both"):
        raise ValueError("invalid overlay")
    for t in range(1, cap + 1):
        pairs = _checked(it, n)
        if not special:
            verdict = state.step_pairs(pairs)
            if state.errored_arms * v21.ERROR_DENOMINATOR > 2 * n * t:
                return Outcome(1 + 2 * t, ERROR)
            if verdict != Verdict.INCONCLUSIVE or any(state.crossings):
                return Outcome(1 + 2 * t, CODES[verdict])
            if path == "local" and t <= 2:
                first.append(pairs)
                if t == 2 and quiet(n, first):
                    special = True
                    loss, gain = state.losses, state.gains
                    wealth = list(state.wealth_ratios())
                    baseline = list(state.baseline)
            if not special:
                if state.held:
                    return Outcome(1 + 2 * t, INC)
                continue
        else:
            lo = [(b or 0) - (1 if a is None else a) for a, b in pairs]
            hi = [(1 if b is None else b) - (a or 0) for a, b in pairs]
            if plan is not None:
                wealth = plan.settle(pairs)
                plan = None
            else:
                for j, delta in enumerate((lo, hi)):
                    u, v = _bet(n, m, j, bets[j], delta, policy)
                    x, y = wealth[j]
                    wealth[j] = x * u, y * v
            lost = sum(x is None for pair in pairs for x in pair)
            missing += lost
            baseline.append(baseline[-1] + sum(a == 1 for a, _ in pairs))
            half = t // 2
            veto |= lost * v21.ERROR_DENOMINATOR > 2 * n or (
                t >= 4 and 5 * abs(t * baseline[half] - half * baseline[t]) >= n * half * (t - half)
            )
            passed, blocked = (x >= 40 * y for x, y in wealth)
            if missing * v21.ERROR_DENOMINATOR > 2 * n * t:
                return Outcome(1 + 2 * t, ERROR)
            if blocked:
                return Outcome(1 + 2 * t, INC if passed else BLOCK)
            if passed:
                return Outcome(1 + 2 * t, INC if veto else PASS)
            loss += sum((a, b) == (1, 0) for a, b in pairs)
            gain += sum((a, b) == (0, 1) for a, b in pairs)
        if t == cap or t < 2:
            continue
        dp, db = (bellman.distance(*w) for w in wealth)
        a, b, value = choose(n, m, t, loss, gain, dp, db, variant, cap)
        if int(value) < control.prices(policy)[cap]:
            return Outcome(1 + 2 * t, INC)
        for j, bet in enumerate((a, b)):
            validate_bet(n, m, j, bet, t + 1 == cap and cap >= 9)
        bets = a, b
        if overlay is not None:
            from bench.v4.wager import commit

            plan = commit(overlay, n, m, t, cap, gain, wealth, bets)
    return Outcome(1 + 2 * cap, INC)


class Stream:
    """Ephemeral research ledger. Never restore its credit without its chronology."""

    def __init__(self, variant: Variant, gate: int = 5, overlay: Mode | None = None):
        if gate not in (3, 4, 5):
            raise ValueError("unsupported gate")
        self.gate = gate
        self.overlay: Mode | None = overlay
        self.variant = variant
        self.poisoned = False
        self.history: list[bool] = []
        self.stable: list[bool] = []
        self.credit = 0

    def step(self, d: Design, rows: Iterable[Row], user_limit: int | None = None) -> Outcome:
        first: list[Row] = []

        def observe() -> Iterator[Row]:
            for pairs in rows:
                if len(first) < 2:
                    first.append(tuple(pairs))
                yield pairs

        if self.poisoned:
            raise RuntimeError("aborted research stream")
        self.poisoned = True
        cap = (limit(self.credit, user_limit) - 1) // 2
        result = run(
            d,
            observe(),
            cap,
            route(self.history, stable=self.stable, required=self.gate),
            self.variant,
            self.overlay,
        )
        bit = observable(d, first, CANDIDATE)
        self.credit = result.settle(self.credit)
        same = bit and all(a == c for (a, _), (c, _) in zip(first[0], first[1], strict=True))
        self.stable = [*self.stable[-55:], same]
        self.history = [*self.history[-15:], bit]
        self.poisoned = False
        return result
