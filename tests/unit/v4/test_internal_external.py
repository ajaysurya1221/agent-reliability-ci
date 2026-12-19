"""Synthetic controls, fixed-look comparisons and reference classifications."""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from bench.frontier.shadow_workload import FAMILIES
from bench.v4.internal_rehearsal import external
from bench.v4.internal_rehearsal.billing import Book


def test_disjoint_cells_and_truth_tables() -> None:
    cases = external.roster()
    assert len({case.identity for case in cases}) == 64
    assert cases == external.roster()
    assert sum(case.n for case in cases if case.kind == "surrogate") == 2400
    for case in cases:
        if case.kind == "surrogate":
            continue
        assert case.edge == {"aa": 0, "exact": 16, "severe": 48}[case.kind] * case.points
        task = external.fixture(case, 0)
        for mode in ("normal", "unsupported", "legacy"):
            for changed in (False, True):
                answer = external.agent(case.family, task.identifier, task.prompt, mode, changed)
                observed = external.grade(case.family, task, answer)
                assert observed.passed == (mode == "normal" or (mode == "legacy" and not changed))
        assert task == external.fixture(case, 0)


def test_roster_and_truth_faults_stop_before_first_launch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cases = external.roster()
    with pytest.raises(ValueError, match="roster"):
        external.panel_digest(cases[::-1])
    with pytest.raises(ValueError, match="roster"):
        external.panel_digest(cases[:-1])

    def broken(*args: object) -> str:
        return "{}"

    monkeypatch.setattr(external, "agent", broken)
    with pytest.raises(ValueError, match="truth table"):
        external.panel_digest(cases)


def test_reject_extra_arguments() -> None:
    with pytest.raises(SystemExit) as exit_code:
        external.main(["--live"])
    assert exit_code.value.code == 2


def test_grader_rejects_extra_actions_and_invalid_answers() -> None:
    for family in FAMILIES:
        item = external.fixture(external.Case(family, 100, 2, "aa"), 1)
        valid = external.agent(family, item.identifier, item.prompt, "normal", False)
        for raw in ["", "null", "[]", '{"move":1,"move":1}', valid[:-1] + ',"second":true}']:
            assert not external.grade(family, item, raw).passed


def test_reference_simultaneous_kl_edges() -> None:
    zero = external.reference(100, 2, 0, 0)
    exact_endpoint = 1 - math.exp(-math.log(64 / 0.05) / 2000)
    assert zero.label == "below" and zero.lower == -zero.upper
    assert exact_endpoint <= zero.upper < exact_endpoint + 1e-12
    assert external.reference(200, 3, 4000, 0).label == "above"
    assert external.reference(200, 2, 0, 4000).label == "below"
    assert external.reference(100, 2, 40, 0).label == "unresolved"
    assert external.reference(200, 3, 185, 65).label == "unresolved"
    for loss, gain in ((-1, 10), (1, -1), (1999, 2)):
        with pytest.raises(ValueError):
            external.reference(100, 2, loss, gain)


def test_variable_paid_prefix_and_separate_domains(tmp_path: Path) -> None:
    case = external.Case("extract", 100, 2, "surrogate")

    def check(book: Book) -> str:
        session = external.Session(case, book)
        session.launch("natural_arci", "baseline")
        rows = session.pairs("natural_arci", 9)
        a = next(rows)
        assert session.bills == {"natural_arci": 3}
        assert session.prefix == [a]
        b = next(session.pairs("natural_k10", 10))
        c = next(session.pairs("natural_reference", 20))
        assert a != b and a != c and b != c
        assert session.prefix == [a]
        assert book.counts == {"natural_arci": 300, "natural_k10": 200, "natural_reference": 200}
        book.close()
        return session.seal

    path = tmp_path / "fixture"
    assert check(Book(path, case.identity)) == check(Book(path, case.identity, replay=True))


def test_raw_gate_consumes_exactly_ten_pairs(tmp_path: Path) -> None:
    pytest.importorskip("agentstats")
    case = external.Case("planning", 200, 3, "exact")
    book = Book(tmp_path / "fixture", case.identity)
    session = external.Session(case, book)
    assert external.raw_k10(session) in {"PASS", "BLOCK", "INCONCLUSIVE"}
    assert session.bills == {"natural_k10": 20}
    # The fixed comparator uses local executable controls and earns no credit.
    assert book.reserved == 0
