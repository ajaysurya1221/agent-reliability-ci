"""All 24 dedicated laws. Each bound is evaluated at a hypothetical expected spend."""

from __future__ import annotations

import argparse
from fractions import Fraction as F
from math import ceil
from pathlib import Path

from bench import ledger_study as ledger
from bench.frontier import selection
from bench.night_eval_stats import Row
from bench.v4 import planning

ROOT = Path(__file__).parent
ARMS = ("hybrid", "pr95", "apex", "released")
UNITS = 1_000_000


def ceiling(base: Row, adaptive: Row, name: str, rounds: F) -> int:
    """Every affine term includes its price at this budget, including the common one."""
    if (
        not 0 <= rounds <= 20
        or base["units_per_one"] != UNITS
        or adaptive["units_per_one"] != UNITS
    ):
        raise ValueError("wrong scaling or cost")
    cell = base["results"][name]
    price = F(base["inputs"]["common_price"])
    terms = [UNITS, cell["fixed"]["20"][1]]
    if name in adaptive["cells"]:
        limits = adaptive["cells"][name]["bounds"]
        terms.append(limits["common"]["adaptive_upper"] + UNITS * price * rounds)
        for point, (_, slope) in adaptive["terms"][name].items():
            terms.append(limits[point]["adaptive_upper"] + UNITS * F(slope) * (rounds - F(point)))
    else:
        terms.append(cell["stopping_term_upper"] + UNITS * price * rounds)
    return ceil(min(terms))


def table() -> str:
    doc = selection.read(planning.DEV / "rehearsal-result.json")
    if ledger.digest(doc) != planning.RECEIPT:
        raise ValueError("unknown rehearsal")
    pairs = doc["studies"]["mixed"]["panels"][0]["positions"]
    k10 = selection.read(ROOT / "k10-dev.json")
    base = selection.read(ROOT.parent / "low_limits.json")
    adaptive = selection.read(ROOT.parent / "frontier/bounds.json")
    lines = [
        "# Dedicated development breakdown",
        "",
        (
            "Each ARCI entry shows correct decisions (%), mean launches and the "
            "percentage of a modeled upper bound at that spend. Each row has 14,400 "
            "paired rehearsal campaigns. K10 uses 20 launches throughout. The final two "
            "numbers come from the same independent K10 comparison at 20,000 "
            "alternatives per law. Those draws are separate from the rehearsal."
        ),
        "",
        (
            "The last number in each ARCI entry divides observed power by a bound "
            "**assuming** expected cost equals the observed mean. This is an "
            "illustrative ratio. The subgroup mean is an estimate, and the bound "
            "relaxes the ledger and allows knowledge of the alternative. The [fixed "
            "horizon and priced bounds](../LOW_LIMITS.md) and [adaptive "
            "refinements](../frontier/BOUNDS.md) concern the exact directional "
            "contract. A fixed-look K10 threshold fit cannot be assumed to satisfy it. "
            "See the [validation misses](README.md)."
        ),
        "",
        (
            "| Law / tasks / margin / relative loss | Bellman | PR #95 | Ledger Apex | "
            "Released | Paired raw K10 % | Separate raw K10 % | Separate alpha-fitted "
            "K10 % |"
        ),
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    known = set()
    for p in pairs:
        key = p["key"].removeprefix("loss_curve/")
        name, q = key.rsplit("/", 1)
        truth = 1 if int(q) < 4 else 2
        n = p["exposures"]
        if n != 14400 or key in known:
            raise ValueError("changed exposures or duplicate")
        known.add(key)
        row = [name + "/" + f"{int(q) / 4:.2f}\u00d7"]
        for arm in ARMS:
            counts = p["counts"][arm]
            price = F(counts[0], n)
            bound = ceiling(base, adaptive, key, (price - 1) / 2)
            correct = F(counts[truth], n)
            row.append(
                f"{float(correct * 100):.2f} / {float(price):.2f} / "
                f"{float(100 * correct * UNITS / bound):.1f}"
            )
        raw = p["counts"]["K10"]
        case = k10["cells"][key]
        if (
            case["correct"] != ("PASS" if truth == 1 else "BLOCK")
            or raw[0] != 20 * n
            or k10["launches"] != 20
        ):
            raise ValueError("wrong comparison")
        row.append(f"{100 * raw[truth] / n:.3f}")
        for method in ("raw", "matched"):
            hits = case["alternative"][case["correct"]][method]
            row.append(f"{100 * hits / k10['draws_per_split']:.3f}")
        lines.append("| " + " | ".join(row) + " |")
    if len(known) != 24 or known != set(k10["cells"]):
        raise ValueError("changed dedicated roster")
    return "\n".join(lines) + "\n"


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    with args.out.open("x", encoding="utf8", newline="\n") as out:
        out.write(table())


if __name__ == "__main__":
    main()
