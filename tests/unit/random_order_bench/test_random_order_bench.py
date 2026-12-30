"""The replays of the three rules must play what their tables say."""

from __future__ import annotations

import pickle
import re
from collections.abc import Mapping, Sequence
from fractions import Fraction
from itertools import pairwise
from pathlib import Path
from random import Random
from typing import Any
from zlib import crc32

import pytest

from arci.change_random_order import RandomOrderState
from arci.change_random_order import build_rule as random_order_rule
from arci.random_order_offers import TARGET, UNIT
from arci.schema import Verdict
from bench.case_history import replay as older
from bench.case_history.miro import report as miro
from bench.random_order import campaigns, page, replay
from bench.random_order.campaigns import (
    BLOCK,
    FRESH,
    LASTING,
    PASS,
    SECOND,
    STILL,
    SUITES,
    Campaign,
    Cell,
    Ground,
    Outage,
)
from bench.random_order.counts import Count, Counts, read

CELLS = {name: table.cells() for name, table in replay.TABLES.items()}
BY_NAME = {cell.name: cell for cells in CELLS.values() for cell in cells}
RESULTS = {name: read(replay.RESULTS / f"{name}.csv") for name in replay.TABLES}
PLANNED = {name: table.runs for name, table in replay.TABLES.items()}
NAMES = list(SUITES)


def drawn(cell: Cell, seed: int = 1) -> Campaign:
    return cell.draw(Random(seed), Random(seed + 1))


# ---- the campaigns -----------------------------------------------------------------------------


def test_the_settings_are_those_of_the_older_pages() -> None:
    sizes = {name: len(cells) for name, cells in CELLS.items()}
    assert sizes == {
        "miro": 171,
        "miro-margin": 19,
        "decafclaw": 473,
        "decafclaw-margin": 34,
        "made-up": 48,
        "margin": 42,
        "outages": 36,
        "outages-margin": 6,
    }
    assert len(BY_NAME) == sum(sizes.values())  # each name has its own draws


def versions(cell: Cell) -> tuple[str, str]:
    """The old and the new version of a setting of table 1."""
    first, second = cell.name.split(",")[0].split()[:2]
    return (second, first) if " swapped," in cell.name else (first, second)


@pytest.mark.parametrize("swapped", [True, False])
@pytest.mark.parametrize("table", ["miro", "miro-margin"])
def test_recorded_rounds_are_drawn_as_in_the_older_report(table: str, swapped: bool) -> None:
    data = miro.read(miro.HERE / "launches.csv")
    cell = next(cell for cell in CELLS[table] if (" swapped," in cell.name) == swapped)
    old, new = versions(cell)
    run = miro.Run(data[old], data[new])
    seed = crc32(cell.name.encode())
    rounds, _ = cell.draw(Random(seed), Random(0))
    assert rounds == miro.same_rounds(run.rounds(run.old), run.rounds(run.new), Random(seed))
    away = int(cell.line) * older.POINT * {PASS: 1, BLOCK: -1, "": 0}[cell.right]
    assert cell.margin == older.exact_loss(run) + away


def test_a_recorded_round_keeps_its_real_order() -> None:
    times = campaigns.begun()
    for cell in CELLS["miro"]:
        old, new = versions(cell)
        first = [a < b for a, b in zip(times[old], times[new], strict=True)]
        assert first.count(True) == 20  # so a drawn round has a fair coin
        chance = Random(5)
        (_, given), at = cell.draw(chance, Random(0)), Random(5).choices(range(40), k=40)
        assert given == [first[number] for number in at]
    launches = [f"old {n}" for n in range(40)], [f"new {n}" for n in range(40)]
    rounds, first = campaigns.real_rounds(
        *launches, [n < 20 for n in range(40)], Random(1), Random(2)
    )
    numbers = [int(old.split()[1]) for old, _ in rounds]
    assert [int(new.split()[1]) for _, new in rounds] == numbers
    assert first == [number < 20 for number in numbers]


@pytest.mark.parametrize("name", ["d119b5a1, 2 points, PASS", "d119b5a1, own loss"])
def test_the_launches_of_the_study_are_drawn_as_in_the_older_replay(name: str) -> None:
    run = older.comparisons()["d119b5a1"]
    cell = BY_NAME[name]
    before = older.recorded(name, run, cell.margin, 1)
    seed = crc32(name.encode())
    assert cell.draw(Random(seed), Random(0))[0] == before.draw(Random(seed))


def test_the_coin_is_fair_and_has_its_own_draws() -> None:
    cell = BY_NAME["d119b5a1, own loss"]
    chance, order = Random(1), Random(2)
    firsts = [cell.draw(chance, order)[1] for _ in range(500)]
    share = sum(map(sum, firsts)) / (500 * 40)
    assert 0.485 < share < 0.515
    assert cell.draw(Random(1), Random(3))[0] == cell.draw(Random(1), Random(4))[0]


@pytest.mark.parametrize("name", NAMES)
def test_the_real_loss_is_known(name: str) -> None:
    margin = float(SUITES[name].margin)
    moments = (-2.0, -0.6, 0.0, 0.6, 2.0)
    assert campaigns.nothing_changed(name).loss() == 0
    assert campaigns.real_loss(name).loss() == pytest.approx(2 * margin)
    # Mild moments never move the loss to the other side of the margin.
    assert all(campaigns.real_loss(name).loss(m) > 1.4 * margin for m in moments[1:4])
    # And here no moment moves it at all.
    for moment in moments:
        assert campaigns.at_the_margin(name).loss(moment) == pytest.approx(margin, abs=1e-12)
    often = 1 - campaigns.DOWN
    assert campaigns.at_the_margin(name, often).loss() * float(often) == pytest.approx(margin)


@pytest.mark.parametrize("name", NAMES)
def test_the_answers_have_the_rates_of_the_suite(name: str) -> None:
    truth, suite = campaigns.real_loss(name), SUITES[name]
    chance, order = Random(3), Random(4)
    lost = passes = 0
    for _ in range(100):
        rounds, _ = campaigns.made_up(truth, Ground("still"), chance, order)
        assert {len(launch) for pair in rounds for launch in pair} == {suite.cases}
        assert all(launch.endswith("f" * suite.always_wrong) for pair in rounds for launch in pair)
        passes += sum(old.count("P") for old, _ in rounds)
        lost += sum(old.count("P") - new.count("P") for old, new in rounds)
    launches = 100 * 40
    assert lost / launches / suite.cases == pytest.approx(2 * float(suite.margin), rel=0.1)
    closed = suite.cases - len(suite.open) - suite.always_wrong - len(truth.fixed)
    rates = [campaigns.chance(old) for old, _ in truth.open] + [old for old, _ in truth.fixed]
    assert passes / launches == pytest.approx(closed + sum(rates), rel=0.01)


def test_a_moment_belongs_to_the_launch_and_not_to_the_version() -> None:
    truth = campaigns.nothing_changed("D")
    rounds, first = campaigns.made_up(truth, Ground("second", 6.0), Random(1), Random(2))
    assert {True, False} == set(first)
    for (old, new), old_first in zip(rounds, first, strict=True):
        earlier, later = (old, new) if old_first else (new, old)
        assert later.count("P") <= 78 <= earlier.count("P") - 5  # 76 of the 106 cases always pass


def test_the_moments_are_those_that_the_page_names() -> None:
    grounds = campaigns.grounds(0.6)
    assert set(campaigns.moments(grounds[STILL], Random(1))) == {(0.0, 0.0)}
    assert set(campaigns.moments(grounds[SECOND], Random(1))) == {(0.0, -0.6)}

    def turns(name: str) -> float:
        chance, found = Random(1), 0
        for _ in range(200):
            each = [m for pair in campaigns.moments(grounds[name], chance) for m in pair]
            assert set(each) <= {0.6, -0.6}
            found += sum(a != b for a, b in pairwise(each))
        return found / (200 * 79)

    assert turns(LASTING) == pytest.approx(0.1, abs=0.01)
    assert turns(FRESH) == pytest.approx(0.5, abs=0.02)


def perfect(_: Random, order: Random) -> Campaign:
    return [("P" * 40, "P" * 40)] * 40, campaigns.coins(order)


def test_an_outage_is_a_row_of_rounds() -> None:
    down, up = "f" * 40, "P" * 40
    begins: set[int] = set()
    for seed in range(300):
        rounds, first = campaigns.with_outage(perfect, Outage(10), Random(seed), Random(seed))
        assert first == perfect(Random(0), Random(seed))[1]
        begin = rounds.index((down, down))
        begins.add(begin)
        assert rounds == [(up, up)] * begin + [(down, down)] * 10 + [(up, up)] * (30 - begin)
    assert begins == set(range(31))


def test_an_outage_in_part_and_of_one_launch() -> None:
    chance = Random(1)
    rounds, _ = campaigns.with_outage(perfect, Outage(40, lost=0.75), chance, Random(1))
    left = [launch.count("P") for pair in rounds for launch in pair]
    assert sum(left) / len(left) == pytest.approx(10, abs=1)
    rounds, _ = campaigns.with_outage(perfect, Outage(40, both=False), chance, Random(1))
    assert {(old.count("P"), new.count("P")) for old, new in rounds} == {(0, 40), (40, 0)}
    rounds, _ = campaigns.now_and_then(perfect, 0.5, chance, Random(1))
    assert set(rounds) == {("f" * 40, "f" * 40), ("P" * 40, "P" * 40)}


# ---- the rules ---------------------------------------------------------------------------------


def test_the_older_rules_give_the_same_ends_as_in_the_older_replay() -> None:
    cell = BY_NAME["d119b5a1, 3 points, PASS"]
    before = older.play(older.recorded(cell.name, older.comparisons()["d119b5a1"], cell.margin, 4))
    standard, history, _ = replay.play((cell, 0, 4))
    assert standard == replay.count(before[older.STANDARD])
    assert history == replay.count(before[older.HISTORY])


@pytest.mark.parametrize("right", [PASS, BLOCK, ""])
def test_the_random_order_rule_is_the_one_of_arci(right: str) -> None:
    """The replay gives the order by itself. ARCI takes it from its rule file."""
    truth = {PASS: campaigns.nothing_changed, BLOCK: campaigns.real_loss}.get(
        right, campaigns.at_the_margin
    )("A")
    cell = campaigns.made_up_cell(right, "A", truth, FRESH, Ground("fresh", 0.6), right)
    tasks = [f"case-{number:02}" for number in range(cell.cases)]
    seen: set[str] = set()
    for seed in range(6):
        rounds, _ = drawn(cell, seed)
        rule = random_order_rule("s", tasks, 40, margin=str(cell.margin), order_seed=f"{seed:064x}")
        first = [rule.old_first(number) for number in range(1, 41)]
        state = RandomOrderState(rule)
        looks = [
            state.advance([older.PAIR[pair] for pair in zip(old, new, strict=True)])
            for old, new in rounds
        ]
        verdict = looks[-1].verdict  # after a verdict, all later looks repeat it
        last = next(look.round for look in looks if look.verdict is verdict)
        end = verdict.value, 40 if verdict is Verdict.INCONCLUSIVE else last
        assert replay.with_random_order(cell, (rounds, first)) == end
        seen.add(verdict.value)
    assert right in seen or not right


def test_the_order_matters_only_for_the_random_order_rule(monkeypatch: pytest.MonkeyPatch) -> None:
    given: list[bool] = []

    class Seen(replay.Play):
        def advance(self, old_first: bool, pairs: Sequence[Any]) -> None:
            given.append(old_first)
            super().advance(old_first, pairs)

    monkeypatch.setattr(replay, "Play", Seen)
    cell = CELLS["margin"][-1]
    rounds, first = drawn(cell)
    before = replay.ends(cell, (rounds, first))
    assert given == first[: len(given)]
    turned = replay.ends(cell, (rounds, [not one for one in first]))
    assert turned[:2] == before[:2]


def test_block_comes_before_pass(monkeypatch: pytest.MonkeyPatch) -> None:
    class Both:
        def __init__(self, *_: object) -> None:
            self.wealth, self.round = [UNIT, UNIT], 0

        def advance(self, old_first: bool, pairs: Sequence[Any]) -> None:
            self.round += 1
            if self.round == 7:
                self.wealth = [TARGET, TARGET]

    monkeypatch.setattr(replay, "Play", Both)
    cell = CELLS["made-up"][0]
    assert replay.with_random_order(cell, drawn(cell)) == (BLOCK, 7)


# ---- parts and seeds ---------------------------------------------------------------------------


def test_the_seeds_are_fixed() -> None:
    cells = [BY_NAME[name] for name in (CELLS["margin"][7].name, CELLS["outages"][19].name)]
    assert [cell.name for cell in cells] == [
        f"margin; B; {SECOND}; 0.6",
        "outage; B; 20 rounds in a row, both launches fail",
    ]
    for cell in cells:
        one = replay.play((cell, 0, 5))
        assert one == replay.play((cell, 0, 5))
        assert one != replay.play((cell, 1, 5))


def few(monkeypatch: pytest.MonkeyPatch, table: str, cells: Sequence[Cell]) -> None:
    monkeypatch.setitem(replay.TABLES, table, replay.Table(lambda: list(cells), 5))
    monkeypatch.setattr(replay, "TOGETHER", 2)


def test_parts_make_the_same_table(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cells = [CELLS["outages"][4], CELLS["outages"][10]]  # 12 cases, so they are quick
    few(monkeypatch, "outages", cells)
    whole = replay.play_part("outages", 1, 1, 5)
    assert [counts[0].campaigns for counts in whole.values()] == [5, 5]
    for part in (1, 2, 3):
        if part == 3:
            with pytest.raises(SystemExit, match="not one complete run"):
                replay.join(tmp_path, "outages")
        replay.main(["play", "outages", "--part", f"{part}/3", "--out", str(tmp_path)])
    assert re.fullmatch(
        r"(outages, part \d of 3: \d campaigns in \d+ seconds\n){3}", capsys.readouterr().out
    )
    assert replay.join(tmp_path, "outages") == whole
    replay.main(["play", "outages", "--part", "1/2", "--out", str(tmp_path)])
    with pytest.raises(SystemExit, match="not one complete run"):
        replay.join(tmp_path, "outages")


@pytest.mark.parametrize("table", list(CELLS))
def test_another_process_can_play_a_setting(table: str) -> None:
    """With --jobs, a setting is copied to another process. It must play the same there."""
    job = (min(CELLS[table], key=lambda cell: cell.cases), 0, 2)
    assert replay.play(pickle.loads(pickle.dumps(job))) == replay.play(job)


def test_parts_with_other_numbers_of_campaigns_do_not_fit(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    few(monkeypatch, "outages", [CELLS["outages"][4], CELLS["outages"][10]])
    for part, runs in (("1/2", "2"), ("2/2", "1")):
        replay.main(["play", "outages", "--part", part, "--runs", runs, "--out", str(tmp_path)])
    with pytest.raises(SystemExit, match="do not fit together"):
        replay.join(tmp_path, "outages")


@pytest.mark.parametrize("text", ["0/3", "4/3", "1", "1/", "a/b", "1/3/5"])
def test_a_wrong_part_is_refused(text: str) -> None:
    with pytest.raises(SystemExit):
        replay.main(["play", "miro", "--part", text])


# ---- the pages ---------------------------------------------------------------------------------


def test_the_means_are_over_the_settings_and_then_over_the_groups() -> None:
    def row(group: str, passes: int, rounds: int) -> tuple[Cell, Counts]:
        cell = Cell(group, 1, Fraction(1, 20), perfect, "", group, PASS)
        return cell, (Count(100, passes, 0, 100 * rounds, 100 * rounds**2),) * 3

    rows = [row("a", 50, 10), row("a", 50, 20), row("b", 100, 30)]
    mean, error = page.average(rows, 0, page.right)
    assert mean == pytest.approx(0.75)
    # Two settings with a variance of 0.25 / 100 each, then two groups. The second has none.
    assert error == pytest.approx(2 * (2 * 0.0025 / 4 / 4) ** 0.5)
    assert page.average(rows, 0, page.launches) == pytest.approx((1 + 2 * 22.5, 0))
    count = Count(4, 1, 2, 10 + 20 + 30 + 40, 100 + 400 + 900 + 1600)
    assert page.rounds(rows[0][0], count) == pytest.approx((25, 125 / 4))
    assert page.launches(rows[0][0], count) == pytest.approx((51, 4 * 125 / 4))
    assert [page.share(count, v)[0] for v in (PASS, BLOCK, page.NONE)] == [0.25, 0.5, 0.25]


def test_the_page_is_made_from_the_results() -> None:
    folder = replay.HERE
    assert (folder / "TABLES.md").read_text("utf-8") == page.tables(CELLS, RESULTS, PLANNED)


def test_the_numbers_in_the_readme_are_those_of_the_tables() -> None:
    readme = (replay.HERE / "README.md").read_text("utf-8")
    assert readme == page.with_numbers(readme, CELLS, RESULTS, PLANNED)
    before, rest = readme.split(page.BEGIN)
    written, after = rest.split(page.END)
    tables = page.tables(CELLS, RESULTS, PLANNED)
    shown = re.findall(r"\d+\.\d+%?", written)
    assert len(shown) > 80
    assert set(shown) <= set(re.findall(r"\d+\.\d+%?", tables))
    # Outside this part there is no other share than the limit, so nothing can get old there.
    assert set(re.findall(r"\d+(?:\.\d+)?%", before + after)) == {"2.5%"}


def test_the_sentences_of_the_readme_hold() -> None:
    """If a new run contradicts one of them, the text must change."""

    def means(table: str, number: page.Number, *lines: str) -> list[float]:
        rows = [(c, RESULTS[table][c.name]) for c in CELLS[table] if not lines or c.line in lines]
        return [page.average(rows, rule, number)[0] for rule in range(3)]

    for table in ("miro", "decafclaw"):
        for distance in ("2", "3"):
            standard, history, order = means(table, page.right, distance)
            assert standard < order < history
        assert means(table, page.launches, "10")[2] == max(means(table, page.launches, "10"))
    for ground in (SECOND, FRESH):
        _, history, order = means("made-up", page.right, ground)
        assert history < order
    _, history, order = means("made-up", page.right, LASTING)
    assert order < history
    for verdict in (PASS, BLOCK):
        for table in ("miro-margin", "decafclaw-margin"):
            assert means(table, page.saying(verdict))[2] <= page.LIMIT
        for ground in (STILL, SECOND, LASTING, FRESH):
            for size in ("", "mild", "strong"):
                rows = [
                    (c, RESULTS["margin"][c.name])
                    for c in CELLS["margin"]
                    if (c.line, page.strength(c)) == (ground, size)
                ]
                if rows:
                    assert page.average(rows, 2, page.saying(verdict))[0] <= page.LIMIT
    highest = [
        max(max(counts[rule].passes, counts[rule].blocks) / counts[rule].campaigns for counts in x)
        for rule, x in enumerate([list(RESULTS["margin"].values())] * 3)
    ]
    assert highest[1] > page.LIMIT
    assert highest[0] > 10 * page.LIMIT
    longer = [f"{n} rounds in a row, both launches fail" for n in (5, 10, 20)]
    for rule in range(3):
        five, ten, twenty = (means("outages", page.saying(PASS), one)[rule] for one in longer)
        assert five < ten < twenty


def test_a_small_run_is_called_so() -> None:
    size = {name: next(iter(found.values()))[0].campaigns for name, found in RESULTS.items()}
    assert page.notice(RESULTS, size) == []
    (words,) = page.notice(RESULTS, size | {"outages": size["outages"] + 1})
    assert "come from a small run" in words
    readme = (replay.HERE / "README.md").read_text("utf-8")
    tables = (replay.HERE / "TABLES.md").read_text("utf-8")
    small = any(size[name] < PLANNED[name] for name in size)
    assert [words[:40] in " ".join(text.split()) for text in (readme, tables)] == [small, small]


def test_the_two_older_rules_have_the_numbers_of_the_older_pages() -> None:
    """So the campaigns are the same, and only the third rule is new."""
    recorded = ("miro", "miro-margin", "decafclaw", "decafclaw-margin")
    if page.notice(RESULTS, {name: PLANNED[name] for name in recorded}):
        pytest.skip("the results come from a small run")
    mine = page.tables(CELLS, RESULTS, PLANNED)
    folder = Path(older.__file__).parent

    def shares(text: str, start: str) -> list[list[str]]:
        rows = [line.strip("|").split("|") for line in text.splitlines() if line.startswith(start)]
        return [[cell.strip() for cell in row] for row in rows]

    page_1 = (folder / "miro" / "TABLES.md").read_text("utf-8")
    page_2 = (folder / "TABLES.md").read_text("utf-8")
    first, second = mine.split("## Table 2")[0], mine.split("## Table 2")[1].split("## Table 3")[0]
    for distance in (2, 3, 4, 10):
        for what in ("from the loss", "above it", "below it"):
            (old,) = shares(page_1, f"| rounds | {distance} points {what}")
            (new,) = shares(first, f"| {distance} points {what.replace('from', 'away from')}")
            assert new[1:4] == old[2:5]
            old = shares(page_2, f"| {distance} points {what.replace('from', 'away from')}")[0]
            (new,) = shares(second, f"| {distance} points {what.replace('from', 'away from')}")
            assert (new[1], new[2], new[3]) == (old[1], old[3], old[5])
    for name in ("Standard", "Case history"):
        (old,) = shares(page_1, f"| rounds | {name}, 40 rounds |")
        (new,) = shares(first, f"| {name} |")
        assert (new[2], new[5]) == (old[3], old[5])
        old = shares(page_2, f"| {name}, 40 rounds |")[0]
        (new,) = shares(second, f"| {name} |")
        assert (new[2], new[4], new[5], new[7]) == (old[1], old[3], old[4], old[6])


@pytest.mark.parametrize(
    "name", ["7f5dc25 1aa8b05 swapped, rounds, margin", "d119b5a1, 4 points, PASS"]
)
def test_the_counts_of_a_setting_come_again(name: str) -> None:
    """The seeds, the draws and the rules are still those of the results."""
    table = "miro" if "rounds" in name else "decafclaw"
    cell = next(c for c in CELLS[table] if c.name.startswith(name) and c.line == "4")
    saved = RESULTS[table][cell.name]
    assert replay.play((cell, 0, saved[0].campaigns)) == saved


def test_the_tables_come_from_a_small_run_too(tmp_path: Path) -> None:
    """All words of the page stay the same. Only the numbers come from the campaigns."""
    small: dict[str, Mapping[str, Counts]] = dict(RESULTS)
    for table in ("miro-margin", "margin", "outages", "outages-margin"):
        replay.main(["play", table, "--runs", "1", "--out", str(tmp_path)])
        small[table] = replay.join(tmp_path, table)
    text = page.tables(CELLS, small, PLANNED)

    def words(one: str) -> list[str]:
        return re.sub(r"\d[\d,.]*\d|\d", "#", one).split()

    assert text != page.tables(CELLS, RESULTS, PLANNED)
    assert words(text) == words(page.tables(CELLS, RESULTS, PLANNED | dict.fromkeys(small, 10**9)))


def test_the_commands_of_the_readme_name_every_table() -> None:
    readme = (replay.HERE / "README.md").read_text("utf-8")
    assert f"for table in {' '.join(replay.TABLES)}; do" in readme
