"""How the three rules of `arci check-change` do on the same campaigns.

    python -m bench.random_order.replay play TABLE [--part 1/3] [--runs N] [--jobs 1] [--out FOLDER]
    python -m bench.random_order.replay join FOLDER
    python -m bench.random_order.replay show [--write]

`play` plays one part of the campaigns of one table and writes their counts to a file in FOLDER.
`join` puts all parts together and replaces the files in results/. `show` needs only results/. It
prints TABLES.md, or it writes this page and the numbers in README.md.

The rules are played by the modules that ARCI itself uses. The draws depend only on the names of the
settings, so the same command always gives the same counts, with any number of parts and processes.
"""

from __future__ import annotations

import argparse
import time
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from random import Random
from zlib import crc32

from arci.change_case_history import CaseHistoryRule, build_rule
from arci.random_order_bets import Play
from arci.random_order_offers import TARGET
from arci.suite_stats import SuiteRule
from bench.case_history.replay import NONE, PAIR, End, longer_standard_rule, with_history
from bench.decafclaw_history.report import decide
from bench.random_order import page
from bench.random_order.campaigns import (
    BLOCK,
    PASS,
    ROUNDS,
    Campaign,
    Cell,
    decafclaw_cells,
    made_up_cells,
    margin_cells,
    miro_cells,
    outage_cells,
    outage_margin_cells,
)
from bench.random_order.counts import Count, Counts, add, read, write

HERE = Path(__file__).parent
RESULTS = HERE / "results"
TOGETHER = 250  # made-up campaigns that are drawn with one seed


@dataclass(frozen=True)
class Table:
    cells: Callable[[], list[Cell]]
    runs: int  # campaigns for each cell


def with_verdict(cells: Callable[[], list[Cell]]) -> list[Cell]:
    return [cell for cell in cells() if cell.right]


def at_the_loss(cells: Callable[[], list[Cell]]) -> list[Cell]:
    return [cell for cell in cells() if not cell.right]


# The recorded launches are played as often as in bench/case_history.
TABLES = {
    "miro": Table(lambda: with_verdict(miro_cells), 100),
    "miro-margin": Table(lambda: at_the_loss(miro_cells), 400),
    "decafclaw": Table(lambda: with_verdict(decafclaw_cells), 150),
    "decafclaw-margin": Table(lambda: at_the_loss(decafclaw_cells), 750),
    "made-up": Table(made_up_cells, 1000),
    "margin": Table(margin_cells, 3000),
    "outages": Table(outage_cells, 1000),
    "outages-margin": Table(outage_margin_cells, 3000),
}


# ---- one campaign ------------------------------------------------------------------------------


def with_random_order(cell: Cell, campaign: Campaign) -> End:
    """The verdict and its round. If both sides cross in one round, ARCI says BLOCK."""
    play = Play(cell.cases, ROUNDS, cell.margin)
    for (old, new), old_first in zip(*campaign, strict=True):
        play.advance(old_first, [PAIR[pair] for pair in zip(old, new, strict=True)])
        for verdict, wealth in ((BLOCK, play.wealth[1]), (PASS, play.wealth[0])):
            if wealth >= TARGET:
                return verdict, play.round
    return NONE, play.round


@lru_cache(maxsize=64)
def older_rules(cell: Cell) -> tuple[SuiteRule, CaseHistoryRule]:
    tasks = [f"case-{number}" for number in range(cell.cases)]
    history = build_rule("replay", tasks, ROUNDS, margin=str(cell.margin))
    return longer_standard_rule(cell.cases, cell.margin), history


def ends(cell: Cell, campaign: Campaign) -> tuple[End, End, End]:
    """All rules see the same launches. Only the last one looks at their order."""
    standard, history = older_rules(cell)
    return (
        decide(standard, campaign[0]),
        with_history(history, campaign[0])[0],
        with_random_order(cell, campaign),
    )


# ---- many campaigns ----------------------------------------------------------------------------

Job = tuple[Cell, int, int]  # the number of the seed, and the campaigns that are drawn with it


def count(verdicts: Sequence[End]) -> Count:
    said = [verdict for verdict, _ in verdicts]
    rounds = [number for _, number in verdicts]
    squares = sum(number * number for number in rounds)
    return Count(len(said), said.count(PASS), said.count(BLOCK), sum(rounds), squares)


def play(job: Job) -> Counts:
    cell, seed, runs = job
    chance = Random(f"random order; {cell.name}; {seed}")
    if cell.older:  # so the launches are those of the older pages
        chance = Random(crc32(cell.name.encode()))
    order = Random(f"random order; {cell.name}; {seed}; which version runs first")
    played = [ends(cell, cell.draw(chance, order)) for _ in range(runs)]
    return tuple(count(rule) for rule in zip(*played, strict=True))


def jobs(cells: Iterable[Cell], runs: int) -> list[Job]:
    found: list[Job] = []
    for cell in cells:
        size = runs if cell.older else TOGETHER
        starts = range(0, runs, size)
        found += [(cell, seed, min(size, runs - start)) for seed, start in enumerate(starts)]
    return found


def play_part(
    table: str, part: int, parts: int, runs: int, processes: int = 1
) -> dict[str, Counts]:
    mine = jobs(TABLES[table].cells(), runs)[part - 1 :: parts]
    if processes == 1:
        played = list(map(play, mine))
    else:
        with ProcessPoolExecutor(processes) as pool:
            played = list(pool.map(play, mine, chunksize=2))
    return add({cell.name: counts} for (cell, _, _), counts in zip(mine, played, strict=True))


def join(folder: Path, table: str) -> dict[str, Counts]:
    """All parts of a table. A missing part, or two runs in one folder, must not go unseen."""
    files = sorted(folder.glob(f"{table}.*-of-*.csv"))
    sizes = {int(file.stem.split("-of-")[1]) for file in files}
    wanted = {f"{table}.{n}-of-{size}.csv" for size in sizes for n in range(1, size + 1)}
    if len(sizes) != 1 or {file.name for file in files} != wanted:
        raise SystemExit(f"{table}: the parts in {folder} are not one complete run")
    found = add(map(read, files))
    names = [cell.name for cell in TABLES[table].cells()]
    if set(found) != set(names) or len({counts[0].campaigns for counts in found.values()}) != 1:
        raise SystemExit(f"{table}: the parts in {folder} do not fit together")
    return {name: found[name] for name in names}


def one_part(text: str) -> tuple[int, int]:
    part, _, parts = text.partition("/")
    if not (part.isdecimal() and parts.isdecimal() and 1 <= int(part) <= int(parts)):
        raise argparse.ArgumentTypeError("write it as 1/3")
    return int(part), int(parts)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m bench.random_order.replay")
    commands = parser.add_subparsers(dest="command", required=True)
    player = commands.add_parser("play")
    player.add_argument("table", choices=TABLES)
    player.add_argument("--part", type=one_part, default=(1, 1), help="for example 1/3")
    player.add_argument("--runs", type=int, help="campaigns for each setting")
    player.add_argument("--jobs", type=int, default=1, help="processes")
    player.add_argument("--out", type=Path, default=Path("runs/random_order"))
    joiner = commands.add_parser("join")
    joiner.add_argument("folder", type=Path)
    joiner.add_argument("--results", type=Path, default=RESULTS)
    shower = commands.add_parser("show")
    shower.add_argument("--results", type=Path, default=RESULTS)
    shower.add_argument("--write", action="store_true", help="write TABLES.md and README.md")
    options = parser.parse_args(argv)
    if options.command == "play":
        began, table = time.monotonic(), options.table
        part, parts = options.part
        found = play_part(table, part, parts, options.runs or TABLES[table].runs, options.jobs)
        write(options.out / f"{table}.{part}-of-{parts}.csv", found)
        campaigns = sum(counts[0].campaigns for counts in found.values())
        took = time.monotonic() - began
        print(f"{table}, part {part} of {parts}: {campaigns} campaigns in {took:.0f} seconds")
    elif options.command == "join":
        for table in TABLES:
            write(options.results / f"{table}.csv", join(options.folder, table))
    else:
        cells = {name: table.cells() for name, table in TABLES.items()}
        results = {name: read(options.results / f"{name}.csv") for name in TABLES}
        planned = {name: table.runs for name, table in TABLES.items()}
        if options.write:
            page.write_pages(cells, results, planned)
        else:
            print(page.tables(cells, results, planned), end="")


if __name__ == "__main__":
    main()
