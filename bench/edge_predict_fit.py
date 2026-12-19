"""Cost-aware continuation fit prioritizing shortfalls relative to K10.

Smooth training optimizes an expected continuation probability. The emitted
policy is deterministic after integer rounding and coordinate refinement.
"""

from __future__ import annotations

from importlib import import_module
from typing import Any

from bench.night_stake import LOOKS
from bench.night_stake_train import Trace, assess


def weights_for(tr: Trace, k10: Any) -> tuple[Any, Any]:
    """Cost pressure applies to all cases, directional rewards only to alternatives."""
    np = import_module("numpy")
    weights = np.array(
        [
            0.0 if j.target is None else 0.08 if j.stage == "synthetic" else 1.0
            for j in tr.bank.cases
        ]
    )
    goal = np.minimum(0.99985, k10 + np.minimum(0.035, 0.18 * (1 - k10)))
    goal = np.where(k10 > 0, goal, 0)
    return weights / weights.sum(), goal


def smooth(tr: Trace, *, limit: float, k10: Any, strength: float, steps: int, initial: Any) -> Any:
    np = import_module("numpy")
    special = import_module("scipy.special")
    optimize = import_module("scipy.optimize")
    b = tr.bank
    weights, goal = weights_for(tr, k10)
    # No advantage for unresolved decisions. The randomization below is
    # an optimization device and never enters either scoring path.
    xs = tr.inputs.astype(float) / 16
    idx = b.origin
    tt = np.array(LOOKS)[:, None]
    eligible = tr.times > tt
    duration = np.maximum(np.minimum(tr.times, np.array([*LOOKS[1:], 20])[:, None]) - tt, 0)
    base = np.minimum(tr.times, LOOKS[0])
    first = np.bincount(idx, base)
    target = tr.correct / b.sizes[idx]
    shape = xs.shape[:2]
    w = np.zeros(shape)
    w[:, :4] = np.array(
        [
            [3, 3, 1, -0.5],
            [2.5, 3, 1, -0.5],
            [2, 3, 1, -0.5],
            [1.5, 3, 1, -0.5],
            [1, 3, 1, -0.5],
            [0, 3, 1, -0.5],
        ]
    )

    if initial is not None:
        w[:, : initial.shape[1]] = initial / 6
    origin = w.copy().reshape(-1)

    def objective(z: Any, scale: float, penalty: float) -> tuple[float, Any]:
        dots = np.einsum("ij,ijk->ik", z.reshape(shape), xs)
        probs = np.where(eligible, special.expit(scale * dots), 1)
        survive = np.cumprod(probs, axis=0)
        cost = 1 + 2 * (first + np.bincount(idx, (survive * duration).sum(0))) / b.sizes
        excess = np.maximum(0, cost - limit)
        reg = 0.000004
        acc = np.bincount(idx, target * survive[-1])
        late = np.maximum(0, goal - acc)
        cap = np.minimum(late, 0.04)
        value = (
            -weights @ acc
            + strength * cap @ (late - 0.5 * cap)
            + penalty * (excess @ excess)
            + reg * ((z - origin) @ (z - origin))
        )
        costgrad = (4 * penalty * excess / b.sizes)[idx]
        future = survive * duration * costgrad
        future[-1] -= target * (weights + strength * cap)[idx] * survive[-1]
        delta = np.cumsum(future[::-1], axis=0)[::-1] * (1 - probs) * scale
        grad = np.einsum("ik,ijk->ij", delta, xs)
        return float(value), grad.ravel() + 2 * reg * (z - origin)

    for scale, penalty in ((1.5, 0.003), (3, 0.007), (6, 0.015), (12, 0.032), (24, 0.045)):
        result = optimize.minimize(
            objective,
            w.ravel(),
            args=(scale, penalty),
            method="L-BFGS-B",
            jac=True,
            bounds=[(-8.0, 8.0)] * w.size,
            options={"maxiter": steps, "ftol": 1.0e-9},
        )
        if not np.isfinite(result.fun):
            raise ArithmeticError("non-finite training objective")
        w = result.x.reshape(shape)
    start = np.rint(w * 6).clip(-48, 48).astype(np.int32)
    return fit(tr, limit=limit, start=start, cycles=5, k10=k10, strength=strength)


def fit(tr: Trace, *, limit: float, start: Any, cycles: int, k10: Any, strength: float) -> Any:
    np = import_module("numpy")
    b = tr.bank
    rng = np.random.default_rng(1331)
    base = np.asarray(start, np.int32)
    w = np.zeros((len(LOOKS), tr.inputs.shape[1]), np.int32)
    w[:, : base.shape[1]] = base
    dots, _, _ = assess(tr, w)
    tt = np.asarray(LOOKS)[:, None]
    weights, goal = weights_for(tr, k10)
    for cycle in range(cycles):
        mu = (0.0015, 0.004, 0.014, 0.04)[min(cycle, 3)]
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
                late = np.maximum(0, goal[:, None] - power)
                cap = np.minimum(0.04, late)
                utility = (
                    weights @ power
                    - strength * (cap * (late - 0.5 * cap)).sum(0)
                    - mu * (np.square(excess).sum(0) + excess.max(0))
                )
                utility -= 0.000001 * abs(np.arange(-48, 49) - w[look, j])
                value = int(np.argmax(utility)) - 48
                score = rest + value * x
                w[look, j] = value
            dots[look] = w[look] @ tr.inputs[look]
    return w
