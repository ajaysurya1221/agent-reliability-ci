"""Task-indexed paired draws and fixed comparator definitions for centered/1.

The derived NPZ count matrices cannot identify persistent between-task differences.
Draw from the paired binary panels instead and keep the task axis through all looks.
"""

from __future__ import annotations

from hashlib import sha256
from importlib import import_module
from typing import Any, NamedTuple

from bench.sparse_arrays import Design
from bench.tuned.competitor import Gate
from bench.tuned.fast_validator import evaluate, reference
from bench.tuned_history import History

VERSION = "arci-centered-v1"
HORIZON = 20
POWER = {"identical": 1, "swap_zero": 1, "uniform_2m": -1, "conc_det_2m": -1}
STRESS = (
    "mixed_2m",
    "half_m",
    "random_arm",
    "candidate_incident",
    "outage",
    "swap_plus_m",
    "conc_det_m",
    "uniform_m",
)

# Frozen choices from alternatives_benchmark/per_nm.json, constrained score sweep.
# These thresholds were selected in sample, with no anytime-valid interpretation.
OBF = {
    2: 5.124332583457294,
    3: 4.184000033929422,
    4: 3.6234503188178326,
    5: 3.240912490387984,
    6: 2.9585347964762394,
    8: 2.562166291728647,
    9: 2.415633545878555,
    10: 2.2916711991855245,
    11: 2.185022755274982,
    12: 2.092000016964711,
}
POCOCK = {(100, 3): 2.6399999249280044, (200, 2): 2.8889998200974, (200, 3): 2.74589143525875}


class Result(NamedTuple):
    verdict: Any  # int8 vector: PASS=1, BLOCK=-1, unresolved=0
    launches: Any  # integer vector, including ARCI discovery where applicable


def seed(d: Design, shape: str, stage: str) -> int:
    if stage == "verify":
        # Identical historical stream to the supplied centering-verify/cv_common.py.
        key = f"centering-verify|confirm2|{d.cell}|{d.tasks}|{d.points}|{shape}"
    else:
        key = f"{VERSION}|{stage}|{d.name}|{shape}"
    return int.from_bytes(sha256(key.encode("ascii")).digest()[:16], "big")


def panel_array(panel: History) -> Any:
    np = import_module("numpy")
    raw = "".join(a + b for a, b in panel.rounds).encode("ascii")
    if not raw or set(raw) - {48, 49} or len(raw) != 2 * len(panel.rounds) * len(panel.tasks):
        raise ValueError("expected a nonempty binary panel")
    return np.frombuffer(raw, dtype=np.uint8).reshape(len(panel.rounds), 2, len(panel.tasks)) == 49


def draw(
    d: Design, shape: str, panel: Any, rng: Any, reps: int, *, verifier: bool = False
) -> tuple[Any, Any]:
    """Uniform whole-round resampling with per-round random arm swaps."""
    np = import_module("numpy")
    n, m = d.tasks, float(d.margin)
    if panel.shape[1:] != (2, n) or reps < 1:
        raise ValueError("panel mismatch or no draws")
    idx = rng.integers(0, len(panel), size=(reps, HORIZON))
    arm = rng.integers(0, 2, size=(reps, HORIZON))
    a, b = panel[idx, arm], panel[idx, 1 - arm]
    rate = float(panel.mean())
    if shape == "identical":
        return a, b
    if shape in ("swap_zero", "swap_plus_m", "conc_det_2m", "conc_det_m"):
        k = d.points * n // 100 * (1 if shape == "conc_det_m" else 2)
        passing = np.flatnonzero(panel.all(axis=(0, 1)))
        failing = np.flatnonzero(~panel.any(axis=(0, 1)))
        swap = shape.startswith("swap")
        if len(passing) < k or (swap and len(failing) < k):
            raise ValueError("too few stable tasks to define this shape")
        if verifier:
            # Keep the precise RNG consumption order for independent parity testing.
            for r in range(reps):
                b[r][:, rng.choice(passing, k, replace=False)] = False
                if swap:
                    b[r][:, rng.choice(failing, k, replace=False)] = True
        else:
            # Stable tasks are exchangeable in this benchmark. The selected ranks
            # stay fixed within a campaign and never depend on its fresh outcomes.
            def subset(pool: Any) -> Any:
                keys = rng.random((reps, len(pool)))
                return pool[np.argpartition(keys, k - 1, axis=1)[:, :k]]

            rows = np.arange(reps)[:, None]
            b[rows, :, subset(passing)] = False
            if swap:
                b[rows, :, subset(failing)] = True
        if shape == "swap_plus_m":
            b &= rng.random(b.shape) >= m / rate
    elif shape in ("uniform_2m", "half_m", "uniform_m"):
        factor = {"uniform_2m": 2, "half_m": 0.5, "uniform_m": 1}[shape]
        b &= rng.random(b.shape) >= factor * m / rate
    elif shape == "mixed_2m":
        b = (b & (rng.random(b.shape) >= 3 * m / rate)) | (
            ~b & (rng.random(b.shape) < m / (1 - rate))
        )
    elif shape in ("random_arm", "candidate_incident", "outage"):
        incident = rng.random((*idx.shape, 1)) < 0.2
        candidate = (
            incident if shape != "random_arm" else incident & (rng.random(incident.shape) < 0.5)
        )
        if shape == "outage":
            # Clean boundary loss m, diluted by symmetric outages.
            b &= rng.random(b.shape) >= m / rate
            b &= ~incident
            a &= ~incident
        else:
            b &= ~candidate | (rng.random(b.shape) >= 0.4)
            a &= ~(incident & ~candidate) | (rng.random(a.shape) >= 0.4)
    else:
        raise ValueError("unknown shape")
    return a, b


def independent(d: Design, disagreement: int, rng: Any, reps: int) -> tuple[Any, Any]:
    """Exact boundary. Each task's latent baseline mean is .80, loss m."""
    np = import_module("numpy")
    if disagreement not in (1, 6):
        raise ValueError("expected 1 or 6 points of no-change disagreement")
    noise = rng.integers(0, 200, (reps, HORIZON, d.tasks), dtype=np.uint8)
    # loss, both pass, gain, neither
    return noise < 160, (noise >= disagreement + 2 * d.points) & (noise < 160 + disagreement)


def near_margin(t: int, losses: Any, gains: Any, d: Design) -> Any:
    margin = d.tasks * t * d.points
    gap = abs(100 * (losses - gains) - margin)
    return ((t >= 8) & (4 * gap <= margin)) | ((t >= 6) & (20 * gap <= 3 * margin))


def tango(d: Design, losses: Any, gains: Any) -> Result:
    """Paired non-inferiority score with restricted multinomial MLE."""
    np = import_module("numpy")
    m = float(d.margin)
    banded = d.tasks == 100 and d.points == 2
    last = 12 if banded else HORIZON
    size = len(losses)
    cost = np.full(size, 2 * last, np.int16)
    verdict = np.zeros(size, np.int8)
    running = np.ones(size, bool)
    low, high = losses.cumsum(1), gains.cumsum(1)
    for t in range(1, last + 1):
        n = t * d.tasks
        lcount, gcount = low[:, t - 1], high[:, t - 1]
        threshold = OBF.get(t) if banded else (None if t % 2 else POCOCK[d.tasks, d.points])
        if threshold is not None:
            u = m * (2 * n - lcount + gcount) - lcount - gcount
            fitted_gain = (np.sqrt(u * u + 8 * n * gcount * m * (1 - m)) - u) / (4 * n)
            z = (gcount - lcount + n * m) / np.sqrt(n * (2 * fitted_gain + m * (1 - m)))
            verdict[running & (z >= threshold)] = 1
            verdict[running & (z <= -threshold)] = -1
        stop = running & ((verdict != 0) | (banded & near_margin(t, lcount, gcount, d)))
        cost[stop] = 2 * t
        running &= ~stop
    return Result(verdict, cost)


def agentstats(
    d: Design, old: Any, new: Any, gate: Gate, k: int, *, checks: int = 0, full: bool = False
) -> Result:
    """Single-look fresh-arm comparisons. Rare cases use the installed package."""
    np = import_module("numpy")
    a, b = old[:, :k], new[:, :k]
    if k == 10:
        verdict = evaluate(a, b, d.margin)
    elif k == 7:
        # The existing validator is specialized to ten runs. For seven,
        # both fixed-case and Welch variances can be computed in counts.
        stats = import_module("scipy.stats")
        cutoff = stats.chi2.isf(0.05, k - 1)

        def summarize(arm: Any) -> tuple[Any, Any, Any, Any, Any]:
            successes = arm.sum(1, dtype=np.int64)
            totals = successes.sum(1)
            across = k * (arm.sum(2, dtype=np.int64) ** 2).sum(1) - totals**2
            predicted = (successes * (k - successes)).sum(1)
            gap = (k - 1) * across - cutoff * predicted
            return (
                successes,
                totals,
                across,
                gap > 0,
                (predicted > 0) & (abs(gap) < 1e-9 * predicted),
            )

        sa, ta, va, hit_a, near_a = summarize(a)
        sb, tb, vb, hit_b, near_b = summarize(b)
        shift = tb - ta + k * d.tasks * d.points // 100
        pooled = sa + sb
        half = stats.norm.isf(0.025) * np.sqrt((pooled * (2 * k - pooled)).sum(1) / (2 * k - 1))
        shock = hit_a | hit_b
        x, y = va[shock], vb[shock]
        df = (k - 1) * (x + y) ** 2 / (x * x + y * y)
        half[shock] = stats.t.isf(0.025, df) * np.sqrt((x + y) / (k - 1))
        verdict = np.where(shift >= half, 1, np.where(shift < -half, -1, 0)).astype(np.int8)
        edge = (
            near_a
            | near_b
            | (abs(abs(shift) - half) < 1e-7)
            | (np.minimum(ta + tb, 2 * k * d.tasks - ta - tb) < 10)
        )
        for i in np.flatnonzero(edge):
            verdict[i] = reference(gate, a[i], b[i], d.margin)
    else:
        raise ValueError("expected seven or ten fresh runs per arm")
    if not 0 <= checks <= len(a):
        raise ValueError("bad audit size")
    for i in range(checks):
        if reference(gate, a[i], b[i], d.margin, full=full and i == 0) != verdict[i]:
            raise ValueError(f"agentstats disagreement at {d.name}, K={k}, draw {i}")
    return Result(verdict, np.full(len(old), 2 * k, dtype=np.int16))
