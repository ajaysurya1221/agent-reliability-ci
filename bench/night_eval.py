"""Offline paired simulator. Freeze a registration before selecting the seed.

Register with --register --candidate bench.night_best --reps 50000
--synthetic 30000 --out registration.json. Then pass --registration
registration.json --seed HEX --jobs 7 --checkpoint NEW_DIR --out report.json.
Rerun the identical second command to resume, optionally changing worker count.
Use the isolated validator and set BLAS and OpenMP thread limits to one.

A registration digest alone proves neither chronology nor seed independence.
All panels here have been seen in development. No CI eligibility is possible.
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import sys
from collections import Counter
from collections.abc import Iterable, Sequence
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import partial
from hashlib import sha256
from importlib import import_module
from importlib.metadata import version
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import monotonic
from typing import Any

from bench import night_eval_cells as runner
from bench import night_eval_stats as stats
from bench.centered_rebuild import THREADS, environment
from bench.tuned.archive import dump, read
from bench.v21_compare import sources

ROOT = runner.ROOT
VERSION = "night-eval/1"
DEFAULT_BATCH = 2000
SCOPE = (
    "Offline development simulation on previously used panels and synthetic laws. "
    "Common draws for every method. Bounds cover Monte Carlo noise conditional on "
    "the registered simulation law. Whole-round bootstraps can violate conditional "
    "task independence. No field, causality, independence or release claim."
)
Row = dict[str, Any]


def digest(value: object) -> str:
    return sha256(dump(value)).hexdigest()


def valid_seed(value: str) -> bool:
    return bool(re.fullmatch("[0-9a-f]{64}", value)) and value != "0" * 64


def local_dependencies(path: Path) -> Iterable[str]:
    """Imported local modules only. A data file must be listed separately."""
    tree = ast.parse(path.read_bytes())
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            if node.module in ("bench", "arci", "bench.tuned"):
                yield from (node.module + "." + a.name for a in node.names)
            else:
                yield node.module
        elif isinstance(node, ast.Import):
            yield from (a.name for a in node.names)
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "import_module"
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            yield node.args[0].value


def fingerprints(candidates: tuple[str, ...]) -> dict[str, str]:
    runner.methods(candidates)
    files = {
        "bench/centered_environment.json",
        "bench/sparse_clinc_panel.json",
        "bench/v8_calibration.json",
        "bench/v8_lock.json",
        "bench/centered_lock.json",
    }
    todo = ["bench.night_eval", "arci._v8_tables", "bench.v21", "bench.v21_paths"]
    for name in candidates:
        todo.append("bench." + name)
        for f in getattr(runner.method(name)[0], "NIGHT_INPUTS", ()):
            if not isinstance(f, str) or not re.fullmatch(r"bench/night_[a-z0-9_]+\.(json|py)", f):
                raise ValueError("unexpected candidate input")
            files.add(f)
    seen: set[str] = set()
    while todo:
        module = todo.pop()
        if module in seen or not re.fullmatch(r"(?:bench|arci)(?:\.[_a-zA-Z0-9]+)+", module):
            continue
        seen.add(module)
        f = ("src/" if module.startswith("arci.") else "") + module.replace(".", "/") + ".py"
        path = ROOT / f
        if not path.is_file():
            continue
        if "tuned_live" in f or path.is_symlink():
            raise ValueError("unsupported research dependency")
        files.add(f)
        todo.extend(local_dependencies(path))
    for f in ("src/arci/__init__.py", "bench/__init__.py", "bench/tuned/__init__.py"):
        if (ROOT / f).is_file():
            files.add(f)
    return {
        f: sha256((ROOT / f).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        for f in sorted(files)
    }


def runtime() -> Row:
    if any(os.environ.get(k) != "1" for k in THREADS):
        raise ValueError("set OPENBLAS_NUM_THREADS, OMP_NUM_THREADS and MKL_NUM_THREADS to 1")
    env = environment()
    if env != read(ROOT / "bench/centered_environment.json"):
        raise ValueError("use the registered isolated validator")
    location = import_module("agentstats").__file__
    if location is None:
        raise ValueError("missing installed comparator path")
    package = Path(location).parent
    # Bind code bytes as well as the package version. Do not publish host paths.
    return {
        **env,
        "pydantic": version("pydantic"),
        "threads": dict.fromkeys(THREADS, 1),
        "agentstats_sources": digest(
            {
                p.relative_to(package).as_posix(): sha256(p.read_bytes()).hexdigest()
                for p in sorted(package.rglob("*.py"))
            }
        ),
    }


def registration(
    candidates: tuple[str, ...], reps: int, synthetic: int, batch: int = DEFAULT_BATCH
) -> Row:
    names = runner.methods(candidates)
    if not 1 <= batch <= 4096:
        raise ValueError("expected a batch size from 1 to 4096")
    runtime_info = runtime()
    grid = runner.cells(reps, synthetic)
    pins = runner.policies(candidates)
    panels = {name: digest([p.tasks, p.rounds]) for name, p in sorted(sources().items())}
    protocol: Row = dict(
        version=VERSION,
        scope=SCOPE,
        eligible_for_ci=False,
        smoke=max(reps, synthetic) <= 100,
        methods=list(names),
        candidates=list(candidates),
        reps=reps,
        synthetic=synthetic,
        batch=batch,
        cells=grid,
        sources=fingerprints(candidates),
        panels=panels,
        policies=pins,
        runtime=runtime_info,
        rng="PCG64 seeded by SHA-256 of canonical [version, seed, design, shape]",
        decision_order=list(stats.ORDER),
        alpha=stats.ALPHA,
        allocation=stats.allocation(grid, len(names), len(candidates)),
        noninferiority=stats.NI,
        mean_limit=20,
        max_launches=41,
        audit=(
            "Per batch: all scalar ambiguity fallbacks, two v7 samples, one K10, one v8, "
            "one per Tango method, eight per candidate and independent final-row replay. "
            "The complete agentstats reliability bootstrap is checked on the cells "
            "flagged full_agentstats."
        ),
        intervals=(
            "Bonferroni simultaneous one-sided limits. Per cell take the tightest "
            "of Hoeffding, empirical Bernstein and exact-binomial tail sums for "
            "cost (equal thirds), and the tighter of Hoeffding and empirical "
            "Bernstein for paired lower limits (equal halves). Independent draws "
            "within cells. Exact Clopper-Pearson directional error upper limits. "
            "Grouped power uses Hoeffding and weights by simulation count."
        ),
    )
    return dict(protocol=protocol, registration=digest(protocol))


def verify_registration(doc: Row) -> Row:
    if set(doc) != {"protocol", "registration"} or digest(doc["protocol"]) != doc["registration"]:
        raise ValueError("invalid registration digest")
    p = doc["protocol"]
    current = registration(tuple(p["candidates"]), p["reps"], p["synthetic"], p["batch"])
    if current != doc:
        raise ValueError("registration differs from local sources, policies, or environment")
    return p


def publish(path: Path, value: object) -> None:
    """Publish a complete file exactly once, including after interrupted workers."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False, prefix=".staging-") as stream:
        pending = Path(stream.name)
        try:
            stream.write(dump(value) + b"\n")
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            pending.unlink(missing_ok=True)
            raise
    try:
        os.link(pending, path)
    finally:
        pending.unlink(missing_ok=True)


def checkpoint(path: Path, registration_sha256: str, seed: str) -> str:
    if not valid_seed(seed):
        raise ValueError("seed must be 64 lowercase hex digits, nonzero")
    identity = dict(version=VERSION, registration=registration_sha256, seed=seed)
    path.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise ValueError("expected a private local checkpoint directory")
    anchor = path / "run.json"
    if not anchor.exists():
        if any(not p.name.startswith(".staging-") for p in path.iterdir()):
            raise ValueError("unrecognized checkpoint directory")
        publish(anchor, identity)
    if anchor.is_symlink() or anchor.read_bytes() != dump(identity) + b"\n":
        raise ValueError("checkpoint belongs to a different registration or seed")
    return digest(identity)


def save(directory: Path, index: int, run_id: str, row: Row) -> None:
    body = dict(run=run_id, index=index, row=row)
    publish(directory / f"cell-{index:04d}.json", dict(**body, sha256=digest(body)))


def restore(directory: Path, run_id: str, p: Row) -> dict[int, Row]:
    restored: dict[int, Row] = {}
    for path in directory.iterdir():
        if path.name == "run.json" or path.name.startswith(".staging-"):
            continue
        match = re.fullmatch(r"cell-([0-9]{4})\.json", path.name)
        if path.is_symlink() or match is None:
            raise ValueError("invalid checkpoint inventory")
        i = int(match[1])
        if i >= len(p["cells"]) or i in restored:
            raise ValueError("duplicate or unknown checkpoint index")
        artifact = read(path)
        row = artifact["row"]
        body = dict(run=run_id, index=i, row=row)
        if artifact != dict(**body, sha256=digest(body)) or any(
            row[k] != v for k, v in p["cells"][i].items()
        ):
            raise ValueError("modified or mismatched checkpoint")
        stats.validate(row, tuple(p["methods"]), tuple(p["candidates"]))
        restored[i] = row
    return restored


def guard(protocol: Row) -> None:
    """Recheck worker imports and reject changes during long runs."""
    selected = tuple(protocol["candidates"])
    if (
        runtime() != protocol["runtime"]
        or fingerprints(selected) != protocol["sources"]
        or runner.policies(selected) != protocol["policies"]
    ):
        raise ValueError("environment, sources or policy changed during run")


def evaluate(doc: Row, seed: str, directory: Path, jobs: int) -> Row:
    if not 1 <= jobs <= 8 or not valid_seed(seed):
        raise ValueError("one to eight workers and a 64-digit nonzero hex seed required")
    p = verify_registration(doc)
    run_id = checkpoint(directory, doc["registration"], seed)
    previous = restore(directory, run_id, p)
    start = monotonic()
    missing = [i for i in range(len(p["cells"])) if i not in previous]
    print(f"Restored {len(previous)} of {len(p['cells'])} cells", flush=True)
    worker = partial(
        runner.simulate, seed=seed, batch=p["batch"], candidates=tuple(p["candidates"])
    )

    def complete(i: int, row: Row, done: int) -> None:
        save(directory, i, run_id, row)
        if done % 20 == 0 or done == len(missing):
            print(
                f"Completed {done}/{len(missing)} new cells in {monotonic() - start:.1f}s",
                flush=True,
            )

    if jobs == 1:
        for done, i in enumerate(missing, 1):
            complete(i, worker(p["cells"][i]), done)
    elif missing:
        with ProcessPoolExecutor(max_workers=jobs, initializer=guard, initargs=(p,)) as pool:
            futures = {pool.submit(worker, p["cells"][i]): i for i in missing}
            try:
                for done, future in enumerate(as_completed(futures), 1):
                    complete(futures[future], future.result(), done)
            except BaseException:
                for future in futures:
                    future.cancel()
                raise

    guard(p)
    if checkpoint(directory, doc["registration"], seed) != run_id:
        raise ValueError("study anchor changed during scoring")
    all_rows = restore(directory, run_id, p)
    if len(all_rows) != len(p["cells"]):
        raise ValueError("incomplete registered grid")
    ordered = [all_rows[i] for i in range(len(p["cells"]))]
    analyzed = stats.analyze(ordered, p)
    checks: Counter[str] = Counter()
    for raw in ordered:
        checks.update(raw["scalar_checks"])
    overview = {}
    for name in p["candidates"]:
        metrics = [r["metrics"][name] for r in analyzed["rows"]]
        overview[name] = dict(
            mean_over20=sum(x["mean"] > 20 for x in metrics),
            cost_upper_over20=sum(not x["budget_clear"] for x in metrics),
            max_launches=max(x["maximum"] for x in metrics),
            wrong_upper_failures=sum(x.get("within_error_limits") is False for x in metrics),
            panel_noninferiority_misses={
                m: sum(
                    not r["paired"][name][m]["noninferior"]
                    for r in analyzed["rows"]
                    if r["layout"] == "whole_round_bootstrap"
                )
                for m in ("v7", "v7_20", "K10")
            },
        )
    report = dict(
        **doc,
        seed=seed,
        scope=SCOPE,
        eligible_for_ci=False,
        run=run_id,
        draws=sum(r["reps"] for r in ordered),
        scalar_checks=dict(checks),
        overview=overview,
        **analyzed,
    )
    return dict(**report, report_sha256=digest(report))


def main(argv: Sequence[str] | None = None) -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    role = cli.add_mutually_exclusive_group(required=True)
    role.add_argument("--register", action="store_true")
    role.add_argument("--registration", type=Path)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--candidate", action="append", choices=(*runner.NAMES, "bench.v21_paths"))
    cli.add_argument("--reps", type=int)
    cli.add_argument("--synthetic", type=int)
    cli.add_argument("--batch", type=int)
    cli.add_argument("--seed")
    cli.add_argument("--jobs", type=int, default=1)
    cli.add_argument("--checkpoint", type=Path)
    args = cli.parse_args(argv)
    if args.out.exists() or args.out.is_symlink():
        cli.error("use a fresh destination")
    try:
        if args.register:
            if args.seed is not None or args.checkpoint is not None:
                cli.error("registration must precede seed selection")
            chosen = tuple(
                "v21" if m == "bench.v21_paths" else m.removeprefix("bench.")
                for m in (args.candidate or ["bench.v21"])
            )
            document = registration(
                chosen,
                args.reps if args.reps is not None else 50000,
                args.synthetic if args.synthetic is not None else 30000,
                args.batch if args.batch is not None else DEFAULT_BATCH,
            )
            publish(args.out, document)
            print("Registered", document["registration"], flush=True)
            return 0
        if any(v is not None for v in (args.reps, args.synthetic, args.batch, args.candidate)):
            cli.error("candidate, draw counts and batch size come from the registration")
        if not args.seed or args.checkpoint is None:
            cli.error("supply an externally selected seed and checkpoint directory")
        if args.out.resolve().is_relative_to(args.checkpoint.resolve()):
            cli.error("keep the final report outside the checkpoint directory")
        document = evaluate(read(args.registration), args.seed, args.checkpoint, args.jobs)
        publish(args.out, document)
        print(json.dumps(document["overview"], sort_keys=True), flush=True)
        print("Report", document["report_sha256"], flush=True)
        return 0
    except (ValueError, KeyError, OSError, ArithmeticError, ImportError, TypeError) as exc:
        print(f"Study refused. {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
