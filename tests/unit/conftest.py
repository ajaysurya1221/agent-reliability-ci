"""Opt-in compatibility for historical numerical receipt tests only."""

from __future__ import annotations

import sys
from collections.abc import Iterable
from math import fsum

import pytest


def _sum_for_archive(values: Iterable[float | int]) -> float | int:
    """Use compensated summation for float inputs and exact native integer counts."""
    items = tuple(values)
    if any(type(x) is float for x in items):
        return fsum(items)
    return sum(items)


@pytest.fixture
def archived_float_sums(monkeypatch: pytest.MonkeyPatch) -> None:
    """Reproduce the recorded means on CPython 3.11.

    The registration hashes include these four benchmark scripts. Native
    sum on 3.11 accumulates floats left to right. These summaries originally
    used compensated sums. Only the named tests on the older interpreter opt in.
    The 3.14 matrix runs unmodified, as does the canonical 3.12 validator.
    Never replace builtins.sum or relax the exact scorecard comparisons.
    """
    if sys.version_info[:2] == (3, 11):
        from bench import centered_compare, next_choice, v8_compare, v21_compare

        for module in (centered_compare, next_choice, v8_compare, v21_compare):
            monkeypatch.setattr(module, "sum", _sum_for_archive, raising=False)
