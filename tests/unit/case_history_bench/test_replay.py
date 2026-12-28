"""The replay study must play what its tables say."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from fractions import Fraction
from itertools import pairwise
from pathlib import Path
from random import Random

import pytest

from arci.outcomes import outcome_rule_from_mapping, rule_of
from bench.case_history import replay
from bench.case_history.replay import AT_ONCE, HISTORY, STANDARD, Cell, Ends, Moments, Panel
from bench.decafclaw_history.report import Run, exact_loss, load, verdicts

ROWS = replay.comparisons()
NAME = "d119b5a1"  # 40 cases and a loss of 3.58 points
ONE = {NAME: ROWS[NAME]}
PASS, BLOCK = ("P" * 40, "P" * 40), ("P" * 40, "f" * 40)


def play_all(cells: Sequence[Cell]) -> list[Ends]:
    return list(map(replay.play, cells))


def test_the_rows_are_the_51_comparisons_in_both_directions() -> None:
    assert len(ROWS) == 102
    assert all(exact_loss(ROWS[f"{name} undone"]) == -exact_loss(ROWS[name]) for name in ONE)
    assert len(replay.at_the_margin(ROWS)) == 34


def test_the_standard_rule_is_the_one_that_arci_uses() -> None:
    made = {"margin": "1/41", "tasks": [f"case-{n}" for n in range(41)], "max_rounds": 40}
    mapping = {"schema_version": "arci-outcomes/1", "suite_id": "s", "fixed_before_runs": True}
    assert replay.longer_standard_rule(41, Fraction(1, 41)) == rule_of(
        outcome_rule_from_mapping(mapping | made)
    )


def test_a_campaign_has_whole_recorded_launches() -> None:
    run = ROWS[NAME]
    old, new = run.rounds(run.old), run.rounds(run.new)
    rounds = replay.whole_launches(old, new, None, Random(1))
    assert len(rounds) == 40
    assert {a for a, _ in rounds} <= set(old)
    assert {b for _, b in rounds} <= set(new)


@pytest.mark.parametrize(("failed", "side"), [("old", 0), ("new", 1)])
def test_one_launch_of_the_first_twenty_rounds_fails(failed: str, side: int) -> None:
    fails = "f" * 40
    hit: set[int] = set()
    for seed in range(200):
        rounds = replay.whole_launches(["P" * 40], ["P" * 40], failed, Random(seed))
        (bad,) = [number for number, pair in enumerate(rounds) if pair != PASS]
        assert (rounds[bad][side], rounds[bad][1 - side]) == (fails, "P" * 40)
        hit.add(bad)
    assert hit == set(range(20))


def test_a_fifth_of_one_launch_fails() -> None:
    hit: set[int] = set()
    for seed in range(40):
        rounds = replay.whole_launches(["P" * 44], ["P" * 44], "new", Random(seed), Fraction(1, 5))
        ((old, new),) = [pair for pair in rounds if pair != ("P" * 44, "P" * 44)]
        assert (old, new.count("f")) == ("P" * 44, 9)
        hit |= {case for case, letter in enumerate(new) if letter == "f"}
    assert hit == set(range(44))


def test_rare_outages_hit_one_launch_in_ten() -> None:
    chance = Random(5)
    lost = [share for _ in range(500) for share in replay.rare_outages(chance)]
    assert len(lost) == 500 * 40
    assert set(lost) == {0, 0.4}
    assert lost.count(0.4) / len(lost) == pytest.approx(0.1, abs=0.01)


def test_the_drift_rises_evenly_from_0_to_10_percent() -> None:
    lost = replay.slow_drift(Random(1))
    assert (len(lost), lost[0], lost[-1]) == (40, 0, 0.1)
    assert [b - a for a, b in pairwise(lost)] == pytest.approx([0.1 / 39] * 39)


def test_only_right_answers_of_the_new_version_get_lost() -> None:
    launch = "P" * 100 + "f" * 100
    rounds = replay.made_worse([launch], lambda _: [0] * 20 + [0.5] * 19 + [1], Random(6))
    assert {old for old, _ in rounds} == {launch}
    assert all(new.endswith("f" * 100) for _, new in rounds)
    right = [new.count("P") for _, new in rounds]
    assert (set(right[:20]), right[-1]) == ({100}, 0)
    assert all(30 < number < 70 for number in right[20:39])


@pytest.mark.parametrize("what", replay.WORSE)
def test_the_margin_is_the_mean_loss_of_the_worse_version(what: str) -> None:
    ((cell,), chance) = replay.worse_cells(ONE, what, 1), Random(7)
    lost = [old.count("P") - new.count("P") for _ in range(500) for old, new in cell.draw(chance)]
    assert sum(lost) / len(lost) / 40 == pytest.approx(float(cell.margin), abs=0.003)


@pytest.mark.parametrize("panel", replay.PANELS.values())
def test_the_made_up_cases_lose_exactly_the_margin(panel: Panel) -> None:
    old, new = panel.chances()
    assert (old - new) * panel.open / panel.cases == pytest.approx(0.05)
    assert (old + new) / 2 == pytest.approx(0.5)


def test_the_moments_of_a_launch_are_shared() -> None:
    panel, chance = Panel(200, 210), Random(3)
    # A correlation of 0.25 moves a chance near a half by about 25 points, up or down.
    rounds = replay.with_moments(panel, Moments(0, 0.25), chance)
    assert all(old.endswith("P" * 10) and new.endswith("P" * 10) for old, new in rounds)
    old, new = ([launch.count("P") / 210 for launch in side] for side in zip(*rounds, strict=True))
    assert max(old) - min(old) < 0.25
    assert not [share for share in new if 0.42 < share < 0.58]


def test_a_lasting_moment_stays_for_most_launches() -> None:
    def turns(stays: float) -> int:
        rounds = replay.with_moments(Panel(200, 200), Moments(0.25, 0, stays), Random(4))
        high = [old.count("P") > 100 for old, _ in rounds]
        return sum(a != b for a, b in pairwise(high))

    assert turns(1) == 0
    assert turns(0.9) < 10 < turns(0.5)


def test_waiting_only_delays_a_verdict_or_takes_it_away() -> None:
    rule = replay.build_rule("s", [f"case-{n}" for n in range(40)], 40, margin="1/20")
    waited, at_once = replay.with_history(rule, [PASS] * 40)
    assert (waited, at_once[0]) == (("PASS", 6), "PASS")
    assert at_once[1] < 6
    waited, at_once = replay.with_history(rule, [BLOCK] * 40)
    assert (waited, at_once) == (("BLOCK", 6), ("BLOCK", 1))
    # One bad launch of the old version, and then a loss of 15 points in every round.
    rounds = [("f" * 40, "P" * 40)] + [("P" * 40, "P" * 34 + "f" * 6)] * 39
    assert replay.with_history(rule, rounds) == (("INCONCLUSIVE", 40), ("PASS", 1))


def test_the_noise_is_two_standard_errors_of_the_mean() -> None:
    assert replay.noise([[0, 1] * 50]) == pytest.approx(0.1)
    assert replay.noise([[0, 1] * 50] * 4) == pytest.approx(0.05)
    assert replay.noise([[1] * 9, [0] * 9]) == 0  # the rows are fixed, only the draws are not


def test_all_rules_see_the_same_campaign() -> None:
    run = ROWS[NAME]
    cell = replay.recorded("short", run, Fraction(1, 20), 20, short=True)
    ends = replay.play(cell)
    assert set(ends) == set(replay.ALL_RULES)
    for long, short in zip(ends[STANDARD], ends[replay.STANDARD_SHORT], strict=True):
        assert short == (long if long[1] <= 20 else ("INCONCLUSIVE", 20))
    for waited, at_once in zip(ends[HISTORY], ends[AT_ONCE], strict=True):
        assert waited[1] >= at_once[1]


def table(lines: Sequence[str]) -> list[list[str]]:
    """The cells of all lines of the tables, without the rulers."""
    rows = [line for line in lines if line.startswith("|") and not line.startswith("|---")]
    return [[cell.strip() for cell in row.strip("|").split("|")] for row in rows]


def test_table_1() -> None:
    lines = replay.right_table(ONE, 5, play_all)
    assert lines == replay.right_table(ONE, 5, play_all)
    head, *rows = table(lines)
    assert head[2:] == list(replay.ALL_RULES)
    # The loss is 3.58 points, so only a margin 2 points below it is one point or more.
    assert [row[0] for row in rows if "BLOCK" in row[0]] == ["2 points below it, so BLOCK is right"]
    assert [row[1] for row in rows] == ["2"] + ["1"] * 9
    kept = [row for row in rows if "so BLOCK" not in row[0] and "above it" not in row[0]]
    assert table(replay.right_table(ONE, 5, play_all, short=True)) == [head, *kept]
    # The seeds are fixed, so this line stays the same as long as the rules do.
    (line,) = [row for row in rows if row[0] == "2 points above it, so PASS is right"]
    assert line[2:] == ["40.0% (32.2)", "60.0% (54.6)", "60.0% (30.2)"] + ["100.0% (46.2)"] * 2


def test_table_2() -> None:
    lines = replay.margin_table(ONE | {f"{NAME} undone": ROWS[f"{NAME} undone"]}, 10, play_all)
    assert "These are 1 rows with 10 campaigns each." in lines[-1]
    rows = table(lines)[1:]
    assert [row[0] for row in rows] == list(replay.RULES)
    for _, mean, highest, over, *block in rows:
        assert highest == f"{float(mean.rstrip('%')):.1f}% (40 cases)"
        assert over == str(int(mean != "0.00%"))
        assert len(block) == 3


def test_table_3() -> None:
    panels = {"80 cases, all open": replay.PANELS["80 cases, all open"]}
    moments = {"both versions, 0.1": replay.MOMENTS["both versions, 0.1"]}
    (row,) = table(replay.moments_table(panels, moments, 20, play_all))[1:]
    assert row[:2] == [*panels, *moments]
    standard, waited, at_once = (
        sum(float(share.rstrip("%")) for share in cell.split(" / ")) for cell in row[2:]
    )
    assert waited <= 10
    assert min(standard, at_once) >= 60


def test_table_4() -> None:
    rows = table(replay.failed_tables(ONE, 10, play_all))
    assert [row[:2] for row in rows[1:3]] == [
        ["of the old version", "PASS"],
        ["of the new version", "BLOCK"],
    ]
    for row in rows[1:3]:
        standard, waited, at_once = (float(cell.rstrip("%")) for cell in row[2:])
        assert (waited, at_once) == (0, 100)
        assert standard >= 50
    for three in (rows[4:7], rows[7:10]):
        assert [row[1] for row in three] == ["PASS", "BLOCK", "none"]
        for column in (2, 3, 4):
            assert sum(float(row[column].rstrip("%")) for row in three) == pytest.approx(100)


def test_table_5() -> None:
    worse = {what: replay.worse_cells(ONE, what, 20) for what in replay.WORSE}
    lines = replay.worse_table(worse | replay.part_cells(ONE, 20), 20, play_all)
    assert "Each row was played 20 times." in lines[-1]
    rows = table(lines)[1:]
    parts = [f"a fifth of one launch failed, {version} version" for version in ("old", "new")]
    assert [row[:3] for row in rows] == [
        [what, "1", rule] for what in (*replay.WORSE, *parts) for rule in replay.RULES
    ]
    for _, _, _, passed, highest, blocked, top in rows:
        # There is only one row, so it is the mean and the highest one.
        assert (highest, top) == tuple(f"{float(x.rstrip('%')):.1f}%" for x in (passed, blocked))
    wrong = {(row[0], row[2]): float(row[3].rstrip("%")) for row in rows}
    assert all(wrong[what, HISTORY] > 2.5 for what in replay.WORSE)


def test_the_rows_of_table_6_hold_only_the_answers_of_the_runs() -> None:
    fresh, runs = replay.unseen(), load("runs")
    assert len(fresh) == 60
    for name, run in fresh.items():
        lengths = {len(letters) for side in (run.old, run.new) for letters in side.values()}
        assert len(lengths) == 1 and min(lengths) >= 10
        if not name.endswith(" undone"):
            assert run.cases == runs[name].cases
            assert fresh[f"{name} undone"] == run.undone
    # The new version ran in a switch and in a run of its own: 20 launches and then 6.
    switched, after = (runs[name].new for name in ("cb0e7dce-haiku-to-luna", "cb0e7dce-luna"))
    both = {case: switched[case] + after[case] for case in after}
    assert fresh["cb0e7dce-haiku-to-luna"].new == both


def test_each_run_is_played_once_in_its_real_order() -> None:
    lines = replay.once_table()
    rows = table(lines)[1:]
    whole = [
        name
        for name, row in verdicts().items()
        if row["rounds"] == "20" and row["verdict"] in ("PASS", "BLOCK", "INCONCLUSIVE")
    ]
    assert len(rows) == len(whole) == 14
    assert sorted(row[4] for row in rows) == sorted(verdicts()[name]["verdict"] for name in whole)
    losses = [float(row[3].split()[0]) for row in rows]
    assert losses == sorted(losses, reverse=True)
    # The whole 95% interval of the loss lies on the side of each verdict.
    for *_, seen, standard, history in rows:
        low, high = (float(x) for x in seen.partition("(")[2].rstrip(")").split(" to "))
        for said in (standard, history):
            assert not said.startswith("PASS") or high < 5
            assert not said.startswith("BLOCK") or low > 5
    # ARCI stopped a run when the standard rule had its verdict, and the page must say so.
    ended = [row for row in verdicts().values() if row["verdict"] in ("PASS", "BLOCK")]
    done = [row for row in ended if row["max_rounds"] == "20"]
    assert f"{len(ended) - len(done)} short runs with one more model are not counted" in lines[-1]
    soon = sum(int(row["rounds"]) < 6 for row in done)
    assert "The other 37 runs ended where the standard rule was done. " in lines[-1]
    assert f"{soon} of them ended before round 6" in lines[-1]
    assert f"the standard rule had {len(done)} verdicts, and {len(done)} of them were" in lines[-1]
    assert "The case-history rule had 20 by the same rounds, and 20 of them were" in lines[-1]


def test_known_and_estimated_rows() -> None:
    known, estimated = replay.known_and_estimated(ONE)
    assert known.keys() == estimated.keys() == ONE.keys()
    for name, run in ONE.items():
        for made, side in ((known[name].old, run.old), (known[name].new, run.new)):
            assert made.keys() == side.keys()
            for case, letters in side.items():
                right = letters.count("P") / len(letters)
                assert made[case].count("P") / len(made[case]) == pytest.approx(right, abs=0.2)
                # A case that always had the same result still has it.
                assert len(set(letters)) > 1 or set(made[case]) == set(letters)
        assert estimated[name].cases == run.cases
        assert replay.known_and_estimated(ONE, 5)[1][name] == estimated[name]
        assert abs(exact_loss(estimated[name]) - exact_loss(run)) < Fraction(1, 5)
        # The estimate must not see more than the first launches.
        short = Run(*({c: x[:5] for c, x in side.items()} for side in (run.old, run.new)))
        few = replay.known_and_estimated({name: short})
        assert few[1][name] == estimated[name]
        assert few[0][name] != known[name]
        longer = Run(*({c: x[:6] for c, x in side.items()} for side in (run.old, run.new)))
        assert replay.known_and_estimated({name: longer}, 6)[1][name] != estimated[name]


def made(cells: Sequence[Cell]) -> list[Ends]:
    return [{rule: [("PASS", 6), ("BLOCK", 7)] for rule in replay.ALL_RULES} for _ in cells]


def test_table_7_shows_each_kind_in_its_place(monkeypatch: pytest.MonkeyPatch) -> None:
    hard = list(replay.at_the_margin(ROWS))
    versions, models, known, estimated = (
        {name: ROWS[name] for name in hard[:size]} for size in (2, 4, 6, 8)
    )

    def both(_: Mapping[str, Run]) -> tuple[dict[str, Run], dict[str, Run]]:
        return known, estimated

    monkeypatch.setattr(replay, "known_and_estimated", both)
    title, lines = replay.tables(ONE, ONE, (versions, models), 15, made)[-1]
    assert title.startswith("Table 7: launches made up from")
    kinds = ["5 points, nothing changed", "a fifth of one launch failed, old version"]
    rows = [line.split(" | ") for line in lines if any(kind in line for kind in kinds)]
    assert [int(row[1]) for row in rows] == [2, 4, *[2] * 3, *[4] * 3, 6, 8]
    played = [line.split(" times.")[0] for line in lines if " was played " in line]
    assert [int(line.split()[-1]) for line in played] == [3, 1, 15, 3, 5, 5]


def test_the_page_is_what_the_program_prints(monkeypatch: pytest.MonkeyPatch) -> None:
    """A full run takes long, so this compares everything apart from the numbers."""
    monkeypatch.setattr(replay, "other_project", lambda: (ONE, ONE))

    def words(text: str) -> list[str]:
        return re.sub(r"\d[\d,.]*\d|\d", "#", text).split()

    page = Path(replay.__file__).with_name("TABLES.md").read_text(encoding="utf-8")
    assert words(replay.page(150, made)) == words(page)


def test_the_page_names_its_command() -> None:
    folder = Path(replay.__file__).parent
    page = (folder / "TABLES.md").read_text(encoding="utf-8")
    command = page.split("`")[1]
    assert command.startswith("python -m bench.case_history.replay --runs ")
    assert command in (folder / "README.md").read_text(encoding="utf-8")
    for number in range(1, 8):
        assert f"\n## Table {number}: " in page
