"""Independent rational checks of the unregistered near-margin strategy."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction as F
from hashlib import sha256
from math import prod
from pathlib import Path

import pytest

from arci.centered import Pair
from arci.schema import Verdict
from bench import slack_stop
from bench.edge_stop_features import GROUPS, PARAMETERS, SIXTEENTHS, single
from bench.slack_stop_model import LOOKS, Config
from bench.slack_stop_state import State, build
from bench.tuned.archive import dump, read

DESIGNS = ((100, 2), (100, 3), (200, 2), (200, 3))
ACTIVE = ((320,) * GROUPS,) * len(LOOKS)
HOLD = ((-1,) * GROUPS,) * len(LOOKS)
ZERO: tuple[int, ...] = (0,) * PARAMETERS
BASE = Config(forecast=4)


def row(n: int, m: int, miss: bool = False) -> list[Pair]:
    k = n * m // 100
    batch: list[Pair] = [(1, 0)] * (3 * k)
    batch.extend([(0, 1)] * (2 * k))
    batch.extend([(1, 1)] * (n - 5 * k))
    if miss:
        batch[3 * k] = (0, 0)
    return batch


def direct(s: State, side: int, batch: list[Pair]) -> F:
    scores, unit, a = s.forecast(side)
    sign = 1 - 2 * side
    m = F(s.points, 100)
    eta = sign * F(a, 64) / (1 - sign * m)
    assert 1 <= a <= 63 and unit >= 1 and sum(scores) == 0
    evidence = []
    expected = []
    for j, (score, (old, new)) in enumerate(zip(scores, batch, strict=True)):
        shift = F(score, unit)
        factors = {(x, y): 1 + eta * (y - x + m - shift) for x in (0, 1) for y in (0, 1)}
        assert min(factors.values()) >= F(1, 64)
        evidence.append(
            min(v for (x, y), v in factors.items() if old in (None, x) and new in (None, y))
        )
        # Heterogeneous boundary law. Exactly half the tasks have zero change,
        # the remainder lose at twice the margin. Their AM-GM upper bound is one.
        loss = 2 * m if j < s.tasks // 2 else F(0)
        expected.append((1 - loss) * factors[1, 1] + loss * factors[1, 0])
    assert sum(expected) == s.tasks and prod(expected) <= 1
    return prod(evidence) * s.wealths()[side]


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_stable_loss_and_reversing_gain_remain_safe(n: int, m: int) -> None:
    s = State(build(n, m, BASE, ACTIVE, ZERO))
    assert tuple(x / 40 for x in s.wealths()) == (
        (F(1, 40),) * 2 if n == 100 else (F(1, 72), F(1, 50))
    )
    for t in range(3):
        pair = row(n, m, miss=t == 2)
        expected = direct(s, 0, pair), direct(s, 1, pair)
        assert s.step_pairs(pair) == Verdict.INCONCLUSIVE and s.wealths() == expected
    assert s.observation.kind == 4
    # A single reversion on a stable gain can still predict a future gain.
    vector, _, _ = s.forecast(0)
    k = n * m // 100
    assert vector[0] < vector[-1] < vector[3 * k] <= vector[3 * k + 1]
    pair = row(n, m)
    pair[:4] = [(None, None), (0, None), (None, 1), (1, 0)]
    expected = direct(s, 0, pair), direct(s, 1, pair)
    s.step_pairs(pair)
    assert s.wealths() == expected and s.errored_arms == 4


def test_early_retirement_and_tie_only_change_continuation() -> None:
    def run(cuts: tuple[tuple[int, ...], ...], effects: tuple[int, ...]) -> State:
        s = State(build(100, 2, BASE, cuts, effects))
        for _ in range(2):
            assert s.step_pairs(row(100, 2)) == Verdict.INCONCLUSIVE
        return s

    active = run(ACTIVE, ZERO)
    stopped = run(HOLD, ZERO)
    assert stopped.held and not active.held and stopped.wealths() == active.wealths()
    group, distance, terms = single(active.stat(), 2)
    cut = list(ACTIVE[0])
    cut[group] = distance
    exact = (tuple(cut), *ACTIVE[1:])
    assert not run(exact, ZERO).held
    down = list(ZERO)
    down[terms[0]] = -SIXTEENTHS
    assert run(exact, tuple(down)).held
    with pytest.raises(ValueError, match="stopped"):
        stopped.step_pairs(row(100, 2))
    for _ in range(18):
        active.step_pairs(row(100, 2))
    assert active.round == 20 and active.held and active.verdict == Verdict.INCONCLUSIVE


def test_bad_round_does_not_reprice_prefix_and_error_is_terminal() -> None:
    s = State(build(100, 2, BASE, ACTIVE, ZERO))
    s.step_pairs(row(100, 2))
    before = s.forecast(0), s.forecast(1), s.wealths()
    with pytest.raises(ValueError, match="binary"):
        s.step_pairs([(True, 1)] + [(0, 0)] * 99)
    assert (s.forecast(0), s.forecast(1), s.wealths()) == before
    assert s.step_pairs([(None, None)] * 100) == Verdict.ERROR
    with pytest.raises(ValueError, match="stopped"):
        s.step_pairs(row(100, 2))


def test_baseline_instability_vetoes_crossing() -> None:
    c = replace(BASE, opening=8, early=8, cap=12)
    s = State(build(100, 2, c, ACTIVE, ZERO))
    for t in range(20):
        x = int(t >= 2)
        assert s.step_pairs([(x, x)] * 100) == Verdict.INCONCLUSIVE
        if s.held:
            break
    assert s.flags and s.crossings == (True, False) and s.held


def test_renumbering_tasks_only_permutes_the_offsets() -> None:
    rule = build(100, 2, BASE, ACTIVE, ZERO)
    left, right = State(rule), State(rule)
    for t in range(5):
        pairs = row(100, 2, miss=t == 1)
        pairs[25 + 3 * t] = (1, 0)
        assert left.step_pairs(pairs) == right.step_pairs(pairs[::-1])
        assert left.actions == right.actions
        assert left.wealths() == right.wealths()
        for side in (0, 1):
            scores, den, stake = left.forecast(side)
            assert right.forecast(side) == (scores[::-1], den, stake)


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_registered_research_only_lock(n: int, m: int) -> None:
    p = slack_stop.policy(n, m)
    s = slack_stop.state(n, m)
    assert s.rule.config.floor == 1 and s.rule.digest == p.digest == s.policy.digest
    raw = read(slack_stop.LOCK)
    assert raw["eligible_for_ci"] is False
    assert sha256(dump(raw)).hexdigest() == slack_stop.FINGERPRINT
    assert raw["profiles"][f"{n}:{m}"]["digest"] == p.digest


def test_rejects_tampering(tmp_path: Path) -> None:
    raw = read(slack_stop.LOCK)
    raw["profiles"]["100:2"]["effects"][0] += 1
    bad = tmp_path / "edited.json"
    bad.write_bytes(dump(raw))
    with pytest.raises(ValueError, match="unrecognized"):
        slack_stop.load(bad, 100, 2)


def test_rejects_invalid_design_and_profiles() -> None:
    for n, m in ((100, 1), (True, 3), (200, True), (50, 3)):
        with pytest.raises(ValueError, match="requires"):
            slack_stop.policy(n, m)
    for bad in (replace(BASE, floor=0), replace(BASE, opening=64), replace(BASE, cap=-1)):
        with pytest.raises(ValueError, match="stake"):
            build(100, 2, bad, ACTIVE, ZERO)
    with pytest.raises(ValueError, match="threshold"):
        build(100, 2, BASE, HOLD[:-1], ZERO)
    with pytest.raises(ValueError, match="adjustment"):
        build(100, 2, BASE, HOLD, ZERO[:-1])
