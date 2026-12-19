"""Independent sparse boundaries, chronological archived runs and Bellman regression check.

Run with the isolated validator from the repository root. The original paired
arrays can be regenerated using the instructions in bench/BELLMAN.md.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from collections.abc import Iterable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from importlib import import_module
from itertools import product
from math import sqrt
from pathlib import Path
from statistics import NormalDist, mean
from typing import Any

from arci import sparse
from arci.change_tuned import TunedRule, TunedState, build_rule
from arci.schema import Verdict
from bench.bellman_compare import compare
from bench.tuned.archive import read, write
from bench.tuned.competitor import COMPARATOR, Gate
from bench.tuned.worlds import Sample, Scenario
from bench.tuned_history import COMMIT, DIGEST, LABELS, history, load

VERSION = "arci-sparse-guard-1"
DESIGNS = tuple(product((100, 200), (2, 3)))
REPS = 20_000
CAP = 20
BENCH = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Boundary:
    tasks: int
    points: int
    disagreement: int

    @property
    def name(self) -> str:
        return f"n{self.tasks}-m{self.points}-d{self.disagreement}"

    @property
    def seed(self) -> str:
        return sha256(f"{VERSION}|{self.name}".encode("ascii")).hexdigest()

    @property
    def masses(self) -> tuple[int, int, int, int]:
        """Loss, gain, both pass, both fail. Units of 1/200."""
        loss = self.disagreement + 2 * self.points
        return loss, self.disagreement, 160 - loss, 40 - self.disagreement


GRID = tuple(Boundary(n, m, d) for n, m in DESIGNS for d in (1, 6))


def check_lock(path: Path) -> dict[str, str]:
    hashes = {f"{n}:{m}": sparse.tables(n, m).digest for n, m in DESIGNS}
    if hashes != read(path):
        raise ValueError("sparse policy differs from registered lock")
    return hashes


def registered(tasks: list[str], points: int, expected: str) -> TunedRule:
    rule = build_rule("guard", tasks, CAP, margin=f"{points}/100", sparse=True)
    rule.check_plan()
    if rule.stake != "sparse/1:" + expected:
        raise ValueError("worker policy differs from registered lock")
    return rule


def replay(rule: TunedRule, rows: Iterable[tuple[int, int, int]]) -> TunedState:
    state = TunedState(rule)
    for loss, gain, old in rows:
        state.step(loss, gain, baseline_successes=old)
        if state.held or state.verdict != Verdict.INCONCLUSIVE or state.round == CAP:
            if state.verdict == Verdict.ERROR or all(state.crossings):
                raise ValueError("invalid verdict on complete input")
            return state
    raise ValueError("incomplete campaign")


def upper(count: int, total: int) -> float:
    """One-sided 95% Wilson diagnostic with Bonferroni over all 16 directions."""
    z = NormalDist().inv_cdf(1 - 0.05 / (2 * len(GRID)))
    p = count / total
    return (p + z * z / (2 * total) + z * sqrt((p * (1 - p) + z * z / (4 * total)) / total)) / (
        1 + z * z / total
    )


def boundary(item: tuple[Boundary, str]) -> dict[str, Any]:
    design, expected = item
    rule = registered([f"t{i}" for i in range(design.tasks)], design.points, expected)
    np = import_module("numpy")
    rng = np.random.Generator(np.random.PCG64(int(design.seed, 16)))
    draws = rng.multinomial(design.tasks, [x / 200 for x in design.masses], size=(REPS, CAP))
    draws = draws.astype(np.uint8)
    outcomes: Counter[str] = Counter()
    costs: Counter[int] = Counter()
    raw_pass = raw_block = 0
    for campaign in draws:
        rows = ((loss, gain, loss + both) for loss, gain, both, _ in campaign.tolist())
        state = replay(rule, rows)
        outcomes[state.verdict.value] += 1
        costs[1 + 2 * state.round] += 1
        raw_pass += state.crossings[0]
        raw_block += state.crossings[1]
    raw = {"PASS": raw_pass, "BLOCK": raw_block}
    return dict(
        policy=rule.stake,
        seed_sha256=design.seed,
        draw_sha256=sha256(draws.tobytes()).hexdigest(),
        counts_per_200=design.masses,
        n=REPS,
        verdicts={v.value: outcomes[v.value] for v in Verdict},
        crossings=raw,
        raw_error={k: v / REPS for k, v in raw.items()},
        raw_upper95={k: upper(v, REPS) for k, v in raw.items()},
        mean_launches=sum(k * v for k, v in costs.items()) / REPS,
        max_launches=max(costs),
    )


def chronological(hashes: dict[str, str]) -> dict[str, Any]:
    """Original order and arm labels, no resampling, swaps or planted losses."""
    gate = Gate()
    blobs = load()
    results: dict[str, Any] = {}
    for cell in ("oa-tool", "an-tool"):
        source = history(blobs, cell)
        for n, m in DESIGNS:
            panel = source.subset(n)
            rule = registered(panel.tasks, m, hashes[f"{n}:{m}"])
            sample = Sample(tuple(panel.rounds[:CAP]), ())
            scenario = Scenario("primary", n, Fraction(m, 100), Fraction(0))
            verdict, rounds = gate.evaluate(scenario, sample, full=True)["fresh"]
            rows = (
                (
                    sum(a > b for a, b in zip(old, new, strict=True)),
                    sum(a < b for a, b in zip(old, new, strict=True)),
                    old.count("1"),
                )
                for old, new in sample.rounds
            )
            s = replay(rule, rows)
            results[f"{cell}-n{n}-m{m}"] = dict(
                policy=rule.stake,
                sparse=s.verdict.value,
                sparse_launches=1 + 2 * s.round,
                agentstats=verdict,
                agentstats_launches=2 * rounds,
            )
    return dict(
        historical_commit=COMMIT,
        input_inventory_sha256=DIGEST,
        labels=LABELS[:CAP],
        arms=["base-1", "base-2"],
        scope="Overlapping subsets of the same original rounds. Descriptive only.",
        sparse_mean_launches=mean(x["sparse_launches"] for x in results.values()),
        scenarios=results,
    )


def original_primary(source: Path, jobs: int) -> dict[str, Any]:
    """Re-score all frozen paired arrays and compare all statistical outputs."""
    expected = read(BENCH / "bellman_results.json")
    stored = read(BENCH / "bellman_manifest.json")["scenarios"]
    if read(source / "manifest.json")["scenarios"] != stored:
        raise ValueError("primary arrays differ from the original Bellman draw manifest")
    result = compare(source, "confirm", jobs, BENCH / "bellman_lock.json")
    # JSON encodes launch histogram keys as strings. File hashes are byte-level
    # and can change under platform-specific line endings on regeneration.
    actual = json.loads(json.dumps(result))
    for key in ("lock_sha256", "source_sha256"):
        del actual[key], expected[key]
    if actual != expected:
        raise ValueError("original Bellman confirmation no longer reproduced")
    return dict(
        paired_draws=result["paired_draws"],
        policy_tables=result["policy_tables"],
        source_sha256=result["source_sha256"],
        all_statistical_outputs_match=True,
        primary=result["primary"],
    )


def run(lock: Path, primary: Path, jobs: int) -> dict[str, Any]:
    if jobs < 1:
        raise ValueError("jobs must be positive")
    hashes = check_lock(lock)
    items = [(d, hashes[f"{d.tasks}:{d.points}"]) for d in GRID]
    with ProcessPoolExecutor(max_workers=min(jobs, len(items))) as pool:
        rows = {d.name: cell for d, cell in zip(GRID, pool.map(boundary, items), strict=True)}
    worst = max(max(row["raw_upper95"].values()) for row in rows.values())
    chronology = chronological(hashes)
    original = original_primary(primary, jobs)
    if check_lock(lock) != hashes:
        raise ValueError("sparse lock changed during simulation")
    return dict(
        version=VERSION,
        comparator=COMPARATOR,
        numpy=import_module("numpy").__version__,
        policy_tables=hashes,
        sparse_boundary=dict(
            scope="Independent task pairs and rounds. Baseline rate .80, loss exactly margin.",
            categories=["loss", "gain", "both_pass", "both_fail"],
            rng=(
                "PCG64 multinomial, SHA-256 big-endian seed, "
                "uint8 count tensor [draw,round,category]"
            ),
            campaigns=len(GRID) * REPS,
            upper95_bonferroni_wilson_max=worst,
            status="met" if worst <= 0.025 else "review",
            scenarios=rows,
        ),
        chronology=chronology,
        bellman_regression=original,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lock", type=Path, default=BENCH / "sparse_lock.json")
    parser.add_argument("--primary", type=Path, default=Path("runs/bellman-confirm"))
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.out.exists():
            raise ValueError("--out must be new")
        result = run(args.lock, args.primary, args.jobs)
        write(args.out, result)
        print(
            result["sparse_boundary"]["status"],
            result["sparse_boundary"]["campaigns"],
            "sparse boundary draws,",
            result["bellman_regression"]["paired_draws"],
            "original Bellman draws reproduced",
        )
    except (OSError, ValueError, KeyError, ImportError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
