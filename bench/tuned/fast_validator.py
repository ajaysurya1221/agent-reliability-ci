"""Batched comparator for clean primary draws in the separate validation environment.

The public interface consumes exactly ten fresh runs per arm. No product code imports
this module. An explicit audit compares every result to saved agentstats gate results.
"""

from __future__ import annotations

import argparse
from fractions import Fraction
from functools import cache
from importlib import import_module
from pathlib import Path
from typing import Any

from bench.tuned.archive import digest, load_jobs, read, records
from bench.tuned.competitor import COMPARATOR, Gate
from bench.tuned.worlds import Round, Sample, Scenario, primary

_RESULT = {"PASS": 1, "BLOCK": -1, "INCONCLUSIVE": 0}
_EPS = 1e-10


@cache
def _constants() -> tuple[Any, Any, float, float]:
    if import_module("agentstats").__version__ != "0.14.0":
        raise ValueError("requires agentstats 0.14.0")
    np = import_module("numpy")
    stats = import_module("scipy.stats")
    return np, stats, float(stats.norm.ppf(0.975)), float(stats.chi2.isf(0.05, 9))


def _arm(x: Any, np: Any, critical: float) -> tuple[Any, Any, Any, Any, Any]:
    """All variance numerators are integers for the ten-run design."""
    if x.dtype.kind not in "biu" or (x.size and (x.min() < 0 or x.max() > 1)):
        raise ValueError("expected complete binary outcomes in an integer or boolean array")
    by_task = x.sum(axis=1, dtype=np.int32)
    by_run = x.sum(axis=2, dtype=np.int32)
    total = by_task.sum(axis=1, dtype=np.int64)
    # Both variance numerators have denominator 90*N**2. Guard the switch
    # to the Welch fallback against possible floating-point boundary ties.
    observed = 10 * (by_run**2).sum(axis=1, dtype=np.int64) - total**2
    predicted = (by_task * (10 - by_task)).sum(axis=1)
    gap = 9 * observed - critical * predicted
    near = (predicted > 0) & (np.abs(gap) <= _EPS * predicted)
    return by_task, total, observed, gap > 0, near


def reference(gate: Gate, old: Any, new: Any, margin: Fraction, *, full: bool = False) -> int:
    """Delegate rare and ambiguous paths to the pinned package."""
    s = Scenario("primary", old.shape[1], margin, Fraction(0))

    def bits(row: Any) -> str:
        return "".join("1" if v else "0" for v in row)

    sample = Sample(tuple(Round(bits(a), bits(b)) for a, b in zip(old, new, strict=True)), ())
    return _RESULT[gate.evaluate(s, sample, full=full)["fresh"][0]]


def evaluate(old: Any, new: Any, margin: float | Fraction) -> Any:
    """Return int8 PASS=1, BLOCK=-1, INCONCLUSIVE=0 for arrays (batch, 10, N)."""
    np, stats, normal, critical = _constants()
    m = Fraction(str(margin))
    if m not in (Fraction(1, 50), Fraction(3, 100)):
        raise ValueError("only 2- and 3-point margins are supported")
    a, b = np.asarray(old), np.asarray(new)
    if a.shape != b.shape or a.ndim != 3 or a.shape[1:] not in ((10, 100), (10, 200)):
        raise ValueError("expected two arrays with shape (batch, 10, 100 or 200)")
    n = a.shape[2]
    ca, ta, va, hit_a, near_a = _arm(a, np, critical)
    cb, tb, vb, hit_b, near_b = _arm(b, np, critical)
    # Measure distances and half-widths in successes (10*N times rate).
    pooled = ca + cb
    distance = tb - ta + int(m * 10 * n)
    half = normal * np.sqrt((pooled * (20 - pooled)).sum(axis=1) / 19)
    shock = hit_a | hit_b
    if np.any(shock):
        # Welch on ten runs per arm, Satterthwaite df. A positive shock
        # statistic implies strictly positive observed variance on that arm.
        x, y = va[shock], vb[shock]
        df = 9 * (x + y) ** 2 / (x**2 + y**2)
        half[shock] = stats.t.ppf(0.975, df) * np.sqrt((x + y) / 9)
    result = np.where(distance >= half, 1, np.where(distance < -half, -1, 0)).astype(np.int8)
    rare = np.minimum(ta + tb, 20 * n - ta - tb) < 10
    ambiguous = np.abs(np.abs(distance) - half) <= _EPS * 10 * n
    fallback = np.flatnonzero(rare | near_a | near_b | ambiguous)
    if fallback.size:
        gate = Gate()
        for i in fallback:
            result[i] = reference(gate, a[i], b[i], m)
    return result


def audit(source: Path, external: Path) -> int:
    """Check draw identities, archive hashes and all twelve primary cells."""
    from bench.tuned.analysis import external_rows

    np, *_ = _constants()
    jobs = load_jobs(source)
    manifest = read(external / "manifest.json")
    if (
        manifest["comparator"] != COMPARATOR
        or manifest["source_sha256"] != digest(source / "manifest.json")
        or {j.name for j in jobs} != {s.name for s in primary()}
    ):
        raise ValueError("expected paired primary results from agentstats 0.14.0")
    total = 0
    for job in jobs:
        s = job.scenario
        size = min(job.reps, 1024)
        batch = np.empty((2, size, 10, s.tasks), dtype=np.uint8)
        expected = np.empty(size, dtype=np.int8)
        pairs = zip(records(source, job), external_rows(external, job), strict=True)
        for (i, key, sample, _), (idx, h, answers) in pairs:
            verdict, k = answers["fresh"]
            if (idx, h, k) != (i, key, 10):
                raise ValueError("draws or horizons differ")
            slot = i % size
            expected[slot] = _RESULT[verdict]
            for arm in range(2):
                bits = "".join(row[arm] for row in sample.rounds[:10]).encode("ascii")
                batch[arm, slot] = np.frombuffer(bits, dtype=np.uint8).reshape(10, s.tasks) - 48
            used = slot + 1
            if used == size or i + 1 == job.reps:
                got = evaluate(batch[0, :used], batch[1, :used], s.margin)
                mismatch = np.flatnonzero(expected[:used] != got)
                if mismatch.size:
                    bad = i - slot + mismatch[0]
                    raise ValueError(f"decision mismatch in {job.name} at index {bad}")
        total += job.reps
    return total


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("external", type=Path)
    args = parser.parse_args()
    print(f"{audit(args.source, args.external)} fresh decisions matched")
