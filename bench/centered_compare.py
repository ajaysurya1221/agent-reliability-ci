"""Locked, paired confirmation and separate diagnostics for the centered policy."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
from importlib import import_module
from itertools import product
from math import log, sqrt
from pathlib import Path
from statistics import NormalDist
from typing import Any

from bench.centered_dev import DEV, PROTOCOL, SETS, panels, select
from bench.centered_paths import paths, tables
from bench.centered_worlds import (
    POWER,
    STRESS,
    VERSION,
    Result,
    agentstats,
    draw,
    independent,
    panel_array,
    seed,
    tango,
)
from bench.sparse_arrays import Design
from bench.tuned.archive import digest, dump, read, write
from bench.tuned.competitor import Gate
from bench.tuned.worlds import Round
from bench.tuned_history import COMMIT, DIGEST, History

BATCH = 2000
REPS = {
    "confirm": PROTOCOL["confirm_reps"],
    "boundary": PROTOCOL["boundary_reps"],
    "stress": 2000,
    "transfer": 4000,
}
CLINC_SHA256 = "ee7c08a0c76bcf6a242fabab9eea05e39613fb5137fcec47a25eeff264486635"
# Canonical fingerprint of the pre-confirmation lock, independent of newline conventions.
REGISTRATION = "78195e730ced87cce7e6637a376ed98460c40fafa952dd63087c54f92a62124e"


def transfer() -> dict[str, History]:
    path = Path(__file__).with_name("sparse_clinc_panel.json")
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    if (
        sha256(raw).hexdigest() != CLINC_SHA256
        and sha256(raw.replace(b"\n", b"\r\n")).hexdigest() != CLINC_SHA256
    ):
        raise ValueError("unexpected CLINC panel")
    c = read(path)
    sources = {"clinc": History(c["task_ids"], [Round(a, b) for a, b in c["rounds"]])}
    for key, panel in panels().items():
        for start, end in ((200, 400), (400, 500)):
            sources[f"{key}-from{start + 1}"] = History(
                panel.tasks[start:end], [Round(a[start:end], b[start:end]) for a, b in panel.rounds]
            )
    return sources


def validate(lock: dict[str, Any]) -> None:
    if (
        sha256(dump(lock)).hexdigest() != REGISTRATION
        or lock.get("version") != VERSION
        or lock["commit"] != COMMIT
        or lock["inventory"] != DIGEST
        or lock["protocol"] != PROTOCOL
        or lock["reps"] != DEV
        or select(lock["development"]) != lock["policies"]
    ):
        raise ValueError("unrecognized development lock")


def stop(r: Result, rounds: int) -> Result:
    np = import_module("numpy")
    limit = 1 + 2 * rounds
    return Result(np.where(r.launches <= limit, r.verdict, 0), np.minimum(r.launches, limit))


def summarize(answers: dict[str, Result], target: int | None) -> dict[str, Any]:
    np = import_module("numpy")
    out = {}
    for key, r in answers.items():
        la = r.launches
        row: dict[str, Any] = dict(
            PASS=int((r.verdict == 1).sum()),
            BLOCK=int((r.verdict == -1).sum()),
            INC=int((r.verdict == 0).sum()),
            mean_launches=float(la.mean()),
            p95=int(np.percentile(la, 95, method="inverted_cdf")),
            maximum=int(la.max()),
            above20=int((la > 20).sum()),
        )
        if target is not None:
            here = r.verdict == target
            main = answers["selected"].verdict == target
            row.update(
                correct=int(here.sum()),
                only_selected=int((~here & main).sum()),
                only_other=int((here & ~main).sum()),
            )
        out[key] = row
    return out


def compare(
    job: tuple[Design, str], *, sources: dict[str, History], policies: dict[str, Any], stage: str
) -> dict[str, Any]:
    np = import_module("numpy")
    d, shape = job
    pol = policies[f"{d.tasks}:{d.points}"]
    var = pol["variant"]
    if tables(d.tasks, d.points, var).digest != pol["policy_sha256"]:
        raise ValueError("registered table hash mismatch")
    reps = REPS[stage]
    rng = np.random.Generator(np.random.PCG64(seed(d, shape, stage)))
    gate = Gate()
    panel = None if stage == "boundary" else panel_array(sources[d.cell].subset(d.tasks))
    checks = {"selected": 0, "sparse": 0, "K10": 0, "K7": 0}
    streams: dict[str, list[Result]] = {}
    h = sha256()
    for start in range(0, reps, BATCH):
        n = min(reps - start, BATCH)
        if panel is None:
            a, b = independent(d, int(shape), rng, n)
        else:
            a, b = draw(d, shape, panel, rng, n)
        h.update(a | (b.astype(np.uint8) << 1))
        audit = min(n, 2)
        r, num = paths(d, var, a, b, checks=audit)
        checks["selected"] += num
        batch = {"selected": stop(r, pol["stop_after"])}
        if panel is not None:
            batch["sparse"], num = paths(d, "sparse", a, b, checks=audit)
            checks["sparse"] += num
            batch["Tango"] = tango(d, (a & ~b).sum(2), (b & ~a).sum(2))
            for k in (7, 10):
                key = f"K{k}"
                batch[key] = agentstats(
                    d, a, b, gate, k, checks=audit, full=(start == 0 and stage == "confirm")
                )
                checks[key] += audit
        for key, part in batch.items():
            streams.setdefault(key, []).append(part)
    answers = {
        key: Result(
            np.concatenate([v.verdict for v in parts]), np.concatenate([v.launches for v in parts])
        )
        for key, parts in streams.items()
    }
    rows = summarize(answers, POWER.get(shape))
    if stage == "boundary":
        z = NormalDist().inv_cdf(1 - 0.05 / 16)
        for side in ("PASS", "BLOCK"):
            p = rows["selected"][side] / reps
            rows["selected"][side + "_upper"] = (
                p + z * z / (2 * reps) + z * sqrt((p * (1 - p) + z * z / (4 * reps)) / reps)
            ) / (1 + z * z / reps)
    print(d.name, shape, rows["selected"]["mean_launches"], flush=True)
    return dict(
        design=d.name,
        shape=shape,
        reps=reps,
        draw_sha256=h.hexdigest(),
        checks=checks,
        results=rows,
    )


def primary(cells: list[dict[str, Any]]) -> dict[str, Any]:
    alpha = PROTOCOL["alpha_family"]
    gains = {}
    expected = {
        (Design(c, n, m).name, s) for c, (n, m), s in product(("oa-tool", "an-tool"), SETS, POWER)
    }
    if (
        len(cells) != len(expected)
        or {(c["design"], c["shape"]) for c in cells} != expected
        or any(c["reps"] != REPS["confirm"] for c in cells)
    ):
        raise ValueError("incomplete confirmation")
    for shape in POWER:
        rows = [c for c in cells if c["shape"] == shape]
        n = sum(c["reps"] for c in rows)
        data = {}
        for key in rows[0]["results"]:
            ws = [r["results"][key] for r in rows]
            wins = sum(w["only_selected"] for w in ws)
            losses = sum(w["only_other"] for w in ws)
            data[key] = dict(
                rate=sum(w["correct"] for w in ws) / n,
                mean_launches=sum(w["mean_launches"] for w in ws) / len(ws),
                only_selected=wins,
                only_other=losses,
                gain=(wins - losses) / n,
            )
        lower = data["K10"]["gain"] - sqrt(2 * log(len(POWER) / alpha) / n)
        gains[shape] = dict(reps=n, methods=data, vs_K10_lower=lower)
    max_cost = max(c["results"]["selected"]["mean_launches"] for c in cells)
    max_launch = max(c["results"]["selected"]["maximum"] for c in cells)
    tests = dict(
        four_positive=all(g["vs_K10_lower"] > 0 for g in gains.values()),
        sparse_swap=gains["swap_zero"]["methods"]["sparse"]["gain"] >= 0.15,
        sparse_other=all(
            gains[s]["methods"]["sparse"]["gain"] >= -0.015 for s in ("identical", "uniform_2m")
        ),
        budget=max_cost <= PROTOCOL["mean_limit"] and max_launch <= PROTOCOL["maximum"],
    )
    return dict(
        shapes=gains,
        tests=tests,
        max_cell_mean=max_cost,
        maximum=max_launch,
        accepted=all(tests.values()),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=tuple(REPS), required=True)
    parser.add_argument("--lock", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    if args.out.exists() or args.jobs < 1:
        parser.error("expected new output and positive jobs")
    before = digest(args.lock)
    lock = read(args.lock)
    validate(lock)
    sources: dict[str, History] = {}
    if args.stage == "boundary":
        jobs = [
            (Design("independent", n, m), str(v))
            for (n, m), v in product(SETS, PROTOCOL["independent_noise"])
        ]
    elif args.stage == "transfer":
        sources = transfer()
        jobs = [
            (Design(c, n, m), s)
            for (n, m), c, s in product(SETS, sources, POWER)
            if n <= len(sources[c].tasks)
        ]
    else:
        sources = panels()
        shapes = tuple(POWER) if args.stage == "confirm" else STRESS
        jobs = [(Design(c, n, m), s) for (n, m), c, s in product(SETS, sources, shapes)]
    worker = partial(compare, sources=sources, policies=lock["policies"], stage=args.stage)
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        cells = list(pool.map(worker, jobs))
    result: dict[str, Any] = dict(
        version=VERSION,
        lock_sha256=before,
        stage=args.stage,
        batch=BATCH,
        packages={p: import_module(p).__version__ for p in ("agentstats", "numpy", "scipy")},
        cells=cells,
    )
    if args.stage == "confirm":
        result["primary"] = primary(cells)
        print(result["primary"]["tests"])
    if args.stage == "transfer":
        result["CLINC_sha256"] = CLINC_SHA256
    if digest(args.lock) != before:
        raise ValueError("lock changed during study")
    write(args.out, result)


if __name__ == "__main__":
    main()
