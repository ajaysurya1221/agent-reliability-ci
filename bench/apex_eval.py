"""Register, run and check one phase of the Apex study. Research only.

    python -B -m bench.apex_eval register MODE --round R
    python -B -m bench.apex_eval run MODE --randomness HEX --checkpoints DIR --jobs 4
    python -B -m bench.apex_eval check MODE

MODE is development, development2, scored or deep, or one of the trial modes smoke and
tuning with --phase naming the phase it imitates. A registration pins every source the
phase can reach, the candidate lock and its digests, the settings and their counts, the
error allocation and the round of public randomness. It is written without a seed. The
seed is the SHA-256 of the registration digest followed by the round's randomness as
lowercase hexadecimal. A run refuses to start when the registration does not verify,
when a pinned input changed, or when a later phase cannot be rebuilt from the packs it
depends on. Finished settings are kept in checkpoint files, so a stopped run resumes
without drawing them again. --minutes stops new settings and exits with 75.

The 1,084 settings, their weights, the draw functions, the K10 leg, the simultaneous
inference and the error allocation are imported from the previous study. Trial modes
draw only from the domain apex-tuning/3 and are never evidence.

Local files record identities and counts. They cannot certify chronology or randomness.
"""

from __future__ import annotations

import argparse
import ast
import os
import re
import sys
from collections import Counter
from collections.abc import Callable, Sequence
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from functools import partial
from hashlib import sha256
from importlib import import_module
from importlib.metadata import version
from itertools import pairwise
from pathlib import Path
from time import monotonic
from typing import Any

from bench import apex_eval_paths as paths
from bench import apex_supplements as extra
from bench import next_eval, slack_eval, slack_stop
from bench import night_eval as run
from bench import night_eval_stats as stats
from bench.centered_rebuild import THREADS, environment
from bench.next_summary import unpack as unpack
from bench.night_eval import digest as digest
from bench.night_eval_stats import Row
from bench.night_summary import pack as pack
from bench.slack_eval_paths import FINAL as PRIOR
from bench.slack_summary import label as label
from bench.tuned.archive import read, write

HERE = Path(__file__).parent
DESIGN_KEYS = slack_eval.DESIGN_KEYS
ROOTS = (
    "bench/apex_eval.py",
    "bench/apex_eval_paths.py",
    "bench/apex_select.py",
    "bench/apex_supplements.py",
    # The summary computes the pass flags, every reported table and the exit code. It is
    # pinned by path, and with it the out-of-family module it reads, so that neither can
    # change after the draws without a refusal.
    "bench/apex_summary.py",
    "bench/APEX_PROTOCOL.md",
)
REFERENCE = (300_000, 60_000, 60_000)
COUNTS = {"development": (20_000, 20_000, 20_000), "scored": REFERENCE}
# Criterion 3 and its second stage, as fractions. See bench.apex_select.
STAGE2 = dict(limit=-0.0045, band=0.006, total=700_000, basis="estimate")
DEEP = dict(below=-0.0015, reps=3_000_000)
SPOT = 8
SOURCE = "drand default chain, https://api.drand.sh/public/<round>"
SEED_RULE = (
    "seed = SHA-256 of the ASCII string made of the registration digest followed by the "
    "randomness of the named round in lowercase hexadecimal"
)
SCOPE = (
    "Offline simulation on familiar laws and historical panels. Intervals cover Monte Carlo "
    "noise on these laws only. Whole-round and mixture replay assess sensitivity to dependence. "
    "The candidates were fitted or chosen on this family of laws. "
    "No external confirmation or production eligibility."
)
EXIT_REFUSED = 3
EXIT_PAUSED = 75
Check = Callable[[Row, Row, Row], None]


def derive(registration: str, randomness: str) -> str:
    """The seed of a run. Both parts are lowercase hexadecimal text."""
    if not run.valid_seed(registration):
        raise ValueError("invalid registration digest")
    if not re.fullmatch("(?:[0-9a-f]{2}){16,}", randomness):
        raise ValueError("expected at least 16 bytes of randomness as lowercase hexadecimal")
    seed = sha256((registration + randomness).encode("ascii")).hexdigest()
    if not run.valid_seed(seed):
        raise ValueError("unusable seed")
    return seed


def runtime() -> Row:
    """The registered validator. Only the zlib build string may differ, and it is recorded.

    zlib affects the bytes of a compressed pack and no digest, which are taken over the
    canonical JSON.
    """
    if any(os.environ.get(k) != "1" for k in THREADS):
        raise ValueError("set OPENBLAS_NUM_THREADS, OMP_NUM_THREADS and MKL_NUM_THREADS to 1")
    env = environment()
    locked = read(run.ROOT / "bench/centered_environment.json")
    if {k: v for k, v in env.items() if k != "zlib"} != {
        k: v for k, v in locked.items() if k != "zlib"
    }:
        raise ValueError("use the registered isolated validator")
    location = import_module("agentstats").__file__
    if location is None:
        raise ValueError("missing installed comparator path")
    package = Path(location).parent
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


def stop_inputs() -> tuple[str, ...]:
    refs = tuple(paths.stop().INPUTS)
    if any(
        not isinstance(f, str) or not re.fullmatch(r"bench/[a-z0-9_]+\.(?:py|json)", f)
        for f in refs
    ):
        raise ValueError("unsupported candidate input")
    return refs


def inputs(roots: Sequence[str] = ROOTS) -> dict[str, str]:
    """The previous closure, this study's roots, the candidate inputs and their imports."""
    pins = slack_eval.inputs((paths.BASE,), "scored")
    pending = [*roots, *stop_inputs()]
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
            if not re.fullmatch(r"(?:bench|arci)(?:\.[a-zA-Z0-9_]+)+", module):
                continue
            filename = ("src/" if module.startswith("arci.") else "") + module.replace(".", "/")
            if (run.ROOT / (filename + ".py")).is_file():
                pending.append(filename + ".py")
    return dict(sorted(pins.items()))


def candidates() -> Row:
    """Every locked candidate of every design with its digest, in the lock's order."""
    module = paths.stop()
    out: Row = {}
    for n, m in next_eval.DESIGNS:
        names = tuple(module.candidates(n, m))
        if not names or names[0] != paths.BASE or len(names) > 12 or len(set(names)) != len(names):
            raise ValueError("unexpected candidate list")
        pins = {name: module.policy(n, m, name).digest for name in names}
        if any(not isinstance(v, str) or not run.valid_seed(v) for v in pins.values()):
            raise ValueError("invalid candidate digest")
        out[f"{n}:{m}"] = dict(names=list(names), digests=pins)
    return out


def previous() -> dict[str, str]:
    return {f"{n}:{m}": slack_stop.policy(n, m).digest for n, m in next_eval.DESIGNS}


def kind(spec: Row) -> str:
    if spec["study"] == "stress":
        return "stress"
    return "synthetic" if spec["layout"] == "independent" else "historical"


def plan(counts: tuple[int, int, int]) -> list[Row]:
    """The previous study's 1,084 settings in its order, with the given draw counts."""
    if len(counts) != 3 or any(type(c) is not int or c < 2 for c in counts):
        raise ValueError("expected three counts of at least two")
    base = next_eval.grid("post_lock", REFERENCE, "all", DESIGN_KEYS)
    if len(base) != 1084 or any(
        r["reps"] != REFERENCE[0 if kind(r) == "historical" else 1] for r in base
    ):
        raise ValueError("the registered workload grid has changed")
    size: dict[str, int] = dict(zip(("historical", "synthetic", "stress"), counts, strict=True))
    return [r | dict(reps=size[kind(r)]) for r in base]


def subset(cells: list[Row], per: int) -> list[Row]:
    """Evenly spaced settings from every design, study, layout, boundary and swap stratum."""
    if type(per) is not int or per < 1:
        raise ValueError("expected at least one setting per stratum")
    strata: dict[tuple[Any, ...], list[int]] = {}
    for i, r in enumerate(cells):
        swap = r["shape"].startswith("swap_") and r["study"] == "stress"
        key = (r["n"], r["m"], r["study"], r["layout"], r["target"] is None, swap)
        strata.setdefault(key, []).append(i)
    chosen: set[int] = set()
    for members in strata.values():
        chosen.update(members[(2 * j + 1) * len(members) // (2 * per)] for j in range(per))
    return [cells[i] for i in sorted(chosen)]


def allocation() -> Row:
    """The previous scored study's allocation: all 1,084 settings, K10 and one policy."""
    return slack_eval.allocation(plan(REFERENCE), 2)


def stem(mode: str, phase: str) -> str:
    """Trial files carry the mode. A study file is named by its phase alone."""
    if phase not in paths.PHASES or mode not in paths.MODES:
        raise ValueError("unknown mode or phase")
    return f"apex_{mode}_{phase}" if mode in paths.TRIALS else f"apex_{phase}"


def located(directory: Path, mode: str, phase: str, what: str) -> Path:
    """Where a phase keeps its registration, pack, choice and results."""
    trial = mode in paths.TRIALS
    if what == "registration":
        return directory / (stem(mode, phase) + "_registration.json")
    if what == "pack":
        return directory / (stem(mode, phase) + ".json.gz")
    if what in ("choice", "results"):
        return directory / (f"apex_{mode}_{what}.json" if trial else f"apex_{what}.json")
    raise ValueError("unknown file")


def arguments(
    mode: str,
    phase: str,
    round_: int,
    *,
    counts: tuple[int, int, int] | None = None,
    per: int | None = None,
    stage2_total: int | None = None,
    stage2_basis: str | None = None,
    deep_reps: int | None = None,
    schedule: Row | None = None,
    choice: Row | None = None,
    source: str = SOURCE,
) -> Row:
    """Everything a registration is built from besides the files it pins."""
    trial = mode in paths.TRIALS
    paths.domain(mode, phase if trial else None)
    if not trial and phase != mode:
        raise ValueError("a study phase is its own mode")
    if type(round_) is not int or round_ < 0 or not source or "\n" in source:
        raise ValueError("expected a round number and a one-line source")
    out: Row = dict(mode=mode, phase=phase, round=round_, source=source)
    if phase in ("development", "scored"):
        fixed = COUNTS[phase]
        if not trial and (counts not in (None, fixed) or per is not None):
            raise ValueError("the counts of a study phase are fixed")
        out.update(counts=list(counts or fixed), per=per)
    elif counts is not None or per is not None:
        raise ValueError("this phase takes its settings from the selection")
    changed = (stage2_total, stage2_basis, deep_reps)
    if phase == "development":
        if not trial and any(v is not None for v in changed):
            raise ValueError("the second stage and the precision run are fixed")
        if stage2_basis not in (None, "estimate", "bound"):
            raise ValueError("unknown reading of the second-stage band")
        out.update(
            stage2=STAGE2
            | dict(
                total=STAGE2["total"] if stage2_total is None else stage2_total,
                basis=stage2_basis or STAGE2["basis"],
            ),
            deep=DEEP | dict(reps=DEEP["reps"] if deep_reps is None else deep_reps),
        )
    elif any(v is not None for v in changed):
        raise ValueError("fixed by the development registration")
    if (phase == "development2") != (schedule is not None):
        raise ValueError("the second stage needs its schedule and no other phase takes one")
    if (phase in ("scored", "deep")) != (choice is not None):
        raise ValueError("scoring and the precision run need the choice")
    if schedule is not None:
        out["schedule"] = schedule
    if choice is not None:
        out["choice"] = choice
    return out


def cells_of(args: Row) -> list[Row]:
    phase = args["phase"]
    if phase == "development2":
        return [dict(s["spec"]) for s in args["schedule"]["settings"]]
    if phase == "deep":
        return [dict(s["spec"]) for s in args["choice"]["deep"]]
    cells = plan(tuple(args["counts"]))
    return cells if args["per"] is None else subset(cells, args["per"])


def protocol(args: Row) -> Row:
    """The registered protocol, rebuilt from its arguments and the files as they are now."""
    mode, phase = args["mode"], args["phase"]
    trial = mode in paths.TRIALS
    paths.domain(mode, phase if trial else None)
    if not trial and (
        (phase in COUNTS and (args["counts"] != list(COUNTS[phase]) or args["per"] is not None))
        or (phase == "development" and (args["stage2"] != STAGE2 or args["deep"] != DEEP))
    ):
        raise ValueError("a study phase has fixed counts and rules")
    locked = candidates()
    cells = cells_of(args)
    legs: dict[str, list[str]] | None = None
    selected: dict[str, str] | None = None
    critical: Row | None = None
    if phase == "development":
        legs = {k: v["names"] for k, v in locked.items()}
    elif phase == "development2":
        legs = {k: list(v) for k, v in args["schedule"]["legs"].items()}
    else:
        choice = args["choice"]
        selected = dict(choice["selected"])
        if set(selected) != set(DESIGN_KEYS) or any(
            v not in locked[k]["names"] or choice["digests"][k] != locked[k]["digests"][v]
            for k, v in selected.items()
        ):
            raise ValueError("unrecognized design or unregistered candidate")
        if phase == "scored":
            critical = {
                d: {line: v["critical"] for line, v in found.items()}
                for d, found in choice["calibration"].items()
            }
    if not trial and phase in ("development", "scored") and len(cells) != 1084:
        raise ValueError("incomplete study")
    for spec in cells:
        paths.layout(
            spec, legs=legs, selected=selected, critical=critical, supplements=phase == "scored"
        )
    if len({label(r) for r in cells}) != len(cells):
        raise ValueError("duplicate settings")
    p: Row = dict(
        version=paths.VERSION,
        mode=mode,
        phase=phase,
        domain=paths.domain(mode, phase if trial else None),
        shape=paths.shaped(phase),
        evidence=not trial,
        arguments=args,
        cells=cells,
        batch=paths.BATCH,
        legs=legs,
        selected=selected,
        critical=critical,
        supplements=phase == "scored",
        scores=phase == "development",
        lock=paths.stop().LOCK_SHA256,
        candidates=locked,
        previous=previous(),
        runtime=runtime(),
        roots=list(ROOTS),
        sources=inputs(),
        panels={k: digest([v.tasks, v.rounds]) for k, v in sorted(next_eval.sources().items())},
        decision_order=list(stats.ORDER),
        eligible_for_ci=False,
        scope=SCOPE,
        mean_limit=20,
        max_launches=41,
        noninferiority=stats.NI,
        alpha=stats.ALPHA,
        allocation=allocation(),
        extra_groups=sorted({k for r in cells for k in slack_eval.extra_groups(r)}),
        randomness=dict(source=args["source"], round=args["round"], rule=SEED_RULE),
        spot_check=dict(
            sample=SPOT,
            rule=(
                "Each layout's setting with the largest upper cost bound of the selected leg, "
                "the historical setting with the smallest lower gap against K10, and the "
                "settings numbered SHA-256(seed + '/spot-check/' + j) modulo the number of "
                "settings for j below the sample size."
            ),
        ),
        streams="next_eval_paths.stream with the domain as its mode, PCG64",
        audit=(
            "Per batch the installed K10 gate, each candidate's own exact checks and a scalar "
            "replay of the last campaign for every policy leg. Matched K10 lines are checked "
            "against the K10 leg at the package's own level in every batch that uses them."
        ),
    )
    if phase == "development":
        p.update(stage2=args["stage2"], deep=args["deep"])
    if phase in ("scored", "deep"):
        # The digest is taken over the canonical JSON of the choice file.
        p.update(
            choice_sha256=digest(args["choice"]),
            deep_settings=[s["label"] for s in args["choice"]["deep"]],
        )
    return p


def register(args: Row) -> Row:
    p = protocol(args)
    return dict(protocol=p, registration=digest(p))


def verify(doc: Row) -> Row:
    """Refuse a changed registration, runtime, lock, policy or pinned input."""
    if set(doc) != {"protocol", "registration"} or doc["registration"] != digest(doc["protocol"]):
        raise ValueError("registration digest does not verify")
    p = doc["protocol"]
    if digest(protocol(p["arguments"])) != doc["registration"]:
        raise ValueError("changed registration or inputs")
    return p


def guard(p: Row) -> None:
    if (
        runtime() != p["runtime"]
        or inputs(p["roots"]) != p["sources"]
        or candidates() != p["candidates"]
    ):
        raise ValueError("worker differs from registration")


def settings(p: Row) -> Row:
    """The keyword arguments every setting of a phase is scored with."""
    return dict(
        mode=p["mode"],
        phase=p["phase"] if p["mode"] in paths.TRIALS else None,
        legs=p["legs"],
        selected=p["selected"],
        critical=p["critical"],
        supplements=p["supplements"],
        scores=p["scores"],
    )


def validate(row: Row, spec: Row, p: Row) -> None:
    """Counts, tables, audits and supplements of one setting against its registration."""
    _, methods, pairs = paths.layout(
        spec,
        legs=p["legs"],
        selected=p["selected"],
        critical=p["critical"],
        supplements=p["supplements"],
    )
    collect = p["scores"] and paths.keeps_scores(spec)
    copied = collect or any(extra.matched(k) for k in methods)
    keys = {*spec, "draw_sha256", "scalar_checks", "methods", "joint"}
    keys |= ({"coin"} if p["supplements"] else set()) | ({"k10_pass_scores"} if collect else set())
    if set(row) != keys or any(row[k] != v for k, v in spec.items()):
        raise ValueError("cell mismatch")
    if set(row["methods"]) != set(methods) or {
        (c, k) for c, table in row["joint"].items() for k in table
    } != set(pairs):
        raise ValueError("missing or unexpected leg or contrast")
    for c, k in pairs:
        one = paths.view(row, c, k)
        stats.validate(one, tuple(one["methods"]), (PRIOR,))
    audits = row["scalar_checks"]
    expected = paths.audits(methods, copied)
    batches = (row["reps"] + paths.BATCH - 1) // paths.BATCH
    if (
        not run.valid_seed(row["draw_sha256"])
        or set(audits) != expected
        or audits["K10_full"] != int(spec["full_agentstats"])
        or any(
            type(audits[k]) is not int or not batches <= audits[k] <= row["reps"]
            for k in expected - {"K10_full"}
        )
    ):
        raise ValueError("missing or invalid scalar audits")
    if p["supplements"]:
        extra.coin_check(row["coin"], row["reps"])
    if collect:
        scores = row["k10_pass_scores"]
        if (
            len(scores) != min(row["reps"], extra.keep(row["reps"]))
            or any(type(v) is not float or abs(v) > extra.CAP for v in scores)
            or any(a < b for a, b in pairwise(scores))
        ):
            raise ValueError("invalid stored K10 scores")


def restore(directory: Path, key: str, p: Row, valid: Check | None = None) -> dict[int, Row]:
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
        body = dict(run=key, index=i, row=artifact["row"])
        if artifact != dict(**body, sha256=digest(body)):
            raise ValueError("modified or mismatched checkpoint")
        (valid or validate)(artifact["row"], p["cells"][i], p)
        restored[i] = artifact["row"]
    return restored


def drive(
    doc: Row,
    seed: str,
    directory: Path,
    work: Callable[[Row], Row],
    jobs: int,
    minutes: int | None,
    valid: Check | None = None,
) -> list[Row]:
    """Score every missing setting, saving each. A resumed job keeps every finished one."""
    if not 1 <= jobs <= 8 or (minutes is not None and minutes < 1):
        raise ValueError("invalid worker count or timeout")
    p = doc["protocol"]
    confirm = valid or validate
    key = run.checkpoint(directory, doc["registration"], seed)
    old = restore(directory, key, p, confirm)
    cells = p["cells"]
    missing = [i for i in range(len(cells)) if i not in old]
    print(f"Restored {len(old)}/{len(cells)} settings", flush=True)
    queue = iter(missing)
    done = len(old)
    drawn = 0
    start = last = monotonic()

    def next_job() -> int | None:
        if minutes is not None and monotonic() - start >= minutes * 60:
            return None
        return next(queue, None)

    def complete(i: int, row: Row) -> None:
        nonlocal last, done, drawn
        confirm(row, cells[i], p)
        run.save(directory, i, key, row)
        done += 1
        drawn += row["reps"]
        now = monotonic()
        if now - last > 300:
            guard(p)
            last = now
        if done % 10 == 0 or done == len(cells):
            rate = drawn / max(now - start, 1e-9)
            print(
                f"Completed {done}/{len(cells)} in {now - start:.1f}s, {rate:.0f} campaigns/s",
                flush=True,
            )

    if jobs == 1:
        while (i := next_job()) is not None:
            complete(i, work(cells[i]))
    elif missing:
        # Workers find the check by module name, also when this file runs as a script.
        ready: Any = import_module("bench.apex_eval").guard
        with ProcessPoolExecutor(max_workers=jobs, initializer=ready, initargs=(p,)) as pool:
            pending: dict[Any, int] = {}
            while True:
                while len(pending) < jobs and (i := next_job()) is not None:
                    pending[pool.submit(work, cells[i])] = i
                if not pending:
                    break
                ready, _ = wait(pending, return_when=FIRST_COMPLETED)
                for future in ready:
                    complete(pending.pop(future), future.result())
    if done != len(cells):
        raise TimeoutError("incomplete run")
    guard(p)
    if run.checkpoint(directory, doc["registration"], seed) != key:
        raise ValueError("changed checkpoints")
    saved = restore(directory, key, p, confirm)
    return [saved[i] for i in range(len(cells))]


def finish(doc: Row, randomness: str, rows: list[Row]) -> Row:
    """The pack of a complete run: the registration, the seed and every setting's counts."""
    p = doc["protocol"]
    if len(rows) != len(p["cells"]) or len({r["draw_sha256"] for r in rows}) != len(rows):
        raise ValueError("incomplete or duplicate study")
    checks: Counter[str] = Counter()
    for row, spec in zip(rows, p["cells"], strict=True):
        validate(row, spec, p)
        checks.update(row["scalar_checks"])
    out = dict(
        **doc,
        round=p["randomness"]["round"],
        randomness=randomness,
        seed=derive(doc["registration"], randomness),
        eligible_for_ci=False,
        evidence=p["evidence"],
        draws=sum(r["reps"] for r in rows),
        scalar_checks=dict(checks),
        rows=rows,
    )
    return dict(**out, pack_sha256=digest(out))


def chain(p: Row, directory: Path) -> None:
    """A later phase has to follow from the packs before it, read again from disk."""
    args = p["arguments"]
    schedule, choice = gather(p["mode"], p["phase"], directory)
    if digest(schedule) != digest(args.get("schedule")) or digest(choice) != digest(
        args.get("choice")
    ):
        raise ValueError("the registration does not follow from the packs before it")


def check(report: Row) -> Row:
    """The pack digest, its registration against the files as they are now, and its counts."""
    doc = {k: report[k] for k in ("protocol", "registration")}
    p = verify(doc)
    body = {k: v for k, v in report.items() if k != "pack_sha256"}
    if digest(body) != report["pack_sha256"] or digest(
        finish(doc, report["randomness"], report["rows"])
    ) != digest(report):
        raise ValueError("pack differs from its digest or its registration")
    return p


def execute(
    doc: Row,
    randomness: str,
    directory: Path,
    jobs: int = 4,
    minutes: int | None = None,
    *,
    base: Path = HERE,
) -> Row:
    """One phase from its registration to its pack. Raises TimeoutError when paused."""
    p = verify(doc)
    chain(p, base)
    seed = derive(doc["registration"], randomness)
    work = partial(paths.cell, seed=seed, **settings(p))
    rows = drive(doc, seed, directory, work, jobs, minutes)
    verify(doc)
    return finish(doc, randomness, rows)


def analyze(report: Row, leg: str | dict[str, str], other: str = paths.K10) -> Row:
    """The previous study's complete inference for one leg against one comparator.

    A mapping names the leg per design, which reads a dispatch map out of a development
    pack. The result has the previous report's rows, groups and overview, with the leg
    under the previous study's name for its scored dispatch.
    """
    p = report["protocol"]
    name = paths.K10 if other == paths.K10 or extra.matched(other) else "reference"
    rows = [
        paths.view(r, leg if isinstance(leg, str) else leg[f"{r['n']}:{r['m']}"], other)
        for r in report["rows"]
    ]
    inner = dict(
        methods=[name, PRIOR],
        candidates=[PRIOR],
        scope=p["scope"],
        cells=p["cells"],
        allocation=p["allocation"],
        extra_groups=p["extra_groups"],
    )
    return slack_eval.build_report(
        dict(protocol=inner, registration=report["registration"]), report["seed"], rows
    )


def gather(mode: str, phase: str, directory: Path) -> tuple[Row | None, Row | None]:
    """The schedule or the choice a later phase is registered with, rebuilt from the packs."""
    select: Any = import_module("bench.apex_select")
    if phase == "development":
        return None, None
    first = unpack(located(directory, mode, "development", "pack"))
    origin = mode if mode in paths.TRIALS else "development"
    if first["protocol"]["phase"] != "development" or first["protocol"]["mode"] != origin:
        raise ValueError("expected this mode's development pack")
    check(first)
    plan2 = select.schedule(first)
    if phase == "development2":
        return plan2, None
    second = None
    if plan2["settings"]:
        second = unpack(located(directory, mode, "development2", "pack"))
        check(second)
    choice = select.select(first, second)
    if digest(choice) != digest(read(located(directory, mode, phase, "choice"))):
        raise ValueError("the stored choice differs from the selection")
    return None, choice


def main(argv: Sequence[str] | None = None) -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("register", "run", "check"))
    cli.add_argument("mode", choices=paths.MODES)
    cli.add_argument("--phase", choices=paths.PHASES)
    cli.add_argument("--dir", type=Path, default=HERE)
    cli.add_argument("--round", type=int)
    cli.add_argument("--source")
    cli.add_argument("--counts", nargs=3, type=int, metavar=("HISTORICAL", "SYNTHETIC", "STRESS"))
    cli.add_argument("--per", type=int)
    cli.add_argument("--stage2-total", type=int)
    cli.add_argument("--stage2-basis", choices=("estimate", "bound"))
    cli.add_argument("--deep-reps", type=int)
    cli.add_argument("--randomness")
    cli.add_argument("--checkpoints", type=Path)
    cli.add_argument("--jobs", type=int, choices=range(1, 9))
    cli.add_argument("--minutes", type=int)
    cli.add_argument("--check", action="store_true")
    a = cli.parse_args(argv)
    trial = a.mode in paths.TRIALS
    if (trial and a.phase is None) or (not trial and a.phase not in (None, a.mode)):
        cli.error("--phase belongs to the trial modes smoke and tuning, and they need it")
    phase = a.phase or a.mode
    registering = (
        a.round,
        a.source,
        a.counts,
        a.per,
        a.stage2_total,
        a.stage2_basis,
        a.deep_reps,
    )
    running = (a.randomness, a.checkpoints, a.jobs, a.minutes)
    action = "check" if a.check and a.action == "run" else a.action
    try:
        lock = located(a.dir, a.mode, phase, "registration")
        out = located(a.dir, a.mode, phase, "pack")
        if action == "register":
            if a.round is None or any(v is not None for v in running) or a.check:
                cli.error("register with --round and before any randomness exists")
            schedule, choice = gather(a.mode, phase, a.dir)
            doc = register(
                arguments(
                    a.mode,
                    phase,
                    a.round,
                    counts=None if a.counts is None else (a.counts[0], a.counts[1], a.counts[2]),
                    per=a.per,
                    stage2_total=a.stage2_total,
                    stage2_basis=a.stage2_basis,
                    deep_reps=a.deep_reps,
                    schedule=schedule,
                    choice=choice,
                    source=a.source or SOURCE,
                )
            )
            write(lock, doc)
            print(
                "Registered", doc["registration"], "with", len(doc["protocol"]["cells"]), "settings"
            )
            return 0
        if any(v is not None for v in registering):
            cli.error("study configuration comes from the registration")
        if action == "check":
            if any(v is not None for v in running):
                cli.error("verification only")
            report = unpack(out)
            chain(check(report), a.dir)
            print("Verified", report["pack_sha256"])
            return 0
        if not a.randomness or a.checkpoints is None:
            cli.error("supply --randomness and --checkpoints")
        if (
            out.exists()
            or out.is_symlink()
            or out.resolve().is_relative_to(a.checkpoints.resolve())
        ):
            cli.error("the pack exists already or lies inside the checkpoints")
        try:
            report = execute(
                read(lock), a.randomness, a.checkpoints, a.jobs or 4, a.minutes, base=a.dir
            )
        except TimeoutError:
            print("Paused. Resume with identical inputs.")
            return EXIT_PAUSED
        pack(out, report)
        print("Packed", report["pack_sha256"], "with", report["draws"], "campaigns")
        return 0
    except (KeyError, ValueError, TypeError, ArithmeticError, ImportError, OSError) as exc:
        print(f"Refused. {exc}", file=sys.stderr)
        return EXIT_REFUSED


if __name__ == "__main__":
    raise SystemExit(main())
