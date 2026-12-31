"""The files in results/: how often the rule gave each verdict, and after how many pairs."""

from __future__ import annotations

import csv
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import NamedTuple


class Count(NamedTuple):
    """The campaigns of one setting that use the rule in one way."""

    campaigns: int = 0
    passes: int = 0
    blocks: int = 0
    errors: int = 0
    pairs: int = 0  # the sum over the campaigns
    squares: int = 0  # the sum of the squares


Counts = Mapping[str, Count]  # by the way in which the rule is used
HEADER = ("setting", "way", "campaigns", "PASS", "BLOCK", "ERROR", "pairs", "squares")


def add(parts: Iterable[Mapping[str, Counts]]) -> dict[str, Counts]:
    found: dict[str, dict[str, Count]] = {}
    for part in parts:
        for setting, ways in part.items():
            mine = found.setdefault(setting, {})
            for way, count in ways.items():
                before = mine.get(way, Count())
                mine[way] = Count(*(a + b for a, b in zip(before, count, strict=True)))
    return dict(found)


def write(path: Path, found: Mapping[str, Counts]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(HEADER)
        for setting, ways in found.items():
            writer.writerows((setting, way, *count) for way, count in ways.items())


def read(path: Path) -> dict[str, Counts]:
    with path.open(encoding="utf-8", newline="") as stream:
        header, *rows = csv.reader(stream)
    if tuple(header) != HEADER:
        raise SystemExit(f"{path}: other columns than expected")
    return add({setting: {way: Count(*map(int, numbers))}} for setting, way, *numbers in rows)
