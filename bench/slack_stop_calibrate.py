"""Rebalance shared corrections on the two designs with fragile individual cells.

Fitting alone uses scenario identities and paired K10 correctness to assign
measurement weights. The integer policy still uses only completed prefixes.
"""

from __future__ import annotations

from hashlib import sha256
from importlib import import_module
from typing import Any, NamedTuple

from bench.edge_stop_paths import encode_rows, margins
from bench.night_k10 import score
from bench.slack_stop_draw import VERSION as DOMAIN
from bench.slack_stop_draw import Sizes, design, plan, stream
from bench.slack_stop_model import LOOKS
from bench.slack_stop_paths import full
from bench.slack_stop_state import VERSION, Policy, build
from bench.slack_stop_train import RUN, fit_path, profile, screen, sizes, tuning, unpack
from bench.tuned.archive import dump, read
from bench.v21_compare import gate

# Eleven interaction blocks from the existing 39, each with 100 entries.
FIELDS = (2, 5, 6, 13, 22, 16, 21, 14, 25, 10, 4)
REFIT = ((100, 2), (200, 3))
SCOPE = ((100, 2), (100, 3), (200, 2), (200, 3))


class Trace(NamedTuple):
    kept: Any
    signed: Any
    active: Any
    spent: Any
    power: Any
    old: Any
    counts: Any


def capture(p: Policy) -> Trace:
    np = import_module("numpy")
    n, m = p.tasks, p.points
    if (n, m) not in REFIT:
        raise ValueError("no extra calibration for this design")
    s = Sizes("slack-redistribution/1", 4000 if n == 100 else 2400, 350, 600 if n == 100 else 900)
    rows = plan(n, m, s)
    if n == 100:
        for i in (0, 6, 24, 26, 28, 36, 29, 31):
            rows[i]["reps"] = 11200
    counts = np.asarray([r["reps"] for r in rows], np.int32)
    total = int(counts.sum())
    truth = np.repeat([r["target"] or 2 for r in rows], counts)
    kept = np.empty((len(LOOKS), total, len(FIELDS)), np.uint8)
    signed = np.empty((len(LOOKS), total), np.int16)
    active = np.zeros((len(LOOKS), total), bool)
    spent = np.empty(total, np.int16)
    power = np.empty(total, np.int8)
    old = np.zeros(total, np.int8)
    cuts = np.asarray(p.cuts)
    effects = np.asarray(p.effects)
    at = 0
    historical_count = 40 if n == 100 else 32
    if [r["layout"] == "whole_round_bootstrap" for r in rows] != [
        i < historical_count for i in range(len(rows))
    ]:
        raise ValueError("historical roster changed")
    for ordinary in (True, False):
        data = [r for r in rows if (r["layout"] == "whole_round_bootstrap") == ordinary]
        for a, b in stream(data, s):
            sl = slice(at, at + len(a))
            g = full(design(data[0]), a, b, p.config)
            signed[:, sl] = margins(g, cuts, effects)
            power[sl] = g.verdict == truth[sl]
            spent[sl] = g.launches
            if ordinary:
                old[sl] = score(design(data[0]), a, b, gate()).verdict == truth[sl]
            for j, t in enumerate(LOOKS):
                f = encode_rows(g.features[j], t)
                active[j, sl] = abs(cuts[j, f.group] - f.distance) <= 68
                kept[j, sl] = np.stack([f.effects[k] - 100 * k for k in FIELDS], 1)
            at += len(a)
    if at != total:
        raise ArithmeticError("incomplete calibration paths")
    return Trace(kept, signed, active, spent, power, old, counts)


def corrected(p: Policy, z: Any) -> Policy:
    np = import_module("numpy")
    changes = np.array(p.effects)
    if len(z) != 100 * len(FIELDS) or not np.isfinite(z).all() or abs(np.asarray(z)).max() > 14:
        raise ValueError("invalid shared correction")
    for idx, k in enumerate(FIELDS):
        changes[100 * k : 100 * k + 100] += np.rint(z[idx * 100 : idx * 100 + 100]).astype(int) * 16
    return build(p.tasks, p.points, p.config, p.cuts, tuple(changes.tolist()))


def refit(p: Policy, trace: Trace) -> dict[str, Any]:
    """Same survival gradient as the initial fit with an additional shortage term."""
    np = import_module("numpy")
    expit = import_module("scipy.special").expit
    minimize = import_module("scipy.optimize").minimize
    n = p.tasks
    kept, signed, valid, expense, power, old, counts = trace
    starts = np.cumsum(counts) - counts
    group = np.repeat(np.arange(len(counts)), counts)
    num = 40 if n == 100 else 32
    real = np.arange(len(counts)) < num
    synthetic = (np.arange(len(counts)) >= num) & (np.arange(len(counts)) < num + 91)
    k10 = np.add.reduceat(old, starts) / counts
    stages = np.asarray(LOOKS) * 2 + 1
    now = stages[:, None]
    later = np.r_[stages[1:], 41][:, None]
    extra = np.maximum(0, np.minimum(expense, later) - now).astype(np.float32)
    active = extra > 0
    marks = np.where(active, signed, 1000).astype(np.float32)
    selected = valid & active & (abs(signed) <= 52)
    positions = np.flatnonzero(selected)
    ref = np.where(real, np.minimum(0.998, k10 + 0.003), 0)
    if n == 100:
        risk, fee, reg, tau, iters = 450.0, 0.38, 0.000030, 2.3, 105
        weights = np.where(real, 1.1, np.where(synthetic, 0.12, 0.50))
        target = np.where(real, 18.9, np.where(synthetic, 17.8, 18.50))
    else:
        risk, fee, reg, tau, iters = 1200.0, 0.2, 0.0000025, 2.8, 85
        weights = np.where(real, 2.0, np.where(synthetic, 0.08, 0.55))
        target = np.where(real, 18.9, np.where(synthetic, 18.0, 18.60))
    opening = np.minimum(expense, 5)
    keys = (kept[selected] + 100 * np.arange(len(FIELDS), dtype=np.int16)).T.copy()
    width = len(FIELDS) * 100

    def objective(x: Any) -> tuple[Any, Any]:
        shift = np.zeros(len(positions), np.float32)
        for row in keys:
            shift += x[row]
        h = marks.copy()
        h.ravel()[positions] += shift
        h += 0.5
        h /= tau
        expit(h, out=h)
        survival = np.cumprod(h, axis=0)
        credit = power * survival[-1]
        rate = np.add.reduceat(credit, starts, dtype=np.float64) / counts
        tail = np.cumsum((extra * survival)[::-1], axis=0)[::-1]
        cost = np.add.reduceat(opening + tail[0], starts, dtype=np.float64) / counts
        gap = np.maximum(0, cost - target)
        shortage = np.maximum(0, ref - rate)
        value = (
            0.5 * fee * gap @ gap
            - weights @ rate
            + 0.5 * reg * x @ x
            + 0.5 * risk * shortage @ shortage
        )
        benefit = ((weights + risk * shortage) / counts)[group].astype(np.float32)
        price = ((fee * gap) / counts)[group].astype(np.float32)
        grad = (tail * price - credit * benefit) * (1 - h) / tau
        contrib = grad.ravel()[positions]
        deriv = reg * x
        for row in keys:
            deriv += np.bincount(row, weights=contrib, minlength=width)
        return value, deriv

    fit = minimize(
        objective,
        np.zeros(width),
        jac=True,
        method="L-BFGS-B",
        bounds=[(-14, 14)] * width,
        options=dict(maxiter=iters, maxcor=12, ftol=1e-8),
    )
    result = corrected(p, fit.x)
    return dict(policy=profile(result), delta=np.rint(fit.x).astype(int).tolist())


def original(n: int, m: int) -> Policy:
    candidate = read(fit_path(n, m))
    p = unpack(n, m, candidate["policy"])
    if p.config != screen(n, m) or candidate["settings"] != tuning(n, m)._asdict():
        raise ValueError("unexpected training settings")
    return p


def assemble() -> dict[str, Any]:
    profiles = {}
    settings = {}
    for n, m in SCOPE:
        key = f"{n}:{m}"
        p = original(n, m)
        if (n, m) in REFIT:
            final = read(RUN / f"balance-{n}-{m}.json")
            adjusted = corrected(p, final["delta"])
            if adjusted != unpack(n, m, final["policy"]):
                raise ValueError("unexpected rebalancing")
            p = adjusted
        profiles[key] = profile(p)
        settings[key] = sizes(n, m)[0]._asdict()
    return dict(
        version=VERSION,
        eligible_for_ci=False,
        profiles=profiles,
        development=dict(domain=DOMAIN, fit=settings, refit=REFIT),
    )


if __name__ == "__main__":
    import sys

    for arg in sys.argv[1:]:
        if arg == "--assemble":
            payload = dump(assemble())
            (RUN / "lock.json").write_bytes(payload)
            print(sha256(payload).hexdigest())
        else:
            tasks, points = map(int, arg.split(":"))
            base = original(tasks, points)
            data = refit(base, capture(base))
            (RUN / f"balance-{tasks}-{points}.json").write_bytes(dump(data))
            print(arg, data["policy"]["digest"])
