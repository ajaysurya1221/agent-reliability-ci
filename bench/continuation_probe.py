"""Descriptive early-retirement ablation on the replication's 72 no-swap taskwise laws.

Keep the registered forecasts, stakes, directional crossings, vetoes and hard
horizon. Remove *only* the option to give up before crossing. This measures
potential recovery if cost is ignored. The resulting policy is not eligible
for the equal-budget comparison. No external grades are read.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import partial
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any

from arci.schema import Verdict
from bench import combined_policy as rule
from bench import combined_summary as card
from bench import (
    edge_eval,
    edge_predict_paths,
    next_eval_paths,
    next_predict_paths,
    next_stop_paths,
    night_stress,
)
from bench.centered_worlds import Result
from bench.night_eval import digest
from bench.night_eval_stats import Row
from bench.night_stop_model import Node
from bench.sparse_arrays import Design
from bench.tuned.archive import read, write

REPORT = "dbc1ea8a103192060296d0104416a2d1638fe7112cabd982ddd6a004834b5822"


def complete(d: Design, old: Any, new: Any) -> tuple[int, int]:
    """Exact scalar check with the continuation test always returning true."""
    st: Any = rule.state(d.tasks, d.points)
    if (d.tasks, d.points) == (200, 2):
        st.trees = tuple((Node(0, 0, -1, -1),) for _ in st.trees)
    else:
        changes: dict[str, Any] = {"cuts": tuple((0,) * len(row) for row in st.rule.cuts)}
        if d.points == 2:
            changes["offsets"] = tuple((0,) * len(row) for row in st.rule.offsets)
        st.policy = st.rule = replace(st.rule, **changes)
        if d.points == 2:
            st.strategy = st.rule
    for a, b in zip(old, new, strict=True):
        st.step_pairs(list(zip(a.astype(int).tolist(), b.astype(int).tolist(), strict=True)))
        if st.held or st.verdict != Verdict.INCONCLUSIVE:
            break
    if st.round < 20 and st.verdict == Verdict.INCONCLUSIVE and not any(st.crossings):
        raise ArithmeticError("unexpected early retirement")
    verdict = {Verdict.PASS: 1, Verdict.BLOCK: -1, Verdict.INCONCLUSIVE: 0}[st.verdict]
    return verdict, 1 + 2 * st.round


def vector(d: Design, a: Any, b: Any) -> tuple[Result, int]:
    np = import_module("numpy")
    n, m = d.tasks, d.points
    policy: Any = rule.policy(n, m)
    if (n, m) == (200, 2):
        path = next_stop_paths.full(d, a, b, policy.profile)
        out, edge = Result(path.verdict, path.launches), path.edge
    else:
        data, frames = next_predict_paths.prepare_both(d, a, b)
        if m == 2:
            verdict, times, _, edge = edge_predict_paths.roll(data, frames, policy.config)
            out = Result(verdict, 1 + 2 * times)
        else:
            cuts = np.zeros_like(policy.cuts, dtype=np.int32)
            out, edge = next_predict_paths.roll(n, m, data, frames, policy.config, cuts)
    audit = edge.copy()
    audit[[0, -1]] = True
    for j in np.flatnonzero(audit):
        value = complete(d, a[j], b[j])
        if not edge[j] and value != (out.verdict[j], out.launches[j]):
            raise ArithmeticError("scalar replay mismatch")
        out.verdict[j], out.launches[j] = value
    return out, int(audit.sum())


def evaluate(row: Row, *, seed: str) -> Row:
    np = import_module("numpy")
    d = Design(row["source"], row["n"], row["m"])
    if (
        row["layout"] != "taskwise"
        or row["study"] != "stress"
        or row["shape"] not in ("half_m", "near_below", "near_above")
        or row["target"] not in (-1, 1)
    ):
        raise ValueError("expected a taskwise no-swap alternative")
    mode = card.study.VERSION
    if (row["n"], row["m"]) == (100, 2):
        mode = edge_eval.VERSION + "/" + mode
    rng = np.random.Generator(np.random.PCG64(next_eval_paths.stream(row, mode, seed)))
    panel = night_stress.panel(d.cell, d.tasks)
    draws = sha256()
    hist = np.zeros(42, np.int64)
    n = row["reps"]
    old = right = wrong = spent = checks = removed = 0
    for offset in range(0, n, next_eval_paths.BATCH):
        a, b = night_stress.draw(row, panel, rng, min(next_eval_paths.BATCH, n - offset))
        draws.update(np.ascontiguousarray(a | (b.astype(np.uint8) << 1)))
        chosen, _ = rule.choose(d.tasks, d.points).score(d, a, b, checks=1)
        out, checked = vector(d, a, b)
        if (
            np.any(out.launches < chosen.launches)
            or np.any(out.launches > 41)
            or np.any(
                (chosen.verdict != 0)
                & ((out.verdict != chosen.verdict) | (out.launches != chosen.launches))
            )
            or np.any((out.launches == chosen.launches) & (out.verdict != chosen.verdict))
        ):
            raise ArithmeticError("crossing or cost changed before retirement")
        old += int((chosen.verdict == row["target"]).sum())
        hist += np.bincount(chosen.launches.astype(np.int64), minlength=42)
        right += int((out.verdict == row["target"]).sum())
        wrong += int((out.verdict == -row["target"]).sum())
        spent += int(out.launches.sum())
        removed += int((out.launches > chosen.launches).sum())
        checks += checked
    metric = row["metrics"]["combined"]
    if (
        draws.hexdigest() != row["draw_sha256"]
        or hist.tolist() != row["methods"]["combined"]["launch_hist"]
        or old != metric["correct"]
    ):
        raise ValueError("draws, launch histogram or baseline did not reproduce")
    return dict(
        cell=card.label(row),
        design=f"{d.tasks}:{d.points}",
        shape=row["shape"],
        draws=n,
        baseline=old,
        k10=row["metrics"]["K10"]["correct"],
        baseline_launches=sum(i * int(v) for i, v in enumerate(hist)),
        extended=removed,
        full_correct=right,
        full_wrong=wrong,
        full_launches=spent,
        checks=checks,
    )


def describe(rows: list[Row]) -> Row:
    def total(key: str) -> int:
        return sum(r[key] for r in rows)

    n = total("draws")
    return dict(
        cells=len(rows),
        draws=n,
        **{
            k: total(k) / n
            for k in (
                "baseline",
                "k10",
                "full_correct",
                "full_wrong",
                "baseline_launches",
                "full_launches",
                "extended",
            )
        },
        behind=sum(r["full_correct"] < r["k10"] for r in rows),
        over_budget=sum(r["full_launches"] > 20 * r["draws"] for r in rows),
    )


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--jobs", type=int, choices=range(1, 9), default=1)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    if args.out and (args.out.exists() or args.out.is_symlink()):
        cli.error("expected a new output")
    doc = card.unpack(card.INPUT)
    card.study.check(doc)
    if doc["report_sha256"] != REPORT:
        raise ValueError("expected the original scored report")
    specs = [
        r
        for r in doc["rows"]
        if r["layout"] == "taskwise"
        and r["target"] is not None
        and not r["shape"].startswith("swap_")
    ]
    if len(specs) != 72:
        raise ValueError("unexpected alternative grid")
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        rows = list(pool.map(partial(evaluate, seed=doc["seed"]), specs))
    result = dict(
        eligible_for_ci=False,
        report=REPORT,
        code=sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
        scope="Descriptive only. Same draws. Cost constraint removed.",
        overall=describe(rows),
        checks=sum(r["checks"] for r in rows),
        rows=rows,
        by_design={k: describe([r for r in rows if r["design"] == k]) for k in rule.DESIGNS},
        by_shape={
            k: describe([r for r in rows if r["shape"] == k])
            for k in sorted({r["shape"] for r in rows})
        },
    )
    if args.out:
        write(args.out, result)
    elif digest(result) != digest(read(Path(__file__).with_suffix(".json"))):
        raise ValueError("ablation did not reproduce")
    print("Verified", digest(result))


if __name__ == "__main__":
    main()
