"""Paired development study. No scored data, registrations or live permissions."""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any

from bench import low_replay, low_study, low_train
from bench.frontier import draw, online
from bench.night_eval_stats import Row

SECTIONS = (
    "mixed",
    "single",
    "outside",
    "transfer",
    "homogeneous",
    "transition",
    "stress",
    "historical",
    "other",
    "boundary",
    "transport",
)
METHODS = ("K10", "released", "matched", "apex", "pr95", "local", "scaled", "hybrid")


def seed(*keys: object) -> int:
    raw = json.dumps(["frontier-development/1", *keys], separators=(",", ":")).encode("ascii")
    return int.from_bytes(sha256(raw).digest(), "big")


def roster(section: str) -> tuple[list[Row], int, int]:
    """Unique jobs, repetitions and number of independent banks per replicate."""
    grid = low_study.roster()
    low = grid["low"][:24]
    if section == "mixed":
        return low, 18, 1
    if section == "single":
        return low, 144, 8
    if section == "homogeneous":
        return low, 64, 24
    if section == "transition":
        other = [
            c
            for c in grid["outside"]
            if c["family"] == "loss_curve"
            and c["population"] in ("A", "C")
            and c["quarters"] in (2, 3, 5)
        ]
        return low + other + low + other, 1, 1
    if section == "transport":
        return (
            [
                dict(
                    family="transport",
                    population="C",
                    variant=variant,
                    n=n,
                    m=m,
                    ratio=r,
                    target=1 if r < 1 else -1,
                    key=f"transport/{n}/{m}/{variant}/{r}",
                )
                for n, m in low_train.DESIGNS
                for variant in ("sparse", "dispersed")
                for r in (0.55, 0.78, 1.31)
            ],
            12,
            1,
        )
    if section == "transfer":
        return (
            [
                dict(
                    family="transfer",
                    population="C",
                    n=n,
                    m=m,
                    ratio=r,
                    coupling=c,
                    target=1 if r < 1 else -1,
                    key=f"transfer/{n}/{m}/{c}/{r}",
                )
                for n, m in low_train.DESIGNS
                for c in (0.6, 0.85)
                for r in (0.47, 0.71, 0.82, 1.19, 1.33)
            ],
            8,
            1,
        )
    return grid[section], 1, 1


def _targets(section: str, cells: list[Row]) -> Any:
    np = import_module("numpy")
    return np.array(
        [
            c["target"] + 1
            if c.get("target") is not None
            and (
                section != "outside"
                or (
                    c["family"] == "loss_curve"
                    and c["population"] in ("D", "B")
                    and c["quarters"] in (2, 3, 5)
                )
            )
            else -1
            for c in cells
        ]
    )


def routes(bit: Any, order: Any, stable: Any = None, required: int = 5) -> tuple[Any, Any]:
    """Vector form of online.route. Scatter back to original positions."""
    np = import_module("numpy")
    past = np.take_along_axis(bit, order, axis=1)
    count = np.column_stack((np.zeros(len(order), np.int64), past.cumsum(1, dtype=np.int64)))
    ix = np.arange(order.shape[1])
    votes = count[:, ix] - count[:, np.maximum(ix - 16, 0)]
    warm = (ix >= 8) & (votes * 4 >= 3 * np.minimum(ix, 16))
    observed = (
        np.take_along_axis(stable, order, axis=1) if stable is not None else np.zeros_like(past)
    )
    total = np.column_stack((np.zeros(len(order), np.int64), observed.cumsum(1, dtype=np.int64)))
    stable_count = total[:, ix] - total[:, np.maximum(ix - 56, 0)]
    cold = (~warm) & ((ix < 2) | ((votes >= 2) & (stable_count >= required)))
    a, b = np.empty_like(warm), np.empty_like(cold)
    np.put_along_axis(a, order, warm, axis=1)
    np.put_along_axis(b, order, cold, axis=1)
    return a, b


def replay(tape: Any, order: Any, required: int = 5) -> tuple[dict[str, tuple[Any, Any]], Any, Any]:
    np = import_module("numpy")
    if (
        tape.shape != (*order.shape, draw.WIDTH)
        or tape.dtype != np.uint8
        or (tape[:, :, 69] > 7).any()
    ):
        raise ValueError("invalid record")

    def play(a: Any) -> tuple[Any, Any]:
        cost, code, _ = low_replay.project(a, order)
        # Separate pathwise check on the actual chronological charges.
        paid = np.take_along_axis(cost, order, axis=1).astype(np.int64)
        excess = (paid - 20).cumsum(axis=1)
        floor = np.minimum(0, np.minimum.accumulate(excess, axis=1))
        if (paid > 41).any() or (excess > 0).any() or (excess - floor > 60).any():
            raise ArithmeticError("ledger invariant")
        return cost, code

    # Validate even an arm which was never selected at this balance.
    launches = tape[:, :, 0]
    if ((launches < 3) | (launches > 41) | (launches % 2 == 0)).any() or (
        tape[:, :, 1:9] > 3
    ).any():
        raise ValueError("invalid reference tape")
    apex = tape[:, :, :2]
    t = apex[:, :, 0, None] // 2
    cap = np.arange(9, 21)
    prior = np.where(t > cap, cap * 5 + 1, t * 5 + apex[:, :, 1, None]).astype(np.uint8)
    old = tape[:, :, 9:21].copy()
    bit = old[:, :, 0] >= 128
    old[:, :, 0] &= 127
    if (bit & ((old < 10).any(2) | (apex[:, :, 0] < 5))).any():
        raise ValueError("old prefix unavailable")
    old_switch = low_replay.eligible(bit, order)
    direct = tape[:, :, 21:33]
    local = tape[:, :, 33:45]
    for arm in (direct, local, old):
        rounds, status = np.divmod(arm, 5)
        censor = (rounds == cap) & (cap < 20) if arm is old else False
        if ((rounds == 0) | (rounds > cap) | ((status == 4) & np.logical_not(censor))).any():
            raise ValueError("invalid potential outcome")
    flag = (tape[:, :, 69] & 1).astype(bool)
    failed = (tape[:, :, 69] & 2) != 0
    fallback = np.where(failed[:, :, None] & (t <= cap), t * 5 + 3, prior).astype(np.uint8)
    if (flag & ((direct < 10).any(2) | (local < 10).any(2) | (apex[:, :, 0] < 5))).any():
        raise ValueError("new prefix unavailable")
    stable = (tape[:, :, 69] & 4) != 0
    if (stable & ~flag).any():
        raise ValueError("stable prefix must be observed")
    warm, cold = routes(flag, order, stable, required)
    result = dict(
        K10=(np.full_like(bit, 20, dtype=np.uint8), tape[:, :, 2]),
        released=play(tape[:, :, 45:57]),
        matched=play(tape[:, :, 57:69]),
        apex=play(prior),
        pr95=play(np.where(old_switch[:, :, None], old, prior)),
        local=play(local),
        scaled=play(np.where(warm[:, :, None], direct, fallback)),
        hybrid=play(
            np.where(warm[:, :, None], direct, np.where(cold[:, :, None], local, fallback))
        ),
    )
    return result, warm, cold


def _report(arms: dict[str, tuple[Any, Any]], target: Any, selected: Any) -> Row:
    np = import_module("numpy")
    if not selected.any():
        return {}
    truth = target[..., selected]
    hit = {k: (code[:, selected] == truth).sum(1, dtype=np.int64) for k, (_, code) in arms.items()}
    out: Row = {}
    count = int(selected.sum()) * len(hit["hybrid"])
    for k, (paid, code) in arms.items():
        delta = hit["hybrid"] - hit[k]
        out[k] = dict(
            count=count,
            correct=int(hit[k].sum()),
            pct=round(float(hit[k].sum()) * 100 / count, 5),
            wrong=int((code[:, selected] == 2 - truth).sum()),
            errors=int((code[:, selected] == 3).sum()),
            charges=int(paid[:, selected].sum()),
            mean=round(float(paid[:, selected].mean()), 5),
            paired_sum=int(delta.sum()),
            paired_squares=int(delta @ delta),
        )
    return out


def block(section: str, cells: list[Row], tape: Any, order: Any, required: int = 5) -> Row:
    np = import_module("numpy")
    targets = _targets(section, cells)
    arms, warm, cold = replay(tape, order, required)
    reports: Row = {}
    valid = targets >= 0
    reports["all"] = _report(arms, targets, valid)
    for q in (2, 3, 5):
        mask = valid & np.array([c.get("quarters") == q for c in cells])
        if mask.any():
            reports[f"q{q}"] = _report(arms, targets, mask)
    for pop in ("D", "B"):
        for q in (2, 3, 5):
            mask = valid & np.array(
                [
                    (c.get("population"), c["n"], c["m"], c.get("quarters")) == (pop, 200, 2, q)
                    for c in cells
                ]
            )
            if mask.any():
                reports[f"{pop}200m2q{q}"] = _report(arms, targets, mask)
    if section == "transition":
        pos = np.arange(len(cells))
        for k in (0, 1, 2, 4, 8, 16):
            for label, epochs in (("quiet_to_noisy", (1, 3)), ("noisy_to_quiet", (2,))):
                mask = np.isin(pos // 24, epochs) & (pos % 24 == k)
                # Reorder both the decision and its truth before grouping by lag.
                subset = order[:, mask]
                picked = np.take_along_axis
                results = {
                    name: (picked(cost, subset, axis=1), picked(code, subset, axis=1))
                    for name, (cost, code) in arms.items()
                }
                reports[f"{label}{k}"] = _report(
                    results, targets[subset], np.ones(mask.sum(), bool)
                )
    totals: Row = {}
    for k, (paid, code) in arms.items():
        if k == "K10":
            continue
        charges = np.take_along_axis(paid, order, axis=1).astype(np.int64)
        excess = (charges - 20).cumsum(axis=1)
        window = excess - np.minimum(0, np.minimum.accumulate(excess, axis=1))
        totals[k] = dict(
            launches=int(paid.sum()),
            maximum=int(paid.max()),
            window=int(window.max()),
            prefix=int(excess.max()),
            max_cell_mean=round(float(paid.mean(0).max()), 4),
            pass_count=int((code == 2).sum()),
            block_count=int((code == 0).sum()),
        )
    by_cell = []
    stride = {"mixed": 24, "single": 3, "homogeneous": 1, "transfer": 40, "transport": 24}.get(
        section, len(cells)
    )
    for i, c in enumerate(cells[:stride]):
        positions = np.arange(i, len(cells), stride)
        key = c.get("key", str(i))
        by_cell.append(
            dict(
                key=key,
                exposures=len(order) * len(positions),
                counts={
                    k: [
                        int(cost[:, positions].sum()),
                        int((code[:, positions] == 2).sum()),
                        int((code[:, positions] == 0).sum()),
                        int((code[:, positions] == 3).sum()),
                    ]
                    for k, (cost, code) in arms.items()
                },
            )
        )
    return dict(
        scores=reports,
        accounts=totals,
        positions=by_cell,
        direct=int(warm.sum()),
        local=int(cold.sum()),
        campaigns=int(warm.size),
    )


def chronologies(
    section: str, index: int, count: int, reps: int, banks: int, width: int
) -> Iterator[tuple[Any, Any]]:
    np = import_module("numpy")
    for k, chunk in enumerate(np.split(np.arange(width), banks)):
        cols = (np.arange(reps)[:, None] * width + chunk).ravel()
        rng = np.random.default_rng(seed(index, section, "chronology", k))
        order = np.broadcast_to(np.arange(len(cols)), (count, len(cols)))
        if section == "transition":
            order = rng.permuted(order.reshape(count, 4, 24), axis=2).reshape(count, 96)
        else:
            order = rng.permuted(order, axis=1)
        yield cols, order


def experiment(
    pool: ProcessPoolExecutor,
    section: str,
    count: int,
    index: int,
    policy: online.control.Policy = online.CANDIDATE,
) -> Row:
    np = import_module("numpy")
    grid, reps, banks = roster(section)
    queue = []
    for i, spec in enumerate(grid):
        for start in range(0, reps * count, 2000):
            queue.append(
                (spec, seed(index, section, i, start), min(2000, reps * count - start), policy)
            )
    tape = np.empty((len(grid), count * reps, draw.WIDTH), np.uint8)
    h = sha256()
    for j, data in enumerate(pool.map(draw.generate, queue)):
        i, r = divmod(j, (count * reps + 1999) // 2000)
        tape[i, r * 2000 : r * 2000 + len(data)] = data
        h.update(data.tobytes())
    records = tape.transpose(1, 0, 2).reshape(count, -1, draw.WIDTH)
    results = []
    for cols, order in chronologies(section, index, count, reps, banks, len(grid)):
        actual = [grid[int(c) % len(grid)] for c in cols]
        results.append(block(section, actual, records[:, cols, :], order, policy.stable_required))
    return dict(streams=count, banks=banks, tape_sha256=h.hexdigest(), panels=results)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sections", choices=SECTIONS, nargs="+", default=["mixed"])
    parser.add_argument("--streams", type=int, default=100)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--index", type=int, default=1)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if (
        min(args.workers, args.streams) < 1
        or args.output.exists()
        or len(set(args.sections)) != len(args.sections)
    ):
        parser.error("choose positive counts, unique sections and a fresh output path")
    result: Row = dict(
        stage="development",
        qualified=False,
        index=args.index,
        policy=online.CANDIDATE._asdict(),
        studies={},
    )
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for name in args.sections:
            report = experiment(pool, name, args.streams, args.index)
            result["studies"][name] = report
            print(name, report["tape_sha256"], flush=True)
            for k, panel in enumerate(report["panels"]):
                for key in ("all", "q3", "D200m2q3", "B200m2q3", "B200m2q5"):
                    if key in panel["scores"] and panel["scores"][key]:
                        print(
                            k,
                            key,
                            " ".join(
                                f"{m}={a['pct']:.2f}/{a['mean']:.2f}"
                                for m, a in panel["scores"][key].items()
                            ),
                            flush=True,
                        )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
