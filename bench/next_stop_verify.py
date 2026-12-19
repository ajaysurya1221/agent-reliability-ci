"""Read-only complete-path verification of the selected development policy.

Replay every trajectory with exact arithmetic on a dedicated stream.
This diagnostic tests the implementation only.
"""

from __future__ import annotations

import argparse
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any

from bench import next_stop
from bench.centered_worlds import seed
from bench.next_stop_model import StakeSpec, create
from bench.next_stop_paths import aggregate, score_with
from bench.next_stop_train import draw, work
from bench.night_stop_model import LOOKS, Node
from bench.sparse_arrays import Design
from bench.tuned.archive import write

DOMAIN = "next-stop-exact-check-01"


def verify_corner_cases() -> None:
    np = import_module("numpy")
    first = np.array([[0] * 3 + [3] * 3 + [0] * 94])
    second = np.array([[2] * 3 + [1] * 3 + [0] * 94])
    pair = np.zeros((1, 100), bool)
    count = np.array([6])
    # The rate estimate discounts 8 of 12 events. A 1/3 shift discounts 4.
    # The latter residual alone crosses the six-event split.
    for amplitude in (0, 1):
        row = aggregate(100, 2, 3, first, second, 1, count, count, pair, pair, amplitude)
        if not np.all(row[4] == bool(amplitude)):
            raise ArithmeticError("amplitude override did not change residual split")
    # The first four rounds do not cross, but trigger a baseline veto.
    # A PASS crossing at the fifth round must hold before any retirement.
    active = tuple((Node(0, 0, -1, -1),) for _ in LOOKS)
    p = create(100, 2, StakeSpec(first_p=8, second_p=1000, usual_p=1000), active, 3)
    a = np.ones((1, 20, 100), bool)
    a[0, :2] = False
    result, audited = score_with(Design("veto", 100, 2), a, a, p)
    if audited != 1 or result.launches[0] != 11 or result.verdict[0] != 0:
        raise ArithmeticError("unexpected vetoed crossing")


def verify(n: int, m: int, reps: int) -> dict[str, Any]:
    np = import_module("numpy")
    tasks = work(n, m, reps, reps, reps, ("whole", "individual", "half"))
    inputs = sha256()
    decisions = sha256()
    audited = 0
    if reps < 1:
        raise ValueError("positive sample size required")
    for start in range(0, len(tasks), 32):
        group = tasks[start : start + 32]
        paired = [draw(j, np.random.default_rng(seed(j.d, j.shape, DOMAIN))) for j in group]
        a = np.concatenate([p[0] for p in paired])
        b = np.concatenate([p[1] for p in paired])
        a.setflags(write=False)
        b.setflags(write=False)
        payload = (a | (b.astype(np.uint8) << 1)).tobytes()
        # The scorer sees a fixed design and paired labels. It has no
        # access to the simulated shape or source of any particular row.
        result, count = next_stop.score(group[0].d, a, b, checks=len(a))
        if count != len(a) or payload != (a | (b.astype(np.uint8) << 1)).tobytes():
            raise ArithmeticError("audit count or input immutability failure")
        inputs.update(payload)
        decisions.update(result.verdict.astype(np.int8).tobytes())
        decisions.update(result.launches.astype(np.uint8).tobytes())
        audited += count
    return dict(
        n=n,
        m=m,
        cells=len(tasks),
        reps=reps,
        checked=audited,
        policy=next_stop.policy(n, m).digest,
        labels_sha256=inputs.hexdigest(),
        outcomes_sha256=decisions.hexdigest(),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--reps", type=int, default=2)
    args = cli.parse_args()
    verify_corner_cases()
    results = []
    for n, m in ((100, 2), (100, 3), (200, 2), (200, 3)):
        row = verify(n, m, args.reps)
        results.append(row)
        print(n, m, row["checked"], flush=True)
    if sum(r["cells"] for r in results) != 1516:
        raise ArithmeticError("unexpected diagnostic grid")
    write(
        args.out,
        dict(eligible_for_ci=False, domain=DOMAIN, lock=next_stop.FINGERPRINT, designs=results),
    )
