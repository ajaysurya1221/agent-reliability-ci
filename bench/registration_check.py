"""Check the actual sealed policy limits and trace the running-mean alternative.

These extra paths are a software parity check and an exploratory comparison.
They do not enter selection or confirmation. No execution of supplied code.
"""

from __future__ import annotations

import argparse
from importlib import import_module
from pathlib import Path
from typing import Any

from arci.centered import DESIGNS as REGISTERED
from arci.centered import tables
from arci.change_tuned import TunedRule, TunedState, build_rule
from arci.schema import Verdict
from bench.average_loss import RunningMean
from bench.centered_compare import stop, validate
from bench.centered_dev import panels
from bench.centered_paths import paths
from bench.centered_worlds import POWER, draw, panel_array, seed
from bench.sparse_arrays import DESIGNS
from bench.tuned.archive import digest, load_jobs, read, records, write
from bench.tuned.policies import evaluate

REPS = 64


def small_guard(root: Path) -> int:
    """Compare verdict and stop with the unchanged 20/50-task v1 archive."""
    cases = total = 0
    for job in load_jobs(root):
        scenario = job.scenario
        if scenario.family != "core" or scenario.tasks not in (20, 50):
            continue
        cases += 1
        name = "v1@20" if scenario.tasks == 20 else "v1@8"
        for i, _, sample, answers in records(root, job):
            result = evaluate(scenario, sample, {name: job.methods[name]})[name]
            if tuple(answers[name]) != result:
                raise ValueError(f"legacy decision mismatch {scenario.name} #{i}")
            total += 1
    if (cases, total) != (40, 20_000):
        raise ValueError("incomplete legacy guardrail")
    return total


def check_lock(lock: dict[str, Any]) -> None:
    validate(lock)
    for (n, m), (variant, limit) in REGISTERED.items():
        if lock["policies"][f"{n}:{m}"] != dict(
            policy_sha256=tables(n, m, variant).digest, variant=variant, stop_after=limit
        ):
            raise ValueError("registered policy differs from confirmation lock")


def trace(rule: TunedRule, a: Any, b: Any) -> tuple[tuple[int, int], tuple[int, int]]:
    state = TunedState(rule)
    research = RunningMean(len(rule.tasks), rule.margin_j // 2)
    ref = None
    alternate = None
    for old, new in zip(a, b, strict=True):
        pairs = list(zip(old.astype(int).tolist(), new.astype(int).tolist(), strict=True))
        if ref is None:
            state.step_pairs(pairs)
            if state.verdict != Verdict.INCONCLUSIVE or state.held or state.round == 20:
                sign = {Verdict.PASS: 1, Verdict.BLOCK: -1, Verdict.INCONCLUSIVE: 0}[state.verdict]
                ref = (sign, 1 + 2 * state.round)
        if alternate is None:
            p, c = research.step(pairs)
            if p or c or research.round == 20:
                alternate = (int(p) - int(c), 1 + 2 * research.round)
        if ref is not None and alternate is not None:
            return ref, alternate
    raise ValueError("incomplete trace")


def run(path: Path) -> dict[str, Any]:
    np = import_module("numpy")
    before = digest(path)
    check_lock(read(path))
    sources = panels()
    result: list[dict[str, Any]] = []
    for d in DESIGNS:
        variant, limit = REGISTERED[d.tasks, d.points]
        rule = build_rule(
            "audit", [f"t{i:03d}" for i in range(d.tasks)], 20, margin=str(d.margin), centered=True
        )
        panel = panel_array(sources[d.cell].subset(d.tasks))
        for shape, target in POWER.items():
            a, b = draw(
                d, shape, panel, np.random.default_rng(seed(d, shape, "registered-audit")), REPS
            )
            expected = stop(paths(d, variant, a, b)[0], limit)
            correct = other = cost = other_cost = 0
            for i in range(REPS):
                native, average = trace(rule, a[i], b[i])
                if native != (expected.verdict[i], expected.launches[i]):
                    raise ValueError(f"registered mismatch {d.name} {shape} #{i}")
                correct += int(native[0] == target)
                other += int(average[0] == target)
                cost += native[1]
                other_cost += average[1]
            result.append(
                dict(
                    design=d.name,
                    shape=shape,
                    reps=REPS,
                    stake=rule.stake,
                    native_correct=correct,
                    average_correct=other,
                    native_launches=cost,
                    average_launches=other_cost,
                )
            )
    if digest(path) != before:
        raise ValueError("policy lock changed")
    return dict(lock_sha256=before, cases=len(result) * REPS, matched=True, cells=result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--out", type=Path)
    group.add_argument("--small-guard", type=Path)
    args = parser.parse_args()
    if args.small_guard is not None:
        print(small_guard(args.small_guard), "legacy decisions and stops matched")
    else:
        report = run(Path(__file__).with_name("centered_lock.json"))
        write(args.out, report)
        print(report["cases"], "registered decisions and costs matched")
