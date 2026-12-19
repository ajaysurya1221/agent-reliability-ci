"""Independent projection, product, stopping and seal checks for v8."""

from __future__ import annotations

import json
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
from math import prod
from pathlib import Path

import pytest

from arci import centered as v7
from arci import centered_v2 as v8
from arci.change_tuned import TunedRule, TunedState, build_rule
from arci.schema import Verdict


def test_frozen_v8_implementations() -> None:
    root = Path(__file__).resolve().parents[3]
    lock = json.loads((root / "bench/v8_lock.json").read_bytes())
    files = {**lock["sources"], "src/arci/_v8_tables.py": lock["module_sha256"]}
    for file, wanted in files.items():
        assert sha256((root / file).read_bytes().replace(b"\r\n", b"\n")).hexdigest() == wanted, (
            file
        )
    for n, m in v7.DESIGNS:
        row = lock["policies"][f"{n}:{m}"]
        policy = v8.tables(n, m)
        assert (policy.limit, policy.band, policy.digest) == (
            row["limit"],
            row["band"],
            row["digest"],
        )


def design(n: int = 100, points: int = 2) -> TunedRule:
    return build_rule(
        "research", [f"t{i:03d}" for i in range(n)], 20, margin=f"{points}/100", centered_v2=True
    )


@pytest.mark.parametrize("s", [1, -1])
def test_water_filling(s: int) -> None:
    for scores, a in product(product((-5, -1, 0, 2, 6), repeat=3), (1, 14, 21, 30, 32)):
        vec, d = v8.project(scores, 7, 3, a, s)
        bound = (1 - s * F(3, 100)) * (F(32, a) - 1)
        centered = [F(s * x, d) for x in vec]
        assert sum(centered) == 0 and max(centered) <= bound
        # On all free coordinates the same Lagrange multiplier is subtracted.
        if a < 32:
            offsets = [F(s * r, 7) - x for r, x in zip(scores, centered, strict=True)]
            offsets_free = {y for y, x in zip(offsets, centered, strict=True) if x < bound}
            assert len(offsets_free) == 1 and min(offsets) in offsets_free
        assert all(
            1 + F(s * a, 64) * (outcome + F(3, 100) - F(shift, d)) / (1 - s * F(3, 100)) >= F(1, 2)
            for shift in vec
            for outcome in (-1, 0, 1)
        )


@pytest.mark.parametrize("s", [1, -1])
def test_heterogeneous_boundary_expectation_and_conservative_completion(s: int) -> None:
    # D_i is +1 with chance pi, otherwise -1. Average is exactly -.02.
    p = (F(1, 4), F(49, 100), F(73, 100))
    for action in (0, 1, 17, 32, 43, 55, 81, 91, 101, 124):
        vector, den, a = v8.forecast([3, -3, 1], 3, 2, action, s)
        expected = F(0)
        for ds in product((-1, 1), repeat=3):
            chance = prod(v if x == 1 else 1 - v for x, v in zip(ds, p, strict=True))
            ideal = F(*v7.factor(vector, den, 2, a, s, ds))
            missing = F(*v7.factor(vector, den, 2, a, s, [-s, ds[1], ds[2]]))
            assert 0 < missing <= ideal
            expected += ideal * chance
        assert expected <= 1


@pytest.mark.parametrize("n,points", v7.DESIGNS)
def test_identity_and_extremes(n: int, points: int) -> None:
    rule = design(n, points)
    assert rule.schema_version == "arci-change/8" and rule.centered and rule.centered_v2
    assert rule.name == "centered-v2" and rule.stake.startswith("centered/2:")
    assert (
        rule.stake
        != build_rule("research", rule.tasks, 20, margin=rule.margin, centered=True).stake
    )
    rule.check_plan()
    for pair, answer in (((1, 0), Verdict.BLOCK), ((0, 1), Verdict.PASS), ((1, 1), Verdict.PASS)):
        trace = TunedState(rule)
        for _ in range(v8.stop_limit(n, points)):
            trace.step_pairs([pair] * n)
            if trace.held or trace.verdict != Verdict.INCONCLUSIVE:
                break
        assert trace.verdict == answer
        with pytest.raises(ValueError, match="already stopped"):
            trace.step_pairs([pair] * n)


def test_partial_labels_and_predictability() -> None:
    a, b = (TunedState(design()) for _ in range(2))
    first = [(1, 0)] * 5 + [(0, 1)] * 5 + [(0, 0)] * 90
    assert a.step_pairs(first) == b.step_pairs(first) == Verdict.INCONCLUSIVE
    a.step_pairs([(None, None), (1, None), (None, 0), (None, 1), (0, None), *first[5:]])
    b.step_pairs([(1, 0), (1, 0), (1, 0), (0, 1), (0, 1), *first[5:]])
    assert (a.stake, a.block_stake) == (b.stake, b.block_stake)
    assert a.errored_arms == 6 and a.errored_pairs == 5
    assert all(x <= y for x, y in zip(a.wealths(), b.wealths(), strict=True))
    with pytest.raises(ValueError):
        TunedState(design(), study_variant="stable")
    with pytest.raises(ValueError):
        TunedState(design()).step(0, 0)
    with pytest.raises(ValueError):
        build_rule("r", design().tasks, 20, margin=".02", centered=True, centered_v2=True)


def test_invalid_projection_and_rule() -> None:
    for a in (0, 33):
        with pytest.raises(ValueError):
            v8.project([0], 5, 2, a, -1)
    for n, m in ((20, 2), (50, 3), (100, 1), (200, 4)):
        with pytest.raises(ValueError):
            design(n, m)
    plan = design()
    with pytest.raises(ValueError):
        TunedRule.model_validate(plan.rule_fields() | {"stake": plan.stake + "1"})
