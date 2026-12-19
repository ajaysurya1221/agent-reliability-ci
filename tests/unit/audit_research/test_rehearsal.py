from __future__ import annotations

from collections import Counter
from fractions import Fraction
from itertools import pairwise
from typing import Any

import pytest

from research.audit.rehearsal import Event, analyze, digest, fixture, schedule


@pytest.fixture(scope="module")
def events() -> list[Event]:
    return fixture()


def test_rehearsal_inventory(events: list[Event]) -> None:
    assert len(events) == 6_144
    assert len({e.context for e in events}) == 6_144
    assert len({e.process for e in events}) == 96 * 33
    assert Counter(e.ticket.persistent for e in events) == {True: 3072, False: 3072}
    for i in range(0, len(events), 64):
        a, b = events[i : i + 32], events[i + 32 : i + 64]
        assert [e.ticket.task for e in a] == [e.ticket.task for e in b]
        assert a[0].ticket.persistent != b[0].ticket.persistent
        for j in range(0, 32, 8):
            assert sorted(e.ticket.task for e in a[j : j + 8]) == list(range(8))
    result: dict[str, Any] = analyze(events)
    assert result["record"]["plan_sha256"] == digest(schedule())
    assert result["record"]["log_sha256"] == digest(events)
    assert result["record"]["structural_status"] == "verified"
    assert result["record"]["live_authorized"] is False
    assert result["record"]["qualified"] is False
    endpoint = result["synthetic_endpoint"]
    assert sum(endpoint["outcomes"].values()) == len(events)
    assert (endpoint["positive"], endpoint["negative"], endpoint["ties"]) == (27, 50, 19)
    # Independently count assignments for the smaller tail with the Pascal recurrence.
    masses = [1]
    for _ in range(77):
        masses = [1, *(a + b for a, b in pairwise(masses)), 1]
    assert Fraction(endpoint["two_sided_p"]) == Fraction(2 * sum(masses[:28]), 2**77)


@pytest.mark.parametrize("direction", [-1, 0, 1])
def test_synthetic_direction_and_ties(events: list[Event], direction: int) -> None:
    def success(event: Event) -> bool:
        worsens = direction != 0 and event.ticket.persistent == (direction == 1)
        return not worsens or event.ticket.repeat < 2

    rows = [e._replace(outcome="pass" if success(e) else "timeout") for e in events]
    result: dict[str, Any] = analyze(rows)
    endpoint = result["synthetic_endpoint"]
    assert endpoint["differences_in_sixteenths"] == [16 * direction] * 96
    assert Fraction(endpoint["mean_difference"]) == direction
    assert Fraction(endpoint["two_sided_p"]) == (1 if direction == 0 else Fraction(1, 2**95))
    assert result["record"]["signal"] == ("not_detected" if direction == 0 else "detected")


def test_bad_logs_never_get_an_endpoint(events: list[Event]) -> None:
    first, second, *rest = events
    for reason, log in [
        ("inventory", []),
        ("inventory", events[:-1]),
        ("inventory", [first, first, *rest]),
        ("order", [second, first, *rest]),
        ("versions", [first._replace(version="test-v2"), second, *rest]),
        ("isolation", [first._replace(reset=False), second, *rest]),
        ("isolation", [first, second._replace(context=first.context), *rest]),
        ("isolation", [first, second._replace(process=events[32].process), *rest]),
        ("timing", [first, second._replace(start=first.end), *rest]),
        ("retries", [first._replace(attempt=2), second, *rest]),
        ("grading", [first._replace(outcome="other"), second, *rest]),
    ]:
        report: dict[str, Any] = analyze(log)
        assert report["record"]["controls"][reason] == "deviation"
        assert report["record"]["signal"] == "unavailable"
        assert "synthetic_endpoint" not in report
