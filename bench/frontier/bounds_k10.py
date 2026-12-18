"""Development-only K10 diagnostic against the exact ceiling witnesses and diffuse nulls."""

from __future__ import annotations

import argparse
import json
from fractions import Fraction as F
from hashlib import sha256
from importlib import import_module
from importlib.metadata import version
from math import ceil, floor, lcm
from pathlib import Path
from typing import Any

from bench import low_k10
from bench import low_limits as ll

HERE = Path(__file__).parent
PIN = "c7ec7ea3e8a6638c2a3ed116c6be2d534e9f73434654fc503aa498a305c32088"
FOCUS = tuple(ll.Cell(pop, 200, 2, 3) for pop in ("D", "B"))
DOMAIN = "low-frontier/witness-diagnostic/1"
SCENARIOS = ("alternative", "diffuse", "witness")
METHODS = ("K10", "contract_law", "both_law")
DRAWS = 300_000
BATCH = 2000
# Two tails each on two directions under every scenario and comparator.
TAIL = 0.05 / (len(FOCUS) * len(SCENARIOS) * len(METHODS) * 4)
Groups = list[tuple[int, ll.Law]]


def inputs() -> ll.Row:
    raw = (HERE.parent / "low_limits.json").read_text(encoding="ascii")
    if sha256(raw.encode("ascii")).hexdigest() != PIN:
        raise ValueError("unexpected low limits inputs")
    return json.loads(raw)["inputs"]


def witness(cell: ll.Cell) -> Groups:
    pairs = zip(cell.types(), inputs()["cells"][cell.key]["null"], strict=True)
    groups: Groups = []
    for (n, _), row in pairs:
        loss, g, a, b = map(F, row)
        groups.append((n, (loss, g, a, b)))
    if sum(n * (p[0] - p[1]) for n, p in groups) != cell.n * cell.margin:
        raise ValueError("off-margin null")
    return groups


def draw(groups: Groups, draws: int, rng: Any) -> tuple[Any, Any]:
    """One exact integer categorical draw per paired task. Preserve within-pair coupling."""
    np = import_module("numpy")
    old = np.zeros((draws, 10, sum(n for n, _ in groups)), dtype=bool)
    new = old.copy()
    j = 0
    for n, p in groups:
        den = lcm(*(x.denominator for x in p))
        if min(p) < 0 or sum(p) != 1 or n <= 0 or den > 2**63 - 1:
            raise ValueError("invalid four-label group")
        loss, g, both, _ = (int(x * den) for x in p)
        # Intervals are loss, both pass, gain, both fail, in that order.
        if loss + g + both:
            x = rng.integers(den, size=(draws, 10, n), dtype=np.int64)
            old[:, :, j : j + n] = x < loss + both
            new[:, :, j : j + n] = (loss <= x) & (x < loss + g + both)
        j += n
    return old, new


def interval(k: int, draws: int) -> list[int]:
    """Clopper-Pearson interval in millionths, Bonferroni across this diagnostic."""
    quantile = import_module("scipy.special").betaincinv
    lo = quantile(k, draws - k + 1, TAIL) if k else 0
    hi = quantile(k + 1, draws - k, 1 - TAIL) if k < draws else 1
    return [floor(lo * ll.TICKS), ceil(hi * ll.TICKS)]


def evaluate(cell: ll.Cell, scenario: str, draws: int = DRAWS) -> ll.Row:
    np = import_module("numpy")
    seed = sha256(f"{DOMAIN}/{cell.key}/{scenario}".encode("ascii")).hexdigest()
    rng = np.random.Generator(np.random.PCG64(int(seed, 16)))
    groups = {
        "alternative": cell.types(),
        "diffuse": cell._replace(quarters=4).types(),
        "witness": witness(cell),
    }[scenario]
    spec = dict(family="loss_curve", population=cell.population, n=cell.n, m=cell.points)
    counts = {name: np.zeros(3, dtype=np.int64) for name in METHODS}
    digest = sha256()
    for start in range(0, draws, BATCH):
        old, new = draw(groups, min(BATCH, draws - start), rng)
        for arm in (old, new):
            digest.update(np.packbits(arm).tobytes())
        scores = low_k10.score_all(spec, old, new)
        for name, row in counts.items():
            row += np.bincount(scores[name] + 1, minlength=3)
    return dict(
        seed=seed,
        draw_sha256=digest.hexdigest(),
        methods={
            name: dict(
                counts=row.tolist(),
                pass_interval=interval(int(row[2]), draws),
                block_interval=interval(int(row[0]), draws),
            )
            for name, row in counts.items()
        },
    )


def same_witness(cell: ll.Cell, scenarios: ll.Row) -> ll.Row:
    """Propagate observed K10 uncertainty into the simple-witness, ten-round oracle."""
    one = ll.kernel(cell, inputs()["cells"][cell.key]["null"], ll.GRID)
    two = ll.combine(one, one)
    four = ll.combine(two, two)
    ten = ll.combine(ll.combine(four, four), two)
    result: ll.Row = {}
    for name in METHODS:
        test = scenarios["witness"]["methods"][name]
        size = F(test["counts"][2], DRAWS)
        low, high = (F(x, ll.TICKS) for x in test["pass_interval"])
        plugin_lo, plugin_hi = ll.fixed(ten, size, ll.GRID)
        oracle_lo = ll.fixed(ten, low, ll.GRID)[0]
        oracle_hi = ll.fixed(ten, high, ll.GRID)[1]
        alt_lo, alt_hi = scenarios["alternative"]["methods"][name]["pass_interval"]
        result[name] = dict(
            fixed_oracle_at_estimate=[floor(plugin_lo * ll.TICKS), ceil(plugin_hi * ll.TICKS)],
            fixed_oracle_interval=[floor(oracle_lo * ll.TICKS), ceil(oracle_hi * ll.TICKS)],
            efficiency_interval=[
                floor(alt_lo / oracle_hi),
                min(ll.TICKS, ceil(alt_hi / oracle_lo)),
            ],
        )
    return result


def diagnostic() -> ll.Row:
    if version("agentstats") != "0.14.0":
        raise ValueError("expected agentstats 0.14.0")
    cells: ll.Row = {}
    for cell in FOCUS:
        cells[cell.key] = {}
        for scenario in SCENARIOS:
            data = evaluate(cell, scenario)
            cells[cell.key][scenario] = data
            print(cell.key, scenario, data["methods"]["K10"], flush=True)
    return dict(
        domain=DOMAIN,
        agentstats=version("agentstats"),
        order=["BLOCK", "INCONCLUSIVE", "PASS"],
        units_per_one=ll.TICKS,
        draws_per_scenario=DRAWS,
        batch=BATCH,
        calibration_sha256=low_k10.PIN,
        cells=cells,
        ten_round_comparison={c.key: same_witness(c, cells[c.key]) for c in FOCUS},
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--out", type=Path)
    action.add_argument("--check", type=Path)
    args = parser.parse_args()
    data = json.dumps(diagnostic(), indent=2, sort_keys=True) + "\n"
    if args.check:
        if args.check.read_text(encoding="ascii") != data:
            raise ValueError("K10 diagnostic differs from replay")
    else:
        with args.out.open("x", encoding="ascii", newline="\n") as fh:
            fh.write(data)


if __name__ == "__main__":
    main()
