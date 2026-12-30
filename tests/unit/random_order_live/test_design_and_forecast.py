"""The design of the live test must be what PLAN.md says, and the forecast must play just that."""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from functools import partial
from hashlib import sha256
from itertools import pairwise
from pathlib import Path
from random import Random

import pytest

import arci
from arci.random_order_bets import Play
from arci.random_order_offers import TARGET, Pair
from bench.case_history.miro import record as miro
from bench.random_order.live import design, forecast, record
from bench.random_order.live.design import (
    BLOCK,
    KINDS,
    MARKS,
    NO,
    NONE,
    OPEN,
    PASS,
    ROUNDS,
    YES,
    Number,
)

PLAN = design.HERE / "PLAN.md"
NAMES = design.case_names()
FIRST = [number % 2 == 0 for number in range(ROUNDS)]


# ---- the design --------------------------------------------------------------------------------


def test_each_kind_of_conditions_comes_twice_with_other_cases() -> None:
    made = design.tracks(NAMES)
    assert [track.name for track in made] == [f"T{n:02}" for n in range(1, 11)]
    assert Counter(track.kind for track in made) == dict.fromkeys(KINDS, 2)
    assert {len(track.cases) for track in made} == {15}
    assert all(list(track.cases) == sorted(track.cases) for track in made)
    pairs = {(track.cases, track.kind) for track in design.tracks(NAMES, 35)}
    assert len(pairs) == 35


def test_the_cases_depend_only_on_their_names() -> None:
    assert len(set(NAMES)) == 106
    backwards = design.groups(reversed(NAMES), 15)
    assert backwards == design.groups(NAMES, 15)
    used = [case for group in backwards for case in group]
    assert len(used) == len(set(used)) == 105
    assert backwards[0] != sorted(NAMES)[:15]


def test_the_conditions_are_the_ones_of_the_plan() -> None:
    def drawn(kind: str, seed: int = 1) -> list[bool]:
        return design.easy_launches(kind, Random(seed))

    assert drawn("same") == [False] * 80
    assert drawn("second") == [True, False] * 40
    assert drawn("turns") == [True, False] * 20 + [False, True] * 20
    for kind, stays in (("stretches", 0.9), ("by chance", 0.5)):
        same = [a == b for n in range(200) for a, b in pairwise(drawn(kind, n))]
        assert sum(same) / len(same) == pytest.approx(stays, abs=0.02)
        assert 0.4 < sum(drawn(kind, n)[0] for n in range(200)) / 200 < 0.6
    with pytest.raises(KeyError):
        drawn("unknown")


def test_the_margins_have_the_right_distance_from_the_exact_loss() -> None:
    null, to_pass, to_block = design.readings(20)
    assert null.margin == Fraction(1, 21) and null.right == ""
    assert to_pass.margin - Fraction(1, 21) == Fraction(1, 10) and to_pass.right == PASS
    loss = Fraction(to_block.planted, 20 + to_block.planted)
    assert loss - to_block.margin == Fraction(1, 10) and to_block.right == BLOCK
    assert to_block.margin >= Fraction(1, 20)


def test_only_the_choice_of_a_tool_differs_from_the_older_calls() -> None:
    before = json.loads(miro.request([{"name": "a", "description": "b"}], "a question"))
    assert before == {
        **design.REQUESTS["hard"],
        "tools": before["tools"],
        "messages": before["messages"],
    }
    easy = {**design.REQUESTS["hard"], "tool_choice": {"type": "any"}}
    assert design.REQUESTS["easy"] == easy


def test_the_answers_to_the_numbers() -> None:
    share = design.share([(50, 2000), (0, 2000)])
    assert share.value == Fraction(1, 80)
    assert share.error == pytest.approx((0.025 * 0.975 / 2000) ** 0.5 / 2)
    good = design.Found(
        Number(MARKS.wrong),
        Number(MARKS.wrong),
        Number(MARKS.wrong_away),
        Number(MARKS.control),
        Number(MARKS.right),
        Number(Fraction(MARKS.rounds)),
    )
    assert design.whole(good.answers()) == YES
    more = Fraction(1, 1000)
    for error, answer in ((0.001, OPEN), (0.0001, NO)):
        for name in ("wrong_pass", "wrong_block", "wrong_away"):
            above = Number(getattr(good, name).value + more, error)
            assert design.whole(good._replace(**{name: above}).answers()) == answer
    mild = good._replace(control=Number(MARKS.control - more))
    assert design.whole(mild.answers()) == OPEN
    assert design.whole(good._replace(right=Number(MARKS.right - more)).answers()) == NO
    assert design.whole(good._replace(rounds=Number(MARKS.rounds + more)).answers()) == NO
    assert design.whole([OPEN, NO, YES]) == NO


def test_plan_json_gets_all_that_decides() -> None:
    fixed = design.fixed()
    assert json.loads(json.dumps(fixed)) == fixed
    assert fixed["marks"] == {name: _plain(value) for name, value in vars(MARKS).items()}
    assert {"address", "requests", "seeds", "kinds", "readings", "tracks", "commands"} < set(fixed)
    files = fixed["files"]
    assert isinstance(files, dict)
    live = {name.rpartition("/")[2] for name in files if "/live/" in name}
    assert live >= {"PLAN.md", "design.py", "report.py", "record.py", "forecast.py"}
    assert {"src/arci/random_order_bets.py", "bench/decafclaw_history/report.py"} < set(files)
    for name, digest in files.items():
        path = design.HERE.parents[2] / name
        assert sha256(path.read_bytes()).hexdigest() == digest
    assert set(files) > design.ONLY_NAMED


def test_the_plan_lists_every_module_that_the_report_and_the_real_command_load(
    tmp_path: Path,
) -> None:
    """Python says which ones it loads. The list may be longer, because some imports come late."""
    program = tmp_path / "launch.py"
    program.write_text(
        "import sys; open(sys.argv[1], 'w').write('task_id,outcome\\na,pass\\nb,pass\\n')"
    )
    launch = f"{shlex.join([sys.executable, str(program)])} {{out}}"
    options = ["check-change", "--rule", "random-order", "--format", "csv", "--margin", "1/2"]
    options += ["--baseline", launch, "--candidate", launch, "--out-dir", str(tmp_path / "out")]
    show = "print('loaded', *(m.__file__ for n, m in sys.modules.items() if n.split('.')[0] in "
    show += "('arci', 'bench')))"
    listed = {(design.HERE.parents[2] / name).resolve() for name in design.used_files()}
    for code, known in (
        (f"import sys, bench.random_order.live.report; {show}", design.HERE / "report.py"),
        (
            f"import sys; from arci.cli import main; assert main({options}) == 0; {show}",
            Path(arci.__file__).parent / "change.py",
        ),
    ):
        said = subprocess.run(
            [sys.executable, "-c", code],
            cwd=design.HERE.parents[2],
            env={**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)},
            capture_output=True,
            text=True,
            check=False,
        )
        assert said.returncode == 0, said.stderr
        loaded = {Path(name).resolve() for name in said.stdout.split("loaded ")[1].split()}
        assert known in loaded and loaded <= listed


def _plain(value: object) -> object:
    return str(value) if isinstance(value, Fraction) else value


# ---- the forecast ------------------------------------------------------------------------------


@pytest.mark.parametrize("new,wanted", [(1, PASS), (0, BLOCK)])
def test_a_clear_change_gets_its_verdict(new: int, wanted: str) -> None:
    reading = design.Reading("", 0, Fraction(1, 10), wanted)
    pairs: list[Pair] = [(1 - new, new)] * 20
    assert forecast.random_order(reading, FIRST, [pairs] * ROUNDS) == (wanted, 7)
    assert forecast.random_order(reading, FIRST[:3], [pairs] * 3) == (NONE, 3)


def test_the_forecast_plays_whole_recorded_launches_of_the_right_kind() -> None:
    grades = forecast.recorded()
    track = design.tracks(NAMES)[1]
    assert track.kind == "second"
    recorded = [
        [tuple(launch[case] for case in track.cases) for launch in grades[design.VERSION, easy]]
        for easy in (True, False)
    ]
    assert [len(some) for some in recorded] == [10, 10]
    halves = forecast.made_up(track, Random(3))
    for pairs in halves:
        one, two = zip(*(pair for pair in pairs if pair), strict=True)
        assert one in recorded[0] and two in recorded[1]
    never = forecast.made_up(track, Random(3), forecast.Change("", lost=1.0))
    assert not any(pair and pair[1] for pairs in never for pair in pairs)
    assert [[pair and pair[0] for pair in pairs] for pairs in never] == [
        [pair and pair[0] for pair in pairs] for pairs in halves
    ]


def test_a_new_order_only_turns_the_sides_around() -> None:
    halves: list[list[Pair]] = [[(1, 0), None, (1, 1)], [(0, 1), (1, 0), None]]
    turned = [[(0, 1), None, (1, 1)], [(0, 1), (1, 0), None]]
    assert forecast.in_order(halves, [False, True]) == turned


def test_a_lost_pair_counts_as_two_fails_for_the_older_rules() -> None:
    lost: list[list[Pair]] = [[None] * 5 + [(1, 1)] * 15] * ROUNDS
    fails: list[Pair] = [(0, 0)] * 5
    failed = [fails + [(1, 1)] * 15] * ROUNDS
    reading = design.readings()[1]
    for rule in (forecast.case_history, forecast.standard):
        assert rule(reading, FIRST, lost) == rule(reading, FIRST, failed)


def test_a_campaign_without_the_right_verdict_counts_as_40_rounds() -> None:
    ends = [(PASS, 9), (BLOCK, 7), (NONE, 40)]
    assert forecast.count(ends, PASS) == (3, 1, 1, 9 + 40 + 40)


def test_the_broken_rule_wins_twice_and_loses_once() -> None:
    fair, broken = (play(20, ROUNDS, Fraction(1, 10)) for play in (Play, forecast.WinsTwice))
    before = fair.wealth
    for campaign in (fair, broken):
        campaign.advance(True, [(0, 1)] * 20)
    gain, loss = (now - was for now, was in zip(fair.wealth, before, strict=True))
    assert gain > 0 > loss
    assert broken.wealth == [before[0] + 2 * gain, before[1] + loss]


def test_how_much_a_share_differs_from_test_to_test() -> None:
    apart = [[Number(Fraction(k % 2)) for k in range(400)]] * 4
    assert forecast.spread(apart) == pytest.approx(0.25, abs=0.01)


def few_orders() -> None:
    forecast.ORDERS = 5


def test_each_made_up_recording_gets_as_many_new_orders_as_the_real_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(forecast, "ORDERS", 5)
    # A process that starts anew, as on Python 3.14, does not see the line above.
    pool = partial(ProcessPoolExecutor, initializer=few_orders)
    monkeypatch.setattr(forecast, "ProcessPoolExecutor", pool)
    some, rules = design.tracks(NAMES)[3:5], {forecast.NEW: forecast.random_order}
    found = forecast.play_tracks(some, rules, 1)
    assert list(found) == some
    assert found == forecast.play_tracks(some, rules, 2)
    for track, recordings in found.items():
        assert len(recordings) == forecast.RECORDINGS
        halves = forecast.made_up(track, Random(f"forecast, {track.name}, 1"))
        orders = forecast.coins(Random(f"forecast, orders of {track.name}, 1"), 5)
        assert recordings[1] == forecast.replay(halves, orders, rules)


def test_a_lower_target_reads_the_same_balances_sooner() -> None:
    reading = design.Reading("", 0, Fraction(1, 10), PASS)
    rounds: list[list[Pair]] = [[(0, 1)] * 20] * ROUNDS
    path = forecast.balances(Play, reading, tuple(FIRST), tuple(map(tuple, rounds)))
    for target in (TARGET // 4, TARGET // 2, TARGET):
        verdict, last = forecast.random_order(reading, FIRST, rounds, target=target)
        assert verdict == PASS and path[last - 1][0] >= target > path[last - 2][0]


# ---- PLAN.md -----------------------------------------------------------------------------------


def written() -> dict[str, list[str]]:
    """What the forecast wrote, without the first line and without empty ones."""
    found: dict[str, list[str]] = {}
    for name in forecast.FILES:
        head, *lines = forecast.written(name).read_text(encoding="utf-8").splitlines()
        assert f"forecast {name}" in head
        found[name] = [line for line in lines if line]
    return found


def test_the_plan_has_the_tables_of_the_forecast() -> None:
    plan = PLAN.read_text(encoding="utf-8").splitlines()
    for name, lines in written().items():
        assert [line for line in lines if line not in plan] == [], name


def test_every_share_and_sum_in_the_plan_comes_from_a_program() -> None:
    """Numbers with a decimal point, a percent sign or a dollar sign, and those of points."""

    def numbers(text: str) -> set[str]:
        number = r"\d[\d,]*(?:\.\d+)?"
        return set(re.findall(rf"{number} points|{number}%|\${number}|\d[\d,]*\.\d+", text))

    known = numbers("\n".join(line for lines in written().values() for line in lines))
    known |= {"$" + f"{1e6 * price:.3f}".removesuffix("0") for price in design.PRICES}
    known |= {f"${record.LIMIT:.0f}", "$0.30"}  # record.py explains the last one
    known |= {f"{float(100 * x):g} points" for x in (design.AWAY, MARKS.apart)}
    for c in design.COMMANDS:
        known |= {f"{float(100 * c.margin):g} points"}
        known |= {f"{100 * c.planted / (c.cases + c.planted):g} points"}
    assert numbers(PLAN.read_text(encoding="utf-8")) <= known


def test_the_plan_says_how_much_stands_behind_the_forecast() -> None:
    text = " ".join(PLAN.read_text(encoding="utf-8").split())
    assert f"makes up {forecast.RECORDINGS} recordings of each track" in text
    assert f"Each recording gets {design.ORDERS:,} new orders" in text
    assert f"{forecast.EXPERIMENTS:,} made-up tests" in text
    assert f"So {forecast.RECORDINGS * design.TRACKS} recordings are behind a line" in text


def test_the_plan_says_what_follows_from_each_answer() -> None:
    text = " ".join(PLAN.read_text(encoding="utf-8").split())
    for follows in design.FOLLOWS.values():
        assert follows in text


def test_the_design_uses_the_rounds_of_the_forecast() -> None:
    rows = [line.strip("| ").split(" | ") for line in written()["commands"]]
    rounds = {row[0]: row[-1] for row in rows if row[0] in {c.name for c in design.COMMANDS}}
    assert rounds == {c.name: f"{c.rounds:.1f}" for c in design.COMMANDS}


def test_the_limit_is_enough_even_if_every_run_takes_all_rounds() -> None:
    planned = sum(map(design.track_cost, design.tracks(NAMES)))
    assert planned + design.commands_cost()[1] < record.LIMIT
