"""Paired development replay. All laws, methods and seeds are fixed below."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterator
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from math import sqrt
from pathlib import Path
from random import Random

# Reuse the exact original random stream. Its only panel generator is private.
from .development import (
    MARGIN,
    METHODS,
    PILOT,
    REPLICATES,
    ROUNDS,
    SEED,
    TASKS,
    _panel,  # pyright: ignore[reportPrivateUsage]
)
from .replay import Design, Method, Round, Session

HERE = Path(__file__).resolve().parent
FORGE = HERE.parents[1] / "examples" / "terminal_bench"
PROFILES = {
    "forge-opus-4.6.jsonl": "8c972c89df5dbaa9e66c0161c41cdcbb0ac5328894dd750dcce2e3d97dccca4c",
    "forge-gpt-5.4.jsonl": "9da8a1abae256652d0a0bb7f4b56589fec1bd8eec9e69155925fda2318274e37",
}
PROFILE_SEED = "arci-audit/forge-plugin-development/1"
PROFILE_METHODS: tuple[Method, ...] = ("released", "c1", "simplex")
LOSSES = {"unchanged": F(0), "boundary": MARGIN, "regression": 2 * MARGIN}
GRID = 10000
Panel = tuple[Round, ...]


def profile(name: str) -> tuple[F, ...]:
    raw = (FORGE / name).read_bytes().replace(b"\r\n", b"\n")
    if sha256(raw).hexdigest() != PROFILES[name]:
        raise ValueError("changed public example")
    scores: dict[str, dict[int, int]] = {}
    for line in raw.splitlines():
        row = json.loads(line)
        by_round = scores.setdefault(row["task_id"], {})
        r = row["round"]
        if r in by_round or row["outcome"] not in ("pass", "fail"):
            raise ValueError("invalid public trial")
        by_round[r] = int(row["outcome"] == "pass")
    if len(scores) != TASKS or any(set(s) != set(range(1, 6)) for s in scores.values()):
        raise ValueError("expected 89 tasks with five trials each")
    return tuple(F(sum(scores[task].values()), 5) for task in sorted(scores))


def shifted(rates: tuple[F, ...], loss: F) -> tuple[F, ...]:
    mean = sum(rates, F(0)) / len(rates)
    if not 0 <= loss <= mean or mean == 0:
        raise ValueError("infeasible proportional loss")
    return tuple(p * (1 - loss / mean) for p in rates)


def plugin_panels(seed: str, rates: tuple[F, ...], loss: F) -> Iterator[Panel]:
    rng = Random(seed)
    # Precompute integer thresholds. Each arm consumes its own uniform integer.
    cutoffs = [
        (a.numerator, a.denominator, b.numerator, b.denominator)
        for a, b in zip(rates, shifted(rates, loss), strict=True)
    ]
    for _ in range(REPLICATES):
        yield tuple(
            Round(
                i,
                tuple(
                    int(rng.randrange(bd) < bn) - int(rng.randrange(ad) < an)
                    for an, ad, bn, bd in cutoffs
                ),
            )
            for i in range(1, ROUNDS + 1)
        )


def synthetic_panels(name: str, loss: F) -> Iterator[Panel]:
    rng = Random(SEED + "/" + name)
    for _ in range(REPLICATES):
        yield _panel(rng, loss, name == "sparse_boundary")


def _cdf(n: int, k: int, x: int) -> int:
    """P(Bin(n,x/GRID) <= k) in integer units of GRID**(-n), for 0 < x < GRID."""
    mass = (GRID - x) ** n
    total = mass
    for j in range(k):
        mass = mass * (n - j) * x // ((j + 1) * (GRID - x))
        total += mass
    return total


@lru_cache(maxsize=512)
def limits(n: int, k: int) -> tuple[int, int]:
    """Clopper-Pearson with each tail 1/80 and endpoints rounded out to GRID."""
    if not 0 <= k <= n or n < 1:
        raise ValueError("invalid binomial count")
    scale = GRID**n
    low, high = 0, GRID
    if k > 0:
        right = GRID
        while right - low > 1:
            x = (right + low) // 2
            if 80 * _cdf(n, k - 1, x) >= 79 * scale:
                low = x
            else:
                right = x
    if k < n:
        left = 0
        while high - left > 1:
            x = (high + left) // 2
            if 80 * _cdf(n, k, x) <= scale:
                high = x
            else:
                left = x
    return low, high


def contrast(n: int, a: int, b: int) -> dict[str, object]:
    """a and b count panels with the event only in the first or second rule."""
    if n < 2 or min(a, b) < 0 or a + b > n:
        raise ValueError("invalid paired counts")
    alo, ahi = limits(n, a)
    blo, bhi = limits(n, b)
    d = a - b
    return {
        "first_only": a,
        "second_only": b,
        "difference_pp": round(100 * d / n, 5),
        "mcse_pp": round(100 * sqrt((n * (a + b) - d**2) / (n**2 * (n - 1))), 5),
        "pointwise_95_pp": [(alo - bhi) / 100, (ahi - blo) / 100],
    }


def score(panels: Iterator[Panel], methods: tuple[Method, ...]) -> dict[str, object]:
    plans = [Design(TASKS, ROUNDS, MARGIN, PILOT, m) for m in methods]
    totals = {m: Counter[str]() for m in methods}
    comparisons = [
        (m, ref) for ref in ("released", "c1") for m in methods if m != ref and m != "released"
    ]
    discordant = {pair: Counter[str]() for pair in comparisons}
    digest = sha256()
    n = 0
    for panel in panels:
        encoded = bytes(d + 1 for row in panel for d in row.differences if d is not None)
        if len(encoded) != TASKS * ROUNDS:
            raise ValueError("expected complete development panels")
        digest.update(encoded)
        n += 1
        labels: dict[str, str] = {}
        for plan in plans:
            look = Session(plan).finish(panel).last
            labels[plan.method] = look.label
            c = totals[plan.method]
            c[look.label] += 1
            c["pairs"] += look.round * TASKS
            c["launches"] += 1 + 2 * look.round
            c["double_hit"] += int(look.pass_hit and look.block_hit)
        for first, second in comparisons:
            if labels[first] != labels[second]:
                counts = discordant[first, second]
                counts["first_" + labels[first]] += 1
                counts["second_" + labels[second]] += 1
    if n != REPLICATES:
        raise ValueError("incomplete development stream")
    fields = ("PASS", "BLOCK", "INCONCLUSIVE", "ERROR", "double_hit", "pairs", "launches")
    return {
        "panels_sha256": digest.hexdigest(),
        "methods": {m: {k: counts[k] for k in fields} for m, counts in totals.items()},
        "mean_launches": {m: round(c["launches"] / n, 5) for m, c in totals.items()},
        "paired": {
            f"{first}-{second}": {
                event: contrast(n, counts["first_" + event], counts["second_" + event])
                for event in ("PASS", "BLOCK")
            }
            for (first, second), counts in discordant.items()
        },
    }


def report() -> dict[str, object]:
    original = json.loads((HERE / "development.json").read_text(encoding="utf-8"))
    plans = [Design(TASKS, ROUNDS, MARGIN, PILOT, m) for m in METHODS]
    designs = {d.method: d.digest for d in plans}
    if original["designs"] != designs or original["seed"] != SEED:
        raise ValueError("development design changed")
    synthetic: dict[str, object] = {}
    for name, loss in (LOSSES | {"sparse_boundary": MARGIN}).items():
        result = score(synthetic_panels(name, loss), METHODS)
        if original["cases"][name] != {"loss": str(loss), "methods": result["methods"]}:
            raise ValueError(f"development replay mismatch in {name}")
        synthetic[name] = result
    plugin: dict[str, object] = {}
    for file, pin in PROFILES.items():
        rates = profile(file)
        plugin[file] = {
            "source_sha256": pin,
            "task_counts_by_passes": [rates.count(F(k, 5)) for k in range(6)],
            "cases": {
                name: score(
                    plugin_panels(f"{PROFILE_SEED}/{file}/{name}", rates, loss), PROFILE_METHODS
                )
                for name, loss in LOSSES.items()
            },
        }
    return {
        "stage": "paired_synthetic_development",
        "qualified": False,
        "live_authorized": False,
        "eligible_for_ci": False,
        "held_out": False,
        "campaigns_per_case": REPLICATES,
        "tasks": TASKS,
        "rounds": ROUNDS,
        "margin": str(MARGIN),
        "pilot": str(PILOT),
        "fixed_q": str(plans[0].stake(PILOT)),
        "launch_cap": 1 + 2 * ROUNDS,
        "designs": designs,
        "loss": {k: str(v) for k, v in (LOSSES | {"sparse_boundary": MARGIN}).items()},
        "synthetic_seed": SEED,
        "plugin_seed": PROFILE_SEED,
        "synthetic": synthetic,
        "plugin": plugin,
    }


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
