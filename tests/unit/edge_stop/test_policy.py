"""Exact product, stopping and lock checks independent of the accelerator."""

from __future__ import annotations

from fractions import Fraction
from hashlib import sha256
from math import prod
from pathlib import Path

import pytest

from arci.centered import Pair
from arci.schema import Verdict
from bench import edge_stop
from bench.edge_stop_draw import candidate
from bench.edge_stop_features import GROUPS, PARAMETERS, SIXTEENTHS, single
from bench.edge_stop_model import LOOKS, State, build
from bench.edge_stop_train import CHOICE, lock
from bench.tuned.archive import dump, read

HOLD = ((-1,) * GROUPS,) * len(LOOKS)
ACTIVE = ((320,) * GROUPS,) * len(LOOKS)
ZERO: tuple[int, ...] = (0,) * PARAMETERS


def prefix(s: State) -> None:
    first = [(0, 1)] * 4 + [(0, 0)] * 16 + [(1, 1)] * 20
    first.extend([(1, 0)] * 4 + [(1, 1)] * 56)
    second = [(1, 1)] * 20 + [(0, 1)] * 4 + [(0, 0)] * 16
    second.extend([(1, 1)] * 4 + [(1, 0)] * 4 + [(1, 1)] * 52)
    assert s.step_pairs(first) == s.step_pairs(second) == Verdict.INCONCLUSIVE
    assert s.round == 2 and s.signal.mode == 0


def expected(s: State, side: int, sample: list[Pair]) -> Fraction:
    scores, unit, stake = s.forecast(side)
    sign = 1 - 2 * side
    margin = Fraction(2, 100)
    eta = sign * Fraction(stake, 64) / (1 - sign * margin)
    assert sum(scores) == 0 and unit > 0 and 1 <= stake <= 32
    # Only the first forty baseline tasks have changed. Their signed score
    # is lower unless the maximum stake forces every shift to zero.
    if stake == 32:
        assert not any(scores)
    else:
        assert sign * scores[0] < sign * scores[40]
    at_null = []
    evidence = []
    for j, (x, (a, b)) in enumerate(zip(scores, sample, strict=True)):
        offset = Fraction(x, unit)
        possibilities = {
            (i, k): 1 + eta * (margin + k - i - offset) for i in (0, 1) for k in (0, 1)
        }
        assert min(possibilities.values()) >= Fraction(1, 2)
        evidence.append(
            min(
                v
                for (i, k), v in possibilities.items()
                if (a is None or i == a) and (b is None or k == b)
            )
        )
        # A heterogeneous null with loss four points on half the tasks.
        loss = 2 * margin if j < 50 else Fraction(0)
        at_null.append(1 + eta * (margin - loss - offset))
    assert sum(at_null) == 100 and prod(at_null) <= 1
    return s.wealths()[side] * prod(evidence)


def test_variance_tilt_is_predictable_and_safe_under_partial_labels() -> None:
    s = State(build(candidate(), ACTIVE, ZERO))
    assert s.wealths() == (1, 1)
    prefix(s)
    row: list[Pair] = [(None, None), (0, None), (None, 1), (1, 0), (0, 1)]
    row.extend([(1, 1)] * 95)
    assert any(s.forecast(0)[0])
    lower = expected(s, 0, row), expected(s, 1, row)
    s.step_pairs(row)
    assert s.wealths() == lower and s.errored_arms == 4


def test_round_two_retirement_only_abstains() -> None:
    early = State(build(candidate(), HOLD, ZERO))
    active = State(build(candidate(), ACTIVE, ZERO))
    prefix(early)
    prefix(active)
    assert early.held and not active.held
    assert early.wealths() == active.wealths()
    with pytest.raises(ValueError, match="stopped"):
        early.step_pairs([(1, 1)] * 100)
    group, distance, terms = single(active.snapshot(), 2)
    assert len(set(terms)) == len(terms)
    assert all(0 <= q < PARAMETERS for q in terms)
    cut = list(ACTIVE[0])
    cut[group] = distance
    trees = (tuple(cut), *ACTIVE[1:])
    tie = State(build(candidate(), trees, ZERO))
    prefix(tie)
    assert not tie.held
    delta: list[int] = list(ZERO)
    delta[terms[0]] = -SIXTEENTHS
    stopped = State(build(candidate(), trees, tuple(delta)))
    prefix(stopped)
    assert stopped.held and stopped.wealths() == tie.wealths()


def test_current_labels_cannot_reprice_their_own_bet() -> None:
    s = State(build(candidate(), ACTIVE, ZERO))
    prefix(s)
    before = s.snapshot()
    stake = s.forecast(1)
    with pytest.raises(ValueError, match="binary"):
        s.step_pairs([(1, 1)] * 99 + [(True, 1)])
    assert s.snapshot() == before and s.forecast(1) == stake
    assert s.step_pairs([(None, None)] * 100) == Verdict.ERROR
    with pytest.raises(ValueError, match="stopped"):
        s.forecast(0)


def test_baseline_veto_wins_over_a_pass_crossing() -> None:
    spec = candidate()
    prices = spec.profile._replace(first_p=8, second_p=1000, usual_p=1000)
    s = State(build(spec._replace(profile=prices), ACTIVE, ZERO))
    for i in range(5):
        bit = int(i >= 2)
        assert s.step_pairs([(bit, bit)] * 100) == Verdict.INCONCLUSIVE
    assert s.held and s.crossings == (True, False) and s.flags


def test_frozen_experiment_replays_and_rejects_tampering(tmp_path: Path) -> None:
    p = edge_stop.policy(100, 2)
    raw = read(edge_stop.LOCK)
    assert raw["eligible_for_ci"] is False and raw["design"] == "100:2"
    assert p.exposure == candidate()
    assert dump(lock(p, CHOICE)) == dump(raw)
    assert sha256(dump(raw)).hexdigest() == edge_stop.FINGERPRINT
    s = edge_stop.state(100, 2)
    assert s.policy.digest == s.controller.digest == p.digest
    assert tuple(v / 40 for v in s.wealths()) == (Fraction(1, 40), Fraction(1, 40))
    raw["effects"][0] += 1
    edited = tmp_path / "edited.json"
    edited.write_bytes(dump(raw))
    with pytest.raises(ValueError, match="unrecognized"):
        edge_stop.load(edited)


@pytest.mark.parametrize(("n", "m"), [(100, 3), (200, 2), (20, 2), (100, True)])
def test_only_registered_design_is_usable(n: int, m: int) -> None:
    with pytest.raises(ValueError, match="requires"):
        edge_stop.state(n, m)


def test_invalid_policy_and_tilt_rejected() -> None:
    spec = candidate()
    with pytest.raises(ValueError, match="variance"):
        build(spec._replace(left=-1), ACTIVE, ZERO)
    with pytest.raises(ValueError, match="threshold"):
        build(spec, HOLD[:-1], ZERO)
    with pytest.raises(ValueError, match="correction"):
        build(spec, HOLD, ZERO[:-1])
