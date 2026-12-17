"""Shared draws for the Apex study. No fitting, no provider access, nothing eligible for CI.

A setting is drawn exactly as in bench.slack_eval_paths.cell: the same stream function,
the same three draw calls and the same batch size, so that only the stream domain
separates this study's draws from the previous one's. Every leg scores the same
read-only arms. Two shapes exist.

candidates  K10 and every listed candidate of the design, the previous policy first,
            through one shared pass of bench.apex_stop.score_many.
selected    K10, the previous policy and the selected candidate of the design. With
            supplements also the committed-coin sums of the selected candidate, K10 at
            the registered critical values and, at 200 tasks, the selected candidate
            with both initial capitals equal to one.

Each batch keeps the installed K10 audit, each candidate's own exact checks and an
independent scalar replay of its last campaign for every policy leg.
"""

from __future__ import annotations

from collections import Counter
from functools import cache
from hashlib import sha256
from importlib import import_module
from types import ModuleType, SimpleNamespace
from typing import Any, cast

from bench import apex_supplements as extra
from bench import next_eval_paths, night_stress
from bench import night_eval_cells as core
from bench import night_eval_stats as stats
from bench import slack_eval_paths as prior
from bench.centered_confirmation import boundary
from bench.centered_worlds import Result
from bench.night_eval_stats import Row
from bench.sparse_arrays import Design
from bench.v21_worlds import generate

VERSION = "apex/1"
TUNING = "apex-tuning/3"
K10 = "K10"
BASE = "slack_stop"
FINAL = "apex"
UNIT = "apex_unit"
PHASES = ("development", "development2", "scored", "deep")
TRIALS = ("smoke", "tuning")
MODES = (*TRIALS, *PHASES)
RESERVED = (K10, FINAL, UNIT, extra.CONTRACT, extra.ORDINARY)
BATCH = prior.BATCH
INTERFACE = ("candidates", "policy", "state", "score", "score_many", "credit")
Pair = tuple[str, str]


def domain(mode: str, phase: str | None = None) -> str:
    """The stream domain. Trial modes never leave the tuning domain."""
    if mode in PHASES and phase in (None, mode):
        return f"{VERSION}/{mode}"
    if mode in TRIALS and phase in PHASES:
        return f"{TUNING}/{mode}/{phase}"
    raise ValueError("unknown mode or phase")


def shaped(phase: str) -> str:
    if phase not in PHASES:
        raise ValueError("unknown phase")
    return "candidates" if phase in ("development", "development2") else "selected"


@cache
def stop() -> ModuleType:
    module = import_module("bench.apex_stop")
    if not all(callable(getattr(module, k, None)) for k in INTERFACE):
        raise ValueError("missing candidate interface")
    return module


def stream(spec: Row, mode: str, seed: str, phase: str | None = None) -> int:
    return next_eval_paths.stream(spec, domain(mode, phase), seed)


def draw(spec: Row, d: Design, hist: Any, rng: Any, size: int) -> tuple[Any, Any]:
    """The three draw calls of the previous study, in its order."""
    if spec["study"] == "stress":
        return night_stress.draw(spec, hist, rng, size)
    if spec["shape"] == "heterogeneous":
        return boundary(d, rng, size)
    return generate(d, spec["shape"], hist, rng, size)


def replay(name: str, d: Design, a: Any, b: Any, *, unit: bool = False) -> tuple[int, int]:
    """The previous study's scalar driver on one campaign of one candidate."""

    def state(n: int, m: int) -> Any:
        if unit:
            return stop().state(n, m, name, unit_capital=True)
        return stop().state(n, m, name)

    return prior.replay(cast(ModuleType, SimpleNamespace(state=state)), d, a, b)


def lines(n: int, m: int, critical: dict[str, dict[str, float]] | None) -> dict[str, float]:
    found = None if critical is None else critical.get(f"{n}:{m}")
    if found is None:
        return {}
    if set(found) != set(extra.lines(n)):
        raise ValueError("unexpected critical values")
    return {k: float(found[k]) for k in extra.lines(n)}


def layout(
    spec: Row,
    *,
    legs: dict[str, list[str]] | None = None,
    selected: dict[str, str] | None = None,
    critical: dict[str, dict[str, float]] | None = None,
    supplements: bool = False,
) -> tuple[tuple[str, ...], tuple[str, ...], tuple[Pair, ...]]:
    """Candidates to score, every recorded leg and every recorded joint table of a row."""
    n, m = spec["n"], spec["m"]
    if (legs is None) == (selected is None):
        raise ValueError("expected either candidate lists or a selected map")
    known = stop().candidates(n, m)
    if legs is not None:
        if critical is not None or supplements:
            raise ValueError("supplements belong to the selected shape")
        names = tuple(legs[f"{n}:{m}"])
        if (
            not names
            or names[0] != BASE
            or len(set(names)) != len(names)
            or set(names) - set(known)
            or set(names) & set(RESERVED)
        ):
            raise ValueError("unregistered or duplicate candidates")
        pairs = [(c, K10) for c in names] + [(c, BASE) for c in names[1:]]
        return names, (K10, *names), tuple(pairs)
    chosen = cast(dict[str, str], selected)[f"{n}:{m}"]
    if chosen not in known:
        raise ValueError("unregistered selected candidate")
    names = (BASE,) if chosen == BASE else (BASE, chosen)
    methods = [K10, BASE, FINAL]
    pairs = [(BASE, K10), (FINAL, K10), (FINAL, BASE)]
    if supplements and n == 200:
        methods.append(UNIT)
        pairs.append((UNIT, K10))
    for line in lines(n, m, critical):
        methods.append(line)
        pairs.extend(((FINAL, line), (BASE, line)))
    return names, tuple(methods), tuple(pairs)


def keeps_scores(spec: Row) -> bool:
    """Exact-margin settings with independent task draws calibrate the matched lines."""
    return spec["target"] is None and spec["layout"] in ("independent", "taskwise")


def audits(methods: tuple[str, ...], copied: bool) -> set[str]:
    out = {k for k in methods if not extra.matched(k)} | {"K10_full"}
    return out | {"K10_copy"} if copied else out


def cell(
    spec: Row,
    *,
    mode: str,
    seed: str,
    phase: str | None = None,
    legs: dict[str, list[str]] | None = None,
    selected: dict[str, str] | None = None,
    critical: dict[str, dict[str, float]] | None = None,
    supplements: bool = False,
    scores: bool = False,
) -> Row:
    """Generate each batch once and audit each scorer on identical read-only arms."""
    np = import_module("numpy")
    d = Design(spec["source"], spec["n"], spec["m"])
    module = stop()
    names, methods, pairs = layout(
        spec, legs=legs, selected=selected, critical=critical, supplements=supplements
    )
    chosen = None if selected is None else selected[f"{d.tasks}:{d.points}"]
    levels = lines(d.tasks, d.points, critical)
    collect = scores and keeps_scores(spec)
    rng = np.random.Generator(np.random.PCG64(stream(spec, mode, seed, phase)))
    hist = None if spec["layout"] == "independent" else night_stress.panel(d.cell, d.tasks)
    totals = {k: np.zeros(3, dtype=np.int64) for k in methods}
    costs = {k: np.zeros(stats.HIST_SIZE, dtype=np.int64) for k in methods}
    joint = {p: np.zeros(9, dtype=np.int64) for p in pairs}
    draws = sha256()
    checks: Counter[str] = Counter()
    coin = extra.coin_zero() if supplements else None
    top: Any = None
    for offset in range(0, spec["reps"], BATCH):
        size = min(BATCH, spec["reps"] - offset)
        a, b = draw(spec, d, hist, rng, size)
        draws.update(np.ascontiguousarray(a | (b.astype(np.uint8) << 1)))
        full = spec["full_agentstats"] and offset == 0
        answers, found = next_eval_paths.score(d, a, b, (K10,), full)
        checks.update(found)
        for name, (answer, count) in module.score_many(d, a, b, names, checks=1).items():
            core.check_result(name, answer, size)
            if not 1 <= count <= size or replay(name, d, a[-1], b[-1]) != (
                answer.verdict[-1],
                answer.launches[-1],
            ):
                raise ArithmeticError(f"{name} scalar audit failed")
            answers[name] = answer
            if chosen is None or name == BASE:
                checks[name] += int(count)
            if name == chosen:
                checks[FINAL] += int(count)
        if chosen is not None:
            answers[FINAL] = answers[chosen]
            if coin is not None:
                credit = module.credit(d, a, b, chosen)
                extra.coin_update(coin, credit, answers[FINAL].verdict, answers[K10].verdict)
            if UNIT in methods:
                answer, count = module.score(d, a, b, chosen, checks=1, unit_capital=True)
                core.check_result(UNIT, answer, size)
                if not 1 <= count <= size or replay(chosen, d, a[-1], b[-1], unit=True) != (
                    answer.verdict[-1],
                    answer.launches[-1],
                ):
                    raise ArithmeticError("unit capital scalar audit failed")
                answers[UNIT] = answer
                checks[UNIT] += int(count)
        if levels or collect:
            parts = extra.parts(d, a, b)
            if (extra.decide(d, a, b, parts) != answers[K10].verdict).any():
                raise ArithmeticError("K10 copy differs from the K10 leg")
            checks["K10_copy"] += 1
            for line, value in levels.items():
                verdict = extra.decide(d, a, b, parts, value)
                answers[line] = Result(verdict, np.full(size, 20, dtype=np.int16))
            if collect:
                top = extra.merge(top, extra.pass_scores(d, parts), extra.keep(spec["reps"]))
        for k in methods:
            verdict, launches = answers[k]
            totals[k] += np.bincount(verdict + 1, minlength=3)
            costs[k] += np.bincount(launches.astype(np.int64), minlength=stats.HIST_SIZE)
        for c, k in pairs:
            code = 3 * (answers[c].verdict + 1) + answers[k].verdict + 1
            joint[c, k] += np.bincount(code, minlength=9)
    tables: Row = {}
    for (c, k), table in joint.items():
        tables.setdefault(c, {})[k] = table.tolist()
    row: Row = dict(
        **spec,
        draw_sha256=draws.hexdigest(),
        scalar_checks=dict(checks),
        methods={
            k: dict(zip(stats.ORDER, t.tolist(), strict=True), launch_hist=costs[k].tolist())
            for k, t in totals.items()
        },
        joint=tables,
    )
    if coin is not None:
        row["coin"] = coin
    if collect:
        row["k10_pass_scores"] = [float(v) for v in top.tolist()]
    return row


def view(row: Row, leg: str, other: str = K10) -> Row:
    """One contrast in the previous study's vocabulary, so that its analysis applies.

    The leg takes the previous study's name for its scored dispatch. A K10 line keeps
    the name K10, which fixes its launch support. A policy used as reference is named so.
    """
    fixed = other == K10 or extra.matched(other)
    name = K10 if fixed else "reference"
    audit = row["scalar_checks"]
    keys = (k for k in row if k not in ("methods", "joint", "scalar_checks", "coin"))
    return dict(
        {k: row[k] for k in keys if k != "k10_pass_scores"},
        methods={name: row["methods"][other], prior.FINAL: row["methods"][leg]},
        joint={prior.FINAL: {name: row["joint"][leg][other]}},
        scalar_checks={
            name: audit[K10] if fixed else audit[other],
            "K10_full": audit["K10_full"],
            prior.FINAL: audit[leg],
        },
    )
