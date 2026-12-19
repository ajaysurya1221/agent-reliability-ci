"""Register a shared development stream, then compare a fixed dispatch to K10.

Register without a seed. Choose a fresh seed separately for each execution.
The scored phase requires the complete development report and recomputes the
selector. --check rebuilds the inference from counts. It cannot authenticate
seed generation, chronology or replaced raw observations.
"""

from __future__ import annotations

import argparse
import ast
import re
from collections import defaultdict
from collections.abc import Sequence
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from functools import partial
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from time import monotonic

from bench import combined_policy, next_eval
from bench import night_eval as run
from bench import night_eval_stats as stats
from bench.next_summary import unpack as unpack
from bench.night_eval import digest as digest
from bench.night_eval_stats import Row
from bench.night_summary import pack as pack
from bench.slack_eval_paths import BASE, BATCH, FINAL, NEW, VERSION, cell, model
from bench.tuned.archive import read

DESIGN_KEYS = next_eval.DESIGN_KEYS
SCOPE = (
    "Offline simulation on familiar laws and historical panels. Intervals cover Monte Carlo "
    "noise on these laws only. Whole-round and mixture replay assess sensitivity to dependence. "
    "No external confirmation or production eligibility."
)


def extra_groups(s: Row) -> tuple[str, ...]:
    """Keep the power pools disjoint from all boundary cases."""
    if s["target"] is None:
        return ()
    design = f"{s['n']}:{s['m']}"
    if s["study"] == "stress":
        kind = "with_swap" if s["shape"].startswith("swap_") else "no_swap"
        effect = s["shape"].removeprefix("swap_")
        close = ("stress/closest", f"stress/closest/{kind}") if effect != "half_m" else ()
        return (
            "stress/all",
            "stress/" + kind,
            f"stress/design/{design}",
            f"stress/design/{design}/{kind}",
            f"stress/effect/{effect}",
            f"stress/shape/{s['shape']}",
            f"stress/layout/{s['layout']}",
            *close,
        )
    if s["layout"] == "whole_round_bootstrap":
        return ("historical/all", f"historical/design/{design}")
    return ()


def allocation(plan: list[Row], names: int) -> Row:
    """Spend the paired budget once across individual and pooled contrasts."""
    pools = {k for r in plan for k in extra_groups(r)}
    sizes = next_eval.allocation(plan, names, names - 1)["family_sizes"]
    sizes["power"] += len(pools) * (names - 1) ** 2
    return dict(family_sizes=sizes, per_test={k: stats.ALPHA[k] / v for k, v in sizes.items()})


def inputs(methods: tuple[str, ...], mode: str) -> dict[str, str]:
    """Pin the prior closure, explicit new roots, imports and declared model inputs."""
    pins = combined_policy.sources()
    # The earlier collector follows module files, so add the package used
    # by centered_round's JSON loader as an explicit root too.
    pending = [
        "bench/slack_eval.py",
        "bench/slack_eval_paths.py",
        "src/arci/importers/__init__.py",
    ]
    if mode != "smoke":
        pending.extend(("bench/slack_select.py", "bench/SLACK_PROTOCOL.md"))
    for name in methods:
        pending.extend((f"bench/{name}.py", f"bench/{name}_lock.json"))
        for ref in getattr(model(name), "SLACK_INPUTS", ()):
            if ref not in pins and not re.fullmatch(
                r"bench/slack_(?:stop|predict|stake)(?:_[a-z0-9_]+)?\.(?:py|json)", ref
            ):
                raise ValueError("unsupported model input")
            pending.append(ref)
    while pending:
        ref = pending.pop()
        if ref in pins:
            continue
        path = run.ROOT / ref
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"missing or redirected study input {ref}")
        raw = path.read_bytes()
        pins[ref] = sha256(raw.replace(b"\r\n", b"\n")).hexdigest()
        if path.suffix != ".py":
            continue
        local = set(run.local_dependencies(path))
        for node in ast.walk(ast.parse(raw)):
            if isinstance(node, ast.ImportFrom) and node.level:
                if node.level != 1 or not ref.startswith("bench/"):
                    raise ValueError("unsupported relative import")
                local.update("bench." + (node.module or alias.name) for alias in node.names)
        for module in local:
            if mode == "smoke" and module == "bench.slack_select":
                continue
            if not re.fullmatch(r"(?:bench|arci)(?:\.[a-zA-Z0-9_]+)+", module):
                continue
            filename = ("src/" if module.startswith("arci.") else "") + module.replace(".", "/")
            if (run.ROOT / (filename + ".py")).is_file():
                pending.append(filename + ".py")
    return dict(sorted(pins.items()))


def policies(methods: tuple[str, ...]) -> Row:
    out: Row = {BASE: combined_policy.decision()}
    for name in methods:
        out[name] = {}
        for n, m in next_eval.DESIGNS:
            pin = model(name).policy(n, m).digest
            if not isinstance(pin, str) or not run.valid_seed(pin):
                raise ValueError("invalid method digest")
            out[name][f"{n}:{m}"] = pin
    return out


def contenders(methods: tuple[str, ...], mode: str, choice: Row | None) -> tuple[str, ...]:
    if mode not in ("development", "scored", "smoke"):
        raise ValueError("unknown study mode")
    if len(set(methods)) != len(methods) or set(methods) - set(NEW):
        raise ValueError("expected distinct challenger names")
    if mode != "scored":
        if choice is not None:
            raise ValueError("unexpected choice")
        return BASE, *methods
    if choice is None or any(
        not isinstance(choice.get(k), str) or not run.valid_seed(choice[k])
        for k in ("seed", "report", "registration")
    ):
        raise ValueError("expected a development choice")
    selected = choice.get("selected")
    if (
        not isinstance(selected, dict)
        or set(selected) != set(DESIGN_KEYS)
        or any(not isinstance(v, str) or v not in (BASE, *methods) for v in selected.values())
    ):
        raise ValueError("unrecognized design or unregistered candidate")
    return (FINAL,)


def register(
    methods: tuple[str, ...], counts: tuple[int, int, int], mode: str, choice: Row | None = None
) -> Row:
    candidates = contenders(methods, mode, choice)
    names = ("K10", *candidates)
    grid_mode = "post_lock" if mode == "scored" else mode
    plan = next_eval.grid(grid_mode, counts, "all", DESIGN_KEYS)
    if mode != "smoke" and len(plan) != 1084:
        raise ValueError("incomplete study")
    p = dict(
        version=VERSION,
        mode=mode,
        counts=list(counts),
        screened=list(methods),
        choice=choice,
        cells=plan,
        batch=BATCH,
        candidates=list(candidates),
        methods=list(names),
        runtime=run.runtime(),
        sources=inputs(methods, mode),
        policies=policies(methods),
        panels={k: digest([v.tasks, v.rounds]) for k, v in sorted(next_eval.sources().items())},
        decision_order=list(stats.ORDER),
        eligible_for_ci=False,
        scope=SCOPE,
        mean_limit=20,
        max_launches=41,
        noninferiority=stats.NI,
        alpha=stats.ALPHA,
        allocation=allocation(plan, len(names)),
        extra_groups=sorted({k for r in plan for k in extra_groups(r)}),
        streams="next_eval_paths.stream with mode slack/1/<phase>, PCG64",
        audit="Per batch installed K10 and exact challenger checks plus last-draw scalar replay.",
    )
    return dict(protocol=p, registration=digest(p))


def verify(doc: Row) -> Row:
    p = doc["protocol"]
    if doc["registration"] != digest(p) or digest(doc) != digest(
        register(tuple(p["screened"]), tuple(p["counts"]), p["mode"], p["choice"])
    ):
        raise ValueError("changed registration or inputs")
    return p


def guard(p: Row) -> None:
    methods = tuple(p["screened"])
    if (
        run.runtime() != p["runtime"]
        or inputs(methods, p["mode"]) != p["sources"]
        or policies(methods) != p["policies"]
    ):
        raise ValueError("worker differs from registration")


def selection(dev: Row) -> Row:
    """Verify the entire screening study before the selector sees it."""
    if dev["protocol"]["mode"] != "development":
        raise ValueError("expected the development report")
    check(dev)
    choice = import_module("bench.slack_select").select(dev)
    if (
        choice["seed"] != dev["seed"]
        or choice["registration"] != dev["registration"]
        or choice["report"] != dev["report_sha256"]
    ):
        raise ValueError("choice does not identify its development report")
    return choice


def validate_phase(doc: Row, seed: str, dev: Row | None) -> Row:
    p = verify(doc)
    if not run.valid_seed(seed):
        raise ValueError("expected a nonzero 256-bit lowercase hexadecimal seed")
    if p["mode"] == "scored":
        if (
            dev is None
            or seed == p["choice"]["seed"]
            or p["screened"] != dev["protocol"]["screened"]
            or digest(selection(dev)) != digest(p["choice"])
        ):
            raise ValueError("scoring requires verified selection and a fresh seed")
    elif dev is not None:
        raise ValueError("unexpected development input")
    return p


def build_report(doc: Row, seed: str, rows: list[Row]) -> Row:
    """Apply one allocation to the original and newly registered groups."""
    p = doc["protocol"]
    report = next_eval.build_report(doc, seed, rows)
    pools: dict[str, list[Row]] = defaultdict(list)
    for row in report["rows"]:
        for k in extra_groups(row):
            pools[k].append(row)
    if sorted(pools) != p["extra_groups"] or pools.keys() & report["breakdown"].keys():
        raise ValueError("unexpected pooled comparison")
    for k, group in pools.items():
        report["breakdown"][k] = next_eval.pooled(group, p["allocation"]["per_test"])
    del report["report_sha256"]
    return dict(**report, report_sha256=digest(report))


def check(report: Row, dev: Row | None = None) -> None:
    doc = {k: report[k] for k in ("protocol", "registration")}
    p = validate_phase(doc, report["seed"], dev)
    raw = [
        {k: r[k] for k in (*s, "methods", "joint", "draw_sha256", "scalar_checks")}
        for s, r in zip(p["cells"], report["rows"], strict=True)
    ]
    if digest(build_report(doc, report["seed"], raw)) != digest(report):
        raise ValueError("report differs from reanalysis")


def execute(
    doc: Row,
    seed: str,
    directory: Path,
    jobs: int,
    minutes: int | None = None,
    *,
    dev: Row | None = None,
) -> Row:
    """Pause between cells. A resumed job preserves every cell and draw index."""
    if not 1 <= jobs <= 8 or (minutes is not None and minutes < 1):
        raise ValueError("invalid worker count or timeout")
    p = validate_phase(doc, seed, dev)
    key = run.checkpoint(directory, doc["registration"], seed)
    old = run.restore(directory, key, p)
    cells = p["cells"]
    work = partial(
        cell,
        mode=p["mode"],
        seed=seed,
        candidates=tuple(p["candidates"]),
        selected=p["choice"]["selected"] if p["choice"] else {},
    )
    missing = [i for i in range(len(cells)) if i not in old]
    print(f"Restored {len(old)}/{len(cells)} cells", flush=True)
    queue = iter(missing)
    done = len(old)
    start = last = monotonic()

    def next_job() -> int | None:
        if minutes is not None and monotonic() - start >= minutes * 60:
            return None
        return next(queue, None)

    def finish(i: int, row: Row) -> None:
        nonlocal last, done
        next_eval.validate(row, p)
        run.save(directory, i, key, row)
        done += 1
        now = monotonic()
        if now - last > 300:
            guard(p)
            last = now
        if done % 10 == 0 or done == len(cells):
            print(f"Completed {done}/{len(cells)} in {now - start:.1f}s", flush=True)

    if jobs == 1:
        while (i := next_job()) is not None:
            finish(i, work(cells[i]))
    elif missing:
        with ProcessPoolExecutor(max_workers=jobs, initializer=guard, initargs=(p,)) as pool:
            pending = {}
            while True:
                while len(pending) < jobs and (i := next_job()) is not None:
                    pending[pool.submit(work, cells[i])] = i
                if not pending:
                    break
                ready, _ = wait(pending, return_when=FIRST_COMPLETED)
                for future in ready:
                    finish(pending.pop(future), future.result())
    if done != len(cells):
        raise TimeoutError("incomplete run")
    verify(doc)
    if run.checkpoint(directory, doc["registration"], seed) != key:
        raise ValueError("changed checkpoints")
    saved = run.restore(directory, key, p)
    return build_report(doc, seed, [saved[i] for i in range(len(cells))])


def main(argv: Sequence[str] | None = None) -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    phase = cli.add_mutually_exclusive_group(required=True)
    phase.add_argument("--register", action="store_true")
    phase.add_argument("--registration", type=Path)
    phase.add_argument("--check", type=Path)
    cli.add_argument("--candidate", action="append", choices=NEW)
    cli.add_argument("--smoke", action="store_true")
    cli.add_argument("--dev", type=Path)
    cli.add_argument("--counts", nargs=3, type=int, metavar=("HISTORICAL", "SYNTHETIC", "STRESS"))
    cli.add_argument("--seed")
    cli.add_argument("--out", type=Path)
    cli.add_argument("--checkpoints", type=Path)
    cli.add_argument("--jobs", type=int, choices=range(1, 9))
    cli.add_argument("--minutes", type=int)
    args = cli.parse_args(argv)
    if not args.registration and any(
        x is not None for x in (args.seed, args.checkpoints, args.jobs, args.minutes)
    ):
        cli.error("register before choosing a fresh seed")
    if not args.register and (args.candidate or args.counts or args.smoke):
        cli.error("study configuration comes from the registration")
    dev = unpack(args.dev) if args.dev else None
    if args.check:
        if args.out:
            cli.error("verification only")
        report = unpack(args.check)
        check(report, dev)
        print("Verified", report["report_sha256"])
        return
    if not args.out or args.out.exists() or args.out.is_symlink():
        cli.error("expected a new output path")
    if args.register:
        if not args.counts or (dev is not None and (args.candidate or args.smoke)):
            cli.error("use --counts H S T with either --candidate names, --smoke or --dev")
        if dev is None:
            methods = tuple(args.candidate or ())
            mode = "smoke" if args.smoke else "development"
            choice = None
        else:
            choice = selection(dev)
            methods = tuple(dev["protocol"]["screened"])
            mode = "scored"
        doc = register(methods, tuple(args.counts), mode, choice)
        run.publish(args.out, doc)
        print("Registered", doc["registration"])
        return
    if (
        not args.seed
        or not args.checkpoints
        or args.out.suffix != ".gz"
        or args.out.resolve().is_relative_to(args.checkpoints.resolve())
    ):
        cli.error("supply --seed, --checkpoints and a separate .json.gz output")
    try:
        report = execute(
            read(args.registration),
            args.seed,
            args.checkpoints,
            args.jobs or 1,
            args.minutes,
            dev=dev,
        )
    except TimeoutError:
        print("Paused. Resume with identical inputs.")
        raise SystemExit(75) from None
    pack(args.out, report)
    print("Scored", report["report_sha256"])


if __name__ == "__main__":
    main()
