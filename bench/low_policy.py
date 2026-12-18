"""Exact low-disagreement research rule, including the launch deadline.

The routed model is chosen before the campaign from completed history alone.
A separate development ablation switches after two pairs. Neither law labels nor outcomes at later
deadlines are arguments to the decision rule.
"""

from __future__ import annotations

import zlib
from collections.abc import Iterable, Iterator, Sequence
from fractions import Fraction
from functools import cache
from hashlib import sha256
from importlib import import_module
from typing import Any, NamedTuple

from arci import bellman, centered
from arci.launch_ledger import limit
from arci.schema import Verdict
from bench import apex_stop, low_train, v21
from bench.ledger_policy import BLOCK, CODES, ERROR, INC, PASS, Outcome, selected
from bench.low_limits import tail
from bench.sparse_arrays import Design

CENSOR = 4
TABLE_DIGEST = "99534adf6f3321d7d5c8daf9133bcf1868dd4df8d1925f017d82171314a70096"


class Rule(NamedTuple):
    price: int
    premium: int = 0
    terminal: bool = True
    width: int = 35
    stops: str = "price"
    history: bool = False


RULES: dict[str, Rule] = {
    "prior": Rule(0, width=-1),
    "stakes": Rule(0, terminal=False, stops="shadow"),
    "price": Rule(180, terminal=False),
    "terminal": Rule(180),
    "reserve": Rule(165, 90),
    "steady": Rule(180, 650, width=40, history=True),
    "flex": Rule(165, 850, width=40, history=True),
    "guard": Rule(200, 750, width=40, history=True),
    "plain": Rule(180, 650, terminal=False, width=40, history=True),
}


@cache
def tables(n: int, m: int) -> tuple[Any, Any, Any]:
    np = import_module("numpy")
    i = low_train.DESIGNS.index((n, m))
    raw = zlib.decompress(low_train.TABLE.read_bytes())
    if sha256(raw).hexdigest() != TABLE_DIGEST:
        raise ValueError("unexpected working model")
    data = np.frombuffer(raw, dtype=np.uint8).reshape(4, 2, 3, 21, 2, 321)[i]
    fees = np.asarray((0, *low_train.FEES, 10000), np.int32)
    count = data[:, :, :, 1, :].astype(np.int32)
    index = (fees[count] + fees[count + 1]) // 2
    # Working conditional law weights using only elapsed time and observed
    # one-sided counts. Integer lookup at scoring time, including the tails.
    noise = np.asarray([0.0025, 0.01])[:, None, None, None] * n
    rounds = np.arange(1, 21)[None, :, None, None]
    means = np.asarray([0.5, 0.75, 1.25])[None, None, None, :] * (n * m // 100)
    mu = rounds * (means + noise)
    x = np.arange(321)[None, None, :, None]
    loglike = x * np.log(mu) - mu
    weights = np.exp(loglike - loglike.max(axis=-1, keepdims=True))
    probs = np.rint(1000 * weights / weights.sum(axis=-1, keepdims=True)).astype(np.int32)
    for a in (probs, index):
        a.setflags(write=False)
    return data[:, :, :, 0, :], index, probs


def activate(n: int, width: int, flips: Any, disagreements: Any, repeats: Any) -> Any:
    return (1000 * flips <= width * n) & (1000 * disagreements <= 160 * n) & (repeats <= 1)


def actions(
    n: int, m: int, t: int, flips: Any, loss: Any, gain: Any, dp: Any, db: Any
) -> tuple[Any, Any, Any]:
    """Predictable actions and a continuation score, shared by all deadlines."""
    stake, index, posterior = tables(n, m)
    np = import_module("numpy")
    f = (1000 * (gain + flips) > 6 * n * (t + 2)) * 1
    p = posterior[f, t - 1, np.minimum(loss, 320)]
    h = 20 - t
    side = (p[..., 1] > p[..., 0]) * 1
    a = stake[f, side, h, dp]
    b = stake[f, 2, h, db]
    vp = index[f, 0, h, dp] * p[..., 0] + index[f, 1, h, dp] * p[..., 1]
    vb = index[f, 2, h, db] * p[..., 2]
    return a, b, (vp + vb) // 1000


def opening(n: int, m: int) -> int:
    return {2: 26, 3: 22, 4: 20, 6: 17}[n * m // 100]


def routed(n: int, m: int, t: int, loss: Any, gain: Any, dp: Any, db: Any) -> tuple[Any, Any, Any]:
    """Blend two PASS actions, with one common stake per task and direction."""
    np = import_module("numpy")
    stake, _, _ = tables(n, m)
    noisy = (1000 * gain > 6 * n * t) * 1
    _, b, value = actions(n, m, t, 0, loss, gain, dp, db)
    share = {2: 22, 3: 36, 4: 44, 6: 77}[n * m // 100]
    light = stake[noisy, 0, 20 - t, dp].astype(np.int32)
    heavy = stake[noisy, 1, 20 - t, dp].astype(np.int32)
    a = ((100 - share) * light + share * heavy + 50) // 100
    return np.minimum(63, (103 * a + 50) // 100), b, value


def price(rule: Rule, cap: int) -> int:
    return rule.price + rule.premium * (20 - cap) // 11


@cache
def terminal(n: int, m: int) -> tuple[Fraction, ...]:
    return tuple((1 + 63 / tail(n, m, k)) / 64 for k in range(n * m // 100))


def cutoff(n: int, m: int, wealth: tuple[int, int]) -> int:
    x, y = wealth
    return max(
        (k for k, v in enumerate(terminal(n, m)) if x * v.numerator >= 40 * y * v.denominator),
        default=-1,
    )


def _checked(row: Sequence[centered.Pair], n: int) -> None:
    if len(row) != n or any(
        x is not None and (type(x) is not int or x not in (0, 1)) for a, b in row for x in (a, b)
    ):
        raise ValueError("expected one pair of binary labels or None per task")


def run(d: Design, rows: Iterable[Sequence[centered.Pair]], rule: Rule, cap: int) -> int:
    """Return five times the stopped round plus the outcome or censor code."""
    if type(cap) is not int or cap not in range(9, 21):
        raise ValueError("wrong pair deadline")
    n, m = d.tasks, d.points
    state = apex_stop.state(n, m, selected(d))
    it = iter(rows)
    first: list[int | None] = []
    special = rule.history
    loss = gain = flips = missing = 0
    veto = False
    baseline: list[int] = [0]
    capital = list(state.wealth_ratios())
    bets = (opening(n, m),) * 2
    k = -1
    for t in range(1, cap + 1):
        pairs = next(it, None)
        if pairs is None:
            raise ValueError("missing admitted round")
        _checked(pairs, n)
        if not special:
            verdict = state.step_pairs(pairs)
            if verdict != Verdict.INCONCLUSIVE or any(state.crossings):
                return 5 * t + CODES[verdict]
            if t == 1:
                first = [a for a, _ in pairs]
            if t == 2 and not state.errored_arms:
                flips = sum(x != a for x, (a, _) in zip(first, pairs, strict=True))
                loss, gain = state.losses, state.gains
                repeats = sum(abs(x) == 2 for x in state.history)
                special = bool(activate(n, rule.width, flips, loss + gain, repeats))
                if special:
                    capital = list(state.wealth_ratios())
                    baseline = list(state.baseline)
                    missing = 0
                    veto = False
            if not special:
                if state.held:
                    return 5 * t + INC
                continue
        else:
            # The action and the final cutoff were fixed at the previous prefix.
            if rule.stops == "shadow":
                state.step_pairs(pairs)
            lower = [(b or 0) - (a if a is not None else 1) for a, b in pairs]
            upper = [(b if b is not None else 1) - (a or 0) for a, b in pairs]
            for j, deltas in enumerate((lower, upper)):
                if j == 0 and k >= 0:
                    bet = terminal(n, m)[k] if lower.count(-1) <= k else Fraction(1, 64)
                    u, v = bet.numerator, bet.denominator
                else:
                    u, v = centered.factor([0] * n, 1, m, bets[j], 1 - 2 * j, deltas)
                x, y = capital[j]
                capital[j] = (x * u, y * v)
            lost = sum(x is None for row in pairs for x in row)
            missing += lost
            baseline.append(baseline[-1] + sum(a == 1 for a, _ in pairs))
            half = t // 2
            veto |= lost * v21.ERROR_DENOMINATOR > 2 * n or (
                t >= 4 and 5 * abs(t * baseline[half] - half * baseline[t]) >= n * half * (t - half)
            )
            passed, blocked = (x >= 40 * y for x, y in capital)
            if blocked:
                return 5 * t + (INC if passed else BLOCK)
            if missing * v21.ERROR_DENOMINATOR > 2 * n * t:
                return 5 * t + ERROR
            if passed:
                return 5 * t + (INC if veto else PASS)
            if k >= 0 and t == cap and t < 20:
                return 5 * t + CENSOR
            loss += sum((a, b) == (1, 0) for a, b in pairs)
            gain += sum((a, b) == (0, 1) for a, b in pairs)
        if t == 20:
            return 5 * t + INC
        if t < 2:
            continue
        dp, db = bellman.distance(*capital[0]), bellman.distance(*capital[1])
        if rule.history:
            a0, a1, value = routed(n, m, t, loss, gain, dp, db)
        else:
            a0, a1, value = actions(n, m, t, flips, loss, gain, dp, db)
        if rule.stops == "shadow":
            if state.held or state.verdict != Verdict.INCONCLUSIVE:
                return 5 * t + INC
        elif value < price(rule, cap):
            return 5 * t + INC
        bets = (int(a0), int(a1))
        k = cutoff(n, m, capital[0]) if rule.terminal and t + 1 == cap else -1
    return 5 * cap + CENSOR


def prefix(d: Design, rows: Iterable[Sequence[centered.Pair]], rule: Rule, balance: int) -> int:
    return run(d, rows, rule, (limit(balance) - 1) // 2)


def compatible(d: Design, first: Sequence[Sequence[centered.Pair]], width: int) -> bool:
    """One observed bit, available even when only one arm ran.

    Both first-round counterfactuals are functions of the same observed pair.
    An early stop on either path precludes using the second pair.
    """
    if len(first) < 2 or any(a is None or b is None for row in first[:2] for a, b in row):
        return False
    n, m = d.tasks, d.points
    state = apex_stop.state(n, m, selected(d))
    state.step_pairs(first[0])
    if state.held or state.verdict != Verdict.INCONCLUSIVE:
        return False
    diffs = [[int(b or 0) - int(a or 0) for a, b in row] for row in first[:2]]
    for j, (x, y) in enumerate(((1, 1), (1, 1)) if n == 100 else ((5, 9), (4, 5))):
        u, v = centered.factor([0] * n, 1, m, opening(n, m), 1 - 2 * j, diffs[0])
        if x * u >= 40 * y * v:
            return False
    flips = sum(a != b for (a, _), (b, _) in zip(first[0], first[1], strict=True))
    changes = sum(abs(val) for row in diffs for val in row)
    repeats = sum(a == b != 0 for a, b in zip(diffs[0], diffs[1], strict=True))
    return bool(activate(n, width, flips, changes, repeats))


class Stream:
    """Scalar offline reference. No persistence, runner, or permission to gate CI."""

    def __init__(self, name: str) -> None:
        self.rule = RULES[name]
        if not self.rule.history:
            raise ValueError("expected a routed policy")
        self.credit = 0
        self.recent: list[bool] = []

    @property
    def enabled(self) -> bool:
        return len(self.recent) == 16 and sum(self.recent) >= 12

    def step(self, d: Design, rows: Iterable[Sequence[centered.Pair]]) -> Outcome:
        first: list[Sequence[centered.Pair]] = []

        def observe() -> Iterator[Sequence[centered.Pair]]:
            for row in rows:
                if len(first) < 2:
                    first.append(tuple(row))
                yield row

        chosen = self.rule if self.enabled else RULES["prior"]
        t, code = divmod(prefix(d, observe(), chosen, self.credit), 5)
        answer = Outcome(2 * t + 1, INC if code == CENSOR else code)
        bit = compatible(d, first, self.rule.width)
        self.credit = answer.settle(self.credit)
        self.recent = [*self.recent[-15:], bit]
        return answer
