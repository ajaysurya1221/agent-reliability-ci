"""Register the fixed four-design rule for external qualification offline.

Registration requires the study, --inventory, --inventory-sha256 and a fresh
--out. Scoring additionally requires --registration, --anchor and --labels.
The anchor must identify the published registration and a later public seed.
Local checks cannot authenticate publication, identities or provenance.
An external reviewer must verify these even on statistical success.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from functools import partial
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any

from arci.importers import loads_json
from arci.schema import Verdict
from bench import centered_confirmation as design
from bench import combined_policy as rule
from bench import next_eval_paths as paths
from bench import next_qualification as prior
from bench import night_eval_cells as core
from bench import night_eval_stats as stats
from bench import paired_pilot, v21_worlds
from bench.centered_confirmation import Anchor, Study
from bench.centered_worlds import POWER
from bench.night_eval import digest, runtime, valid_seed
from bench.night_eval_stats import Row
from bench.sparse_arrays import Design
from bench.tuned.archive import dump, write

VERSION = "combined-confirmation/1"
FINAL = "combined"
METHODS = (FINAL, *design.METHODS)
SOURCES = "4b857f20aa70d7f014c9a0c72fd5707cfa9f83b94b165be04e75153fb2258c8b"
SELECTION = "0f50c52f034516c19df9dbc411838302733e65422d3999f5aab570fb43f4399c"


def specs() -> list[Row]:
    return prior.specs()


def _protocol(study: Study, expected: str) -> Row:
    pins = rule.sources()
    decision = rule.decision()
    if digest(pins) != SOURCES or digest(decision) != SELECTION:
        raise ValueError("unregistered dispatcher sources or decision")
    for path in (Path(__file__), Path(prior.__file__), Path(paired_pilot.__file__)):
        if path.is_symlink() or not path.is_file():
            raise ValueError("invalid qualification dependency")
        pins["bench/" + path.name] = sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    return dict(
        version=VERSION,
        inventory=expected,
        study=study.model_dump(),
        runtime=runtime(),
        sources=pins,
        policies={FINAL: decision},
        selection=SELECTION,
        methods=list(METHODS),
        candidates=[FINAL],
        batch=paths.BATCH,
        cells=specs(),
        alpha=[design.POWER_ALPHA, design.COST_ALPHA, design.ERROR_ALPHA],
        families=[design.CONTRASTS, design.COST_CELLS, design.TAILS],
        mean_limit=20,
        maximum=41,
        noninferiority=0.01,
        endpoints=list(POWER),
        seed="Independent public seed after registration, next_eval_paths.stream mode " + VERSION,
        research_only=True,
        eligible_for_ci=False,
        live_authorized=False,
        external_review_required=True,
    )


def registration(study: Study, raw: bytes, expected: str) -> Row:
    prior.review(study, raw, expected, prior.local_exclusions())
    protocol = _protocol(study, expected)
    return dict(protocol=protocol, registration=digest(protocol))


def guard(protocol: Row) -> None:
    study = Study.read_json(dump(protocol["study"]))
    if digest(_protocol(study, protocol["inventory"])) != digest(protocol):
        raise ValueError("changed qualification protocol")


def _scalar(d: Design, a: Any, b: Any) -> tuple[int, int]:
    st = rule.state(d.tasks, d.points)
    for t, (x, y) in enumerate(zip(a, b, strict=True), 1):
        st.step_pairs(list(zip(x.astype(int).tolist(), y.astype(int).tolist(), strict=True)))
        if st.round != t:
            raise ArithmeticError("incorrect scalar round count")
        if st.held or st.verdict != Verdict.INCONCLUSIVE:
            return {Verdict.PASS: 1, Verdict.BLOCK: -1, Verdict.INCONCLUSIVE: 0}[
                st.verdict
            ], 1 + 2 * t
    raise ArithmeticError("candidate exceeded the horizon")


def work(spec: Row, *, data: list[Any], seed: str) -> Row:
    """Use committed grade arrays for every panel, including the 100 by 2 case."""
    np = import_module("numpy")
    n, m, idx = spec["n"], spec["m"], spec["index"]
    if not valid_seed(seed) or spec["study"] != "confirmation":
        raise ValueError("invalid qualification seed or cell")
    if idx is None:
        if spec["layout"] != "independent" or spec["stage"] != "independent":
            raise ValueError("independent workload required")
        hist = None
    else:
        if (
            type(idx) is not int
            or not 0 <= idx < design.PANEL_COUNT
            or idx >= len(data)
            or spec["source"] != f"external{idx}"
            or spec["stage"] != "panel"
            or spec["layout"] != "whole_round_bootstrap"
            or spec["shape"] not in v21_worlds.SHAPES
        ):
            raise ValueError("invalid external panel")
        hist = data[idx][:, :, :n]
        if hist.shape[1:] != (2, n) or hist.dtype.kind != "b":
            raise ValueError("invalid panel grades")
    method = rule.choose(n, m)
    d = Design(spec["source"], n, m)
    rng = np.random.Generator(np.random.PCG64(paths.stream(spec, VERSION, seed)))
    draws = sha256()
    totals = {k: np.zeros(3, dtype=np.int64) for k in METHODS}
    costs = {k: np.zeros(stats.HIST_SIZE, dtype=np.int64) for k in METHODS}
    joint = {k: np.zeros(9, dtype=np.int64) for k in design.METHODS}
    checks: Counter[str] = Counter()
    for offset in range(0, spec["reps"], paths.BATCH):
        count = min(paths.BATCH, spec["reps"] - offset)
        if spec["shape"] == "heterogeneous":
            a, b = design.boundary(d, rng, count)
        else:
            a, b = v21_worlds.generate(d, spec["shape"], hist, rng, count)
        draws.update(np.ascontiguousarray(a | (b.astype(np.uint8) << 1)))
        # The reference engine protects both arms and checks the comparator,
        # both Centered variants and both Tango variants on the same draws.
        results, audits = paths.score(
            d, a, b, design.METHODS, offset == 0 and spec["full_agentstats"]
        )
        checks.update(audits)
        candidate, checked = method.score(d, a, b, checks=1)
        core.check_result(FINAL, candidate, count)
        if (
            type(checked) is not int
            or not 1 <= checked <= count
            or _scalar(d, a[-1], b[-1]) != (candidate.verdict[-1], candidate.launches[-1])
        ):
            raise ArithmeticError("candidate decision or cost failed replay")
        results[FINAL] = candidate
        checks[FINAL] += checked
        checks[FINAL + "_replay"] += 1
        for k, (verdict, launches) in results.items():
            totals[k] += np.bincount(verdict + 1, minlength=3)
            costs[k] += np.bincount(launches.astype(np.int64), minlength=stats.HIST_SIZE)
            if k != FINAL:
                code = 3 * (candidate.verdict + 1) + verdict + 1
                joint[k] += np.bincount(code, minlength=9)
    return dict(
        **spec,
        draw_sha256=draws.hexdigest(),
        scalar_checks=dict(checks),
        methods={
            k: dict(
                zip(stats.ORDER, totals[k].tolist(), strict=True), launch_hist=costs[k].tolist()
            )
            for k in METHODS
        },
        joint={FINAL: {k: t.tolist() for k, t in joint.items()}},
    )


def _analysis_row(row: Row) -> Row:
    """Adapt only the candidate column name for the original qualification arithmetic."""
    stats.validate(row, METHODS, (FINAL,))
    audits = row["scalar_checks"]
    batches = (row["reps"] + paths.BATCH - 1) // paths.BATCH
    if (
        set(audits) != {*METHODS, "K10_full", FINAL + "_replay"}
        or type(audits["K10_full"]) is not int
        or any(audits[k] != batches for k in ("K10", "Tango", "Tango10", FINAL + "_replay"))
    ):
        raise ValueError("missing or invalid qualification audits")
    checks = {k: audits[k] for k in (*design.METHODS, "K10_full")}
    checks[prior.FINAL] = audits[FINAL]
    checks[prior.FINAL + "_replay"] = audits[FINAL + "_replay"]
    methods = {k: row["methods"][k] for k in design.METHODS}
    methods[prior.FINAL] = row["methods"][FINAL]
    return row | dict(
        methods=methods, joint={prior.FINAL: row["joint"][FINAL]}, scalar_checks=checks
    )


def summarize(rows: list[Row], protocol: Row) -> Row:
    guard(protocol)
    internal = protocol | dict(methods=prior.METHODS, candidates=[prior.FINAL])
    report = prior.summarize([_analysis_row(r) for r in rows], internal)
    for checked, raw in zip(report["rows"], rows, strict=True):
        checked.update(raw)
        for name in ("costs", "correct"):
            if checked[name]:
                checked[name][FINAL] = checked[name].pop(prior.FINAL)
    return report | dict(research_only=True)


def verify(path: Path, pin: Row) -> None:
    text = path.read_text(encoding="utf-8")
    loads_json(text)  # Reject duplicate keys before canonical comparison.
    if digest(json.loads(text)) != digest(pin):
        raise ValueError("published qualification differs from current inputs")


def main() -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("study", type=Path)
    cli.add_argument("--inventory", type=Path, required=True)
    cli.add_argument("--inventory-sha256", required=True)
    cli.add_argument("--registration", type=Path)
    cli.add_argument("--anchor", type=Path)
    cli.add_argument("--labels", type=Path)
    cli.add_argument("--jobs", type=int, choices=range(1, 9), default=1)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    score_args = (args.registration, args.anchor, args.labels)
    if args.out.exists() or args.out.is_symlink() or (any(score_args) and not all(score_args)):
        cli.error("use fresh output and supply registration, anchor and labels together")
    try:

        def read_pin() -> tuple[Study, Row]:
            study = Study.read_json(args.study.read_bytes())
            return study, registration(study, args.inventory.read_bytes(), args.inventory_sha256)

        study, pin = read_pin()
        if not args.registration:
            write(args.out, pin)
            return 0
        verify(args.registration, pin)
        anchor = Anchor.read_json(args.anchor.read_bytes())
        prior.check_time(anchor, pin["registration"], datetime.now(UTC))
        data = design.load_labels(study, args.labels)
        cells = pin["protocol"]["cells"]
        score = partial(work, data=data, seed=anchor.seed)
        if args.jobs == 1:
            rows = list(map(score, cells))
        else:
            with ProcessPoolExecutor(
                max_workers=args.jobs, initializer=guard, initargs=(pin["protocol"],)
            ) as pool:
                rows = list(pool.map(score, cells))
        verify(args.registration, pin)
        if read_pin()[1] != pin or Anchor.read_json(args.anchor.read_bytes()) != anchor:
            raise ValueError("registration or anchor changed")
        report = summarize(rows, pin["protocol"])
        write(args.out, dict(**pin, anchor=anchor.model_dump(mode="json"), **report))
        return 0 if report["statistics_clear"] and report["pooled_endpoint_lead"]["K10"] else 2
    except (
        ArithmeticError,
        OSError,
        ValueError,
        KeyError,
        TypeError,
        RuntimeError,
        ImportError,
        RecursionError,
    ) as exc:
        print(f"Invalid qualification evidence ({type(exc).__name__}). Hold.", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
