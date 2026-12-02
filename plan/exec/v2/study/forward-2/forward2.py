"""Plan three paired-score designs and audit their textbook boundaries (SPEC.md)."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
from collections.abc import Iterable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from functools import cache, partial
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

Floats = NDArray[np.float64]
Ints = NDArray[np.int32]
BLOCK_SIZE, MAX_R, TASKS = 10_000, 150, 12
REGISTERED = {"plan": 20_000, "audit": 200_000}
AUDIT_ALPHA = 0.05 / 180
LIMIT = 0.025
GUESSES = (5, 20, 50)  # percent
CUTOFFS = {
    "F": (1.959964,),
    "P4": (1.959964, 2.178, 2.289, 2.361),
    "O4": (1.959964, 1.977, 2.004, 2.024),
}
PASS, BLOCK = 1, -1


@dataclass(frozen=True)
class Truth:
    mu: int  # units of 1/1000
    s: int  # units of 1/100
    layout: str

    @property
    def key(self) -> str:
        return f"mu={self.mu}|s={self.s}|{self.layout}"

    def thresholds(self) -> tuple[Ints, Ints]:
        mu, s = self.mu / 1000, self.s / 100
        q = abs(mu) + (1 - abs(mu)) * s
        minus, plus = (q - mu) / 2, (q + mu) / 2
        low_minus, low_plus = minus, plus
        if self.layout == "split":
            low_minus = 2 * min(minus, 0.5)
            low_tie = 2 * min(1 - q, 0.5 - low_minus / 2)
            low_plus = 1 - low_minus - low_tie
        minus_counts = (round(100_000 * low_minus), round(100_000 * (2 * minus - low_minus)))
        plus_counts = (round(100_000 * low_plus), round(100_000 * (2 * plus - low_plus)))
        return (
            np.repeat(np.array(minus_counts, dtype=np.int32), 6),
            100_000 - np.repeat(np.array(plus_counts, dtype=np.int32), 6),
        )


PLANNING = tuple(Truth(mu, guess, "same") for guess in GUESSES for mu in (0, -200))
BOUNDARY = tuple(
    Truth(-100, s, layout) for s in (0, 5, 20, 50, 100) for layout in ("same", "split")
)


def generator(phase: str, truth: Truth, block: int) -> np.random.Generator:
    digest = hashlib.sha256(f"forward-2|{phase}|{truth.key}|{block}".encode()).digest()
    return np.random.Generator(np.random.PCG64(int.from_bytes(digest[:16], "big")))


def score_blocks(phase: str, truth: Truth, streams: int, cap: int) -> Iterator[Floats]:
    low, high = truth.thresholds()
    for start in range(0, streams, BLOCK_SIZE):
        # A scaled final block uses a prefix. Keep the full round stride even for short plans.
        count = min(BLOCK_SIZE, streams - start)
        draws = generator(phase, truth, start // BLOCK_SIZE).integers(
            0, 100_000, size=(count, MAX_R, TASKS), dtype=np.int32
        )[:, :cap]
        minus = (draws < low).sum(axis=2, dtype=np.int32).T.copy()
        plus = (draws >= high).sum(axis=2, dtype=np.int32).T.copy()
        del draws
        np.cumsum(minus, axis=0, out=minus)
        np.cumsum(plus, axis=0, out=plus)
        yield tango(minus, plus)


def tango(minus: Ints, plus: Ints) -> Floats:
    n = TASKS * np.arange(1, len(minus) + 1, dtype=np.float64)[:, None]
    d, q = (plus - minus) / n, (plus + minus) / n
    b = -0.1
    linear = q + d * b
    constant = d * b - (1 - q) * b**2
    fitted = np.clip((linear + np.sqrt(np.maximum(0, linear**2 - 4 * constant))) / 2, 0.1, 1)
    return np.round(np.sqrt(n) * (d - b) / np.sqrt(fitted - b**2), 9)


@cache
def looks(design: str, size: int) -> tuple[int, ...]:
    if design == "F":
        return (size,)
    return tuple(sorted({(j * size + 3) // 4 for j in range(1, 5)}))


def cutoff(design: str, size: int) -> float:
    return CUTOFFS[design][len(looks(design, size)) - 1]


def verdicts(z: Floats, design: str, size: int) -> Ints:
    verdict = np.zeros(z.shape[1], dtype=np.int32)
    c = cutoff(design, size)
    for r in looks(design, size):
        row = z[r - 1]
        if design == "O4":
            row = row / (1 / math.sqrt(r / size))
        active = verdict == 0
        verdict[active & (row > c)] = PASS
        verdict[active & (-row > c)] = BLOCK
    return verdict


def planning_counts(truth: Truth, streams: int) -> NDArray[np.int64]:
    counts = np.zeros((len(CUTOFFS), MAX_R), dtype=np.int64)
    right = PASS if truth.mu == 0 else BLOCK
    for z in score_blocks("plan", truth, streams, MAX_R):
        for i, design in enumerate(CUTOFFS):
            for size in range(1, MAX_R + 1):
                counts[i, size - 1] += np.count_nonzero(verdicts(z, design, size) == right)
    return counts


@dataclass(frozen=True)
class Plan:
    design: str
    guess: int
    R: int
    K: int
    cutoff: float
    marked: bool

    @property
    def key(self) -> str:
        return f"{self.design}|s={self.guess}"


def choose_plans(counts: dict[Truth, NDArray[np.int64]], streams: int) -> list[Plan]:
    plans: list[Plan] = []
    for i, design in enumerate(CUTOFFS):
        for guess in GUESSES:
            right = np.minimum(
                counts[Truth(0, guess, "same")][i], counts[Truth(-200, guess, "same")][i]
            )
            eligible = np.flatnonzero(5 * right >= 4 * streams)
            marked = eligible.size == 0
            size = MAX_R if marked else int(eligible[0]) + 1
            plans.append(
                Plan(design, guess, size, len(looks(design, size)), cutoff(design, size), marked)
            )
    return plans


@cache
def audit_upper(x: int, n: int) -> float:
    if x == n:
        return 1.0
    if x == 0:
        return -math.expm1(math.log(AUDIT_ALPHA) / n)
    # Below x, successive binomial masses have decreasing ratios. Sum relative to
    # the mass at x to avoid underflow. The omitted tail has a geometric upper bound.
    log_choose = math.lgamma(n + 1) - math.lgamma(x + 1) - math.lgamma(n - x + 1)
    target = math.log(AUDIT_ALPHA)
    lo, hi = x / n, 1.0
    for _ in range(55):
        p = (lo + hi) / 2
        if p in (lo, hi):
            break
        log_mass = log_choose + x * math.log(p) + (n - x) * math.log1p(-p)
        odds = (1 - p) / p
        total = term = 1.0
        for k in range(x, 0, -1):
            ratio = odds * k / (n - k + 1)
            term *= ratio
            if term <= 1e-16 * total * (1 - ratio):
                break
            total += term
        if log_mass + math.log(total) > target:
            lo = p
        else:
            hi = p
    return (lo + hi) / 2


@dataclass(frozen=True)
class Direction:
    count: int
    rate: float
    lower: float
    upper: float


def direction(x: int, n: int) -> Direction:
    # For the lower bound, count failures and invert their upper bound.
    return Direction(x, x / n, 1 - audit_upper(n - x, n), audit_upper(x, n))


@dataclass(frozen=True)
class Audit:
    PASS: Direction
    BLOCK: Direction


def classify(rows: Iterable[Audit]) -> str:
    bounds = [bound for row in rows for bound in (row.PASS, row.BLOCK)]
    if any(bound.lower > LIMIT for bound in bounds):
        return "breaks_limit"
    if all(bound.upper <= LIMIT for bound in bounds):
        return "keeps_limit"
    return "unclear"


def audit_truth(truth: Truth, streams: int, plans: Sequence[Plan]) -> dict[str, Audit]:
    counts = {plan.key: [0, 0] for plan in plans}
    for z in score_blocks("audit", truth, streams, max(p.R for p in plans)):
        for plan in plans:
            v = verdicts(z, plan.design, plan.R)
            counts[plan.key][0] += int(np.count_nonzero(v == PASS))
            counts[plan.key][1] += int(np.count_nonzero(v == BLOCK))
    return {
        key: Audit(direction(p, streams), direction(b, streams)) for key, (p, b) in counts.items()
    }


@dataclass(frozen=True)
class Worst:
    rate: float
    truth: str


@dataclass(frozen=True)
class AuditedPlan(Plan):
    classification: str
    worst_pass: Worst
    worst_block: Worst


@dataclass(frozen=True)
class Report:
    python_version: str
    numpy_version: str
    forward2_sha256: str
    sizes: dict[str, int]
    scale: float
    plans: dict[str, AuditedPlan]
    audit: dict[str, dict[str, Audit]]


def simulate(scale: float, jobs: int) -> Report:
    sizes = {phase: max(1, round(size * scale)) for phase, size in REGISTERED.items()}
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        planned = pool.map(partial(planning_counts, streams=sizes["plan"]), PLANNING)
        plans = choose_plans(dict(zip(PLANNING, planned, strict=True)), sizes["plan"])
        audited = pool.map(partial(audit_truth, streams=sizes["audit"], plans=plans), BOUNDARY)
        by_truth = dict(zip(BOUNDARY, audited, strict=True))
    summaries: dict[str, AuditedPlan] = {}
    audit: dict[str, dict[str, Audit]] = {}
    for plan in plans:
        rows = {t.key: by_truth[t][plan.key] for t in BOUNDARY}
        audit[plan.key] = rows
        # max keeps the first truth in grid order on ties.
        p = max(rows, key=lambda t: rows[t].PASS.count)
        b = max(rows, key=lambda t: rows[t].BLOCK.count)
        summaries[plan.key] = AuditedPlan(
            **asdict(plan),
            classification=classify(rows.values()),
            worst_pass=Worst(rows[p].PASS.rate, p),
            worst_block=Worst(rows[b].BLOCK.rate, b),
        )
    return Report(
        platform.python_version(),
        np.__version__,
        hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        sizes,
        scale,
        summaries,
        audit,
    )


def markdown(report: Report) -> str:
    def truth_cell(key: str) -> str:
        return key.replace("|", r"\|")

    lines = [
        "# Forward 2 textbook cutoff audit",
        "",
        f"Each planning truth uses {report.sizes['plan']:,} streams. "
        f"Each audit truth uses {report.sizes['audit']:,}.",
        "The one-sided Clopper-Pearson bounds use tail probability 0.05/180. "
        "A marked plan reached the cap without meeting the planning target.",
        "Tied maxima show the first truth in grid order (increasing s, same before split).",
        "",
        "| Design | Guess (%) | R | K | Cutoff | Marked | Classification "
        "| Worst PASS rate | PASS truth | Worst BLOCK rate | BLOCK truth |",
        "|---|---:|---:|---:|---:|---|---|---:|---|---:|---|",
    ]
    for p in report.plans.values():
        lines.append(
            f"| {p.design} | {p.guess} | {p.R} | {p.K} | {p.cutoff:.9f} | {p.marked} "
            f"| {p.classification} | {p.worst_pass.rate:.9f} | {truth_cell(p.worst_pass.truth)} "
            f"| {p.worst_block.rate:.9f} | {truth_cell(p.worst_block.truth)} |"
        )
    for p in report.plans.values():
        lines.extend(
            [
                "",
                f"## {p.design}, guess {p.guess}%",
                "",
                "| Truth | PASS count | PASS rate | PASS lower | PASS upper "
                "| BLOCK count | BLOCK rate | BLOCK lower | BLOCK upper |",
                "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for truth, row in report.audit[p.key].items():
            cells = [truth_cell(truth)]
            for d in (row.PASS, row.BLOCK):
                cells.extend([str(d.count), f"{d.rate:.9f}", f"{d.lower:.9f}", f"{d.upper:.9f}"])
            lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def write_report(report: Report, out: Path) -> None:
    raw = json.dumps(asdict(report), allow_nan=False)
    rounded = json.loads(raw, parse_float=lambda token: round(float(token), 9))
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(
        json.dumps(rounded, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    (out / "results.md").write_text(markdown(report), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--scale", type=float, default=1.0)
    parser.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args()
    if not math.isfinite(args.scale) or args.scale <= 0 or args.jobs < 1:
        parser.error("scale must be finite and positive, and jobs must be positive")
    write_report(simulate(args.scale, args.jobs), args.out)


if __name__ == "__main__":
    main()
