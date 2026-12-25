"""The answers that the website is checked against are the command's own."""

from __future__ import annotations

import json
import math
from typing import Any

from tests.unit.compare import vectors


def same(left: Any, right: Any) -> bool:
    if isinstance(left, float) or isinstance(right, float):
        return left is not None and right is not None and math.isclose(left, right, abs_tol=1e-9)
    if isinstance(left, dict) and isinstance(right, dict):
        return left.keys() == right.keys() and all(same(left[key], right[key]) for key in left)
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(map(same, left, right))
    return left == right


def test_the_saved_answers_are_current() -> None:
    saved = json.loads(vectors.VECTORS.read_text(encoding="utf-8"))
    current = json.loads(vectors.build())
    assert len(saved) == len(current) >= 60
    for before, now in zip(saved, current, strict=True):
        assert same(before, now), f"run python -m tests.unit.compare.vectors: {now['name']}"
    assert len({case["name"] for case in saved}) == len(saved)
