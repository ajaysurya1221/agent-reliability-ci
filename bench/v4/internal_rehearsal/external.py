"""Unscored external qualification drill using deterministic local fixtures only.

Run with the pinned numerical validator. There is no model client or enrollment.
The fixture domain is disjoint from the candidate studies. Any simulated control
outcome, including a miss, is returned for inspection and cannot grant admission.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
from collections import Counter
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

from arci.hashing import canonical_json, hash_record
from arci.importers import loads_json
from arci.launch_ledger import ALLOWANCE, advance, check_windows, limit
from bench import apex_review_resim
from bench.frontier.online import observable, route
from bench.frontier.shadow_workload import Family, Task
from bench.ledger_policy import ERROR
from bench.sparse_arrays import Design
from bench.v4 import budget, control, k10, scalar
from bench.v4.internal_rehearsal.billing import Arm, Book, Grade, Item, Launch, Stage

DOMAIN = "arci-internal-external-fixtures/1"
Kind = Literal["aa", "exact", "severe", "surrogate"]
Verdict = Literal["PASS", "BLOCK", "INCONCLUSIVE", "ERROR"]
N = Literal[100, 200]
Points = Literal[2, 3]
VERDICTS: tuple[Verdict, ...] = ("BLOCK", "INCONCLUSIVE", "PASS", "ERROR")


@dataclass(frozen=True)
class Case:
    family: Family
    n: N
    points: Points
    kind: Kind

    @property
    def identity(self) -> str:
        return hash_record(dict(domain=DOMAIN, case=vars(self)))

    @property
    def edge(self) -> int:
        if self.kind == "surrogate":
            # Exercise both resolved directions and ambiguous reference intervals.
            return {"tools": 0, "extract": 16 * self.points, "repository": 320, "planning": 80}[
                self.family
            ]
        return {"aa": 0, "exact": 16, "severe": 48}[self.kind] * self.points


def roster() -> tuple[Case, ...]:
    cases: list[Case] = []
    for kind in ("aa", "exact", "severe", "surrogate"):
        for family, n, m in budget.CELLS:
            if n not in (100, 200) or m not in (2, 3):
                raise ValueError("changed external grid")
            cases.append(Case(family, n, m, kind))
    if len(cases) != 64 or len(set(cases)) != 64:
        raise ValueError("missing or duplicate external cases")
    return tuple(sorted(cases, key=lambda c: c.identity))


@dataclass(frozen=True)
class Interval:
    loss: int
    gain: int
    lower: float
    upper: float
    label: str


def _limits(count: int, size: int) -> tuple[float, float]:
    """Outward endpoints of size * KL(observed || p) <= log(64 / .05)."""
    q = count / size
    threshold = math.log(64 / 0.05)

    def endpoint(outside: float) -> float:
        inside = q
        for _ in range(64):
            mid = (inside + outside) / 2
            if mid in (inside, outside):
                break
            value = (count * math.log(q / mid) if count else 0.0) + (
                (size - count) * math.log((1 - q) / (1 - mid)) if size > count else 0.0
            )
            if value <= threshold:
                inside = mid
            else:
                outside = mid
        return outside

    return endpoint(0.0), endpoint(1.0)


def reference(n: int, points: int, loss: int, gain: int) -> Interval:
    size = 20 * n
    if (
        any(type(x) is not int for x in (n, points, loss, gain))
        or n not in (100, 200)
        or points not in (2, 3)
        or min(loss, gain) < 0
        or loss + gain > size
    ):
        raise ValueError("invalid reference counts")
    a, b = _limits(loss, size)
    c, d = _limits(gain, size)
    # Retain outward bounds when serializing. An unresolved label is never a win.
    low = math.floor((a - d) * 1e12) / 1e12
    high = math.ceil((b - c) * 1e12) / 1e12
    label = "below" if high < points / 100 else "above" if low > points / 100 else "unresolved"
    return Interval(loss, gain, low, high, label)


def fixture(case: Case, i: int) -> Task:
    """Synthetic integer fixtures with one allowed action or one strict JSON response."""
    identity = hash_record(dict(case=case.identity, task=i))
    x = int(identity[:4], 16) % 100 + 1
    state: dict[str, object] = {}
    expected: dict[str, object]
    if case.family == "tools":
        state = {"west": x + 2, "east": 0}
        expected = {"west": 2, "east": x}
    elif case.family == "repository":
        state = {"timeout": str(x), "untouched": "v1"}
        expected = {"timeout": str(x + 1), "untouched": "v1"}
    elif case.family == "extract":
        expected = {"account": identity[:6], "cents": x * 100}
    else:
        expected = {"job": identity[:6], "minutes": x + 4}
    return Task(identity, str(x), state, expected)


def agent(family: Family, identifier: str, prompt: str, mode: str, changed: bool) -> str:
    """A simulated adapter drops the legacy state only in the changed build."""
    x = int(prompt)
    response: dict[str, object]
    if mode == "unsupported" or (mode == "legacy" and changed):
        response = {}
    elif family == "tools":
        response = {"move": x}
    elif family == "repository":
        response = {"timeout": str(x + 1)}
    elif family == "extract":
        response = {"account": identifier[:6], "cents": 100 * x}
    else:
        response = {"job": identifier[:6], "minutes": 1 + max(x, 1) + 3}
    return canonical_json(response).decode()


def grade(family: Family, task: Task, answer: str) -> Grade:
    """A single local action is graded against trusted state. Invalid agent replies fail."""
    invalid = Grade(answer, hash_record(dict(invalid=True)), False)
    try:
        response = loads_json(answer)
    except (ValueError, RecursionError):
        return invalid
    if not isinstance(response, dict):
        return invalid
    observed = task.sandbox.copy()
    if family == "tools":
        move = response.get("move")
        before = observed["west"]
        if (
            set(response) == {"move"}
            and type(move) is int
            and type(before) is int
            and 0 < move <= before
        ):
            observed.update(west=before - move, east=move)
    elif family == "repository":
        if set(response) == {"timeout"}:
            observed.update(response)
    else:
        observed = response
    try:
        return Grade(answer, hash_record(observed), task.grade(observed))
    except (ValueError, TypeError, RecursionError):
        return invalid


def _action(family: Family, task: Task, mode: str, changed: bool) -> Grade:
    answer = agent(family, task.identifier, task.prompt, mode, changed)
    return grade(family, task, answer)


def panel_digest(cases: tuple[Case, ...]) -> str:
    """Check the complete control truth table before the first fixture campaign."""
    if cases != roster():
        raise ValueError("wrong external roster")
    suites: list[str] = []
    for case in cases:
        tasks = tuple(fixture(case, i) for i in range(case.n))
        suites.append(
            hash_record(dict(case=case.identity, edge=case.edge, tasks=[vars(t) for t in tasks]))
        )
        if case.kind == "surrogate":
            continue
        for task in tasks:
            for mode in ("normal", "legacy", "unsupported"):
                for changed in (False, True):
                    outcome = _action(case.family, task, mode, changed)
                    truth = mode == "normal" or (mode == "legacy" and not changed)
                    if outcome.passed != truth:
                        raise ValueError("control truth table failed")
    return hash_record(dict(domain=DOMAIN, order=suites))


class Session:
    """One suite. Each method has its own fixed domain, chronology and task states."""

    def __init__(self, case: Case, book: Book):
        self.case = case
        self.book = book
        self.tasks = tuple(fixture(case, i) for i in range(case.n))
        self.seal = case.identity
        self.bills: Counter[Stage] = Counter()
        self.prefix: list[scalar.Row] = []

    def launch(self, stage: Stage, arm: Arm) -> tuple[int, ...]:
        case = self.case
        self.bills[stage] += 1
        key = Launch(stage, case.identity, self.bills[stage], arm)
        key.check()
        # Fixed fixture sequence for plumbing tests. No production seeds or study tapes.
        rng = random.Random(hash_record(dict(domain=DOMAIN, key=vars(key))))
        changed = arm == "candidate" and case.kind != "aa"

        def mode(x: int) -> str:
            if x < (0 if case.kind == "surrogate" and case.family == "tools" else 25):
                return "unsupported"
            return "legacy" if x < 25 + case.edge and case.edge else "normal"

        states = tuple(mode(rng.randrange(1600)) for _ in self.tasks)
        debit = None
        if case.kind == "surrogate":
            request = tuple(
                Item(
                    t.identifier,
                    canonical_json(
                        [case.family, t.identifier, t.prompt, t.sandbox, state, changed]
                    ),
                )
                for t, state in zip(self.tasks, states, strict=True)
            )
            debit = self.book.reserve(key, request)
        grades = tuple(
            _action(case.family, t, state, changed)
            for t, state in zip(self.tasks, states, strict=True)
        )
        if debit is not None:
            self.book.settle(debit, grades)
        results = tuple(int(g.passed) for g in grades)
        self.seal = hash_record(
            dict(
                previous=self.seal,
                launch=vars(key),
                states=states,
                snapshots=[g.snapshot for g in grades],
                outcomes=results,
            )
        )
        return results

    def pairs(self, stage: Stage, count: int) -> Iterator[tuple[tuple[int, int], ...]]:
        for _ in range(count):
            old = self.launch(stage, "baseline")
            new = self.launch(stage, "candidate")
            row = tuple(zip(old, new, strict=True))
            if stage == "natural_arci":
                self.prefix.append(row)
            yield row


def raw_k10(session: Session, *, full: bool = False) -> str:
    """One unmodified curated gate decision after ten fresh fixture pairs."""
    np = import_module("numpy")
    case = session.case
    pairs = np.asarray(list(session.pairs("natural_k10", 10)))
    if pairs.shape != (10, case.n, 2):
        raise ValueError("incomplete raw K10 fixture")
    design = Design(case.family, case.n, case.points)
    args = (pairs[:, :, 0], pairs[:, :, 1], design.margin)
    result = apex_review_resim.installed(*args)
    if full and result != apex_review_resim.installed(*args, full=True):
        raise ValueError("agentstats full gate disagrees")
    return {-1: "BLOCK", 0: "INCONCLUSIVE", 1: "PASS"}[result.verdict]


def run(path: Path, *, replay: bool = False) -> dict[str, object]:
    """Rebuild the ordered ledger and every journal record from the fixture domain."""
    k10.check_sources()
    cases = roster()
    registration = panel_digest(cases)
    book = Book(path, registration, replay=replay)
    stream = scalar.Stream(control.OPTIONS["bellman"], gate=5)
    charges: list[int] = []
    stable: list[bool] = []
    quiet: list[bool] = []
    credit = 0
    reference_intervals: list[dict[str, object]] = []
    controls: list[budget.Control] = []
    comparisons: Counter[str] = Counter()
    labels: Counter[str] = Counter()
    receipts: list[dict[str, object]] = []
    for index, case in enumerate(cases):
        session = Session(case, book)
        opening = stream.credit
        deadline = (limit(opening) - 1) // 2
        path_at_open = route(stream.history, stable=stream.stable, required=5)
        if opening != credit or stream.history != quiet[-16:] or stream.stable != stable[-56:]:
            raise ValueError("changed opening history")
        design = Design(case.family, case.n, case.points)
        session.launch("natural_arci", "baseline")
        result = stream.step(design, session.pairs("natural_arci", deadline))
        # Separately replay only the observed prefix, using the original admission deadline.
        prior = route(quiet, stable=stable, required=5)
        checked = scalar.run(
            design, session.prefix, (limit(credit) - 1) // 2, prior, control.OPTIONS["bellman"]
        )
        credit = advance(credit, checked.launches, earn=True)
        vote = observable(design, session.prefix[:2])
        quiet.append(vote)
        stable.append(
            vote
            and all(
                a == c for (a, _), (c, _) in zip(session.prefix[0], session.prefix[1], strict=True)
            )
        )
        if (
            result.code == ERROR
            or session.bills["natural_arci"] != result.launches
            or result != checked
            or prior != path_at_open
            or stream.credit != credit
            or stream.history != quiet[-16:]
            or stream.stable != stable[-56:]
        ):
            raise ValueError("invalid synthetic settlement")
        charges.append(result.launches)
        if sum(charges) > ALLOWANCE * len(charges):
            raise ValueError("empty-start prefix violation")
        competitor = raw_k10(session, full=index == 0 and not replay)
        comparisons[competitor] += 1
        if session.bills["natural_k10"] != 20:
            raise ValueError("fixed comparison has wrong launch count")
        label = None
        if case.kind == "surrogate":
            counts = Counter(p for row in session.pairs("natural_reference", 20) for p in row)
            if sum(counts.values()) != 20 * case.n or session.bills["natural_reference"] != 40:
                raise ValueError("incomplete reference")
            label = reference(case.n, case.points, counts[1, 0], counts[0, 1])
            labels[label.label] += 1
            reference_intervals.append(
                dict(family=case.family, tasks=case.n, points=case.points, **vars(label))
            )
        verdict = VERDICTS[result.code]
        receipt: dict[str, object] = dict(
            campaign=case.identity,
            opening=opening,
            deadline=deadline,
            route=path_at_open,
            launches=result.launches,
            credit=stream.credit,
            verdict=verdict,
            k10=competitor,
            reference=vars(label) if label else None,
            seal=session.seal,
        )
        receipts.append(receipt)
        if case.kind != "surrogate":
            controls.append(
                budget.Control(
                    kind=case.kind,
                    family=case.family,
                    n=case.n,
                    points=case.points,
                    campaign_sha256=case.identity,
                    receipt_sha256=hash_record(receipt),
                    verdict=verdict,
                    missing_outcomes=0,
                    infra_errors=0,
                )
            )
    control_result = budget.controls(budget.Panel(registration_sha256=registration, rows=controls))
    invoice = book.close()
    return dict(
        domain=DOMAIN,
        synthetic=True,
        qualified=False,
        live_authorized=False,
        eligible_for_ci=False,
        dispatch_authorized=False,
        real_requests=0,
        real_spend_usd=0,
        campaigns=len(cases),
        control_campaigns=len(controls),
        control_outcomes=control_result["outcomes"],
        control_fixture_would_pass=control_result["passed"],
        wrong_controls=control_result["wrong"],
        raw_k10=dict(comparisons),
        k10_launches=20 * len(cases),
        reference_labels=dict(labels),
        reference_intervals=reference_intervals,
        reference_launches=40 * sum(labels.values()),
        arci_launches=sum(charges),
        window_excess=check_windows(charges),
        registration_fixture=registration,
        receipt_digest=hash_record(dict(rows=receipts)),
        synthetic_requests=dict(book.counts),
        simulated_micro_usd=vars(invoice),
        billing_digest=book.anchor,
    )


def main(argv: Sequence[str] | None = None) -> int:
    argparse.ArgumentParser(description=__doc__, allow_abbrev=False).parse_args(argv)
    try:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "external"
            first = run(path)
            if canonical_json(first) != canonical_json(run(path, replay=True)):
                raise ValueError("external chronology changed")
        print(canonical_json(first).decode())
        return 0
    except (OSError, ValueError, TypeError, ArithmeticError, RuntimeError, ImportError) as exc:
        print(
            json.dumps(
                dict(
                    domain=DOMAIN,
                    failed=type(exc).__name__,
                    qualified=False,
                    live_authorized=False,
                    eligible_for_ci=False,
                )
            ),
            file=sys.stderr,
        )
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
