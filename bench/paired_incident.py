"""Offline reproduction of the research archive's complete-label slot simulations.

Run in the *validator* environment with the pinned Gate 2 git objects available.
The reference digest covers all paired counts and launch sums in the stated subset
of randomized_design/results_full.json and veto_results.json. The zip is neither
imported nor needed to rerun the study.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any

from bench.centered_paths import paths, tables
from bench.centered_worlds import HORIZON
from bench.sparse_arrays import DESIGNS, Design
from bench.tuned.competitor import COMPARATOR, Gate
from bench.tuned.fast_validator import evaluate, reference
from bench.tuned_history import COMMIT, DIGEST, History, history, load

VERSION = "arci-randomized-slot-1"
EXPECTED = "9c4fe0d44169256368973e76a73728b65735ef7b0c77c3848318a4f5c208559c"
BATCH = 250
POWER, BOUNDARY = 4_000, 10_000
SCENARIOS = (
    "clean",
    "A1_cur_candblock",
    "A2_cur_randblock",
    "B1_rnd_window",
    "B2_rnd_slotindep",
    "B3_rnd_slot2_coin",
    "B4_rnd_window_outage",
    "C2_cand_fault_full",
    "C3_cand_fault_20pct",
    "H_cur_roundswap",
    "H_rnd_taskcoin",
)
ATTENUATION = {"B1": 0.6, "B2": 0.8, "B3": 0.8}
Counts = dict[str, int]
Cells = dict[str, dict[str, Counts]]


def scenarios() -> dict[str, int]:
    rows: dict[str, int] = {}
    for scenario in SCENARIOS:
        if scenario.startswith("C"):
            rows[f"{scenario}|fault_avg_m"] = BOUNDARY
            continue
        for label in ("unchanged", "loss_2m", "boundary"):
            rows[f"{scenario}|{label}"] = BOUNDARY if label == "boundary" else POWER
        if scenario[:2] in ATTENUATION:
            rows[f"{scenario}|env_boundary"] = BOUNDARY
    return rows


def seed(d: Design) -> int:
    stream = f"{VERSION}|{d.cell}|{d.tasks}|{d.points}"
    return int.from_bytes(sha256(stream.encode("ascii")).digest(), "big")


def draws(rng: Any, n: int, size: int = BATCH) -> dict[str, Any]:
    np = import_module("numpy")
    # Names, order, dtype and batch size all affect path identity.
    return {
        k: rng.random((size, HORIZON, 1 if k in ("Z", "O") else n), dtype=np.float32)
        for k in ("Ub", "Uc", "V", "Wb", "Wc", "Hb", "Hc", "S", "Z", "O")
    }


def labels(key: str, u: dict[str, Any], table: Any, p: Any, m: float) -> tuple[Any, Any]:
    np = import_module("numpy")
    scenario, condition = key.split("|")
    code = scenario.split("_", 1)[0]
    mean = float(p.mean())
    hit = u["Z"] < 0.2
    if code == "H":
        idx = (u["Z"][..., 0] * (len(table) // 2)).astype(np.int64) * 2
        if scenario == "H_cur_roundswap":
            swap = (u["O"][..., 0] < 0.5).astype(np.int64)
            old, new = table[idx + swap], table[idx + 1 - swap]
        else:
            coin = (u["S"] < 0.5).astype(np.int64)
            tasks = np.arange(len(p))
            old, new = table[idx[..., None] + 1 - coin, tasks], table[idx[..., None] + coin, tasks]
    else:
        old, new = u["Ub"] < p, u["Uc"] < p
    if condition == "env_boundary":
        # Increase incident-round thinning to undo the expected common attenuation.
        thinning = np.where(hit, m / (ATTENUATION[code] * mean), m / mean)
    else:
        thinning = {
            "unchanged": 0.0,
            "boundary": m / mean,
            "loss_2m": 2 * m / mean,
            "fault_avg_m": 0.0,
        }[condition]
    new = new & (u["V"] >= thinning)
    if code in ("H", "clean"):
        return old, new

    flip = 0.4
    if code in ("A1", "C2", "C3"):
        before, after = np.zeros_like(hit), hit
        if code == "C2":
            after, flip = u["Z"] < m / mean, 1.0
        if code == "C3":
            flip = 5 * m / mean
    elif code in ("A2", "B3"):
        # A single coin for an entire arm block vs independent coins per task.
        exposed = u["O" if code == "A2" else "S"] < 0.5
        before, after = hit & ~exposed, hit & exposed
    elif code == "B2":
        before, after = hit & (u["Hb"] < 0.5), hit & (u["Hc"] < 0.5)
    elif code in ("B1", "B4"):
        before = after = hit
        if code == "B4":
            flip = 1.0
    else:
        raise ValueError("unknown incident")
    return old & ~(before & (u["Wb"] < flip)), new & ~(after & (u["Wc"] < flip))


def veto(old: Any, verdict: Any, launches: Any, panel_successes: int) -> Any:
    """A collapse in a completed round may only suppress PASS, never extend the path."""
    np = import_module("numpy")
    # The reference is fixed from 64 archived runs, before any fresh outcomes.
    collapse = old.sum(2) * 64 < panel_successes - 16 * old.shape[2]
    observed = np.arange(1, old.shape[1] + 1) * 2 + 1 <= launches[:, None]
    return np.where((verdict == 1) & (collapse & observed).any(1), 0, verdict)


def _add(cell: dict[str, Counts], name: str, verdict: Any, cost: int) -> None:
    row = cell.setdefault(name, {"n": 0, "PASS": 0, "BLOCK": 0, "launch_sum": 0})
    row["n"] += len(verdict)
    row["PASS"] += int((verdict == 1).sum())
    row["BLOCK"] += int((verdict == -1).sum())
    row["launch_sum"] += cost


def run_design(item: tuple[Design, History]) -> tuple[str, Cells, Counts]:
    np = import_module("numpy")
    d, panel = item
    gate = Gate()
    rng = np.random.Generator(np.random.PCG64(seed(d)))
    bits = "".join(a + b for a, b in panel.rounds).encode("ascii")
    table = np.frombuffer(bits, dtype=np.uint8).reshape(64, d.tasks) == ord("1")
    p = table.mean(0)
    panel_successes = int(table.sum())
    lock = json.loads(Path(__file__).with_name("sparse_lock.json").read_bytes())
    if tables(d.tasks, d.points, "sparse").digest != lock[f"{d.tasks}:{d.points}"]:
        raise ValueError("Sparse lock mismatch")
    rows = scenarios()
    cells: Cells = {key: {} for key in rows}
    audits = {"sparse": 0, "agentstats": 0}
    for start in range(0, BOUNDARY, BATCH):
        u = draws(rng, d.tasks)
        for key, repetitions in rows.items():
            if start >= repetitions:
                continue
            cell = cells[key]
            old, new = labels(key, u, table, p, float(d.margin))
            sample = int(start == 0)
            actual, checks = paths(d, "sparse", old, new, checks=sample)
            audits["sparse"] += checks
            cost = int(actual.launches.sum())
            _add(cell, "sparse", actual.verdict, cost)
            guarded = veto(old, actual.verdict, actual.launches, panel_successes)
            _add(cell, "veto", guarded, cost)
            before, after = old[:, :10], new[:, :10]
            other = evaluate(before, after, d.margin)
            if sample:
                expected = reference(gate, before[0], after[0], d.margin)
                if other[0] != expected:
                    raise ValueError(f"agentstats disagreement {d.name} {key}")
                audits["agentstats"] += 1
            _add(cell, "agentstats", other, 20 * len(other))
    return d.name, cells, audits


def research_digest(designs: dict[str, Cells]) -> str:
    """The source includes collapse-veto results only for clean, B1 and B4."""
    subset: dict[str, Cells] = {}
    for name, cells in designs.items():
        subset[name] = {}
        for key, methods in cells.items():
            uses_veto = key.startswith(("clean|", "B1_", "B4_")) and not key.endswith(
                "|env_boundary"
            )
            subset[name][key] = {k: v for k, v in methods.items() if k != "veto" or uses_veto}
    return sha256(
        json.dumps(subset, sort_keys=True, separators=(",", ":")).encode("ascii")
    ).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=2, choices=range(1, 9))
    args = parser.parse_args()
    if args.out.exists():
        parser.error("output already exists")
    blobs = load()
    panels = {name: history(blobs, name) for name in ("oa-tool", "an-tool")}
    jobs = [(d, panels[d.cell].subset(d.tasks)) for d in DESIGNS]
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        runs = list(pool.map(run_design, jobs))
    designs = {name: cells for name, cells, _ in runs}
    digest = research_digest(designs)
    if digest != EXPECTED:
        raise ValueError(f"incident reproduction failed, got {digest}")
    report = {
        "scope": "offline simulation, conditional on archived Gate 2 panels, no live traffic",
        "version": VERSION,
        "numpy": import_module("numpy").__version__,
        "comparator": COMPARATOR,
        "history_commit": COMMIT,
        "history_sha256": DIGEST,
        "batch": BATCH,
        "reference_subset_sha256": digest,
        "audits": {name: checks for name, _, checks in runs},
        "designs": designs,
    }
    with args.out.open("x", encoding="ascii", newline="\n") as stream:
        json.dump(report, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(
        f"matched {len(designs) * sum(scenarios().values())} complete-label simulations, {digest}"
    )


if __name__ == "__main__":
    main()
