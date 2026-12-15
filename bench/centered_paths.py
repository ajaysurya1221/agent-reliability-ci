"""Vectorized complete-label simulation, including exact replay at numerical ties."""

from __future__ import annotations

from functools import cache
from importlib import import_module
from itertools import pairwise
from math import log
from typing import Any, NamedTuple

from arci import bellman, sparse
from bench.centered_worlds import HORIZON, Result, near_margin
from bench.sparse_arrays import Design

VARIANTS = ("centered", "ladder", "persistent", "budget", "stable")
LOG_TARGET = log(bellman.TARGET)
SCALE = bellman.RESOLUTION / log(2)
EPS = 1e-7


class Tables(NamedTuple):
    passing: Any
    blocking: Any
    cutoffs: Any
    digest: str


@cache
def tables(n: int, m: int, variant: str) -> Tables:
    np = import_module("numpy")
    if variant == "sparse":
        p = sparse.tables(n, m)
        return Tables(
            np.asarray([p.rare_pass, p.passing]),
            np.asarray([p.rare_block, p.blocking]),
            np.asarray([400]),
            p.digest,
        )
    if variant not in VARIANTS:
        raise ValueError("invalid centered variant")
    centered = import_module("arci.centered")
    policy = centered.tables(n, m, variant)
    models = centered.MODELS
    cuts = [400] if variant in ("centered", "stable") else [x * y for x, y in pairwise(models)]
    return Tables(
        np.asarray(policy.passing), np.asarray(policy.blocking), np.asarray(cuts), policy.digest
    )


def _exact(d: Design, variant: str, old: Any, new: Any) -> tuple[int, int]:
    """Return the kernel verdict and charged launch count on one complete campaign."""
    ct = import_module("arci.change_tuned")
    tasks = [f"id-{i:03d}" for i in range(d.tasks)]
    if variant == "sparse":
        rule = ct.build_rule("audit", tasks, HORIZON, margin=str(d.margin), sparse=True)
        state = ct.TunedState(rule)
    else:
        rule = ct.build_rule("audit", tasks, HORIZON, margin=str(d.margin), centered=True)
        state = ct.TunedState(rule, study_variant=variant)
    for a, b in zip(old, new, strict=True):
        if variant == "sparse":
            state.step(int((a & ~b).sum()), int((b & ~a).sum()), baseline_successes=int(a.sum()))
        else:
            state.step_pairs(list(zip(a.astype(int).tolist(), b.astype(int).tolist(), strict=True)))
        if state.held or state.verdict.value != "INCONCLUSIVE":
            break
    return {"PASS": 1, "BLOCK": -1, "INCONCLUSIVE": 0}[state.verdict.value], 1 + 2 * state.round


def _distance(logwealth: Any, active: Any, check: Any, np: Any) -> Any:
    dist = (LOG_TARGET - logwealth) * SCALE
    check |= active & (dist < bellman.BINS) & (abs(dist - np.rint(dist)) < EPS)
    return np.ceil(dist).astype(np.int32).clip(0, bellman.BINS)


def _regime(count: Any, total: int, tab: Tables, np: Any) -> Any:
    # Geometric midpoints, with ties going to the upper model. All calculations
    # fit signed int64 (at most 4,000 attempts, counts doubled for BLOCK).
    return np.searchsorted(tab.cutoffs * total**2, (count * 1000) ** 2, side="right")


def paths(d: Design, variant: str, old: Any, new: Any, *, checks: int = 0) -> tuple[Result, int]:
    """One full 20-round path, stopped at first crossing, veto or retirement."""
    np = import_module("numpy")
    n, m = d.tasks, d.points
    tab = tables(n, m, variant)
    reps = len(old)
    if (
        old.shape != (reps, HORIZON, n)
        or old.shape != new.shape
        or old.dtype != np.bool_
        or new.dtype != np.bool_
        or not 0 <= checks <= reps
    ):
        raise ValueError("invalid path shape or audit size")
    centered = variant != "sparse"
    persistent = variant in ("persistent", "budget")
    stable = variant == "stable"
    minimum = 2 * n * m // 100
    (pn, pd), (bn, bd) = sparse.INITIAL[n]
    wp = np.full(reps, log(pn / pd))
    wb = np.full(reps, log(bn / bd))
    loss = np.zeros(reps, np.int64)
    gain = np.zeros(reps, np.int64)
    S = np.zeros((reps, n), np.int16)
    uc = np.zeros(reps, np.int64)
    ug = np.zeros(reps, np.int64)
    low = np.zeros(reps, bool)
    verdict = np.zeros(reps, np.int8)
    launches = np.ones(reps, np.int16)
    prior_pass = np.ones(reps, bool)
    prior_block = np.ones(reps, bool)
    active = np.ones(reps, bool)
    uncertain = np.zeros(reps, bool)
    baseline = np.cumsum(old.sum(2, dtype=np.int32), axis=1)
    for t in range(HORIZON):
        x = _distance(wp, active, uncertain, np)
        y = _distance(wb, active, uncertain, np)
        if t:
            pi = _regime(loss + gain - uc, n * t, tab, np)
            bi = _regime(2 * (gain - ug), n * t, tab, np)
        else:
            pi = bi = 1 if variant in ("sparse", "centered", "stable") else 7
        remaining = HORIZON - t
        p = tab.passing[pi, remaining, x] * prior_pass
        b = tab.blocking[bi, remaining, y] * prior_block
        prior_pass, prior_block = p > 0, b > 0
        if t:
            if stable and t == 3 and n == 100 and m == 2:
                flag = (uc > 0) & active
                cutoff = np.where(ug >= t * minimum // 2, log(1 / 2), log(9 / 8))
                gap = np.maximum(wp, wb) - cutoff
                uncertain |= flag & (abs(gap) < EPS)
                active &= ~(flag & (gap < 0))
            active &= ~near_margin(t, loss, gain, d)
            active &= prior_pass | prior_block
            active &= (prior_pass | (y < bellman.BINS)) & (prior_block | (x < bellman.BINS))
        rows = np.flatnonzero(active)
        if not len(rows):
            break
        launches[rows] += 2
        current = new[rows, t, :].astype(np.int16) - old[rows, t, :]
        losses = (current < 0).sum(1)
        gains = (current > 0).sum(1)
        if centered:
            previous = S[rows]
            if stable:
                if t < 2:
                    scale = n * 3
                    estimate = previous * (abs(previous).sum(1) >= minimum)[:, None]
                else:
                    scale = n * 4
                    estimate = (
                        3 * np.sign(previous) * (abs(previous) == t) * (uc[rows] > 0)[:, None]
                    )
                delta = n * estimate.astype(np.int32) - estimate.sum(1, dtype=np.int32)[:, None]
            else:
                scale = n * (t + 4)
                delta = n * previous.astype(np.int32) - (gain[rows] - loss[rows])[:, None]
            cp = (32 * (100 - m) * scale) // ((100 - m) * scale + 100 * delta.max(1))
            cb = (32 * (100 + m) * scale) // ((100 + m) * scale - 100 * delta.min(1))
            a = np.minimum(p[rows], cp)
            z = np.minimum(b[rows], cb)
            D = 100 * (current * scale - delta) + m * scale
            wp[rows] += np.log1p(D * (a / (64 * (100 - m) * scale))[:, None]).sum(1)
            wb[rows] += np.log1p(D * (-z / (64 * (100 + m) * scale))[:, None]).sum(1)
            updated = previous + current
            S[rows] = updated
            if persistent:
                uc[rows] = np.maximum(0, abs(updated) - 1).sum(1)
                ug[rows] = np.maximum(0, updated - 1).sum(1)
            if stable and t + 1 >= 2:
                fixed = (abs(updated) == t + 1).sum(1)
                trigger = fixed >= minimum
                uc[rows] = (t + 1) * fixed * trigger
                ug[rows] = (t + 1) * (updated == t + 1).sum(1) * trigger
        else:
            for code, count in ((-1, losses), (0, n - losses - gains), (1, gains)):
                wp[rows] += count * np.log1p(p[rows] * (100 * code + m) / (64 * (100 - m)))
                wb[rows] += count * np.log1p(-b[rows] * (100 * code + m) / (64 * (100 + m)))
        loss[rows] += losses
        gain[rows] += gains
        r = t + 1
        if r >= 4:
            left = r // 2
            low |= 5 * abs(r * baseline[:, left - 1] - left * baseline[:, t]) >= n * left * (
                r - left
            )
        uncertain |= active & ((abs(wp - LOG_TARGET) < EPS) | (abs(wb - LOG_TARGET) < EPS))
        passed, blocked = wp >= LOG_TARGET, wb >= LOG_TARGET
        verdict[active & passed & ~blocked & ~low] = 1
        verdict[active & blocked & ~passed] = -1
        active &= ~(passed | blocked)
    audit = uncertain.copy()
    audit[:checks] = True
    for i in np.flatnonzero(audit):
        expected = _exact(d, variant, old[i], new[i])
        if not uncertain[i] and expected != (verdict[i], launches[i]):
            raise ValueError(
                f"exact kernel mismatch {variant} {d.name} #{i}, "
                f"{expected} vs {(verdict[i], launches[i])}"
            )
        verdict[i], launches[i] = expected
    return Result(verdict, launches), int(audit.sum())
