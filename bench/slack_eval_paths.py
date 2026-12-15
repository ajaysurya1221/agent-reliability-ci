"""Shared draws for the four-design slack study. No fitting or provider access."""

from __future__ import annotations

from collections import Counter
from functools import cache
from hashlib import sha256
from importlib import import_module
from types import ModuleType
from typing import Any

from arci.schema import Verdict
from bench import combined_policy, next_eval_paths, night_stress
from bench import night_eval_cells as core
from bench import night_eval_stats as stats
from bench.centered_confirmation import boundary
from bench.night_eval_stats import Row
from bench.sparse_arrays import Design
from bench.v21_worlds import generate

VERSION = "slack/1"
BASE = "combined_policy"
FINAL = "slack"
NEW = ("slack_predict", "slack_stop", "slack_stake")
BATCH = next_eval_paths.BATCH


@cache
def model(name: str) -> ModuleType:
    if name not in NEW:
        raise ValueError("unknown slack challenger")
    module = import_module("bench." + name)
    if not all(callable(getattr(module, k, None)) for k in ("policy", "score", "state")):
        raise ValueError("missing candidate interface")
    return module


def resolve(name: str, n: int, m: int, selected: dict[str, str]) -> ModuleType:
    if name == FINAL:
        name = selected[f"{n}:{m}"]
    return combined_policy.choose(n, m) if name == BASE else model(name)


def replay(module: ModuleType, d: Design, a: Any, b: Any) -> tuple[int, int]:
    state = module.state(d.tasks, d.points)
    for t, (x, y) in enumerate(zip(a, b, strict=True), 1):
        state.step_pairs(list(zip(x.astype(int).tolist(), y.astype(int).tolist(), strict=True)))
        if state.round != t:
            raise ArithmeticError("scalar round count differs")
        if state.held or state.verdict != Verdict.INCONCLUSIVE:
            return {Verdict.PASS: 1, Verdict.BLOCK: -1, Verdict.INCONCLUSIVE: 0}[
                state.verdict
            ], 1 + 2 * t
    raise ArithmeticError("scalar path exceeded horizon")


def cell(
    spec: Row,
    *,
    mode: str,
    seed: str,
    candidates: tuple[str, ...],
    selected: dict[str, str],
) -> Row:
    """Generate each batch once and audit each scorer on identical read-only arms."""
    np = import_module("numpy")
    d = Design(spec["source"], spec["n"], spec["m"])
    scorers = {k: resolve(k, d.tasks, d.points, selected) for k in candidates}
    stream = next_eval_paths.stream(spec, VERSION + "/" + mode, seed)
    rng = np.random.Generator(np.random.PCG64(stream))
    hist = None if spec["layout"] == "independent" else night_stress.panel(d.cell, d.tasks)
    names = ("K10", *candidates)
    totals = {k: np.zeros(3, dtype=np.int64) for k in names}
    costs = {k: np.zeros(stats.HIST_SIZE, dtype=np.int64) for k in names}
    joint = {c: {k: np.zeros(9, dtype=np.int64) for k in names if k != c} for c in candidates}
    draws = sha256()
    checks: Counter[str] = Counter()
    for offset in range(0, spec["reps"], BATCH):
        size = min(BATCH, spec["reps"] - offset)
        if spec["study"] == "stress":
            a, b = night_stress.draw(spec, hist, rng, size)
        elif spec["shape"] == "heterogeneous":
            a, b = boundary(d, rng, size)
        else:
            a, b = generate(d, spec["shape"], hist, rng, size)
        draws.update(np.ascontiguousarray(a | (b.astype(np.uint8) << 1)))
        full = spec["full_agentstats"] and offset == 0
        answers, audits = next_eval_paths.score(d, a, b, ("K10",), full)
        checks.update(audits)
        for name, module in scorers.items():
            answer, count = module.score(d, a, b, checks=1)
            core.check_result(name, answer, size)
            if not 1 <= count <= size or replay(module, d, a[-1], b[-1]) != (
                answer.verdict[-1],
                answer.launches[-1],
            ):
                raise ArithmeticError(f"{name} scalar audit failed")
            answers[name] = answer
            checks[name] += int(count)
        for k, (verdict, launches) in answers.items():
            totals[k] += np.bincount(verdict + 1, minlength=3)
            costs[k] += np.bincount(launches.astype(np.int64), minlength=stats.HIST_SIZE)
            for c in candidates:
                if c != k:
                    code = 3 * (answers[c].verdict + 1) + verdict + 1
                    joint[c][k] += np.bincount(code, minlength=9)
    return dict(
        **spec,
        draw_sha256=draws.hexdigest(),
        scalar_checks=dict(checks),
        methods={
            k: dict(zip(stats.ORDER, t.tolist(), strict=True), launch_hist=costs[k].tolist())
            for k, t in totals.items()
        },
        joint={c: {k: v.tolist() for k, v in table.items()} for c, table in joint.items()},
    )
