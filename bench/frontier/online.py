"""Exact reference for research campaigns. No live execution or persistent state."""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from typing import Literal

from arci import bellman, centered
from arci.launch_ledger import limit
from arci.schema import Verdict
from bench import apex_stop, v21
from bench.frontier import control, tables
from bench.ledger_policy import BLOCK, CODES, ERROR, INC, PASS, Outcome, selected
from bench.sparse_arrays import Design

Route = Literal["prior", "local", "direct"]
Row = Sequence[centered.Pair]

# Ordered, signed and unsigned decision quantities are deliberately kept separate.
CANDIDATE = control.Policy(
    mix=80,
    volatile=35,
    price=190,
    premium=700,
    terminal=True,
    scale=96,
    horizon=100,
    recovery=40,
    block_bonus=80,
    small_mix=46,
    volatile_scale=100,
)


def quiet(n: int, first: Sequence[Row]) -> bool:
    if len(first) < 2 or any(a is None or b is None for row in first[:2] for a, b in row):
        return False
    flips = sum(a != c for (a, _), (c, _) in zip(first[0], first[1], strict=True))
    changed = sum(a != b for row in first[:2] for a, b in row)
    repeats = sum(
        a == c and b == d and a != b for (a, b), (c, d) in zip(first[0], first[1], strict=True)
    )
    return 100 * flips <= 4 * n and 100 * changed <= 16 * n and 100 * repeats <= n


def route(
    history: Sequence[bool], mode: str = "hybrid", *, stable: Sequence[bool] = (), required: int = 5
) -> Route:
    """No current campaign fields are used here."""
    votes = sum(history[-16:])
    if mode == "local":
        return "local"
    if mode not in ("hybrid", "scaled"):
        raise ValueError("unknown route")
    if len(history) >= 8 and votes * 4 >= 3 * min(len(history), 16):
        return "direct"
    if mode == "hybrid" and (len(history) < 2 or (votes >= 2 and sum(stable[-56:]) >= required)):
        return "local"
    return "prior"


def _bet(
    n: int, m: int, j: int, stake: int, deltas: list[int], p: control.Policy
) -> tuple[int, int]:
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
        or any(
            x is not None and (type(x) is not int or x not in (0, 1)) for row in pairs for x in row
        )
    ):
        raise ValueError("missing or malformed paired outcomes")
    return tuple(pairs)


def run(
    d: Design, rows: Iterable[Row], cap: int, path: Route, policy: control.Policy = CANDIDATE
) -> Outcome:
    """One committed path. Compare products as integers, never rounded capital."""
    if type(cap) is not int or not 0 <= cap <= 20 or path not in ("prior", "direct", "local"):
        raise ValueError("unknown deadline or path")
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
        a, b, value = tables.choose(n, m, t, loss, gain, dp, db, policy, cap)
        if int(value) < control.prices(policy)[cap]:
            return Outcome(1 + 2 * t, INC)
        bets = a, b
    return Outcome(1 + 2 * cap, INC)


def observable(d: Design, first: Sequence[Row], policy: control.Policy = CANDIDATE) -> bool:
    """Both opening paths must reach round two. Never infer an unseen prefix."""
    if not quiet(d.tasks, first):
        return False
    s = apex_stop.state(d.tasks, d.points, selected(d))
    s.step_pairs(first[0])
    if s.held or any(s.crossings) or s.verdict != Verdict.INCONCLUSIVE:
        return False
    deltas = [(b or 0) - (a or 0) for a, b in first[0]]
    for j, stake in enumerate(control.opening(d.tasks, d.points, policy)):
        x, y = _bet(d.tasks, d.points, j, stake, deltas, policy)
        threshold = (40, 40) if d.tasks == 100 else (72, 50)
        if x >= threshold[j] * y:
            return False
    return True


class Stream:
    """Ephemeral research ledger. Never restore its credit without its chronology."""

    def __init__(self, mode: str = "hybrid", policy: control.Policy = CANDIDATE):
        self.mode = mode
        self.policy = policy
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

        cap = (limit(self.credit, user_limit) - 1) // 2
        result = run(
            d,
            observe(),
            cap,
            route(
                self.history, self.mode, stable=self.stable, required=self.policy.stable_required
            ),
            self.policy,
        )
        bit = observable(d, first, self.policy)
        self.credit = result.settle(self.credit)
        same = bit and all(a == c for (a, _), (c, _) in zip(first[0], first[1], strict=True))
        self.stable = [*self.stable[-55:], same]
        self.history = [*self.history[-15:], bit]
        return result
