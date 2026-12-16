"""Offline held-out confirmation. External custody and timestamp review are still required."""

from __future__ import annotations

import argparse
import os
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from functools import cache, partial
from hashlib import sha256
from importlib import import_module
from itertools import product
from math import ceil, log, sqrt
from pathlib import Path
from typing import Annotated, Any

from pydantic import AfterValidator, Field, model_validator

from arci.centered import DESIGNS
from bench import v21_paths, v21_worlds
from bench.centered_compare import stop, transfer
from bench.centered_dev import panels
from bench.centered_paths import paths
from bench.centered_rebuild import ROOT, THREADS, environment
from bench.centered_round import Strict
from bench.centered_worlds import POWER, Result, agentstats, tango
from bench.sparse_arrays import Design
from bench.tuned.archive import dump, read, write
from bench.tuned.competitor import Gate
from bench.v8_calibration import calibrated
from bench.v8_compare import score_reference
from bench.v21 import policy


def nonzero(value: str) -> str:
    if value == "0" * 64:
        raise ValueError("empty digest")
    return value


Hash = Annotated[str, Field(pattern="^[0-9a-f]{64}$"), AfterValidator(nonzero)]
METHODS = ("v7", "v7_20", "K10", "Tango", "Tango10")
BATCH = 2000
PRECISION = 0.005
POWER_ALPHA, COST_ALPHA, ERROR_ALPHA = 0.015, 0.015, 0.02
PANEL_COUNT = 3
POWER_CELLS = PANEL_COUNT * len(DESIGNS) * len(v21_worlds.SHAPES)
CONTRASTS = POWER_CELLS * len(METHODS) + 2 * len(POWER)
COST_CELLS = POWER_CELLS + sum(len(v21_worlds.grid(*d)) + 1 for d in DESIGNS)
TAILS = 2 * len(DESIGNS) * (len(v21_worlds.NOISE) + 1)
REPS = BATCH * ceil(2 * log(CONTRASTS / POWER_ALPHA) / PRECISION**2 / BATCH)


class Panel(Strict):
    agent: Hash
    tasks: tuple[Hash, ...] = Field(min_length=200)
    rounds: tuple[Hash, ...] = Field(min_length=32)
    labels: Hash


class Study(Strict):
    custodian: Hash
    exclusions: tuple[Hash, ...] = Field(min_length=1)
    panels: tuple[Panel, ...] = Field(min_length=PANEL_COUNT, max_length=PANEL_COUNT)

    @model_validator(mode="after")
    def disjoint(self) -> Study:
        used = set(self.exclusions)
        for panel in self.panels:
            for fingerprint in (panel.agent, panel.labels, *panel.tasks, *panel.rounds):
                if fingerprint in used:
                    raise ValueError("reused agent, task, round or panel")
                used.add(fingerprint)
        return self


class Anchor(Strict):
    registration: Hash
    registered_at: datetime
    timestamp_receipt: Hash
    seed: Hash
    seed_published: datetime

    @model_validator(mode="after")
    def order(self) -> Anchor:
        if any(t.utcoffset() is None for t in (self.registered_at, self.seed_published)):
            raise ValueError("timestamp requires explicit timezone")
        if self.seed_published <= self.registered_at:
            raise ValueError("seed must follow external registration")
        return self


def registration(study: Study) -> dict[str, Any]:
    sources = [
        *sorted((ROOT / "src/arci").rglob("*.py")),
        *(
            ROOT / "bench" / (name + ".py")
            for name in (
                "centered_confirmation",
                "centered_round",
                "centered_dev",
                "centered_compare",
                "centered_rebuild",
                "centered_worlds",
                "centered_paths",
                "tuned_history",
                "v8_paths",
                "v8_calibration",
                "v8_comparators",
                "v8_compare",
                "v21",
                "v21_paths",
                "v21_worlds",
                "sparse_arrays",
            )
        ),
        *sorted((ROOT / "bench/tuned").glob("*.py")),
        ROOT / "bench/v8_calibration.json",
        ROOT / "bench/sparse_clinc_panel.json",
        ROOT / "bench/centered_environment.json",
    ]
    pins = {
        p.relative_to(ROOT).as_posix(): sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        for p in sources
    }
    doc = dict(
        version="centered-confirmation/1",
        inputs=study.model_dump(),
        sources=pins,
        threads=dict.fromkeys(THREADS, 1),
        policy={f"{n}:{m}": policy(n, m).digest for n, m in DESIGNS},
        reps=REPS,
        methods=METHODS,
        endpoints=POWER,
        shapes=v21_worlds.SHAPES,
        alpha=[POWER_ALPHA, COST_ALPHA, ERROR_ALPHA],
        counts=[CONTRASTS, COST_CELLS, TAILS],
        noninferiority=0.01,
        mean_limit=20,
        max_launches=41,
        noise=v21_worlds.NOISE,
    )
    return dict(protocol=doc, registration=sha256(dump(doc)).hexdigest())


def load_labels(study: Study, folder: Path) -> list[Any]:
    np = import_module("numpy")
    known = {
        sha256(t.encode()).hexdigest()
        for p in (*panels().values(), *transfer().values())
        for t in p.tasks
    }
    arrays: list[Any] = []
    bands: set[int] = set()
    for panel in study.panels:
        if known.intersection(panel.tasks):
            raise ValueError("known development task")
        raw = (folder / (panel.labels + ".bin")).read_bytes()
        if sha256(raw).hexdigest() != panel.labels or set(raw) != {0, 1}:
            raise ValueError("panel does not match committed binary labels")
        data = np.frombuffer(raw, dtype=np.uint8).reshape(len(panel.rounds), 2, len(panel.tasks))
        rates = (data[:, 0, :200] != data[:, 1, :200]).mean()
        bands.add(0 if rates < 0.035 else 1 if rates < 0.055 else 2)
        for n in (100, 200):
            cut = data[:, :, :n]
            k = 6 * n // 100
            if cut.all((0, 1)).sum() < k + 2 or (~cut.any((0, 1))).sum() < k:
                raise ValueError("insufficient stable tasks for mixed and balanced workloads")
        arrays.append(data.astype(bool))
    if len(bands) != PANEL_COUNT:
        raise ValueError("need low, moderate and higher disagreement panels")
    return arrays


def compare(d: Design, a: Any, b: Any, gate: Gate, first: bool) -> dict[str, Result]:
    loss, gain = (a & ~b).sum(2), (b & ~a).sum(2)
    ref, _ = paths(d, "stable", a, b, checks=2)
    multiplier = read(ROOT / "bench/v8_calibration.json")["design"][f"{d.tasks}:{d.points}"][
        "multiplier"
    ]
    answers = {
        "v21": v21_paths.score(d, a, b, checks=8)[0],
        "v7": stop(ref, DESIGNS[d.tasks, d.points][1]),
        "v7_20": ref,
        "K10": agentstats(d, a, b, gate, 10, checks=1, full=first),
        "Tango": tango(d, loss, gain),
        "Tango10": calibrated(d, loss, gain, multiplier),
    }
    for name, m in (("Tango", None), ("Tango10", multiplier)):
        if score_reference(d, a[0], b[0], m) != (
            answers[name].verdict[0],
            answers[name].launches[0],
        ):
            raise ValueError("Tango parity failure")
    return answers


def trials(data: list[Any]) -> Iterator[tuple[Design, str, int | None, Any]]:
    for n, m in DESIGNS:
        for i, array in enumerate(data):
            for shape, target in v21_worlds.SHAPES.items():
                yield Design(f"external{i}", n, m), shape, target, array[:, :, :n]
        for design, name, side in v21_worlds.grid(n, m):
            yield design, name, side, None
        yield Design("persistent", n, m), "heterogeneous", None, None


def boundary(d: Design, rng: Any, size: int, *, shared: bool = False) -> tuple[Any, Any]:
    """At loss m. Persistent heterogeneous tasks, or shared eight-task waves."""
    np = import_module("numpy")
    if shared:
        x = rng.integers(0, 100, (size, 20, ceil(d.tasks / 8)), dtype=np.uint8)
        u = np.repeat(x, 8, axis=2)[:, :, : d.tasks]
        return u < 80, (u >= d.points + 2) & (u < 82)
    x = rng.integers(0, 100, (size, 20, d.tasks), dtype=np.uint8)
    a, b = x < 80, (x >= 2) & (x < 82)
    k = 2 * d.points * d.tasks // 100
    a[:, :, :k] = x[:, :, :k] < 75
    b[:, :, :k] = ~a[:, :, :k]
    return a, b


def lower(gain: float, n: int) -> float:
    return gain - sqrt(2 * log(CONTRASTS / POWER_ALPHA) / n)


def assess(
    d: Design, target: int | None, counts: dict[str, dict[str, int]], n: int, primary: bool
) -> dict[str, Any]:
    row = counts["v21"]
    cost = row["launches"] / n + 38 * sqrt(log(COST_CELLS / COST_ALPHA) / (2 * n))
    if set(counts) != {"v21", *METHODS} or row["max"] > 41 or row["min"] < 3:
        raise ValueError("invalid method or cost")
    problems = ["cost"] if cost > 20 else []
    deltas: dict[str, float] = {}
    limits: dict[str, float] = {}
    if primary:
        for name in METHODS:
            other = counts[name]
            gain = row["correct"] - other["correct"]
            if gain != other["wins"] - other["losses"]:
                raise ValueError("unpaired evidence")
            deltas[name] = lower(gain / n, n)
            if name in ("v7", "v7_20", "K10") and deltas[name] <= -0.01:
                problems.append(name)
    if target is None:
        for key, den in zip(
            ("PASS", "BLOCK"), (40, 40) if d.tasks == 100 else (72, 50), strict=True
        ):
            limits[key] = row[key] / n + sqrt(log(TAILS / ERROR_ALPHA) / (2 * n))
            if limits[key] > 1 / den:
                problems.append(key)
    return dict(cost_upper=cost, lower=deltas, error_upper=limits, failed=problems)


def cell(
    d: Design, shape: str, target: int | None, panel: Any, seed: str, gate: Gate
) -> dict[str, Any]:
    np = import_module("numpy")
    digest = sha256(dump([seed, d.name, shape])).digest()
    rng = np.random.default_rng(int.from_bytes(digest))
    totals = {
        m: dict(
            PASS=0,
            BLOCK=0,
            INC=0,
            correct=0,
            wins=0,
            losses=0,
            launches=0,
            min=42,
            max=0,
            above20=0,
        )
        for m in ("v21", *METHODS)
    }
    draws = sha256()
    for i in range(REPS // BATCH):
        if shape == "heterogeneous":
            a, b = boundary(d, rng, BATCH)
        else:
            a, b = v21_worlds.generate(d, shape, panel, rng, BATCH)
        draws.update(a | (b.astype(np.uint8) << 1))
        results = compare(d, a, b, gate, i == 0)
        chosen = results["v21"].verdict
        for method, (outcome, launches) in results.items():
            row = totals[method]
            if not np.isin(outcome, (-1, 0, 1)).all() or len(outcome) != BATCH:
                raise ValueError("invalid decisions")
            row["PASS"] += int((outcome == 1).sum())
            row["BLOCK"] += int((outcome == -1).sum())
            row["INC"] += int((outcome == 0).sum())
            row["launches"] += int(launches.sum())
            row["min"] = min(row["min"], int(launches.min()))
            row["max"] = max(row["max"], int(launches.max()))
            row["above20"] += int((launches > 20).sum())
            if target is not None:
                row["correct"] += int((outcome == target).sum())
                row["wins"] += int(((chosen == target) & (outcome != target)).sum())
                row["losses"] += int(((chosen != target) & (outcome == target)).sum())
    return dict(
        design=d.name,
        shape=shape,
        draw_sha256=draws.hexdigest(),
        results=totals,
        **assess(d, target, totals, REPS, panel is not None),
    )


@cache
def _gate() -> Gate:
    return Gate()


def _evaluate(job: tuple[Design, str, int | None, Any], *, seed: str) -> dict[str, Any]:
    d, shape, target, panel = job
    return cell(d, shape, target, panel, seed, _gate())


def run(study: Study, anchor: Anchor, folder: Path, dest: Path, *, jobs: int = 1) -> None:
    if not 1 <= jobs <= 8:
        raise ValueError("use one to eight workers")
    if registration(study)["registration"] != anchor.registration:
        raise ValueError("study differs from external pin")
    if any(os.getenv(name) != "1" for name in THREADS):
        raise ValueError("set all registered BLAS and OpenMP thread limits to one")
    if environment() != read(ROOT / "bench/centered_environment.json"):
        raise ValueError("validator differs from registration")
    data = load_labels(study, folder)
    work = partial(_evaluate, seed=anchor.seed)
    if jobs == 1:
        rows = list(map(work, trials(data)))
    else:
        # Draw identities depend only on the registration, seed and workload.
        # Preserve cell ordering and keep every interim score hidden.
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            rows = list(pool.map(work, trials(data)))
    if len(rows) != COST_CELLS or registration(study)["registration"] != anchor.registration:
        raise ValueError("missing cells or changed sources")
    failed = [r["design"] + "/" + r["shape"] for r in rows if r["failed"]]
    gains: dict[str, dict[str, float]] = {}
    for shape, method in product(POWER, ("K10", "Tango")):
        subset = [
            r["results"] for r in rows if r["shape"] == shape and r["design"].startswith("external")
        ]
        n = len(subset) * REPS
        delta = sum(x["v21"]["correct"] - x[method]["correct"] for x in subset)
        gains.setdefault(method, {})[shape] = lower(delta / n, n)
    write(
        dest,
        dict(
            anchor=anchor.model_dump(mode="json"),
            rows=rows,
            failed=failed,
            statistics_clear=not failed,
            endpoint_lower=gains,
            pooled_endpoint_lead={k: not failed and min(v.values()) > 0 for k, v in gains.items()},
            every_primary_cell_lead={
                k: not failed and all(r["lower"][k] > 0 for r in rows if r["shape"] in POWER)
                for k in gains
            },
            external_review_required=True,
            eligible_for_ci=False,
        ),
    )


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("study", type=Path)
    cli.add_argument("--anchor", type=Path)
    cli.add_argument("--labels", type=Path)
    cli.add_argument("--jobs", type=int, default=1, choices=range(1, 9))
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    if args.out.exists():
        cli.error("use a fresh destination")
    study = Study.read_json(args.study.read_bytes())
    if args.anchor is None and args.labels is None:
        write(args.out, registration(study))
    elif args.anchor is not None and args.labels is not None:
        run(
            study, Anchor.read_json(args.anchor.read_bytes()), args.labels, args.out, jobs=args.jobs
        )
    else:
        cli.error("supply both external anchor and private labels, or neither")


if __name__ == "__main__":
    main()
