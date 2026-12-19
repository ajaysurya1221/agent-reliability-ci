"""Independent predictable betting comparator on the original 78002 development streams.

Run python -B -m bench.v4.independent --check bench/v4/independent-dev.json
in the pinned numerical validator with one BLAS thread per worker. Use --out
to write a new receipt. No proposal fitting, calibration or qualification.

Replay every position, including unscored outside cells, with an independent
empty-start ledger for this arm. Raw K10 is only scored on the original target
cells. It always costs 20, including in the 212 unscored outside cells.
Paired moments are the sum and sum of squares of stream-level differences in
correct counts (independent minus raw K10). The original receipts save aggregate
hits only, so no paired uncertainty against a v4 candidate can be recovered here.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any

from bench import low_k10, low_replay
from bench.frontier import competitor, study
from bench.night_eval_stats import Row
from bench.sparse_arrays import Design
from bench.v4 import draw, k10
from bench.v4.study import DOMAIN

INDEX = 78002
ROOT = Path(__file__).resolve().parents[2]
RECEIPTS = {
    "mixed": "982a306a920d4cdd5506412a974eed3d293a75cc5488655237155909cdd845b1",
    "single": "2c5f2999f64819dd160903bde6633887054ba306e508f61eabd4969ed65a80f2",
    "outside": "110d585d6cf257c139138a9dd9093c25c5afb0c07f80e8785557c08ab21e7212",
}
LOW = "e1886e03aa2a789f17af6098740571eb818f949e64f811aa25f75bc74da2debe"
ROSTERS = {
    "mixed": LOW,
    "single": LOW,
    "outside": "5b02d61c058cda5aab0a14e095fb69448be6aff1176064ab8c9fc17d8a03f211",
}
PINS = {
    "bench/frontier/competitor.py": (
        "9b3b99b4cb8b4fa7180bb189933dd501aea22ceb4caca02278c123c8137baf12"
    ),
    "bench/frontier/study.py": "0d83d9a99d07ef06c8723bc648cdb8b166db13f38cb8a6b3f15f5ae485049158",
    "bench/v4/study.py": "cfa928be77defc8e942b9a3d22206cb10b0628139f2871672a7837ee6e92a1e4",
    "bench/frontier/draw.py": "d20a80c622b79dc4d32e439ae5f6f6de43b1aa007a88b706b6be8274a09b9e80",
    "bench/low_replay.py": "0f2f0ca8059ac9cc4082df086b141f5ab39b912c21471e34b702dad3c36d3b26",
    "bench/apex_oof.py": "104817b21c1dfa8dbcc198dd273813bc5b147ac520f0c8b337d3846fc6fd835a",
    "src/arci/launch_ledger.py": "0e23887c4c69f443a90619cde5cb46cf02305a210b503c963328c1ccfe5be699",
    "bench/v4/k10.py": "02b655334f6aa356cfa42d7b3ea2c1724506731f03fb5359be9959bf0a446763",
}


def encode(value: object) -> bytes:
    return json.dumps(value, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()


def pinned(path: Path, expected: str) -> bytes:
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    if sha256(raw).hexdigest() != expected:
        raise ValueError(f"changed development input {path.name}")
    return raw


def source(section: str) -> Row:
    file = Path(__file__).with_name("dev") / f"{section}-{INDEX}.json"
    saved: Row = json.loads(pinned(file, RECEIPTS[section]))
    if (
        saved["section"] != section
        or saved["stage"] != "development"
        or saved["index"] != INDEX
        or saved["domain"] != DOMAIN
        or saved["qualified"] is not False
        or saved["live_authorized"] is not False
    ):
        raise ValueError("wrong development receipt")
    return saved


def target(c: Row) -> int:
    if c["family"] == "loss_curve" and c["population"] in ("B", "D") and c["quarters"] in (2, 3, 5):
        return int(c["target"]) + 1
    return -1


def batch(job: tuple[Row, int, int]) -> tuple[Any, bytes]:
    spec, seed, size = job
    np = import_module("numpy")
    d = Design("oof-" + spec["population"], spec["n"], spec["m"])
    old, new, masks = draw.sample(spec, d, np.random.default_rng(seed), size)
    digest = sha256(encode([spec["key"], seed, size, masks is not None]))
    for a in (old, new, *(masks or ())):
        a.setflags(write=False)
        digest.update(np.packbits(a).tobytes())
    # Both methods see the same [campaign, round, task] arrays without resorting.
    out = np.full((size, 13), 255, np.uint8)
    out[:, 1:] = competitor.pack(d.tasks, d.points, old, new, masks)
    if target(spec) >= 0:
        if masks is not None:
            raise ValueError("unexpected missing scored campaign")
        out[:, 0] = low_k10.raw_only(d, old, new) + 1
    cap = 9 + seed % 12
    rows = draw.pairs(old, new, masks, size - 1)
    if out[-1, cap - 8] != competitor.reference(d.tasks, d.points, cap, rows):
        raise ArithmeticError("independent scalar replay mismatch")
    return out, digest.digest()


def summarize(cells: list[Row], tape: Any, order: Any, expected: Row) -> Row:
    np = import_module("numpy")
    paid, code, cut = low_replay.project(tape[:, :, 1:], order)
    spend = np.take_along_axis(paid, order, axis=1).astype(np.int64)
    excess = (spend - 20).cumsum(1)
    window = excess - np.minimum(0, np.minimum.accumulate(excess, axis=1))
    if cut.any() or spend.max() > 41 or excess.max() > 0 or window.max() > 60:
        raise ArithmeticError("invalid independent ledger")
    raw = tape[:, :, 0]
    truth = np.array([target(c) for c in cells])
    valid = truth >= 0
    if (raw[:, valid] > 2).any() or (raw[:, ~valid] != 255).any():
        raise ArithmeticError("wrong raw K10 scope")
    masks = {"all": valid}
    for q in (2, 3, 5):
        masks[f"q{q}"] = valid & np.array([c.get("quarters") == q for c in cells])
    for pop in ("B", "D"):
        for n in (100, 200):
            for q in (3, 5):
                masks[f"{pop}{n}m2q{q}"] = masks[f"q{q}"] & np.array(
                    [(c["population"], c["n"], c["m"]) == (pop, n, 2) for c in cells]
                )
    groups: Row = {}
    baseline: Row = {}
    for key, mask in masks.items():
        if not mask.any():
            continue
        hits = (code[:, mask] == truth[mask]).sum(1, dtype=np.int64)
        k10_hits = (raw[:, mask] == truth[mask]).sum(1, dtype=np.int64)
        delta = hits - k10_hits
        count = int(mask.sum() * len(order))
        baseline[key] = [int(k10_hits.sum()), 20 * count]
        groups[key] = dict(
            n=count,
            correct=int(hits.sum()),
            launches=int(paid[:, mask].sum()),
            wrong=int((code[:, mask] == 2 - truth[mask]).sum()),
            errors=int((code[:, mask] == 3).sum()),
            paired_K10=[int(delta.sum()), int(delta @ delta)],
        )
    audit = dict(all_launches=20 * int(paid.size), groups=baseline)
    if audit != expected:
        raise ArithmeticError("raw K10 replay differs from the pinned development panel")
    return dict(
        K10=audit,
        n=int(paid.size),
        launches=int(paid.sum()),
        maximum=int(paid.max()),
        prefix=int(excess.max()),
        window=int(window.max()),
        errors=int((code == 3).sum()),
        order_sha256=sha256(order.astype("<u4").tobytes()).hexdigest(),
        groups=groups,
    )


def replay(pool: ProcessPoolExecutor, section: str) -> Row:
    np = import_module("numpy")
    saved = source(section)
    streams = saved["streams"]
    grid, reps, banks = study.roster(section)
    if sha256(encode(grid)).hexdigest() != ROSTERS[section] or banks != saved["banks"]:
        raise ValueError("unexpected roster or bank count")
    key = study.seed(DOMAIN, INDEX)
    width = streams * reps
    jobs = [
        (cell, study.seed(key, section, i, j), min(2000, width - j))
        for i, cell in enumerate(grid)
        for j in range(0, width, 2000)
    ]
    tape = np.empty((len(grid), width, 13), np.uint8)
    draws, outputs = sha256(), sha256()
    for batch_id, (data, digest) in enumerate(pool.map(batch, jobs)):
        i, part = divmod(batch_id, (width + 1999) // 2000)
        start = part * 2000
        tape[i, start : start + len(data)] = data
        draws.update(digest)
        outputs.update(data.tobytes())
    records = tape.transpose(1, 0, 2).reshape(streams, -1, 13)
    panels = []
    chronologies = study.chronologies(section, key, streams, reps, banks, len(grid))
    for (cols, order), receipt in zip(chronologies, saved["panels"], strict=True):
        cells = [grid[int(col) % len(grid)] for col in cols]
        panels.append(summarize(cells, records[:, cols, :], order, receipt["baselines"]["K10"]))
    return dict(
        streams=streams,
        banks=banks,
        panels=panels,
        input_sha256=RECEIPTS[section],
        roster_sha256=ROSTERS[section],
        draws_sha256=draws.hexdigest(),
        tape_sha256=outputs.hexdigest(),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, choices=(1, 2), default=2)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--out", type=Path)
    group.add_argument("--check", type=Path)
    args = parser.parse_args()
    if args.out is not None and args.out.exists():
        parser.error("choose a new output path")
    for name, digest in PINS.items():
        pinned(ROOT / name, digest)
    k10.check_sources()
    sections: Row = {}
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for section in RECEIPTS:
            result = replay(pool, section)
            sections[section] = result
            print(section, result["tape_sha256"], flush=True)
    data = (
        encode(
            dict(
                domain=DOMAIN,
                index=INDEX,
                stage="development",
                qualified=False,
                live_authorized=False,
                method="bench.frontier.competitor.pack",
                versions=k10.VERSIONS,
                sources=PINS,
                sections=sections,
            )
        )
        + b"\n"
    )
    if args.check is not None:
        if args.check.read_bytes().replace(b"\r\n", b"\n") != data:
            raise ValueError("independent replay mismatch")
    elif args.out is not None:
        with args.out.open("xb") as f:
            f.write(data)
    else:
        raise ValueError("choose --out or --check")


if __name__ == "__main__":
    main()
