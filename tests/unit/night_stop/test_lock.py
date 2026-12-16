"""Lock integrity and independent checks on the selected stopping rule."""

from __future__ import annotations

from fractions import Fraction
from hashlib import sha256
from pathlib import Path

import pytest

from arci import sparse
from arci.schema import Verdict
from bench import night_stop
from bench.night_stop_lock import PICKS, build
from bench.night_stop_model import HORIZON, LOOKS, keep
from bench.tuned.archive import dump, read


def test_actual_training_receipts_replay() -> None:
    data = read(night_stop.LOCK)
    assert dump(data) == dump(build())
    assert data["eligible_for_ci"] is False
    assert sha256(dump(data)).hexdigest() == night_stop.FINGERPRINT
    assert sorted(data["designs"]) == ["100:2", "100:3", "200:2", "200:3"]
    for n, m in PICKS:
        assert night_stop.policy(n, m).digest == data["designs"][f"{n}:{m}"]["digest"]


def test_tampered_cut_fails_closed(tmp_path: Path) -> None:
    data = read(night_stop.LOCK)
    changed = tmp_path / "forged.json"
    data["designs"]["100:2"]["trees"][0][-1][1] += 1
    changed.write_bytes(dump(data))
    with pytest.raises(ValueError, match="unrecognized"):
        night_stop.load(changed, 100, 2)


@pytest.mark.parametrize(("n", "m"), ((100, 1), (50, 2), (100, 4), (150, 3)))
def test_bad_registration(n: int, m: int) -> None:
    with pytest.raises(ValueError, match="requires"):
        night_stop.state(n, m)


@pytest.mark.parametrize(("n", "m"), tuple(PICKS))
def test_directional_initial_capital_and_observable_stop(n: int, m: int) -> None:
    s = night_stop.state(n, m)
    assert s.wealth_ratios() == sparse.INITIAL[n]
    assert tuple(x / 40 for x in s.wealths()) == (
        (Fraction(1, 40), Fraction(1, 40)) if n == 100 else (Fraction(1, 72), Fraction(1, 50))
    )
    k = n * m // 100
    losses = [(1, 0)] * k + [(1, 1)] * (n - k)
    with pytest.raises(ValueError, match="completed"):
        s.stat()
    for t in range(HORIZON):
        prior = tuple(s.history)
        for side in (0, 1):
            scores, den, stake = s.forecast(side)
            assert sum(scores) == 0 and den > 0 and 1 <= stake <= 32
        assert tuple(s.history) == prior
        s.step_pairs(losses)
        assert s.verdict == Verdict.INCONCLUSIVE
        if s.round in LOOKS:
            assert s.held is not keep(s.controller.trees[LOOKS.index(s.round)], s.stat())
        if s.held:
            assert t + 1 in (*LOOKS, HORIZON)
            break
    assert s.held
    with pytest.raises(ValueError, match="stopped"):
        s.step_pairs(losses)
