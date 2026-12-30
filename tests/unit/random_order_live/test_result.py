"""The published result of the live test belongs together: the files, the report and the pages.

This does not make the report again, because that takes minutes and says yes only with the programs
of the commit that has the plan. It compares what is written with the recorded answers.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from collections.abc import Mapping, Sequence
from hashlib import sha256
from statistics import fmean
from typing import Any

import pytest

from bench.random_order.live import design, report
from bench.random_order.live.forecast import recorded
from bench.random_order.live.report import Result

ROOT = design.HERE.parents[2]
RESULT = design.HERE / "result"
# The commit message of the plan (pull request #156) names this digest, from before the first call.
PLAN_SHA256 = "8adfbcac496ebc439631b40deb1afde46c18277bd592896d93fbbd570aa51bf9"
REPORT = (RESULT / "REPORT.md").read_text(encoding="utf-8")
PAGE = (design.HERE / "README.md").read_text(encoding="utf-8")
PLAN = (design.HERE / "PLAN.md").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def result() -> Result:
    return report.read(RESULT)


def table(text: str, *head: str) -> list[dict[str, str]]:
    """The rows of the only table that has all these columns."""
    lines = [
        [cell.strip() for cell in line.strip().strip("|").split("|")] if line[:1] == "|" else []
        for line in text.splitlines()
    ]
    (at,) = (n for n, cells in enumerate(lines) if {*head} <= {*cells})
    rows: list[dict[str, str]] = []
    for cells in lines[at + 2 :]:
        if not cells:
            break
        rows.append(dict(zip(lines[at], cells, strict=True)))
    return rows


def number(cell: str) -> str:
    """A cell without what stands in brackets behind the number."""
    return cell.partition(" (")[0]


def test_the_plan_is_the_one_that_was_public_before_the_first_call(result: Result) -> None:
    assert sha256(result.plan).hexdigest() == PLAN_SHA256
    assert f"The sha256 of plan.json is `{PLAN_SHA256}`." in REPORT and PLAN_SHA256 in PAGE
    plan: dict[str, Any] = json.loads(result.plan)
    assert plan["fixed"]["files"]["bench/random_order/live/PLAN.md"] == (
        sha256((design.HERE / "PLAN.md").read_bytes()).hexdigest()
    )
    assert f"compares {len(plan['fixed']['files'])} files" in " ".join(PAGE.split())
    digests = {track["name"]: track["rule_sha256"] for track in plan["tracks"]}
    tracks = design.tracks(design.case_names())
    assert digests == {track.name: result.rules[track.name].digest() for track in tracks}
    assert {*result.rules} == {*digests, *result.codes}


def test_the_answer_is_yes() -> None:
    assert REPORT.startswith(f"**The answer: yes.** {design.FOLLOWS[design.YES]}\n")
    assert "\nNothing changed since the plan." in REPORT
    assert {row["Answer"] for row in table(REPORT, "Mark", "Found")} == {"yes"}
    assert "\n\n**The answer: yes.** " in PAGE


def test_every_answer_is_there_once(result: Result) -> None:
    calls = result.run["answers"]
    assert len(result.answers) == calls == 14_880 and f"{calls:,}" in PAGE
    assert len({answer["id"] for answer in result.answers}) == calls
    assert {answer["model"] for answer in result.answers} == {"claude-haiku-5-5"}
    assert (result.run["lost"], result.run["stopped"], result.run["practice"]) == (0, None, False)
    tokens: Mapping[str, Mapping[str, int]] = result.run["tokens"]
    assert sum(kind["calls"] for kind in tokens.values()) == calls
    names = ("new", "kept", "read", "output")
    for name in names:
        assert sum(kind[name] for kind in tokens.values()) == (
            sum(answer["tokens"][name] for answer in result.answers)
        )
    paid = sum(
        kind[name] * price
        for kind in tokens.values()
        for name, price in zip(names, design.PRICES, strict=True)
    )
    assert f"${paid:.2f}" == f"${result.run['dollars']:.2f}" == "$4.51"
    assert "$4.51" in REPORT and "$4.51" in PAGE
    runs = sum(answer["launch"].split("/")[0] in result.codes for answer in result.answers)
    split = f"{runs:,} in four runs of the real command, and {calls - runs:,} in 10 recorded"
    assert split in " ".join(PAGE.split())


def test_the_launches_have_the_same_answers(result: Result) -> None:
    said: defaultdict[str, dict[str, bool]] = defaultdict(dict)
    for answer in result.answers:
        said[answer["launch"]][answer["case"]] = answer["passed"]
    planned = report.planned_launches(result)
    assert {*said} == {*result.launches} <= {*planned}
    for name, launch in result.launches.items():
        easy, cases = planned[name]
        assert launch.easy == easy
        assert said[name] == {
            case: letter == "P" for case, letter in zip(cases, launch.answers, strict=True)
        }
    easy_share, hard_share = (f"{share:.1%}" for share in report.by_kind(result))
    assert f"{easy_share} of the cases passed in easy launches and {hard_share} in hard" in REPORT
    assert f"{easy_share} of the cases passed in easy launches and {hard_share} in hard" in PAGE


def test_the_shares_of_the_older_launches() -> None:
    """PLAN.md counts the cases as often as the tracks use them. The page also counts each once."""
    used = [case for track in design.tracks(design.case_names()) for case in track.cases]

    def shares(cases: Sequence[str]) -> list[float]:
        return [
            fmean(launch[case] for launch in recorded()[design.VERSION, easy] for case in cases)
            for easy in (True, False)
        ]

    easy, hard = shares(used)
    assert f"{easy:.0%} of the cases passed in easy launches and {hard:.0%} in hard ones" in PLAN
    page = " ".join(PAGE.split())
    assert f"The plan gives {easy:.0%} and {hard:.0%} for the older trial runs." in page
    easy, hard = shares(design.case_names())
    assert f"it was {easy:.1%} and {hard:.1%} in the older runs." in page


def test_the_page_has_the_marks_of_the_report_and_the_forecast_of_the_plan() -> None:
    shown = table(PAGE, "What is counted", "Forecast", "Found")
    wanted = [
        (row["What is counted"], row["Limit"], number(row["Found"]))
        for row in table(REPORT, "Mark", "Found")[: len(design.COUNTED)]
    ]
    assert [(row["What is counted"], row["Limit"], row["Found"]) for row in shown] == wanted
    assert [row["Forecast"] for row in shown] == [
        row["Forecast"] for row in table(PLAN, "Mark", "Forecast")
    ]


def test_the_page_has_the_conditions_and_the_runs_of_the_report() -> None:
    column = "Random order, right"
    found, forecast = (
        {row["Conditions"]: number(row[column]) for row in table(text, "Conditions", column)}
        for text in (REPORT, PLAN)
    )
    shown = table(PAGE, "Conditions", "Found")
    assert [row["Conditions"] for row in shown] == list(design.KINDS)
    for row in shown:
        assert row["Found"] == found[row["Conditions"]]
        assert row["Forecast"] == forecast[row["Conditions"]]
    runs = table(REPORT, "Run of the command", "Verdict")
    assert [list(row.values()) for row in table(PAGE, "Run", "Verdict")] == [
        [row["Run of the command"].removesuffix(".1"), *list(row.values())[1:]] for row in runs
    ]


def test_the_text_of_the_page_has_the_numbers_of_the_report() -> None:
    page = " ".join(PAGE.split())
    _, _, _, control, right, _ = table(PAGE, "What is counted", "Forecast", "Found")
    assert f"Its {control['Found']} counts both wrong verdicts together." in page
    expected = number(right["Forecast"])
    assert f"came in {right['Found']} of the campaigns, and we had expected {expected}." in page
    (history,) = (row for row in table(REPORT, "Rule") if row["Rule"] == "Case history")
    passed, blocked = (
        number(history[f"wrong {verdict}, margin at the loss"]) for verdict in ("PASS", "BLOCK")
    )
    assert f"case history gave a wrong PASS in {passed} and a wrong BLOCK in {blocked}." in page
    record = " ".join((ROOT / "docs/design/0052-random-order-rule.md").read_text("utf-8").split())
    assert f"The rule with case history had {passed} and {blocked} over all campaigns" in record

    wrong = {row["Conditions"]: row for row in table(REPORT, "Conditions", "Case history, wrong")}
    second, turns = (
        wrong[kind]["Case history, wrong"].replace(" / ", " and ") for kind in ("second", "turns")
    )
    assert (
        f"both were above it: {second} if the second launch of every round was hard, and {turns} if"
        in page
    )
    assert f"up to {second.split()[0]}." in record
    highest = max(
        float(share.rstrip("%"))
        for kind in design.KINDS
        for share in wrong[kind]["Random order, wrong"].split(" / ")
    )
    assert f"The random-order rule had at most {highest}% in each kind." in page
    assert f"The new rule had at most {highest}% in each kind." in record


def test_the_runs_and_the_tracks_ran_as_their_rule_files_say(result: Result) -> None:
    runs = report.runs_of(result)
    assert len(runs) == len(design.COMMANDS)
    for run in runs:
        assert run.ordered and run.same and run.found == run.command.right
    for track in design.tracks(design.case_names()):
        rule = report.rule_of(result, track)
        assert rule and report.campaign_of(result, track).as_drawn(rule)


@pytest.mark.parametrize("path", ("README.md", "CHANGELOG.md", "docs/recipes/check-change.md"))
def test_the_pages_for_users_have_the_same_numbers(path: str) -> None:
    text = " ".join((ROOT / path).read_text(encoding="utf-8").split())
    passed, blocked, _, _, right, _ = table(PAGE, "What is counted", "Forecast", "Found")
    if path == "README.md":
        campaigns = f"{design.ORDERS * len(design.tracks(design.case_names())):,}"
        assert f"came in less than 1% of these {campaigns} comparisons" in text
        assert all(float(row["Found"].rstrip("%")) < 1 for row in (passed, blocked))
    else:
        wrong = f"{passed['Found']} of them and a wrong BLOCK in {blocked['Found']}"
        assert f"a wrong PASS came in {wrong}" in text
    found, expected = (
        f"{float(number(right[column]).rstrip('%')):.1f}%" for column in ("Found", "Forecast")
    )
    assert re.search(f"the right verdict came in {found}[^|]*? expected[^|]*?{expected}", text)


@pytest.mark.parametrize(
    "path",
    (
        "docs/STATISTICS_RANDOM_ORDER.md",
        "docs/design/0052-random-order-rule.md",
        "docs/design/0053-v3.16.0-release.md",
    ),
)
def test_the_other_pages_have_the_same_numbers(path: str) -> None:
    text = " ".join((ROOT / path).read_text(encoding="utf-8").split())
    passed, blocked, _, control, right, rounds = (
        re.escape(row["Found"]) for row in table(PAGE, "What is counted", "Forecast", "Found")
    )
    assert re.search(
        f"[Aa] wrong PASS came in {passed} (of them )?and a wrong BLOCK in {blocked}", text
    )
    assert re.search(f"[Tt]he standard rule gave a wrong verdict in {control}", text)
    assert re.search(f"came in {right}", text)
    if "0053" not in path:  # this record does not name the rounds of the test
        assert re.search(f"after {rounds} rounds on average", text)
    assert "expected 83.5%, and 80.0% to 86.9% in 99 of 100 tests" in text
