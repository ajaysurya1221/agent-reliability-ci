"""Locked research-only distance-to-go controller for paired evaluations."""

from __future__ import annotations

from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from typing import Any

from bench.centered_worlds import Result
from bench.slack_stop_model import Config
from bench.slack_stop_paths import score_with
from bench.slack_stop_state import VERSION, Policy, State, build
from bench.sparse_arrays import Design
from bench.tuned.archive import dump, read

SLACK_INPUTS = ("bench/slack_stop_lock.json",)
LOCK = Path(__file__).with_name("slack_stop_lock.json")
FINGERPRINT = "dd73f8d135cdf2e3943211bf0173a1c1b2a54e6d1df0dcfd33697c125d94881a"


def load(path: Path, n: int, points: int) -> Policy:
    if type(n) is not int or type(points) is not int or n not in (100, 200) or points not in (2, 3):
        raise ValueError("requires 100 or 200 tasks and 2 or 3 points")
    doc = read(path)
    if (
        sha256(dump(doc)).hexdigest() != FINGERPRINT
        or doc["version"] != VERSION
        or doc["eligible_for_ci"] is not False
    ):
        raise ValueError("unrecognized continuation policy")
    row = doc["profiles"][f"{n}:{points}"]
    p = build(
        n,
        points,
        Config(**row["rule"]),
        tuple(tuple(x) for x in row["cuts"]),
        tuple(row["effects"]),
    )
    if p.digest != row["digest"]:
        raise ValueError("digest mismatch")
    return p


@lru_cache(maxsize=4, typed=True)
def policy(n: int, points: int) -> Policy:
    return load(LOCK, n, points)


def state(n: int, points: int) -> State:
    return State(policy(n, points))


def score(d: Design, old: Any, new: Any, checks: int = 1) -> tuple[Result, int]:
    return score_with(d, old, new, policy(d.tasks, d.points), checks)
