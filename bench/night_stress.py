"""Offline panel diagnostics for a frozen night_eval candidate.

Before seed selection, pass --register --registration MAIN.json --out STRESS.json.
Then pass --registration STRESS.json --seed HEX --jobs 7 --out REPORT.json.
Optionally pass --checkpoint NEW_DIR and repeat the command to resume.
Use the isolated validator with all three thread limits set to one.
For training only add --development to the registration command. This
uses its own stream and permits multiple candidates in the main lock.

All methods score identical draws in each cell. The different layouts share
the same marginal law for each task, but use independent simulation streams.
At the margin there is no correct directional decision. Count both tails.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor, as_completed
from fractions import Fraction
from functools import cache, partial
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from time import monotonic
from typing import Any

from bench import night_eval as run
from bench import night_eval_cells as engine
from bench import night_eval_stats as stats
from bench.centered_worlds import HORIZON, panel_array
from bench.night_eval_stats import Row
from bench.sparse_arrays import Design
from bench.tuned.archive import dump, read
from bench.v21_compare import sources

VERSION = "night-stress/1"
LAYOUTS = ("taskwise", "mixture50", "whole_round")
QUARTERS = {
    "half_m": 2,
    "near_below": 3,
    "uniform_m": 4,
    "near_above": 5,
    "swap_half_m": 2,
    "swap_near_below": 3,
    "swap_plus_m": 4,
    "swap_near_above": 5,
}
SCOPE = (
    "Exploratory simulations conditional on previously used historical panels. "
    "Intervals cover only Monte Carlo noise within this diagnostic family. "
    "Taskwise resampling imposes independence. Shared rounds can violate the "
    "task-independence guarantee. Half the rounds in mixture50 share a draw in "
    "expectation, preserving half of each pairwise cross-task covariance. "
    "No inference about field dependence, production errors, or release eligibility."
)
BATCH = 2000


def law(d: Design, shape: str, rate: Fraction, disagreement: Fraction) -> Row:
    """Exact marginal loss under each layout, after swap and independent thinning."""
    loss = QUARTERS[shape] * d.margin / 4
    # Fixed swaps of stable columns conserve b's mean and add two discordant
    # columns per pair. Arm symmetrization gives equal gains and losses before
    # thinning, so the discordance change equals p * (rate - discordance).
    swaps = 2 * d.margin * d.tasks if shape.startswith("swap_") else Fraction(0)
    before = disagreement + 2 * swaps / d.tasks
    if (
        swaps.denominator != 1
        or not loss <= rate <= 1
        or not 0 <= before <= 2 * min(rate, 1 - rate)
    ):
        raise ValueError("infeasible panel law")
    thin = loss / rate
    return dict(
        swap_pairs=int(swaps),
        thinning=[thin.numerator, thin.denominator],
        loss=str(loss),
        expected_disagreement=float(before + thin * (rate - before)),
        target=1 if loss < d.margin else -1 if loss > d.margin else None,
    )


@cache
def panel(source: str, n: int) -> Any:
    data = panel_array(sources()[source].subset(n))
    data.setflags(write=False)
    return data


def grid(main: Row, reps: int) -> list[Row]:
    # Each primary or transfer design occurs exactly once at this endpoint.
    designs = [r for r in main["cells"] if r["shape"] == "identical"]
    rows = []
    for r in designs:
        d = Design(r["source"], r["n"], r["m"])
        history = panel(d.cell, d.tasks)
        rate = Fraction(int(history.sum()), history.size)
        disagreement = Fraction(int((history[:, 0] != history[:, 1]).sum()), history.size // 2)
        stable = min(int(history.all((0, 1)).sum()), int((~history.any((0, 1))).sum()))
        for shape in QUARTERS:
            spec = law(d, shape, rate, disagreement)
            if stable < spec["swap_pairs"]:
                raise ValueError("insufficient stable tasks")
            for layout in LAYOUTS:
                rows.append(
                    dict(
                        stage=r["stage"],
                        source=d.cell,
                        n=d.tasks,
                        m=d.points,
                        shape=shape,
                        layout=layout,
                        reps=reps,
                        **spec,
                    )
                )
    if len(rows) != 576 or len({stream_key(r) for r in rows}) != len(rows):
        raise ValueError("unexpected panel grid")
    return rows


def stream_key(spec: Row) -> tuple[str, str, int, int, str, str]:
    return tuple(spec[k] for k in ("stage", "source", "n", "m", "shape", "layout"))


def draw(spec: Row, data: Any, rng: Any, size: int) -> tuple[Any, Any]:
    """The same empirical pair is always used for both arms of a given task."""
    np = import_module("numpy")
    width = spec["n"]
    layout = spec["layout"]
    if layout not in LAYOUTS or data.shape[1:] != (2, width):
        raise ValueError("unrecognized layout or mismatched panel")
    # Even/odd row indices are the two possible orientations of a historical
    # pair. A fair round-level coin selects one shared index or iid indices.
    flat = data.reshape(-1, width)
    shape = (size, HORIZON, 1 if layout == "whole_round" else width)
    idx = rng.integers(len(flat), size=shape, dtype=np.int32)
    if layout == "mixture50":
        shared = rng.integers(2, size=(size, HORIZON, 1), dtype=np.int8)
        idx = np.where(shared, idx[:, :, :1], idx)
    col = np.arange(width)
    old, new = flat[idx, col], flat[idx ^ 1, col]
    k = spec["swap_pairs"]
    if k:
        # Fix which tasks are perturbed from the historical panel alone.
        passing = np.flatnonzero(flat.all(0))[:k]
        failing = np.flatnonzero(~flat.any(0))[:k]
        if min(len(passing), len(failing)) < k:
            raise ValueError("insufficient stable tasks")
        new[:, :, passing] = False
        new[:, :, failing] = True
    num, den = spec["thinning"]
    new &= rng.integers(den, size=old.shape, dtype=np.int32) >= num
    return old, new


def simulate(spec: Row, *, seed: str, candidates: tuple[str, ...], mode: str) -> Row:
    np = import_module("numpy")
    domain = sha256(dump([VERSION, mode, seed, *stream_key(spec)])).digest()
    rng = np.random.Generator(np.random.PCG64(int.from_bytes(domain, "big")))
    d = Design(spec["source"], spec["n"], spec["m"])
    data = panel(d.cell, d.tasks)
    names = engine.methods(candidates)
    checks: Counter[str] = Counter()
    draws = sha256()
    totals = {k: np.zeros(3, dtype=np.int64) for k in names}
    costs = {k: np.zeros(stats.HIST_SIZE, dtype=np.int64) for k in names}
    joint = {c: {k: np.zeros(9, dtype=np.int64) for k in names if k != c} for c in candidates}
    for offset in range(0, spec["reps"], BATCH):
        size = min(BATCH, spec["reps"] - offset)
        a, b = draw(spec, data, rng, size)
        draws.update(np.ascontiguousarray(a | (b.astype(np.uint8) << 1)))
        answers, audits = engine.score(d, a, b, candidates, False)
        checks.update(audits)
        for k, (verdict, launches) in answers.items():
            totals[k] += np.bincount(verdict + 1, minlength=3)
            costs[k] += np.bincount(launches.astype(np.int64), minlength=stats.HIST_SIZE)
            for c in candidates:
                if k != c:
                    code = 3 * (answers[c].verdict + 1) + verdict + 1
                    joint[c][k] += np.bincount(code, minlength=9)
    raw = {
        k: {
            **dict(zip(stats.ORDER, totals[k].tolist(), strict=True)),
            "launch_hist": costs[k].tolist(),
        }
        for k in names
    }
    return dict(
        **spec,
        methods=raw,
        joint={c: {k: x.tolist() for k, x in matches.items()} for c, matches in joint.items()},
        draw_sha256=draws.hexdigest(),
        scalar_checks=dict(checks),
    )


def groups(row: Row) -> tuple[str, ...]:
    base = f"{row['stage']}/{row['layout']}"
    if row["target"] is None:
        base += "/boundary"
    return (
        base,
        f"{base}/panel/{row['source']}",
        f"{base}/design/{row['n']}:{row['m']}",
        f"{base}/endpoint/{row['shape']}",
    )


def allocation(plan: list[Row], methods: int, candidates: int = 1) -> Row:
    power = [r for r in plan if r["target"] is not None]
    categories = {k for r in power for k in groups(r)}
    sizes = dict(
        power=(len(power) + len(categories)) * (methods - 1) * candidates,
        error=(2 * len(plan) - len(power)) * methods,
        cost=2 * len(plan) * methods,
    )
    return dict(family_sizes=sizes, per_test={k: stats.ALPHA[k] / v for k, v in sizes.items()})


def registration(main: Row, reps: int, *, development: bool = False) -> Row:
    base = run.verify_registration(main)
    smoke = 2 <= reps <= 100
    if development:
        engine.methods(tuple(base["candidates"]))
        if not 2 <= reps <= 5000:
            raise ValueError("expected 2 to 5000 development draws")
    elif base["candidates"] != ["night_best"] and not (smoke and base["candidates"] == ["v21"]):
        raise ValueError("expected bench.night_best or development-only v21 smoke")
    elif not smoke and not 2000 <= reps <= 50000:
        raise ValueError("expected 2000 to 50000 draws, or 2 to 100 for smoke")
    plan = grid(base, reps)
    protocol = dict(
        version=VERSION,
        scope=SCOPE,
        eligible_for_ci=False,
        smoke=smoke,
        development=development,
        mode="training" if development else "smoke" if smoke else "post_lock",
        main=main,
        cells=plan,
        candidates=base["candidates"],
        methods=base["methods"],
        batch=BATCH,
        reps=reps,
        source=sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
        alpha=stats.ALPHA,
        allocation=allocation(plan, len(base["methods"]), len(base["candidates"])),
        rng="PCG64, SHA-256 of [version, mode, seed, stage, source, n, m, shape, layout]",
        audit=(
            "Shared draws, per-batch scalar checks, installed K10 gate and final-row "
            "replays from night_eval. Full bootstrap validation belongs to the main study."
        ),
        design=(
            "Randomly orient empirical old/new pairs. Sample independently per task or "
            "share one pair index and orientation across the round. Mixture50 chooses "
            "between these laws per round by fair coin. Swap endpoints reverse 2mn stable "
            "passes and 2mn stable failures in the candidate, fixed in panel order. "
            "Independently thin candidate successes with probability loss/base rate. "
            "Loss equals old minus new. At m, PASS and BLOCK are both counted as tails."
        ),
        intervals=(
            "Same simultaneous methods as the main protocol in a separate family. "
            "Cost limits use both directions, with the lower obtained by reflecting "
            "the launch grid. Only lower > 20 supports an overrun. Mean > 20 is empirical."
        ),
    )
    return dict(protocol=protocol, registration=run.digest(protocol))


def lower_cost(hist: list[int], name: str, alpha: float) -> float:
    levels = stats.support(name)
    reflection = levels[0] + levels[-1]
    flipped = [0] * stats.HIST_SIZE
    for i in levels:
        flipped[reflection - i] = hist[i]
    return reflection - stats.costs(flipped, name, alpha)["upper"]


def analyze(rows: list[Row], p: Row) -> Row:
    alpha = p["allocation"]["per_test"]
    candidates = tuple(p["candidates"])
    by_group: dict[str, list[Row]] = defaultdict(list)
    report: list[Row] = []
    if len(rows) != len(p["cells"]) or len({r["draw_sha256"] for r in rows}) != len(rows):
        raise ValueError("incomplete diagnostic or duplicate draw stream")
    for row, spec in zip(rows, p["cells"], strict=True):
        if any(row[k] != v for k, v in spec.items()):
            raise ValueError("wrong diagnostic cell")
        stats.validate(row, tuple(p["methods"]), candidates)
        result = row | stats.summary([row], alpha, individual=True)
        for name, metrics in result["metrics"].items():
            hist = row["methods"][name]["launch_hist"]
            lower = lower_cost(hist, name, alpha["cost"])
            metrics.update(
                lower=lower, empirical_overrun=metrics["mean"] > 20, supported_overrun=lower > 20
            )
        report.append(result)
        for key in groups(row):
            by_group[key].append(result)
    breakdown = {}
    for key, group in by_group.items():
        result = stats.summary(group, alpha, individual=False)
        for name, metrics in result["metrics"].items():
            for field in ("empirical_overrun", "supported_overrun"):
                metrics[field] = sum(r["metrics"][name][field] for r in group)
        breakdown[key] = dict(cells=len(group), reps=sum(r["reps"] for r in group), **result)

    def overview(group: list[Row], candidate: str) -> Row:
        m = [r["metrics"][candidate] for r in group]
        worst = max(group, key=lambda r: r["metrics"][candidate]["mean"])
        return dict(
            cells=len(group),
            empirical_overruns=sum(x["empirical_overrun"] for x in m),
            supported_overruns=sum(x["supported_overrun"] for x in m),
            upper_over20=sum(not x["budget_clear"] for x in m),
            worst_mean=worst["metrics"][candidate]["mean"],
            worst_cell=list(stream_key(worst)),
        )

    return dict(
        rows=report,
        breakdown=breakdown,
        overview={
            c: {k: overview([r for r in report if r["layout"] == k], c) for k in LAYOUTS}
            for c in candidates
        },
    )


def evaluate(doc: Row, seed: str, jobs: int, directory: Path | None = None) -> Row:
    if not run.valid_seed(seed) or not 1 <= jobs <= 8:
        raise ValueError("expected 64-digit nonzero hex seed and 1 to 8 jobs")
    p = doc["protocol"]
    if registration(p["main"], p["reps"], development=p["development"]) != doc:
        raise ValueError("diagnostic lock mismatch")
    records: dict[int, Row] = {}
    run_id = ""
    if directory is not None:
        run_id = run.checkpoint(directory, doc["registration"], seed)
        records = run.restore(directory, run_id, p)
    missing = [i for i in range(len(p["cells"])) if i not in records]
    start = monotonic()
    print(f"Restored {len(records)} of {len(p['cells'])} stress cells", flush=True)

    def complete(i: int, row: Row, done: int) -> None:
        stats.validate(row, tuple(p["methods"]), tuple(p["candidates"]))
        if directory is not None:
            run.save(directory, i, run_id, row)
        records[i] = row
        if done % 16 == 0 or done == len(missing):
            print(
                f"Completed {done}/{len(missing)} new cells in {monotonic() - start:.1f}s",
                flush=True,
            )

    work = partial(simulate, seed=seed, candidates=tuple(p["candidates"]), mode=p["mode"])
    if jobs == 1:
        for done, i in enumerate(missing, 1):
            complete(i, work(p["cells"][i]), done)
    elif missing:
        with ProcessPoolExecutor(
            max_workers=jobs, initializer=run.guard, initargs=(p["main"]["protocol"],)
        ) as pool:
            futures = {pool.submit(work, p["cells"][i]): i for i in missing}
            try:
                for done, future in enumerate(as_completed(futures), 1):
                    complete(futures[future], future.result(), done)
            except BaseException:
                for future in futures:
                    future.cancel()
                raise
    if registration(p["main"], p["reps"], development=p["development"]) != doc:
        raise ValueError("diagnostic lock changed during scoring")
    if directory is not None:
        if run.checkpoint(directory, doc["registration"], seed) != run_id:
            raise ValueError("diagnostic checkpoint changed during scoring")
        records = run.restore(directory, run_id, p)
    rows = [records[i] for i in range(len(p["cells"]))]
    report = dict(
        **doc,
        seed=seed,
        scope=SCOPE,
        eligible_for_ci=False,
        draws=sum(r["reps"] for r in rows),
        **analyze(rows, p),
    )
    return dict(**report, report_sha256=run.digest(report))


def main(argv: Sequence[str] | None = None) -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--register", action="store_true")
    cli.add_argument("--development", action="store_true")
    cli.add_argument("--registration", type=Path, required=True)
    cli.add_argument("--seed")
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--jobs", type=int, default=1)
    cli.add_argument("--reps", type=int)
    cli.add_argument("--checkpoint", type=Path)
    args = cli.parse_args(argv)
    if args.out.exists() or args.out.is_symlink():
        cli.error("use a fresh destination")
    try:
        if args.register:
            if args.seed is not None or args.checkpoint is not None:
                cli.error("register before selecting a seed")
            count = (500 if args.development else 2000) if args.reps is None else args.reps
            out = registration(read(args.registration), count, development=args.development)
            run.publish(args.out, out)
            print("Registered", out["registration"])
        else:
            if not args.seed or args.reps is not None or args.development:
                cli.error("supply the main study seed and take draw counts from the lock")
            if args.checkpoint and args.out.resolve().is_relative_to(args.checkpoint.resolve()):
                cli.error("keep the final report outside the checkpoint directory")
            out = evaluate(read(args.registration), args.seed, args.jobs, args.checkpoint)
            run.publish(args.out, out)
            print(json.dumps(out["overview"], sort_keys=True))
            print("Report", out["report_sha256"])
        return 0
    except (ValueError, KeyError, OSError, ArithmeticError, ImportError, TypeError) as exc:
        print(f"Diagnostic refused. {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
