"""Record 0044: planned runs, missing grades and the word that follows from them."""

from __future__ import annotations

import random
from itertools import combinations_with_replacement, product
from typing import Any

import pytest

from arci.compare.answer import Reading, decide
from arci.compare.grades import CompareError, Side, align
from tests.unit.compare.helpers import named, side

MARKS = ("P", "F", "E")


def main_answer(old: str, new: str, **options: object) -> Reading:
    table = align(side(named(old)), side(named(new)), plan=None, runs=None, **options)  # type: ignore[arg-type]
    return decide(table).main


def test_every_table_of_up_to_eight_tests_equals_brute_force() -> None:
    """The word must hold for every way of filling the gaps, and for no other reason."""
    words: dict[tuple[int, ...], str] = {}

    def word_of(changes: tuple[int, ...]) -> str:
        if changes not in words:
            marks = {1: ("F", "P"), 0: ("P", "P"), -1: ("P", "F")}
            old, new = ("".join(marks[change][which] for change in changes) for which in (0, 1))
            words[changes] = main_answer(old, new).word
        return words[changes]

    worst = {("E", "P"): (0, 1), ("E", "F"): (-1, 0), ("P", "E"): (-1, 0), ("F", "E"): (0, 1)}
    fixed = {("P", "P"): 0, ("F", "F"): 0, ("F", "P"): 1, ("P", "F"): -1}
    tables = settled = 0
    for count in range(1, 9):
        for table in combinations_with_replacement(tuple(product(MARKS, MARKS)), count):
            tables += 1
            fillings: set[tuple[int, ...]] = {()}
            for pair in table:
                if pair in fixed:
                    options: tuple[int, ...] = (fixed[pair],)
                else:
                    low, high = worst.get(pair, (-1, 1))
                    options = tuple(range(low, high + 1))
                fillings = {tuple(sorted((*done, value))) for done in fillings for value in options}
            found = {word_of(filling) for filling in fillings}
            expected = found.pop() if len(found) == 1 else "cannot tell"
            old, new = ("".join(pair[which] for pair in table) for which in (0, 1))
            got = main_answer(old, new)
            assert got.word == expected, table
            settled += got.word != "cannot tell"
            if got.reason == "missing grades":
                assert {"better", "worse"} & ({expected} | {word_of(f) for f in fillings})
    assert tables == 24_309
    assert settled == 42


def test_swapping_the_sides_mirrors_the_answer_and_order_does_not_matter() -> None:
    generator = random.Random(4)
    mirror = {"better": "worse", "worse": "better", "cannot tell": "cannot tell"}
    for _ in range(200):
        count = generator.randint(1, 30)
        old, new = ("".join(generator.choice("PPFFEN") for _ in range(count)) for _ in range(2))
        one, two = main_answer(old, new), main_answer(new, old)
        assert one.range is not None and two.range is not None
        assert two.word == mirror[one.word] and two.reason == one.reason
        assert two.range == pytest.approx((-one.range[1], -one.range[0]), abs=1e-12)
        order = list(range(count))
        generator.shuffle(order)
        first, second = side(named(old)), side(named(new))
        moved = align(
            type(first)(
                *(first.tool, first.digest, first.grade, first.unit),
                tuple(first.runs[i] for i in order),
            ),
            second,
            plan=None,
            runs=None,
        )
        assert decide(moved).main == one


def test_hiding_a_grade_never_narrows_the_range() -> None:
    generator = random.Random(5)
    for _ in range(300):
        count = generator.randint(1, 25)
        old, new = ("".join(generator.choice("PF") for _ in range(count)) for _ in range(2))
        full = main_answer(old, new)
        hidden = "".join("E" if generator.random() < 0.3 else mark for mark in new)
        cut = main_answer(old, hidden)
        assert full.range is not None and cut.range is not None
        assert cut.range[0] <= full.range[0] + 1e-12 and cut.range[1] >= full.range[1] - 1e-12


@pytest.mark.parametrize(
    ("old", "new", "word", "reason"),
    [
        ("FFFFFF", "PPPPPP", "better", None),
        ("PPPPPP", "FFFFFF", "worse", None),
        ("FFFFF", "PPPPP", "cannot tell", "too few tests"),
        ("PFPFPF", "PFPFPF", "cannot tell", "no test changed"),
        ("FFFFFFF", "PPPPPPE", "better", None),
        ("FFFFFF", "PPPPPE", "cannot tell", "missing grades"),
        ("PPPFFFFFFF", "PPPPFFFFFF", "cannot tell", "luck"),
        ("E" * 6, "E" * 6, "cannot tell", "missing grades"),
        # Filling the one gap cannot settle it, so the gap is not the reason.
        ("PPPFFFFFFF", "PPPPFFFFFE", "cannot tell", "luck"),
    ],
)
def test_words_and_reasons(old: str, new: str, word: str, reason: str | None) -> None:
    got = main_answer(old, new)
    assert (got.word, got.reason) == (word, reason)


# --- how many runs were planned


def test_reruns_of_failures_name_no_winner_without_a_planned_number() -> None:
    """Both versions pass 1 of 20 at first. NEW reruns its 19 failures, and all pass."""
    old = side({name: "P" if index == 0 else "F" for index, name in enumerate(named("F" * 20))})
    new = side({name: "P" if index == 0 else "FP" for index, name in enumerate(named("F" * 20))})
    table = align(old, new, plan=None, runs=None)
    assert table.runs is None
    assert decide(table).main.reason == "planned runs unknown"
    stated = align(old, new, plan=None, runs=(1, 1))
    assert stated.extra == (0, 19)
    assert decide(stated).main.reason == "no test changed"


def test_different_counts_in_two_regular_files_name_no_winner() -> None:
    """Every test failed at first and all were rerun: NEW looks regular with two runs each."""
    old, new = side(named("F" * 60)), side(dict.fromkeys(named("F" * 60), "FP"))
    assert align(old, new, plan=None, runs=None).runs is None
    assert decide(align(old, new, plan=None, runs=(1, 1))).main.word == "cannot tell"


def test_a_gap_in_the_run_numbers_is_a_missing_run() -> None:
    """Two planned rounds. NEW lacks round 2 and has an extra round 3."""
    tests = [f"t{index}" for index in range(10)]
    old, new = side(dict.fromkeys(tests, "FF")), side(dict.fromkeys(tests, "F.P"))
    assert align(old, new, plan=None, runs=None).runs is None
    table = align(old, new, plan=None, runs=(2, 2))
    assert table.extra == (0, 10)
    assert all(pair.new.missing == {"absent": 1} for pair in table.tests)
    assert decide(table).main.word == "cannot tell"


def test_one_run_each_under_different_numbers_is_not_one_planned_run() -> None:
    tests = {f"t{index}": "P" for index in range(19)} | {"t19": ".P"}
    assert align(side(tests), side(tests), plan=None, runs=None).runs is None


def test_the_tools_own_number_wins_and_cannot_be_overruled() -> None:
    """Two planned rounds, a gain in the first and a loss in the second: no change."""
    tests = [f"t{index}" for index in range(6)]
    old = side(dict.fromkeys(tests, "FP"), planned=2)
    new = side(dict.fromkeys(tests, "PF"), planned=2)
    assert decide(align(old, new, plan=None, runs=None)).main.reason == "no test changed"
    with pytest.raises(CompareError, match="OLD itself says that 2 runs per test were planned"):
        align(old, new, plan=None, runs=(1, 1))


def test_a_number_from_one_side_must_match_the_other_file() -> None:
    old = side(dict.fromkeys(["a", "b"], "PP"), planned=2)
    assert align(old, side({"a": "PF", "b": "PP"}), plan=None, runs=None).runs == (2, 2)
    assert align(old, side({"a": "P", "b": "P"}), plan=None, runs=None).runs is None
    assert align(old, side({"a": "P", "b": "P"}), plan=None, runs=(2, 1)).runs == (2, 1)


# --- which tests were planned


def test_both_lists_count_together() -> None:
    """OLD lists 40 tests, NEW lists 20 and gains on all of them."""
    names = list(named("F" * 40))
    old = side(
        {name: "F" if index < 20 else "P" for index, name in enumerate(names)},
        listed=frozenset(names),
        lists_all=True,
    )
    new = side(dict.fromkeys(names[:20], "P"), listed=frozenset(names[:20]), lists_all=True)
    table = align(old, new, plan=None, runs=None)
    assert (len(table.tests), table.source) == (40, "files")
    assert decide(table).main.reason == "missing grades"


def test_a_test_missing_from_both_files_shows_only_with_a_list() -> None:
    old, new = side(named("FFFFFF")), side(named("PPPPPP"))
    names = [*named("FFFFFF"), "gone-1", "gone-2", "gone-3"]
    assert decide(align(old, new, plan=None, runs=None)).main.word == "better"
    table = align(old, new, plan=names, runs=None)
    assert table.source == "plan" and len(table.tests) == 9
    assert decide(table).main.reason == "missing grades"


def test_tests_outside_the_plan_are_left_out_and_counted() -> None:
    table = align(
        side(named("PPFFPP")), side(named("PPPPFF")), plan=["t000", "t001", "t002"], runs=None
    )
    assert table.left_out is not None
    assert (table.left_out.tests, table.left_out.old, table.left_out.new) == (
        3,
        pytest.approx(2 / 3),
        pytest.approx(1 / 3),
    )


def test_a_changed_check_takes_both_grades_away() -> None:
    old = side(named("FFFFFFFF"), checks={"t000": "A", "t001": "A"})
    new = side(named("PPPPPPPP"), checks={"t000": "B", "t001": "A"})
    table = align(old, new, plan=None, runs=None)
    pair = table.tests[0]
    assert pair.old.missing == pair.new.missing == {"different check": 1}
    assert not table.tests[1].old.missing
    # It stays unknown in the second reading too.
    assert decide(table).second is None


def test_a_rerun_that_is_left_out_cannot_hide_a_changed_check() -> None:
    """Both files hold both checks, but the runs that count were graded by different ones."""
    names = [f"t{index}" for index in range(6)]
    old = side({**dict.fromkeys(names, "F"), "t5": "FP"}, checks={"t5": "AB"})
    new = side({**dict.fromkeys(names, "P"), "t5": "PF"}, checks={"t5": "BA"})
    table = align(old, new, plan=None, runs=(1, 1))
    assert table.tests[5].new.missing == {"different check": 1}
    assert decide(table).main.word == "cannot tell"


def test_two_checks_on_one_side_are_a_changed_check() -> None:
    old = side({"a": "PP", "b": "PP"}, checks={"a": "AB", "b": "AA"})
    new = side({"a": "PP", "b": "PP"}, checks={"a": "AA", "b": "AA"})
    table = align(old, new, plan=None, runs=None)
    assert [dict(pair.old.missing) for pair in table.tests] == [{"different check": 2}, {}]


def test_two_checks_on_one_side_count_when_the_other_side_names_none() -> None:
    names = [f"t{index}" for index in range(6)]
    old = side(dict.fromkeys(names, "FF"), checks={"t5": "AB"})
    table = align(old, side(dict.fromkeys(names, "PP")), plan=None, runs=None)
    assert table.tests[5].new.missing == {"different check": 2}
    assert decide(table).main.word == "cannot tell"


def test_a_changed_check_keeps_the_cause_of_other_missing_runs() -> None:
    old = side({"a": ".FE", "b": "FFF"}, checks={"a": "AAA", "b": "QQQ"})
    new = side({"a": ".PP", "b": "PPP"}, checks={"a": "BBB", "b": "QQQ"})
    table = align(old, new, plan=None, runs=(3, 3))
    assert dict(table.tests[0].old.missing) == {"crashed": 1, "absent": 1, "different check": 1}
    assert dict(table.tests[0].new.missing) == {"absent": 1, "different check": 2}
    assert decide(table).second is not None


def test_one_side_keeps_its_own_plan_when_the_other_leaves_it_open() -> None:
    old = side({"a": "F", "b": "FFP"}, planned=2)
    table = align(old, side({"a": "P", "b": "P"}), plan=None, runs=None)
    assert table.runs is None and table.extra == (1, 0)
    assert dict(table.tests[0].old.missing) == {"absent": 1}
    assert len(table.tests[1].old.grades) == 2


def test_the_plan_of_one_file_does_not_settle_the_other() -> None:
    names = [f"t{index}" for index in range(10)]
    old, new = side(dict.fromkeys(names, "F"), planned=2), side(dict.fromkeys(names, "PP"))
    table = align(old, new, plan=None, runs=None)
    assert table.runs is None and decide(table).main.reason == "planned runs unknown"
    assert dict(table.tests[0].old.missing) == {"absent": 1}
    old = side(dict.fromkeys(names, "FF"), planned=2)
    assert align(old, new, plan=None, runs=None).runs == (2, 2)


def test_a_changed_check_is_named_next_to_a_crash() -> None:
    old = side(named("FFFFFE"), checks=dict.fromkeys(named("FFFFFE"), "A"))
    new = side(named("PPPPPP"), checks={**dict.fromkeys(named("PPPPPP"), "A"), "t005": "B"})
    answer = decide(align(old, new, plan=None, runs=None))
    assert "1 test differs between OLD and NEW in the task or its check" in answer.sentence
    assert any("the same task and the same check" in step for step in answer.next)


def test_the_advice_fits_the_case() -> None:
    names = [f"t{index}" for index in range(10)]

    def advice(old: Side, new: Side, **options: Any) -> str:
        return " ".join(decide(align(old, new, **{"plan": None, "runs": None, **options})).next)

    once, thrice = dict.fromkeys(names, "F"), dict.fromkeys(names, "FPF")
    # The suggested number is the one of the side whose tests all have the same runs.
    reruns = {name: "FP" if index % 2 else "P" for index, name in enumerate(names)}
    gaps = {name: "FP" if index % 2 else "FPF" for index, name in enumerate(names)}
    assert "for example --runs 1 if" in advice(side(once), side(reruns))
    assert "for example --runs 3 if" in advice(side(thrice), side(gaps))
    assert "for example --runs 3,1 if" in advice(side(thrice), side(once))
    assert "for example" not in advice(side(reruns), side(gaps))
    assert "for example" not in advice(side(dict.fromkeys(names, ".F")), side(once))
    # A planned test, a planned run and an unknown name are three different things.
    lost = side(dict(list(once.items())[:7]))
    assert advice(side(once), lost).startswith("Check that the test names match.")
    assert advice(side(once), lost, plan=names).startswith("Decide what a planned test without")
    fewer = advice(side(thrice), side(gaps), runs=(3, 3))
    assert fewer.startswith("Some tests have fewer runs than planned.") and "names" not in fewer
    same = decide(align(side(once), side(once), plan=None, runs=None)).next
    assert "does not prove that they are equal" in same[0]


def test_a_lead_that_luck_can_explain_is_said_in_words() -> None:
    old, new = side(named("F" * 10 + "P" * 20)), side(named("P" * 26 + "EEEE"))
    answer = decide(align(old, new, plan=None, runs=None))
    assert answer.main.reason == "missing grades"
    assert "points ahead, and luck can still explain the smaller gap. With luck" in answer.sentence


def test_every_range_that_is_spoken_of_is_shown() -> None:
    settled = decide(
        align(side(named("P" * 20 + "F" * 5)), side(named("F" * 24 + "E")), plan=None, runs=None)
    )
    assert settled.second is not None and settled.second_sentence is None
    assert settled.limits[0].startswith("The range assumes")
    # Without a planned number nobody knows how many runs are absent.
    names = [f"t{index}" for index in range(8)]
    uneven = {name: "FE" if index else "F" for index, name in enumerate(names)}
    unknown = decide(align(side(dict.fromkeys(names, "F")), side(uneven), plan=None, runs=None))
    assert [line.name for line in unknown.lines] == ["alone", "shared"]


def test_a_plan_sees_tests_that_a_file_only_names() -> None:
    names = list(named("FFFFFF"))
    old = side(named("FFFFFF"), listed=frozenset(names), lists_all=True, planned=1)
    new = side(named("PPPPPP"), listed=frozenset([*names, "gone"]), planned=1)
    table = align(old, new, plan=["gone"], runs=None)
    assert len(table.tests) == 1 and table.left_out is not None and table.left_out.tests == 6
    table = align(old, new, plan=names, runs=None)
    assert table.left_out is not None and table.left_out.tests == 1


def test_a_gap_shows_even_when_the_planned_number_is_unknown() -> None:
    table = align(side({"a": ".P"}), side({"a": ".P"}), plan=None, runs=None)
    assert table.runs is None
    assert table.tests[0].old.missing == table.tests[0].new.missing == {"absent": 1}


def test_a_named_test_counts_even_when_the_list_is_not_complete() -> None:
    """NEW names a test without a result and does not say that its list is whole."""
    names = list(named("FFFFFF"))
    old = side(named("FFFFFF"), listed=frozenset(names), lists_all=True)
    new = side(named("PPPPPP"), listed=frozenset([*names, "gone"]))
    table = align(old, new, plan=None, runs=None)
    assert len(table.tests) == 7 and decide(table).main.word == "cannot tell"


def test_refusals() -> None:
    with pytest.raises(CompareError, match="no test name is in both files"):
        align(side({"a": "P"}), side({"b": "P"}), plan=None, runs=None)
    with pytest.raises(CompareError, match="no planned test is in the files"):
        align(side({"a": "P"}), side({"a": "P"}), plan=["b"], runs=None)
    with pytest.raises(CompareError, match="differs in the task or its check"):
        align(
            side({"a": "P"}, checks={"a": "A"}),
            side({"a": "P"}, checks={"a": "B"}),
            plan=None,
            runs=None,
        )


# --- the second reading


def test_crashes_as_fails_find_the_loss_that_the_main_answer_leaves_open() -> None:
    old = side(named("P" * 20 + "F" * 10))
    new = side(named("P" * 5 + "E" * 15 + "F" * 10))
    result = decide(align(old, new, plan=None, runs=None))
    assert (result.main.word, result.main.reason) == ("cannot tell", "missing grades")
    assert result.second is not None and result.second.word == "worse"
    assert result.second_sentence is not None
    assert result.second_sentence.startswith("If the crashes count as fails: worse. Range -")


def test_a_failed_judge_stays_open_in_the_second_reading() -> None:
    old, new = side(named("P" * 12)), side(named("E" + "N" * 11))
    result = decide(align(old, new, plan=None, runs=None))
    assert result.second is not None
    assert result.second.change == (-1, pytest.approx(-1 / 12))
