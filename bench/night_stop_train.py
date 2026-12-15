"""Offline stopping-value regression on uncensored all-way paths.

At each decision stage compare stopping (reward zero) with continuing
under the fitted later controls. Net value is the observed future correct
decision minus a price per additional launch. Terminal paths are excluded.
A small integer decision tree estimates conditional expected net value
from completed-prefix features. The experiment label sets training reward
and cost weights only. It is never a feature at prediction time.
"""

from __future__ import annotations

from importlib import import_module
from typing import Any, NamedTuple

from bench.centered_worlds import panel_array, seed
from bench.night_stop_model import Profile, Tree
from bench.night_stop_paths import Path, full, prune
from bench.v21_compare import Job, jobs, sources
from bench.v21_worlds import generate


class Batch(NamedTuple):
    path: Path
    cells: list[Job]
    truth: Any
    group: Any
    starts: Any
    sizes: Any


def sample(n: int, m: int, spec: Profile, domain: str, reps: int, synth: int) -> Batch:
    np = import_module("numpy")
    work = [j for j in jobs(reps, synth) if (j.d.tasks, j.d.points) == (n, m)]
    outcomes = []
    for j in work:
        d = j.d
        panel = None if j.stage == "synthetic" else panel_array(sources()[d.cell].subset(n))
        rng = np.random.default_rng(seed(d, j.shape, "night-stop-" + domain))
        for i in range(0, j.reps, 1000):
            a, b = generate(d, j.shape, panel, rng, min(j.reps - i, 1000))
            outcomes.append(full(d, a, b, spec))
    path = Path(*(np.concatenate([p[k] for p in outcomes], axis=-1) for k in range(4)))
    sizes = np.array([j.reps for j in work])
    starts = np.cumsum(sizes) - sizes
    group = np.repeat(np.arange(len(sizes)), sizes)
    truth = np.repeat(np.array([j.target or 2 for j in work]), sizes)
    return Batch(path, work, truth, group, starts, sizes)


def stats(b: Batch, trees: tuple[Tree, ...]) -> tuple[Any, Any]:
    np = import_module("numpy")
    r = prune(b.path, trees)
    correct = np.add.reduceat(r.verdict == b.truth, b.starts) / b.sizes
    mean = np.add.reduceat(r.launches, b.starts) / b.sizes
    return correct, mean


def summary(b: Batch, trees: tuple[Tree, ...]) -> dict[str, Any]:
    np = import_module("numpy")
    power, cost = stats(b, trees)
    metrics = {}
    for stage in ("primary", "challenge", "transfer", "synthetic"):
        ix = [i for i, j in enumerate(b.cells) if j.stage == stage and j.target]
        metrics[stage] = dict(
            accuracy=float(power[ix].mean()),
            cost=float(cost[ix].mean()),
            worst=float(cost[ix].max()),
            over=int((cost[ix] > 19.45).sum()),
        )
    unchanged = [
        i for i, j in enumerate(b.cells) if j.shape == "identical" and j.stage == "transfer"
    ]
    top = np.argsort(-cost)[:4]
    return dict(
        groups=metrics,
        transfer_unchanged=float(power[unchanged].mean()),
        hardest=[(b.cells[k].d.cell, b.cells[k].shape, float(cost[k])) for k in top],
        over=int((cost > 19.45).sum()),
        worst=float(cost.max()),
        cost=float(cost.mean()),
        primary_oa=[float(power[i]) for i, j in enumerate(b.cells) if j.d.cell == "oa-tool"],
        unchanged=[(b.cells[i].d.cell, float(power[i])) for i in unchanged],
    )
