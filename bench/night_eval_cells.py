"""Deterministic, common-draw simulation batches. No release or provider commands."""

from __future__ import annotations

import re
from collections import Counter
from functools import cache
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from types import ModuleType
from typing import Any

from arci.centered import DESIGNS
from arci.schema import Verdict
from bench import night_k10, v8_paths, v21_compare
from bench.centered_compare import stop
from bench.centered_confirmation import boundary
from bench.centered_paths import paths, tables
from bench.centered_worlds import Result, panel_array, tango
from bench.night_eval_stats import HIST_SIZE, ORDER, Row, support, validate
from bench.sparse_arrays import Design
from bench.tuned.archive import dump, read
from bench.v8_calibration import calibrated
from bench.v8_compare import score_reference
from bench.v21_worlds import generate

NAMES = (
    "bench.night_stop",
    "bench.night_shrink",
    "bench.night_stake",
    "bench.night_best",
    "bench.v21",
)
REFERENCES = ("v7", "v7_20", "K10", "Tango", "Tango10", "v8", "v21")
ROOT = Path(__file__).resolve().parents[1]


@cache
def method(name: str) -> tuple[ModuleType, ModuleType]:
    module = f"bench.{name}"
    if module not in NAMES:
        raise ValueError("unsupported research method")
    policy = import_module(module)
    scoring = import_module("bench.v21_paths") if name == "v21" else policy
    for obj, attr in ((policy, "state"), (policy, "policy"), (scoring, "score")):
        if not callable(getattr(obj, attr, None)):
            raise ValueError(f"{module} missing {attr}")
    return policy, scoring


def methods(candidates: tuple[str, ...]) -> tuple[str, ...]:
    if not candidates or len(set(candidates)) != len(candidates):
        raise ValueError("expected distinct candidates")
    if any(f"bench.{name}" not in NAMES for name in candidates):
        raise ValueError("unsupported research method")
    return tuple(dict.fromkeys((*REFERENCES, *candidates)))


def policies(candidates: tuple[str, ...]) -> Row:
    result: Row = {}
    for name in sorted({"v21", *candidates}):
        algorithm, _ = method(name)
        values = {}
        for n, m in DESIGNS:
            key = f"{n}:{m}"
            value = algorithm.policy(n, m).digest
            if (
                not isinstance(value, str)
                or not re.fullmatch("[0-9a-f]{64}", value)
                or value == "0" * 64
            ):
                raise ValueError(f"invalid policy digest for {name} at {key}")
            values[key] = value
        result[name] = values
    return result


def cells(reps: int, synthetic: int) -> list[Row]:
    """Generate the exact v21 workload order, then four independent boundary cells."""
    if min(reps, synthetic) < 2:
        raise ValueError("at least two draws per cell are required")
    work = v21_compare.jobs(reps, synthetic)
    work.extend(
        v21_compare.Job(
            "heterogeneous", Design("persistent", n, m), "heterogeneous", None, synthetic
        )
        for n, m in DESIGNS
    )
    found: set[tuple[Any, ...]] = set()
    rows: list[Row] = []
    smoke = max(reps, synthetic) <= 100
    for stage, d, shape, target, size in work:
        # Full-package replication includes the slow 4000-resample reliability table.
        # Always audit the installed gate itself in every batch.
        group = (d.tasks,) if smoke else (stage, d.tasks, d.points)
        full = group not in found
        found.add(group)
        rows.append(
            dict(
                stage=stage,
                n=d.tasks,
                m=d.points,
                source=d.cell,
                shape=shape,
                reps=size,
                target=target,
                full_agentstats=full,
                layout="independent"
                if stage in ("synthetic", "heterogeneous")
                else "whole_round_bootstrap",
            )
        )
    if (
        Counter(r["stage"] for r in rows)
        != {"primary": 32, "challenge": 48, "transfer": 64, "synthetic": 360, "heterogeneous": 4}
        or len({(r["source"], r["n"], r["m"], r["shape"]) for r in rows}) != 508
    ):
        raise ValueError("the registered workload grid has changed")
    return rows


@cache
def baseline(n: int, m: int) -> tuple[Row, float]:
    key = f"{n}:{m}"
    policy = read(ROOT / "bench/centered_lock.json")["policies"][key]
    if (
        policy["variant"] != "stable"
        or policy["stop_after"] != DESIGNS[n, m][1]
        or policy["policy_sha256"] != tables(n, m, "stable").digest
    ):
        raise ValueError("historical Centered lock mismatch")
    return v21_compare.meta(key)


def exact(name: str, d: Design, old: Any, new: Any) -> tuple[int, int]:
    """Independent driver for the scalar interface supplied by each method."""
    algorithm, _ = method(name)
    state = algorithm.state(d.tasks, d.points)
    for number, (a, b) in enumerate(zip(old, new, strict=True), 1):
        state.step_pairs(list(zip(a.astype(int).tolist(), b.astype(int).tolist(), strict=True)))
        if state.round != number:
            raise ArithmeticError("scalar round count mismatch")
        if state.held or state.verdict != Verdict.INCONCLUSIVE:
            break
    return {Verdict.PASS: 1, Verdict.BLOCK: -1, Verdict.INCONCLUSIVE: 0}[
        state.verdict
    ], 1 + 2 * state.round


def check_result(name: str, result: Result, n: int) -> None:
    np = import_module("numpy")
    verdict, launches = result
    levels = support(name)
    if (
        verdict.shape != (n,)
        or launches.shape != (n,)
        or verdict.dtype.kind != "i"
        or launches.dtype.kind not in ("i", "u")
        or not np.isin(verdict, (-1, 0, 1)).all()
        or not np.isin(launches, levels).all()
    ):
        raise ValueError(f"unexpected decision, shape or launch count for {name}")


def score(
    d: Design,
    a: Any,
    b: Any,
    candidates: tuple[str, ...],
    full: bool,
) -> tuple[dict[str, Result], Counter[str]]:
    np = import_module("numpy")
    size = len(a)
    # All methods see the same draw bytes and order. A mutating consumer fails.
    for arm in (a, b):
        if arm.shape != (size, 20, d.tasks) or arm.dtype.kind != "b":
            raise ValueError("unexpected generated arms")
        arm.setflags(write=False)
    loss, gain = (a & ~b).sum(2, dtype=np.int32), (b & ~a).sum(2, dtype=np.int32)
    locked, multiplier = baseline(d.tasks, d.points)
    ref, checks = paths(d, "stable", a, b, checks=min(2, size))
    audits: Counter[str] = Counter(
        v7=checks, v7_20=checks, K10=1, K10_full=int(full), v8=1, Tango=1, Tango10=1
    )
    results: dict[str, Result] = {
        "v7": stop(ref, DESIGNS[d.tasks, d.points][1]),
        "v7_20": ref,
        "K10": night_k10.score(d, a, b, v21_compare.gate(), full=full),
        "Tango": tango(d, loss, gain),
        "Tango10": calibrated(d, loss, gain, multiplier),
        "v8": v8_paths.score(d, a, b, locked),
    }
    for name in dict.fromkeys(("v21", *candidates)):
        _, scoring = method(name)
        answer, audited = scoring.score(d, a, b, checks=min(8, size))
        if not min(8, size) <= audited <= size:
            raise ValueError(f"incorrect number of scalar checks from {name}")
        results[name] = answer
        audits[name] = int(audited)
    for name, result in results.items():
        check_result(name, result, size)
        if name in ("v7", "v7_20", "K10"):
            continue
        # Keep our independent cross-check separate from each module's own audit.
        if name in ("Tango", "Tango10"):
            expected = score_reference(d, a[-1], b[-1], None if name == "Tango" else multiplier)
        elif name == "v8":
            expected = v8_paths.exact(d, a[-1], b[-1])
        else:
            expected = exact(name, d, a[-1], b[-1])
        if expected != (result.verdict[-1], result.launches[-1]):
            raise ArithmeticError(f"{name} scalar parity failure at {d.name}")
    return results, audits


def simulate(spec: Row, *, seed: str, batch: int, candidates: tuple[str, ...]) -> Row:
    np = import_module("numpy")
    names = methods(candidates)
    d = Design(spec["source"], spec["n"], spec["m"])
    shape, size = spec["shape"], spec["reps"]
    domain = sha256(dump(["night-eval/1", seed, d.name, shape])).digest()
    rng = np.random.Generator(np.random.PCG64(int.from_bytes(domain, "big")))
    draws = sha256()
    totals = {k: np.zeros(3, dtype=np.int64) for k in names}
    costs = {k: np.zeros(HIST_SIZE, dtype=np.int64) for k in names}
    joint = {c: {k: np.zeros(9, dtype=np.int64) for k in names if k != c} for c in candidates}
    checks: Counter[str] = Counter()
    panel = None
    if spec["layout"] == "whole_round_bootstrap":
        panel = panel_array(v21_compare.sources()[d.cell].subset(d.tasks))
    for offset in range(0, size, batch):
        count = min(batch, size - offset)
        if shape == "heterogeneous":
            a, b = boundary(d, rng, count)
        else:
            a, b = generate(d, shape, panel, rng, count)
        draws.update(np.ascontiguousarray(a | (b.astype(np.uint8) << 1)))
        answers, audits = score(d, a, b, candidates, spec["full_agentstats"] and offset == 0)
        checks.update(audits)
        for k, (decision, launches) in answers.items():
            totals[k] += np.bincount(decision + 1, minlength=3)
            costs[k] += np.bincount(launches.astype(np.int64), minlength=HIST_SIZE)
            for c in candidates:
                if k != c:
                    matches = 3 * (answers[c].verdict + 1) + decision + 1
                    joint[c][k] += np.bincount(matches, minlength=9)
    raw = {
        k: {**dict(zip(ORDER, totals[k].tolist(), strict=True)), "launch_hist": costs[k].tolist()}
        for k in names
    }
    record: Row = dict(
        **spec,
        draw_sha256=draws.hexdigest(),
        scalar_checks=dict(checks),
        methods=raw,
        joint={c: {k: t.tolist() for k, t in others.items()} for c, others in joint.items()},
    )
    validate(record, names, candidates)
    return record
