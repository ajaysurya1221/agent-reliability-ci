"""Paired primary comparison using the registered Bellman engine on every draw.

Run in the isolated statistics environment with the ARCI package on PYTHONPATH.
The confirmation lock must contain exactly four table digests, keyed by N:points.
"""

from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from importlib import import_module
from io import BytesIO
from math import log, sqrt
from pathlib import Path
from typing import Any

from arci import bellman
from arci.change_tuned import TunedRule, TunedState, build_rule
from arci.schema import Verdict
from bench.tuned.analysis import Tally, calibration
from bench.tuned.archive import Job, digest, read, write
from bench.tuned.competitor import COMPARATOR
from bench.tuned.confirm_arrays import HORIZON, verify
from bench.tuned.worlds import Scenario, primary

_CODES = {1: Verdict.PASS, -1: Verdict.BLOCK, 0: Verdict.INCONCLUSIVE}
_METHODS = ("bellman", "agentstats")
_CHUNK = 10_000


def _key(s: Scenario) -> str:
    return f"{s.tasks}:{int(100 * s.margin)}"


def table_hashes() -> dict[str, str]:
    return {
        _key(s): bellman.tables(s.tasks, int(s.margin * 100)).digest
        for s in primary()
        if not s.loss
    }


def check_lock(stage: str, path: Path | None) -> tuple[dict[str, str], str | None]:
    if stage not in ("dev2", "confirm") or (stage == "confirm") != (path is not None):
        raise ValueError("confirmation requires --lock, development forbids it")
    tables = table_hashes()
    if path is None:
        return tables, None
    if read(path) != tables:
        raise ValueError("confirmation lock does not match Bellman tables")
    return tables, digest(path)


@lru_cache(maxsize=4)
def _rule(n: int, margin: F, expected: str) -> TunedRule:
    if bellman.tables(n, int(margin * 100)).digest != expected:
        raise ValueError("worker table digest differs from registration")
    rule = build_rule(
        "bench", tuple(f"task-{i}" for i in range(n)), HORIZON, margin=str(margin), bellman=True
    )
    rule.check_plan()
    return rule


@dataclass(frozen=True)
class Batch:
    scenario: Scenario
    path: Path
    file_hash: str
    table_hash: str
    total: int
    first: int
    last: int


@dataclass
class Counts:
    local: Tally = field(default_factory=Tally)
    external: Tally = field(default_factory=Tally)
    stops: Counter[str] = field(default_factory=Counter)
    crossings: Counter[str] = field(default_factory=Counter)

    def merge(self, other: Counts) -> None:
        for to, source in ((self.local, other.local), (self.external, other.external)):
            to.outcomes.update(source.outcomes)
            to.launches.update(source.launches)
            to.wins += source.wins
            to.losses += source.losses
        self.stops.update(other.stops)
        self.crossings.update(other.crossings)

    def add(
        self, scenario: Scenario, verdict: Verdict, rounds: int, reason: str, reference: Verdict
    ) -> None:
        if not 1 <= rounds <= HORIZON:
            raise ValueError("unregistered stopping round")
        self.local.add(verdict, 1 + 2 * rounds)
        self.external.add(reference, 2 * scenario.cap)
        self.stops[reason] += 1
        if scenario.loss != scenario.margin:
            target = Verdict.PASS if not scenario.loss else Verdict.BLOCK
            if (verdict == target) != (reference == target):
                self.local.wins += verdict == target
                self.local.losses += reference == target
                self.external.wins += reference == target
                self.external.losses += verdict == target


def _arrays(b: Batch) -> tuple[Any, Any, Any, Any]:
    np = import_module("numpy")
    raw = b.path.read_bytes()
    if sha256(raw).hexdigest() != b.file_hash:
        raise ValueError("draw file changed after validation")
    with np.load(BytesIO(raw), allow_pickle=False) as arrays:
        names = ("losses", "gains", "baseline_successes", "comparator")
        if sorted(arrays.files) != sorted(names):
            raise ValueError("expected three round counts and comparator verdicts")
        values = [arrays[key] for key in names]
    if any(a.shape != (b.total, HORIZON) or a.dtype != np.uint8 for a in values[:3]):
        raise ValueError("invalid count matrix")
    if values[3].shape != (b.total,) or values[3].dtype != np.int8:
        raise ValueError("invalid comparator array")
    losses, gains, old, ref = (v[b.first : b.last] for v in values)
    if (
        np.any((ref < -1) | (ref > 1))
        or np.any(losses > old)
        or np.any(old.astype(np.uint16) + gains > b.scenario.tasks)
    ):
        raise ValueError("impossible comparison or round counts")
    return losses.tolist(), gains.tolist(), old.tolist(), ref.tolist()


def _run(b: Batch) -> Counts:
    s = b.scenario
    return score_batch(b, _rule(s.tasks, s.margin, b.table_hash))


def score_batch(b: Batch, rule: TunedRule) -> Counts:
    """Score a common array archive with a registered adaptive paired rule."""
    s = b.scenario
    if (
        len(rule.tasks) != s.tasks
        or F(rule.margin) != s.margin
        or rule.max_rounds != HORIZON
        or rule.stake != f"{rule.name}/1:{b.table_hash}"
    ):
        raise ValueError("comparison batch and policy registration differ")
    counts = Counts()
    for losses, gains, successes, code in zip(*_arrays(b), strict=True):
        state = TunedState(rule)
        reason = "cap"
        for loss, gain, old in zip(losses, gains, successes, strict=True):
            verdict = state.step(loss, gain, baseline_successes=old)
            if verdict != Verdict.INCONCLUSIVE:
                reason = "crossing" if verdict != Verdict.ERROR else "error"
                break
            if state.held:
                reason = "monitor" if state.crossings[0] else "futility"
                break
        passed, blocked = state.crossings
        if passed and blocked:
            raise ValueError("incompatible simultaneous first crossings")
        counts.crossings["PASS"] += passed
        counts.crossings["BLOCK"] += blocked
        counts.add(s, state.verdict, state.round, reason, _CODES[code])
    return counts


def cost_summary(s: Scenario, name: str, tally: Tally) -> dict[str, Any]:
    cutoff = (95 * tally.launches.total() + 99) // 100
    for cost in sorted(tally.launches):
        cutoff -= tally.launches[cost]
        if cutoff <= 0:
            return dict(
                **tally.summary(s, name), p95_launches=cost, max_launches=max(tally.launches)
            )
    raise ValueError("missing launch costs")


def summarize(counts: dict[str, Counts], stage: str) -> dict[str, Any]:
    scenarios = primary()
    if set(counts) != {s.name for s in scenarios}:
        raise ValueError("incomplete comparison")
    rows: dict[str, dict[str, Any]] = {}
    powers: dict[str, dict[str, float]] = {}
    checks: dict[str, dict[str, Any]] = {}
    budget = True
    for s in scenarios:
        data = counts[s.name]
        n = data.local.outcomes.total()
        if (
            n <= 0
            or n != data.external.outcomes.total()
            or n != data.stops.total()
            or (stage == "confirm" and n != s.replicates)
        ):
            raise ValueError("incorrect number of paired replicates")
        local = cost_summary(s, "bellman", data.local)
        ref = cost_summary(s, "agentstats", data.external)
        local["stop_reasons"] = dict(data.stops)
        local["raw_crossings"] = dict(data.crossings)
        row = rows[s.name] = {"bellman": local, "agentstats": ref}
        if s.margin == s.loss:
            continue
        target = "PASS" if not s.loss else "BLOCK"
        gain = F(data.local.wins - data.local.losses, n)
        within = data.local.total_cost <= 20 * n
        budget &= within
        row.update(endpoint=target, gain=float(gain), mean_launch_limit_met=within)
    for name in _METHODS:
        jobs = [Job(stage, s.name, rows[s.name][name]["n"], {name: HORIZON}) for s in scenarios]
        checks[name] = calibration(jobs, rows)
    lower: dict[str, float] = {}
    gains: dict[str, float] = {}
    for target in ("PASS", "BLOCK"):
        cells = [row for row in rows.values() if row.get("endpoint") == target]
        powers[target] = {
            name: sum(r[name]["verdicts"][target] / r[name]["n"] for r in cells) / len(cells)
            for name in _METHODS
        }
        mean = sum(r["gain"] for r in cells) / len(cells)
        # Each paired gain lies in [-1,1]. Equal stratum weights, independent
        # replicates. Bonferroni over two one-sided Hoeffding inequalities.
        radius = sqrt(2 * log(40) * sum(1 / r["bellman"]["n"] for r in cells)) / len(cells)
        gains[target] = mean
        lower[target] = mean - radius
    worst = min(r["gain"] for r in rows.values() if "gain" in r)
    met = (
        min(gains.values()) >= 0.02
        and min(lower.values()) > 0
        and worst >= -0.03
        and budget
        and checks["bellman"]["status"] == "met"
    )
    return dict(
        stage=stage,
        comparator=COMPARATOR,
        primary=dict(
            status=("met" if met else "missed") if stage == "confirm" else "descriptive",
            power=powers,
            gain=gains,
            lower95=lower,
            mean_launch_limit_met=budget,
            worst_gain=worst,
            worst_cell_guard_met=worst >= -0.03,
            maximum_launches=1 + 2 * HORIZON,
            boundary_costs_excluded=True,
        ),
        calibration=checks,
        scenarios=rows,
    )


def compare(source: Path, stage: str, jobs: int, lock: Path | None) -> dict[str, Any]:
    if jobs < 1:
        raise ValueError("--jobs must be positive")
    tables, lock_hash = check_lock(stage, lock)
    manifest = source / "manifest.json"
    before = digest(manifest)
    total = verify(source, stage)
    items = read(manifest)["scenarios"]
    batches: list[Batch] = []
    counts = {s.name: Counts() for s in primary()}
    for s in primary():
        row = items[s.name]
        n = row["reps"]
        if type(n) is not int:
            raise ValueError("non-integral replicate count")
        for i in range(0, n, _CHUNK):
            batches.append(
                Batch(
                    s,
                    source / (s.name + ".npz"),
                    row["file_sha256"],
                    tables[_key(s)],
                    n,
                    i,
                    min(i + _CHUNK, n),
                )
            )
    if jobs == 1:
        for b in batches:
            counts[b.scenario.name].merge(_run(b))
    else:
        with ProcessPoolExecutor(max_workers=min(jobs, len(batches))) as pool:
            for b, part in zip(batches, pool.map(_run, batches), strict=True):
                counts[b.scenario.name].merge(part)
    if digest(manifest) != before or any(
        counts[k].stops.total() != v["reps"] for k, v in items.items()
    ):
        raise ValueError("draw manifest changed or comparison incomplete")
    return dict(
        **summarize(counts, stage),
        paired_draws=total,
        source_sha256=before,
        lock_sha256=lock_hash,
        policy_tables=tables,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--stage", choices=("dev2", "confirm"), required=True)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--lock", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.out.exists():
            raise ValueError("--out must be new")
        result = compare(args.input, args.stage, args.jobs, args.lock)
        write(args.out, result)
        print(result["paired_draws"], "paired draws,", result["primary"])
    except (OSError, ValueError, KeyError, ImportError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
