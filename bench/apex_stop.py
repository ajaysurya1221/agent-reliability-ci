"""Locked research-only finalists of the Apex study.

Candidates are named slack_stop, shift(e,l) and plus(e,l) as defined in
bench.apex_stop_state. Only the names in the lock for a design are served. The first is
always slack_stop, whose decisions equal bench.slack_stop exactly.
"""

from __future__ import annotations

import json
from functools import lru_cache
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any

from bench import slack_stop
from bench.apex_stop_paths import Stop, score_with, stops
from bench.apex_stop_paths import score_many as many
from bench.apex_stop_state import (
    EARLY,
    FIELDS,
    FUTILITY,
    HIGHEST,
    LATE,
    LOWEST,
    OFF,
    PREVIOUS,
    VERSION,
    Policy,
    State,
    Tables,
    build,
)
from bench.centered_worlds import Result
from bench.sparse_arrays import Design

LOCK = Path(__file__).with_name("apex_stop_lock.json")
LOCK_SHA256 = "7a568ab6f401cf7cecdc6b902d5cfc5935d9eed0a5350dae36817a94535482d6"
# Files that define the candidates. A registration pins these and whatever they import.
INPUTS = (
    "bench/apex_stop.py",
    "bench/apex_stop_state.py",
    "bench/apex_stop_paths.py",
    "bench/apex_stop_lock.json",
    "bench/slack_stop.py",
    "bench/slack_stop_state.py",
    "bench/slack_stop_model.py",
    "bench/slack_stop_lock.json",
)
DESIGNS = ((100, 2), (100, 3), (200, 2), (200, 3))
LIMIT = 12
Profile = tuple[tuple[str, ...], dict[str, Policy]]


def load(path: Path) -> dict[tuple[int, int], Profile]:
    """Every design's candidates, rebuilt from the lock and compared with its digests."""
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    if sha256(raw).hexdigest() != LOCK_SHA256:
        raise ValueError("unrecognized candidate lock")
    doc: Any = json.loads(raw)
    if (
        doc["version"] != VERSION
        or doc["eligible_for_ci"] is not False
        or doc["fields"] != list(FIELDS)
        or doc["futility_looks"] != list(FUTILITY)
        or doc["off"] != OFF
        or doc["shifts"]
        != dict(early_looks=list(EARLY), late_looks=list(LATE), range=[LOWEST, HIGHEST])
        or set(doc["profiles"]) != {f"{n}:{m}" for n, m in DESIGNS}
    ):
        raise ValueError("unrecognized candidate lock")
    out: dict[tuple[int, int], Profile] = {}
    for n, m in DESIGNS:
        row = doc["profiles"][f"{n}:{m}"]
        previous = slack_stop.policy(n, m)
        tables = Tables(
            tuple(tuple(v) for v in row["delta"]), tuple(tuple(v) for v in row["futility"])
        )
        names = tuple(str(c["name"]) for c in row["candidates"])
        if (
            row["previous"] != previous.digest
            or not names
            or names[0] != PREVIOUS
            or len(set(names)) != len(names)
            or len(names) > LIMIT
        ):
            raise ValueError("unrecognized candidate list")
        built: dict[str, Policy] = {}
        for c in row["candidates"]:
            p = build(previous, c["name"], tables)
            if p.digest != c["digest"]:
                raise ValueError("digest mismatch")
            built[p.name] = p
        out[n, m] = names, built
    return out


@lru_cache(maxsize=1)
def profiles() -> dict[tuple[int, int], Profile]:
    return load(LOCK)


def profile(n: int, points: int) -> Profile:
    if type(n) is not int or type(points) is not int or (n, points) not in DESIGNS:
        raise ValueError("requires 100 or 200 tasks and 2 or 3 points")
    return profiles()[n, points]


def candidates(n: int, points: int) -> tuple[str, ...]:
    return profile(n, points)[0]


def policy(n: int, points: int, name: str) -> Policy:
    found = profile(n, points)[1].get(name) if type(name) is str else None
    if found is None:
        raise ValueError("candidate is not in the lock for this design")
    return found


def state(n: int, points: int, name: str, *, unit_capital: bool = False) -> State:
    return State(policy(n, points, name), unit_capital=unit_capital)


def score(
    d: Design, old: Any, new: Any, name: str, checks: int = 1, unit_capital: bool = False
) -> tuple[Result, int]:
    p = policy(d.tasks, d.points, name)
    return score_with(d, old, new, p, checks, unit_capital=unit_capital)


def score_many(
    d: Design, old: Any, new: Any, names: tuple[str, ...], checks: int = 1
) -> dict[str, tuple[Result, int]]:
    """Several candidates on the same arms, sharing one pass over the rounds."""
    rules = tuple(policy(d.tasks, d.points, name) for name in names)
    return dict(zip(names, many(d, old, new, rules, checks), strict=True))


def stop(
    d: Design, old: Any, new: Any, name: str, checks: int = 1, unit_capital: bool = False
) -> Stop:
    """Decision, both capped wealth shares and the monitor veto at the candidate's stop."""
    p = policy(d.tasks, d.points, name)
    return stops(d, old, new, p, checks, unit_capital=unit_capital)


def credit(d: Design, old: Any, new: Any, name: str) -> tuple[Any, Any]:
    """Expected committed-coin credit per campaign and direction at the candidate's stop.

    The BLOCK value is min(1, BLOCK wealth / 40). The PASS value is min(1, PASS wealth /
    40), and zero when a monitor flag is set at the stop, because the flags that veto a
    PASS of the deterministic policy veto it here too. A value is one exactly when that
    side's wealth reached 40 and, for PASS, no flag is set. stop() returns the parts.
    """
    np = import_module("numpy")
    found = stop(d, old, new, name)
    return np.where(found.veto, 0.0, found.passing), found.blocking
