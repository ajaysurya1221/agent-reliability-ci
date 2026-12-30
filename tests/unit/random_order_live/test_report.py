"""The report must give the answers of PLAN.md, and it must see when something is wrong."""

from __future__ import annotations

import csv
import json
from collections.abc import Callable
from dataclasses import replace
from fractions import Fraction
from itertools import count
from pathlib import Path
from random import Random
from typing import Any

import pytest
import yaml

from arci.change_random_order import RandomOrderRule, build_rule
from arci.random_order_bets import Play
from arci.random_order_offers import UNIT
from bench.random_order.live import design, forecast, report
from bench.random_order.live.design import INVALID, NO, OPEN, YES, Count
from bench.random_order.live.report import Launch, Result

PLANNED = design.tracks(design.case_names())
NULL = design.readings()[0]


def rule_for(name: str, cases: list[str], planted: int, margin: Fraction) -> RandomOrderRule:
    tasks = [*cases, *(design.planted_name(k + 1) for k in range(planted))]
    seed = Random(name).randbytes(32).hex()
    return build_rule("test", tasks, design.ROUNDS, margin=str(margin), order_seed=seed)


def launches(
    name: str, rule: RandomOrderRule, easy: list[bool], play: Callable[[str, bool], str]
) -> dict[str, Launch]:
    """The launches of a campaign. `play` gives the answers for a side."""
    found: dict[str, Launch] = {}
    for number in range(1, design.ROUNDS + 1):
        sides = ("old", "new") if rule.old_first(number) else ("new", "old")
        for half, side in enumerate(sides, 1):
            at = 2 * (number - 1) + half - 1
            found[f"{name}/{number}/{half}"] = Launch(
                side, easy[at], at, at + 0.9, play(side, easy[at])
            )
    return found


def answers_of(found: dict[str, Launch]) -> list[dict[str, Any]]:
    """The lines of answers.jsonl that belong to these launches."""
    numbers = count(1)
    cases = {track.name: list(track.cases) for track in PLANNED}
    cases |= {command.name: design.command_cases(command) for command in design.COMMANDS}
    return [
        {
            "launch": name,
            "case": case,
            "passed": letter == "P",
            "tool": "right" if letter == "P" else "",
            "model": report.MODEL,
            "id": f"msg_{next(numbers)}",
        }
        for name, launch in found.items()
        for case, letter in zip(
            cases[name.split("/")[0].split(".")[0]], launch.answers, strict=True
        )
        if letter != "-"
    ]


@pytest.fixture(scope="module")
def good() -> Result:
    """A whole live test with the launches that were recorded before."""
    chance = Random(5)
    every: dict[str, Launch] = {}
    rules: dict[str, RandomOrderRule] = {}
    codes: dict[str, str] = {}
    for track in PLANNED:

        def draw(_: str, easy: bool, cases: tuple[str, ...] = track.cases) -> str:
            launch = chance.choice(forecast.recorded()[design.VERSION, easy])
            return "".join("fP"[launch[case]] for case in cases)

        rule = rule_for(track.name, list(track.cases), NULL.planted, NULL.margin)
        rules[track.name] = rule
        every |= launches(track.name, rule, list(track.easy), draw)
    for command in design.COMMANDS:
        run, cases = f"{command.name}.1", design.command_cases(command)
        rule = rule_for(command.name, cases, command.planted, command.margin)
        better = {"better": "new", "worse": "old"}.get(command.name, "")

        def one(side: str, _: bool, better: str = better, size: int = len(cases)) -> str:
            return "P" * size if side == better or not better else "f" * size

        first, *easy = design.command_easy(command)
        whole = list(launches("x", rule, easy, one).values())
        reading = design.Reading("", command.planted, command.margin, "")
        verdict, last = report.Campaign(whole).verdicts(rule, reading)[1]
        rules[run], codes[run] = rule, {"PASS": "0", "BLOCK": "1"}[verdict]
        every[f"{run}/0"] = Launch("old", first, -1, -0.5, one("old", first))
        every |= {f"{run}/{n}": launch for n, launch in enumerate(whole[: 2 * last], 1)}
    sums = {"calls": 1200, "new": 5, "kept": 6, "read": 7, "output": 8}
    run_json = {
        "address": design.ADDRESS,
        "practice": False,
        "first call": "2027-01-01T00:00:00+00:00",
        "dollars": 4.5,
        "tokens": {"easy": sums, "hard": sums},
        "lost": 0,
        "stopped": None,
    }
    digests = [{"name": t.name, "rule_sha256": rules[t.name].digest()} for t in PLANNED]
    plan = json.dumps({"fixed": design.fixed(), "tracks": digests}).encode()
    return Result(every, rules, codes, answers_of(every), run_json, plan)


Played = dict[design.Track, dict[str, dict[str, Count]]]


def played(passed: int = 10, wrong: int = 0, control: int = 300, right: int = 1600) -> Played:
    """What the rules say about 2,000 new orders of each track, as if all tracks were alike."""
    null, to_pass, to_block = design.readings()
    took = 20 * right + 40 * (2000 - right)
    new = {
        null.name: Count(2000, passed, 10, 80_000),
        to_pass.name: Count(2000, right, wrong, took),
        to_block.name: Count(2000, wrong, right, took),
    }
    standard = {**new, null.name: Count(2000, control, control, 80_000)}
    rules = {forecast.NEW: new, forecast.HISTORY: new, forecast.STANDARD: standard}
    return dict.fromkeys(PLANNED, rules)


def that_count(result: Result) -> list[report.Ran | None]:
    return report.that_count(report.runs_of(result))


def answers(result: Result, orders: Played | None = None) -> dict[str, str]:
    """One answer for each mark."""
    runs = that_count(result)
    found: dict[str, list[str]] = {}
    for mark, *_, answer in report.marks(result, orders or played(), runs):
        found.setdefault(mark, []).append(answer)
    return {mark: design.whole(some) for mark, some in found.items()}


def faults(result: Result) -> str:
    return "; ".join(report.faults(result, that_count(result)))


def changed(result: Result, some: dict[str, Launch]) -> Result:
    every = {**result.launches, **some}
    return replace(result, launches=every, answers=answers_of(every))


ALL_YES = dict.fromkeys(("Safe", "Helpful", "Launches", "Order", "Command"), YES)


def test_a_run_as_forecast_gets_a_yes(good: Result, monkeypatch: pytest.MonkeyPatch) -> None:
    def as_forecast(*_: object) -> Played:
        return played()

    monkeypatch.setattr(report, "new_orders", as_forecast)
    page = report.page(good)
    assert page[0] == f"**The answer: yes.** {design.FOLLOWS[YES]}"
    text = "\n".join(page)
    assert "Not valid" not in text and "do not count" not in text
    assert page[-1] == "Nothing changed since the plan."
    assert "| with-fails.1 | BLOCK | BLOCK |" in text
    assert "All calls together cost at most $4.50." in text and design.ADDRESS in text
    first = sum(good.rules[track.name].old_first(n) for track in PLANNED for n in range(1, 41))
    assert f"ran first in {first} of 400 rounds" in text


def test_the_new_orders_are_the_same_with_any_number_of_processes(
    good: Result, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(report, "ORDERS", 3)
    monkeypatch.setattr(report, "TOGETHER", 2)
    found = report.new_orders(good, 1)
    assert found == report.new_orders(good, 2)
    assert {c.orders for one in found.values() for t in one.values() for c in t.values()} == {3}
    track = PLANNED[4]
    chance = Random(design.SEEDS["new orders"].format(track.name))
    halves = report.campaign_of(good, track).halves()
    assert found[track] == forecast.replay(halves, forecast.coins(chance, 3), forecast.RULES)


def test_no_verdict_of_the_tracks_is_shown_before_the_end(good: Result) -> None:
    every = {name: one for name, one in good.launches.items() if name != "T05/40/2"}
    left = replace(good, launches=every, run={**good.run, "stopped": "the limit is reached"})
    missing = "**Not finished:** missing launches of the tracks: 1. No verdicts of them yet."
    assert report.page(left) == [
        missing,
        "The recorder stopped: the limit is reached.",
        "If the rest never runs, the answer is not valid.",
    ]
    # What part 1 said is known by then, and nobody can hide it by stopping there.
    wrong = replace(left, codes={**good.codes, "worse.1": "0"}, run={**good.run, "practice": True})
    assert report.page(wrong) == [
        missing,
        report.PRACTICE,
        "worse.1 ended with PASS, and BLOCK is right. That is a no, also if the rest never runs.",
    ]


@pytest.mark.parametrize(
    "orders,mark,answer",
    [
        (played(passed=50), "Safe", YES),  # exactly 2.5%
        (played(passed=55), "Safe", OPEN),  # above it, but by less than three standard errors
        (played(passed=60), "Safe", NO),
        (played(wrong=10), "Safe", YES),
        (played(wrong=11), "Safe", OPEN),
        (played(wrong=20), "Safe", NO),
        (played(control=99), "Safe", OPEN),  # the conditions were too mild
        (played(control=99, passed=60), "Safe", NO),
        (played(control=100), "Safe", YES),
        (played(right=1399), "Helpful", NO),
        (played(right=1200), "Launches", YES),  # exactly 28 rounds
        (played(right=1199), "Launches", NO),
    ],
)
def test_the_first_three_marks(good: Result, orders: Played, mark: str, answer: str) -> None:
    assert answers(good, orders)[mark] == answer


def test_an_order_that_was_not_drawn_is_a_no(good: Result) -> None:
    one, two = good.launches["T02/7/1"], good.launches["T02/7/2"]
    turned = {"T02/7/1": replace(one, side=two.side), "T02/7/2": replace(two, side=one.side)}
    assert answers(changed(good, turned))["Order"] == NO
    for name in ("T03/7/2", "better.1/2"):
        late = {name: replace(good.launches[name], begun=-9.0)}
        assert answers(changed(good, late)) == ALL_YES | {"Order": NO}


def test_a_replay_that_says_something_else_is_a_no(
    good: Result, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It is a fault of ARCI, so it must not hide behind a run that is not valid."""

    def nothing(*_: object) -> forecast.End:
        return "PASS", 40

    monkeypatch.setattr(report, "arci_says", nothing)
    assert answers(good) == ALL_YES | {"Command": NO}
    assert not faults(good)


@pytest.mark.parametrize("code", ["1", "2", "3"])
def test_a_wrong_verdict_of_the_command_is_a_no(good: Result, code: str) -> None:
    wrong = replace(good, codes={**good.codes, "no-change.1": code})
    assert answers(wrong) == ALL_YES | {"Command": NO}
    assert not faults(wrong)


def test_the_first_whole_run_of_the_command_counts(good: Result) -> None:
    codes = {**good.codes, "better.1": "stopped", "better.10": "1", "better.2": "0"}
    every, rules = dict(good.launches), dict(good.rules)
    for name, one in good.launches.items():
        if name.startswith("better.1/"):
            every[name.replace("better.1/", "better.2/")] = one
    rules["better.2"] = good.rules["better.1"]
    # The first run was stopped in its fourth round.
    every = {n: one for n, one in every.items() if n[:9] != "better.1/" or int(n[9:]) < 8}
    result = replace(good, launches=every, rules=rules, codes=codes, answers=answers_of(every))
    found = that_count(result)[0]
    assert found and (found.name, found.found, found.same) == ("better.2", "PASS", True)
    assert not faults(result)
    rounds = [[(0, 1)] * 40] * 3
    drawn = good.rules["better.1"]
    order = tuple(drawn.old_first(number) for number in (1, 2, 3))
    reading = design.Reading("", 0, Fraction(1, 20), "")
    last = forecast.balances(Play, reading, order, tuple(map(tuple, rounds)))[-1]
    to_pass, to_block = (balance / UNIT for balance in last)
    assert report.not_counted(report.runs_of(result)) == [
        "Runs of the command that do not count: better.1 (stopped after 3 rounds, with a balance "
        f"of {to_pass:.1f} for PASS and {to_block:.1f} for BLOCK), better.10 (BLOCK after 0 "
        "rounds, with a balance of 1.0 for PASS and 1.0 for BLOCK)."
    ]
    assert 1 < to_pass < 40 and to_block < 1
    every = {name: one for name, one in every.items() if not name.startswith("better.2/")}
    codes = {**good.codes, "better.1": "killed"}
    no_other = replace(good, launches=every, codes=codes, answers=answers_of(every))
    assert faults(no_other) == "the run better of the command is missing"


@pytest.mark.parametrize("code", ["stopped", "killed"])
def test_nobody_can_stop_a_run_to_get_rid_of_its_verdict(good: Result, code: str) -> None:
    """Its rounds are in the files, and they show the verdict that ARCI had no time to write."""
    broken = replace(good, codes={**good.codes, "worse.1": code})
    assert answers(broken) == ALL_YES and not faults(broken)
    # The recorder plays such a run again, and here the new one ends in another way.
    again = replace(
        broken,
        codes={**broken.codes, "worse.2": "0"},
        rules={**good.rules, "worse.2": good.rules["worse.1"]},
    )
    assert [one and one.name for one in that_count(again)][1] == "worse.1"
    assert "worse.2 (PASS after 0 rounds" in report.not_counted(report.runs_of(again))[0]
    command = replace(design.COMMANDS[1], right="PASS")
    found = report.ran(broken, "worse.1", command)
    assert found.counts and found.found == "BLOCK" and found.same and found.ordered


def test_a_wrong_verdict_of_part_1_stays_in_sight_if_the_run_is_not_valid(
    good: Result, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(report, "ORDERS", 1)
    first = good.launches["T01/1/1"]
    lost = changed(good, {"T01/1/1": replace(first, answers="-" + first.answers[1:])})
    wrong = replace(lost, codes={**good.codes, "worse.1": "0"})
    said = "**worse.1 ended with PASS, and BLOCK is right.** So what follows is the same as"
    page = report.page(wrong)
    assert page[0].startswith(f"**The answer: {INVALID}.**") and page[2].startswith(said)
    assert not any("ended with" in line for line in report.page(lost))
    practice = replace(wrong, run={**good.run, "practice": True})
    assert not any("same as after a no" in line for line in report.page(practice))


def test_what_makes_a_run_not_valid(good: Result) -> None:
    assert not faults(good)
    one = good.launches["T01/1/1"]
    lost = changed(good, {"T01/1/1": replace(one, answers="-" + one.answers[1:])})
    assert "T01/1/1 of a track has an answer that never came" in faults(lost)
    other = changed(good, {"T01/1/1": replace(one, easy=True)})
    assert "T01/1/1 did not have the conditions of the plan" in faults(other)
    turned = replace(one, answers="".join("fP"[x != "P"] for x in one.answers))
    kept = replace(good, launches={**good.launches, "T01/1/1": turned})
    assert faults(kept) == "the launch T01/1/1 has other answers in answers.jsonl"
    calm = {
        name: replace(x, answers="P" * design.CASES)
        for name, x in good.launches.items()
        if name.count("/") == 2
    }
    assert faults(changed(good, calm)) == (
        "easy launches passed only 0.0 points more than hard ones"
    )
    for address, practice in (("http://127.0.0.1:8765", True), (design.ADDRESS, True)):
        run = {**good.run, "address": address, "practice": practice}
        assert faults(replace(good, run=run)) == f"the answers came from {address}"


def test_a_practice_says_so_first(good: Result, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(report, "ORDERS", 1)
    run = {**good.run, "address": "http://127.0.0.1:8765", "practice": True}
    first = report.page(replace(good, run=run))[0]
    assert first == f"**The answer: not valid.** {report.PRACTICE}"


@pytest.mark.parametrize(
    "field,value,said",
    [
        ("model", "another", "other models answered: another"),
        ("id", "", "not every answer has an id of its own"),
        ("id", "msg_2", "not every answer has an id of its own"),
    ],
)
def test_each_answer_must_come_from_the_model(
    good: Result, field: str, value: str, said: str
) -> None:
    first, *rest = good.answers
    assert faults(replace(good, answers=[{**first, field: value}, *rest])) == said


def test_all_that_changed_since_the_plan_is_named(
    good: Result, monkeypatch: pytest.MonkeyPatch
) -> None:
    then = json.loads(good.plan)
    then["fixed"]["marks"]["right"] = "3/5"
    then["fixed"]["readings"][1]["margin"] = "1/5"
    then["fixed"]["requests"]["easy"]["tool_choice"]["type"] = "auto"
    then["fixed"]["files"]["src/arci/random_order_bets.py"] = "0"
    then["fixed"]["files"]["bench/random_order/live/design.py"] = "0"
    then["fixed"]["files"]["bench/random_order/live/record.py"] = "0"
    then["tracks"][2]["rule_sha256"] = "0"
    result = replace(good, plan=json.dumps(then).encode())
    assert report.since_the_plan(result) == (
        [
            "marks, right",
            "readings 2, margin",
            "requests, easy, tool_choice, type",
            "bench/random_order/live/design.py",
            "src/arci/random_order_bets.py",
            "the rule file of T03",
        ],
        ["bench/random_order/live/record.py"],
    )
    assert "marks, right is not as in the plan" in faults(result)
    monkeypatch.setattr(report, "ORDERS", 1)
    page = report.page(result)
    assert page[0].startswith(f"**The answer: {INVALID}.**")
    assert page[2] == "**Changed since the plan:** bench/random_order/live/record.py."
    assert "Nothing changed since the plan." not in page
    assert len(report.since_the_plan(replace(good, plan=b"{}"))[0]) > len(PLANNED)


def test_arcis_draw_is_fair() -> None:
    """With the fixed seeds of the page. One standard error of the first two numbers is 0.25."""
    line = report.draw_line()
    first, furthest, again = (
        float(x.split("%")[0]) for x in line.replace("for ", "").split("in ")[1:4]
    )
    assert abs(first - 50) < 1 and abs(again - 50) < 1 and abs(furthest - 50) < 6


def test_the_files_come_back_as_they_were(good: Result, tmp_path: Path) -> None:
    (tmp_path / "rules").mkdir()
    for name, rule in good.rules.items():
        text = yaml.safe_dump(rule.rule_fields(), sort_keys=False)
        (tmp_path / "rules" / f"{name}.yaml").write_text(text, encoding="utf-8")
    with (tmp_path / "launches.csv").open("w", encoding="utf-8", newline="") as out:
        table = csv.writer(out)
        table.writerow(("launch", "side", "kind", "begun", "ended", "answers"))
        for name, x in good.launches.items():
            kind = "easy" if x.easy else "hard"
            table.writerow((name, x.side, kind, x.begun, x.ended, x.answers))
    with (tmp_path / "commands.csv").open("w", encoding="utf-8", newline="") as out:
        csv.writer(out).writerows([("run", "exit code"), *good.codes.items()])
    lines = "".join(json.dumps(line) + "\n" for line in good.answers)
    (tmp_path / "answers.jsonl").write_text(lines, encoding="utf-8")
    (tmp_path / "run.json").write_text(json.dumps(good.run), encoding="utf-8")
    (tmp_path / "plan.json").write_bytes(good.plan)
    assert report.read(tmp_path) == good
