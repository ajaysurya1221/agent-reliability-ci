"""Paired stream inference for the launch-ledger experiment. See LEDGER_PROTOCOL.md."""

from __future__ import annotations

from collections import defaultdict
from importlib import import_module
from itertools import groupby
from pathlib import Path
from typing import Any

from arci.launch_ledger import CAPACITY, advance, limit
from bench import ledger_study as ls
from bench import night_eval_stats as stats
from bench.night_eval_stats import Row
from bench.slack_select import REQUIRED

# One-sided simultaneous error allocation. Only the corrected 60-credit leg qualifies.
POWER = 0.015 / (144 + 12 + 3)
COST = 0.015 / 1084
DIRECTION = 0.02 / 648


def project(rows: Any, order: Any, capacity: int = 60, legacy: bool = False) -> tuple[Any, Any]:
    """Bank per independent row. Look up frozen deadlines before accessing each column."""
    np = import_module("numpy")
    n, width, _ = rows.shape
    if capacity not in (0, 22, 60, 200) or order.shape != (n, width):
        raise ValueError("unexpected ledger configuration")
    if not np.all(np.sort(order, axis=1) == np.arange(width)):
        raise ValueError("each stream needs a permutation")
    if legacy:
        caps = [min(41, 19 + 2 * (a // 2)) for a in range(capacity + 1)]
    elif capacity == CAPACITY:
        caps = [limit(a) for a in range(capacity + 1)]
    else:
        caps = [min(41, 19 + 2 * ((a + 1) // 2)) for a in range(capacity + 1)]
    # Admission is unchanged by the eventual outcome. Derive the production
    # transition table directly from the same function used by the CLI.
    table = np.full((capacity + 1, 42, 2), -1, dtype=np.int16)
    for a, cap in enumerate(caps):
        for charge in range(3, cap + 1, 2):
            for earn in (False, True):
                table[a, charge, int(earn)] = (
                    advance(a, charge, earn=earn)
                    if capacity == CAPACITY
                    else min(capacity if earn else a, a + 20 - charge)
                )
    deadlines = np.array(caps, dtype=np.int16)
    verdict = np.empty((n, width), dtype=np.uint8)
    cost = np.empty_like(verdict)
    bank = np.zeros(n, dtype=np.int16)
    index = np.arange(n)
    prefix = np.zeros(n, dtype=np.int64)
    trough = prefix.copy()
    for pos in range(width):
        ceiling = deadlines[bank]
        col = order[:, pos]
        full = rows[index, col, 0]
        used = np.minimum(full, ceiling)
        code = np.where(full <= ceiling, rows[index, col, 1], 1)
        verdict[index, col] = code
        cost[index, col] = used
        bank = table[bank, used, (code != 3).astype(np.int8)]
        prefix += used - 20
        trough = np.minimum(trough, prefix)
        if (bank < 0).any() or (prefix > 0).any() or (prefix - trough > capacity).any():
            raise ArithmeticError("launch accounting violation")
    return verdict, cost


def groups_for(name: str, cells: list[Row]) -> dict[str, list[int]]:
    groups: dict[str, list[int]] = defaultdict(list)
    for i, r in enumerate(cells):
        if r["target"] is None:
            continue
        groups["all"].append(i)
        groups[f"{r['n']}:{r['m']}"].append(i)
        if name == "historical":
            groups[r["stage"] + "/endpoint/" + r["shape"]].append(i)
        if name == "stress":
            swaps = "swap" if r["shape"].startswith("swap") else "no-swap"
            for key in (swaps, r["layout"], r["shape"], swaps + "/" + r["layout"]):
                groups[key].append(i)
        if "family" in r:
            groups[r["family"]].append(i)
            if r["family"] == "loss_curve" and r["quarters"] in (2, 3, 5):
                for pair in ("AB", "DB"):
                    if r["population"] in pair:
                        groups[pair].append(i)
                        groups[pair + "/" + str(r["quarters"])].append(i)
    return dict(groups)


def summarize(name: str, cells: list[Row], data: Any, seed: str) -> Row:
    """Store sufficient integer counts. Aggregate contrasts use independent streams."""
    np = import_module("numpy")
    repeats, width, _ = data.shape
    if width != len(cells) or data.shape[2] != 5 or data.dtype != np.uint8:
        raise ValueError("invalid campaign grid")
    targets = np.array([-1 if r["target"] is None else r["target"] + 1 for r in cells])
    hist = np.zeros((width, 42), dtype=np.int64)
    directions = np.zeros((width, 4), dtype=np.int64)
    joint = np.zeros((width, 2), dtype=np.int64)
    group = groups_for(name, cells)
    metrics: dict[str, Row] = defaultdict(dict)
    contrasts: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    rng = np.random.Generator(np.random.PCG64(int(ls.digest(["order", seed, name]), 16)))
    for start in range(0, repeats, ls.BLOCK):
        tape = data[start : start + ls.BLOCK]
        natural = tape[:, :, 0]
        count = len(tape)
        for j in (0, 2):
            x = tape[:, :, j]
            if (x < 3).any() or (x > 41).any() or (x % 2 == 0).any():
                raise ValueError("invalid natural stop")
        if (tape[:, :, [1, 3, 4]] > 3).any():
            raise ValueError("invalid verdict code")
        order = rng.permuted(np.broadcast_to(np.arange(width), (count, width)), axis=1)
        verdict, cost = project(tape, order)
        if (verdict != np.where(natural == cost, tape[:, :, 1], 1)).any():
            raise ArithmeticError("ledger changed an observed verdict")
        correct = verdict == targets
        k10 = tape[:, :, 4] == targets
        for j in range(4):
            directions[:, j] += (verdict == j).sum(axis=0)
        hist += np.bincount((cost + 42 * np.arange(width)).ravel(), minlength=width * 42).reshape(
            width, 42
        )
        joint[:, 0] += (correct & ~k10).sum(axis=0)
        joint[:, 1] += (k10 & ~correct).sum(axis=0)

        def add(label: str, values: Any) -> None:
            contrasts[label][0] += int(values.sum())
            contrasts[label][1] += int((values * values).sum())

        if name == "historical":
            for key in REQUIRED:
                if key in group:
                    idx = group[key]
                    add(key, correct[:, idx].sum(1) - k10[:, idx].sum(1))
        if name in ("stress", "low"):
            add("vs_K10", correct.sum(1) - k10.sum(1))
            add("retention", correct.sum(1) - (tape[:, :, 1] == targets).sum(1))

        def record(
            key: str, v: Any, c: Any, *, capped: bool = False, demand: Any = natural
        ) -> None:
            hit = v == targets
            for label, idx in group.items():
                if label != "all" and key not in ("ledger", "apex", "K10", "slack_stop"):
                    continue
                stat = metrics[label].setdefault(
                    key, dict(correct=0, wrong=0, launches=0, cut=0, errors=0)
                )
                stat["correct"] += int(hit[:, idx].sum())
                known = v[:, idx]
                stat["wrong"] += int((known == 2 - targets[idx]).sum())
                stat["errors"] += int((known == 3).sum())
                stat["launches"] += int(c[:, idx].sum())
                if capped:
                    stat["cut"] += int((demand[:, idx] > c[:, idx]).sum())

        record("ledger", verdict, cost, capped=True)
        record("apex", tape[:, :, 1], natural)
        record("slack_stop", tape[:, :, 3], tape[:, :, 2])
        record("K10", tape[:, :, 4], np.full_like(natural, 20))
        record(
            "hard19",
            np.where(natural <= 19, tape[:, :, 1], 1),
            np.minimum(natural, 19),
            capped=True,
        )
        for key, capacity, legacy in (
            ("original", 60, True),
            ("C22", 22, False),
            ("C200", 200, False),
        ):
            record(key, *project(tape, order, capacity, legacy), capped=True)
        # Fixed contiguous runs of similar laws stress the effect of order.
        cluster = np.broadcast_to(np.arange(width), (count, width))
        record("clustered", *project(tape, cluster), capped=True)
        record("reverse", *project(tape, cluster[:, ::-1]), capped=True)
        first = order[:, 0]
        ix = np.arange(count)
        if name in ("stress", "low", "historical"):
            add("cold_correct", correct[ix, first].astype(np.int64))
            add("cold_cut", (natural[ix, first] > 19).astype(np.int64))
    for k, idx in group.items():
        for r in metrics[k].values():
            r["draws"] = repeats * len(idx)
            r["rate"] = r["correct"] / r["draws"]
            r["mean"] = r["launches"] / r["draws"]
    limits: Row = {}
    for key, (total, squares) in contrasts.items():
        if key.startswith("cold_"):
            limits[key] = dict(count=total, streams=repeats)
            continue
        size = width if key.startswith("vs_") or key == "retention" else len(group[key])
        span = size if key == "retention" else 2 * size
        bound = (total / repeats - stats.bernstein(total, squares, repeats, span, POWER)) / size
        limits[key] = dict(
            sum=total,
            squares=squares,
            streams=repeats,
            per_stream=size,
            lower=bound,
            gap=total / repeats / size,
        )
    summary: list[Row] = []
    for i, r in enumerate(cells):
        h = hist[i].tolist()
        counts = directions[i].tolist()
        item: Row = dict(
            index=i, hist=h, counts=counts, mean=sum(j * v for j, v in enumerate(h)) / repeats
        )
        if name in ("stress", "other", "historical"):
            item["upper"] = stats.costs(h, "ledger", COST)["upper"]
            if r["layout"] in ("taskwise", "independent"):
                item["error"] = [
                    dict(
                        code=sign + 1,
                        upper=stats.cp_upper(counts[sign + 1], repeats, DIRECTION),
                        allowed=1 / (40 if r["n"] == 100 else 72 if sign == 1 else 50),
                    )
                    for sign in (1, -1)
                    if sign != r["target"]
                ]
            if name == "historical":
                win, loss = map(int, joint[i])
                item["guard"] = stats.paired(win, loss, repeats, POWER, iid=True)
        summary.append(item)
    return dict(streams=repeats, groups=dict(metrics), limits=limits, cells=summary)


def checks(results: Row) -> Row:
    benchmark = [cell for k in ("stress", "other", "historical") for cell in results[k]["cells"]]
    directions = [e for cell in benchmark for e in cell.get("error", [])]
    guards = [cell["guard"]["lower"] for cell in results["historical"]["cells"]]
    endpoints = [results["historical"]["limits"][k]["lower"] for k in REQUIRED]
    if (len(benchmark), len(directions), len(guards), len(endpoints)) != (1084, 648, 144, 12):
        raise ValueError("incomplete qualification families")
    return dict(
        window=True,
        cap=True,
        peak=max(c["upper"] for c in benchmark) <= 20,
        directions=all(e["upper"] <= e["allowed"] for e in directions),
        guards=min(guards) > -0.01,
        endpoints=min(endpoints) > 0,
        lead=results["stress"]["limits"]["vs_K10"]["lower"] > 0,
        retention=results["stress"]["limits"]["retention"]["lower"] > -0.01,
        low_retention=results["low"]["limits"]["retention"]["lower"] > -0.01,
    )


def report(doc: Row, seed: str, root: Path, tape_hash: str) -> Row:
    np = import_module("numpy")
    p = doc["protocol"]
    roster = ls.roster(p["trial"])
    results: Row = {}
    for name, batch in groupby(ls.jobs(doc, seed, root), key=lambda job: job.section):
        cells = roster[name]
        data = np.empty((p["counts"][name], len(cells), 5), dtype=np.uint8)
        for job in batch:
            data[job.offset : job.offset + job.count, job.index, :] = np.frombuffer(
                ls.unpack(job), dtype=np.uint8
            ).reshape(-1, 5)
        results[name] = summarize(name, cells, data, seed)
        if name == "outside":
            # One law alone, in independent blocks of 200 campaigns, including boundaries.
            sustained: Row = {}
            for i, cell in enumerate(cells):
                series = data[:, i, :].reshape(-1, min(200, len(data)), 5)
                order = np.broadcast_to(np.arange(series.shape[1]), series.shape[:2])
                verdict, cost = project(series, order)
                target = cell["target"]
                sustained[cell["key"]] = dict(
                    mean=float(cost.mean()),
                    cuts=int((cost < series[:, :, 0]).sum()),
                    correct=None if target is None else int((verdict == target + 1).sum()),
                )
            results[name]["persistent"] = sustained
        del data
    if results.keys() != roster.keys():
        raise ValueError("missing study cohort")
    flags = {} if p["trial"] else checks(results)
    return dict(
        registration=doc["registration"],
        seed=seed,
        trial=p["trial"],
        tapes=tape_hash,
        checks=flags,
        simulation_pass=bool(flags) and all(flags.values()),
        live_authorized=False,
        eligible_for_ci=False,
        results=results,
    )
