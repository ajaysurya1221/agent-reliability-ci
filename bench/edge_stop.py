"""Frozen offline experiment. The sole registered design is 100 tasks, 2 points."""

from __future__ import annotations

from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from typing import Any

from bench.centered_worlds import Result
from bench.edge_stop_model import LABEL, Exposure, Policy, State, build
from bench.edge_stop_paths import score_with
from bench.next_stop_model import StakeSpec
from bench.sparse_arrays import Design
from bench.tuned.archive import dump, read

EDGE_INPUTS = ("bench/edge_stop_lock.json",)
LOCK = Path(__file__).with_name("edge_stop_lock.json")
FINGERPRINT = "37202b3f5e1949f9a405468187107b54af51538cb163c2c5be827ec9193d1517"


def load(path: Path) -> Policy:
    record = read(path)
    if (
        sha256(dump(record)).hexdigest() != FINGERPRINT
        or record["version"] != LABEL
        or record["eligible_for_ci"] is not False
        or record["design"] != "100:2"
    ):
        raise ValueError("unrecognized 100:2 fit")
    exposure = Exposure(StakeSpec(**record["stakes"]), *record["tilt"])
    cuts = tuple(tuple(int(z) for z in row) for row in record["cuts"])
    policy = build(exposure, cuts, tuple(record["effects"]))
    if record["digest"] != policy.digest:
        raise ValueError("unexpected generated policy")
    return policy


@lru_cache(maxsize=1, typed=True)
def policy(n: int, points: int) -> Policy:
    if type(n) is not int or type(points) is not int or (n, points) != (100, 2):
        raise ValueError("requires 100 tasks and 2 points")
    return load(LOCK)


def state(n: int, points: int) -> State:
    return State(policy(n, points))


def score(d: Design, old: Any, new: Any, checks: int = 1) -> tuple[Result, int]:
    return score_with(d, old, new, policy(d.tasks, d.points), checks)
