"""Paired offline draws for low-disagreement research.

Each uint8 row starts with natural Apex launches, natural verdict, raw K10
verdict, then the six diagnostics in low_stats.DIAGNOSTICS order. Inapplicable
diagnostic slots duplicate raw K10. Verdict codes are BLOCK 0, INC 1, PASS 2,
ERROR 3. The remaining 12 bytes per finalist are the low_paths deadline table.
"""

from __future__ import annotations

import re
from fractions import Fraction
from functools import cache
from importlib import import_module
from typing import Any

from bench import apex_eval_paths as paths
from bench import apex_oof, apex_stop, low_k10, next_eval_paths, night_stress
from bench import night_eval_cells as core
from bench.ledger_policy import ERROR, selected
from bench.low_stats import DIAGNOSTICS
from bench.night_eval_stats import Row
from bench.sparse_arrays import Design

BATCH = 2000
HEADER = 9
DEADLINES = 12


@cache
def concentrated_rates(d: Design) -> tuple[tuple[int, ...], tuple[int, ...]]:
    """Probabilities in units of 1/10,000. Exhaust early tasks in index order."""
    pop = d.cell.removeprefix("oof-")
    if pop not in ("B", "D"):
        raise ValueError("unknown concentrated boundary population")
    base = [Fraction(str(x)) for x in apex_oof.population(pop, d.tasks)]
    remaining = d.tasks * d.margin
    new: list[Fraction] = []
    for p in base:
        loss = min(p, remaining)
        new.append(p - loss)
        remaining -= loss
    if remaining or sum(base) - sum(new) != d.tasks * d.margin:
        raise ArithmeticError("wrong concentrated boundary")

    def rates(ps: list[Fraction]) -> tuple[int, ...]:
        if any(10_000 % p.denominator for p in ps):
            raise ArithmeticError("unrepresentable boundary probability")
        return tuple(int(10_000 * p) for p in ps)

    return rates(base), rates(new)


def _concentrated(d: Design, rng: Any, size: int) -> tuple[Any, Any]:
    np = import_module("numpy")
    a, b = concentrated_rates(d)
    shape = (size, 20, d.tasks)
    old = rng.integers(10_000, size=shape, dtype=np.uint16) < np.asarray(a, dtype=np.uint16)
    new = rng.integers(10_000, size=shape, dtype=np.uint16) < np.asarray(b, dtype=np.uint16)
    return old, new


def _check(arms: tuple[Any, ...], shape: tuple[int, int, int]) -> None:
    np = import_module("numpy")
    for arm in arms:
        if type(arm) is not np.ndarray or arm.dtype != bool or arm.shape != shape:
            raise ValueError("expected plain Boolean campaign, round, task arrays")
        arm.setflags(write=False)


def _put(target: Any, table: Any) -> None:
    np = import_module("numpy")
    if type(table) is not np.ndarray or table.dtype != np.uint8 or table.shape != target.shape:
        raise ArithmeticError("invalid outcome table")
    target[:] = table


def _complete(
    spec: Row,
    d: Design,
    old: Any,
    new: Any,
    finalists: tuple[str, ...],
    rows: Any,
    audit: int,
    full: bool,
) -> None:
    legs = low_k10.score_all(spec, old, new)
    if legs:
        rows[:, 2] = legs["K10"] + 1
        for j, name in enumerate(DIAGNOSTICS, 3):
            rows[:, j] = legs[name] + 1
    else:
        if spec.get("family") == "concentrated_boundary":
            raw = low_k10.raw_only(d, old, new)
        else:
            answers, _ = next_eval_paths.score(d, old, new, (paths.K10,), full)
            raw = answers[paths.K10].verdict
        rows[:, 2:HEADER] = (raw + 1)[:, None]
    name = selected(d)
    result, checked = apex_stop.score_many(d, old, new, (name,), checks=1)[name]
    core.check_result(name, result, len(old))
    if not 1 <= checked <= len(old) or paths.replay(name, d, old[-1], new[-1]) != (
        result.verdict[-1],
        result.launches[-1],
    ):
        raise ArithmeticError("natural Apex scalar replay failed")
    rows[:, 0] = result.launches
    rows[:, 1] = result.verdict + 1
    launches, code = rows[:, 0], rows[:, 1]
    launches.setflags(write=False)
    code.setflags(write=False)
    table = import_module("bench.low_paths").complete(d, old, new, launches, code, finalists, audit)
    _put(rows[:, HEADER:], table)


def _missing(
    d: Design, old: Any, new: Any, x: Any, y: Any, finalists: tuple[str, ...], rows: Any
) -> None:
    table = import_module("bench.low_paths").missing(d, old, new, x, y, finalists)
    _put(rows[:, :2], table[:, :2])
    _put(rows[:, HEADER:], table[:, 2:])
    for i in range(len(old)):
        verdict, error = apex_oof.comparator(d, old[i], new[i], x[i], y[i])
        rows[i, 2:HEADER] = ERROR if error else verdict + 1


def generate(spec: Row, seed: str, count: int, finalists: tuple[str, ...]) -> bytes:
    """One shard, shared read-only arms, fixed draw order and checks per batch."""
    if type(seed) is not str or re.fullmatch("[0-9a-f]{64}", seed) is None:
        raise ValueError("expected a lowercase SHA-256 seed")
    if type(count) is not int or count < 1:
        raise ValueError("expected a positive campaign count")
    if (
        type(finalists) is not tuple
        or not finalists
        or any(type(k) is not str or not k for k in finalists)
        or len(set(finalists)) != len(finalists)
    ):
        raise ValueError("expected unique finalists")
    if "unit_capital" in spec or "selected" in spec:
        raise ValueError("policy overrides are not permitted")
    outside = "family" in spec
    source = "oof-" + spec["population"] if outside else spec["source"]
    d = Design(source, spec["n"], spec["m"])
    selected(d)
    if outside and spec["family"] not in (*apex_oof.FAMILIES, "concentrated_boundary"):
        raise ValueError("unknown family")
    np = import_module("numpy")
    rng = np.random.Generator(np.random.PCG64(int(seed, 16)))
    hist = (
        None if outside or spec["layout"] == "independent" else night_stress.panel(source, d.tasks)
    )
    width = HEADER + DEADLINES * len(finalists)
    tape = bytearray()
    for offset in range(0, count, BATCH):
        size = min(BATCH, count - offset)
        rows = np.empty((size, width), dtype=np.uint8)
        shape = (size, 20, d.tasks)
        if spec.get("family") == "concentrated_boundary":
            if spec["quarters"] != 4 or spec.get("target") is not None:
                raise ValueError("expected exact concentrated boundary")
            old, new = _concentrated(d, rng, size)
        elif outside:
            old, new, x, y = apex_oof.draw(spec, rng, size)
            if spec["family"] == "missing":
                _check((old, new, x, y), shape)
                _missing(d, old, new, x, y, finalists, rows)
                tape.extend(rows.tobytes())
                continue
            if x is not None or y is not None:
                raise ValueError("unexpected missing masks")
        else:
            old, new = paths.draw(spec, d, hist, rng, size)
        _check((old, new), shape)
        audit = (int(seed[:8], 16) + offset // BATCH) % DEADLINES
        full = not outside and offset == 0 and spec["full_agentstats"]
        _complete(spec, d, old, new, finalists, rows, audit, full)
        tape.extend(rows.tobytes())
    if len(tape) != count * width:
        raise ArithmeticError("incorrect tape length")
    return bytes(tape)
