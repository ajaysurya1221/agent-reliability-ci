"""Budget calibration on historical uniform and swap trajectories near the margin.

The taskwise and whole-round laws enter fitting. Keep the fair mixture for
the paired development comparison. Both types of stress are cost checks only.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any

from bench import night_stress
from bench.night_eval_cells import cells
from bench.night_stake_calibrate import PROFILES, freeze
from bench.night_stake_paths import prepare
from bench.night_stake_soft import smooth
from bench.night_stake_train import Bank, Job, sample, stats, trace
from bench.sparse_arrays import Design
from bench.tuned.archive import dump, read, write


def expanded(n: int, m: int, domain: str) -> Bank:
    np = import_module("numpy")
    b = sample(n, m, 1800, 900, domain, guard=True)
    cases = b.cases.copy()
    raw = [b.raw]
    for r in night_stress.grid({"cells": cells(2, 2)}, 800):
        if (r["n"], r["m"]) != (n, m) or r["layout"] == "mixture50":
            continue
        d = Design(r["source"], n, m)
        seed = sha256(dump(["stake-joint", domain, *night_stress.stream_key(r)])).digest()
        rng = np.random.default_rng(int.from_bytes(seed, "big"))
        data = night_stress.panel(d.cell, n)
        a, new = night_stress.draw(r, data, rng, r["reps"])
        cases.append(Job("stress", d, r["layout"] + "/" + r["shape"], None, r["reps"]))
        raw.append(prepare(d, a, new))
    sizes = np.array([j.reps for j in cases])
    return Bank(
        (n, m),
        cases,
        sizes,
        np.repeat(np.arange(len(cases)), sizes),
        np.repeat(np.array([j.target or 2 for j in cases]), sizes),
        np.concatenate(raw, axis=2),
    )


def joint(design: tuple[int, int]) -> dict[str, Any]:
    n, m = design
    c = PROFILES[design]
    bank = expanded(n, m, "full-margin-training/1")
    model = trace(bank, c)
    cuts = smooth(model, limit=19.08, steps=48, focus=3.25)
    power, cost = stats(model, cuts)
    return dict(
        n=n,
        m=m,
        cut=cuts.tolist(),
        cells=len(bank.cases),
        training_peak=float(cost.max()),
        training_primary=float(power[[j.stage == "primary" for j in bank.cases]].mean()),
        stress_peak=float(
            max(x for x, j in zip(cost, bank.cases, strict=True) if j.stage == "stress")
        ),
    )


def finalize(control: Path, folder: Path) -> dict[str, Any]:
    doc = freeze(control)
    for n, m in PROFILES:
        result = read(folder / f"joint-{n}-{m}.json")
        entry = doc["profiles"][f"{n}:{m}"]
        entry["previous_cut"] = entry["cut"]
        entry["cut"] = result.pop("cut")
        entry["joint_fit"] = result
    return doc


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--control", type=Path)
    p.add_argument("--freeze", type=Path)
    p.add_argument("--jobs", type=int, default=2, choices=range(1, 5))
    args = p.parse_args()
    if args.freeze:
        if not args.control:
            p.error("the earlier control folder is required")
        doc = finalize(args.control, args.freeze)
        write(args.out, doc)
        print(sha256(dump(doc)).hexdigest())
        return
    args.out.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(args.jobs) as pool:
        for row in pool.map(joint, PROFILES):
            write(args.out / f"joint-{row['n']}-{row['m']}.json", row)
            print(row["n"], row["m"], row["training_peak"], row["training_primary"], flush=True)


if __name__ == "__main__":
    main()
