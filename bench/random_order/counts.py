"""The files in results/: how often each rule gave each verdict, and after how many rounds."""

from __future__ import annotations

import csv
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

RULES = ("Standard", "Case history", "Random order")
COLUMNS = ("PASS", "BLOCK", "rounds", "squares")
HEADER = ("cell", "campaigns", *(f"{rule}, {column}" for rule in RULES for column in COLUMNS))


@dataclass(frozen=True)
class Count:
    """The campaigns of a cell with one rule."""

    campaigns: int = 0
    passes: int = 0
    blocks: int = 0
    rounds: int = 0  # the sum over the campaigns
    squares: int = 0  # the sum of the squares

    def __add__(self, other: Count) -> Count:
        mine, theirs = self.numbers(), other.numbers()
        return Count(*(a + b for a, b in zip(mine, theirs, strict=True)))

    def numbers(self) -> tuple[int, int, int, int, int]:
        return self.campaigns, self.passes, self.blocks, self.rounds, self.squares


Counts = tuple[Count, ...]  # one for each rule


def add(parts: Iterable[Mapping[str, Counts]]) -> dict[str, Counts]:
    found: dict[str, Counts] = {}
    for part in parts:
        for cell, counts in part.items():
            before = found.get(cell, (Count(),) * len(RULES))
            found[cell] = tuple(a + b for a, b in zip(before, counts, strict=True))
    return found


def write(path: Path, found: Mapping[str, Counts]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(HEADER)
        for cell, counts in found.items():
            each = (number for one in counts for number in one.numbers()[1:])
            writer.writerow((cell, counts[0].campaigns, *each))


def read(path: Path) -> dict[str, Counts]:
    with path.open(encoding="utf-8", newline="") as stream:
        header, *rows = csv.reader(stream)
    if tuple(header) != HEADER:
        raise SystemExit(f"{path}: other columns than expected")
    found: dict[str, Counts] = {}
    size = len(COLUMNS)
    for cell, *texts in rows:
        campaigns, *numbers = map(int, texts)
        starts = range(0, len(numbers), size)
        found[cell] = tuple(Count(campaigns, *numbers[at : at + size]) for at in starts)
    return found
