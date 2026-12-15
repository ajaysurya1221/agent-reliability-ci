"""Smooth, jointly fitted continuation scores for response to variance changes.

Replace the six binary continuation choices by smooth probabilities while
fitting only. A reverse pass through expected successful resolutions and
remaining rounds differentiates all weights together. Convert to deterministic
integer thresholds, then restore the empirical cost constraint.
"""

from __future__ import annotations

from importlib import import_module
from typing import Any

from bench.night_stake import LOOKS
from bench.night_stake_train import Trace, fit


def smooth(tr: Trace, *, limit: float = 19.2, focus: float = 2.0, steps: int = 48) -> Any:
    np = import_module("numpy")
    special = import_module("scipy.special")
    optimize = import_module("scipy.optimize")
    b = tr.bank
    weights = np.asarray(
        [
            0.0
            if j.target is None
            else 0.025
            if j.stage == "synthetic"
            else focus
            if j.shape == "identical"
            else 1.3
            if j.shape.startswith("swap")
            else 1.0
            for j in b.cases
        ]
    )
    weights /= weights.sum()
    # No advantage for unresolved decisions. The randomization below is
    # an optimization device and never enters either scoring path.
    xs = tr.inputs.astype(float) / 16
    idx = b.origin
    tt = np.array(LOOKS)[:, None]
    eligible = tr.times > tt
    duration = np.maximum(np.minimum(tr.times, np.array([*LOOKS[1:], 20])[:, None]) - tt, 0)
    base = np.minimum(tr.times, LOOKS[0])
    first = np.bincount(idx, base)
    target = weights[idx] * tr.correct / b.sizes[idx]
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

    def objective(z: Any, scale: float, penalty: float) -> tuple[float, Any]:
        dots = np.einsum("ij,ijk->ik", z.reshape(shape), xs)
        probs = np.where(eligible, special.expit(scale * dots), 1)
        survive = np.cumprod(probs, axis=0)
        cost = 1 + 2 * (first + np.bincount(idx, (survive * duration).sum(0))) / b.sizes
        excess = np.maximum(0, cost - limit)
        reg = 0.000006
        value = -target @ survive[-1] + penalty * (excess @ excess) + reg * (z @ z)
        costgrad = (4 * penalty * excess / b.sizes)[idx]
        future = survive * duration * costgrad
        future[-1] -= target * survive[-1]
        delta = np.cumsum(future[::-1], axis=0)[::-1] * (1 - probs) * scale
        grad = np.einsum("ik,ijk->ij", delta, xs)
        return float(value), grad.ravel() + 2 * reg * z

    for scale, penalty in ((1, 0.001), (2, 0.003), (4, 0.006), (8, 0.01)):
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
    return fit(tr, limit=limit, start=start, cycles=4)
