"""Probe conditional independence at the boundary with and without shared waves."""

from __future__ import annotations

import argparse
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any

from arci.centered import DESIGNS
from arci.schema import Verdict
from bench.centered_confirmation import boundary, compare
from bench.sparse_arrays import Design
from bench.tuned.archive import dump, read, write
from bench.tuned.competitor import Gate
from bench.v8_paths import score
from bench.v21 import state
from bench.v21_compare import fingerprints


def report(reps: int = 4000) -> dict[str, Any]:
    np = import_module("numpy")
    gate = Gate()
    rows: list[dict[str, Any]] = []
    before = fingerprints()
    for n, m in DESIGNS:
        d = Design("stress", n, m)
        for shared in (False, True):
            seed = sha256(dump(["dependence/1", n, m, shared])).digest()
            a, b = boundary(d, np.random.default_rng(int.from_bytes(seed)), reps, shared=shared)
            results = compare(d, a, b, gate, True)
            historical = read(Path(__file__).with_name("v8_lock.json"))["policies"][f"{n}:{m}"]
            results["v8"] = score(d, a, b, historical)
            active = total = 0
            for i in range(min(reps, 128)):
                s = state(n, m)
                for x, y in zip(a[i], b[i], strict=True):
                    total += 1
                    active += any(any(s.forecast(side)[0]) for side in (0, 1))
                    s.step_pairs(
                        list(zip(x.astype(int).tolist(), y.astype(int).tolist(), strict=True))
                    )
                    if s.held or s.verdict != Verdict.INCONCLUSIVE:
                        break
            rows.append(
                dict(
                    design=d.name,
                    shared_eight=shared,
                    active_forecast_rounds=active,
                    audited_rounds=total,
                    decisions={
                        name: dict(
                            PASS=int((v == 1).sum()),
                            BLOCK=int((v == -1).sum()),
                            INC=int((v == 0).sum()),
                            mean=float(cost.mean()),
                        )
                        for name, (v, cost) in results.items()
                    },
                )
            )
    if before != fingerprints():
        raise ValueError("changed implementation")
    return dict(
        version="dependence/1",
        draws_per_cell=reps,
        rows=rows,
        eligible_for_ci=False,
        scope="Development boundary diagnostics. Shared waves violate the task contract.",
        implementation=before,
        protocol=sha256(
            Path(__file__)
            .with_name("centered_confirmation.py")
            .read_bytes()
            .replace(b"\r\n", b"\n")
        ).hexdigest(),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    dest = cli.parse_args().out
    if dest.exists():
        cli.error("choose a fresh path")
    write(dest, report())
