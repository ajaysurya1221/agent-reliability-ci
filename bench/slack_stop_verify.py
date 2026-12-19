"""Read-only audit of the fast path, uncensored replay and integer policy.

All inputs are synthetic diagnostics or development draws. This command
needs the numerical validator. No score estimates or policy updates.
"""

from __future__ import annotations

from importlib import import_module
from typing import Any

from bench.edge_stop_paths import decisions
from bench.slack_stop import policy
from bench.slack_stop_draw import Sizes, plan, stream
from bench.slack_stop_paths import full, score_with
from bench.slack_stop_state import Policy
from bench.sparse_arrays import Design

AUDIT = Sizes("audit/1", 8, 3, 4)
DESIGNS = ((100, 2), (100, 3), (200, 2), (200, 3))


def special(n: int, m: int) -> tuple[Any, Any]:
    """Immediate crossings, baseline vetoes and thinned repeated changes."""
    np = import_module("numpy")
    a = np.zeros((10, 20, n), bool)
    b = a.copy()
    b[0] = True
    a[1] = True
    a[2, 2:] = b[2, 2:] = True
    a[3, :2] = b[3, :2] = True
    k = n * m // 100
    a[4:, :] = True
    b[4:, :] = True
    for i in range(4, 10):
        pos = 2 * k
        neg = 3 * k if i < 7 else 2 * k
        a[i, :, :pos] = False
        b[i, :, pos : pos + neg] = False
        b[i, i - 1, : i - 3] = False
    return a, b


def audit(p: Policy) -> dict[str, int]:
    np = import_module("numpy")
    n, m = p.tasks, p.points
    rows = plan(n, m, AUDIT)
    checks = repairs = cases = 0
    d = Design("audit", n, m)
    for a, b in (special(n, m), *stream(rows, AUDIT)):
        a.setflags(write=False)
        b.setflags(write=False)
        path = full(d, a, b, p.config)
        expected = decisions(path, np.asarray(p.cuts, np.int16), np.asarray(p.effects, np.int16))
        answer, audits = score_with(d, a, b, p, checks=len(a))
        if any(
            not np.array_equal(left, right) for left, right in zip(answer, expected, strict=True)
        ):
            raise ArithmeticError("active batch and all-way replay differ")
        if a.flags.writeable or b.flags.writeable or audits != len(a):
            raise ArithmeticError("read-only coverage failed")
        repairs += int(path.edge.sum())
        checks += audits
        cases += len(a)
    return dict(conditions=len(rows), paths=cases, exact=checks, borderline=repairs)


if __name__ == "__main__":
    for tasks, points in DESIGNS:
        print(tasks, points, audit(policy(tasks, points)), flush=True)
