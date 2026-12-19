"""Unregistered paired development comparisons. Cannot qualify or enable a candidate."""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any

from bench.frontier import study
from bench.night_eval_stats import Row
from bench.sparse_arrays import Design
from bench.v4 import draw
from bench.v4.control import OPTIONS, affected

DOMAIN = "arci-v4-development/1"
GATES = (3, 4, 5)


def _job(args: tuple[Row, int, int]) -> Any:
    """Share task identities, draws and comparator tapes across all variants."""
    spec, seed, count = args
    np = import_module("numpy")
    if not 1 <= count <= 2000:
        raise ValueError("invalid batch")
    ref = draw.generate((spec, seed, count, OPTIONS["reference"]))
    d = Design(
        "oof-" + spec["population"] if "family" in spec else spec["source"], spec["n"], spec["m"]
    )
    old, new, masks = draw.sample(spec, d, np.random.default_rng(seed), count)
    old.setflags(write=False)
    new.setflags(write=False)
    fallback = ref[:, :2].copy()
    fallback[(ref[:, 69] & 2) != 0, 1] = 3
    out = [ref]
    for v in list(OPTIONS.values())[1:]:
        x = ref.copy()
        if affected(d.tasks, d.points, v):
            x[:, 21:33], x[:, 33:45], bit = draw.build(d, old, new, fallback, v, seed % 12, masks)
            if (bit != (ref[:, 69] & 1)).any():
                raise ArithmeticError("divergent histories")
        out.append(x)
    return np.stack(out)


def _targets(section: str, cells: list[Row]) -> Any:
    np = import_module("numpy")
    return np.array(
        [
            c["target"] + 1
            if c.get("target") is not None
            and (
                section != "outside"
                or (
                    c["family"] == "loss_curve"
                    and c["population"] in ("D", "B")
                    and c["quarters"] in (2, 3, 5)
                )
            )
            else -1
            for c in cells
        ]
    )


def summarize(section: str, cells: list[Row], tapes: Any, order: Any) -> Row:
    np = import_module("numpy")
    masks: dict[str, Any] = {}
    targets = _targets(section, cells)
    valid = targets >= 0
    masks["all"] = valid
    for q in (2, 3, 5):
        masks[f"q{q}"] = valid & np.array([x.get("quarters") == q for x in cells])
    for pop in ("B", "D"):
        for n in (100, 200):
            for q in (3, 5):
                masks[f"{pop}{n}m2q{q}"] = valid & np.array(
                    [
                        (x.get("population"), x["n"], x["m"], x.get("quarters")) == (pop, n, 2, q)
                        for x in cells
                    ]
                )
    out: Row = {}
    for i, name in enumerate(OPTIONS):
        for gate in GATES:
            arms, _, _ = study.replay(tapes[i], order, gate)
            if name == "reference" and gate == 5:
                out["baselines"] = {
                    k: dict(
                        all_launches=int(cost.sum()),
                        groups={
                            g: [int((code[:, m] == targets[m]).sum()), int(cost[:, m].sum())]
                            for g, m in masks.items()
                            if m.any()
                        },
                    )
                    for k, (cost, code) in arms.items()
                    if k in ("K10", "apex", "pr95", "released")
                }
            cost, code = arms["hybrid"]
            spend = np.take_along_axis(cost, order, axis=1).astype(np.int64)
            excess = (spend - 20).cumsum(1)
            window = excess - np.minimum(0, np.minimum.accumulate(excess, axis=1))
            groups: Row = {}
            for group, m in masks.items():
                if not m.any():
                    continue
                hit = (code[:, m] == targets[m]).sum(1, dtype=np.int64)
                entry: Row = dict(
                    n=int(m.sum() * len(order)),
                    correct=int(hit.sum()),
                    launches=int(cost[:, m].sum()),
                    wrong=int((code[:, m] == 2 - targets[m]).sum()),
                    errors=int((code[:, m] == 3).sum()),
                    paired={},
                )
                for key in ("K10", "apex", "pr95", "released"):
                    delta = hit - (arms[key][1][:, m] == targets[m]).sum(1, dtype=np.int64)
                    entry["paired"][key] = [int(delta.sum()), int(delta @ delta)]
                groups[group] = entry
            out[f"{name}-{gate}"] = dict(
                n=int(cost.size),
                launches=int(cost.sum()),
                maximum=int(cost.max()),
                prefix=int(excess.max()),
                window=int(window.max()),
                groups=groups,
            )
    return out


def experiment(pool: ProcessPoolExecutor, section: str, count: int, index: int) -> Row:
    np = import_module("numpy")
    grid, reps, banks = study.roster(section)
    key = study.seed(DOMAIN, index)
    width = count * reps
    queue = [
        (spec, study.seed(key, section, i, j), min(width - j, 2000))
        for i, spec in enumerate(grid)
        for j in range(0, width, 2000)
    ]
    tape = np.empty((len(OPTIONS), len(grid), width, draw.WIDTH), np.uint8)
    h = sha256()
    for j, data in enumerate(pool.map(_job, queue)):
        i, r = divmod(j, (width + 1999) // 2000)
        tape[:, i, r * 2000 : r * 2000 + data.shape[1], :] = data
        h.update(data.tobytes())
    records = tape.transpose(0, 2, 1, 3).reshape(len(OPTIONS), count, -1, draw.WIDTH)
    panels = []
    for cols, order in study.chronologies(section, key, count, reps, banks, len(grid)):
        actual = [grid[int(c) % len(grid)] for c in cols]
        panels.append(summarize(section, actual, records[:, :, cols, :], order))
    return dict(section=section, streams=count, banks=banks, sha256=h.hexdigest(), panels=panels)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--section",
        choices=[
            "mixed",
            "single",
            "outside",
            "homogeneous",
            "transition",
            "transfer",
            "historical",
            "stress",
            "other",
        ],
        required=True,
    )
    ap.add_argument("--streams", type=int, required=True)
    ap.add_argument("--index", type=int, required=True)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--output", type=Path, required=True)
    a = ap.parse_args()
    if min(a.streams, a.index, a.workers) < 1 or a.output.exists():
        ap.error("positive counts and new output required")
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        study_result = experiment(pool, a.section, a.streams, a.index)
    data = dict(
        domain=DOMAIN,
        index=a.index,
        stage="development",
        qualified=False,
        live_authorized=False,
        controls={k: v._asdict() for k, v in OPTIONS.items()},
        **study_result,
    )
    with a.output.open("x", encoding="utf8", newline="\n") as stream:
        print(json.dumps(data, sort_keys=True, separators=(",", ":")), file=stream)
    print(a.section, study_result["sha256"], flush=True)


if __name__ == "__main__":
    main()
