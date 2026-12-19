"""Fit small integer futility rules on previously opened panels and synthetic data.

The sign of a linear score at six predeclared looks can terminate a campaign.
Evaluate each possible integer coefficient via cumulative change histograms.
At any one look its policy changes each path's continuation indicator at
most once on that coordinate. Decisions always precede the next observations.
"""

from __future__ import annotations

from importlib import import_module
from typing import Any, NamedTuple

from bench.centered_confirmation import boundary
from bench.centered_worlds import panel_array, seed
from bench.night_stake import LOOKS, Config
from bench.night_stake_paths import predictors, prepare, roll
from bench.sparse_arrays import Design
from bench.v21_compare import Job, jobs, sources
from bench.v21_worlds import generate


class Bank(NamedTuple):
    design: tuple[int, int]
    cases: list[Job]
    sizes: Any
    origin: Any
    targets: Any
    raw: Any


def sample(n: int, m: int, reps: int, syn: int, domain: str, *, guard: bool = False) -> Bank:
    np = import_module("numpy")
    cases = [j for j in jobs(reps, syn) if (j.d.tasks, j.d.points) == (n, m)]
    cases.append(Job("synthetic", Design("persistent", n, m), "heterogeneous", None, syn))
    if guard:
        cases.extend(
            Job("cost", Design(source, n, m), shape, None, syn)
            for source, panel in sources().items()
            if len(panel.tasks) >= n
            for shape in ("uniform_m", "conc_det_m", "swap_plus_m", "half_m")
        )
    data = []
    for j in cases:
        rng = np.random.default_rng(seed(j.d, j.shape, "stakes/" + domain))
        panel = None if j.stage == "synthetic" else panel_array(sources()[j.d.cell].subset(n))
        for start in range(0, j.reps, 1000):
            r = min(1000, j.reps - start)
            pair = (
                boundary(j.d, rng, r)
                if j.shape == "heterogeneous"
                else generate(j.d, j.shape, panel, rng, r)
            )
            data.append(prepare(j.d, *pair))
    sizes = np.array([j.reps for j in cases])
    return Bank(
        (n, m),
        cases,
        sizes,
        np.repeat(np.arange(len(cases)), sizes),
        np.repeat(np.array([j.target or 2 for j in cases]), sizes),
        np.concatenate(data, axis=2),
    )


class Trace(NamedTuple):
    bank: Bank
    inputs: Any
    times: Any
    correct: Any


def trace(b: Bank, c: Config) -> Trace:
    np = import_module("numpy")
    pieces = []
    for start in range(0, b.raw.shape[2], 20000):
        piece = b.raw[:, :, start : start + 20000]
        outcomes, times, d, _ = roll(*b.design, piece, c)
        pieces.append((predictors(*b.design, piece, d), times, outcomes))
    return Trace(
        b,
        np.concatenate([p[0] for p in pieces], axis=2),
        np.concatenate([p[1] for p in pieces]),
        np.concatenate([p[2] for p in pieces]) == b.targets,
    )


def assess(tr: Trace, w: Any) -> tuple[Any, Any, Any]:
    np = import_module("numpy")
    dots = (w[:, None, :] @ tr.inputs)[:, 0]
    tt = np.asarray(LOOKS)[:, None]
    stop = np.minimum(tr.times, np.where(dots < 0, tt, 20).min(0))
    success = tr.correct & (stop == tr.times)
    return dots, stop, success


def stats(tr: Trace, w: Any) -> tuple[Any, Any]:
    np = import_module("numpy")
    b = tr.bank
    _, stop, success = assess(tr, w)
    return np.bincount(b.origin, success) / b.sizes, 1 + 2 * np.bincount(b.origin, stop) / b.sizes


def fit(
    tr: Trace, *, limit: float = 19.2, start: Any = None, cycles: int = 6, seed0: int = 83
) -> Any:
    np = import_module("numpy")
    b = tr.bank
    rng = np.random.default_rng(seed0)
    if start is None:
        start = [
            [12, 14, 9, -2, 1, 1, 1, 0, 0],
            [9, 16, 9, -2, 1, 1, 1, 0, 0],
            [4, 12, 8, -2, 1, 1, 1, 0, 0],
            [0, 14, 6, -1, 1, 1, 1, 0, 0],
            [-2, 14, 6, -1, 1, 1, 1, 0, 0],
            [-6, 14, 6, -1, 1, 1, 1, 0, 0],
        ]
    base = np.asarray(start, np.int32)
    w = np.zeros((len(LOOKS), tr.inputs.shape[1]), np.int32)
    w[:, : base.shape[1]] = base
    dots, _, _ = assess(tr, w)
    tt = np.asarray(LOOKS)[:, None]
    weights = np.array(
        [
            0
            if j.target is None
            else 0.018
            if j.stage == "synthetic"
            else 1.65
            if j.shape == "identical"
            else 1
            for j in b.cases
        ]
    )
    weights = weights / weights.sum()
    for cycle in range(cycles):
        mu = (0.0005, 0.002, 0.012, 0.025)[min(cycle, 3)]
        for look in range(len(LOOKS) - 1, -1, -1) if not cycle else rng.permutation(len(LOOKS)):
            # Set this look to continue, then compute the alternative where
            # it retires. Only paths with a difference need further work.
            saved = dots[look].copy()
            dots[look] = 1
            stop = np.minimum(tr.times, np.where(dots < 0, tt, 20).min(0))
            dots[look] = saved
            yes = tr.correct & (stop == tr.times)
            when = LOOKS[look]
            change = stop > when
            diff = stop[change] - when
            if not len(diff):
                continue
            labels = b.origin[change]
            wins = yes[change].astype(np.int32)
            success0 = np.bincount(b.origin, yes & ~change)
            cost0 = np.bincount(b.origin, np.minimum(stop, when))
            sub = tr.inputs[look][:, change]
            score = saved[change]
            for j in rng.permutation(w.shape[1]):
                # Incremental continuation mass as the coefficient moves from
                # -48 to +48. Preserve the contribution from constant terms.
                x = sub[j]
                rest = score - x * w[look, j]
                k = np.where(x > 0, -(rest // np.maximum(x, 1)), (-rest) // np.minimum(x, -1) + 1)
                k = np.where(x == 0, np.where(rest >= 0, -49, 49), k)
                idx = labels * 98 + np.clip(k + 48, 0, 97)
                sign = np.where(x < 0, -1, 1)

                def changes(
                    values: Any, idx: Any = idx, sign: Any = sign, labels: Any = labels, x: Any = x
                ) -> Any:
                    delta = np.bincount(idx, values * sign, minlength=len(b.cases) * 98).reshape(
                        -1, 98
                    )
                    delta[:, 0] += np.bincount(labels, values * (x < 0), minlength=len(b.cases))
                    return delta[:, :97].cumsum(1)

                cost = 1 + 2 * (cost0[:, None] + changes(diff)) / b.sizes[:, None]
                power = (success0[:, None] + changes(wins)) / b.sizes[:, None]
                excess = np.maximum(0, cost - limit)
                utility = weights @ power - mu * (np.square(excess).sum(0) + 4 * excess.max(0))
                utility -= 0.000001 * abs(np.arange(-48, 49) - w[look, j])
                value = int(np.argmax(utility)) - 48
                score = rest + value * x
                w[look, j] = value
            dots[look] = w[look] @ tr.inputs[look]
    return w
