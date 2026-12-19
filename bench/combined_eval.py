"""Fresh four-design paired replication for the explicitly frozen dispatcher."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import partial
from pathlib import Path

from bench import combined_policy as rule
from bench import edge_eval, next_eval, next_eval_paths
from bench import night_eval as run
from bench import night_eval_stats as stats
from bench.next_summary import unpack
from bench.night_eval_stats import Row
from bench.night_summary import pack
from bench.tuned.archive import read

VERSION = "combined/1"
NAME = "combined"
COUNTS = (150000, 20000, 12000)


def register() -> Row:
    grid = next_eval.grid("post_lock", COUNTS, "all", next_eval.DESIGN_KEYS)
    p = dict(
        version=VERSION,
        eligible_for_ci=False,
        scope="Fresh draws on reused panels and synthetic laws. Research only.",
        counts=list(COUNTS),
        cells=grid,
        batch=next_eval_paths.BATCH,
        runtime=run.runtime(),
        sources=rule.sources(),
        policies=rule.decision(),
        methods=["K10", NAME],
        candidates=[NAME],
        panels={k: run.digest([v.tasks, v.rounds]) for k, v in sorted(next_eval.sources().items())},
        alpha=stats.ALPHA,
        allocation=next_eval.allocation(grid, 2, 1),
        noninferiority=stats.NI,
        mean_limit=20,
        max_launches=41,
        decision_order=list(stats.ORDER),
        streams="next_eval_paths.stream, mode combined/1 with edge_eval prefix on 100:2",
    )
    return dict(protocol=p, registration=run.digest(p))


def verify(doc: Row) -> Row:
    if run.digest(doc) != run.digest(register()):
        raise ValueError("changed study registration")
    return doc["protocol"]


def guard(p: Row) -> None:
    if (
        p["runtime"] != run.runtime()
        or p["sources"] != rule.sources()
        or p["policies"] != rule.decision()
    ):
        raise ValueError("worker differs from the registration")


def evaluate(spec: Row, *, seed: str) -> Row:
    """Use each registered scorer intact, including its scalar audits."""
    family = rule.choose(spec["n"], spec["m"]).__name__.removeprefix("bench.")
    methods = ("K10", family)
    if family == "edge_predict":
        row = edge_eval.cell(spec, mode=VERSION, seed=seed, names=methods, candidates=(family,))
    else:
        row = next_eval_paths.simulate(
            spec, mode=VERSION, seed=seed, methods=methods, candidates=(family,)
        )
    next_eval.validate(row, dict(methods=methods, candidates=[family]))
    # Both scorers independently check each batch. For next_best retain
    # only the common audit count after checking the extra replay count.
    checks = row["scalar_checks"]
    checks.pop(family + "_replay", None)
    checks[NAME] = checks.pop(family)
    for field in ("methods", "joint"):
        values = row[field]
        values[NAME] = values.pop(family)
    return row


def execute(doc: Row, seed: str, directory: Path, jobs: int, minutes: int | None = None) -> Row:
    if not 1 <= jobs <= 8 or (minutes is not None and minutes < 1):
        raise ValueError("invalid workers or time limit")
    p = verify(doc)
    key = run.checkpoint(directory, doc["registration"], seed)
    old = run.restore(directory, key, p)
    cells = p["cells"]
    work = partial(evaluate, seed=seed)
    with ProcessPoolExecutor(max_workers=jobs, initializer=guard, initargs=(p,)) as pool:
        pending = {pool.submit(work, s): i for i, s in enumerate(cells) if i not in old}
        try:
            timeout = None if minutes is None else minutes * 60
            for done, future in enumerate(as_completed(pending, timeout=timeout), 1 + len(old)):
                row = future.result()
                next_eval.validate(row, p)
                run.save(directory, pending[future], key, row)
                if done % 10 == 0 or done == len(cells):
                    print(f"Completed {done}/{len(cells)}", flush=True)
        finally:
            for future in pending:
                future.cancel()
    verify(doc)
    if key != run.checkpoint(directory, doc["registration"], seed):
        raise ValueError("changed checkpoints")
    saved = run.restore(directory, key, p)
    return next_eval.build_report(doc, seed, [saved[i] for i in range(len(cells))])


def check(report: Row) -> None:
    doc = {k: report[k] for k in ("protocol", "registration")}
    p = verify(doc)
    if not run.valid_seed(report["seed"]):
        raise ValueError("missing replication seed")
    rows = [
        {k: r[k] for k in (*s, "methods", "joint", "draw_sha256", "scalar_checks")}
        for s, r in zip(p["cells"], report["rows"], strict=True)
    ]
    if run.digest(next_eval.build_report(doc, report["seed"], rows)) != run.digest(report):
        raise ValueError("replication mismatch")


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    phase = cli.add_mutually_exclusive_group(required=True)
    phase.add_argument("--register", action="store_true")
    phase.add_argument("--registration", type=Path)
    phase.add_argument("--check", type=Path)
    cli.add_argument("--seed")
    cli.add_argument("--out", type=Path)
    cli.add_argument("--checkpoints", type=Path)
    cli.add_argument("--jobs", type=int, choices=range(1, 9), default=1)
    cli.add_argument("--minutes", type=int)
    args = cli.parse_args()
    if not args.registration and (
        args.seed is not None or args.checkpoints or args.minutes is not None
    ):
        cli.error("register without a seed, then generate a fresh seed")
    if args.check:
        if args.out:
            cli.error("verification only")
        report = unpack(args.check)
        check(report)
        print("Verified", report["report_sha256"])
        return
    if args.out is None or args.out.is_symlink() or args.out.exists():
        cli.error("expected a new output path")
    if args.register:
        doc = register()
        run.publish(args.out, doc)
        print("Registered", doc["registration"])
        return
    if (
        not args.seed
        or not args.checkpoints
        or args.out.suffix != ".gz"
        or args.out.resolve().is_relative_to(args.checkpoints.resolve())
    ):
        cli.error("use --seed, --checkpoints and a separate .json.gz output")
    try:
        report = execute(
            read(args.registration), args.seed, args.checkpoints, args.jobs, args.minutes
        )
    except TimeoutError:
        print("Paused. Resume with identical inputs.")
        raise SystemExit(75) from None
    pack(args.out, report)
    print("Scored", report["report_sha256"])


if __name__ == "__main__":
    main()
