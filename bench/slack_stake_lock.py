"""Rebuild the hedge shortlist on training-only draws. No scored input."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from hashlib import sha256
from importlib import import_module
from pathlib import Path

from bench import slack_stake as s
from bench import slack_stake_train as train
from bench.night_eval_stats import Row
from bench.night_stake_train import stats
from bench.tuned.archive import dump, read, write

# Profile numbers came from tuning only. Store them directly, so rerunning
# the final fit doesn't require any of the earlier training directories.
SHORTLIST = {(100, 3): (2, 3), (200, 2): (3, 4), (200, 3): (2, 3), (100, 2): (3, 4)}
FAMILY = "capital-hedge-d1"


def learn(d: tuple[int, int], out: Path) -> None:
    n, m = d
    b = train.bank(n, m, FAMILY, 875)
    focus = (12.0, 0.85) if d != (200, 3) else (8.0, 0.7)
    cases = [
        j._replace(shape="swap50")
        if j.stage == "stress"
        else j._replace(shape="identical")
        if j.shape in ("identical", "uniform_2m", "swap50", "swap75", "swap90", "swap95")
        else j
        for j in b.cases
    ]
    for index in SHORTLIST[d]:
        config = train.refined(n, m)[index]
        t = train.trace(b, config)
        w = train.smooth(
            t._replace(bank=b._replace(cases=cases)),
            limit=19.15,
            focus=focus,
            steps=36,
            initial=None,
        )
        metrics = train.metrics(b, *stats(t, w))
        print("fit", n, m, index, metrics, flush=True)
        profile = dict(config=asdict(config), cut=w.tolist(), index=index)
        write(out / f"trained-{n}-{m}-{index}.json", profile)
        del t


def calibrate(d: tuple[int, int], out: Path) -> None:
    """Calibrate common intercepts. Summarize all settings including the boundaries."""
    np = import_module("numpy")
    n, m = d
    profiles = [read(out / f"trained-{n}-{m}-{i}.json") for i in SHORTLIST[d]]
    records: dict[tuple[int, int], list[tuple[float, float]]] = {}
    cases = []
    for part in range(3):
        b = train.bank(n, m, FAMILY + f"-calibrate-{part}", 1000, "mixture50")
        cases = b.cases
        for doc in profiles:
            t = train.trace(b, s.Config(**doc["config"]))
            w = np.array(doc["cut"], np.int32)
            dots = (w[:, None, :] @ t.inputs)[:, 0]
            tt = np.asarray(s.base.LOOKS)[:, None]
            for adj in range(-6, 4):
                stop = np.minimum(t.times, np.where(dots + 16 * adj < 0, tt, 20).min(0))
                win = np.bincount(b.origin, t.correct & (stop == t.times)) / b.sizes
                cost = 1 + 2 * np.bincount(b.origin, stop) / b.sizes
                key = (doc["index"], adj)
                last = records.get(key, [(0.0, 0.0)] * len(cases))
                records[key] = [
                    (float(x + u / 3), float(y + v / 3))
                    for (x, y), u, v in zip(last, win, cost, strict=True)
                ]
            del t
        del b
    results = []
    for (i, adj), rows in records.items():
        report = dict(
            index=i,
            offset=adj,
            peak=max(x[1] for x in rows),
            detail=[
                dict(source=j.d.cell, shape=j.shape, group=j.stage, accuracy=a, mean=c)
                for j, (a, c) in zip(cases, rows, strict=True)
            ],
        )
        results.append(report)
    write(out / f"validation-{n}-{m}.json", dict(results=results))


def run(job: tuple[tuple[int, int], Path, str]) -> None:
    d, path, mode = job
    if mode == "train":
        learn(d, path)
    else:
        calibrate(d, path)


def seal(folder: Path, selected: dict[str, tuple[int, int]]) -> Row:
    profiles = {}
    for n, m in SHORTLIST:
        key = f"{n}:{m}"
        i, offset = selected[key]
        if i not in SHORTLIST[n, m] or not -6 <= offset <= 3:
            raise ValueError("outside hedge shortlist")
        p = read(folder / f"trained-{n}-{m}-{i}.json")
        for row in p["cut"]:
            row[0] += offset
        p["offset"] = offset
        p["digest"] = s.from_profile(n, m, p).digest
        profiles[key] = p
    return dict(version=s.VERSION, training=FAMILY, profiles=profiles, eligible_for_ci=False)


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("train", "calibrate", "seal"))
    cli.add_argument("folder", type=Path)
    cli.add_argument("--jobs", type=int, choices=(1, 2, 3), default=1)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    if args.action == "seal":
        if not args.out:
            cli.error("expected a new destination")
        result = seal(args.folder, SELECTION)
        write(args.out, result)
        print(sha256(dump(result)).hexdigest())
        return
    if args.out:
        cli.error("--out applies only to seal")
    if args.action == "train":
        args.folder.mkdir(parents=True, exist_ok=False)
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        list(pool.map(run, [(d, args.folder, args.action) for d in SHORTLIST]))


# Development-only profile index and common intercept offset.
SELECTION = {"100:2": (4, 0), "100:3": (3, -2), "200:2": (4, 0), "200:3": (3, 0)}


if __name__ == "__main__":
    main()
