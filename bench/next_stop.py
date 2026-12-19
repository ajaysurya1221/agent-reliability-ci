"""Repository-only experiment for paired forecasts and predictable stopping.

The lock is selected on development data, including previously studied
transfer and stress panels. It does not authorize a CI decision rule.
"""

from __future__ import annotations

from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from typing import Any

from bench.centered_worlds import Result
from bench.next_stop_model import LABEL, Controller, StakeSpec, State, create
from bench.next_stop_paths import score_with
from bench.night_stop_model import Node
from bench.sparse_arrays import Design
from bench.tuned.archive import dump, read

NEXT_INPUTS = ("bench/next_stop_lock.json",)
LOCK = Path(__file__).with_name("next_stop_lock.json")
FINGERPRINT = "e5f8e6e37bec430f61b60f0d03e507ffaaaf0f8a7d739449112801a75c35666a"


def load(path: Path, n: int, m: int) -> Controller:
    if type(n) is not int or type(m) is not int or n not in (100, 200) or m not in (2, 3):
        raise ValueError("requires 100 or 200 tasks and 2 or 3 points")
    doc = read(path)
    if (
        sha256(dump(doc)).hexdigest() != FINGERPRINT
        or doc["eligible_for_ci"] is not False
        or doc["version"] != LABEL
    ):
        raise ValueError("unrecognized continuation lock")
    entry = doc["designs"][f"{n}:{m}"]
    spec = StakeSpec(**entry["profile"])
    base = tuple(Node(*row) for row in entry["branches"])
    trees = tuple((*base, *(Node(2, x, -1, -2) for x in cut)) for cut in entry["limits"])
    a, b = entry["allowance"]
    controller = create(n, m, spec, trees, entry["variant"], (a, b))
    if controller.digest != entry["digest"]:
        raise ValueError("stored policy fingerprint mismatch")
    return controller


@lru_cache(maxsize=4, typed=True)
def policy(n: int, points: int) -> Controller:
    return load(LOCK, n, points)


def state(n: int, points: int) -> State:
    return State(policy(n, points))


def score(d: Design, old: Any, new: Any, checks: int = 8) -> tuple[Result, int]:
    return score_with(d, old, new, policy(d.tasks, d.points), checks)
