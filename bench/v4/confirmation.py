"""Read-only Bellman-5 replay. Only the disjoint smoke test is executable here.

A future witnessed registration must supply the independent seed, source lock,
checkpoint store and externally frozen tape digest. This is not a registrar,
an authorization check or a data collection command. See CONFIRMATION.md.
"""

from __future__ import annotations

import argparse
import re
from collections.abc import Iterator
from functools import cache
from hashlib import sha256
from importlib import import_module
from itertools import groupby
from pathlib import Path
from typing import Any

from arci.launch_ledger import advance, limit
from bench import ledger_results, low_audit, low_replay, low_stats, low_study, next_eval_paths
from bench import ledger_study as ls
from bench.frontier import online, study
from bench.ledger_bounds import ENDPOINTS, match, require
from bench.night_eval_stats import Row
from bench.sparse_arrays import Design
from bench.v4 import control, draw

DOMAIN = "arci-bellman-5/confirmation-tape/1"
SMOKE = "arci-bellman-5/non-scoring-smoke/1"
ROSTER = "f478e9f7e9894855ef5a8279f598329f1eb637a1caf31767c2ef02c012324dd9"
TOTAL = 133_440_000
POLICY = "bellman-5"
GATE = 5
SIDE = ("pr95", "released", "matched", "local", "scaled")
Grid = dict[str, list[Row]]


def roster() -> Grid:
    grid = low_study.roster()
    widths = {k: len(c) for k, c in grid.items()}
    match(widths, low_stats.WIDTH, "statistics widths")
    match(widths, low_audit.WIDTHS, "audit widths")
    match(low_study.COUNTS, low_audit.COUNTS, "campaign schedule")
    require(
        ls.digest(grid) == ROSTER
        and tuple(grid) == tuple(low_audit.COUNTS)
        and sum(widths[k] * low_study.COUNTS[k] for k in grid) == TOTAL
        and (low_study.SHARD, ls.BLOCK, draw.WIDTH) == (10_000, 2000, 70),
        "changed cohort plan",
    )
    require(
        (low_stats.POWER, low_stats.COST, low_stats.DIRECTION, low_stats.DIAGNOSTIC)
        == (0.015 / 162, 0.015 / 1084, 0.015 / 712, 0.005 / 258)
        and GATE == 5
        and POLICY == "bellman-5"
        and control.OPTIONS["bellman"] == control.Variant(100, True, True, True),
        "changed gates or policy",
    )
    control.packed()
    return grid


def _hex(value: str) -> None:
    require(type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None, "digest")


def _seed(seed: str) -> None:
    _hex(seed)
    require(seed != ls.digest(SMOKE), "smoke seed")


def jobs(root: Path, seed: str) -> Iterator[low_study.Job]:
    """Delegate the original 10,000-stream schedule, with a new domain."""
    _seed(seed)
    roster()
    fields = dict(domain=DOMAIN, roster=ROSTER, counts=low_study.COUNTS, finalists=[POLICY])
    yield from low_study.jobs({"protocol": fields}, seed, root)


def _draw(spec: Row, seed: str, count: int) -> bytes:
    """Seven K10 legs, natural Apex, PR 95, both v4 routes and two v2 controls."""
    np = import_module("numpy")
    value = int(seed, 16)
    data = draw.generate((spec, value, count, control.OPTIONS["bellman"]))
    require(data.dtype == np.uint8 and data.shape == (count, draw.WIDTH), "draw shape")
    if spec.get("full_agentstats"):
        # draw.generate delegates the exceptional cases but uses full=False.
        # Restore the original package check on the first draw of each flagged shard.
        d = Design(spec["source"], spec["n"], spec["m"])
        old, new, masks = draw.sample(spec, d, np.random.default_rng(value), min(count, ls.BLOCK))
        require(masks is None, "unexpected missing full check")
        result, _ = next_eval_paths.score(d, old[:1], new[:1], ("K10",), True)
        require(int(result["K10"].verdict[0]) + 1 == data[0, 2], "full agentstats disagreement")
    return data.tobytes()


def _wrap(seed: str, body: bytes) -> bytes:
    salt = bytes.fromhex(seed)
    return salt + sha256(salt + body).digest() + body


@cache
def _law_keys(section: str) -> tuple[str, ...]:
    return tuple(ls.digest(c) for c in roster()[section])


def checkpoint(job: low_study.Job, *, seed: str) -> bytes:
    """Regenerate one shard. Bind the law and the salt to the declared master seed."""
    _seed(seed)
    require(
        job.finalists == (POLICY,)
        and job.section in low_study.COUNTS
        and type(job.count) is int
        and job.count == low_study.SHARD
        and type(job.offset) is int
        and 0 <= job.offset < low_study.COUNTS[job.section]
        and job.offset % low_study.SHARD == 0
        and type(job.index) is int
        and 0 <= job.index < low_stats.WIDTH[job.section]
        and job.seed == ls.digest([DOMAIN, seed, job.section, job.index, job.offset])
        and ls.digest(job.spec) == _law_keys(job.section)[job.index],
        "unsupported job",
    )
    return _wrap(job.seed, _draw(job.spec, job.seed, job.count))


def read_checkpoint(job: low_study.Job) -> bytes:
    p = job.path
    require(
        not p.parent.is_symlink()
        and not p.is_symlink()
        and p.is_file()
        and p.stat().st_size == 64 + job.count * draw.WIDTH,
        "checkpoint size or redirection",
    )
    raw = p.read_bytes()
    require(
        raw == _wrap(job.seed, raw[64:]) and len(raw) == 64 + job.count * draw.WIDTH,
        "bad checkpoint identity or checksum",
    )
    return raw


def _order(key: str, section: str, offset: int, n: int, width: int) -> Any:
    np = import_module("numpy")
    salt = ls.digest(["low-order/1", key, section, offset])
    rng = np.random.Generator(np.random.PCG64(int(salt, 16)))
    return rng.permuted(np.broadcast_to(np.arange(width), (n, width)), axis=1)


def _scalar_route(
    tape: Any,
    order: Any,
    warm: Any,
    cold: Any,
    actual: tuple[Any, Any, Any],
) -> None:
    """Independently traverse the first full chronology of each block."""
    flags: list[bool] = []
    stable: list[bool] = []
    balance = 0
    for i in order[0].tolist():
        route = online.route(flags, stable=stable, required=GATE)
        require(
            (route == "direct") == warm[0, i] and (route == "local") == cold[0, i],
            "scalar history disagreement",
        )
        ceiling = (limit(balance) - 1) // 2
        row = tape[0, i]
        cut = False
        if route == "prior":
            rounds, verdict = int(row[0]) // 2, int(row[1])
            if rounds > ceiling:
                rounds, verdict, cut = ceiling, 1, True
            elif row[69] & 2:
                verdict = 3
        else:
            start = 21 if route == "direct" else 33
            rounds, verdict = divmod(int(row[start + ceiling - 9]), 5)
        launches = 1 + 2 * rounds
        require(
            (launches, verdict, cut) == tuple(m[0, i] for m in actual), "scalar debit disagreement"
        )
        balance = advance(balance, launches, earn=verdict != 3)
        flags.append(bool(row[69] & 1))
        stable.append(bool(row[69] & 4))


class Cohort:
    """Independent empty banks per method per stream, retaining original law indices."""

    def __init__(self, name: str, cells: list[Row]) -> None:
        self.name = name
        self.cells = cells
        self.routed = low_stats.Stats(name, cells)
        self.forced = low_stats.Stats(name, cells) if name == "boundary" else None
        self.routes = dict(direct=0, local=0, prior=0)
        # Descriptive arms have no new tests or votes in the registered gate.
        extra = (*SIDE, "direct") if self.forced is None else ()
        self.extras = {k: import_module("bench.low_replay")._Unconditional(cells) for k in extra}

    def add(self, tape: Any, order: Any) -> None:
        np = import_module("numpy")
        require(
            order.ndim == 2
            and order.shape[1] == len(self.cells)
            and np.array_equal(
                np.sort(order, axis=1), np.broadcast_to(np.arange(len(self.cells)), order.shape)
            ),
            "invalid chronology",
        )
        arms, warm, cold = study.replay(tape, order, GATE)
        natural, base = tape[:, :, 0], tape[:, :, 1]
        failed = (tape[:, :, 69] & 2) != 0
        missing = np.array([c.get("family") == "missing" for c in self.cells])
        require(
            not ((failed | (base == 3) | (tape[:, :, 2] == 3)) & ~missing).any(),
            "unexpected reference errors",
        )
        require(not (warm & cold).any(), "overlapping routes")
        self.routes["direct"] += int(warm.sum())
        self.routes["local"] += int(cold.sum())
        self.routes["prior"] += int((~(warm | cold)).sum())

        # The archived natural comparator retains its original missingness convention.
        # Candidate fallback gives the missing-budget error precedence at the same stop.
        t = natural[:, :, None] // 2
        cap = np.arange(9, 21, dtype=np.uint8)
        fallback = np.where(t > cap, 5 * cap + 4, 5 * t + np.where(failed, 3, base)[:, :, None])
        direct, local = tape[:, :, 21:33], tape[:, :, 33:45]
        chosen = np.where(warm[:, :, None], direct, np.where(cold[:, :, None], local, fallback))
        actual = low_replay.project(chosen.astype(np.uint8), order)
        _scalar_route(tape, order, warm, cold, actual)
        prior, prior_cost = ledger_results.project(tape, order)
        for got, expected in ((actual[:2], arms["hybrid"]), ((prior_cost, prior), arms["apex"])):
            require(
                all(np.array_equal(a, b) for a, b in zip(got, expected, strict=True)),
                "arm projection mismatch",
            )
        diagnostics = {}
        if self.name in ("boundary", "low"):
            diagnostics = {k: tape[:, :, i] for i, k in enumerate(low_stats.DIAGNOSTICS, 3)}
            require(not (tape[:, :, 2:9] > 2).any(), "unexpected K10 errors")
            if self.name == "boundary":
                require(not (tape[:, 8:, 3:9] != tape[:, 8:, 2:3]).any(), "concentrated K10 legs")
        inputs = (natural, base, prior_cost, prior, tape[:, :, 2], diagnostics, order)
        self.routed.add(*actual, *inputs)
        forced = low_replay.project(direct, order)
        if self.forced is not None:
            self.forced.add(*forced, *inputs)
        else:
            self.extras["direct"].add(*forced)
            for arm in SIDE:
                self.extras[arm].add(*arms[arm], None)

    def finish(self) -> Row:
        result = self.routed.finish()
        result.update(
            routes=self.routes.copy(), active=self.routes["direct"] + self.routes["local"]
        )
        if self.forced is not None:
            forced = self.forced.finish()
            result.update(
                enabled=forced["cells"],
                forced_cold=forced["cold"],
                forced_excess=forced["max_excess"],
            )
        else:
            result["descriptive"] = {k: v.finish() for k, v in self.extras.items()}
        return result


def _budget(rows: list[Row], cold: Row, peak: int, n: int, boundary: bool) -> None:
    for arm in ("candidate", "prior"):
        require(sum(r["launches"][arm] for r in rows) <= 20 * n * len(rows), "aggregate budget")
    require(type(peak) is int and 0 <= peak <= 60, "window excess")
    correct, cut, launches = (cold[k] for k in ("correct", "cut", "launches"))
    require(
        len(cold) == 3
        and all(type(x) is int and x >= 0 for x in cold.values())
        and correct + cut <= n
        and (not boundary or correct == 0)
        and cut <= sum(r["cut"]["candidate"] for r in rows)
        and 3 * n + 16 * cut <= launches <= 19 * n
        and (launches - n) % 2 == 0,
        "cold debit",
    )


def validate_cohort(name: str, cells: list[Row], result: Row, n: int) -> Row:
    """Use low_audit arithmetic without its old all-Apex cold-boundary premise."""
    a = import_module("bench.low_audit")
    match(result["streams"], n, "stream count")
    routes = result["routes"]
    require(
        set(routes) == {"direct", "local", "prior"}
        and all(type(k) is int and k >= 0 for k in routes.values())
        and sum(routes.values()) == n * len(cells)
        and routes["local"] >= n * min(2, len(cells))
        and routes["direct"] <= n * max(0, len(cells) - 8),
        "route support",
    )
    match(result["active"], routes["direct"] + routes["local"], "active routes")

    def rebuild(key: str) -> list[Row]:
        return [
            a._cell(name, i, c, r, n)
            for i, (c, r) in enumerate(zip(cells, result[key], strict=True))
        ]

    rows = rebuild("cells")
    _budget(rows, result["cold"], result["max_excess"], n, name == "boundary")
    fields = {"streams", "routes", "active", "groups", "limits", "cells", "cold", "max_excess"}
    checked: Row = dict(cells=rows, max_excess=result["max_excess"])
    if name == "boundary":
        fields.update(("enabled", "forced_cold", "forced_excess"))
        forced = rebuild("enabled")
        _budget(forced, result["forced_cold"], result["forced_excess"], n, True)
        for observed, direct in zip(rows, forced, strict=True):
            for field in ("counts", "launches", "cut"):
                for k in observed[field].keys() - {"candidate"}:
                    match(direct[field][k], observed[field][k], "boundary reference")
        checked["enabled"] = forced
    else:
        fields.add("descriptive")
        require(set(result["descriptive"]) == {*SIDE, "direct"}, "descriptive arms")
        for item in result["descriptive"].values():
            a._unconditional(item, n, cells)
    groups = a._groups(name, cells, rows, n)
    match(result["groups"], groups, "arm aggregates")
    limits = a._limits(name, groups, result["limits"], n)
    checked["limits"] = limits
    if name == "low":
        fields.update(("classification", "attribution"))
        bounds = limits["vs_K10"]
        label = "unresolved"
        if bounds["lower"] > 0:
            label = "superiority"
        elif bounds["lower"] > -0.01 and bounds["upper"] < 0.01:
            label = "parity"
        match(result["classification"], label, "raw K10 classification")
        match(
            result["attribution"],
            min(limits[k]["lower"] for k in ("prior_deficit", "attribution")) > 0,
            "diagnostic attribution",
        )
    require(set(result) == fields, "unexpected section fields")
    return checked


def decisions(checked: Row) -> dict[str, bool]:
    """Independent gate thresholds on reconstructed cells. No provenance decision."""
    benchmark = [r for k in low_stats.BENCHMARK for r in checked[k]["cells"]]
    errors = [e for r in benchmark for e in r.get("error", [])]
    routed = [e for r in checked["boundary"]["cells"] for e in r["error"]]
    forced = [e for r in checked["boundary"]["enabled"] for e in r["error"]]
    guards = [r["guard"]["lower"] for r in checked["historical"]["cells"]]
    endpoints = checked["historical"]["limits"]
    tails = sum(
        2 * len(intervals)
        for r in checked["boundary"]["cells"]
        for intervals in r["intervals"].values()
    )
    require(
        (len(benchmark), len(errors), len(routed), len(forced), len(guards), len(endpoints), tails)
        == (1084, 648, 32, 32, 144, 12, 256),
        "comparison families",
    )
    low = checked["low"]["limits"]
    stress = checked["stress"]["limits"]
    gap = low["vs_K10"]
    banks = [*checked.values()]
    rows = [r for section in banks for r in section["cells"]] + checked["boundary"]["enabled"]
    return dict(
        window=all(0 <= section["max_excess"] <= 60 for section in banks),
        cap=all(
            len(r["hist"]) == 42 and not r["hist"][1] and not any(r["hist"][::2]) for r in rows
        ),
        peak=all(r["upper"] <= 20 for r in benchmark),
        directions=all(e["upper"] <= e["allowed"] for e in errors + routed + forced),
        guards=all(g > -0.01 for g in guards),
        endpoints=all(endpoints[k]["lower"] > 0 for k in ENDPOINTS),
        lead=stress["vs_K10"]["lower"] > 0,
        retention=stress["retention"]["lower"] > -0.01,
        low_retention=low["retention"]["lower"] > -0.01,
        low_improvement=low["vs_prior"]["lower"] > 0,
        low_parity_or_lead=gap["lower"] > 0 or (gap["lower"] > -0.01 and gap["upper"] < 0.01),
    )


def audit(results: Row) -> dict[str, bool]:
    """Full roster only. Independent arithmetic cannot authenticate stream provenance."""
    grid = roster()
    require(results.keys() == grid.keys(), "cohorts")
    checked = {k: validate_cohort(k, v, results[k], low_study.COUNTS[k]) for k, v in grid.items()}
    flags = decisions(checked)
    match(low_stats.check(results), flags, "reconstructed decisions")
    return flags


def _replay(
    grid: Grid,
    counts: dict[str, int],
    work: Iterator[low_study.Job],
    seed: str,
    *,
    smoke: bool,
    expected: str | None = None,
) -> tuple[Row, str, str]:
    np = import_module("numpy")
    key = seed if smoke else ls.digest([DOMAIN, seed])
    digest, orders = sha256(), sha256()
    seen: set[str] = set()
    summaries: Row = {}
    for section, stream in groupby(work, key=lambda j: j.section):
        require(section in grid and section not in summaries, "duplicate or unknown cohort")
        cells = grid[section]
        cohort = Cohort(section, cells)
        count = 0
        for start, batch in groupby(stream, key=lambda j: j.offset):
            size = min(low_study.SHARD, counts[section] - count)
            require(size > 0 and start == count and start % ls.BLOCK == 0, "noncontiguous shard")
            data = np.empty((len(cells), size, draw.WIDTH), np.uint8)
            for i, (job, cell) in enumerate(zip(batch, cells, strict=True)):
                require(
                    job.index == i
                    and job.spec == cell
                    and job.count == size
                    and job.seed not in seen
                    and job.finalists == (POLICY,),
                    "bad coordinates",
                )
                seen.add(job.seed)
                if smoke:
                    raw = _wrap(job.seed, _draw(cell, job.seed, size))
                else:
                    raw = read_checkpoint(job)
                    if checkpoint(job, seed=seed) != raw:
                        raise ArithmeticError(f"regeneration mismatch {section}/{i}/{start}")
                digest.update(raw)
                data[i] = np.frombuffer(raw, dtype=np.uint8, offset=64).reshape(size, draw.WIDTH)
            for j in range(0, size, ls.BLOCK):
                block = data[:, j : j + ls.BLOCK].transpose(1, 0, 2)
                order = _order(key, section, start + j, len(block), len(cells))
                orders.update(order.astype("<u4").tobytes())
                cohort.add(block, order)
                del block
            count += size
            del data
        require(count == counts[section], "incomplete streams")
        summaries[section] = cohort.finish()
    require(tuple(summaries) == tuple(grid), "incomplete roster")
    if not smoke:
        match(digest.hexdigest(), expected, "externally pinned checkpoint digest")
    return summaries, digest.hexdigest(), orders.hexdigest()


def storage_digest(root: Path, seed: str) -> str:
    """Check complete inventory and identities before expensive regeneration."""
    _seed(seed)
    grid = roster()
    require(root.resolve(strict=True) == root and root.is_dir(), "canonical root required")
    inventory: dict[str, set[str]] = {k: set() for k in grid}
    for job in jobs(root, seed):
        inventory[job.section].add(job.path.name)
    require({p.name for p in root.iterdir()} == grid.keys(), "unexpected root entries")
    for name, files in inventory.items():
        folder = root / name
        require(
            len(files) * low_study.SHARD == low_study.COUNTS[name] * len(grid[name])
            and not folder.is_symlink()
            and {p.name for p in folder.iterdir()} == files,
            "unexpected shard inventory",
        )
    digest = sha256()
    for job in jobs(root, seed):
        digest.update(read_checkpoint(job))
    return digest.hexdigest()


def replay(root: Path, seed: str, expected: str) -> Row:
    """Regenerate and audit a sealed future study. No registration or output writes."""
    _hex(expected)
    match(storage_digest(root, seed), expected, "externally pinned checkpoint digest")
    grid = roster()
    summaries, tapes, orders = _replay(
        grid,
        low_study.COUNTS,
        jobs(root, seed),
        seed,
        smoke=False,
        expected=expected,
    )
    flags = audit(summaries)
    return dict(
        domain=DOMAIN,
        policy=POLICY,
        seed=seed,
        tapes=tapes,
        orders=orders,
        campaigns=TOTAL,
        results=summaries,
        checks=flags,
        simulation_pass=all(flags.values()),
        qualified=False,
        live_authorized=False,
        eligible_for_ci=False,
    )


def _smoke_grid() -> Grid:
    grid = roster()
    historical = grid["historical"]
    grid["historical"] = [
        next(c for c in historical if f"{c['stage']}/endpoint/{c['shape']}" == k)
        for k in sorted(ENDPOINTS)
    ]
    grid["stress"] = grid["stress"][:2]
    grid["other"] = grid["other"][:2]
    outside = grid["outside"]
    grid["outside"] = [
        next(c for c in outside if c["family"] == family)
        for family in sorted({c["family"] for c in outside})
    ]
    grid["low"] = grid["low"][:4]
    return grid


def smoke() -> Row:
    """Tiny disjoint pipeline exercise. No scored seed, file path or result gate."""
    grid = _smoke_grid()
    counts = dict.fromkeys(grid, 3)
    key = ls.digest(SMOKE)
    work = (
        low_study.Job(k, i, 0, counts[k], ls.digest([SMOKE, k, i]), c, Path(), (POLICY,))
        for k, v in grid.items()
        for i, c in enumerate(v)
    )
    summaries, tapes, orders = _replay(grid, counts, work, key, smoke=True)
    for k, v in grid.items():
        validate_cohort(k, v, summaries[k], counts[k])
    return dict(
        domain=SMOKE,
        policy=POLICY,
        campaigns=sum(len(v) * counts[k] for k, v in grid.items()),
        tapes=tapes,
        orders=orders,
        summary=ls.digest(summaries),
        qualified=False,
        live_authorized=False,
        eligible_for_ci=False,
    )


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(ls.encode(smoke()).decode("ascii"))
