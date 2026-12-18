"""Paid-prefix scalar LP and RESERVE ablations on fresh dedicated development streams."""

from __future__ import annotations

import argparse
import json
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any

from arci.launch_ledger import check_windows
from bench.frontier import study
from bench.night_eval_stats import Row
from bench.sparse_arrays import Design
from bench.v4 import control, draw, scalar, wager

DOMAIN = "arci-v4-overlay-development/1"


def run(index: int, streams: int) -> Row:
    if min(index, streams) < 1 or streams > 100:
        raise ValueError("positive index and 1-100 streams required")
    np = import_module("numpy")
    digest = wager.precompute()
    grid, reps, banks = study.roster("mixed")
    variant = control.OPTIONS["gentle"]
    gate = 3
    tape = []
    samples = []
    key = study.seed(DOMAIN, index)
    h = sha256()
    for i, spec in enumerate(grid):
        d = Design("oof-" + spec["population"], spec["n"], spec["m"])
        seed = study.seed(key, "mixed", i, 0)
        sample = draw.sample(spec, d, np.random.default_rng(seed), streams * reps)
        h.update(np.packbits(sample[0]).tobytes())
        h.update(np.packbits(sample[1]).tobytes())
        samples.append((d, sample))
        tape.append(draw.generate((spec, seed, streams * reps, variant)))
    cols, order = next(study.chronologies("mixed", key, streams, reps, banks, len(grid)))
    records = np.stack(tape).transpose(1, 0, 2).reshape(streams, -1, draw.WIDTH)
    arms, _, _ = study.replay(records, order, gate)
    packed: dict[str, tuple[Any, Any]] = {k: arms[k] for k in ("K10", "pr95", "apex", "released")}
    peak: Row = {}
    modes: tuple[wager.Mode | None, ...] = (None, "reserve", "lp", "both")
    for mode in modes:
        name = mode or "base"
        charges = np.zeros_like(order)
        codes = np.zeros_like(order)
        max_excess = 0
        for j, permutation in enumerate(order):
            stream = scalar.Stream(variant, gate, mode)
            for col in permutation:
                r, i = divmod(int(col), len(grid))
                design, data = samples[i]
                path = draw.pairs(data[0], data[1], data[2], j * reps + r)
                out = stream.step(design, path)
                charges[j, col], codes[j, col] = out.launches, out.code
            paid = charges[j, permutation].tolist()
            if (np.cumsum(charges[j, permutation] - 20) > 0).any() or max(paid) > 41:
                raise ArithmeticError("overspent")
            max_excess = max(max_excess, check_windows(paid))
        if mode is None:
            for seen, computed in zip((charges, codes), arms["hybrid"], strict=True):
                if not np.array_equal(seen, computed):
                    raise ArithmeticError("divergent scalar or routing")
        packed[name] = (charges, codes)
        peak[name] = max_excess
        print(name, round(float(charges.mean()), 5), max_excess, flush=True)
    cells = [grid[int(c) % len(grid)] for c in cols]
    groups: Row = {}
    for name, (paid, code) in packed.items():
        summary: Row = {}
        for i, cell in enumerate(grid):
            hit = code[:, i :: len(grid)] == cell["target"] + 1
            delta = (
                hit.astype(np.int64) - (packed["base"][1][:, i :: len(grid)] == cell["target"] + 1)
            ).sum(axis=1)
            summary[cell["key"]] = dict(
                n=int(hit.size),
                correct=int(hit.sum()),
                launches=int(paid[:, i :: len(grid)].sum()),
                paired=[int(delta.sum()), int(delta @ delta)],
            )
        groups[name] = summary
    return dict(
        domain=DOMAIN,
        stage="development",
        qualified=False,
        live_authorized=False,
        inputs=h.hexdigest(),
        policy_sha256=digest,
        index=index,
        streams=streams,
        gate=gate,
        variant="gentle",
        campaigns=len(cells) * streams,
        window=peak,
        groups=groups,
    )


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--index", type=int, required=True)
    p.add_argument("--streams", type=int, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    if a.out.exists():
        p.error("choose a new output file")
    result = run(a.index, a.streams)
    with a.out.open("x", encoding="utf8", newline="\n") as f:
        print(json.dumps(result, sort_keys=True, indent=2), file=f)


if __name__ == "__main__":
    main()
