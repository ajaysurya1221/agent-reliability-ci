"""Paired handoff audit, capped development selection and held-out decision criteria."""

from __future__ import annotations

import gzip
import json
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from fractions import Fraction as F
from math import log, sqrt
from pathlib import Path
from statistics import NormalDist
from typing import Any

from bench.tuned.archive import Job, digest, load_jobs, read, records
from bench.tuned.competitor import COMPARATOR
from bench.tuned.worlds import Scenario, primary

VERDICTS = ("PASS", "BLOCK", "INCONCLUSIVE", "ERROR")


@dataclass
class Tally:
    outcomes: Counter[str] = field(default_factory=Counter)
    launches: Counter[int] = field(default_factory=Counter)
    terminal: Counter[tuple[str, int]] = field(default_factory=Counter)
    wins: int = 0
    losses: int = 0

    def add(self, verdict: str, cost: int) -> None:
        if verdict not in VERDICTS or type(cost) is not int or cost < 1:
            raise ValueError("bad verdict or launch count")
        self.outcomes[verdict] += 1
        self.launches[cost] += 1
        self.terminal[verdict, cost] += 1

    @property
    def total_cost(self) -> int:
        return sum(cost * n for cost, n in self.launches.items())

    def matched(self, target: str, total: int) -> F:
        """Interpolate the two adjacent early stops around a target mean budget.

        A crossing after the stop contributes zero. This descriptive comparison
        keeps each policy's original registered horizon when computing its stakes.
        """
        previous = successes = 0
        for stop in range(3, max(self.launches) + 1, 2):
            cost = sum(min(t, stop) * count for t, count in self.launches.items())
            new = self.terminal[target, stop]
            if cost >= total:
                mix = F(total - previous, cost - previous)
                return (successes + mix * new) / self.outcomes.total()
            previous = cost
            successes += new
        raise ValueError("matched budget exceeds recorded launches")

    def summary(self, s: Scenario, name: str) -> dict[str, Any]:
        count = self.outcomes.total()
        # The two-margin comparator's BLOCK assertion uses its own lower margin.
        block_at = s.margin - (F(1, 200) if name.startswith("v3@") else 0)
        return dict(
            n=count,
            verdicts={v: self.outcomes[v] for v in VERDICTS},
            mean_launches=self.total_cost / count,
            launches=dict(self.launches),
            wrong_pass=self.outcomes["PASS"] / count if s.loss >= s.margin else None,
            wrong_block=self.outcomes["BLOCK"] / count if s.loss <= block_at else None,
            paired_wins=self.wins,
            paired_losses=self.losses,
        )


def external_rows(base: Path, j: Job) -> Iterator[tuple[int, str, dict[str, tuple[str, int]]]]:
    path = base / (j.name + ".jsonl.gz")
    manifest = read(base / "manifest.json")
    if digest(path) != manifest["checksums"][j.name]:
        raise ValueError("external response checksum mismatch")
    expected = {"fresh"}
    if j.scenario.family in ("as-default", "drift"):
        expected.add("committed")
    if manifest["followups"]:
        expected.update(("plus-one", "rerun-once", "follow-advice"))
    with gzip.open(path, "rb") as rows:
        for row in rows:
            index, key, answers = json.loads(row)
            if set(answers) != expected:
                raise ValueError("unexpected agentstats procedures")
            yield index, key, answers


def tally(source: Path, j: Job, external: Path | None) -> dict[str, dict[str, Any]]:
    s = j.scenario
    data: dict[str, Tally] = {}
    comparator = external_rows(external, j) if external else None
    target = "PASS" if s.loss < s.margin else "BLOCK"
    for idx, key, _, local in records(source, j):
        other: dict[str, tuple[str, int]] = {}
        if comparator is not None:
            result = next(comparator, None)
            if result is None or result[:2] != (idx, key):
                raise ValueError("external answer is absent or for a different draw")
            other = result[2]
            for name, (verdict, r) in other.items():
                if type(r) is not int or not 1 <= r <= s.cap or (name == "fresh" and r != s.cap):
                    raise ValueError("unexpected agentstats horizon")
                data.setdefault(name, Tally()).add(verdict, r if name == "committed" else 2 * r)
        for name, (verdict, r) in local.items():
            if type(r) is not int or not 1 <= r <= j.methods[name]:
                raise ValueError("ARCI stopping round outside the declared cap")
            cell = data.setdefault(name, Tally())
            cell.add(verdict, 1 + 2 * r)
            if comparator is not None and s.loss != s.margin:
                diff = int(verdict == target) - int(other["fresh"][0] == target)
                cell.wins += diff == 1
                cell.losses += diff == -1
    if comparator is not None and next(comparator, None) is not None:
        raise ValueError("trailing external results")
    rows = {name: t.summary(s, name) for name, t in data.items()}
    if s.family in ("core", "margin5") and s.loss != s.margin:
        base = data.get(f"v1@{s.cap}")
        if base:
            for name, value in data.items():
                if name not in j.methods or j.methods[name] != s.cap or value is base:
                    continue
                total = min(value.total_cost, base.total_cost)
                gain = value.matched(target, total) - base.matched(target, total)
                equal_cap = F(value.outcomes[target] - base.outcomes[target], j.reps)
                rows[name]["guard_vs_v1"] = dict(
                    target=target,
                    matched_launches=total / j.reps,
                    matched_gain=float(gain),
                    equal_cap_gain=float(equal_cap),
                    matched_regression=gain < -F(1, 50),
                )
    return rows


def select_caps(source: Path, method: str) -> dict[str, Any]:
    """Maximise the two power estimates together. Break ties towards lower caps."""
    jobs = load_jobs(source)
    if any(j.stage != "dev" for j in jobs) or {s.name for s in primary()} != {j.name for j in jobs}:
        raise ValueError("select requires a complete primary development sweep")
    rows = {j.name: tally(source, j, None) for j in jobs}
    caps: list[str] = []
    missing: list[str] = []
    for s in primary():
        if s.loss != 0:
            continue
        loss = Scenario("primary", s.tasks, s.margin, 2 * s.margin)
        best: list[tuple[float, int]] = []
        for name, a in rows[s.name].items():
            if not name.startswith(method + "@"):
                continue
            b = rows[loss.name][name]
            k = int(name.split("@")[1])
            if k <= 20 and max(a["mean_launches"], b["mean_launches"]) <= 20:
                score = (a["verdicts"]["PASS"] / a["n"] + b["verdicts"]["BLOCK"] / b["n"]) / 2
                best.append((score, -k))
        cell = f"{s.tasks}:{int(s.margin * 100)}"
        if best:
            caps.append(f"{cell}:{-max(best)[1]}")
        else:
            missing.append(cell)
    return dict(
        policy=method, caps=caps, infeasible=missing, dev_sha256=digest(source / "manifest.json")
    )


def confirm(jobs: list[Job], rows: dict[str, dict[str, dict[str, Any]]]) -> dict[str, Any]:
    """No post-hoc choice across policies, incomplete grids, or rerun comparators."""
    if {j.name for j in jobs} != {s.name for s in primary()}:
        return {"status": "descriptive"}
    policies: set[str] = set()
    caps: dict[tuple[int, F], int] = {}
    gains: dict[str, list[float]] = {"PASS": [], "BLOCK": []}
    budget = True
    for j in jobs:
        s = j.scenario
        if j.stage != "confirm" or j.reps != s.replicates or len(j.methods) != 1:
            return {"status": "descriptive"}
        name, k = next(iter(j.methods.items()))
        policies.add(name.split("@")[0])
        if caps.setdefault((s.tasks, s.margin), k) != k or k > 20:
            raise ValueError("confirmation caps must be fixed across truths and <=20")
        if s.loss == s.margin:
            continue
        cell = rows[j.name][name]
        endpoint = "PASS" if s.loss == 0 else "BLOCK"
        gains[endpoint].append((cell["paired_wins"] - cell["paired_losses"]) / j.reps)
        budget = budget and cell["mean_launches"] <= 20
    if len(policies) != 1 or not policies <= {"A", "B", "C"}:
        raise ValueError("confirmation requires one locked single-margin policy")
    # Paired success differences lie in [-1,1]. Independent replicates, equal
    # stratum sizes, Hoeffding with .025 per endpoint by the union bound.
    radius = sqrt(2 * log(40) / (4 * 20_000))
    means = {v: sum(rates) / 4 for v, rates in gains.items()}
    lower = {v: mean - radius for v, mean in means.items()}
    success = (
        min(means.values()) >= 0.02
        and min(lower.values()) > 0
        and budget
        and all(min(rates) >= -0.03 for rates in gains.values())
    )
    return dict(
        status="met" if success else "missed",
        gain=means,
        lower95=lower,
        mean_launch_limit_met=budget,
        worst_gain=min(map(min, gains.values())),
    )


def calibration(jobs: list[Job], rows: dict[str, dict[str, dict[str, Any]]]) -> dict[str, Any]:
    """Separate diagnostic for the four boundary strata and their two directions."""
    bounds: dict[str, dict[str, float]] = {}
    z = NormalDist().inv_cdf(1 - 0.05 / 8)
    for j in jobs:
        s = j.scenario
        if s.loss != s.margin:
            continue
        data = rows[j.name][next(iter(j.methods))]
        bounds[j.name] = {}
        for direction in ("PASS", "BLOCK"):
            n = j.reps
            p = data["verdicts"][direction] / n
            radius = z * sqrt((p * (1 - p) + z * z / (4 * n)) / n)
            bounds[j.name][direction] = (p + z * z / (2 * n) + radius) / (1 + z * z / n)
    return dict(
        status="met" if all(max(row.values()) <= 0.025 for row in bounds.values()) else "review",
        upper95_wilson=bounds,
    )


def report(
    source: Path, external: Path | None, paired_source: Path | None = None
) -> dict[str, Any]:
    jobs = load_jobs(source)
    source_sha = digest(source / "manifest.json")
    if paired_source:

        def identity(job: Job) -> tuple[str, str, int, int]:
            return (job.name, job.stage, job.reps, job.cap)

        if not external or set(map(identity, jobs)) != set(map(identity, load_jobs(paired_source))):
            raise ValueError("alternate local methods require identical draw jobs")
    if external:
        manifest = read(external / "manifest.json")
        expected_sha = digest((paired_source or source) / "manifest.json")
        if manifest["comparator"] != COMPARATOR or manifest["source_sha256"] != expected_sha:
            raise ValueError("wrong comparator version or draw manifest")
    rows = {j.name: tally(source, j, external) for j in jobs}
    provenance = read(source / "manifest.json")
    decision: dict[str, Any] = {"status": "descriptive" if external else "ARCI only"}
    diagnostic: dict[str, Any] = {"status": "descriptive"}
    if external and not paired_source and provenance.get("lock_sha256"):
        decision = confirm(jobs, rows)
        if decision["status"] in ("met", "missed"):
            diagnostic = calibration(jobs, rows)
            if diagnostic["status"] != "met":
                decision["status"] = "missed"
    return dict(
        source_sha256=source_sha,
        policy_tables=provenance.get("policy_tables", {}),
        lock_sha256=provenance.get("lock_sha256"),
        dev_sha256=provenance.get("dev_sha256"),
        external_sha256=digest(external / "manifest.json") if external else None,
        paired_source_sha256=digest(paired_source / "manifest.json") if paired_source else None,
        scenarios=rows,
        primary=decision,
        calibration=diagnostic,
    )
