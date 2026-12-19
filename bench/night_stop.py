"""Locked, repository-only finite-horizon stopping experiment.

Results describe development panels. They cannot confer CI eligibility.
Adapter uses the same state, policy and paired-score interfaces as v21.
"""

from __future__ import annotations

from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from typing import Any

from bench.centered_worlds import Result
from bench.night_stop_model import Controller, Node, Profile, State, create
from bench.night_stop_paths import score_with
from bench.sparse_arrays import Design
from bench.tuned.archive import dump, read

NIGHT_INPUTS = ("bench/night_stop_lock.json",)
LOCK = Path(__file__).with_name("night_stop_lock.json")
FINGERPRINT = "4f46ec2794b20f4fd4add0f2d0e62db37bf966c2f44eb2fdb5e9caef34815f78"


def load(path: Path, n: int, points: int) -> Controller:
    if type(n) is not int or type(points) is not int or n not in (100, 200) or points not in (2, 3):
        raise ValueError("requires 100 or 200 tasks and 2 or 3 points")
    doc = read(path)
    if sha256(dump(doc)).hexdigest() != FINGERPRINT or doc["eligible_for_ci"] is not False:
        raise ValueError("unrecognized continuation lock")
    entry = doc["designs"][f"{n}:{points}"]
    spec = Profile(**entry["profile"])
    trees = tuple(tuple(Node(*row) for row in t) for t in entry["trees"])
    p = create(n, points, spec, trees)
    if p.digest != entry["digest"]:
        raise ValueError("reconstructed policy fingerprint mismatch")
    return p


@lru_cache(maxsize=4, typed=True)
def policy(n: int, points: int) -> Controller:
    return load(LOCK, n, points)


def state(n: int, points: int) -> State:
    return State(policy(n, points))


def score(d: Design, old: Any, new: Any, checks: int = 8) -> tuple[Result, int]:
    return score_with(d, old, new, policy(d.tasks, d.points), checks)
