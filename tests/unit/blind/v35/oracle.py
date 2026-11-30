"""Independent exact transcription of the five factors in design record 0025."""

from collections import Counter
from collections.abc import Iterator
from fractions import Fraction as F
from typing import NamedTuple

STAKES = (F(1, 4), F(1, 2))
ALPHA = F(1, 20)
MARGIN = F(1, 10)
# Main PASS difference, main BLOCK difference, floor PASS score, floor BLOCK score.
SCORES = {
    "W": (1, 1, 1, 1),
    "L": (-1, -1, 0, 0),
    "T": (0, 0, 1, 1),
    "F": (0, 0, 0, 0),
    "E": (-1, 1, 0, 1),
    "M": (-1, 1, 0, 1),
}


def factor(component: str, value: F, q: F, margin: F) -> F:
    if component == "main_pass":
        return 1 + q * (value + margin) / (1 - margin)
    if component == "floor_pass":
        return 1 + q * (value - margin) / margin
    if component == "floor_block":
        return 1 - q * (value - margin) / (1 - margin)
    return 1 - q * (value + margin) / (1 + margin)


class Look(NamedTuple):
    wealth: dict[str, F]
    crossed: set[str]
    verdict: str


def displayed_wealth(exact: F) -> F:
    """Truncate a positive wealth to the six significant digits in the history."""
    exponent = len(str(exact.numerator)) - len(str(exact.denominator))
    if exact < F(10) ** exponent:
        exponent -= 1
    unit = F(10) ** (exponent - 5)
    return (exact // unit) * unit


def looks(
    rows: list[str],
    cap: int,
    *,
    cluster: str = "none",
    floor: F | None = None,
    critical: tuple[int, ...] = (),
    critical_margin: F = F(0),
    margin: F = MARGIN,
) -> Iterator[Look]:
    n = len(rows[0])
    limits = {"main_pass": margin, "main_block": margin}
    if floor is not None:
        limits.update(floor_pass=floor, floor_block=floor)
    critical_indices = {f"case-{i:03}": i for i in critical}
    limits.update(dict.fromkeys(critical_indices, critical_margin))
    products = {key: [F(1), F(1)] for key in limits}
    crossed: set[str] = set()
    errors = 0
    columns = {"main_pass": 0, "main_block": 1, "floor_pass": 2, "floor_block": 3}
    for r in range(cap):
        row = rows[min(r, len(rows) - 1)]
        errors += row.count("E") + row.count("M")
        wealth: dict[str, F] = {}
        for key, parameter in limits.items():
            units: Counter[F] = Counter()
            if key in critical_indices:
                units[F(SCORES[row[critical_indices[key]]][1])] = 1
            else:
                for label, count in Counter(row).items():
                    units[F(SCORES[label][columns[key]])] += count
                if cluster == "round":
                    units = Counter({sum((v * k for v, k in units.items()), F(0)) / n: 1})
            for j, q in enumerate(STAKES):
                for value, count in units.items():
                    increment = factor(key, value, q, parameter)
                    assert increment >= 1 - q
                    products[key][j] *= increment**count
            wealth[key] = sum(products[key], F(0)) / 2
            family_size = 1 + int(floor is not None) + len(critical)
            threshold = 2 / ALPHA * (1 if key.endswith("_pass") else family_size)
            if wealth[key] >= threshold:
                crossed.add(key)
        if errors > (n * cap + 99) // 100:
            verdict = "ERROR"
        elif any(not key.endswith("_pass") for key in crossed):
            verdict = "BLOCK"
        elif "main_pass" in crossed and (floor is None or "floor_pass" in crossed):
            verdict = "PASS"
        else:
            verdict = "INCONCLUSIVE"
        yield Look(wealth, crossed.copy(), verdict)
        if verdict != "INCONCLUSIVE":
            break
