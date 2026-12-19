"""Deterministic *synthetic* fixture for the server protocol. No live runner."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import NamedTuple

from .design import CLUSTERS, sign_p
from .integrity import make_record

TASKS = 8
REPEATS = 4
HALF = REPEATS * TASKS // 2
CATEGORIES = ("pass", "fail", "missing", "invalid", "timeout", "tool_error")


class Ticket(NamedTuple):
    block: int
    period: int
    persistent: bool
    repeat: int
    task: int


class Event(NamedTuple):
    ticket: Ticket
    version: str
    process: int
    context: int
    reset: bool
    attempt: int
    start: int
    end: int
    outcome: str


def digest(data: object) -> str:
    raw = json.dumps(data, separators=(",", ":"), allow_nan=False).encode("ascii")
    return hashlib.sha256(raw).hexdigest()


def schedule() -> list[Ticket]:
    """Public test vector. Never an assignment list for enrollment."""
    plan: list[Ticket] = []
    for block in range(CLUSTERS):
        first = int(digest(["test-order", block]), 16) % 2
        for period in range(2):
            for repeat in range(REPEATS):
                order = sorted(
                    range(TASKS), key=lambda t, b=block, r=repeat: digest(["test-task", b, r, t])
                )
                plan.extend(Ticket(block, period, period == first, repeat, t) for t in order)
    return plan


def fixture() -> list[Event]:
    events: list[Event] = []
    for i, ticket in enumerate(schedule()):
        # Globally unique cold starts. A slot can reuse its first process.
        process = i - (i % (2 * HALF)) if ticket.persistent else i
        value = int(digest(["test-outcome", i]), 16) % 100
        outcome = "pass" if value < 60 else "fail"
        if value >= 96:
            outcome = CATEGORIES[2:][value - 96]
        events.append(Event(ticket, "test-v1", process, i, True, 1, i * 2, i * 2 + 1, outcome))
    return events


def _controls(plan: list[Ticket], events: Sequence[Event]) -> dict[str, str]:
    # Compare against the fixed plan, never reconstruct a convenient plan from outcomes.
    good, bad, unknown = "verified", "deviation", "unavailable"
    inventory = Counter(digest(e.ticket) for e in events) == Counter(map(digest, plan))
    ordered = inventory and [e.ticket for e in events] == plan
    seen: set[int] = set()
    reuse_ok = True
    timing_ok = True
    last_end = -1
    for i, e in enumerate(events):
        if not (type(e.process) is int and e.process >= 0 and e.reset is True):
            reuse_ok = False
        if type(e.context) is not int or e.context != i:
            reuse_ok = False
        if i % (2 * HALF) and e.ticket.persistent:
            reuse_ok &= e.process == events[i - 1].process
        else:
            reuse_ok &= e.process not in seen
        seen.add(e.process)
        if type(e.start) is not int or type(e.end) is not int or not last_end < e.start < e.end:
            timing_ok = False
        else:
            last_end = e.end

    def check(condition: bool, *, available: bool = bool(events)) -> str:
        if not available:
            return unknown
        return good if condition else bad

    return {
        "inventory": check(inventory, available=True),
        "order": check(ordered, available=inventory),
        "versions": check(all(e.version == "test-v1" for e in events)),
        "isolation": check(reuse_ok, available=ordered),
        "timing": check(timing_ok),
        "retries": check(all(type(e.attempt) is int and e.attempt == 1 for e in events)),
        "grading": check(all(e.outcome in CATEGORIES for e in events)),
    }


def analyze(events: Sequence[Event]) -> dict[str, object]:
    """Only a complete rehearsal gets an endpoint. No external input or runner."""
    plan = schedule()
    controls = _controls(plan, events)
    signal = "unavailable"
    output: dict[str, object] = {"requests": len(events)}
    if all(check == "verified" for check in controls.values()):
        differences: list[int] = []
        for index in range(0, len(plan), 4 * HALF):
            halves = [
                sum(e.outcome == "pass" for e in events[j : j + HALF])
                for j in range(index, index + 4 * HALF, HALF)
            ]
            first, second = abs(halves[0] - halves[1]), abs(halves[2] - halves[3])
            differences.append((first - second) * (1 if plan[index].persistent else -1))
        pos = sum(x > 0 for x in differences)
        neg = sum(x < 0 for x in differences)
        p = sign_p(pos, neg)
        signal = "detected" if p <= Fraction(1, 20) else "not_detected"
        output["synthetic_endpoint"] = {
            "blocks": CLUSTERS,
            "slots": CLUSTERS * 2,
            "processes": len({e.process for e in events}),
            "outcomes": dict(Counter(e.outcome for e in events)),
            "differences_in_sixteenths": differences,
            "mean_difference": str(Fraction(sum(differences), HALF * CLUSTERS)),
            "positive": pos,
            "negative": neg,
            "ties": CLUSTERS - pos - neg,
            "two_sided_p": str(p),
        }
    output["record"] = make_record(
        plan_sha256=digest(plan), log_sha256=digest(events), controls=controls, signal=signal
    )
    return output


if __name__ == "__main__":
    print(json.dumps(analyze(fixture()), indent=2))
