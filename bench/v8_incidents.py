"""Repeat all paired incident scenarios under locked Centered v7 and v8 policies.

Only complete-label offline stress cells are scored. The comparison is
descriptive and reuses the exact public randomized-slot simulation streams.
"""

from __future__ import annotations

import argparse
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any

from arci import centered as ct
from bench import centered_compare as v7
from bench import paired_incident as original
from bench import v8_compare as v8
from bench import v8_paths
from bench.centered_paths import paths, tables
from bench.centered_worlds import Result
from bench.sparse_arrays import DESIGNS, Design
from bench.tuned.archive import dump, read, write
from bench.tuned.competitor import COMPARATOR, Gate
from bench.tuned.fast_validator import evaluate, reference
from bench.tuned_history import COMMIT, DIGEST, History, history, load

ROOT = Path(__file__).parent
LOCK = ROOT / "v8_lock.json"
ARCHIVE = ROOT / "paired_incident_results.json"
VERSION = "v8-incident-stress/1"
GROUP = 8
BATCH = GROUP * original.BATCH
METHODS = ("v7", "v7_veto", "v8", "v8_veto", "agentstats")
COUNTS = ("n", "PASS", "BLOCK", "launch_sum", "above20")
Row = dict[str, int | float]
Cells = dict[str, dict[str, Row]]


def batches(d: Design) -> Iterator[tuple[int, dict[str, Any]]]:
    """Group eight original batches without changing PCG draw order."""
    np = import_module("numpy")
    rng = np.random.Generator(np.random.PCG64(original.seed(d)))
    if any(count % BATCH for count in original.scenarios().values()):
        raise ValueError("batch alignment with incident reference changed")
    data: dict[str, Any] = {}
    for start in range(0, original.BOUNDARY, BATCH):
        # Consumer must finish scoring all scenarios before advancing.
        for first in range(0, BATCH, original.BATCH):
            for name, array in original.draws(rng, d.tasks).items():
                if name not in data:
                    data[name] = np.empty((BATCH, *array.shape[1:]), dtype=array.dtype)
                data[name][first : first + original.BATCH] = array
        yield start, data


def add(row: Row, r: Result) -> None:
    np = import_module("numpy")
    if (
        r.verdict.shape != (BATCH,)
        or r.launches.shape != r.verdict.shape
        or not np.isin(r.verdict, (-1, 0, 1)).all()
        or not np.all((r.launches >= 3) & (r.launches <= 41))
    ):
        raise ValueError("invalid incident batch")
    row["n"] += len(r.verdict)
    row["PASS"] += int((r.verdict == 1).sum())
    row["BLOCK"] += int((r.verdict == -1).sum())
    row["launch_sum"] += int(r.launches.sum())
    row["above20"] += int((r.launches > 20).sum())


def finish(row: Row) -> None:
    n = row["n"]
    row["INC"] = n - row["PASS"] - row["BLOCK"]
    row["mean_launches"] = row["launch_sum"] / n
    row["pass_pct"] = 100 * row["PASS"] / n
    row["block_pct"] = 100 * row["BLOCK"] / n


def run_design(
    job: tuple[Design, History], *, prior: dict[str, Any], selected: dict[str, Any]
) -> tuple[str, Cells, dict[str, int]]:
    np = import_module("numpy")
    d, panel = job
    key = f"{d.tasks}:{d.points}"
    variant, limit = ct.DESIGNS[d.tasks, d.points]
    if variant != "stable" or prior[key] != {
        "variant": variant,
        "stop_after": limit,
        "policy_sha256": tables(d.tasks, d.points, variant).digest,
    }:
        raise ValueError("unrecognized v7 policy")
    gate = Gate()
    bits = "".join(a + b for a, b in panel.rounds).encode("ascii")
    table = np.frombuffer(bits, dtype=np.uint8).reshape(64, d.tasks) == ord("1")
    baseline = table.mean(0)
    successes = int(table.sum())
    rows = original.scenarios()
    cells: Cells = {k: {m: dict.fromkeys(COUNTS, 0) for m in METHODS} for k in rows}
    audits = {"v7": 0, "v8": 0, "agentstats": 0}
    for start, u in batches(d):
        for name, count in rows.items():
            if start >= count:
                continue
            cell = cells[name]
            old, new = original.labels(name, u, table, baseline, float(d.margin))
            full, checks = paths(d, "stable", old, new, checks=1)
            a = v7.stop(full, limit)
            b = v8_paths.score(d, old, new, selected[key])
            v8.audit(d, old, new, b, 1)
            audits["v7"] += checks
            audits["v8"] += 1
            for method, actual in (("v7", a), ("v8", b)):
                add(cell[method], actual)
                held = original.veto(old, actual.verdict, actual.launches, successes)
                add(cell[method + "_veto"], Result(held, actual.launches))
            before, after = old[:, :10], new[:, :10]
            other = evaluate(before, after, d.margin)
            if not start:
                if other[0] != reference(gate, before[0], after[0], d.margin):
                    raise ValueError(f"agentstats audit failure in {d.name} {name}")
                audits["agentstats"] += 1
            add(cell["agentstats"], Result(other, np.full(len(other), 20, np.int16)))
    for methods in cells.values():
        for row in methods.values():
            finish(row)
    print(f"validated {d.name} on {sum(rows.values())} paired paths", flush=True)
    return d.name, cells, audits


def reference_archive() -> dict[str, Any]:
    archived = read(ARCHIVE)
    if (
        archived["history_sha256"] != DIGEST
        or archived["history_commit"] != COMMIT
        or archived["comparator"] != COMPARATOR
        or archived["version"] != original.VERSION
        or archived["batch"] != original.BATCH
        or original.research_digest(archived["designs"]) != original.EXPECTED
    ):
        raise ValueError("unrecognized incident archive")
    return archived


def summarize(designs: dict[str, Cells], archived: dict[str, Any]) -> Cells:
    """Require exact K10 reproduction and pool each condition across eight designs."""
    scenarios = original.scenarios()
    if set(designs) != {d.name for d in DESIGNS} or len(scenarios) != 32:
        raise ValueError("incomplete design set")
    pooled: Cells = {k: {m: dict.fromkeys(COUNTS, 0) for m in METHODS} for k in scenarios}
    for design, rows in designs.items():
        if rows.keys() != scenarios.keys():
            raise ValueError("incomplete incident grid")
        for name, methods in rows.items():
            if set(methods) != set(METHODS):
                raise ValueError("missing method")
            expected = archived["designs"][design][name]["agentstats"]
            if {k: methods["agentstats"][k] for k in expected} != expected:
                raise ValueError(f"K10 changed in {design} {name}")
            for method, row in methods.items():
                n = scenarios[name]
                counts = {k: row[k] for k in COUNTS}
                if any(type(x) is not int or x < 0 for x in counts.values()) or (
                    row["n"] != n
                    or row["above20"] > n
                    or row["INC"] < 0
                    or not 3 * n <= row["launch_sum"] <= 41 * n
                    or (method == "agentstats" and row["above20"])
                ):
                    raise ValueError("invalid counts or costs")
                finish(counts)
                if counts != row:
                    raise ValueError("inconsistent derived totals")
                if method.endswith("_veto"):
                    bare = methods[method.removesuffix("_veto")]
                    if row["PASS"] > bare["PASS"] or any(
                        row[k] != bare[k] for k in ("BLOCK", "launch_sum", "above20")
                    ):
                        raise ValueError("veto altered cost, BLOCK or added PASS")
                for k in COUNTS:
                    pooled[name][method][k] += row[k]
    for methods in pooled.values():
        for row in methods.values():
            finish(row)
    return pooled


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--locked", "--lock-sha256", required=True, help="canonical v8 development lock digest"
    )
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=3, choices=range(1, 9))
    args = parser.parse_args()
    if args.out.exists():
        parser.error("output already exists")
    selected = v8.registered(LOCK, args.locked)
    prior = read(ROOT / "centered_lock.json")
    v7.validate(prior)
    archived = reference_archive()
    blobs = load()
    panels = {name: history(blobs, name) for name in ("oa-tool", "an-tool")}
    jobs = [(d, panels[d.cell].subset(d.tasks)) for d in DESIGNS]
    worker = partial(run_design, prior=prior["policies"], selected=selected)
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        runs = list(pool.map(worker, jobs))
    if v8.registered(LOCK, args.locked) != selected:
        raise ValueError("v8 lock changed during run")
    designs = {name: cells for name, cells, _ in runs}
    pooled = summarize(designs, archived)
    paths_evaluated = len(designs) * sum(original.scenarios().values())
    report = dict(
        version=VERSION,
        scope="Offline complete-label incident stress. Reused streams and unequal costs. "
        "No average-loss safety, primary win, or live reliability claim.",
        history_commit=COMMIT,
        history_sha256=DIGEST,
        v7_lock_sha256=v7.REGISTRATION,
        v8_lock_sha256=args.locked,
        comparator=COMPARATOR,
        numpy=import_module("numpy").__version__,
        scipy=import_module("scipy").__version__,
        reference_archive_sha256=sha256(dump(archived)).hexdigest(),
        reference_subset_sha256=original.EXPECTED,
        source=original.VERSION,
        original_batch=original.BATCH,
        scoring_batch=BATCH,
        simulated_paths=paths_evaluated,
        spent_microusd=0,
        audits={name: audit for name, _, audit in runs},
        designs=designs,
        pooled=pooled,
    )
    write(args.out, report)
    print(f"Matched K10 for {paths_evaluated} paths across 256 design and scenario cells.")


if __name__ == "__main__":
    main()
