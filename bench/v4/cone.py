"""Offline 200/2 oracle. Compare three Bellman programmes on one certified action menu.

No campaign data or random seeds. The policies here are one-direction working-model
calculations, never a source of release verdicts. See CONE.md.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from fractions import Fraction
from importlib import import_module
from math import floor, fsum, log, log1p
from typing import Any, Literal, NamedTuple

from bench import low_train
from bench.frontier import control
from bench.frontier.design.two_rounds import product
from bench.low_limits import point
from bench.v4.cone_lp import N, proposals

Mode = Literal["deterministic", "terminal", "lottery"]
MODES: tuple[Mode, ...] = ("deterministic", "terminal", "lottery")
Atom = tuple[int, int, float]


class Outcome(NamedTuple):
    power: float
    rounds: float
    fee: float

    @property
    def launches(self) -> float:
        return 1 + 2 * self.rounds


def bracket(grid: int, ratio: Fraction) -> tuple[int, float]:
    """Find j with b^j <= ratio < b^(j+1). Only the lottery weight uses floats."""
    j = floor(log(float(ratio)) / log1p(1 / grid))
    while point(grid, j) > ratio:
        j -= 1
    while point(grid, j + 1) <= ratio:
        j += 1
    x = point(grid, j)
    top = ratio.numerator * x.denominator
    bot = ratio.denominator * x.numerator
    return j, ((top - bot) * grid) / bot


def _products(side: str, stake: int, support: list[Atom]) -> Iterator[Fraction]:
    for loss, gain, _ in support:
        yield Fraction(*product(side, stake, loss, gain))


def _events(side: str, support: list[Atom]) -> Iterator[list[Fraction]]:
    for u, v, k, f in control.final_menu(N, 2, int(side == "block"), True):
        yield [f if u * loss + v * gain <= k else Fraction(0) for loss, gain, _ in support]


def actions(side: str, law: Any, support: list[Atom], lp: bool) -> Iterator[Iterable[Fraction]]:
    for stake in range(1, 64, 2):
        yield _products(side, stake, support)
    yield from _events(side, support)
    if lp:
        for table in proposals(side, law):
            yield [table.factor(loss, gain) for loss, gain, _ in support]


@dataclass(frozen=True)
class Menu:
    grid: int
    start: int
    wealth: Any
    lower: Any
    fair: Any

    @property
    def depth(self) -> int:
        return len(self.wealth) - 1


def kernels(
    grid: int,
    initial: Fraction,
    support: list[Atom],
    options: Iterable[Iterable[Fraction]],
) -> Menu:
    """Build circular shift kernels. Unrepresented mass is conservatively retired at zero."""
    if type(grid) is not int or not 4 <= grid <= 1024 or not 0 < initial < 1:
        raise ValueError("unsupported grid or initial wealth")
    np = import_module("numpy")
    fft = import_module("scipy.fft")
    depth = grid * 8
    # The inverse real FFT defaults to even length. Pick an even fast
    # length explicitly so the last Fourier coefficient cannot be lost.
    width = 2 * fft.next_fast_len((3 * depth + 2) // 2, real=True)
    start = -bracket(grid, initial)[0]
    if start > depth:
        raise ValueError("initial wealth outside grid")
    wealth = np.exp(-log1p(1 / grid) * np.arange(depth + 1))
    weights = [p for _, _, p in support]
    if min(weights) < 0 or not 1 - 1e-10 <= fsum(weights) <= 1 + 1e-12:
        raise ValueError("incomplete working law")
    lower: list[Any] = []
    fair: list[Any] = []
    minimum = point(grid, -depth - 1)
    for factors in options:
        a = np.zeros(width)
        b = np.zeros(width)
        for factor, p in zip(factors, weights, strict=True):
            if type(factor) is not Fraction or factor < 0:
                raise ValueError("nonnegative rational factor required")
            if factor <= minimum:
                continue
            j, split = bracket(grid, factor)
            j = min(depth, j)
            a[j] += p
            b[j] += (1 - split) * p
            b[min(depth, j + 1)] += split * p
        lower.append(a)
        fair.append(b)
    if not lower:
        raise ValueError("no actions")
    return Menu(grid, start, wealth, fft.rfft(lower), fft.rfft(fair))


def working_menu(side: str, population: str, grid: int, lp: bool) -> Menu:
    if side not in ("pass", "block") or population not in ("D", "B"):
        raise ValueError("unknown study law")
    law = low_train.law(N, 2, int(population == "B"), 3 if side == "pass" else 5)
    support = [
        (j, g, float(law[j, g]))
        for j in range(law.shape[0])
        for g in range(law.shape[1])
        if law[j, g] > 1e-14
    ]
    initial = Fraction(1, 72 if side == "pass" else 50)
    return kernels(grid, initial, support, actions(side, law, support, lp))


def _lottery(wealth: Any, value: Any, rounds: Any) -> tuple[Any, Any]:
    """Expected utility and cost when fair wealth lotteries are explicitly authorized.

    The lines between hull vertices are achievable by drawing a coin only after
    the purchase and outcomes have been sealed. This is never called on either
    the deterministic path or the terminal-only path.
    """
    np = import_module("numpy")
    points: list[tuple[float, float, float]] = [(0.0, 0.0, 0.0)]
    for x, y, z in zip(wealth[::-1], value[::-1], rounds[::-1], strict=True):
        while len(points) >= 2:
            (a, b, _), (c, d, _) = points[-2], points[-1]
            if (d - b) * (x - c) > (y - d) * (c - a):
                break
            points.pop()
        points.append((x, y, z))
    xs, ys, zs = np.asarray(points).T
    return np.interp(wealth, xs, ys), np.interp(wealth, xs, zs)


def solve(menu: Menu, mode: Mode, horizon: int, fee: float = 0.0) -> Outcome:
    """Optimize chance of crossing less a charge per round, including retirement."""
    if mode not in MODES or type(horizon) is not int or not 1 <= horizon <= 20 or not 0 <= fee <= 1:
        raise ValueError("invalid mode, horizon or cost")
    np = import_module("numpy")
    fft = import_module("scipy.fft")
    spec = menu.fair if mode == "lottery" else menu.lower
    depth = menu.depth
    width = 2 * (spec.shape[1] - 1)
    if width <= 3 * depth:
        raise ArithmeticError("insufficient convolution padding")
    stop = menu.wealth if mode != "deterministic" else (menu.wealth >= 1).astype(float)
    data = np.zeros((2, width))
    data[0, : depth + 1] = stop
    data[0, -depth:] = 1.0
    cols = np.arange(depth + 1)
    for r in range(horizon):
        shifted = fft.irfft(spec * fft.rfft(data)[:, None, :])
        values = shifted[0, :, : depth + 1] - fee
        choice = np.argmax(np.round(values, 12), axis=0)
        best = values[choice, cols]
        use = (best > stop + 1e-12) & (cols > 0)
        value = np.where(use, best, stop)
        rounds = np.where(use, 1 + shifted[1, choice, cols], 0)
        if mode == "lottery" and r + 1 < horizon:
            value, rounds = _lottery(menu.wealth, value, rounds)
        data[:, : depth + 1] = value, rounds
    spend = float(data[1, menu.start])
    return Outcome(float(data[0, menu.start]) + fee * spend, spend, fee)


def matched(menu: Menu, mode: Mode, budget: float = 9.5) -> Outcome:
    """Closest affordable mean along a price search. No policy mixing to fill slack."""
    lo, hi = 0.0, 1.0
    best = solve(menu, mode, 20, hi)
    for _ in range(17):
        trial = solve(menu, mode, 20, (lo + hi) / 2)
        if trial.rounds > budget:
            lo = trial.fee
        else:
            best, hi = trial, trial.fee
            if budget - best.rounds < 0.005:
                break
    return best


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--grid", type=int, default=128)
    parser.add_argument("--population", choices=("D", "B"))
    parser.add_argument("--side", choices=("pass", "block"))
    parser.add_argument("--no-lp", action="store_true")
    parser.add_argument("--fixed-only", action="store_true")
    args = parser.parse_args()
    for side in [args.side] if args.side else ["pass", "block"]:
        for population in [args.population] if args.population else ["D", "B"]:
            menu = working_menu(side, population, args.grid, not args.no_lp)
            for mode in MODES:
                data = {"fixed9": solve(menu, mode, 9)}
                if not args.fixed_only:
                    data["mean9.5"] = matched(menu, mode)
                print(
                    json.dumps(
                        dict(
                            population=population,
                            side=side,
                            mode=mode,
                            grid=args.grid,
                            actions=len(menu.lower),
                            estimates={
                                k: dict(power=v.power, launches=v.launches, fee=v.fee)
                                for k, v in data.items()
                            },
                        )
                    ),
                    flush=True,
                )


if __name__ == "__main__":
    main()
