"""Monotone dynamic continuation followed by regularized cost calibration.

This module is for the isolated development validator. Neither calibration
stage may inspect future rounds at scoring time. The training controls see
uncensored trajectories, per-cell expected launch targets and a development
weight per condition. Runtime receives only the resulting integer coefficients.
"""

from __future__ import annotations

from importlib import import_module
from typing import Any, NamedTuple

from bench.edge_stop_features import GROUPS, NOISE, PARAMETERS, RADIUS, SIXTEENTHS
from bench.edge_stop_paths import encode_rows
from bench.night_stop_train import Batch
from bench.slack_stop_model import LOOKS, WIDTH


class Tuning(NamedTuple):
    historical: float = 18.8
    stress: float = 18.4
    synthetic: float = 18.1
    history_weight: float = 1.5
    stress_weight: float = 1.0
    synthetic_weight: float = 0.2
    iterations: int = 32
    tau: float = 4.0
    penalty: float = 0.041
    fee: float = 0.000014
    laps: int = 50


def priorities(b: Batch, q: Tuning) -> tuple[Any, Any, Any]:
    np = import_module("numpy")
    real = np.array([j.stage in ("primary", "challenge", "transfer") for j in b.cells])
    stress = np.array([j.stage == "stress" for j in b.cells])
    weight = np.where(real, q.history_weight, np.where(stress, q.stress_weight, q.synthetic_weight))
    target = np.where(real, q.historical, np.where(stress, q.stress, q.synthetic))
    prices = weight * np.where(real, 0.021, np.where(stress, 0.004, 0.008))
    d = b.cells[0].d
    if (d.tasks, d.points) == (100, 2):
        # The two-point sizing pilot missed unchanged and intermittent cases.
        # Training labels reweight the utility only. Neither arm receives them.
        special = real & np.array([j.shape in ("identical", "swap50") for j in b.cells])
        scale = np.where(special, 1.5, 1)
        return weight * scale, target + 0.20 * special, prices * scale
    return weight, target, prices


def start(b: Batch, q: Tuning) -> tuple[Any, Any]:
    """Estimate a monotone cutoff in each stratum at each completed look.

    Work backwards from a forced 20-round horizon, debiting the actual
    future launch count. Learn the opportunity cost of additional launches
    separately for each empirical or synthetic condition. The final six
    dual iterates are averaged to reduce noise in sparsely visited strata.
    """
    np = import_module("numpy")
    smooth = import_module("scipy.ndimage").gaussian_filter1d
    strata = [encode_rows(x, t)[:2] for x, t in zip(b.path.features, LOOKS, strict=True)]
    groups = np.stack([x[0] for x in strata]).astype(np.int16)
    distance = np.stack([x[1] for x in strata]).astype(np.int16)
    width = len(NOISE) + 1
    active = []
    for i, t in enumerate(LOOKS):
        ix = np.flatnonzero(b.path.launches > 1 + 2 * t)
        keys = groups[i, ix].astype(np.int32) * WIDTH + distance[i, ix]
        active.append((ix, keys))

    credit, target, prices = priorities(b, q)
    weight = 1000 / b.sizes
    reward = (credit * weight)[b.group] * (b.path.verdict == b.truth)
    profile = []
    steps = q.iterations
    for it in range(steps):
        cost = b.path.launches.copy()
        bet = (prices * weight)[b.group]
        cuts = []
        for i in reversed(range(len(LOOKS))):
            now = 2 * LOOKS[i] + 1
            ix, keys = active[i]
            utility = reward[ix] * (cost[ix] == b.path.launches[ix]) - bet[ix] * (cost[ix] - now)
            raw = np.bincount(keys, weights=utility, minlength=GROUPS * WIDTH).reshape(
                GROUPS // width, width, WIDTH
            )
            scores = smooth(raw, 6.0, axis=2, mode="reflect")
            # Borrow information between adjacent volatility bins only.
            original = scores.copy()
            scores[:, 1:] += 0.18 * original[:, :-1]
            scores[:, :-1] += 0.18 * original[:, 1:]
            v = scores.reshape(GROUPS, WIDTH).cumsum(1)
            top = np.where(v.max(1) > 0, v.argmax(1), -1)
            cuts.append(top)
            retire = distance[i, ix] > top[groups[i, ix]]
            cost[ix[retire]] = now
        averages = np.add.reduceat(cost, b.starts) / b.sizes
        step = 0.035 * (1.30 - 0.8 * it / steps)
        prices = np.clip(prices * np.exp(step * np.maximum(-6, averages - target)), 0.000012, 0.40)
        if it >= steps - 6:
            profile.append(cuts[::-1])
    final = np.rint(np.mean(profile, axis=0)).astype(np.int16)
    initial = np.stack([final[i, groups[i]] - distance[i] for i in range(len(LOOKS))])
    return final, initial


def adjust(b: Batch, margin: Any, q: Tuning) -> Any:
    """Minimize a differentiable approximation to constrained stopping loss.

    Let h be the logistic continuation probability at a look. Then the
    probability of reaching the next look is the product of all h so far.
    The derivative of expected future launches with respect to a logit
    is (1-h) times the expected remaining launches past that look. The
    analogous derivative for a correct call uses its survival probability.
    These randomized paths exist only inside this optimizer. The frozen
    rule uses deterministic cutoffs, and it never changes the evidence.
    """
    np = import_module("numpy")
    expit = import_module("scipy.special").expit
    minimize = import_module("scipy.optimize").minimize
    correct = b.path.verdict == b.truth
    expense = b.path.launches
    stages = np.array(LOOKS) * 2 + 1
    now = stages[:, None]
    later = np.r_[stages[1:], 41][:, None]
    extra = np.maximum(0, np.minimum(later, expense) - now).astype(np.float32)
    active = extra > 0
    marks = np.where(active, margin, 1000).astype(np.float32)
    weight, target, _ = priorities(b, q)
    fee = np.full(len(target), q.penalty)
    opening = np.minimum(expense, 5)
    selected = active & (abs(margin) <= RADIUS)
    positions = np.flatnonzero(selected)
    keys = []
    for i, t in enumerate(LOOKS):
        x = encode_rows(b.path.features[i][:, selected[i]], t)
        keys.append(np.stack(x.effects).astype(np.int16))
    key = np.concatenate(keys, axis=1)
    del keys

    def objective(x: Any) -> tuple[Any, Any]:
        shift = np.zeros(len(positions), np.float32)
        for row in key:
            shift += x[row]
        h = marks.copy()
        h.ravel()[positions] += shift
        h += 0.5
        h /= q.tau
        expit(h, out=h)
        survival = np.cumprod(h, axis=0)
        credit = correct * survival[-1]
        score = np.add.reduceat(credit, b.starts, dtype=np.float64) / b.sizes
        tail = np.cumsum((extra * survival)[::-1], axis=0)[::-1]
        cost = np.add.reduceat(opening + tail[0], b.starts, dtype=np.float64) / b.sizes
        gap = np.maximum(0, cost - target)
        value = 0.5 * (fee * gap) @ gap - weight @ score + 0.5 * q.fee * x @ x
        benefit = (weight / b.sizes)[b.group].astype(np.float32)
        price = ((fee * gap) / b.sizes)[b.group].astype(np.float32)
        grad = (tail * price - credit * benefit) * (1 - h) / q.tau
        contribution = grad.ravel()[positions]
        derivative = q.fee * x
        for row in key:
            derivative += np.bincount(row, weights=contribution, minlength=PARAMETERS)
        return value, derivative

    fit = minimize(
        objective,
        np.zeros(PARAMETERS),
        jac=True,
        method="L-BFGS-B",
        options={"maxiter": q.laps, "maxcor": 8, "ftol": 0.0000001},
    )
    if not np.isfinite(fit.x).all():
        raise ArithmeticError("nonfinite fitted continuation weights")
    return np.rint(fit.x * SIXTEENTHS).clip(-600, 600).astype(np.int16)
