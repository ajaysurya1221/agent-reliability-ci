"""Diagnostic reuse of stored baselines. No selection or preview decision uses these paths.

Run under the isolated validator with PYTHONPATH including src and the ARCI packages.
Use python -m bench.v8_committed --lock-sha256 SHA --out results.json. Supply
--archive runs/tuned-reference --external runs/tuned-reference-as to additionally
reconcile every reconstructed reference draw and both answers with the dev archives.
"""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass, field, replace
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from typing import Any

from arci.change_tuned import TunedRule, TunedState, build_rule
from arci.schema import Verdict
from bench.tuned.analysis import external_rows
from bench.tuned.archive import digest, dump, load_jobs, read, records, write
from bench.tuned.competitor import COMPARATOR, Gate
from bench.tuned.worlds import Sample, Scenario, World, reference

ROOT = Path(__file__).parent
LOCK = ROOT / "v8_lock.json"
REPS = 100
SYNTHETIC = "v8-drift-diagnostic/1"
Answer = tuple[str, int]


@dataclass(frozen=True)
class Case:
    world: Scenario
    template: Scenario
    stage: str

    @property
    def target(self) -> str | None:
        if self.world.loss == self.world.margin:
            return None
        return "PASS" if self.world.loss < self.world.margin else "BLOCK"

    @property
    def group(self) -> str:
        label = "synthetic-drift" if self.stage == SYNTHETIC else self.world.family
        if self.world.family == "drift":
            return label + ("-regression" if self.world.loss else "-unchanged")
        ratio = self.world.loss / self.world.margin
        return (
            label
            + "-"
            + {0: "unchanged", Fraction(1, 2): "half", 1: "boundary", 2: "double"}[ratio]
        )


def cases() -> list[Case]:
    rows: list[Case] = []
    for s in reference():
        if s.family in ("as-default", "drift"):
            rows.append(Case(s, s, "dev"))
            if s.family == "as-default" and s.loss in (0, 2 * s.margin):
                # Change the world only. The as-default template keeps the ten-run
                # fresh look and the three/five-run candidate minimum at this margin.
                rows.append(Case(replace(s, family="drift"), s, SYNTHETIC))
    return rows


def rules(s: Scenario) -> dict[str, TunedRule]:
    if s.tasks not in (100, 200) or 100 * s.margin not in (2, 3):
        return {}
    return {
        label: build_rule(
            "committed-diagnostic",
            tuple(f"t{i:03d}" for i in range(s.tasks)),
            20,
            margin=str(s.margin),
            centered=label == "v7",
            centered_v2=label == "v8",
        )
        for label in ("v7", "v8")
    }


def native(rule: TunedRule, sample: Sample) -> Answer:
    """Use current paired arms in their fixed task order. Never train on stored runs."""
    if len(sample.rounds) != rule.max_rounds:
        raise ValueError("incomplete diagnostic path")
    state = TunedState(rule)
    for r in sample.rounds:
        state.step_pairs([(int(a), int(b)) for a, b in zip(r.old, r.new, strict=True)])
        if state.held or state.verdict is not Verdict.INCONCLUSIVE:
            break
    return state.verdict.value, 1 + 2 * state.round


def costs(case: Case, result: dict[str, Answer]) -> dict[str, Answer]:
    fresh, k = result["fresh"]
    stored, runs = result["committed"]
    minimum = 5 if case.template.family == "drift" or 100 * case.template.margin == 2 else 3
    if k != case.template.cap or runs != minimum:
        raise ValueError("unexpected comparator horizon")
    return {"fresh": (fresh, 2 * k), "committed": (stored, runs)}


@dataclass
class Totals:
    counts: dict[str, Counter[str]] = field(default_factory=dict)
    launches: Counter[str] = field(default_factory=Counter)
    matched: Counter[str] = field(default_factory=Counter)

    def add(self, answers: dict[str, Answer], target: str | None) -> None:
        if self.counts and self.counts.keys() != answers.keys():
            raise ValueError("cannot pool unlike methods")
        for name, (verdict, cost) in answers.items():
            Verdict(verdict)
            self.counts.setdefault(name, Counter())[verdict] += 1
            self.launches[name] += cost
            if target and name != "v8" and "v8" in answers:
                win = answers["v8"][0] == target
                self.matched[name + "_wins"] += int(win and verdict != target)
                self.matched[name + "_losses"] += int(not win and verdict == target)

    def report(self, target: str | None) -> dict[str, Any]:
        methods: dict[str, Any] = {}
        for name, counts in self.counts.items():
            n = counts.total()
            methods[name] = {
                "counts": {v.value: counts[v.value] for v in Verdict},
                "mean_launches": self.launches[name] / n,
                "correct_rate": counts[target] / n if target else None,
                "wrong_pass_rate": counts["PASS"] / n if target != "PASS" else None,
                "wrong_block_rate": counts["BLOCK"] / n if target != "BLOCK" else None,
            }
        return dict(
            target=target,
            paths=self.counts["fresh"].total(),
            methods=methods,
            v8_paired={
                name: dict(wins=self.matched[name + "_wins"], losses=self.matched[name + "_losses"])
                for name in methods
                if target and "v8" in methods and name != "v8"
            },
        )


def score(case: Case, gate: Gate, pooled: Totals) -> dict[str, Any]:
    s = case.world
    world = World(s)
    policies = rules(s)
    totals = Totals()
    evidence = sha256()
    expanded = sha256()
    # Check the original, unaccelerated gate on both supported committed minima
    # and on a historical drift path. Skip only the unused reliability table elsewhere.
    check = case.stage == "dev" and s.loss == 0 and s.tasks in (20, 100)
    for i in range(REPS):
        sample = world.draw(case.stage, i, 20)
        result = gate.evaluate(case.template, sample, full=check and i == 0)
        prefix = Sample(sample.rounds[: case.template.cap], sample.committed)
        key = sha256(dump([case.stage, s.name, i, prefix])).hexdigest()
        evidence.update(dump([key, result["fresh"], result["committed"]]))
        expanded.update(dump(sample))
        answers = costs(case, result)
        for label, rule in policies.items():
            answers[label] = native(rule, sample)
        totals.add(answers, case.target)
        pooled.add(answers, case.target)
    shift = (8 if s.loss else -8) if s.family == "drift" else 0
    return dict(
        name=s.name,
        stage=case.stage,
        group=case.group,
        template=case.template.family,
        tasks=s.tasks,
        margin_points=float(100 * s.margin),
        loss_points=float(100 * s.loss),
        baseline_shift_points=shift,
        stored_loss_points=float(100 * s.loss - shift),
        full_gate_checks=int(check),
        paired_prefix_sha256=evidence.hexdigest(),
        twenty_round_sha256=expanded.hexdigest(),
        **totals.report(case.target),
    )


def verify_archive(rows: list[dict[str, Any]], source: Path, external: Path) -> None:
    manifest = read(external / "manifest.json")
    if manifest["comparator"] != COMPARATOR or manifest["source_sha256"] != digest(
        source / "manifest.json"
    ):
        raise ValueError("different reference archive or comparator")
    expected = {row["name"]: row for row in rows if row["stage"] == "dev"}
    for job in load_jobs(source):
        if job.name not in expected:
            continue
        row = expected.pop(job.name)
        if job.stage != "dev" or job.reps != REPS or job.cap != job.scenario.cap:
            raise ValueError("unexpected reference design")
        evidence = sha256()
        for draw, other in zip(records(source, job), external_rows(external, job), strict=True):
            if draw[:2] != other[:2]:
                raise ValueError("unmatched reference draw")
            answers = other[2]
            evidence.update(dump([draw[1], answers["fresh"], answers["committed"]]))
        if evidence.hexdigest() != row["paired_prefix_sha256"]:
            raise ValueError(f"draw or gate mismatch for {job.name}")
    if expected:
        raise ValueError("missing reference cases")


def study(fingerprint: str) -> dict[str, Any]:
    from bench.v8_compare import registered

    locked = registered(LOCK, fingerprint)
    for case in cases():
        s = case.world
        policies = rules(s)
        if policies:
            policy = locked[f"{s.tasks}:{int(100 * s.margin)}"]
            if policies["v8"].stake != "centered/2:" + policy["digest"]:
                raise ValueError("runtime policy differs from lock")
    gate = Gate()
    pooled: dict[str, Totals] = {}
    targets: dict[str, str | None] = {}
    rows: list[dict[str, Any]] = []
    for case in cases():
        targets[case.group] = case.target
        rows.append(score(case, gate, pooled.setdefault(case.group, Totals())))
    return dict(
        version="arci-v8-committed/1",
        diagnostic_only=True,
        lock_sha256=fingerprint,
        comparator=COMPARATOR,
        paths_per_cell=REPS,
        stored_runs=5,
        design=[
            "Reconstruct 20 reference dev cells and extend their fresh paired draws to 20 rounds.",
            "Eight new cells reuse the drift odds shift and as-default gate template.",
            "A positive shift means a better current baseline. "
            "Stored loss equals current loss minus shift.",
            "Fresh pays two launches per round. Committed pays only for current candidate runs. "
            "Add five to include baseline collection. ARCI pays one plus twice the stop round.",
            "Current loss defines correctness. At equality both directions are wrong.",
            "Paired wins count paths only v8 gets right. "
            "Losses count paths only the named comparator gets right.",
        ],
        limits=[
            "Costs differ and paths are synthetic. These results cannot decide release.",
            "The stored comparison targets a different loss under drift. "
            "Its discrepancy with current truth "
            "does not estimate error against its own historical target.",
            "Reference drift uses 20 or 50 tasks at ten points, outside both centered designs.",
            "Each cell has only 100 paths. The five stored runs are redrawn per path, "
            "so this does not model repeated decisions against one shared stored file.",
        ],
        groups={name: data.report(targets[name]) for name, data in pooled.items()},
        cells=rows,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lock-sha256", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--external", type=Path)
    args = parser.parse_args()
    if (args.archive is None) != (args.external is None):
        parser.error("use --archive and --external together")
    if args.out.exists():
        raise FileExistsError(args.out)
    document = study(args.lock_sha256)
    if args.archive is not None:
        verify_archive(document["cells"], args.archive, args.external)
    write(args.out, document)


if __name__ == "__main__":
    main()
