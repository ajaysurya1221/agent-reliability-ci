"""Predeclared secondary Tango calibration against separate boundary streams."""

from __future__ import annotations

from importlib import import_module
from pathlib import Path
from typing import Any

from bench.centered_dev import SETS
from bench.centered_worlds import OBF, POCOCK, Result, independent, seed
from bench.sparse_arrays import Design
from bench.tuned.archive import write

CAP = 10
NOISE = (1, 6)
SIZE = 100_000
TAIL = 0.022
OUT = Path(__file__).with_suffix(".json")


def ratios(d: Design, losses: Any, gains: Any) -> Any:
    """Score relative to the published research schedule, hard cap of ten looks.

    For the alternative comparator, no early futility. The calibration
    statistic is the largest signed exceedance across any eligible look.
    """
    np = import_module("numpy")
    bands = (d.tasks, d.points) == (100, 2)
    m = float(d.margin)
    ll = losses[:, :CAP].cumsum(1)
    gg = gains[:, :CAP].cumsum(1)
    result = np.zeros(ll.shape, dtype=float)
    for t in range(2, CAP + 1):
        if (bands and t not in OBF) or (not bands and t % 2):
            continue
        n = t * d.tasks
        down, up = ll[:, t - 1], gg[:, t - 1]
        u = m * (2 * n - down + up) - down - up
        q = (np.sqrt(u * u + 8 * n * up * m * (1 - m)) - u) / (4 * n)
        z = (up - down + n * m) / np.sqrt(n * (2 * q + m * (1 - m)))
        result[:, t - 1] = z / (OBF[t] if bands else POCOCK[d.tasks, d.points])
    return result


def calibrated(d: Design, losses: Any, gains: Any, multiplier: float) -> Result:
    np = import_module("numpy")
    z = ratios(d, losses, gains)
    crosses = abs(z) >= multiplier
    when = crosses.argmax(1)
    decided = crosses.any(1)
    call = np.where(decided, np.sign(z[np.arange(len(z)), when]), 0).astype(np.int8)
    return Result(call, 2 * np.where(decided, when + 1, CAP))


def calibrate(n: int, m: int) -> dict[str, Any]:
    np = import_module("numpy")
    d = Design("independent", n, m)
    tails: dict[str, float] = {}
    for noise in NOISE:
        rng = np.random.default_rng(seed(d, str(noise), "v8-tango-calibration-01"))
        chunks = []
        for _ in range(SIZE // 2_000):
            a, b = independent(d, noise, rng, 2_000)
            loss = (a[:, :CAP] & ~b[:, :CAP]).sum(2)
            gain = (b[:, :CAP] & ~a[:, :CAP]).sum(2)
            z = ratios(d, loss, gain)
            chunks.append(np.array([z.max(1), -z.min(1)]))
        data = np.concatenate(chunks, axis=1)
        for j, s in enumerate(("PASS", "BLOCK")):
            ordered = np.sort(data[j])
            tails[f"{noise}:{s}"] = float(ordered[-1 - int(SIZE * TAIL)])
    return dict(order_statistics=tails, multiplier=float(np.nextafter(max(tails.values()), np.inf)))


if __name__ == "__main__":
    write(
        OUT,
        dict(
            cap=CAP,
            replicates=SIZE,
            tail=TAIL,
            noise=NOISE,
            design={f"{n}:{m}": calibrate(n, m) for n, m in SETS},
        ),
    )
