"""Choose the registered shifts of the Apex finalists on tuning draws. Research only.

Nothing measured here is evidence. Every draw comes from the domain apex-tuning/3. The
seed of a stream is the SHA-256 of apex-tuning/3/<stream>/<setting key>, where the key is
study/stage/source/tasks/points/shape/layout. The settings are the 1,084 of the benchmark
(bench.next_eval.grid), each with equal weight inside its pool, as in the benchmark.

Steps, each a subcommand that writes into a working directory outside the repository:

scan      Stream scan. Per design one shared pass per batch carries shift(16,16) and
          plus(16,16), the least retiring member of each family. Every shift (e, l) from
          -12 to 16 of both families is then decided from the stored look features,
          which is exact up to float ties because a smaller shift never retires later.
          Float ties are not replayed in this step.
choose    The deterministic rule below, applied to the scan.
confirm   Stream confirm. The chosen candidates, slack_stop and K10 on fresh draws of
          every setting through the checked scorer, with exact replay of float ties.
deep      Stream deep. More draws for every setting whose mean launch count in confirm
          reached 19.3 for some chosen candidate.
guard     Stream guard. The guard setting on 200,000 draws.
report    Join everything into the record that the lock builder reads.

Rule. For each design and each family (shift, plus) and each level 19.3, 19.4, 19.5 and
19.6, take the shift (e, l) with the largest scan gain over slack_stop on the alternatives
without swaps, among those whose largest scan mean launch count over the design's
settings is at most the level, whose gain is positive and for which no historical
setting is more than 0.2 points below slack_stop beyond two standard errors. Ties go to
the lower peak, then the smaller |e| + |l|, then the smaller (e, l). A level with no such
shift adds nothing. Add plus(0,0), and the uniform shift(k,k) with the largest positive k
whose scan peak is at most 19.5. Drop repeats. A candidate enters the list only if, on the
fresh confirm and deep draws pooled per setting, with at least 20,000 draws in every
setting, its largest mean launch count is at most 19.6.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from hashlib import sha256
from importlib import import_module
from math import sqrt
from pathlib import Path
from time import monotonic
from typing import Any

from bench import apex_stop_lock, next_eval, night_k10, night_stress, slack_stop
from bench.apex_stop_paths import accumulate, score_many
from bench.apex_stop_state import (
    HIGHEST,
    LATE,
    LOWEST,
    PREVIOUS,
    Policy,
    build,
    label,
    parse,
)
from bench.centered_confirmation import boundary
from bench.edge_stop_features import RADIUS, SIXTEENTHS
from bench.edge_stop_paths import encode_rows
from bench.slack_stop_model import LOOKS, WIDTH
from bench.sparse_arrays import Design
from bench.tuned.archive import dump
from bench.v21_compare import gate
from bench.v21_worlds import generate

VERSION = "apex-shortlist/1"
DOMAIN = "apex-tuning/3"
DESIGNS = ((100, 2), (100, 3), (200, 2), (200, 3))
FAMILIES = ("shift", "plus")
SHIFTS = tuple(range(LOWEST, HIGHEST + 1))
LEVELS = (19.3, 19.4, 19.5, 19.6)
UNIFORM_LEVEL = 19.5
LIMIT = 19.6
DEEP = 19.3
TOLERANCE = 0.002
BATCH = 4000
GUARD = "core/transfer/oa-tool-from201/100/2/identical/whole_round_bootstrap"
SCOPE = (
    "Tuning draws on the benchmark's own laws, used to choose which shifts are registered. "
    "Not evidence. Standard errors cover simulation noise only, and the scan values were "
    "used for the choice, so they are optimistic for the chosen shifts."
)
Row = dict[str, Any]


def group(spec: Row) -> str:
    if spec["study"] == "stress":
        if spec["target"] is None:
            return "stress_boundary"
        return "swap" if spec["shape"].startswith("swap_") else "no_swap"
    if spec["target"] is None:
        return "core_boundary"
    return "synthetic" if spec["layout"] == "independent" else "historical"


def settings(n: int, m: int) -> list[Row]:
    plan = next_eval.grid("development", (20000, 20000, 20000), "all", next_eval.DESIGN_KEYS)
    if len(plan) != 1084:
        raise ValueError("incomplete benchmark grid")
    rows: list[Row] = []
    for r in plan:
        if (r["n"], r["m"]) == (n, m):
            key = "/".join(
                str(r[k]) for k in ("study", "stage", "source", "n", "m", "shape", "layout")
            )
            rows.append(r | dict(key=key, group=group(r)))
    return rows


def generator(stream: str, key: str) -> Any:
    np = import_module("numpy")
    seed = sha256(f"{DOMAIN}/{stream}/{key}".encode()).digest()
    return np.random.Generator(np.random.PCG64(int.from_bytes(seed, "big")))


def draw(spec: Row, rng: Any, reps: int) -> tuple[Design, Any, Any]:
    d = Design(spec["source"], spec["n"], spec["m"])
    hist = None if spec["layout"] == "independent" else night_stress.panel(d.cell, d.tasks)
    if spec["study"] == "stress":
        a, b = night_stress.draw(spec, hist, rng, reps)
    elif spec["shape"] == "heterogeneous":
        a, b = boundary(d, rng, reps)
    else:
        a, b = generate(d, spec["shape"], hist, rng, reps)
    a.setflags(write=False)
    b.setflags(write=False)
    return d, a, b


def family(n: int, m: int, kind: str, early: int, late: int) -> Policy:
    name = PREVIOUS if (kind, early, late) == ("shift", 0, 0) else label(kind, early, late)
    return build(slack_stop.policy(n, m), name, apex_stop_lock.tables(n, m))


def surface(d: Design, a: Any, b: Any, target: int | None) -> Row:
    """Launches and correct verdicts of every shift of both families on one batch."""
    np = import_module("numpy")
    n, m = d.tasks, d.points
    tops = tuple(family(n, m, kind, HIGHEST, HIGHEST) for kind in FAMILIES)
    batch = accumulate(d, a, b, tops)
    previous = slack_stop.policy(n, m)
    cuts = np.asarray(previous.cuts, np.int32)
    steps = np.asarray(SHIFTS, np.int32)
    out: Row = dict(edge=int(batch.edge.any(0).sum()))
    first = np.full((len(FAMILIES), 2, len(a), len(SHIFTS)), 99, np.int8)
    for j, t in enumerate(LOOKS):
        code = encode_rows(batch.features[j], t)
        cut = cuts[j, code.group]
        finite = (cut != -1) & (cut != WIDTH - 1)
        moved = np.where(
            finite[:, None], np.clip(cut[:, None] + steps[None, :], -1, WIDTH - 1), cut[:, None]
        )
        gap = moved - code.distance[:, None]
        for k, top in enumerate(tops):
            vector = np.asarray(top.base.effects, np.int32)
            change = np.zeros(len(a), np.int32)
            for term in code.effects:
                change += vector[term]
            change //= SIXTEENTHS
            retire = gap + np.where(abs(gap) <= RADIUS, change[:, None], 0) < 0
            slot = first[k, int(t in LATE)]
            slot[retire & (slot == 99)] = t
    for k, kind in enumerate(FAMILIES):
        stop = np.minimum(first[k, 0][:, :, None], first[k, 1][:, None, :]).astype(np.int16)
        limit = batch.launches[k].astype(np.int16)[:, None, None]
        early = 2 * stop + 1 < limit
        cost = np.where(early, 2 * stop + 1, limit).astype(np.int64)
        out[kind] = dict(cost=cost.sum(0), square=(cost * cost).sum(0))
        if target is not None:
            hit = ~early & (batch.verdict[k] == target)[:, None, None]
            out[kind]["hit"] = hit
    if target is not None:
        zero = SHIFTS.index(0)
        base = out["shift"]["hit"][:, zero, zero][:, None, None]
        for kind in FAMILIES:
            hit = out[kind].pop("hit")
            out[kind].update(
                hits=hit.sum(0), wins=(hit & ~base).sum(0), losses=(~hit & base).sum(0)
            )
    return out


def scan(n: int, m: int, reps: int, work: Path) -> None:
    """Checkpointed scan of one design. Arrays are [setting, family, e, l]."""
    np = import_module("numpy")
    rows = settings(n, m)
    path = work / f"scan_{n}_{m}.npz"
    shape = (len(rows), len(FAMILIES), len(SHIFTS), len(SHIFTS))
    names = ("cost", "square", "hits", "wins", "losses")
    data = {k: np.zeros(shape, np.int64) for k in names}
    edges = np.zeros(len(rows), np.int64)
    done = 0
    if path.exists():
        with np.load(path) as old:
            if int(old["reps"]) != reps:
                raise ValueError("checkpoint of another scan")
            data = {k: old[k].copy() for k in names}
            edges, done = old["edges"].copy(), int(old["done"])
    start = monotonic()
    for i in range(done, len(rows)):
        spec = rows[i]
        rng = generator("scan", spec["key"])
        for offset in range(0, reps, BATCH):
            d, a, b = draw(spec, rng, min(BATCH, reps - offset))
            part = surface(d, a, b, spec["target"])
            edges[i] += part["edge"]
            for k, kind in enumerate(FAMILIES):
                for name, value in part[kind].items():
                    data[name][i, k] += value
        if (i + 1) % 20 == 0 or i + 1 == len(rows):
            np.savez(path, reps=reps, done=i + 1, edges=edges, **data)
            print(f"scan {n}:{m} {i + 1}/{len(rows)} {monotonic() - start:.0f}s", flush=True)


def scanned(n: int, m: int, work: Path) -> Row:
    """Peak cost, pooled gains and the historical guard of every scanned shift."""
    np = import_module("numpy")
    rows = settings(n, m)
    with np.load(work / f"scan_{n}_{m}.npz") as z:
        if int(z["done"]) != len(rows):
            raise ValueError("incomplete scan")
        reps = int(z["reps"])
        cost, wins, losses, edges = z["cost"] / reps, z["wins"], z["losses"], z["edges"]
    groups = np.array([r["group"] for r in rows])
    diff = (wins - losses) / reps
    spread = np.sqrt(np.maximum((wins + losses) / reps - diff**2, 0) / reps)
    hist = groups == "historical"
    out: Row = dict(reps=reps, settings=len(rows), float_ties=int(edges.sum()))
    for k, kind in enumerate(FAMILIES):
        peak = cost[:, k].max(0)
        short = (diff[hist, k] + 2 * spread[hist, k] < -TOLERANCE).sum(0)
        out[kind] = dict(
            peak=np.round(peak, 4).tolist(),
            no_swap=np.round(100 * diff[groups == "no_swap", k].mean(0), 4).tolist(),
            swap=np.round(100 * diff[groups == "swap", k].mean(0), 4).tolist(),
            historical_min=np.round(100 * diff[hist, k].min(0), 4).tolist(),
            historical_short=short.tolist(),
        )
    return out


def choose(scan_row: Row) -> list[Row]:
    """The rule of the module text, applied to one design's scan."""
    picks: list[Row] = [dict(name=label("plus", 0, 0), reason="plain plus")]
    for kind in FAMILIES:
        table = scan_row[kind]
        for level in LEVELS:
            best: tuple[float, float, int, int, int] | None = None
            for i, e in enumerate(SHIFTS):
                for j, late in enumerate(SHIFTS):
                    if kind == "shift" and e == late == 0:
                        continue
                    if (
                        table["peak"][i][j] > level
                        or table["historical_short"][i][j]
                        or table["no_swap"][i][j] <= 0
                    ):
                        continue
                    rank = (
                        -table["no_swap"][i][j],
                        table["peak"][i][j],
                        abs(e) + abs(late),
                        e,
                        late,
                    )
                    if best is None or rank < best:
                        best = rank
            if best is not None:
                name = label(kind, best[3], best[4])
                picks.append(dict(name=name, reason=f"{kind} at {level}"))
    table = scan_row["shift"]
    uniform = [k for i, k in enumerate(SHIFTS) if k > 0 and table["peak"][i][i] <= UNIFORM_LEVEL]
    if uniform:
        picks.append(dict(name=label("shift", max(uniform), max(uniform)), reason="uniform"))
    merged: dict[str, Row] = {}
    for pick in picks:
        if pick["name"] in merged:
            merged[pick["name"]]["reason"] += "; " + pick["reason"]
        else:
            merged[pick["name"]] = dict(pick)
    return list(merged.values())


def measure(spec: Row, names: tuple[str, ...], stream: str, reps: int) -> Row:
    """Chosen candidates, slack_stop and K10 on the same fresh draws of one setting."""
    np = import_module("numpy")
    n, m, target = spec["n"], spec["m"], spec["target"]
    rules = tuple(family(n, m, *parse_name(v)) for v in names)
    rng = generator(stream, spec["key"])
    out: Row = dict(key=spec["key"], group=spec["group"], reps=reps, replays=0)
    stats: dict[str, Row] = {
        v: dict(cost=0, square=0, passed=0, blocked=0, hits=0, slack=[0, 0], k10=[0, 0])
        for v in names
    }
    k10_hits = 0
    for offset in range(0, reps, BATCH):
        d, a, b = draw(spec, rng, min(BATCH, reps - offset))
        answers = score_many(d, a, b, rules, checks=1)
        reference = night_k10.score(d, a, b, gate(), full=False).verdict
        legs = dict(zip(names, answers, strict=True))
        for v, (result, count) in legs.items():
            row = stats[v]
            cost = result.launches.astype(np.int64)
            row["cost"] += int(cost.sum())
            row["square"] += int((cost * cost).sum())
            row["passed"] += int((result.verdict == 1).sum())
            row["blocked"] += int((result.verdict == -1).sum())
            out["replays"] += count
            if target is None:
                continue
            hit = result.verdict == target
            row["hits"] += int(hit.sum())
            for other, base in (
                ("slack", legs[PREVIOUS][0].verdict == target),
                ("k10", reference == target),
            ):
                row[other][0] += int((hit & ~base).sum())
                row[other][1] += int((~hit & base).sum())
        if target is not None:
            k10_hits += int((reference == target).sum())
    return out | dict(k10_hits=k10_hits, methods=stats)


def parse_name(name: str) -> tuple[str, int, int]:
    kind, early, late = parse(name)
    return ("shift", 0, 0) if kind == PREVIOUS else (kind, early, late)


def run(rows: list[Row], names: tuple[str, ...], stream: str, reps: int, path: Path) -> None:
    done: list[Row] = json.loads(path.read_text()) if path.exists() else []
    start = monotonic()
    for i in range(len(done), len(rows)):
        done.append(measure(rows[i], names, stream, reps))
        if (i + 1) % 20 == 0 or i + 1 == len(rows):
            path.write_text(json.dumps(done))
            print(f"{path.name} {i + 1}/{len(rows)} {monotonic() - start:.0f}s", flush=True)


def chosen(n: int, m: int, work: Path) -> tuple[str, ...]:
    picks = json.loads((work / "choice.json").read_text())[f"{n}:{m}"]["picks"]
    return (PREVIOUS, *(p["name"] for p in picks))


def pooled(n: int, m: int, work: Path) -> list[Row]:
    """Confirm and deep draws of each setting added together."""
    rows: list[Row] = json.loads((work / f"confirm_{n}_{m}.json").read_text())
    deep = work / f"deep_{n}_{m}.json"
    more = {r["key"]: r for r in json.loads(deep.read_text())} if deep.exists() else {}
    out: list[Row] = []
    for r in rows:
        extra = more.get(r["key"])
        if extra is not None:
            r = dict(
                r,
                reps=r["reps"] + extra["reps"],
                replays=r["replays"] + extra["replays"],
                k10_hits=r["k10_hits"] + extra["k10_hits"],
            )
            r["methods"] = {
                v: {
                    k: [x + y for x, y in zip(value, extra["methods"][v][k], strict=True)]
                    if isinstance(value, list)
                    else value + extra["methods"][v][k]
                    for k, value in row.items()
                }
                for v, row in r["methods"].items()
            }
        out.append(r)
    return out


def needs_more(n: int, m: int, work: Path) -> list[str]:
    rows: list[Row] = json.loads((work / f"confirm_{n}_{m}.json").read_text())
    return [
        r["key"] for r in rows if max(v["cost"] for v in r["methods"].values()) >= DEEP * r["reps"]
    ]


def gain(rows: list[Row], name: str, other: str) -> tuple[float, float]:
    """Pooled paired gain in points, each setting with equal weight, and its standard error."""
    if not rows:
        return 0.0, 0.0
    total = spread = 0.0
    for r in rows:
        wins, losses = r["methods"][name][other]
        mean = (wins - losses) / r["reps"]
        total += mean
        spread += max((wins + losses) / r["reps"] - mean * mean, 0) / r["reps"]
    return 100 * total / len(rows), 100 * sqrt(spread) / len(rows)


def worst(rows: list[Row], name: str, other: str) -> Row:
    found: Row = dict(setting=None, gain=0.0, se=0.0, short=0)
    best = None
    for r in rows:
        value, se = gain([r], name, other)
        found["short"] += int(value + 2 * se < -100 * TOLERANCE)
        if best is None or value < best:
            best = value
            found.update(setting=r["key"], gain=round(value, 4), se=round(se, 4))
    return found


def summary(rows: list[Row], name: str) -> Row:
    """One candidate's record over the design's settings."""
    peak: Row = dict(mean=0.0)
    over = {str(level): 0 for level in (19.3, LIMIT)}
    for r in rows:
        row = r["methods"][name]
        mean = row["cost"] / r["reps"]
        for level in over:
            over[level] += int(mean > float(level))
        if mean > peak["mean"]:
            se = sqrt(max(row["square"] / r["reps"] - mean * mean, 0) / r["reps"])
            peak = dict(setting=r["key"], mean=round(mean, 4), se=round(se, 4), reps=r["reps"])
    out: Row = dict(
        peak=peak,
        settings_over=over,
        mean_cost=sum(r["methods"][name]["cost"] / r["reps"] for r in rows) / len(rows),
    )
    pools = {
        "no_swap": [r for r in rows if r["group"] == "no_swap"],
        "swap": [r for r in rows if r["group"] == "swap"],
        "alternatives": [r for r in rows if r["group"] in ("no_swap", "swap")],
        "historical": [r for r in rows if r["group"] == "historical"],
        "synthetic": [r for r in rows if r["group"] == "synthetic"],
    }
    for other in ("slack", "k10"):
        out["gain_over_" + other] = {
            k: [round(x, 4) for x in gain(v, name, other)] for k, v in pools.items()
        }
        out["historical_min_over_" + other] = worst(pools["historical"], name, other)
    return out


def report(work: Path) -> Row:
    """The record: scan surfaces, the choice, fresh measurements and the final lists."""
    choice = json.loads((work / "choice.json").read_text())
    guard_path = work / "guard.json"
    guard: list[Row] = json.loads(guard_path.read_text()) if guard_path.exists() else []
    designs: Row = {}
    lists: dict[str, list[str]] = {}
    for n, m in DESIGNS:
        key = f"{n}:{m}"
        rows = pooled(n, m, work)
        names = chosen(n, m, work)
        if any(r["reps"] < 20000 for r in rows) or len(rows) != len(settings(n, m)):
            raise ValueError("every setting needs at least 20,000 fresh draws")
        measured = {v: summary(rows, v) for v in names}
        kept = [v for v in names if v == PREVIOUS or measured[v]["peak"]["mean"] <= LIMIT]
        lists[key] = kept
        for v in names:
            measured[v]["locked"] = v in kept
            if guard and (n, m) == (100, 2):
                measured[v]["guard_setting"] = dict(
                    reps=guard[0]["reps"],
                    over_k10=[round(x, 4) for x in gain(guard, v, "k10")],
                    over_slack=[round(x, 4) for x in gain(guard, v, "slack")],
                    mean_cost=round(guard[0]["methods"][v]["cost"] / guard[0]["reps"], 4),
                )
        designs[key] = dict(
            scan=choice[key]["scan"],
            picks=choice[key]["picks"],
            fresh=dict(
                settings=len(rows),
                draws=sum(r["reps"] for r in rows),
                deep_settings=sum(r["reps"] > 20000 for r in rows),
                exact_replays=sum(r["replays"] for r in rows),
            ),
            candidates=measured,
        )
    return dict(
        version=VERSION,
        eligible_for_ci=False,
        scope=SCOPE,
        domain=DOMAIN,
        streams=dict(scan="scan", fresh=["confirm", "deep"], guard="guard"),
        rule=dict(
            levels=list(LEVELS),
            uniform_level=UNIFORM_LEVEL,
            limit=LIMIT,
            deep_from=DEEP,
            historical_tolerance_points=100 * TOLERANCE,
            shifts=[LOWEST, HIGHEST],
            guard_setting=GUARD,
        ),
        candidates=lists,
        designs=designs,
    )


def main(argv: Sequence[str] | None = None) -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("step", choices=("scan", "choose", "confirm", "deep", "guard", "report"))
    cli.add_argument("--work", type=Path, required=True)
    cli.add_argument("--design", action="append", choices=[f"{n}:{m}" for n, m in DESIGNS])
    cli.add_argument("--reps", type=int, default=20000)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args(argv)
    work: Path = args.work
    picked = [d for d in DESIGNS if not args.design or f"{d[0]}:{d[1]}" in args.design]
    if args.step == "scan":
        for n, m in picked:
            scan(n, m, args.reps, work)
    elif args.step == "choose":
        doc: Row = {}
        for n, m in DESIGNS:
            row = scanned(n, m, work)
            doc[f"{n}:{m}"] = dict(scan=row, picks=choose(row))
        (work / "choice.json").write_text(json.dumps(doc))
        for key, value in doc.items():
            print(key, [p["name"] for p in value["picks"]])
    elif args.step == "confirm":
        for n, m in picked:
            run(
                settings(n, m),
                chosen(n, m, work),
                "confirm",
                args.reps,
                work / f"confirm_{n}_{m}.json",
            )
    elif args.step == "deep":
        for n, m in picked:
            keys = set(needs_more(n, m, work))
            rows = [r for r in settings(n, m) if r["key"] in keys]
            run(rows, chosen(n, m, work), "deep", args.reps, work / f"deep_{n}_{m}.json")
    elif args.step == "guard":
        rows = [r for r in settings(100, 2) if r["key"] == GUARD]
        run(rows, chosen(100, 2, work), "guard", args.reps, work / "guard.json")
    else:
        if args.out is None:
            cli.error("report needs --out")
        with args.out.open("xb") as file:
            file.write(dump(report(work)) + b"\n")
        print("Wrote", args.out)


if __name__ == "__main__":
    main()
