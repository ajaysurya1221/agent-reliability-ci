"""The live test of Random Case Draw: its jobs, its record files, its truth and its marks."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
from math import isnan, sqrt
from pathlib import Path
from typing import Any

import pytest
import yaml

from arci.change_random_cases import CaseCampaign, build_rule
from bench.random_cases.live import made_up, report, why_wrong
from bench.random_cases.live.curves import DIGITS, TOP, curves, height
from bench.random_cases.live.design import (
    EXTRA,
    GOOD,
    HAIKU,
    HALVES,
    PROJECTS,
    REPEATS,
    SAME,
    STEPS,
    WORSE,
    Comparison,
    Job,
    added,
    comparisons,
    jobs,
    part_1,
    repeats,
)
from bench.random_cases.live.record import FIRST_RUN, log, record, results, short, tally
from bench.random_cases.live.report import (
    BLOCK,
    NONE,
    PASS,
    Campaign,
    Half,
    Play,
    Row,
    Truth,
    all_plays,
    alone,
    default_rule,
    lost_tasks,
    marks,
    play_default,
    repeated,
    replay,
    rows,
    side_error,
)
from bench.random_cases.live.step_0 import PASSED


@pytest.fixture(scope="module")
def data() -> dict[str, Any]:
    return made_up.record("anthropic", made_up.guessed(PASSED), "unit test")


def always(chance: float, tasks: int) -> Callable[[str, str, str], list[float]]:
    def same(project: str, model: str, version: str) -> list[float]:
        return [chance] * tasks

    return same


@pytest.mark.parametrize("half", HALVES)
def test_the_jobs_are_those_of_the_plan(half: str) -> None:
    found = part_1(half)
    assert Counter(job.what for job in found) == {"campaign": 42, "full": 112}
    assert len({job.name for job in found}) == 154
    assert found == part_1(half)  # the order is fixed
    first_half = Counter(job.what for job in found[:77])
    assert min(first_half.values()) > 10  # both kinds are spread over the whole time
    for job in found:
        if job.kind == "same":
            assert job.old == job.new == SAME[job.project]
        if job.kind == "worse":
            assert (job.old, job.new) == (GOOD[job.project], WORSE[job.project, job.model])


@pytest.mark.parametrize("half", HALVES)
def test_part_2_comes_after_part_1_and_adds_to_it(half: str) -> None:
    first, more, again = part_1(half), added(half), repeats(half)
    assert jobs(half) == [*first, *more, *again]
    assert len({job.name for job in jobs(half)}) == len(first) + len(more) + len(again)
    assert Counter(job.what for job in more) == {"campaign": 30, "full": 40}
    there = {(job.project, job.model, job.old) for job in [*first, *more] if job.what == "full"}
    for c in EXTRA[half]:  # every version of part 2 has full runs
        assert {(c.project, c.model, c.old), (c.project, c.model, c.new)} <= there
    every = len(comparisons(half)) + len(EXTRA[half])
    assert len(again) == REPEATS * every
    for at in range(REPEATS):  # each round has every comparison once
        one = again[at * every : (at + 1) * every]
        assert len({(job.project, job.model, job.kind) for job in one}) == every


def test_step_0_chose_the_first_step_that_lost_15_points() -> None:
    for (project, model), chosen in WORSE.items():
        passed = PASSED[project, model]
        for step in STEPS[project]:
            if step in passed:
                tasks = made_up.tasks_of(project, model, step)
                lost = (passed[GOOD[project]] - passed[step]) / tasks
                assert (step == chosen) == (lost >= 0.15), (project, model, step)


def test_the_replay_makes_every_draw_again(data: dict[str, Any]) -> None:
    name = next(iter(data["campaigns"]))
    entry = data["campaigns"][name]
    tasks = data["tasks"][entry["suite"]]
    assert replay(entry, tasks) == entry["verdict"]
    pairs = entry["pairs"].split()
    turned = pairs[0].replace("o", "x").replace("n", "o").replace("x", "n")
    assert replay({**entry, "pairs": " ".join([turned, *pairs[1:]])}, tasks) == "another draw"
    assert replay({**entry, "pairs": " ".join(pairs[:-1])}, tasks) == NONE


def heights(line: str) -> list[int]:
    at = [DIGITS.index(one) for one in line]
    return [64 * high + low - TOP for high, low in zip(at[::2], at[1::2], strict=True)]


def test_the_lines_touch_an_edge_only_with_the_verdict(data: dict[str, Any]) -> None:
    found = curves([data])
    planned = {x.name for x in part_1(data["half"]) if x.what == "campaign"}
    assert {f"campaign-{name}" for name in found} == planned
    for name, one in found.items():
        entry = data["campaigns"][f"campaign-{name}"]
        pairs, line = entry["pairs"].split(), heights(one["line"])
        assert len(one["draws"]) == len(line) == len(pairs)
        new, old = (sum(pair.endswith(two) for pair in pairs) for two in ("PF", "FP"))
        assert (one["draws"].count("n"), one["draws"].count("o")) == (new, old)
        assert all(abs(at) < TOP for at in line[:-1])
        edge = {PASS: TOP, BLOCK: -TOP}.get(entry["verdict"])
        assert line[-1] == edge if edge else abs(line[-1]) < TOP


def test_a_line_stops_where_the_record_leaves_its_rule(data: dict[str, Any]) -> None:
    broken = deepcopy(data)
    name, whole = max(curves([data]).items(), key=lambda one: len(one[1]["draws"]))
    entry = broken["campaigns"][f"campaign-{name}"]
    pairs = entry["pairs"].split()
    half = len(pairs) // 2  # from here on, the record names the other version first
    turned = [pair.translate(str.maketrans("on", "no")) for pair in pairs[half:]]
    entry["pairs"] = " ".join([*pairs[:half], *turned])
    found = curves([broken])[name]
    assert found["draws"] == whole["draws"]
    assert len(found["line"]) == len(whole["line"])
    before, after = heights(found["line"])[:half], heights(found["line"])[half:]
    assert before == heights(whole["line"])[:half]
    assert set(after) == {before[-1]}
    entry["rule_sha256"] = "0" * 64  # another rule: no draw fits
    assert set(heights(curves([broken])[name]["line"])) == {0}


def test_the_height_is_a_logarithm() -> None:
    assert height(Fraction(1), Fraction(1, 9), "INCONCLUSIVE") == 0
    assert height(Fraction(40), Fraction(1), "INCONCLUSIVE") == TOP - 1  # a PASS can wait
    assert height(Fraction(1), Fraction(40), "BLOCK") == -TOP
    assert height(Fraction(1600), Fraction(40), "INCONCLUSIVE") == TOP - 1
    up, down = height(Fraction(4), Fraction(1), "x"), height(Fraction(1), Fraction(4), "x")
    assert up == -down == round(TOP * 0.3758)


def test_a_made_up_test_reaches_the_marks(data: dict[str, Any]) -> None:
    half = Half(data)
    found = rows(half, all_plays(half, jobs=2))
    assert sum(len(row.campaigns) for row in found) == 42
    single = {project: alone([half], project) for project in PROJECTS}
    assert [mark.yes for mark in marks(found, single)][:4] == [True] * 4
    assert all(row.truth.loss == 0 and row.truth.right == PASS for row in found if row.truth.same)
    for one, whole, error in single.values():
        assert abs(one - whole) < 4 * error < 0.05


def test_a_report_that_disagrees_breaks_mark_4(data: dict[str, Any]) -> None:
    changed = deepcopy(data)
    entry = changed["campaigns"]["campaign-apify-claude-haiku-5-5-same-1"]
    entry["report"] = BLOCK
    half = Half(changed)
    agreed = [one.agreed for c in half.comparisons for one in half.campaigns(c)]
    assert agreed.count(False) == 1


def test_an_error_that_is_not_in_the_pairs(data: dict[str, Any]) -> None:
    name = "campaign-apify-claude-haiku-5-5-same-1"
    tasks = data["tasks"]["apify 84"]
    cut = " ".join(data["campaigns"][name]["pairs"].split()[:-1])
    entry = {**data["campaigns"][name], "pairs": cut, "verdict": "ERROR", "report": "ERROR"}
    assert not report.clean(entry, tasks)  # it says that ARCI decided, and the pairs do not say why
    assert report.clean({**entry, "decided": False}, tasks)
    assert not report.clean({**entry, "decided": False, "report": BLOCK}, tasks)
    assert not report.clean({**entry, "decided": False, "pairs": cut.replace("o", "n")}, tasks)


def test_a_comparison_without_its_jobs_is_named(data: dict[str, Any]) -> None:
    first = EXTRA["anthropic"][0]
    name = f"campaign-{first.project}-{first.model}-{first.kind}-"
    kept = {k: v for k, v in data["campaigns"].items() if not k.startswith(name)}
    half = Half({**data, "campaigns": kept}, both=True)
    assert half.left_out == [first]
    assert len(half.comparisons) == 18


def test_both_parts_have_the_repeats(data: dict[str, Any]) -> None:
    half = Half(data, both=True)
    every = len(half.comparisons)
    assert every == 19
    found = sum(len(half.entries(c)) for c in half.comparisons)
    assert found == 42 + 30 + made_up.ROUNDS * every


def row(verdicts: list[str], loss: float, error: float = 0.01, project: str = "apify") -> Row:
    c = Comparison(project, HAIKU, "change", "old", "new")
    done = [
        Campaign(c, f"x-{i}", said, 10, 0, 84, 0.0, 0.0, True) for i, said in enumerate(verdicts)
    ]
    return Row(c, Truth(0.9, 0.9 - loss, error, same=False), done, {"default": Play(500, 1, 0)})


def test_the_marks_count_clear_campaigns_only() -> None:
    single = {"apify": (0.90, 0.91, 0.01)}
    good = [row([PASS] * 20, 0.0), row([BLOCK] * 20, 0.2)]
    near = row([PASS, BLOCK, PASS, PASS], 0.11)  # one standard error from the margin
    assert near.truth.right == ""
    assert [m.yes for m in marks([*good, near], single)] == [True, True, False, True, True]
    one = [*good, row([BLOCK], 0.0)]
    assert [m.yes for m in marks(one, single)][:2] == [True, True]
    two = [*good, row([BLOCK, BLOCK], 0.0)]
    assert [m.yes for m in marks(two, single)][:2] == [False, True]
    without = [*good, row([NONE] * 8, 0.0)]  # 40 of 48 are right, which is not enough
    assert [m.yes for m in marks(without, single)][:2] == [True, False]
    assert not marks(good, {"apify": (0.90, 0.93, 0.01)})[4].yes


def test_mark_3_needs_two_projects() -> None:
    single: dict[str, tuple[float, float, float]] = {}
    found = [row([PASS], 0.0, project=project) for project in ("apify", "mapbox")]
    assert marks(found, single)[2].yes
    found[0].plays["default"] = Play(104, 1, 0)  # 84 tasks and 10 pairs are 104 runs, so not fewer
    assert not marks(found, single)[2].yes


def test_the_error_is_the_larger_of_two() -> None:
    assert side_error(["PF", "PF", "PF", "PF"]) == 0
    # whole runs do not differ here, but both tasks do: each has the variance 1/3
    assert side_error(["PF", "FP", "PF", "FP"]) == pytest.approx(2 * (1 / 3) / 4 / 4)
    # and here whole runs differ more than the tasks would explain
    assert side_error(["PP", "FF", "PP", "FF"]) == pytest.approx((1 / 3) / 4)


@pytest.mark.parametrize(("tasks", "rounds"), [(84, 5), (120, 4), (58, 7), (34, 12)])
def test_the_default_rule_has_its_own_limit_of_rounds(tasks: int, rounds: int) -> None:
    rule = default_rule(tasks)  # the released command says the same for each of these sizes
    assert (rule.max_rounds, rule.max_errored_pairs) == (rounds, 5)
    assert default_rule(tasks, 40).max_rounds == 40
    assert rule.delta == Fraction(1, 10)


def test_the_default_rule_counts_its_first_run() -> None:
    played = play_default(["P" * 84], ["P" * 84], "x", 3, None)
    assert (played.runs, played.passed) == (84 * 3, 1)  # the first run, and one round
    worse = play_default(["P" * 84], ["F" * 84], "x", 3, None)
    assert (worse.runs, worse.blocked) == (84 * 3, 1)


def test_single_runs_take_the_first_pair_of_each_task() -> None:
    half = Half(made_up.record("anthropic", always(1.0, 10), "sure"))
    c = comparisons("anthropic")[0]
    for entry in half.data["campaigns"].values():
        entry["pairs"] = ""
    half.entries(c)[0][1]["pairs"] = "3oPP 3nFF 4oPP"
    first = report.single_runs(half, c.project)
    every = report.single_runs(half, c.project, every=True)
    assert first[c.model, c.old, 3] == [1, 1]
    assert every[c.model, c.old, 3] == [1, 2]
    assert first[c.model, c.new, 4] == every[c.model, c.new, 4] == [1, 1]


def test_alone_finds_a_difference() -> None:
    half = Half(made_up.record("anthropic", always(0.5, 84), "a"))
    for name, entry in half.data["full"].items():
        half.data["full"][name] = {**entry, "results": "P" * 84}
    single, whole, error = alone([half], "apify")
    assert whole == 1
    assert abs(single - 0.5) < 0.1 < whole - single - 2 * error
    assert error < sqrt(1 / 84)


def test_the_page_has_every_campaign(data: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(report, "PLAYS", {"default": 5})
    text = report.page([data])
    assert text.count("| claude-sonnet-5-6 | worse |") == 1 + 3 + made_up.ROUNDS + 1
    assert "| Wrong verdicts | 0 of 42 clear campaigns | yes | 0 of " in text
    assert text.count("\n| 1 | ") == 42
    assert "None in all clear campaigns of both parts." in text
    assert "This is one half of the test." in text
    assert text.count("| mean, part 1 |") == text.count("| mean, both parts |") == 3


def test_the_page_says_how_many_repeats_are_in(data: dict[str, Any]) -> None:
    names = [job.name for job in repeats("anthropic")]
    some = {name: one for name, one in data["campaigns"].items() if name not in names[3:]}
    assert repeated([{**data, "campaigns": some}]) == [
        f"Repeats of part 2 with a result: 3 of {len(names)} (anthropic)."
    ]
    running = {**data, "campaigns": some, "running": True}
    assert repeated([running])[1:] == ["Still running when this page was made: anthropic."]


def test_bad_luck_in_the_draws_is_counted(
    data: dict[str, Any], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The made-up worse version fails every task, and this campaign said BLOCK at once."""
    job = next(
        job for job in part_1("anthropic") if job.project == "mapbox" and job.kind == "worse"
    )
    full = {
        name: {**run, "results": ("F" if f"-{job.new}-" in name else "P") * len(run["results"])}
        for name, run in data["full"].items()
        if name.startswith(f"full-mapbox-{job.model}-")
    }
    (tmp_path / "anthropic.json").write_text(json.dumps({**data, "full": full}))
    why_wrong.main([job.name, "--half", "anthropic", "--folder", str(tmp_path), "--plays", "4"])
    out = capsys.readouterr().out
    pairs = len(data["campaigns"][job.name]["pairs"].split())
    assert f"after {pairs} pairs" in out and "loss: 100.0 points" in out
    assert f"drawn: {pairs} times, expected: {pairs}.0, chance of so few: 100.00%" in out
    assert "BLOCK: 4 of 4 new campaigns" in out


def test_a_wrong_verdict_stands_at_the_top(
    data: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(report, "PLAYS", {"default": 5})
    name = "campaign-apify-claude-sonnet-5-6-same-2"  # a campaign of part 2
    changed = {**data["campaigns"][name], "verdict": "BLOCK"}
    text = report.page([{**data, "campaigns": {**data["campaigns"], name: changed}}])
    assert f"| {name} | BLOCK | PASS | 0.0 |" in text.split("## The losses")[0]


def test_a_campaign_that_nobody_can_judge_is_listed(
    data: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(report, "PLAYS", {"default": 5})
    runs = [f"full-mapbox-claude-haiku-5-5-before-tilesets-{n}" for n in range(2, 9)]
    text = report.page([{**data, "full": {k: v for k, v in data["full"].items() if k not in runs}}])
    assert "too few runs to be measured: mapbox claude-haiku-5-5 tools." in text
    assert text.count("\n| campaign-mapbox-claude-haiku-5-5-tools-") == 4 + made_up.ROUNDS
    assert "| mapbox | claude-haiku-5-5 | before-tilesets |" not in text


def test_an_early_error_is_no_saving(data: dict[str, Any]) -> None:
    half = Half(data)
    c = half.comparisons[0]
    row = Row(c, half.truth(c), half.campaigns(c), {})
    lost = replace(row.campaigns[0], verdict="ERROR", pairs=3)
    others = sum(one.runs for one in row.campaigns[1:])
    row = replace(row, campaigns=[lost, *row.campaigns[1:]])
    assert row.runs == (others + lost.tasks + 2000) / len(row.campaigns)
    assert {e["rule"]["max_pairs"] for e in data["campaigns"].values()} == {report.MOST_PAIRS}


def test_an_old_version_that_passes_nothing_stops_no_report() -> None:
    assert isnan(report.play_cases(["F" * 5], ["P" * 5], "x", 3).runs)
    assert report.play_cases(["F" * 5, "P" * 5], ["P" * 5] * 2, "x", 3).runs > 0


def test_a_cut_line_of_the_log_is_left_out(tmp_path: Path) -> None:
    path = tmp_path / "events.jsonl"
    path.write_text('{"at": 1}\n{"at": 2, "wh\n{"at": 3}\n')
    assert [e["at"] for e in log(path)] == [1, 3]


def test_runs_that_get_better_or_worse_together() -> None:
    together, each = report.two_ways(["P" * 10, "F" * 10])
    assert (together, each) == (0.5, 0.05)
    assert report.side_error(["P" * 10, "F" * 10]) == 0.25
    together, each = report.two_ways(["PF" * 5, "FP" * 5])
    assert (together, each) == (0, 0.05)


def test_a_gap_stops_the_report_if_it_is_in_part_1(
    data: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(report, "PLAYS", {"default": 5})
    command = ["--folder", str(tmp_path), "--out", str(tmp_path / "page.md")]
    record_file, two = tmp_path / "anthropic.json", "campaign-mapbox-claude-haiku-5-5-tools-2"
    campaigns = {name: one for name, one in data["campaigns"].items() if name != two}
    record_file.write_text(json.dumps({**data, "campaigns": campaigns, "missing": [two]}))
    report.main(command)
    assert two in (tmp_path / "page.md").read_text()
    first = part_1("anthropic")[0].name
    record_file.write_text(json.dumps({**data, "missing": [first, two]}))
    with pytest.raises(SystemExit, match="1 jobs of part 1 are missing"):
        report.main(command)


def junit(cases: dict[str, str]) -> str:
    body = {"P": "", "F": "<failure/>", "E": "<error/>"}
    inside = "".join(
        f'<testcase classname="evals" name="{name}">{body[result]}</testcase>'
        for name, result in cases.items()
    )
    return f"<testsuites><testsuite>{inside}</testsuite></testsuites>"


def test_the_record_keeps_every_pair(tmp_path: Path) -> None:
    job = Job("campaign", "deepagents", HAIKU, "head", "head", "same", 1)
    full = Job("full", "deepagents", HAIKU, "head", "head", "", 2)
    tasks = [f"evals::test_{letter}[{HAIKU}]" for letter in "ab"]
    rule = build_rule("s", {task: (1, 1) for task in tasks}, margin="1/10", draw_seed="0" * 64)
    raw = tmp_path / job.name / "a2" / "campaign"
    (raw / "discovery").mkdir(parents=True)
    (raw / "rule.yaml").write_text(yaml.safe_dump(rule.model_dump(mode="json")))
    (raw / "rule.sha256").write_text(rule.digest() + "\n")
    named = {task.removeprefix("evals::"): "P" for task in tasks}
    (raw / "discovery/baseline.xml").write_text(junit(named))
    drawn = CaseCampaign(rule).draw()[0]
    pair = {
        "pair": 1,
        "task": tasks[drawn.case],
        "first": "baseline" if drawn.old_first else "candidate",
    }
    sides = {"baseline": {"result": "pass"}, "candidate": {"result": "the row is an error"}}
    (raw / "pairs.jsonl").write_text(json.dumps({**pair, **sides}) + "\n")
    (raw / "pairs/00001").mkdir(parents=True)
    (raw / "pairs/00001/candidate.xml").write_text("<e>Request blocked.</e>")
    (raw / "verdict.txt").write_text("VERDICT: ERROR (exit 3)\n")
    (raw.parent / "report.md").write_text("## VERDICT: ERROR (exit 3)\n")
    (raw.parent / "report.exit").write_text("3")
    other = tmp_path / full.name / "a1"
    other.mkdir(parents=True)
    (other / "full.xml").write_text(junit({**named, next(iter(named)): "F"}))
    first = tmp_path / job.name / "a1" / "campaign"
    first.mkdir(parents=True)
    good = {"baseline": {"result": "pass"}, "candidate": {"result": "fail"}}
    rows = [{**pair, **good, "pair": number} for number in (1, 2)]
    (first / "pairs.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
    events = [
        {"at": 0, "what": "start", "job": job.name, "try": 1},
        {"at": 50, "what": "stopped", "why": "STOP file"},
        {"at": 60, "what": "start", "job": job.name, "try": 2},
        {"at": 90, "what": "start", "job": full.name, "try": 1},
        {"at": 120, "what": "end", "job": full.name, "try": 1, "result": "ok", "usd": 0.1},
        {"at": 180, "what": "end", "job": job.name, "try": 2, "result": "ok", "usd": 0.5},
        {"at": 190, "what": "stopped", "why": "money"},
    ]
    (tmp_path / "events.jsonl").write_text("".join(json.dumps(one) + "\n" for one in events))
    found = record(tmp_path, "anthropic")
    assert found["tasks"] == {"deepagents 2": ["evals::test_a[MODEL]", "evals::test_b[MODEL]"]}
    campaign = found["campaigns"][job.name]
    assert campaign["pairs"] == f"{drawn.case}{'o' if drawn.old_first else 'n'}PE"
    assert (campaign["verdict"], campaign["minutes"], campaign["usd"]) == ("ERROR", 2.0, 0.5)
    assert found["full"][full.name]["results"] == "FP"
    assert found["again"] == [
        {"job": job.name, "try": 1, "why": "interrupted", "pairs": 2, "usd": 0.0}
    ]
    # The first run and a pair of the second try, two pairs of the first one, and the full run.
    assert found["lost_tasks"] == {f"deepagents {HAIKU} head": [2 + 2 + 4 + 2, 1, 1, 0]}
    assert found["stops"] == ["STOP file"] and not found["running"]
    assert len(found["missing"]) == 154 - 2
    assert len(found["not_started"]) == 70 + 190
    (tmp_path / "events.jsonl").write_text("".join(json.dumps(one) + "\n" for one in events[:-1]))
    assert record(tmp_path, "anthropic")["running"]
    assert replay(campaign, found["tasks"]["deepagents 2"]) == "ERROR"  # a lost first pair


def test_a_first_run_that_lost_a_task_counts(tmp_path: Path) -> None:
    job = Job("campaign", "deepagents", HAIKU, "trim-old", "trim-new", "change", 1)
    (tmp_path / "log").mkdir()
    lost = junit({"a": "P", "b": "F", "c": "E", "d": "E"})
    (tmp_path / "log/first-run-incomplete.xml").write_text(lost)
    (tmp_path / "campaign").mkdir()
    sides = {"baseline": {"result": "fail"}, "candidate": {"result": "time limit"}}
    (tmp_path / "campaign/pairs.jsonl").write_text(json.dumps({"pair": 1, **sides}) + "\n")
    counted: dict[str, list[int]] = {}
    tally(job, tmp_path, counted)
    old, new = (f"deepagents {HAIKU} trim-{version}" for version in ("old", "new"))
    assert counted == {old: [4 + 1, 2, 0, 0], new: [1, 1, 0, 1]}
    blocked = lost.replace("<error/>", '<error message="400: Request blocked."/>', 1)
    (tmp_path / "log/first-run-incomplete.xml").write_text(blocked)
    tally(job, tmp_path, counted)
    assert counted == {old: [8 + 2, 4, 1, 0], new: [2, 2, 0, 2]}


def test_a_file_that_is_not_whole_is_left_out(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    job = Job("full", "deepagents", HAIKU, "head", "", "", 1)
    path = tmp_path / FIRST_RUN[0]
    path.write_text(junit({"a": "P", "b": "F"})[:-20])
    counted: dict[str, list[int]] = {}
    tally(job, tmp_path, counted)
    assert counted == {f"deepagents {HAIKU} head": [0, 0, 0, 0]}
    assert f"not whole: {path}" in capsys.readouterr().out


def test_the_report_names_the_versions_that_lost_tasks() -> None:
    first = {"a x old": [1200, 2, 1, 1], "a x new": [100, 0, 0, 0]}
    text = "\n".join(
        lost_tasks([{"lost_tasks": first}, {"lost_tasks": {"b y old": [50, 0, 0, 0]}}])
    )
    assert "| a | x | old | 1,200 | 2 | 1 | 1 |" in text
    assert "The other versions had 150 runs, and none without a result." in text
    assert lost_tasks([{"lost_tasks": {"a x new": [100, 0, 0, 0]}}])[-1] == (
        "All versions had 100 runs, and none without a result."
    )


def test_a_lost_result_is_an_error(tmp_path: Path) -> None:
    path = tmp_path / "x.xml"
    path.write_text(junit({"a": "P", "b": "F", "c": "E"}))
    assert results(path, HAIKU) == {"evals::a": "P", "evals::b": "F", "evals::c": "E"}
    path.write_text("<testsuite>" + 2 * '<testcase classname="c" name="a"/>' + "</testsuite>")
    with pytest.raises(ValueError, match="twice"):
        results(path, HAIKU)


def test_the_model_is_not_a_part_of_the_task() -> None:
    assert short("x::t[openai:gpt-6-luna]", "gpt-6-luna") == "x::t[MODEL]"
    assert short("x::t[claude-haiku-5-5]", HAIKU) == "x::t[MODEL]"
