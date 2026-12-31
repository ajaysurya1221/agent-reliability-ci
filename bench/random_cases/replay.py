"""How the rule random-cases of `arci check-change` does on the campaigns of the other rules.

    python -m bench.random_cases.replay play TABLE [--part 1/4] [--runs N] [--out FOLDER]
    python -m bench.random_cases.replay join FOLDER
    python -m bench.random_cases.replay show [--write]

`play` plays one part of the campaigns of one table and writes their counts to a file in FOLDER.
`join` puts all parts together and replaces the files in results/. `show` needs only results/ here
and in bench/random_order. It prints TABLES.md, or it writes this page and the numbers in README.md.

The rule is played by the modules that ARCI itself uses. The draws depend only on the names of the
settings, so the same command always gives the same counts, with any number of parts.
"""

from __future__ import annotations

import argparse
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from random import Random

from arci.change_random_cases import MAX_PAIRS, CaseCampaign, build_rule
from arci.schema import Verdict
from bench.random_cases import page
from bench.random_cases.counts import Count, Counts, add, read, write
from bench.random_cases.settings import (
    Course,
    MadeUp,
    course,
    kind_cells,
    outage_cells,
)
from bench.random_order import counts as older_counts
from bench.random_order import replay as older
from bench.random_order.campaigns import SUITES, Cell, Ground, made_up_cells, margin_cells

HERE = Path(__file__).parent
RESULTS = HERE / "results"
ROUNDS_TABLE = "kinds-rounds"
ROUNDS = 40  # each rule may run each case so many times with each version, on average


@dataclass(frozen=True)
class Way:
    """How the rule is used."""

    old_results: int  # for each case, with the one of the first launch
    at_once: int


WAYS = {
    "Random cases": Way(1, 1),
    "with 10 old results": Way(10, 1),
    "8 pairs at a time": Way(1, 8),
}


@dataclass(frozen=True)
class Setting:
    name: str
    cases: int
    margin: Fraction
    course: Callable[[], Course]


@dataclass(frozen=True)
class Table:
    settings: Callable[[], list[Setting]]
    runs: int  # campaigns for each setting and way


def _same(cells: Callable[[], Sequence[Cell]]) -> Callable[[], list[Setting]]:
    def found() -> list[Setting]:
        return [
            Setting(cell.name, cell.cases, cell.margin, lambda cell=cell: course(cell))
            for cell in cells()
        ]

    return found


def _outages() -> list[Setting]:
    return [
        Setting(
            cell.name,
            SUITES[cell.suite].cases,
            SUITES[cell.suite].margin,
            lambda cell=cell: MadeUp(cell.truth, Ground("still"), cell.failing),
        )
        for cell in outage_cells()
    ]


TABLES = {
    "miro": Table(_same(older.TABLES["miro"].cells), 20),
    "miro-margin": Table(_same(older.TABLES["miro-margin"].cells), 60),
    "decafclaw": Table(_same(older.TABLES["decafclaw"].cells), 20),
    "decafclaw-margin": Table(_same(older.TABLES["decafclaw-margin"].cells), 60),
    "made-up": Table(_same(made_up_cells), 100),
    "margin": Table(_same(margin_cells), 100),
    "kinds": Table(_same(kind_cells), 400),
    "outages": Table(_outages, 100),
}


# ---- one campaign ------------------------------------------------------------------------------


def campaign(setting: Setting, way: Way, chance: Random) -> tuple[Verdict, int]:
    """The verdict and the number of pairs."""
    results = setting.course()
    if isinstance(results, MadeUp):
        results.start(chance)
    old: dict[str, tuple[int, int]] = {}
    while not any(passes for passes, _ in old.values()):  # ARCI refuses a suite without a pass
        for case in range(setting.cases):
            passes = sum(results.old(case, chance) for _ in range(way.old_results))
            old[f"case-{case:04d}"] = passes, way.old_results
    rule = build_rule(
        "replay",
        old,
        margin=str(setting.margin),
        max_pairs=min(MAX_PAIRS, ROUNDS * setting.cases),
        pairs_at_once=way.at_once,
        draw_seed=f"{chance.getrandbits(256):064x}",
    )
    state = CaseCampaign(rule)
    while group := state.draw():
        state.settle(results.group(group, chance))
    return state.verdict, state.pairs


# ---- many campaigns ----------------------------------------------------------------------------

TOGETHER = 20  # campaigns that are drawn with one seed


def play(setting: Setting, way: str, seed: int, runs: int) -> Count:
    text = f"random cases; {setting.name}; {way}; {seed}"
    chance = Random(int.from_bytes(sha256(text.encode()).digest()))
    ends = [campaign(setting, WAYS[way], chance) for _ in range(runs)]
    said = [verdict for verdict, _ in ends]
    return Count(
        runs,
        said.count(Verdict.PASS),
        said.count(Verdict.BLOCK),
        said.count(Verdict.ERROR),
        sum(pairs for _, pairs in ends),
        sum(pairs * pairs for _, pairs in ends),
    )


def play_part(table: str, part: int, parts: int, runs: int) -> dict[str, Counts]:
    jobs = [
        (setting, way, seed, min(TOGETHER, runs - start))
        for setting in TABLES[table].settings()
        for way in WAYS
        for seed, start in enumerate(range(0, runs, TOGETHER))
    ]
    return add(
        {setting.name: {way: play(setting, way, seed, size)}}
        for setting, way, seed, size in jobs[part - 1 :: parts]
    )


def play_rounds(runs: int) -> dict[str, older_counts.Counts]:
    """The rules with whole rounds, for the one table that bench/random_order does not have."""
    return older_counts.add(
        {job[0].name: older.play(job)} for job in older.jobs(kind_cells(), runs)
    )


def join(folder: Path, table: str) -> dict[str, Counts]:
    """All parts of a table. A missing part, or two runs in one folder, must not go unseen."""
    files = sorted(folder.glob(f"{table}.*-of-*.csv"))
    sizes = {int(file.stem.split("-of-")[1]) for file in files}
    wanted = {f"{table}.{n}-of-{size}.csv" for size in sizes for n in range(1, size + 1)}
    if len(sizes) != 1 or {file.name for file in files} != wanted:
        raise SystemExit(f"{table}: the parts in {folder} are not one complete run")
    found = add(map(read, files))
    names = [setting.name for setting in TABLES[table].settings()]
    sizes = {count.campaigns for ways in found.values() for count in ways.values()}
    if set(found) != set(names) or len(sizes) != 1:
        raise SystemExit(f"{table}: the parts in {folder} do not fit together")
    return {name: {way: found[name][way] for way in WAYS} for name in names}


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m bench.random_cases.replay")
    commands = parser.add_subparsers(dest="command", required=True)
    player = commands.add_parser("play")
    player.add_argument("table", choices=[*TABLES, ROUNDS_TABLE])
    player.add_argument("--part", type=older.one_part, default=(1, 1), help="for example 1/4")
    player.add_argument("--runs", type=int, help="campaigns for each setting and way")
    player.add_argument("--out", type=Path, default=Path("runs/random_cases"))
    joiner = commands.add_parser("join")
    joiner.add_argument("folder", type=Path)
    joiner.add_argument("--results", type=Path, default=RESULTS)
    shower = commands.add_parser("show")
    shower.add_argument("--results", type=Path, default=RESULTS)
    shower.add_argument("--write", action="store_true", help="write TABLES.md and README.md")
    options = parser.parse_args(argv)
    if options.command == "play" and options.table == ROUNDS_TABLE:
        if options.part != (1, 1):
            parser.error(f"{ROUNDS_TABLE} is played in one part")
        older_counts.write(options.out / f"{ROUNDS_TABLE}.csv", play_rounds(options.runs or 1000))
    elif options.command == "play":
        began, table = time.monotonic(), options.table
        part, parts = options.part
        found = play_part(table, part, parts, options.runs or TABLES[table].runs)
        write(options.out / f"{table}.{part}-of-{parts}.csv", found)
        played = [count for ways in found.values() for count in ways.values()]
        print(
            f"{table}, part {part} of {parts}: {sum(count.campaigns for count in played)} "
            f"campaigns with {sum(count.pairs for count in played):,} pairs in "
            f"{time.monotonic() - began:.0f} seconds"
        )
    elif options.command == "join":
        for table in TABLES:
            write(options.results / f"{table}.csv", join(options.folder, table))
        rounds = older_counts.read(options.folder / f"{ROUNDS_TABLE}.csv")
        if set(rounds) != {cell.name for cell in kind_cells()}:
            raise SystemExit(f"{ROUNDS_TABLE}: the file in {options.folder} is not complete")
        older_counts.write(options.results / f"{ROUNDS_TABLE}.csv", rounds)
    else:
        found = {name: read(options.results / f"{name}.csv") for name in TABLES}
        rounds = older_counts.read(options.results / f"{ROUNDS_TABLE}.csv")
        if options.write:
            page.write_pages(found, rounds)
        else:
            print(page.tables(found, rounds), end="")


if __name__ == "__main__":
    main()
