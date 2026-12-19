"""Independent checks for the paired support and continuation experiment."""

from __future__ import annotations

from fractions import Fraction
from hashlib import sha256
from math import prod
from pathlib import Path

import pytest

from arci import sparse
from arci.centered import Pair
from arci.schema import Verdict
from bench import next_stop
from bench.next_stop_model import AMP, StakeSpec, State, create, detect
from bench.next_stop_train import RECEIPT, build
from bench.night_stop_model import LOOKS, Node, keep
from bench.tuned.archive import dump, read

DESIGNS = ((100, 2), (100, 3), (200, 2), (200, 3))
ACTIVE = tuple((Node(0, 0, -1, -1),) for _ in LOOKS)


def test_intermittent_repetition_uses_baseline_stability() -> None:
    old = [0] * 4 + [3] * 96
    new = [2] * 4 + [1] * 4 + [3] * 92
    p = StakeSpec()
    picked = detect(100, 2, 3, old, new, p)
    # Four intermittent gains on stable failures and four losses on stable passes.
    assert (picked.mode, picked.amplitude, picked.mass, picked.gains) == (3, 3, 16, 8)
    assert picked.scores == (AMP[3],) * 4 + (-AMP[3],) * 4 + (0,) * 92
    # Same paired differences after changing both arm histories. None
    # of the gain tasks now has a stable baseline.
    changed = detect(100, 2, 3, [1] * 4 + old[4:], [3] * 4 + new[4:], p)
    assert changed.mode == 0 and not any(changed.scores)
    # Perfect recurrence has its own branch.
    exact = detect(100, 2, 3, old, [3] * 4 + [0] * 4 + [3] * 92, p)
    assert exact.mode == 2 and exact.amplitude == p.sustained


def test_policy_replay_and_tamper_rejection(tmp_path: Path) -> None:
    lock = read(next_stop.LOCK)
    assert lock["eligible_for_ci"] is False
    assert dump(build(read(RECEIPT))) == dump(lock)
    assert sha256(dump(lock)).hexdigest() == next_stop.FINGERPRINT
    for n, m in DESIGNS:
        assert next_stop.policy(n, m).digest == lock["designs"][f"{n}:{m}"]["digest"]
    lock["designs"]["100:2"]["limits"][0][0] += 1
    edited = tmp_path / "untrusted.json"
    edited.write_bytes(dump(lock))
    with pytest.raises(ValueError, match="unrecognized"):
        next_stop.load(edited, 100, 2)


def expected_step(s: State, side: int, row: list[Pair]) -> Fraction:
    scores, unit, stake = s.forecast(side)
    sign = 1 - 2 * side
    m = Fraction(s.points, 100)
    eta = Fraction(sign * stake, 64) / (1 - sign * m)
    assert sum(scores) == 0 and unit > 0 and 1 <= stake <= 32
    increments = []
    null = []
    for j, (value, (old, new)) in enumerate(zip(scores, row, strict=True)):
        offset = Fraction(value, unit)
        all_pairs = {(a, b): 1 + eta * (m + b - a - offset) for a in (0, 1) for b in (0, 1)}
        assert min(all_pairs.values()) >= Fraction(1, 2)
        increments.append(
            min(
                x
                for (a, b), x in all_pairs.items()
                if (old is None or old == a) and (new is None or new == b)
            )
        )
        # Heterogeneous product-law boundary with mean loss m.
        loss = 2 * m if j < s.tasks // 2 else 0
        null.append(1 + eta * (m - loss - offset))
    assert sum(null) == s.tasks and prod(null) <= 1
    return s.wealths()[side] * prod(increments, start=Fraction(1))


def test_projected_shift_and_hidden_grades() -> None:
    s = State(create(100, 2, StakeSpec(cap=125), ACTIVE, 3))
    for k in range(3):
        row: list[Pair] = [(0, int(k != j % 3)) for j in range(4)]
        row.extend((1, int(k == j % 3)) for j in range(4))
        row.extend([(1, 1)] * 92)
        assert s.step_pairs(row) == Verdict.INCONCLUSIVE and not s.held
    assert s.signal.mode == 3
    assert any(s.forecast(0)[0])
    current: list[Pair] = [(1, None), (None, 1), (None, None)]
    current.extend([(1, 1)] * 97)
    expected = tuple(expected_step(s, side, current) for side in (0, 1))
    s.step_pairs(current)
    assert s.wealths() == expected
    assert s.errored_arms == 4


def test_diffuse_allowance_can_only_move_a_retirement_cut() -> None:
    a = State(create(100, 2, StakeSpec(), ACTIVE, 3))
    b = State(create(100, 2, StakeSpec(), ACTIVE, 3, (0, 30)))
    for i in range(3):
        row = [(1, int(j // 4 != i)) for j in range(100)]
        for side in (0, 1):
            assert a.forecast(side) == b.forecast(side)
        assert a.step_pairs(row) == b.step_pairs(row) == Verdict.INCONCLUSIVE
        assert a.wealth_ratios() == b.wealth_ratios()
    first, second = a.stat(), b.stat()
    assert first[:2] == second[:2] and first[3:] == second[3:]
    assert second[2] == max(0, first[2] - 30) < first[2]


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_locked_initial_capital_and_abstention(n: int, m: int) -> None:
    s = next_stop.state(n, m)
    assert s.wealth_ratios() == sparse.INITIAL[n]
    assert tuple(x / 40 for x in s.wealths()) == (
        (Fraction(1, 40), Fraction(1, 40)) if n == 100 else (Fraction(1, 72), Fraction(1, 50))
    )
    k = n * m // 100
    for t in range(1, 21):
        assert s.step_pairs([(1, 0)] * k + [(1, 1)] * (n - k)) == Verdict.INCONCLUSIVE
        if t in LOOKS:
            assert s.held is not keep(s.policy.trees[LOOKS.index(t)], s.stat())
        if s.held:
            break
    assert s.held and s.round in (*LOOKS, 20)
    with pytest.raises(ValueError, match="stopped"):
        s.step_pairs([(1, 1)] * n)


def test_invalid_labels_and_errors_are_final() -> None:
    for n, m in ((20, 2), (100, 4)):
        with pytest.raises(ValueError, match="requires"):
            next_stop.state(n, m)
    s = next_stop.state(100, 2)
    with pytest.raises(ValueError, match="binary"):
        s.step_pairs([(1, 1)] * 99 + [(1, True)])
    assert s.round == 0 and not s.flags and not any(s.history)
    assert s.step_pairs([(None, None)] * 100) == Verdict.ERROR
    with pytest.raises(ValueError, match="stopped"):
        s.step_pairs([(1, 1)] * 100)
