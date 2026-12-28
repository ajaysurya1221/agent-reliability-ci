"""The tables of bench/low_launches come from the program next to them."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path

from bench.low_launches import replay

TABLES = (Path(replay.__file__).parent / "TABLES.md").read_text().splitlines()


def one_by_one(
    work: Callable[[replay.Cell], replay.Count], cells: Sequence[replay.Cell]
) -> list[replay.Count]:
    return [work(cell) for cell in cells]


def words(lines: Sequence[str]) -> list[str]:
    """The page without the rows of its tables, which depend on the number of campaigns."""
    return [
        line.replace("--runs 50", "--runs 1")
        for above, line in zip(("", *lines), lines, strict=False)
        if not line.startswith("| ") or not above
    ]


def test_the_page_and_its_table_of_saved_launches() -> None:
    page = replay.page(1, one_by_one).splitlines()
    assert words(TABLES) == words(page)
    rows = replay.saved_rows()
    assert TABLES[(at := TABLES.index(rows[0])) : at + len(rows) + 1] == [*rows, ""]
    # Each launch of ours has a pass, and none is named in whole or in shorter campaigns.
    cells = [row.strip("| ").split(" | ") for row in rows]
    assert {(cell[3], cell[4], cell[6]) for cell in cells} == {("0", "0", "0")}
    assert sum(int(cell[2]) for cell in cells) == 17642
    assert sum(int(cell[5]) for cell in cells) == 23900


def test_one_row_of_made_up_launches() -> None:
    world = replay.Healthy(100, 5, 0.7)
    assert replay.false_alarms(replay.HEALTHY[0], 1000) in TABLES
    assert world in replay.HEALTHY and any(world.text() in line for line in TABLES)


def test_the_table_of_dead_launches() -> None:
    for tasks in replay.SIZES:
        counts = " | ".join(replay.dead_named(tasks, rounds) for rounds in replay.LENGTHS)
        assert f"| {tasks} | {counts} |" in TABLES


def test_repeating_after_every_warning_ends_in_more_wrong_passes() -> None:
    """So the warning says that each new comparison has its own chance of a wrong verdict."""
    counts = replay.repeat(replay.breaking_cell(60))
    assert counts["Case history", "PASS"][1] == 60 > counts["Case history", "PASS"][0]
    # The new version was down in round 1, and the standard rule stopped there.
    (_, passes), (_, blocks) = (counts["Standard", verdict] for verdict in ("PASS", "BLOCK"))
    assert passes + blocks == 60 and passes > 45


def test_the_warning_comes_with_the_verdicts_that_an_outage_can_turn() -> None:
    counts = {cell.name: replay.play(cell) for cell in replay.outage_cells(60)}
    never, both, only_old, only_new = counts.values()
    assert all(warned == 0 for _, warned in never.values())
    # With both versions down, a BLOCK is right and gets no warning. A PASS is wrong.
    assert both["Case history", "BLOCK"][0] > 9 and both["Case history", "BLOCK"][1] == 0
    for count in (both, only_old):
        assert sum(count.get((rule, "PASS"), (0, 0))[0] for rule in replay.RULES) > 9
        for rule in replay.RULES:
            passes, warned = count.get((rule, "PASS"), (0, 0))
            assert passes == warned
    assert only_new["Case history", "PASS"][0] > 9 and only_new["Case history", "PASS"][1] == 0
