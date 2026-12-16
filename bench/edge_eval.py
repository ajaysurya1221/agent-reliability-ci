"""Separate, fixed-sample 100/2 study. See EDGE_PROTOCOL.md for the decision rule."""

from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import cache, partial
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from types import ModuleType

from bench import next_eval as joint
from bench import next_eval_paths as paths
from bench import night_eval as run
from bench import night_eval_cells as core
from bench import night_eval_stats as stats
from bench import night_stress as stress
from bench.centered_confirmation import boundary
from bench.night_eval_stats import Row
from bench.sparse_arrays import Design
from bench.tuned.archive import read
from bench.v21_worlds import generate

HERE = Path(__file__).parent
VERSION = "individual-100-2/1"
NEW = ("edge_predict", "edge_stop")
INCUMBENT = paths.FINAL
CONTEST = (INCUMBENT, *NEW)
COUNTS = {"development": (20000, 10000, 10000), "scored": (300000, 50000, 50000)}


@cache
def model(name: str) -> ModuleType:
    if name not in CONTEST:
        raise ValueError("unexpected policy")
    return import_module("bench." + name)


def rank(rows: list[Row], name: str) -> Row:
    historical = [r for r in rows if r["layout"] == "whole_round_bootstrap"]

    def delta(r: Row) -> int:
        return r["metrics"][name]["correct"] - r["metrics"]["K10"]["correct"]

    n = COUNTS["development"][0]
    if any(r["reps"] != n for r in historical):
        raise ValueError("unequal screening sizes")
    gaps = sorted(delta(r) for r in historical)
    peak = max(r["metrics"][name]["mean"] for r in rows)
    if len(gaps) != 40 or len(rows) != 299 or any(r["metrics"][name]["maximum"] > 41 for r in rows):
        raise ValueError("invalid screening evidence")
    grouped = {
        k: sum(delta(r) for r in historical if r["stage"] == k)
        / (n * sum(r["stage"] == k for r in historical))
        for k in ("primary", "transfer", "challenge")
    }
    excess = max(0, peak - 19.60)
    deficit = max(0, -min(grouped.values()))
    # Keep exact ties through the group signs and the weighted sum.
    utility = (160 * gaps[0] + 20 * sum(gaps[:6]) + 3 * sum(gaps)) / (400 * n)
    return dict(
        name=name,
        peak=peak,
        grouped=grouped,
        worst=gaps[0] / n,
        bottom_six=sum(gaps[:6]) / (6 * n),
        mean=sum(gaps) / (40 * n),
        utility=utility,
        rank=[excess > 0 or deficit > 0, excess, deficit, -utility, peak, name],
    )


def selection(dev: Row) -> Row:
    if dev["protocol"]["mode"] != "development":
        raise ValueError("expected a development study")
    verify_report(dev)
    ranking = sorted([rank(dev["rows"], k) for k in CONTEST], key=lambda r: r["rank"])
    return dict(
        pick=ranking[0]["name"],
        ranking=ranking,
        seed=dev["seed"],
        report=dev["report_sha256"],
        registration=dev["registration"],
        policies=dev["protocol"]["policies"],
        eligible_for_ci=False,
    )


def provenance() -> tuple[Row, Row]:
    pins = joint.fingerprints((INCUMBENT,))
    files = {
        *HERE.glob("edge_*.py"),
        *HERE.glob("edge_*_lock.json"),
        HERE / "EDGE_PROTOCOL.md",
        HERE / "next_summary.py",
        HERE / "night_summary.py",
        HERE / "night_select.py",
    }
    for name in NEW:
        for filename in getattr(model(name), "EDGE_INPUTS", ()):
            path = core.ROOT / filename
            if path.parent.resolve() != HERE.resolve() or path.suffix not in (".py", ".json"):
                raise ValueError("invalid model input")
            files.add(path)
    for p in files:
        if p.is_symlink() or not p.is_file():
            raise ValueError("unrecognized file")
        pins["bench/" + p.name] = sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    policies = {k: model(k).policy(100, 2).digest for k in CONTEST}
    if not all(run.valid_seed(h) for h in policies.values()):
        raise ValueError("invalid policy digests")
    return dict(sorted(pins.items())), policies


def register(choice: Row | None = None) -> Row:
    mode = "development" if choice is None else "scored"
    counts = COUNTS[mode]
    plan = joint.grid("development", counts, "all", ("100:2",))
    sources, policies = provenance()
    if choice is None:
        candidates = CONTEST
        names = ("K10", *CONTEST)
    else:
        if (
            choice["eligible_for_ci"] is not False
            or choice["pick"] not in CONTEST
            or policies != choice["policies"]
        ):
            raise ValueError("invalid selected policy")
        candidates = (choice["pick"],)
        names = tuple(dict.fromkeys(("K10", INCUMBENT, *paths.REFERENCES, *candidates)))
    p = dict(
        version=VERSION,
        mode=mode,
        choice=choice,
        eligible_for_ci=False,
        scope="Exploratory 100/2 comparison on reused panels. No field or release claim.",
        counts=list(counts),
        cells=plan,
        batch=paths.BATCH,
        runtime=run.runtime(),
        sources=sources,
        policies=policies,
        methods=list(names),
        candidates=list(candidates),
        panels={k: run.digest([v.tasks, v.rounds]) for k, v in sorted(joint.sources().items())},
        alpha=stats.ALPHA,
        allocation=joint.allocation(plan, len(names), len(candidates)),
        mean_limit=20,
        max_launches=41,
        noninferiority=stats.NI,
        draws="next_eval_paths.stream with independent mode prefix individual-100-2/1",
        decision_order=list(stats.ORDER),
    )
    return dict(protocol=p, registration=run.digest(p))


def verify(doc: Row) -> Row:
    p = doc["protocol"]
    if run.digest(register(p["choice"])) != run.digest(doc):
        raise ValueError("changed study or policy")
    return p


def cell(
    spec: Row, *, mode: str, seed: str, names: tuple[str, ...], candidates: tuple[str, ...]
) -> Row:
    np = import_module("numpy")
    d = Design(spec["source"], 100, 2)
    rng = np.random.Generator(np.random.PCG64(paths.stream(spec, VERSION + "/" + mode, seed)))
    hist = None if spec["layout"] == "independent" else stress.panel(d.cell, 100)
    tables = {m: np.zeros(3, dtype=np.int64) for m in names}
    costs = {m: np.zeros(stats.HIST_SIZE, dtype=np.int64) for m in names}
    comparisons = {m: {o: np.zeros(9, dtype=np.int64) for o in names if o != m} for m in candidates}
    checks: Counter[str] = Counter()
    draws = sha256()
    for offset in range(0, spec["reps"], paths.BATCH):
        n = min(paths.BATCH, spec["reps"] - offset)
        if spec["study"] == "stress":
            a, b = stress.draw(spec, hist, rng, n)
        elif spec["shape"] == "heterogeneous":
            a, b = boundary(d, rng, n)
        else:
            a, b = generate(d, spec["shape"], hist, rng, n)
        draws.update(np.ascontiguousarray(a | (b.astype(np.uint8) << 1)))
        refs = tuple(k for k in names if k not in NEW)
        results, audits = paths.score(d, a, b, refs, spec["full_agentstats"] and offset == 0)
        checks.update(audits)
        for name in names:
            if name in NEW:
                result, checked = model(name).score(d, a, b, checks=1)
                core.check_result(name, result, n)
                if not 1 <= checked <= n:
                    raise ValueError("missing challenger checks")
                results[name] = result
                checks[name] += int(checked)
        for m, (decision, cost) in results.items():
            tables[m] += np.bincount(decision + 1, minlength=3)
            costs[m] += np.bincount(cost.astype(np.int64), minlength=stats.HIST_SIZE)
            for c in candidates:
                if c != m:
                    pairs = 3 * (results[c].verdict + 1) + decision + 1
                    comparisons[c][m] += np.bincount(pairs, minlength=9)
    return dict(
        **spec,
        draw_sha256=draws.hexdigest(),
        scalar_checks=dict(checks),
        methods={
            m: dict(zip(stats.ORDER, t.tolist(), strict=True), launch_hist=costs[m].tolist())
            for m, t in tables.items()
        },
        joint={k: {m: t.tolist() for m, t in mt.items()} for k, mt in comparisons.items()},
    )


def guard(p: Row) -> None:
    if run.runtime() != p["runtime"] or provenance() != (p["sources"], p["policies"]):
        raise ValueError("worker does not match registered environment")


def execute(
    doc: Row,
    seed: str,
    directory: Path,
    jobs: int,
    dev: Row | None = None,
    minutes: int | None = None,
) -> Row:
    p = verify(doc)
    if (dev is None) != (p["choice"] is None) or (
        dev is not None and run.digest(selection(dev)) != run.digest(p["choice"])
    ):
        raise ValueError("scoring requires the original development report and choice")
    if not 1 <= jobs <= 8 or (p["choice"] is not None and seed == p["choice"]["seed"]):
        raise ValueError("invalid workers or reused seed")
    key = run.checkpoint(directory, doc["registration"], seed)
    done = run.restore(directory, key, p)
    remaining = [i for i in range(len(p["cells"])) if i not in done]
    work = partial(
        cell,
        mode=p["mode"],
        seed=seed,
        names=tuple(p["methods"]),
        candidates=tuple(p["candidates"]),
    )
    if minutes is not None and minutes < 1:
        raise ValueError("time limit must be positive")
    timeout = None if minutes is None else 60 * minutes
    with ProcessPoolExecutor(max_workers=jobs, initializer=guard, initargs=(p,)) as pool:
        pending = {pool.submit(work, p["cells"][i]): i for i in remaining}
        try:
            for j, future in enumerate(as_completed(pending, timeout=timeout), 1):
                row = future.result()
                joint.validate(row, p)
                run.save(directory, pending[future], key, row)
                if j % 10 == 0 or j == len(pending):
                    print(f"Completed {j}/{len(pending)} cells", flush=True)
        finally:
            for future in pending:
                future.cancel()
    verify(doc)
    if run.checkpoint(directory, doc["registration"], seed) != key:
        raise ValueError("checkpoint identity changed")
    saved = run.restore(directory, key, p)
    return joint.build_report(doc, seed, [saved[i] for i in range(len(p["cells"]))])


def verify_report(report: Row) -> None:
    doc = {k: report[k] for k in ("protocol", "registration")}
    p = verify(doc)
    seed = report["seed"]
    if not run.valid_seed(seed) or (p["choice"] is not None and seed == p["choice"]["seed"]):
        raise ValueError("invalid seed")
    raw = [
        {k: r[k] for k in (*spec, "draw_sha256", "methods", "joint", "scalar_checks")}
        for spec, r in zip(p["cells"], report["rows"], strict=True)
    ]
    if run.digest(joint.build_report(doc, seed, raw)) != run.digest(report):
        raise ValueError("changed report")


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    phase = cli.add_mutually_exclusive_group(required=True)
    phase.add_argument("--register-dev", action="store_true")
    phase.add_argument("--select", type=Path)
    phase.add_argument("--registration", type=Path)
    cli.add_argument("--seed")
    cli.add_argument("--minutes", type=int)
    cli.add_argument("--development-report", type=Path)
    cli.add_argument("--jobs", type=int, default=1)
    cli.add_argument("--checkpoints", type=Path)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    if args.out.exists() or args.out.is_symlink():
        cli.error("use a new output")
    if args.registration:
        if (
            not args.seed
            or not args.checkpoints
            or args.out.resolve().is_relative_to(args.checkpoints.resolve())
        ):
            cli.error("supply the new seed and separate checkpoints")
        dev = read(args.development_report) if args.development_report else None
        try:
            result = execute(
                read(args.registration), args.seed, args.checkpoints, args.jobs, dev, args.minutes
            )
        except TimeoutError:
            print("Paused with saved checkpoints. Resume with identical inputs.")
            raise SystemExit(75) from None
        print("Report", result["report_sha256"])
    else:
        if args.seed or args.checkpoints or args.development_report or args.minutes is not None:
            cli.error("register before selecting seed")
        result = register(selection(read(args.select)) if args.select else None)
        print("Registered", result["registration"])
    run.publish(args.out, result)


if __name__ == "__main__":
    main()
