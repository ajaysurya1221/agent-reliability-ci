"""Score a sealed v8 candidate, on exactly the comparator's unseen draws."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
from importlib import import_module
from math import log, sqrt
from pathlib import Path
from time import monotonic, sleep
from typing import Any

from arci.change_tuned import TunedState, build_rule
from arci.schema import Verdict
from bench.centered_compare import summarize, transfer
from bench.centered_dev import panels
from bench.centered_worlds import OBF, POCOCK, POWER, Result
from bench.sparse_arrays import Design
from bench.tuned.archive import digest, dump, read, write
from bench.tuned_history import History
from bench.v8_comparators import BATCH, METHODS, REPS, STAGES, VERSION, Job, batches, jobs, pin

REGISTRATION = "f04d9433575b766cf52a2e1ab437f4473699db7056eef06e1916bb89c6e57a83"
ROOT = Path(__file__).parent
CHECKS = 2
POWER_ALPHA = 0.025
COST_ALPHA = 0.025


def identity(lock: Path) -> str:
    return sha256(dump(read(lock))).hexdigest()


def registered(lock: Path, fingerprint: str) -> dict[str, Any]:
    if pin() != REGISTRATION or identity(lock) != fingerprint:
        raise ValueError("incorrect registration")
    record = read(lock)
    if record["protocol_sha256"] != REGISTRATION:
        raise ValueError("policy does not reference this benchmark")
    module = ROOT.parent / "src/arci/_v8_tables.py"
    if sha256(module.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != record["module_sha256"]:
        raise ValueError("unrecognized module")
    return record["policies"]


def audit(d: Design, a: Any, b: Any, r: Result, count: int) -> None:
    """Compare native v8 decisions including the registered stopping rule."""
    rule = build_rule(
        "audit", [f"t{i:03d}" for i in range(d.tasks)], 20, margin=str(d.margin), centered_v2=True
    )
    for i in range(count):
        state = TunedState(rule)
        for old, new in zip(a[i], b[i], strict=True):
            state.step_pairs(
                list(zip(old.astype(int).tolist(), new.astype(int).tolist(), strict=True))
            )
            if state.held or state.verdict != Verdict.INCONCLUSIVE:
                break
        expected = {Verdict.PASS: 1, Verdict.BLOCK: -1, Verdict.INCONCLUSIVE: 0}[state.verdict]
        if (expected, 1 + 2 * state.round) != (r.verdict[i], r.launches[i]):
            raise ValueError(f"v8 parity error {d.name} at {i}")


def bounds(rate: int, total: int) -> tuple[float, float]:
    """Two separate 95% one-sided families per method, each with 16 rates."""
    beta = import_module("scipy.stats").beta
    tail = 0.05 / 16
    lo = 0.0 if not rate else float(beta.ppf(tail, rate, total - rate + 1))
    hi = 1.0 if rate == total else float(beta.isf(tail, rate + 1, total - rate))
    return lo, hi


def matched(rows: dict[str, Result], target: int | None) -> dict[str, Any]:
    np = import_module("numpy")
    n = len(rows["selected"].verdict)
    for name, (verdict, cost) in rows.items():
        if verdict.shape != (n,) or cost.shape != (n,) or not np.isin(verdict, [-1, 0, 1]).all():
            raise ValueError("invalid decisions")
        if name in ("v7", "selected"):
            if np.any((cost < 3) | (cost > 41) | (cost % 2 != 1)):
                raise ValueError("invalid ARCI cost")
        elif np.any((cost < 2) | (cost > 40) | (cost % 2 != 0)):
            raise ValueError("invalid comparator cost")
    summary = summarize(rows, target)
    for name, entry in summary.items():
        cost = rows[name].launches
        counts = np.bincount(cost.astype(int))
        entry["launch_histogram"] = {str(i): int(k) for i, k in enumerate(counts) if k}
        if target is None:
            for side in ("PASS", "BLOCK"):
                lower, upper = bounds(entry[side], n)
                entry[side + "_lower"] = lower
                entry[side + "_upper"] = upper
        elif name == "selected":
            entry["mean_upper"] = entry["mean_launches"] + 38 * sqrt(log(96 / COST_ALPHA) / (2 * n))
    summary["v8"] = summary.pop("selected")
    return summary


def score_reference(d: Design, a: Any, b: Any, multiplier: float | None) -> tuple[int, int]:
    """Scalar cumulative counts, own stopping logic. No accelerated score calls."""
    small = (d.tasks, d.points) == (100, 2)
    cap = 10 if multiplier is not None else 12 if small else 20
    loss = gain = 0
    margin = float(d.margin)
    for t in range(1, cap + 1):
        for old, new in zip(a[t - 1], b[t - 1], strict=True):
            if old and not new:
                loss += 1
            if new and not old:
                gain += 1
        eligible = t in OBF if small else t % 2 == 0
        if eligible:
            cutoff = OBF[t] if small else POCOCK[d.tasks, d.points]
            n = t * d.tasks
            u = margin * (2 * n - loss + gain) - loss - gain
            q = (sqrt(u * u + 8 * n * gain * margin * (1 - margin)) - u) / (4 * n)
            z = (gain - loss + n * margin) / sqrt(n * (2 * q + margin * (1 - margin)))
            hit = abs(z) >= cutoff if multiplier is None else abs(z) / cutoff >= multiplier
            if hit:
                return (1 if z > 0 else -1), 2 * t
        if small and multiplier is None and t >= 6:
            num, den = (1, 4) if t >= 8 else (3, 20)
            bound = d.points * d.tasks * t
            if den * abs(100 * (loss - gain) - bound) <= num * bound:
                return 0, 2 * t
    return 0, 2 * cap


def compare(
    job: Job,
    *,
    sources: dict[str, History],
    policies: dict[str, Any],
    locked: str,
    base: Path,
    out: Path,
    wait_seconds: int = 0,
) -> str:
    np = import_module("numpy")
    scorer = import_module("bench.v8_paths").score
    path = base / (job.name + ".npz")
    payload = path.with_suffix(".json")
    deadline = monotonic() + wait_seconds
    while not payload.exists() and monotonic() < deadline:
        sleep(3)
    meta = read(payload)
    if (
        meta["sha256"] != digest(path)
        or meta["registration"] != REGISTRATION
        or meta["cell"] != job.name
    ):
        raise ValueError("wrong comparator receipt")
    target = out / (job.name + ".json")
    if target.is_file():
        item = read(target)
        if (item["lock_sha256"], item["cell"], item["draw_sha256"]) != (
            locked,
            job.name,
            meta["draw_sha256"],
        ):
            raise ValueError("unexpected v8 checkpoint")
        return job.name
    with np.load(path, allow_pickle=False) as contents:
        other = contents["output"]
    if other.shape != (len(METHODS), 2, REPS):
        raise ValueError("invalid comparator checkpoint")
    h = sha256()
    verdicts = []
    costs = []
    multiplier = read(ROOT / "v8_calibration.json")["design"][job.key]["multiplier"]
    for i, (a, b) in enumerate(batches(job, sources)):
        h.update(a | (b.astype(np.uint8) << 1))
        for name, scale in (("Tango", None), ("Tango10", multiplier)):
            k = METHODS.index(name)
            if score_reference(job.d, a[0], b[0], scale) != tuple(other[k, :, i * BATCH]):
                raise ValueError(f"score parity error {name} {job.name} {i}")
        part = scorer(job.d, a, b, policies[job.key])
        audit(job.d, a, b, part, CHECKS)
        verdicts.append(part.verdict)
        costs.append(part.launches)
    if h.hexdigest() != meta["draw_sha256"]:
        raise ValueError("draw stream mismatch")
    rows = {name: Result(other[k, 0], other[k, 1]) for k, name in enumerate(METHODS)}
    rows["selected"] = Result(np.concatenate(verdicts), np.concatenate(costs))
    if len(rows["selected"].verdict) != REPS:
        raise ValueError("incomplete v8 stream")
    summary = matched(rows, POWER.get(job.shape))
    write(
        target,
        dict(
            stage=job.stage,
            cell=job.name,
            lock_sha256=locked,
            draw_sha256=h.hexdigest(),
            design=job.d.name,
            shape=job.shape,
            reps=REPS,
            results=summary,
            checks=dict(
                v7=meta["v7_checks"],
                v8=CHECKS * REPS // BATCH,
                K10=meta["agentstats_checks_per_k"],
                K7=meta["agentstats_checks_per_k"],
                Tango=REPS // BATCH,
                Tango10=REPS // BATCH,
            ),
        ),
    )
    return job.name


def gains(cells: list[dict[str, Any]], references: tuple[str, ...]) -> dict[str, Any]:
    n = sum(c["reps"] for c in cells)
    result: dict[str, Any] = {}
    for name in (*METHODS, "v8"):
        rows = [c["results"][name] for c in cells]
        wins = sum(r["only_selected"] for r in rows)
        misses = sum(r["only_other"] for r in rows)
        gain = (wins - misses) / n
        result[name] = dict(
            correct=sum(r["correct"] for r in rows) / n,
            mean=sum(r["mean_launches"] for r in rows) / len(cells),
            worst_mean=max(r["mean_launches"] for r in rows),
            overruns=sum(r["mean_launches"] > 20 for r in rows),
            wins=wins,
            losses=misses,
            gain=gain,
        )
        if name in references:
            result[name]["lower"] = gain - sqrt(2 * log(9 / POWER_ALPHA) / n)
    return result


def launch_check(name: str, record: dict[str, Any]) -> float:
    hist = {int(k): v for k, v in record["launch_histogram"].items()}
    support = {
        "K7": (14,),
        "K10": (20,),
        "Tango": range(4, 41, 2),
        "Tango10": range(4, 21, 2),
        "v7": range(3, 42, 2),
        "v8": range(3, 42, 2),
    }[name]
    if (
        sum(hist.values()) != REPS
        or any(type(v) is not int or v <= 0 or k not in support for k, v in hist.items())
        or max(hist) != record["maximum"]
        or sum(v for k, v in hist.items() if k > 20) != record["above20"]
    ):
        raise ValueError(f"bad launch counts {name}")
    total = 0
    for k, v in sorted(hist.items()):
        total += v
        if 20 * total >= 19 * REPS:
            if k != record["p95"]:
                raise ValueError(f"bad p95 {name}")
            break
    return sum(k * v for k, v in hist.items()) / REPS


def verify_cells(stage: str, rows: list[dict[str, Any]], locked: str) -> None:
    inventory = {j.name: (j.d.name, j.shape) for j in jobs(stage)}
    if len(rows) != len(inventory) or {c["cell"] for c in rows} != set(inventory):
        raise ValueError("incomplete stage")
    for c in rows:
        if (
            c["stage"] != stage
            or (c["design"], c["shape"]) != inventory[c["cell"]]
            or c["lock_sha256"] != locked
            or c["reps"] != REPS
            or set(c["results"]) != set(METHODS) | {"v8"}
        ):
            raise ValueError("unexpected cell metadata")
        for name, r in c["results"].items():
            mean = launch_check(name, r)
            counts = [r["PASS"], r["BLOCK"], r["INC"]]
            if (
                sum(counts) != REPS
                or any(type(k) is not int or k < 0 for k in counts)
                or mean != r["mean_launches"]
            ):
                raise ValueError(f"bad counts {name}")
            if stage != "boundary":
                side = "PASS" if POWER[c["shape"]] == 1 else "BLOCK"
                right = c["results"]["v8"]["correct"]
                if (
                    r["correct"] != r[side]
                    or right - r["correct"] != r["only_selected"] - r["only_other"]
                    or not 0 <= r["only_selected"] <= min(right, REPS - r["correct"])
                    or not 0 <= r["only_other"] <= min(r["correct"], REPS - right)
                ):
                    raise ValueError("incorrect paired counts")
                if name == "v8" and r["mean_upper"] != mean + 38 * sqrt(
                    log(96 / COST_ALPHA) / (2 * REPS)
                ):
                    raise ValueError("incorrect cost bound")


def verdict(data: dict[str, list[dict[str, Any]]], locked: str) -> dict[str, Any]:
    for stage in STAGES:
        verify_cells(stage, data[stage], locked)
    if len({c["draw_sha256"] for rows in data.values() for c in rows}) != 104:
        raise ValueError("duplicate draws")
    cells = data["confirm"]
    costs = cells + data["transfer"]
    outcomes = {
        shape: gains([c for c in cells if c["shape"] == shape], ("K10", "Tango")) for shape in POWER
    }
    pooled = gains(cells, ("v7",))
    worst = max(c["results"]["v8"]["mean_upper"] for c in costs)
    maximum = max(c["results"]["v8"]["maximum"] for c in costs)
    tests = dict(
        K10=all(row["K10"]["lower"] > 0 for row in outcomes.values()),
        v7=pooled["v7"]["lower"] > 0,
        v7_tolerance=all(row["v7"]["gain"] >= -0.01 for row in outcomes.values()),
        budget=worst <= 20 and maximum <= 41,
    )
    tango_won = all(row["Tango"]["lower"] > 0 for row in outcomes.values())
    preview = all(tests.values())
    boundary = {
        name: {
            s: max(c["results"][name][s] / REPS for c in data["boundary"])
            for s in ("PASS", "BLOCK")
        }
        for name in (*METHODS, "v8")
    }
    return dict(
        shapes=outcomes,
        primary=pooled,
        transfer=gains(data["transfer"], ()),
        max_upper=worst,
        maximum=maximum,
        cost_upper_failures=[c["cell"] for c in costs if c["results"]["v8"]["mean_upper"] > 20],
        max_boundary=boundary,
        tests=tests,
        tango=tango_won,
        preview_scorecard=preview,
        leadership=preview and tango_won,
        stretch=dict(power=pooled["v8"]["correct"] >= 0.96, cost=pooled["v8"]["mean"] <= 13),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=6)
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--lock", type=Path, required=True)
    parser.add_argument("--wait-seconds", type=int, default=0)
    parser.add_argument("--lock-sha256", required=True)
    parser.add_argument("--prefix", type=Path, required=True)
    args = parser.parse_args()
    policies = registered(args.lock, args.lock_sha256)
    args.out.mkdir(parents=True, exist_ok=True)
    sources = panels() | transfer()
    locked = args.lock_sha256
    worker = partial(
        compare,
        sources=sources,
        policies=policies,
        locked=locked,
        base=args.folder,
        out=args.out,
        wait_seconds=args.wait_seconds,
    )
    data: dict[str, list[dict[str, Any]]] = {}
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for stage in STAGES:
            cells = jobs(stage)
            for i, name in enumerate(pool.map(worker, cells), 1):
                print(i, name, flush=True)
            data[stage] = [read(args.out / (j.name + ".json")) for j in cells]
            verify_cells(stage, data[stage], locked)
    if registered(args.lock, locked) != policies:
        raise ValueError("changed lock")
    summary = verdict(data, locked)
    for stage in STAGES:
        study: dict[str, Any] = dict(
            version=VERSION,
            registration=REGISTRATION,
            lock_sha256=locked,
            stage=stage,
            cells=data[stage],
        )
        if stage == "confirm":
            study["scorecard"] = summary
        write(args.prefix.with_name(args.prefix.name + "_" + stage + ".json"), study)
    print(summary["tests"], summary["tango"], summary["max_upper"])


if __name__ == "__main__":
    main()
