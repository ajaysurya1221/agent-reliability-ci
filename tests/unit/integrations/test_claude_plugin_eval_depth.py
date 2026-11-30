"""The nesting refusal does not depend on the Python version.

Python 3.14 parses 30000 nested arrays that 3.13 refuses with RecursionError, so the reader
bounds depth itself: real exports nest 9 levels, and anything over MAX_DEPTH is refused.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from arci.importers import claude_plugin_eval as reader

REAL = Path(__file__).with_name("real") / "claude_plugin_eval"


def document() -> dict[str, Any]:
    return json.loads((REAL / "v1-r1.json").read_bytes())


def nested(levels: int) -> list[Any]:
    value: list[Any] = []
    for _ in range(levels - 1):
        value = [value]
    return value


@pytest.mark.parametrize("levels", [reader.MAX_DEPTH + 1, 200, 30000])
def test_deep_root_is_refused_as_nesting(levels: int) -> None:
    raw = b"[" * levels + b"]" * levels
    with pytest.raises(reader.PluginEvalError, match="JSON nesting is too deep"):
        reader.read(raw)


def test_deep_unknown_field_is_refused() -> None:
    doc = document()
    doc["extra"] = nested(reader.MAX_DEPTH)
    with pytest.raises(reader.PluginEvalError, match="JSON nesting is too deep"):
        reader.read(json.dumps(doc).encode())


def test_unknown_field_at_the_limit_is_read() -> None:
    doc = document()
    doc["extra"] = nested(reader.MAX_DEPTH - 1)
    plain = reader.read((REAL / "v1-r1.json").read_bytes())
    assert reader.read(json.dumps(doc).encode()).rows == plain.rows


def test_real_exports_are_well_inside_the_limit() -> None:
    assert reader.MAX_DEPTH >= 64
    for path in sorted(REAL.glob("*.json")):
        arm = "with" if path.stem == "v1-withwithout" else None
        reader.read(path.read_bytes(), arm=arm)
