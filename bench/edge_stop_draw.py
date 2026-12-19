"""Generate new development trajectories without reading an evaluation stream."""

from __future__ import annotations

from importlib import import_module
from typing import Any, NamedTuple

from bench.centered_worlds import seed
from bench.edge_stop_features import FEATURES
from bench.edge_stop_model import LOOKS, Exposure
from bench.edge_stop_paths import full, repair_training
from bench.next_stop_model import StakeSpec
from bench.next_stop_train import draw, work
from bench.night_k10 import score
from bench.night_stop_paths import Path as Outcomes
from bench.night_stop_train import Batch
from bench.v21_compare import Job, gate

# Starting stake profile from the earlier development controller. The newly
# estimated continuation policy is independent of all earlier stopping trees.
BASE = StakeSpec(
    min_level=3,
    passing=25,
    blocking=100,
    strict=100,
    sporadic=100,
    cap=130,
    first_p=20,
    first_b=18,
    second_p=105,
    second_b=110,
    usual_b=105,
    sustained=5,
)


class Sample(NamedTuple):
    domain: str
    reps: int
    synthetic: int
    stress: int
    variable: int


def plan(s: Sample) -> list[Job]:
    jobs = work(100, 2, s.reps, s.synthetic, s.stress, ("whole", "individual", "half"))
    result: list[Job] = []
    for j in jobs:
        if j.stage == "intermediate":
            if s.variable:
                result.append(j._replace(reps=s.variable))
        elif j.stage == "stress" and j.shape != "heterogeneous":
            q = int(j.shape.split(":")[-1])
            result.append(j._replace(target=1 if q < 4 else -1 if q > 4 else None))
        else:
            result.append(j)
    return result


def candidate() -> Exposure:
    return Exposure(
        BASE._replace(
            min_level=2, cap=150, blocking=75, strict=75, first_p=20, second_p=95, second_b=90
        ),
        18,
        14,
    )


def merge(jobs: list[Job], path: Outcomes) -> Batch:
    np = import_module("numpy")
    sizes = np.array([j.reps for j in jobs])
    starts = np.cumsum(sizes) - sizes
    groups = np.repeat(np.arange(len(jobs)), sizes)
    truth = np.repeat([j.target or 2 for j in jobs], sizes)
    return Batch(path, jobs, truth, groups, starts, sizes)


def sample(s: Sample, profile: Exposure, *, k10: bool = True) -> tuple[Batch, Any]:
    np = import_module("numpy")
    jobs = plan(s)
    n = sum(j.reps for j in jobs)
    path = Outcomes(
        np.empty((len(LOOKS), FEATURES, n), np.int16),
        np.empty(n, np.int8),
        np.empty(n, np.int16),
        np.empty(n, bool),
    )
    competitor = np.zeros(n, np.int8)
    start = 0
    for j in jobs:
        rng = np.random.default_rng(seed(j.d, j.shape, "edge-stop/1/" + s.domain))
        for k in range(0, j.reps, 2500):
            count = min(j.reps - k, 2500)
            ix = slice(start, start + count)
            x, y = draw(j._replace(reps=count), rng)
            result = full(j.d, x, y, profile)
            repair_training(result, x, y, profile)
            path.features[:, :, ix] = result.features
            path.verdict[ix] = result.verdict
            path.launches[ix] = result.launches
            path.edge[ix] = result.edge
            if k10 and j.stage in ("primary", "transfer", "challenge"):
                competitor[ix] = score(j.d, x, y, gate()).verdict
            start += count
    return merge(jobs, path), competitor
