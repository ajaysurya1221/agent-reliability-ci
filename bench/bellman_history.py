"""Separate, descriptive stress check on whole archived Gate 2 rounds."""

from __future__ import annotations

import argparse
from collections import Counter
from fractions import Fraction
from importlib import import_module
from pathlib import Path
from random import Random

from arci.change_tuned import TunedState, build_rule
from arci.schema import Verdict
from bench.tuned.archive import write
from bench.tuned.fast_validator import evaluate
from bench.tuned.worlds import Sample, counts
from bench.tuned_history import COMMIT, DIGEST, REPLICATES, History, draw, history, load


def compare(cell: str, panel: History, points: int) -> dict[str, object]:
    """Reuse the same paired rounds for both gates and all three conditions."""
    n = len(panel.tasks)
    m = Fraction(points, 100)
    rule = build_rule("history", panel.tasks, 20, margin=str(m), bellman=True)
    rule.check_plan()
    rng = Random(f"bellman-history/1:{cell}:{n}")
    groups: dict[str, list[Sample]] = {}
    for _ in range(REPLICATES):
        for label, sample in draw(panel, 20, float(2 * m / panel.pass_rate), rng).items():
            groups.setdefault(label, []).append(sample)

    np = import_module("numpy")
    result: dict[str, object] = dict(
        cell=cell,
        tasks=n,
        points=points,
        disagreement=float(panel.differ),
        policy=rule.stake,
        incident_expected_loss=float(panel.pass_rate * Fraction(2, 25)),
    )
    for condition, samples in groups.items():
        arms = []
        for arm in range(2):
            bits = "".join(row[arm] for sample in samples for row in sample.rounds[:10])
            arms.append(
                np.frombuffer(bits.encode("ascii"), dtype=np.uint8).reshape(-1, 10, n) == 49
            )
        reference = evaluate(arms[0], arms[1], m)
        events: Counter[str] = Counter()
        cost = 0
        for sample in samples:
            state = TunedState(rule)
            for row in sample.rounds:
                x = counts(row)
                state.step(x.losses, x.gains, baseline_successes=row.old.count("1"))
                if state.held or state.verdict != Verdict.INCONCLUSIVE:
                    break
            events[state.verdict.value] += 1
            cost += 1 + 2 * state.round
        result[condition] = dict(
            bellman={v.value: events[v.value] for v in Verdict},
            mean_launches=cost / len(samples),
            agentstats={
                name: int((reference == code).sum())
                for code, name in ((1, "PASS"), (-1, "BLOCK"), (0, "INCONCLUSIVE"))
            },
        )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("--out must be new")
    blobs = load()
    designs = []
    for cell in ("oa-tool", "an-tool"):
        source = history(blobs, cell)
        for n in (100, 200):
            for points in (2, 3):
                designs.append(compare(cell, source.subset(n), points))
    write(
        args.out,
        dict(
            historical_commit=COMMIT,
            input_inventory_sha256=DIGEST,
            replicates_per_scenario=REPLICATES,
            designs=designs,
            scope="Exploratory resampling of 32 whole historical rounds per cell. Shared shocks "
            "can violate pair independence. Costs can exceed the synthetic comparison budget.",
        ),
    )


if __name__ == "__main__":
    main()
