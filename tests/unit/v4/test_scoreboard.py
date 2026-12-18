"""A priced term at zero spend must never be quoted as an individual power limit."""

from fractions import Fraction as F

import pytest

from bench.frontier.selection import read
from bench.v4 import scoreboard as board


def test_every_dedicated_row() -> None:
    text = board.table()
    assert text == (board.ROOT / "SCOREBOARD.md").read_text(encoding="utf8")
    rows = [line for line in text.splitlines() if line.startswith(("| B/", "| D/"))]
    assert len(rows) == len(set(rows)) == 24
    assert all(len(line.split("|")) == 10 for line in rows)


def test_prices_at_own_spend() -> None:
    base = read(board.ROOT.parent / "low_limits.json")
    adaptive = read(board.ROOT.parent / "frontier/bounds.json")
    for name, cell in adaptive["cells"].items():
        limits = cell["bounds"]
        for budget, raw in limits.items():
            if budget == "common":
                continue
            value = board.ceiling(base, adaptive, name, F(budget))
            assert limits["common"]["adaptive_upper"] < value <= raw["adaptive_upper"]
    for name in base["results"]:
        values = [board.ceiling(base, adaptive, name, F(k, 2)) for k in range(2, 41)]
        assert values == sorted(values)
        assert max(values) <= base["results"][name]["fixed"]["20"][1]
    with pytest.raises(ValueError):
        board.ceiling(base, adaptive, "D/200/2/3", F(41, 2))
