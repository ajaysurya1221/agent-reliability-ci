"""Fresh deterministic development draws for the near-margin experiment.

The stage and source select simulated input pairs only. No source identity,
intervention label, target, loss or panel statistic is a scoring input.
"""

from __future__ import annotations

from collections.abc import Iterator
from hashlib import sha256
from importlib import import_module
from typing import Any, NamedTuple

from bench.centered_confirmation import boundary
from bench.night_eval_cells import cells
from bench.night_stop_paths import Path as Outcomes
from bench.night_stop_train import Batch
from bench.night_stress import draw, grid, panel
from bench.sparse_arrays import Design
from bench.tuned.archive import dump
from bench.v21_compare import Job
from bench.v21_worlds import generate

VERSION = "slack-stop-development/1"
SPLIT = 1500


class Sizes(NamedTuple):
    domain: str
    historical: int
    independent: int
    stress: int


def plan(n: int, m: int, s: Sizes) -> list[dict[str, Any]]:
    rows = cells(s.historical, s.independent)
    data = rows + grid({"cells": rows}, s.stress)
    return [r for r in data if r["n"] == n and r["m"] == m]


def design(r: dict[str, Any]) -> Design:
    return Design(r["source"], r["n"], r["m"])


def random(r: dict[str, Any], domain: str) -> Any:
    np = import_module("numpy")
    keys = ("source", "n", "m", "stage", "shape", "layout")
    key = sha256(dump([VERSION, domain, *(r[k] for k in keys)])).digest()
    return np.random.Generator(np.random.PCG64(int.from_bytes(key, "big")))


def pairs(r: dict[str, Any], rng: Any, count: int) -> tuple[Any, Any]:
    d = design(r)
    if r["layout"] == "independent":
        if r["shape"] == "heterogeneous":
            return boundary(d, rng, count)
        return generate(d, r["shape"], None, rng, count)
    data = panel(d.cell, d.tasks)
    if r["layout"] == "whole_round_bootstrap":
        return generate(d, r["shape"], data, rng, count)
    return draw(r, data, rng, count)


def stream(rows: list[dict[str, Any]], s: Sizes) -> Iterator[tuple[Any, Any]]:
    """Join adjacent cells for vector speed without interleaving their random draws."""
    np = import_module("numpy")
    carry: list[tuple[Any, Any]] = []
    pending = 0
    for r in rows:
        rng = random(r, s.domain)
        for start in range(0, r["reps"], SPLIT):
            count = min(SPLIT, r["reps"] - start)
            carry.append(pairs(r, rng, count))
            pending += count
            if pending >= SPLIT:
                yield np.concatenate([a for a, _ in carry]), np.concatenate([b for _, b in carry])
                pending = 0
                carry.clear()
    if carry:
        yield np.concatenate([a for a, _ in carry]), np.concatenate([b for _, b in carry])


def combine(rows: list[dict[str, Any]], results: list[Outcomes]) -> Batch:
    np = import_module("numpy")
    path = Outcomes(*(np.concatenate(parts, axis=-1) for parts in zip(*results, strict=True)))
    sizes = np.asarray([r["reps"] for r in rows])
    starts = np.cumsum(sizes) - sizes
    group = np.repeat(np.arange(len(rows)), sizes)
    truth = np.repeat([r["target"] or 2 for r in rows], sizes)
    jobs = []
    for r in rows:
        stage = r["stage"] if r["layout"] in ("independent", "whole_round_bootstrap") else "stress"
        jobs.append(Job(stage, design(r), r["shape"], r["target"], r["reps"]))
    return Batch(path, jobs, truth, group, starts, sizes)
