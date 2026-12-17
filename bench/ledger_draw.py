"""Replayable natural campaign records for the launch ledger study. Offline only.

Each row holds five bytes in order: Apex launches and verdict, slack_stop launches
and verdict, then K10 verdict (always 20 launches). Verdict bytes are BLOCK=0,
INCONCLUSIVE=1, PASS=2, ERROR=3. Keep exact pairing and draw order. Truncation
and stream ordering are subsequent operations and cannot alter any natural draw.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from importlib import import_module
from typing import Any

from arci.centered import Pair
from bench import apex_eval_paths as paths
from bench import apex_oof, apex_stop, next_eval_paths, night_stress
from bench import night_eval_cells as core
from bench.ledger_policy import ERROR, Outcome, prefix, project, selected
from bench.sparse_arrays import Design

BATCH = 2000
WIDTH = 5


def _check(arms: tuple[Any, ...], tasks: int) -> int:
    """Reject all array subclasses, especially silently imputed masked arrays."""
    np = import_module("numpy")
    for arm in arms:
        if type(arm) is not np.ndarray or arm.dtype.kind != "b":
            raise ValueError("expected plain Boolean arrays, use explicit missing masks")
    size = len(arms[0]) if arms[0].ndim else 0
    if size < 1 or any(arm.shape != (size, 20, tasks) for arm in arms):
        raise ValueError("expected campaign, 20 rounds and task dimensions")
    for arm in arms:
        arm.setflags(write=False)
    return size


def _rows(a: Any, b: Any, lost_a: Any, lost_b: Any) -> Iterator[list[Pair]]:
    for t in range(20):
        left, right = a[t].tolist(), b[t].tolist()
        if lost_a is None:
            yield [(int(x), int(y)) for x, y in zip(left, right, strict=True)]
        else:
            yield [
                (None if u else int(x), None if v else int(y))
                for x, y, u, v in zip(
                    left, right, lost_a[t].tolist(), lost_b[t].tolist(), strict=True
                )
            ]


def _audit(
    d: Design, tape: bytes, balance: int, a: Any, b: Any, lost_a: Any = None, lost_b: Any = None
) -> None:
    natural = Outcome(tape[-WIDTH], tape[1 - WIDTH])
    result = prefix(d, _rows(a, b, lost_a, lost_b), balance)
    if result != project(natural, balance):
        raise ArithmeticError("ledger decision differs from exact capped replay")


def complete(d: Design, old: Any, new: Any, *, full: bool = False, audit_balance: int = 0) -> bytes:
    """Vectorized complete arms with independent exact checks on each batch."""
    size = _check((old, new), d.tasks)
    choice = selected(d)
    names = (choice, paths.BASE)
    answers, _ = next_eval_paths.score(d, old, new, (paths.K10,), full)
    np = import_module("numpy")
    rows = np.empty((size, WIDTH), dtype=np.uint8)
    rows[:, 4] = answers[paths.K10].verdict + 1
    methods = apex_stop.score_many(d, old, new, names, checks=1)
    for j, name in enumerate(names):
        score, checks = methods[name]
        core.check_result(name, score, size)
        if not 1 <= checks <= size or paths.replay(name, d, old[-1], new[-1]) != (
            score.verdict[-1],
            score.launches[-1],
        ):
            raise ArithmeticError(f"{name} scalar replay failed")
        rows[:, 2 * j] = score.launches
        rows[:, 2 * j + 1] = score.verdict + 1
    tape = rows.tobytes()
    _audit(d, tape, audit_balance, old[-1], new[-1])
    return tape


def missing(
    d: Design, old: Any, new: Any, lost_old: Any, lost_new: Any, *, audit_balance: int = 0
) -> bytes:
    """Explicit missing outcomes go through the original exact scalar policies.

    The old summary folds errors into no decision. Keep them on tape because
    failed campaigns must not replenish the bank.
    """
    size = _check((old, new, lost_old, lost_new), d.tasks)
    names = (selected(d), paths.BASE)
    rows = bytearray()
    for i in range(size):
        one = old[i], new[i], lost_old[i], lost_new[i]
        for name in names:
            verdict, launches, error = apex_oof.walk(name, d, *one)
            rows.extend((launches, ERROR if error else verdict + 1))
        verdict, error = apex_oof.comparator(d, *one)
        rows.append(ERROR if error else verdict + 1)
    tape = bytes(rows)
    _audit(d, tape, audit_balance, old[-1], new[-1], lost_old[-1], lost_new[-1])
    return tape


def generate(spec: dict[str, Any], seed: str, count: int) -> bytes:
    """One natural tape shard. Supply a distinct 256-bit seed per study, cell and shard."""
    if type(seed) is not str or re.fullmatch("[0-9a-f]{64}", seed) is None:
        raise ValueError("expected a lowercase SHA-256 seed")
    if type(count) is not int or count < 1:
        raise ValueError("expected a positive campaign count")
    if "unit_capital" in spec or "selected" in spec:
        raise ValueError("policy overrides are not permitted")
    outside = "family" in spec
    source = "oof-" + spec["population"] if outside else spec["source"]
    d = Design(source, spec["n"], spec["m"])
    selected(d)
    np = import_module("numpy")
    rng = np.random.Generator(np.random.PCG64(int(seed, 16)))
    hist = (
        None if outside or spec["layout"] == "independent" else night_stress.panel(source, d.tasks)
    )
    result = bytearray()
    for offset in range(0, count, BATCH):
        size = min(BATCH, count - offset)
        # Exercise each distinct 19..41 outer deadline without using the outcome.
        balance = (int(seed[:8], 16) + offset // BATCH) % 22
        if outside:
            old, new, x, y = apex_oof.draw(spec, rng, size)
            if spec["family"] == "missing":
                result.extend(missing(d, old, new, x, y, audit_balance=balance))
                continue
            if x is not None or y is not None:
                raise ValueError("unexpected missing masks")
        else:
            old, new = paths.draw(spec, d, hist, rng, size)
        full = not outside and offset == 0 and spec["full_agentstats"]
        result.extend(complete(d, old, new, full=full, audit_balance=balance))
    if len(result) != count * WIDTH:
        raise ArithmeticError("incorrect tape length")
    return bytes(result)
