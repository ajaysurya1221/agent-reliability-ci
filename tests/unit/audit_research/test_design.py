"""Exercise the proposed study arithmetic without opening a study."""

from __future__ import annotations

from fractions import Fraction
from math import exp

import pytest

from arci.per_task import task_evalue
from research.audit.design import (
    CLUSTERS,
    PANELS,
    design,
    offline_gate,
    powered_n,
    sign_p,
    warning_risk,
)


def test_operating_targets_are_joint() -> None:
    assert powered_n(0.02) == 80560 < PANELS
    assert 4 * exp(-PANELS * 0.0104**2 / 2) <= 0.05
    assert 4 * exp(-PANELS * (0.02 - 0.0104) ** 2 / 2) <= 0.10
    for cutoff, c1 in [(2491, False), (-786, True)]:
        assert offline_gate(cutoff, vs_c1=c1)
        assert not offline_gate(cutoff - 1, vs_c1=c1)
    with pytest.raises(ValueError):
        offline_gate(PANELS + 1, vs_c1=False)


def test_same_proposal_does_not_open_calls() -> None:
    doc = design()
    assert not any(doc[k] for k in ("live_authorized", "eligible_for_ci", "qualified"))
    block = doc["randomized_server"]
    assert isinstance(block, dict)
    assert block["calls_max"] == 6144 and block["standard_usd_max_before_tax"] == 11.79648
    assert sign_p(0, 0) == 1
    assert sign_p(59, CLUSTERS - 59) < Fraction(1, 20) < sign_p(58, CLUSTERS - 58)
    assert sign_p(37, 59) == sign_p(59, 37)
    with pytest.raises(ValueError):
        sign_p(-1, 3)


def test_error_completion_is_a_lower_envelope() -> None:
    for losses in range(6):
        for gains in range(6):
            for missing in range(5):
                completed = task_evalue(losses, gains + missing)
                for hidden_loss in range(missing + 1):
                    for hidden_gain in range(missing - hidden_loss + 1):
                        assert completed <= task_evalue(losses + hidden_loss, gains + hidden_gain)
    observed, completed = warning_risk(100, 32)
    assert observed > Fraction(7, 10) and completed < Fraction(1, 100000)
    assert warning_risk(100, 1) == (0, 0)
