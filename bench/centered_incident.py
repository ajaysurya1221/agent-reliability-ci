"""Digest-scheduled diagnostic on archived means. No claims of conditional validity."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any

from arci import change_interval, change_tuned
from arci.change_rule import digest
from arci.outcomes import rule_from_inventory
from arci.schema import Verdict
from arci.suite_schedule import arm_order
from bench.centered_dev import panels
from bench.centered_worlds import panel_array
from bench.sparse_arrays import DESIGNS, Design
from bench.tuned.archive import write
from bench.tuned.competitor import COMPARATOR, Gate
from bench.tuned.fast_validator import evaluate, reference
from bench.tuned.policies import policy
from bench.tuned.worlds import Counts, Sample
from bench.tuned_history import DIGEST, History

METHODS = ("default", "interval", "tuned", "bellman", "sparse", "centered", "centered_v2")
REPS = 500


def registration(
    d: Design, method: str, ids: list[str]
) -> tuple[str, change_tuned.TunedRule | None]:
    inventory = rule_from_inventory(ids, margin=str(d.margin), max_rounds=20)
    base = inventory.model_copy(update={"fixed_before_runs": True})
    if method == "default":
        return digest(base), None
    if method == "interval":
        interval = change_interval.build_rule(
            base.suite_id,
            base.tasks,
            20,
            block_above=str(d.margin - Fraction(1, 200)),
            pass_below=str(d.margin),
        )
        interval.check_plan()
        return interval.digest(), None
    if method not in METHODS:
        raise ValueError("unrecognized rule")
    rule = change_tuned.build_rule(
        base.suite_id,
        base.tasks,
        20,
        margin=str(d.margin),
        bellman=method == "bellman",
        sparse=method == "sparse",
        centered=method == "centered",
        centered_v2=method == "centered_v2",
    )
    rule.check_plan()
    return rule.digest(), rule


def counts(values: Any, total: int) -> dict[str, int]:
    p, b = int((values == 1).sum()), int((values == -1).sum())
    return dict(PASS=p, BLOCK=b, INC=len(values) - p - b, launches=total)


def decisions(
    d: Design, method: str, rule: change_tuned.TunedRule | None, a: Any, b: Any
) -> dict[str, int]:
    np = import_module("numpy")
    losses, gains = (a & ~b).sum(2).tolist(), (b & ~a).sum(2).tolist()
    successes = a.sum(2).tolist()
    codes = {Verdict.PASS: 1, Verdict.BLOCK: -1, Verdict.INCONCLUSIVE: 0}
    answers = []
    cost = 0
    for i in range(len(a)):
        if rule is None:
            legacy = policy("v1" if method == "default" else "v3", d.tasks, d.margin, 20)
            trace = [Counts(x, y, 0, 0, 0) for x, y in zip(losses[i], gains[i], strict=True)]
            verdict, used = legacy(trace, Sample((), ()))
            answers.append(codes[Verdict(verdict)])
            cost += 1 + 2 * used
            continue
        state = change_tuned.TunedState(rule)
        for j in range(20):
            if rule.centered:
                state.step_pairs(
                    list(
                        zip(a[i, j].astype(int).tolist(), b[i, j].astype(int).tolist(), strict=True)
                    )
                )
            else:
                state.step(losses[i][j], gains[i][j], baseline_successes=successes[i][j])
            if state.verdict != Verdict.INCONCLUSIVE or state.held:
                break
        answers.append(codes[state.verdict])
        cost += 1 + 2 * state.round
    return counts(np.array(answers), cost)


def run_design(job: tuple[Design, History]) -> tuple[str, dict[str, Any]]:
    d, panel = job
    np = import_module("numpy")
    rng = np.random.default_rng(int.from_bytes(sha256(("digest/1/" + d.name).encode()).digest()))
    indices = np.argsort(panel.tasks)
    p = panel_array(panel).mean((0, 1))[indices]
    shape = (REPS, 20, d.tasks)
    old, new = rng.random(shape) < p, rng.random(shape) < p
    thin = rng.random(shape)
    incident = rng.random((REPS, 20, 1)) < 0.20
    old_fault = incident & (rng.random(shape) < 0.4)
    new_fault = incident & (rng.random(shape) < 0.4)
    gate = Gate()
    rows: dict[str, Any] = {}
    for name in METHODS:
        fingerprint, rule = registration(d, name, sorted(panel.tasks))
        second = np.array([arm_order(fingerprint, 0, t)[1] == "candidate" for t in range(1, 21)])
        cells = {}
        for multiplier in (1, 2):
            a = old & ~(old_fault & ~second[None, :, None])
            b = new & (thin >= multiplier * float(d.margin) / float(p.mean()))
            b &= ~(new_fault & second[None, :, None])
            k = evaluate(a[:, :10], b[:, :10], d.margin)
            if k[0] != reference(gate, a[0, :10], b[0, :10], d.margin):
                raise ValueError("K10 mismatch")
            cells[f"{multiplier}m"] = dict(
                arci=decisions(d, name, rule, a, b),
                K10=counts(k, 20 * len(k)),
            )
        rows[name] = dict(digest=fingerprint, candidate_second=second.tolist(), cells=cells)
    print(d.name, flush=True)
    return d.name, rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("choose a new target")
    sources = panels()
    jobs = [(d, sources[d.cell].subset(d.tasks)) for d in DESIGNS]
    with ProcessPoolExecutor(max_workers=3) as executor:
        rows = dict(executor.map(run_design, jobs))
    write(
        args.out,
        dict(
            version="centered-digest-incident/1",
            history=DIGEST,
            comparator=COMPARATOR,
            scope="Stress counts by pre-incident loss. The second arm loses 40% of passes "
            "on 20% of rounds. Schedule-specific conditional means vary. No null claim.",
            interval="BLOCK above m minus 0.005, PASS below m",
            reps=REPS,
            designs=rows,
        ),
    )


if __name__ == "__main__":
    main()
