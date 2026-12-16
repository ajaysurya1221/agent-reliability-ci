"""Intermediate coupling laws for checking continuation generalization.

The only changes across spread factors are how many tasks are noisy and
how correlated their arms are. For the no-loss law, all settings in a row
have the same expected aggregate baseline, candidate and disagreement.
Labels are independent between tasks and rounds. The known mean loss is
set by thinning candidate passes independently of every other label.
"""

from __future__ import annotations

from importlib import import_module
from itertools import product
from typing import Any

from bench.centered_worlds import seed
from bench.night_stop_model import HORIZON, Profile
from bench.night_stop_paths import Path, full
from bench.night_stop_train import Batch
from bench.sparse_arrays import Design
from bench.v21_compare import Job


def cases(n: int, m: int, reps: int) -> list[Job]:
    return [
        Job(
            "intermediate",
            Design(f"vary{q}x{spread}", n, m),
            f"loss{j}",
            1 if j < 4 else -1 if j > 4 else None,
            reps,
        )
        for q, spread, j in product((3, 5, 7), (2, 3, 4, 6), range(9))
    ]


def paired(job: Job, rng: Any) -> tuple[Any, Any]:
    np = import_module("numpy")
    d = job.d
    q, spread = (int(x) for x in d.cell.removeprefix("vary").split("x"))
    n = d.tasks
    j = int(job.shape.removeprefix("loss"))
    active = 2 * ((q * spread * n + 199) // 200)
    definite = 70 * n // 100 - active // 2
    if not 0 <= definite <= n - active or not 2 * q * n <= 100 * active or not 0 <= j <= 8:
        raise ValueError("infeasible intermediate law")
    shape = job.reps, HORIZON, active
    a = np.zeros((job.reps, HORIZON, n), bool)
    a[:, :, :active] = rng.random(shape) < 0.5
    a[:, :, active : active + definite] = True
    b = a.copy()
    b[:, :, :active] ^= rng.random(shape) < (q * n) / (100 * active)
    b &= rng.random(a.shape) >= j * d.points / 280
    return a, b


def sample(n: int, m: int, spec: Profile, domain: str, reps: int) -> Batch:
    np = import_module("numpy")
    work = cases(n, m, reps)
    paths = []
    for job in work:
        rng = np.random.default_rng(seed(job.d, job.shape, "night-stop-" + domain))
        a, b = paired(job, rng)
        paths.append(full(job.d, a, b, spec))
    path = Path(*(np.concatenate([x[j] for x in paths], axis=-1) for j in range(4)))
    group = np.repeat(np.arange(len(work)), reps)
    truth = np.repeat(np.array([j.target or 2 for j in work]), reps)
    return Batch(path, work, truth, group, np.arange(len(work)) * reps, np.full(len(work), reps))


def combine(b: Batch, other: Batch) -> Batch:
    np = import_module("numpy")
    if (
        b.cells[0].d.tasks != other.cells[0].d.tasks
        or b.cells[0].d.points != other.cells[0].d.points
    ):
        raise ValueError("design mismatch")
    return Batch(
        Path(*(np.concatenate([b.path[i], other.path[i]], axis=-1) for i in range(4))),
        b.cells + other.cells,
        np.concatenate([b.truth, other.truth]),
        np.concatenate([b.group, other.group + len(b.cells)]),
        np.concatenate([b.starts, other.starts + len(b.truth)]),
        np.concatenate([b.sizes, other.sizes]),
    )
