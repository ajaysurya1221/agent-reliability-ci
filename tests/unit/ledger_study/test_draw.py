"""Offline ledger replay on fresh unit-test streams, independent of study randomness."""

from __future__ import annotations

import json
from collections.abc import Iterator, Sequence
from hashlib import sha256
from itertools import repeat
from pathlib import Path
from typing import Any

import pytest

from arci.centered import Pair
from arci.schema import Verdict
from bench import apex_oof, apex_stop, ledger_draw, ledger_policy, slack_stop
from bench.ledger_policy import BLOCK, ERROR, INC, PASS, Outcome, prefix, project, selected
from bench.sparse_arrays import Design
from bench.tuned.fast_validator import reference
from bench.v21_compare import gate

SEED = sha256(b"ledger-draw-tests/1").hexdigest()
SLOW = Design("deterministic", 100, 3)
SLOW_ROW: Sequence[Pair] = [(1, 0)] * 2 + [(1, 1)] * 50 + [(0, 0)] * 48


def _validator() -> Any:
    pytest.importorskip("agentstats")
    pytest.importorskip("scipy")
    return pytest.importorskip("numpy")


def test_exact_decision_at_deadline_without_reading_future_rounds() -> None:
    def rows(n: int) -> Iterator[Sequence[Pair]]:
        yield from repeat(SLOW_ROW, n)
        raise AssertionError("unadmitted round consumed")

    assert prefix(SLOW, rows(0), 60, user_limit=2) == Outcome(1, INC)
    assert prefix(SLOW, rows(9), 0) == Outcome(19, INC)
    assert prefix(SLOW, rows(10), 1) == Outcome(21, INC)
    assert prefix(SLOW, rows(10), 60, user_limit=22) == Outcome(21, INC)
    assert prefix(SLOW, rows(11), 3) == Outcome(23, PASS)
    assert prefix(SLOW, rows(11), 60) == Outcome(23, PASS)
    with pytest.raises(ValueError, match="missing admitted round"):
        prefix(SLOW, [SLOW_ROW] * 9, 1)


def test_full_paths_match_capped_replay_at_every_balance() -> None:
    d = Design("missing", 100, 2)
    block: Sequence[Pair] = [(1, 0)] * 6 + [(1, 1)] * 86 + [(0, 0)] * 8
    missing: Sequence[Pair] = [(None, 1)] * 11 + [(1, 1)] * 69 + [(0, 0)] * 20
    cases = [
        (SLOW, SLOW_ROW, Outcome(23, PASS)),
        (d, block, Outcome(9, BLOCK)),
        (d, missing, Outcome(3, ERROR)),
    ]
    for design, row, known in cases:
        for balance in range(61):
            reached = prefix(design, repeat(row), balance)
            assert reached == project(known, balance)
            after = reached.settle(balance)
            if reached.code == ERROR:
                assert after == balance
            else:
                assert after == min(60, balance + 20 - reached.launches)
    # The same path can encounter a fatal error only after the deadline.
    unknown: Sequence[Pair] = [(None, None)] * 100
    late = [SLOW_ROW] * 9 + [unknown]
    assert prefix(SLOW, late, 60) == Outcome(21, ERROR)
    assert prefix(SLOW, late, 0) == project(Outcome(21, ERROR), 0) == Outcome(19, INC)
    assert project(Outcome(21, ERROR), 1).settle(1) == 0
    assert project(Outcome(23, PASS), 10, 2).settle(10) == 10


def test_no_relaxed_capital_or_alternate_choice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    d = Design("capital", 200, 3)
    assert selected(d) == "plus(8,-6)"
    row: Sequence[Pair] = [(1, 0)] * 4 + [(1, 1)] * 156 + [(0, 0)] * 40
    assert prefix(d, repeat(row), 60) == Outcome(11, INC)
    for value in (False, True, "False"):
        with pytest.raises(ValueError, match="overrides"):
            ledger_draw.generate({"unit_capital": value}, SEED, 1)
    with pytest.raises(ValueError, match="overrides"):
        ledger_draw.generate({"selected": "slack_stop"}, SEED, 1)
    # Tampering with the old selection is detected independently of its file path.
    other = tmp_path / "choice.json"
    other.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(ledger_policy, "CHOICE", other)
    ledger_policy.choices.cache_clear()
    with pytest.raises(ValueError, match="selection"):
        selected(d)


def test_invalid_shard_or_tape_data() -> None:
    for bad in (SEED[:-1], SEED.upper(), "0" * 63 + "z", SEED + "\n"):
        with pytest.raises(ValueError, match="seed"):
            ledger_draw.generate({}, bad, 1)
    for n in (0, True, -1):
        with pytest.raises(ValueError, match="count"):
            ledger_draw.generate({}, SEED, n)
    for outcome in (Outcome(1, INC), Outcome(20, PASS), Outcome(43, INC), Outcome(3, 4)):
        with pytest.raises(ValueError, match="natural"):
            project(outcome, 2)
    with pytest.raises(ValueError, match="completed outcome"):
        Outcome(1, PASS).settle(0)
    with pytest.raises(ValueError, match="tasks"):
        selected(Design("out-of-scope", 50, 2))


def test_masked_arrays_rejected_and_missing_labels_scored_explicitly() -> None:
    np = _validator()
    d = Design("masked", 100, 2)
    old = np.zeros((2, 20, 100), dtype=bool)
    old[:, :, :80] = True
    new = old.copy()
    lost = np.zeros_like(old)
    lost[0, :, :11] = True
    lost[1, :, :4] = True
    masked = np.ma.masked_array(old, mask=lost)
    with pytest.raises(ValueError, match="plain Boolean"):
        ledger_draw.complete(d, masked, new)
    with pytest.raises(ValueError, match="plain Boolean"):
        ledger_draw.complete(d, old, masked)
    with pytest.raises(ValueError, match="plain Boolean"):
        ledger_draw.missing(d, old, new, lost, None)
    with pytest.raises(ValueError, match="dimensions"):
        ledger_draw.complete(d, old, new[:1])
    tape = ledger_draw.missing(d, old, new, lost, np.zeros_like(lost))
    assert tuple(tape[:4]) == (3, ERROR, 3, ERROR)
    assert tuple(tape[5:9]) == (17, PASS, 17, PASS)
    # The comparator receives the same lost labels, with its own health rule.
    assert tuple(tape[4::5]) == (PASS, PASS)


def _decision(d: Design, rows: list[list[Pair]], *, previous: bool = False) -> tuple[int, int]:
    state = (
        slack_stop.state(d.tasks, d.points)
        if previous
        else apex_stop.state(d.tasks, d.points, selected(d))
    )
    for t, pairs in enumerate(rows, 1):
        state.step_pairs(pairs)
        if state.held or state.verdict != Verdict.INCONCLUSIVE:
            return 2 * t + 1, (
                Verdict.BLOCK,
                Verdict.INCONCLUSIVE,
                Verdict.PASS,
                Verdict.ERROR,
            ).index(state.verdict)
    raise AssertionError("state exceeded horizon")


@pytest.mark.parametrize(("n", "m"), apex_stop.DESIGNS)
def test_tape_order_and_pairing_match_direct_scalar_legs(n: int, m: int) -> None:
    np = _validator()
    spec = next(s for s in apex_oof.cells() if s["key"] == f"loss_curve/B/{n}/{m}/3")
    tape = ledger_draw.generate(spec, SEED, 7)
    assert len(tape) == 7 * 5
    d = Design("oof-B", n, m)
    rng = np.random.Generator(np.random.PCG64(int(SEED, 16)))
    a, b, _, _ = apex_oof.draw(spec, rng, 7)
    for i, (old, new) in enumerate(zip(a, b, strict=True)):
        pairs: list[list[Pair]] = [
            list(zip(left, right, strict=True))
            for left, right in zip(old.astype(int).tolist(), new.astype(int).tolist(), strict=True)
        ]
        apex = _decision(d, pairs)
        baseline = _decision(d, pairs, previous=True)
        k10 = 1 + reference(gate(), old[:10], new[:10], d.margin)
        assert tuple(tape[5 * i : 5 * i + 5]) == (*apex, *baseline, k10)
        for balance in (0, 1, 3, 9, 15, 21, 60):
            assert prefix(d, pairs, balance) == project(Outcome(*apex), balance)


def test_complete_and_missing_study_shards_are_reproducible(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _validator()
    path = Path(ledger_draw.__file__).with_name("apex_scored_registration.json")
    cases = json.loads(path.read_bytes())["protocol"]["cells"]
    independent = next(s for s in cases if s["layout"] == "independent")
    missing = next(s for s in apex_oof.cells() if s["family"] == "missing")
    monkeypatch.setattr(ledger_draw, "BATCH", 4)
    for spec in (independent, missing):
        a = ledger_draw.generate(spec, SEED, 9)
        assert a == ledger_draw.generate(spec | {"reps": 900}, SEED, 9)
        assert len(a) == 9 * 5
        for k in (0, 2):
            assert all(n in range(3, 42, 2) for n in a[k::5])
        for k in (1, 3, 4):
            assert all(code < 4 for code in a[k::5])


def test_independent_capped_audit_catches_wrong_vector_result(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _validator()

    def wrong(*args: Any) -> Outcome:
        return Outcome(9, ERROR)

    monkeypatch.setattr(ledger_draw, "project", wrong)
    with pytest.raises(ArithmeticError, match="capped replay"):
        ledger_draw.generate(apex_oof.cells()[0], SEED, 3)
