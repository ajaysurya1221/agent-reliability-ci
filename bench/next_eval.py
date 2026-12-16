"""One registered offline family for 508 core and 576 panel-stress cells.

Use the isolated validator, setting the three numerical thread limits to one.
Register with --register --out LOCK.json before generating the external seed.
Add --development to screen the contenders, or --smoke for a small system test.
Execute with --registration LOCK.json --seed HEX --checkpoint NEW_DIR --out REPORT.json
and optionally --jobs 7 --minutes 90. A time limit stops new cell submissions,
finishes active cells and returns 75 if incomplete. Repeat to resume.
Use --reanalyze REPORT.json or --reanalyze REPORT.json.gz to check the
registration and recompute the complete analysis from paired cell counts.

No staged results, external validity, or production eligibility. Public hashes
bind the inputs but cannot prove lock chronology or seed independence.
"""

from __future__ import annotations

import argparse
import ast
import gzip
import json
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Sequence
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from functools import partial
from hashlib import sha256
from math import log, sqrt
from pathlib import Path
from time import monotonic

from arci.centered import DESIGNS
from bench import night_eval as run
from bench import night_eval_cells as core
from bench import night_eval_stats as stats
from bench import night_stress as stress
from bench.next_eval_paths import (
    BASE,
    BATCH,
    DEVELOPMENT,
    FINAL,
    MODULES,
    REFERENCES,
    VERSION,
    method,
    simulate,
)
from bench.night_eval_stats import Row
from bench.tuned.archive import read
from bench.v21_compare import sources

DESIGN_KEYS = tuple(f"{n}:{m}" for n, m in DESIGNS)
DEFAULTS = {
    "smoke": (12, 12, 12),
    "development": (1000, 500, 500),
    "post_lock": (50000, 30000, 30000),
}


def fingerprints(methods: tuple[str, ...]) -> dict[str, str]:
    """Extend the original pinned closure with only the selected new modules."""
    files = run.fingerprints((BASE,))
    todo = [
        "bench.next_eval",
        "bench.next_choice",
        "bench.night_stress",
        *("bench." + m for m in methods if m in MODULES),
    ]
    while todo:
        mod = todo.pop()
        if not re.fullmatch(r"(?:bench|arci)(?:\.[a-zA-Z_0-9]+)+", mod):
            continue
        f = ("src/" if mod.startswith("arci.") else "") + mod.replace(".", "/") + ".py"
        path = core.ROOT / f
        if f in files or not path.is_file():
            continue
        if path.is_symlink() or "tuned_live" in f:
            raise ValueError("invalid research dependency")
        raw = path.read_bytes()
        files[f] = sha256(raw.replace(b"\r\n", b"\n")).hexdigest()
        todo.extend(run.local_dependencies(path))
        for node in ast.walk(ast.parse(raw)):
            if isinstance(node, ast.ImportFrom) and node.level:
                root = mod.rsplit(".", node.level)[0]
                todo.extend(f"{root}.{node.module or a.name}" for a in node.names)
        name = mod.removeprefix("bench.")
        if name in MODULES:
            for attr in ("NEXT_INPUTS", "NIGHT_INPUTS"):
                for ref in getattr(method(name), attr, ()):
                    if not re.fullmatch(r"bench/(?:next|night)_[a-z0-9_]+\.(?:json|py)", ref):
                        raise ValueError("unexpected method dependency")
                    path = core.ROOT / ref
                    if not path.is_file() or path.is_symlink():
                        raise ValueError("invalid declared input")
                    if ref.endswith(".py"):
                        todo.append(ref[:-3].replace("/", "."))
                    else:
                        files[ref] = sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    return dict(sorted(files.items()))


def policies(methods: tuple[str, ...]) -> Row:
    result: Row = {}
    for name in methods:
        if name in MODULES:
            result[name] = {}
            for n, m in DESIGNS:
                pin = method(name).policy(n, m).digest
                if not isinstance(pin, str) or not run.valid_seed(pin):
                    raise ValueError("invalid method digest")
                result[name][f"{n}:{m}"] = pin
    return result


def methods(mode: str, chosen: tuple[str, ...]) -> tuple[str, ...]:
    if not chosen or len(set(chosen)) != len(chosen):
        raise ValueError("distinct methods required")
    if mode == "development":
        if set(chosen) - {*DEVELOPMENT, BASE}:
            raise ValueError("development method required")
        return tuple(dict.fromkeys(("K10", BASE, *chosen)))
    if mode not in ("smoke", "post_lock") or chosen != ((BASE,) if mode == "smoke" else (FINAL,)):
        raise ValueError("unexpected scored or smoke candidate")
    return tuple(dict.fromkeys(("K10", BASE, *REFERENCES, *chosen)))


def grid(
    mode: str, counts: tuple[int, int, int], study: str, designs: tuple[str, ...]
) -> list[Row]:
    if not designs or len(set(designs)) != len(designs) or set(designs) - set(DESIGN_KEYS):
        raise ValueError("unrecognized or duplicate designs")
    if study not in ("all", "core", "stress") or any(type(c) is not int or c < 2 for c in counts):
        raise ValueError("unknown study or insufficient replications")
    if mode == "post_lock" and (study != "all" or designs != DESIGN_KEYS or min(counts) <= 100):
        raise ValueError("post-lock evaluation requires both complete grids and non-smoke counts")
    if mode == "smoke" and max(counts) > 100:
        raise ValueError("use at most 100 smoke draws per cell")
    reps, synthetic, extra = counts
    plan = core.cells(reps, synthetic)
    seen = set()
    checks = set()
    result = []
    for part, rows in (("core", plan), ("stress", stress.grid({"cells": plan}, extra))):
        if study not in ("all", part):
            continue
        for r in rows:
            if f"{r['n']}:{r['m']}" not in designs:
                continue
            key = (part, r["n"], r["m"], r["stage"] if part == "core" else r["layout"])
            if mode == "smoke" and key in seen:
                continue
            seen.add(key)
            # Audit the installed comparator each batch, plus the complete
            # reliability bootstrap for each registered task count and grid.
            audit = (part, r["n"])
            result.append(r | dict(study=part, full_agentstats=audit not in checks))
            checks.add(audit)
    return result


def groups(spec: Row) -> tuple[str, ...]:
    if spec["study"] == "stress":
        return tuple("stress/" + k for k in stress.groups(spec))
    keys = stats.group_keys(spec)
    stage = spec["stage"]
    if stage == "challenge" and spec["shape"] in ("swap50", "swap75", "swap90", "swap95"):
        label = "intermittent"
    elif stage in ("primary", "transfer") and spec["shape"] != "swap_zero":
        label = "no_swap"
    else:
        return keys
    return (*keys, f"{stage}/{label}", f"{stage}/design/{spec['n']}:{spec['m']}/{label}")


def allocation(plan: list[Row], names: int, candidates: int) -> Row:
    power = [r for r in plan if r["target"] is not None]
    keys = {k for r in power for k in groups(r)}
    sizes = dict(
        power=(len(power) + len(keys)) * candidates * (names - 1),
        cost=2 * len(plan) * names,
        error=(2 * len(plan) - len(power)) * names,
    )
    return dict(family_sizes=sizes, per_test={k: stats.ALPHA[k] / v for k, v in sizes.items()})


def registration(
    mode: str,
    chosen: tuple[str, ...],
    counts: tuple[int, int, int],
    study: str = "all",
    designs: tuple[str, ...] = DESIGN_KEYS,
) -> Row:
    names = methods(mode, chosen)
    environment = run.runtime()
    plan = grid(mode, counts, study, designs)
    protocol = dict(
        version=VERSION,
        mode=mode,
        study=study,
        designs=list(designs),
        scope=run.SCOPE + " " + stress.SCOPE,
        eligible_for_ci=False,
        counts=list(counts),
        methods=list(names),
        candidates=list(chosen),
        cells=plan,
        batch=BATCH,
        runtime=environment,
        sources=fingerprints(names),
        policies=policies(names),
        panels={key: run.digest([x.tasks, x.rounds]) for key, x in sorted(sources().items())},
        decision_order=list(stats.ORDER),
        alpha=stats.ALPHA,
        allocation=allocation(plan, len(names), len(chosen)),
        noninferiority=stats.NI,
        mean_limit=20,
        max_launches=41,
        rng="PCG64, SHA-256 of [version,mode,seed,study,stage,source,n,m,shape,layout]",
        audit="Scalar and installed K10 checks per batch. Full K10 bootstraps flagged by cell.",
        intervals=(
            "One Bonferroni family. Two-sided cost by reflected Hoeffding, empirical "
            "Bernstein and exact-binomial tail sums. Exact directional upper limits. "
            "Matched per-cell differences use Hoeffding and empirical Bernstein. "
            "Groups weight each draw equally. Split paired group alpha half to "
            "Hoeffding, a quarter to the second moment and a quarter to Bernstein."
        ),
    )
    return dict(protocol=protocol, registration=run.digest(protocol))


def verify(doc: Row) -> Row:
    p = doc["protocol"]
    if (
        doc["registration"] != run.digest(p)
        or registration(
            p["mode"], tuple(p["candidates"]), tuple(p["counts"]), p["study"], tuple(p["designs"])
        )
        != doc
    ):
        raise ValueError("registration, runtime, or sources changed")
    return p


def pooled_bound(wins: int, losses: int, n: int, delta: float) -> tuple[float, float]:
    """One lower limit for an independent, nonidentical ternary mean.

    For X in {-1,0,1}, variance <= E[X²]. Hoeffding on X² bounds the
    average second moment by U. Apply Bernstein with deterministic variance
    and centered range bound 2, then enlarge its radius on the event above.
    Each failure probability is delta/4. Ordinary Hoeffding uses delta/2.
    """
    if n < 2 or min(wins, losses) < 0 or wins + losses > n or not 0 < delta < 1:
        raise ValueError("bad pooled comparison")
    t = log(4 / delta) / n
    u = min(1.0, (wins + losses) / n + sqrt(t / 2))
    b = 2 * t / 3
    return max(-1.0, (wins - losses) / n - b - sqrt(b * b + 2 * u * t)), u


def pooled(rows: list[Row], alpha: Row) -> Row:
    n = sum(r["reps"] for r in rows)
    result = stats.summary(rows, alpha | {"power": alpha["power"] / 2}, individual=False)
    for contrasts in result["paired"].values():
        for entry in contrasts.values():
            lower, u = pooled_bound(entry["wins"], entry["losses"], n, alpha["power"])
            entry["lower_components"]["pooled_bernstein"] = lower
            best = max(entry["lower"], lower)
            entry.update(
                lower=best, second_moment_upper=u, noninferior=best > -stats.NI, superior=best > 0
            )
    return dict(cells=len(rows), reps=n, **result)


def validate(row: Row, p: Row) -> None:
    stats.validate(row, tuple(p["methods"]), tuple(p["candidates"]))
    audits = row["scalar_checks"]
    expected = set(p["methods"]) | {m + "_replay" for m in p["methods"] if m in MODULES}
    batches = (row["reps"] + BATCH - 1) // BATCH
    if (
        not run.valid_seed(row["draw_sha256"])
        or set(audits) != expected | {"K10_full"}
        or audits["K10_full"] != int(row["full_agentstats"])
        or any(
            type(audits[k]) is not int or not batches <= audits[k] <= row["reps"] for k in expected
        )
    ):
        raise ValueError("missing or invalid scalar audits")
    for c in p["candidates"]:
        for other in p["candidates"]:
            if other != c:
                table = row["joint"][c][other]
                reverse = row["joint"][other][c]
                if any(table[i] != reverse[3 * (i % 3) + i // 3] for i in range(9)):
                    raise ValueError("inconsistent reciprocal table")


def analyze(rows: list[Row], p: Row) -> Row:
    alpha = p["allocation"]["per_test"]
    by_key: dict[str, list[Row]] = defaultdict(list)
    checks: Counter[str] = Counter()
    report = []
    if len(rows) != len(p["cells"]) or len({r["draw_sha256"] for r in rows}) != len(rows):
        raise ValueError("incomplete or duplicate study")
    for row, spec in zip(rows, p["cells"], strict=True):
        if any(row[k] != v for k, v in spec.items()):
            raise ValueError("cell mismatch")
        validate(row, p)
        result = row | stats.summary([row], alpha, individual=True)
        for name, x in result["metrics"].items():
            lower = stress.lower_cost(row["methods"][name]["launch_hist"], name, alpha["cost"])
            x.update(lower=lower, supported_overrun=lower > 20, empirical_overrun=x["mean"] > 20)
            if name not in ("K10", "Tango", "Tango10") and spec["layout"] == "taskwise":
                cap = (
                    {"PASS": 1 / 72, "BLOCK": 1 / 50}
                    if row["n"] == 200
                    else {"PASS": 0.025, "BLOCK": 0.025}
                )
                x["within_error_limits"] = all(v <= cap[k] for k, v in x["wrong_upper"].items())
        report.append(result)
        checks.update(row["scalar_checks"])
        for key in groups(spec):
            by_key[key].append(result)
    breakdown = {key: pooled(rs, alpha) for key, rs in by_key.items()}
    overview = {}
    for c in p["candidates"]:
        metrics = [r["metrics"][c] for r in report]
        overview[c] = dict(
            mean_over20=sum(x["empirical_overrun"] for x in metrics),
            supported_overruns=sum(x["supported_overrun"] for x in metrics),
            cost_upper_over20=sum(not x["budget_clear"] for x in metrics),
            max_upper=max(x["upper"] for x in metrics),
            max_mean=max(x["mean"] for x in metrics),
            max_launches=max(x["maximum"] for x in metrics),
            wrong_upper_failures=sum(x.get("within_error_limits") is False for x in metrics),
            panel_noninferiority_misses={
                m: sum(
                    not r["paired"][c][m]["noninferior"]
                    for r in report
                    if r["layout"] == "whole_round_bootstrap"
                )
                for m in p["methods"]
                if m != c
            },
        )
    return dict(rows=report, breakdown=breakdown, scalar_checks=dict(checks), overview=overview)


def guard(p: Row) -> None:
    names = tuple(p["methods"])
    if (
        run.runtime() != p["runtime"]
        or fingerprints(names) != p["sources"]
        or policies(names) != p["policies"]
    ):
        raise ValueError("registered environment changed")


def evaluate(
    doc: Row, seed: str, directory: Path, jobs: int, minutes: int | None = None
) -> Row | None:
    if not 1 <= jobs <= 8 or not run.valid_seed(seed) or (minutes is not None and minutes < 1):
        raise ValueError("invalid jobs, seed, or time limit")
    start = monotonic()
    p = verify(doc)
    pin = doc["registration"]
    run_id = run.checkpoint(directory, pin, seed)
    records = run.restore(directory, run_id, p)
    missing = [i for i in range(len(p["cells"])) if i not in records]
    print(f"Restored {len(records)} of {len(p['cells'])} cells", flush=True)
    work = partial(
        simulate,
        mode=p["mode"],
        seed=seed,
        methods=tuple(p["methods"]),
        candidates=tuple(p["candidates"]),
    )
    queue = iter(missing)
    last = start
    done = 0

    def next_job() -> int | None:
        if minutes is not None and monotonic() - start >= 60 * minutes:
            return None
        return next(queue, None)

    def complete(i: int, row: Row) -> None:
        nonlocal last, done
        validate(row, p)
        run.save(directory, i, run_id, row)
        done += 1
        now = monotonic()
        if now - last > 300:
            guard(p)
            last = now
        if done % 20 == 0 or done == len(missing):
            print(f"Completed {done}/{len(missing)} new cells in {now - start:.1f}s", flush=True)

    if jobs == 1:
        while (i := next_job()) is not None:
            complete(i, work(p["cells"][i]))
    elif missing:
        with ProcessPoolExecutor(max_workers=jobs, initializer=guard, initargs=(p,)) as pool:
            pending = {}
            while True:
                while len(pending) < jobs and (i := next_job()) is not None:
                    pending[pool.submit(work, p["cells"][i])] = i
                if not pending:
                    break
                ready, _ = wait(pending, return_when=FIRST_COMPLETED)
                for future in ready:
                    complete(pending.pop(future), future.result())
    if done != len(missing):
        return None
    verify(doc)
    if run.checkpoint(directory, pin, seed) != run_id:
        raise ValueError("checkpoint changed during evaluation")
    records = run.restore(directory, run_id, p)
    rows = [records[i] for i in range(len(p["cells"]))]
    return build_report(doc, seed, rows)


def build_report(doc: Row, seed: str, rows: list[Row]) -> Row:
    p = doc["protocol"]
    run_id = run.digest(dict(version=run.VERSION, registration=doc["registration"], seed=seed))
    result = dict(
        **doc,
        run=run_id,
        seed=seed,
        scope=p["scope"],
        eligible_for_ci=False,
        draws=sum(r["reps"] for r in rows),
        **analyze(rows, p),
    )
    return dict(**result, report_sha256=run.digest(result))


def verify_report(report: Row) -> Row:
    """Recompute analyses. Cannot authenticate externally rewritten raw counts."""
    doc = {k: report[k] for k in ("protocol", "registration")}
    p = verify(doc)
    if not run.valid_seed(report["seed"]) or len(report["rows"]) != len(p["cells"]):
        raise ValueError("invalid run or incomplete report")
    rows = [
        {k: r[k] for k in (*spec, "methods", "joint", "draw_sha256", "scalar_checks")}
        for spec, r in zip(p["cells"], report["rows"], strict=True)
    ]
    rebuilt = build_report(doc, report["seed"], rows)
    if run.digest(report) != run.digest(rebuilt):
        raise ValueError("recomputed report differs")
    return rebuilt


def main(argv: Sequence[str] | None = None) -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    role = cli.add_mutually_exclusive_group(required=True)
    role.add_argument("--register", action="store_true")
    role.add_argument("--registration", type=Path)
    role.add_argument("--reanalyze", type=Path)
    phase = cli.add_mutually_exclusive_group()
    phase.add_argument("--development", action="store_true")
    phase.add_argument("--smoke", action="store_true")
    cli.add_argument("--candidate", action="append", choices=["bench." + n for n in MODULES])
    cli.add_argument("--study", choices=("core", "stress", "all"))
    cli.add_argument("--design", action="append", choices=DESIGN_KEYS)
    for key in ("reps", "synthetic", "stress", "jobs", "minutes"):
        cli.add_argument("--" + key, type=int)
    cli.add_argument("--out", type=Path)
    cli.add_argument("--checkpoint", type=Path)
    cli.add_argument("--seed")
    args = cli.parse_args(argv)
    if args.out is not None and (args.out.exists() or args.out.is_symlink()):
        cli.error("use a fresh destination")
    try:
        if args.register:
            if args.out is None:
                cli.error("supply a lock output path")
            if any(v is not None for v in (args.seed, args.checkpoint, args.jobs, args.minutes)):
                cli.error("register before seed selection")
            mode = "smoke" if args.smoke else "development" if args.development else "post_lock"
            chosen = (BASE,) if args.smoke else DEVELOPMENT if args.development else (FINAL,)
            if args.candidate:
                chosen = tuple(x.removeprefix("bench.") for x in args.candidate)
            designs = tuple(args.design or (("100:2", "200:3") if args.smoke else DESIGN_KEYS))
            values = (args.reps, args.synthetic, args.stress)
            reps, synthetic, extra = (
                x if x is not None else d for x, d in zip(values, DEFAULTS[mode], strict=True)
            )
            doc = registration(mode, chosen, (reps, synthetic, extra), args.study or "all", designs)
            run.publish(args.out, doc)
            print("Registered", doc["registration"])
            return 0
        if (
            args.development
            or args.smoke
            or any(
                v is not None
                for v in (
                    args.design,
                    args.study,
                    args.candidate,
                    args.reps,
                    args.synthetic,
                    args.stress,
                )
            )
        ):
            cli.error("study configuration comes from the lock")
        if args.reanalyze is not None:
            if any(
                v is not None
                for v in (args.seed, args.checkpoint, args.jobs, args.minutes, args.out)
            ):
                cli.error("pass --reanalyze alone")
            path = args.reanalyze
            report = verify_report(
                json.loads(gzip.decompress(path.read_bytes()))
                if path.suffix == ".gz"
                else read(path)
            )
            print("Verified", report["report_sha256"])
            return 0
        if (
            not args.seed
            or args.checkpoint is None
            or args.out is None
            or args.out.resolve().is_relative_to(args.checkpoint.resolve())
        ):
            cli.error("supply seed and checkpoint, keeping output outside checkpoint directory")
        report = evaluate(
            read(args.registration),
            args.seed,
            args.checkpoint,
            1 if args.jobs is None else args.jobs,
            args.minutes,
        )
        if report is None:
            print("Paused before completion. Repeat the execution command to resume.")
            return 75
        run.publish(args.out, report)
        print(json.dumps(report["overview"], sort_keys=True))
        print("Report", report["report_sha256"])
        return 0
    except (KeyError, ValueError, TypeError, ArithmeticError, ImportError, OSError) as exc:
        print(f"Evaluation refused. {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
