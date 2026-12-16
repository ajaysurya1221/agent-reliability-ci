"""Shared paired draws and independent sample checks for the next comparison."""

from __future__ import annotations

from collections import Counter
from functools import cache
from hashlib import sha256
from importlib import import_module
from types import ModuleType
from typing import Any

from arci.centered import DESIGNS
from arci.schema import Verdict
from bench import night_eval_cells as core
from bench import night_eval_stats as stats
from bench import night_k10
from bench import night_stress as stress
from bench.centered_compare import stop
from bench.centered_confirmation import boundary
from bench.centered_paths import paths
from bench.centered_worlds import Result, tango
from bench.night_eval_stats import Row
from bench.sparse_arrays import Design
from bench.tuned.archive import dump
from bench.v8_calibration import calibrated
from bench.v8_compare import score_reference
from bench.v21_compare import gate
from bench.v21_worlds import generate

VERSION = "next-eval/1"
DEVELOPMENT = ("next_predict", "next_stop")
BASE = "night_best"
FINAL = "next_best"
MODULES = (BASE, FINAL, *DEVELOPMENT)
REFERENCES = ("v7", "v7_20", "Tango", "Tango10")
BATCH = 2000


@cache
def method(name: str) -> ModuleType:
    if name not in MODULES:
        raise ValueError("unknown candidate")
    module = import_module("bench." + name)
    if not all(callable(getattr(module, k, None)) for k in ("state", "policy", "score")):
        raise ValueError("missing candidate interface")
    return module


def replay(name: str, d: Design, a: Any, b: Any) -> tuple[int, int]:
    st = method(name).state(d.tasks, d.points)
    for t, (x, y) in enumerate(zip(a, b, strict=True), 1):
        st.step_pairs(list(zip(x.astype(int).tolist(), y.astype(int).tolist(), strict=True)))
        if st.round != t:
            raise ArithmeticError("incorrect scalar round count")
        if st.held or st.verdict != Verdict.INCONCLUSIVE:
            return {Verdict.PASS: 1, Verdict.BLOCK: -1, Verdict.INCONCLUSIVE: 0}[
                st.verdict
            ], 1 + 2 * t
    raise ArithmeticError("did not stop by the registered horizon")


def score(
    d: Design, a: Any, b: Any, methods: tuple[str, ...], full: bool
) -> tuple[dict[str, Result], Counter[str]]:
    np = import_module("numpy")
    size = len(a)
    for arm in (a, b):
        if arm.shape != (size, 20, d.tasks) or arm.dtype.kind != "b":
            raise ValueError("invalid binary arms")
        arm.setflags(write=False)
    out = {"K10": night_k10.score(d, a, b, gate(), full=full)}
    checks: Counter[str] = Counter(K10=1, K10_full=int(full))
    if "v7" in methods:
        _, scale = core.baseline(d.tasks, d.points)
        ref, count = paths(d, "stable", a, b, checks=1)
        loss = (a & ~b).sum(2, dtype=np.int32)
        gain = (b & ~a).sum(2, dtype=np.int32)
        out.update(
            v7=stop(ref, DESIGNS[d.tasks, d.points][1]),
            v7_20=ref,
            Tango=tango(d, loss, gain),
            Tango10=calibrated(d, loss, gain, scale),
        )
        checks.update(v7=count, v7_20=count, Tango=1, Tango10=1)
        for key, multiplier in (("Tango", None), ("Tango10", scale)):
            if score_reference(d, a[-1], b[-1], multiplier) != (
                out[key].verdict[-1],
                out[key].launches[-1],
            ):
                raise ArithmeticError(f"{key} parity failed")
    for name in methods:
        if name in MODULES:
            result, checked = method(name).score(d, a, b, checks=1)
            if not 1 <= checked <= size or replay(name, d, a[-1], b[-1]) != (
                result.verdict[-1],
                result.launches[-1],
            ):
                raise ArithmeticError(f"{name} parity failed")
            out[name] = result
            checks[name] = int(checked)
            checks[name + "_replay"] = 1
    if set(out) != set(methods):
        raise ValueError("unexpected methods")
    for name, result in out.items():
        core.check_result(name, result, size)
    return out, checks


def stream(spec: Row, mode: str, seed: str) -> int:
    key = [VERSION, mode, seed, spec["study"], *stress.stream_key(spec)]
    return int.from_bytes(sha256(dump(key)).digest(), "big")


def simulate(
    spec: Row, *, mode: str, seed: str, methods: tuple[str, ...], candidates: tuple[str, ...]
) -> Row:
    hist = None if spec["layout"] == "independent" else stress.panel(spec["source"], spec["n"])
    return campaigns(spec, hist, mode=mode, seed=seed, methods=methods, candidates=candidates)


def campaigns(
    spec: Row,
    hist: Any,
    *,
    mode: str,
    seed: str,
    methods: tuple[str, ...],
    candidates: tuple[str, ...],
) -> Row:
    """Score a committed panel or an independent law, without resolving any panel IDs."""
    if (hist is None) != (spec["layout"] == "independent"):
        raise ValueError("panel and layout disagree")
    np = import_module("numpy")
    d = Design(spec["source"], spec["n"], spec["m"])
    rng = np.random.Generator(np.random.PCG64(stream(spec, mode, seed)))
    digest = sha256()
    totals = {k: np.zeros(3, dtype=np.int64) for k in methods}
    costs = {k: np.zeros(stats.HIST_SIZE, dtype=np.int64) for k in methods}
    joint = {c: {k: np.zeros(9, dtype=np.int64) for k in methods if k != c} for c in candidates}
    checks: Counter[str] = Counter()
    for offset in range(0, spec["reps"], BATCH):
        count = min(BATCH, spec["reps"] - offset)
        if spec["study"] == "stress":
            a, b = stress.draw(spec, hist, rng, count)
        elif spec["shape"] == "heterogeneous":
            a, b = boundary(d, rng, count)
        else:
            a, b = generate(d, spec["shape"], hist, rng, count)
        digest.update(np.ascontiguousarray(a | (b.astype(np.uint8) << 1)))
        answers, audits = score(d, a, b, methods, offset == 0 and spec["full_agentstats"])
        checks.update(audits)
        for key, (decision, launches) in answers.items():
            totals[key] += np.bincount(decision + 1, minlength=3)
            costs[key] += np.bincount(launches.astype(np.int64), minlength=stats.HIST_SIZE)
            for c in candidates:
                if c != key:
                    code = 3 * (answers[c].verdict + 1) + decision + 1
                    joint[c][key] += np.bincount(code, minlength=9)
    return dict(
        **spec,
        draw_sha256=digest.hexdigest(),
        scalar_checks=dict(checks),
        methods={
            k: dict(
                zip(stats.ORDER, totals[k].tolist(), strict=True), launch_hist=costs[k].tolist()
            )
            for k in methods
        },
        joint={c: {k: t.tolist() for k, t in match.items()} for c, match in joint.items()},
    )
