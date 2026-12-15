"""Audit the researcher's uncentered V4 budget study against the supplied results.

Run with the isolated validator and --archive pointing to the experiments ZIP.
The original experiment used approximate log wealth and did not simulate the
baseline monitor. This reproduction is separate from the registered kernel.
"""

from __future__ import annotations

import argparse
import json
from hashlib import sha256
from importlib import import_module
from math import log, sqrt
from pathlib import Path
from typing import Any
from zipfile import ZipFile

from arci import centered
from bench.tuned.archive import write
from bench.tuned_history import history, load

SOURCE = "607f74e5e9626f4b57406b82e6b4ebc83dc1710d3adf97882a480f59f695a9c5"
CONDITIONS = ("unchanged", "loss_2m", "boundary")
TARGET = "V4 calibrated 11-model ladder"


def score(losses: Any, gains: Any) -> dict[str, int | float]:
    np = import_module("numpy")
    k = len(losses)
    ref = centered.tables(100, 2, "ladder")
    p, b = np.array(ref.passing), np.array(ref.blocking)
    thresholds = np.asarray(
        [x * y for x, y in zip(centered.MODELS[:-1], centered.MODELS[1:], strict=True)]
    )
    observed_losses = np.zeros(k, dtype=np.int64)
    g = observed_losses.copy()
    wp, wb = np.zeros(k), np.zeros(k)
    active = np.ones(k, dtype=bool)
    live_p, live_b = active.copy(), active.copy()
    launches = np.ones(k, dtype=np.int32)
    passed = blocked = 0
    for t in range(20):
        xp = np.clip(np.ceil((log(40) - wp) * 32 / log(2)), 0, 320).astype(int)
        xb = np.clip(np.ceil((log(40) - wb) * 32 / log(2)), 0, 320).astype(int)
        if t:
            ix = np.searchsorted(
                thresholds * (100 * t) ** 2, ((observed_losses + g) * 1000) ** 2, side="right"
            )
            iy = np.searchsorted(thresholds * (100 * t) ** 2, (2 * g * 1000) ** 2, side="right")
        else:
            ix = iy = 7
        a = p[ix, 20 - t, xp] * live_p
        z = b[iy, 20 - t, xb] * live_b
        live_p, live_b = a > 0, z > 0
        active &= (live_p | live_b) & (live_p | (xb < 320)) & (live_b | (xp < 320))
        if t >= 6:
            active &= (4 if t >= 8 else 20) * abs(observed_losses - g - 2 * t) > (
                2 if t >= 8 else 6
            ) * t
        launches += active * 2
        loss, gain = losses[:, t], gains[:, t]
        tie = 100 - loss - gain
        for d, count in ((-1, loss), (0, tie), (1, gain)):
            wp += count * np.log1p(a * (100 * d + 2) / (64 * 98))
            wb += count * np.log1p(-z * (100 * d + 2) / (64 * 102))
        observed_losses += loss
        g += gain
        crossed_p = wp >= log(40)
        crossed_b = wb >= log(40)
        passed += int(np.sum(active & crossed_p & ~crossed_b))
        blocked += int(np.sum(active & crossed_b & ~crossed_p))
        active &= ~(crossed_p | crossed_b)
    return dict(
        n=k,
        n_pass=passed,
        n_block=blocked,
        mean_launches=float(launches.mean()),
        p95=int(np.percentile(launches, 95, method="inverted_cdf")),
    )


def counts(a: Any, b: Any) -> tuple[Any, Any]:
    np = import_module("numpy")
    return (a & ~b).sum(2, dtype=np.int64), (b & ~a).sum(2, dtype=np.int64)


def synthetic(d: int, *, exact: bool) -> dict[str, Any]:
    np = import_module("numpy")
    rng = np.random.default_rng([20261215, 10 * d])
    q = (1 + sqrt(0.5)) / 2
    flaky = round(0.4 * d)
    good = round(80 - flaky * q)
    rates = np.array([q] * flaky + [1.0] * good + [0.0] * (100 - flaky - good))
    rows = {}
    for condition, loss in zip(CONDITIONS, (0, 0.04, 0.02), strict=True):
        chunks = []
        for _ in range(5):
            a = rng.random((2000, 20, 100)) < rates
            b = rng.random(a.shape) < rates
            if loss:
                b &= rng.random(b.shape) >= loss / (rates.mean() if exact else 0.8)
            chunks.append(counts(a, b))
        rows[condition] = score(*(np.concatenate(seq) for seq in zip(*chunks, strict=True)))
    return rows


def historical(cell: str, first: int, bits: Any) -> dict[str, Any]:
    np = import_module("numpy")
    rng = np.random.default_rng([20261216, first, int(cell == "oa-tool")])
    panel = bits[:, first - 1 : first + 99]
    results = {}
    for condition, loss in zip(CONDITIONS, (0, 0.04, 0.02), strict=True):
        index = rng.integers(0, 32, size=(4000, 20)) * 2 + rng.integers(0, 2, size=(4000, 20))
        a, b = panel[index], panel[index ^ 1]
        if loss:
            b &= rng.random(b.shape) >= loss / panel.mean()
        results[condition] = score(*counts(a, b))
    return results


def audit(archive: Path) -> dict[str, Any]:
    if sha256(archive.read_bytes()).hexdigest() != SOURCE:
        raise ValueError("unexpected archive digest")
    with ZipFile(archive) as z:
        expected = json.loads(z.read("ARCI-research-experiments/budget_cost/confirm.json"))
    np = import_module("numpy")
    ref = load()
    historical_cells = {}
    for cell in ("an-tool", "oa-tool"):
        data = history(ref, cell)
        panel = np.array([[x == "1" for x in bits] for pair in data.rounds for bits in pair])
        for first in range(1, 501, 100):
            historical_cells[f"{cell}-rank{first}"] = historical(cell, first, panel)
    original = dict(
        historical=historical_cells,
        synthetic={str(d / 1000): synthetic(d, exact=False) for d in centered.MODELS},
    )
    for group, designs in original.items():
        for design, rows in designs.items():
            for condition, stats in rows.items():
                source = expected[group][design][condition][TARGET]
                for key, value in stats.items():
                    if source[key] != value:
                        raise ValueError(
                            f"{group}.{design}.{condition}.{key} {source[key]} vs {value}"
                        )
    costs = [
        r[c]["mean_launches"]
        for group in original.values()
        for r in group.values()
        for c in CONDITIONS[:2]
    ]
    return dict(
        reference=SOURCE,
        matched_cells=63,
        power_means_over_20=sum(x > 20 for x in costs),
        max_mean=max(costs),
        original=original,
        corrected_synthetic={str(d / 1000): synthetic(d, exact=True) for d in centered.MODELS},
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--archive", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    summary = audit(args.archive)
    write(args.out, summary)
    print(summary["matched_cells"], "settings matched. Largest mean", summary["max_mean"])
