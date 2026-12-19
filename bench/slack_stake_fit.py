"""Train integer continuation thresholds conditional on earlier screening."""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from importlib import import_module
from pathlib import Path
from typing import Any

from bench import slack_stake_train as train
from bench.night_stake_train import stats
from bench.slack_stake import Config
from bench.tuned.archive import write


def measure(t: train.Trace, w: Any) -> dict[str, Any]:
    np = import_module("numpy")
    power, cost = stats(t, w)
    s: dict[str, Any] = train.metrics(t.bank, power, cost)
    s["detail"] = [
        dict(
            group=j.stage,
            source=j.d.cell,
            shape=j.shape,
            mean=float(cost[i]),
            accuracy=float(power[i]),
        )
        for i, j in enumerate(t.bank.cases)
    ]
    print(
        t.bank.design,
        " ".join(f"{k}={v:.4f}" for k, v in s.items() if k != "detail"),
        "max",
        s["detail"][int(np.argmax(cost))],
        flush=True,
    )
    return s


def fit(args: tuple[int, int, Path, Path, str, int, int, float, float, int, int]) -> None:
    n, m, folder, out, domain, counts, valid, limit, focus, steps, number = args
    configs: list[dict[str, Any]] = json.loads((folder / f"screen-{n}-{m}.json").read_bytes())
    choices = sorted(
        configs, key=lambda x: x["scores"]["stress"] + 0.12 * x["scores"]["hist"], reverse=True
    )
    b = train.bank(n, m, domain, counts)
    val = train.bank(n, m, domain + "-hold", valid, "mixture50")
    for v in choices[:number]:
        c = Config(**v["config"])
        print("Fitting", n, m, v["i"], flush=True)
        tr = train.trace(b, c)
        w = train.choose(tr, limit, focus, steps)
        a = measure(tr, w)
        del tr
        r = measure(train.trace(val, c), w)
        write(
            out / f"fit-{n}-{m}-{v['i']}.json",
            dict(
                config=asdict(c),
                cut=w.tolist(),
                train=a,
                validation=r,
                domain=domain,
                counts=counts,
                valid=valid,
                limit=limit,
                focus=focus,
                steps=steps,
            ),
        )


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--screen", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--domain", required=True)
    cli.add_argument("--count", type=int, default=300)
    cli.add_argument("--valid", type=int, default=450)
    cli.add_argument("--jobs", type=int, default=2)
    cli.add_argument("--number", type=int, default=2)
    cli.add_argument("--steps", type=int, default=18)
    cli.add_argument("--limit", type=float, default=18.8)
    cli.add_argument("--focus", type=float, default=3.0)
    args = cli.parse_args()
    args.out.mkdir(exist_ok=False, parents=True)
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        list(
            pool.map(
                fit,
                [
                    (
                        n,
                        m,
                        args.screen,
                        args.out,
                        args.domain,
                        args.count,
                        args.valid,
                        args.limit,
                        args.focus,
                        args.steps,
                        args.number,
                    )
                    for n, m in train.study.DESIGNS
                ],
            )
        )


if __name__ == "__main__":
    main()
