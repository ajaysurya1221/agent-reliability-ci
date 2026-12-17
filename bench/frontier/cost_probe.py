"""Fresh development follow-up for the 10 high sample means and the earlier stress miss.

Upper-bound expected charges under the randomized legacy chronology without
assuming that the opening ledger balance is independent of routing. See README.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
from math import comb, fsum, log, sqrt
from pathlib import Path

from bench import apex_stop, low_study
from bench.frontier import draw, study
from bench.ledger_policy import selected
from bench.night_eval_stats import Row
from bench.sparse_arrays import Design

FOCUS = {
    "stress": (45, 136, 154, 231, 317, 333, 364, 405),
    "historical": (86,),
    "other": (244, 357),
}
PREFIXES = 800
DRAWS = 24000
TAIL = 0.05 / (2 * len(FOCUS) + sum(map(len, FOCUS.values())))


def _job(job: tuple[str, int, Row, int]) -> tuple[int, int, int, int, int]:
    section, i, spec, part = job
    np = import_module("numpy")
    d = Design(spec["source"], spec["n"], spec["m"])
    n = d.tasks
    rng = np.random.default_rng(study.seed(453, section, "cost-probe", i, part))
    count = PREFIXES if part < 0 else 2000
    a, b, _ = draw.sample(spec, d, rng, count)
    x, y = a[:, :2], b[:, :2]
    flips = (x[:, 0] != x[:, 1]).sum(1)
    changed = (x != y).sum((1, 2))
    repeated = ((x[:, 0] != y[:, 0]) & (x[:, 1] != y[:, 1]) & (x[:, 0] == x[:, 1])).sum(1)
    quiet = (100 * flips <= 4 * n) & (100 * changed <= 16 * n) & (100 * repeated <= n)
    if part < 0:
        # Including censored pairs only enlarges these probabilities.
        return int(quiet.sum()), int((quiet & (flips == 0)).sum()), 0, 0, 0
    a.setflags(write=False)
    b.setflags(write=False)
    outcome, _ = apex_stop.score(d, a, b, selected(d), checks=1)
    cost = outcome.launches.astype(np.int64)
    if ((cost < 3) | (cost > 41) | (cost % 2 == 0)).any():
        raise ArithmeticError("invalid natural charge")
    return (
        int(quiet.sum()),
        0,
        int(cost.sum()),
        int((cost * cost).sum()),
        int(((41 - cost) * quiet).sum()),
    )


def _tail(n: int, k: int, p: float) -> float:
    return fsum(comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k, n + 1))


def route_upper(width: int, compatible: float, stable: float) -> tuple[float, float]:
    """Expose the preceding indices backwards, each uniformly without replacement."""
    if width <= 56 or not 0 <= stable <= compatible <= 1:
        raise ValueError("invalid roster")
    q = min(1, compatible * width / (width - 16))
    s = min(1, stable * width / (width - 56))
    hot = fsum(_tail(min(t, 16), (3 * min(t, 16) + 3) // 4, q) for t in range(8, width)) / width
    local = (2 + fsum(_tail(min(t, 56), 5, s) for t in range(2, width))) / width
    return min(1, hot), min(1, local)


def probe(pool: ProcessPoolExecutor, section: str) -> Row:
    cells = low_study.roster()[section]
    width = len(cells)
    prefixes = list(pool.map(_job, [(section, i, r, -1) for i, r in enumerate(cells)], chunksize=6))
    N = PREFIXES * width
    radius = sqrt(log(1 / TAIL) / (2 * N))
    compatible = sum(row[0] for row in prefixes)
    stable = sum(row[1] for row in prefixes)
    hot, local = route_upper(width, min(1, compatible / N + radius), min(1, stable / N + radius))
    results: Row = {}
    for i in FOCUS[section]:
        parts = pool.map(_job, [(section, i, cells[i], k) for k in range(DRAWS // 2000)])
        quiet, _, total, squares, room = (sum(v) for v in zip(*parts, strict=True))
        # X = A + P(local) I(compatible) (41-A) lies in [3,41].
        # The direct branch adds at most 38 per activation, regardless of credit.
        mean = (total + local * room) / DRAWS
        upper = mean + 38 * (hot + sqrt(log(1 / TAIL) / (2 * DRAWS)))
        results[str(i)] = dict(
            quiet=quiet,
            total=total,
            squares=squares,
            room=room,
            natural=total / DRAWS,
            expected_upper=min(41.0, upper),
        )
    return dict(
        compatible=compatible,
        stable=stable,
        prefixes=N,
        hot_upper=hot,
        local_upper=local,
        cells=results,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("choose a fresh destination")
    with ProcessPoolExecutor(args.workers) as pool:
        data = {}
        for section in FOCUS:
            data[section] = probe(pool, section)
            print(
                section,
                {i: round(r["expected_upper"], 3) for i, r in data[section]["cells"].items()},
                flush=True,
            )
    with args.out.open("x", encoding="ascii", newline="\n") as stream:
        json.dump(
            dict(qualified=False, draws=DRAWS, tail=TAIL, sections=data),
            stream,
            sort_keys=True,
            indent=2,
        )
        stream.write("\n")


if __name__ == "__main__":
    main()
