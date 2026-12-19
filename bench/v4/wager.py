"""Predictable 200/2 overlay. No labels, oracle, campaign paths or future outcomes are inputs.

Fit four working models offline. Quantized model values choose actions only.
All settlements use the actual integer capital and the exact certified table.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from functools import cache
from hashlib import sha256
from importlib import import_module
from typing import Any, Literal, NamedTuple

from arci import bellman, centered
from bench import low_train
from bench.frontier import control, payoff
from bench.frontier.design.two_rounds import product
from bench.v4 import cone_lp
from bench.v4.control import BASE

Mode = Literal["lp", "reserve", "both"]
MODES: tuple[Mode, ...] = ("lp", "reserve", "both")
Capital = tuple[int, int]
N, M, BINS = 200, 2, 320
CASH = 1 << 24
WIDTH = BINS + 1


class Fit(NamedTuple):
    selectors: tuple[bytes, ...]
    tables: tuple[payoff.Payoff, ...]
    lp_count: int


@cache
def _targets(side: str) -> tuple[payoff.Payoff, ...]:
    return tuple(payoff.terminal(N, M, side, b) for b, _ in payoff.levels(N, M, side))


@cache
def fit_menu(side: str, noisy: int) -> Fit:
    """Deterministic finite-action value iteration, separately for each opportunity set.

    No interpolation. Rounding here only affects ranking. The last pair follows
    the old controller. Apply its standard price in this proxy, but leave the
    actual two-direction stopping decision completely with the caller.
    """
    np = import_module("numpy")
    sparse = import_module("scipy.sparse")
    law = low_train.law(N, M, noisy, 3 if side == "pass" else 5)
    loss, gain = np.nonzero(law > 1e-14)
    mass = law[loss, gain]
    if abs(mass.sum() - 1) > 1e-10:
        raise ArithmeticError("incomplete working law")
    points = [(int(j), int(g)) for j, g in zip(loss, gain, strict=True)]
    lp = tuple(cone_lp.proposals(side, law))
    targets = _targets(side)

    def levels(t: payoff.Payoff) -> Any:
        return np.array([t.rows[g][j] / t.scale for j, g in points])

    # The LP action keeps a tiny share of capital in cash. A zero-wealth
    # intermediate state cannot be passed to the legacy log-distance code.
    wagers = np.stack([1 / CASH + (1 - 1 / CASH) * levels(t) / float(t.normalizer) for t in lp])
    s = 1 if side == "pass" else -1
    k = np.arange(1, 64)[:, None] * s / (64 * (100 - s * M))

    def term(z: int) -> Any:
        return np.log2(1 + k * (100 * z + M))

    products = N * term(0) + loss * (term(-1) - term(0)) + gain * (term(1) - term(0))
    # Applying all multiplicative actions reduces to shifting a value vector.
    shifts = np.floor(32 * np.vstack([products, np.log2(wagers)])).astype(int)
    shifts = np.clip(shifts, -WIDTH, WIDTH)
    keys = WIDTH - shifts + (2 * WIDTH + 1) * np.arange(len(shifts))[:, None]
    kernel = np.bincount(
        keys.ravel(),
        np.broadcast_to(mass, shifts.shape).ravel(),
        minlength=len(shifts) * (2 * WIDTH + 1),
    ).reshape(len(shifts), -1)

    # RESERVE has a wealth-dependent floor, so precompute a sparse matrix
    # mapping the current continuation curve to all purchases and distances.
    w = np.exp2(-np.arange(WIDTH) / 32)
    buys = []
    for table in targets:
        c = float(table.normalizer)
        t = ((w - c) / (1 - c)).clip(0, 1)[:, None]
        nxt = t + (1 - t) * levels(table)
        ix = np.ceil(-32 * np.log2(nxt.clip(2.0**-11, 1))).clip(0, WIDTH).astype(int)
        ix[w <= c] = WIDTH
        keys = ix + (WIDTH + 1) * np.arange(WIDTH)[:, None]
        buys.append(
            np.bincount(
                keys.ravel(), np.broadcast_to(mass, ix.shape).ravel(), minlength=WIDTH * (WIDTH + 1)
            ).reshape(WIDTH, -1)
        )
    buy = sparse.csr_matrix(np.vstack(buys))
    fee = BASE.price / 10000
    final = np.stack(
        [
            ((w[:, None] * float(f) >= 1) & (u * loss + v * gain <= b)) @ mass
            for u, v, b, f in control.final_menu(N, M, int(side == "block"), True)
        ]
    ).max(axis=0)

    def fit_mode(mode: Mode) -> bytes:
        selected = np.zeros((21, WIDTH), dtype=np.uint8)
        values = np.zeros(WIDTH + 1)
        values[0] = 1
        for h in range(1, 21):
            padded = np.pad(values[:-1], WIDTH, constant_values=(1, 0))
            scores = (
                kernel @ np.lib.stride_tricks.sliding_window_view(padded, 2 * WIDTH + 1).T.copy()
            )
            baseline = scores[:63].max(axis=0)
            if h == 1:
                best = np.maximum(baseline, final)
            else:
                alternatives = np.zeros((len(lp) + len(targets), WIDTH))
                if mode in ("both", "lp"):
                    alternatives[: len(lp)] = scores[63:]
                if mode in ("both", "reserve"):
                    alternatives[len(lp) :] = (buy @ values).reshape(len(targets), WIDTH)
                improved = alternatives.max(axis=0)
                best = np.maximum(baseline, improved)
                pick = improved > np.maximum(baseline, fee) + 1e-7
                selected[h, pick] = 1 + alternatives[:, pick].round(12).argmax(axis=0)
            values[1:WIDTH] = np.maximum(0, best[1:] - fee)
        return selected.tobytes()

    return Fit(tuple(map(fit_mode, MODES)), lp + targets, len(lp))


@cache
def precompute() -> str:
    """Fit once per process. Archive this digest before using a policy in a study."""
    digest = sha256(f"v4-wager/1/{CASH}/{BASE.noise}/{MODES}".encode("ascii"))
    for side in ("pass", "block"):
        for noisy in (0, 1):
            fit = fit_menu(side, noisy)
            for selector in fit.selectors:
                digest.update(selector)
            for table in fit.tables:
                digest.update(table.digest.encode("ascii"))
    return digest.hexdigest()


@dataclass(frozen=True, slots=True)
class _Action:
    # Raw next capital = (a + b * table.rows[g][j]) / d.
    a: int
    b: int
    d: int
    table: payoff.Payoff

    def settle(self, loss: int, gain: int) -> Capital:
        return self.a + self.b * self.table.rows[gain][loss], self.d


def _action(mode: Mode, side: str, noisy: int, h: int, opening: Capital) -> _Action | None:
    x, y = opening
    if type(x) is not int or type(y) is not int or not 0 < x < 40 * y:
        raise ValueError("invalid pre-crossing capital")
    d = bellman.distance(x, y)
    if d == BINS:
        return None
    fit = fit_menu(side, noisy)
    pick = fit.selectors[MODES.index(mode)][h * WIDTH + d]
    if not pick:
        return None
    table = fit.tables[pick - 1]
    c = table.normalizer
    if pick <= fit.lp_count:
        # e-factor = cash + (1-cash) M/C. Keep the tiny cash share even on a miss.
        a = x * c.numerator * table.scale
        b = x * (CASH - 1) * c.denominator
        den = y * CASH * c.numerator * table.scale
    else:
        # Only buy with strict surplus. This makes t positive and avoids
        # absorbing zero while the other direction is still active.
        if x * c.denominator <= 40 * y * c.numerator:
            return None
        floor = (Fraction(x, 40 * y) - c) / (1 - c)
        a = 40 * floor.numerator * table.scale
        b = 40 * (floor.denominator - floor.numerator)
        den = floor.denominator * table.scale
    return _Action(a, b, den, table)


@dataclass(frozen=True, slots=True)
class Plan:
    opening: tuple[Capital, Capital]
    bets: tuple[int, int]
    actions: tuple[_Action | None, _Action | None]

    def settle(self, pairs: Sequence[centered.Pair]) -> list[Capital]:
        """Both actions were chosen before this pair. Keep pessimistic completions separate."""
        if len(pairs) != N:
            raise ValueError("incomplete inventory")
        pl = pg = bl = bg = 0
        for old, new in pairs:
            if any(x is not None and (type(x) is not int or x not in (0, 1)) for x in (old, new)):
                raise ValueError("malformed outcome")
            lo = (new or 0) - (1 if old is None else old)
            hi = (1 if new is None else new) - (old or 0)
            pl += lo < 0
            pg += lo > 0
            bl += hi < 0
            bg += hi > 0
        result: list[Capital] = []
        for j, (loss, gain) in enumerate(((pl, pg), (bl, bg))):
            action = self.actions[j]
            if action is None:
                x, y = self.opening[j]
                num, den = product(("pass", "block")[j], self.bets[j], loss, gain)
                result.append((x * num, y * den))
            else:
                result.append(action.settle(loss, gain))
        return result


def commit(
    mode: Mode | None,
    n: int,
    m: int,
    t: int,
    cap: int,
    gain: int,
    wealth: Sequence[Capital],
    bets: tuple[int, int],
) -> Plan | None:
    """Return a precommitted override or leave the ordinary positive stakes in force."""
    if mode is None or (n, m) != (N, M) or t < 2 or cap - t < 2:
        return None
    if (
        mode not in MODES
        or not 2 <= t < cap <= 20
        or not 0 <= gain <= n * t
        or len(wealth) != 2
        or len(bets) != 2
        or any(type(k) is not int or not 1 <= k <= 63 for k in bets)
    ):
        raise ValueError("invalid wager prefix")
    noisy = int(gain * 1000 > BASE.noise * n * t)
    passing = _action(mode, "pass", noisy, cap - t, wealth[0])
    blocking = _action(mode, "block", noisy, cap - t, wealth[1])
    if passing is None and blocking is None:
        return None
    return Plan((wealth[0], wealth[1]), bets, (passing, blocking))
