"""The known test on KNOWN_TEST.md must be fair, and it must play the campaigns of the rule."""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from fractions import Fraction
from itertools import product
from pathlib import Path
from random import Random

import pytest

from bench.case_history.replay import NONE
from bench.random_order import known_test, page, replay
from bench.random_order.campaigns import BLOCK, PASS, Campaign, Cell
from bench.random_order.counts import Count
from bench.random_order.known_test import AT_THE_LOSS, BETS, RIGHT, TOGETHER, WAYS

TABLES = (*RIGHT, *AT_THE_LOSS)
ROWS = {table: known_test.read(table) for table in TABLES}
LARGEST, MIXTURE, FORECAST = BETS - 1, BETS, BETS + 1  # their places in known_test.ends
NOTHING = (NONE, 40)


def a_cell(cases: int, margin: Fraction, right: str = "") -> Cell:
    return Cell("test", cases, margin, known_test.calm, "", "", right)


def same(cases: int, rounds: int = 40) -> Campaign:
    """No case differs in any round."""
    return [("P" * cases, "P" * cases)] * rounds, [at % 3 == 0 for at in range(rounds)]


# ---- the test itself ---------------------------------------------------------------------------


def launch(cases: int, chance: Random) -> str:
    return "".join(chance.choice("Pf") for _ in range(cases))


@pytest.mark.parametrize("forecast", [False, True])
def test_no_bet_wins_on_average_if_the_loss_is_the_margin(forecast: bool) -> None:
    """Whole launches are drawn here. So the cases of a round hang together in any way."""
    chance, tried = Random(7), 0
    while tried < 300:
        cases = chance.randint(1, 6)
        laws = {
            first: [(launch(cases, chance), launch(cases, chance)) for _ in range(3)]
            for first in (True, False)
        }
        won = sum(new.count("P") - old.count("P") for law in laws.values() for old, new in law)
        margin = Fraction(-won, 6 * cases)
        if not 0 < margin < 1:
            continue
        tried += 1
        size = chance.randrange(12)
        before = [(launch(cases, chance), launch(cases, chance)) for _ in range(size)]
        order = [chance.random() < 0.5 for _ in range(size)]
        last = [
            known_test.gains(a_cell(cases, margin), ([*before, results], [*order, first]), forecast)
            for first, law in laws.items()
            for results in law
        ]
        for side in (0, 1):
            each = [sides[side][-1] for sides in last]
            assert sum(each) == pytest.approx(0, abs=1e-12)  # so the average factor is 1
            assert min(each) >= -1 - 1e-12  # and no factor of a legal bet is negative


def test_the_largest_bet_cannot_be_larger() -> None:
    cell = a_cell(4, Fraction(1, 5))
    worst = [("PPPP", "ffff")], [True]
    best = [("ffff", "PPPP")], [True]
    assert known_test.gains(cell, worst)[0] == [-1]
    assert known_test.gains(cell, best)[1] == [-1]
    # With a forecast it is the same, once both orders have been seen.
    before = [("PPPP", "PPff"), ("PPff", "PPPP")]  # x is -1/2 and then 1/2, so h is -1/2
    lost = known_test.gains(cell, ([*before, ("PPPP", "ffff")], [True, False, False]), True)
    won = known_test.gains(cell, ([*before, ("ffff", "PPPP")], [True, False, True]), True)
    assert lost[0][-1] == pytest.approx(-1)
    assert won[1][-1] == pytest.approx(-1)


def test_a_forecast_helps_if_the_order_matters_much() -> None:
    """The version that runs first passes half of the cases more. There is no loss."""
    order = [at % 2 == 0 for at in range(40)]
    rounds = [("PPff", "ffff") if first else ("ffff", "PPff") for first in order]
    found = known_test.ends(a_cell(4, Fraction(1, 5)), (rounds, order))
    assert found[LARGEST] == NOTHING
    assert found[FORECAST][0] == PASS


def test_the_accounts_and_the_verdicts() -> None:
    assert known_test.account([1, -0.5, 1]) == [2, 1, 2]
    assert known_test.account([1, -0.5, 1], 0.5) == [1.5, 1.125, 1.6875]
    assert known_test.verdict([1, 40, 50], [1, 1, 40]) == (PASS, 2)
    assert known_test.verdict([1, 40, 50], [1, 40, 1]) == (BLOCK, 2)
    assert known_test.verdict([1, 39.9], [1, 0]) == (NONE, 2)
    lost = [("PPPPP", "fffff")] * 40, same(5)[1]
    found = known_test.ends(a_cell(5, Fraction(1, 10)), lost)
    assert {verdict for verdict, _ in found[BETS // 2 :]} == {BLOCK}
    rounds = [number for _, number in found[:BETS]]
    assert rounds == sorted(rounds, reverse=True)  # here a larger bet is never slower
    assert rounds[LARGEST] < found[MIXTURE][1] < rounds[0]


# ---- what no such test can change --------------------------------------------------------------


def test_with_no_difference_and_ten_points_the_largest_bet_gives_pass_in_round_36() -> None:
    found = known_test.ends(a_cell(20, Fraction(1, 10)), same(20))
    assert found[LARGEST] == found[FORECAST] == (PASS, 36)
    assert found[MIXTURE] == NOTHING
    assert set(found[:20]) == {NOTHING}  # with 20/24 of it or less, 40 rounds are not enough
    # In whole numbers: 40 times 9^36 is less than 10^36, and with 35 it is not.
    assert 40 * 9**36 <= 10**36
    assert 40 * 9**35 > 10**35


def test_below_8_8_points_nothing_gives_pass_in_40_rounds_if_nothing_differs() -> None:
    smallest = known_test.smallest_margin()
    assert 0.088 < smallest < 0.0881
    assert 40 * (1000 - 88) ** 40 > 1000**40  # so 1 / (1 - m)^40 is below 40 at 8.8 points
    for thousandths in range(1, 89):
        cell = a_cell(20, Fraction(thousandths, 1000))
        assert set(known_test.ends(cell, same(20))) == {NOTHING}
        # Any other legal bets, a new one for each round, do not get there either.
        chance = Random(thousandths)
        gained = known_test.gains(cell, same(20))[0]
        account = math.prod(1 + chance.random() * gain for gain in gained)
        assert account <= math.prod(1 + gain for gain in gained) < known_test.GOAL
    assert known_test.ends(a_cell(20, Fraction(881, 10000)), same(20))[LARGEST] == (PASS, 40)


def test_the_calculated_columns() -> None:
    for table in ("miro", "decafclaw"):
        for cell, (_, *known) in ROWS[table]:
            chance, _ = known_test.at_most(cell, known[0])
            needed, _ = known_test.rounds_needed(cell, known[0])
            assert known_test.growth(cell) ** needed >= 40 > known_test.growth(cell) ** (needed - 1)
            assert (chance == 1) == (needed <= 40)
            for count in known:
                right = count.passes if cell.right == PASS else count.blocks
                noise = 3 * math.sqrt(chance * (1 - chance) / count.campaigns)
                assert right / count.campaigns <= chance + noise
    # If every round shows the mean, the largest bet gets there in the calculated round.
    for right, lost in ((PASS, 2), (BLOCK, 6)):
        cell = Cell("test", 20, Fraction(1, 5), known_test.calm, "10", "", right)
        rounds = [("P" * 20, "P" * (20 - lost) + "f" * lost)] * 60
        campaign = rounds, [True] * 60
        needed = known_test.rounds_needed(cell, Count())[0]
        assert known_test.ends(cell, campaign)[LARGEST] == (right, needed)


def test_the_bad_rounds_of_the_proof_move_the_loss_exactly_to_the_margin() -> None:
    """All cases fail with one version alone, with a chance of p. Else a round is as before."""
    seen: set[tuple[str, str]] = set()
    for table in ("miro", "decafclaw"):
        for cell, _ in ROWS[table]:
            side = 1 if cell.right == PASS else -1
            distance = cell.margin if cell.line == "same" else Fraction(int(cell.line), 100)
            loss = cell.margin - side * distance
            p = distance / (1 - side * cell.margin + distance)
            assert 0 < p < 1
            assert (1 - p) * loss + p * side == cell.margin
            # So a test that keeps its limit has the right verdict in at most this many campaigns.
            limit = min(1.0, float(1 / (40 * (1 - p) ** 40)))
            assert known_test.at_most(cell, Count())[0] == pytest.approx(limit)
            seen.add((cell.line, cell.right))
    assert len(seen) == 9  # four distances with both verdicts, and no difference


# ---- cases that fail together ------------------------------------------------------------------


def test_the_example_with_cases_that_fail_together() -> None:
    good, down = ("P" * 20, "P" * 20), ("P" * 20, "f" * 20)
    # Without a bad round, the rule says PASS in round 8 with every order, so no order avoids it.
    for first in product((True, False), repeat=8):
        campaign = [good] * 40, [*first, *[True] * 32]
        assert replay.with_random_order(TOGETHER, campaign) == (PASS, 8)
    # And the known test says it in round 36, but never after a bad round.
    assert known_test.ends(TOGETHER, ([good] * 40, [True] * 40))[LARGEST] == (PASS, 36)
    for bad in range(36):
        rounds = [down if at == bad else good for at in range(40)]
        assert known_test.ends(TOGETHER, (rounds, [True] * 40))[LARGEST][0] != PASS
    assert 0.9**36 < 0.025 < 0.9**8


# ---- the campaigns and the counts --------------------------------------------------------------


@pytest.mark.parametrize("table", TABLES)
def test_the_campaigns_are_those_of_the_rule(table: str, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[Campaign] = []

    def ends(cell: Cell, campaign: Campaign) -> tuple[replay.End, ...]:
        seen.append(campaign)
        return (NOTHING,) * 3

    monkeypatch.setattr(replay, "ends", ends)
    cells = replay.TABLES[table].cells()
    for cell in (cells[0], cells[-1]):
        for seed in (0, 1):
            seen.clear()
            replay.play((cell, seed, 3))
            assert list(known_test.drawn((cell, seed, 3))) == seen
            assert len(seen) == 3


@pytest.mark.parametrize("table", ["miro", "miro-margin", "decafclaw"])
def test_the_counts_can_be_played_again(table: str) -> None:
    for cell, (_, *known) in ROWS[table][:: len(ROWS[table]) // 2]:
        *fixed, mixture, forecast = known_test.play((cell, 0, replay.TABLES[table].runs))
        best = known_test.in_hindsight(cell, tuple(fixed))
        assert known == [fixed[-1], best, mixture, forecast]


def test_the_best_bet_is_picked_for_each_setting() -> None:
    counts = tuple(Count(10, *each, 0, 0) for each in ((3, 1), (3, 2), (2, 4), (1, 4)))
    for right, best in ((PASS, 1), (BLOCK, 3), ("", 2)):
        assert known_test.in_hindsight(a_cell(1, Fraction(1, 10), right), counts) == counts[best]


def test_a_table_has_the_counts_of_each_way_in_its_place(monkeypatch: pytest.MonkeyPatch) -> None:
    """Two settings in which the largest bet, the mixture and the forecast do not do the same."""
    apart = [cell for cell, (_, *known) in ROWS["miro"] if len({known[0], *known[2:]}) == 3]
    cells = [cell for cell in apart if cell.line == "10"][:2]
    assert len(cells) == 2
    runs = replay.TABLES["miro"].runs
    monkeypatch.setitem(replay.TABLES, "miro", replay.Table(lambda: cells, runs))
    played = known_test.play_table("miro")
    assert list(played) == [cell.name for cell in cells]
    for cell in cells:
        *fixed, mixture, forecast = known_test.play((cell, 0, runs))
        assert len({fixed[-1], mixture, forecast}) == 3  # so a wrong place would show
        best = known_test.in_hindsight(cell, tuple(fixed))
        assert played[cell.name] == (fixed[-1], best, mixture, forecast)


def test_the_program_plays_and_reads_a_table(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    table = "outages-margin"
    cells = replay.TABLES[table].cells()[4:]  # with 12 and with 48 cases
    monkeypatch.setitem(replay.TABLES, table, replay.Table(lambda: cells, 5))
    monkeypatch.setattr(replay, "TOGETHER", 2)
    monkeypatch.setattr(replay, "RESULTS", tmp_path)
    replay.write(tmp_path / f"{table}.csv", replay.play_part(table, 1, 1, 5))
    known_test.main(["play", table])
    assert re.fullmatch(r"outages-margin: played in \d+ seconds\n", capsys.readouterr().out)
    played = known_test.play_table(table)
    assert {cell.name: tuple(known) for cell, (_, *known) in known_test.read(table)} == played
    assert {count.campaigns for counts in played.values() for count in counts} == {5}
    monkeypatch.setitem(replay.TABLES, table, replay.Table(lambda: cells, 4))
    known_test.main(["play", table])
    with pytest.raises(SystemExit, match="other campaigns"):
        known_test.read(table)
    text = known_test.file_of(table).read_text("utf-8")
    known_test.file_of(table).write_text(text.replace("Largest", "Smallest"), "utf-8")
    with pytest.raises(SystemExit, match="other settings or columns"):
        known_test.read(table)


# ---- the page ----------------------------------------------------------------------------------


def test_the_page_is_made_from_the_counts(capsys: pytest.CaptureFixture[str]) -> None:
    text = (replay.HERE / "KNOWN_TEST.md").read_text("utf-8")
    assert text == known_test.text_of_the_page()
    known_test.main(["show"])
    assert capsys.readouterr().out == text
    assert all(len(line) <= 100 for line in text.splitlines() if not line.startswith("|"))
    assert len(re.findall(r"^\| \d+ points away", text, re.MULTILINE)) == 8


def test_the_sentences_of_the_page_hold() -> None:
    """If a new run contradicts one of them, the text must change."""

    def shares(rows: Sequence[known_test.Row]) -> list[float]:
        return known_test.means(rows, page.right)

    for table in RIGHT:
        for cell, (_, largest, best, *_) in ROWS[table]:
            assert page.right(cell, best) == page.right(cell, largest)
    for table in ("miro", "decafclaw"):
        for line in ("2", "3", "4", "same"):
            rows = [row for row in ROWS[table] if row[0].line == line]
            if rows:
                rule, *known = shares(rows)
                assert rule > 0.6
                assert max(known) == 0
                assert page.average(rows, 0, known_test.at_most)[0] < 0.2
        rule, largest, _, mixture, forecast = shares(
            [row for row in ROWS[table] if row[0].line == "10"]
        )
        assert rule > 0.9995  # "100.0% in both"
        assert largest > forecast > 0.5 > 0.05 > mixture
    for table in AT_THE_LOSS:
        for _, (_, *known) in ROWS[table]:
            for count in known:
                assert max(count.passes, count.blocks) / count.campaigns < 0.0025
    assert len(WAYS) == 4  # "We play it in four ways"
