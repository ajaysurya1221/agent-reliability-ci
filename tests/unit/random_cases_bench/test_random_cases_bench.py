"""The replays of the rule that draws single cases must play what their page says."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from fractions import Fraction
from functools import cache
from itertools import pairwise, product
from pathlib import Path
from random import Random
from typing import Any

import pytest

from arci.change_random_cases import Drawn, RandomCasesRule, build_rule
from arci.schema import Verdict
from bench.random_cases import page, replay, settings
from bench.random_cases.counts import HEADER, Count, Counts, add, read, write
from bench.random_cases.settings import Failing, MadeUp, course
from bench.random_order import campaigns
from bench.random_order import counts as older_counts
from bench.random_order import replay as older
from bench.random_order.campaigns import (
    BLOCK,
    FRESH,
    LASTING,
    PASS,
    SECOND,
    STILL,
    SUITES,
    Cell,
    Ground,
    Suite,
    Truth,
)

SAME = ("miro", "miro-margin", "decafclaw", "decafclaw-margin", "made-up", "margin")
OLDER = {table: older.TABLES[table].cells() for table in SAME}
OUTAGES = {cell.name: cell for cell in settings.outage_cells()}
NEW = "Random cases"


def pairs(size: int, cases: int, chance: Random, start: int = 0) -> list[Drawn]:
    """Pairs in which every case has the same chance, with a fair coin for the order."""
    return [
        Drawn(start + n + 1, chance.randrange(cases), chance.random() < 0.5) for n in range(size)
    ]


# ---- the settings ------------------------------------------------------------------------------


@pytest.mark.parametrize("table", SAME)
def test_the_settings_are_those_of_the_older_page(table: str) -> None:
    mine = [(s.name, s.cases, s.margin) for s in replay.TABLES[table].settings()]
    assert mine == [(cell.name, cell.cases, cell.margin) for cell in OLDER[table]]

    def words(cell: Cell) -> tuple[str, ...]:
        return cell.name, cell.line, cell.group, cell.right

    assert list(map(words, page.cells(table))) == list(map(words, OLDER[table]))


def test_every_setting_has_a_name_of_its_own() -> None:
    names = [s.name for table in replay.TABLES.values() for s in table.settings()]
    assert len(names) == 171 + 19 + 473 + 34 + 48 + 42 + 12 + 84
    assert len(set(names)) == len(names)  # each name has its own draws


def test_the_page_knows_the_plan_of_the_replay() -> None:
    assert {name: table.runs for name, table in replay.TABLES.items()} == page.PLANNED
    assert tuple(replay.WAYS) == page.WAYS
    assert [(way.old_results, way.at_once) for way in replay.WAYS.values()] == [
        (1, 1),
        (10, 1),
        (1, 8),
    ]
    assert replay.ROUNDS == older.ROUNDS


def rounds_of(cell: Cell) -> tuple[Sequence[str], Sequence[str]]:
    """The recorded launches of a setting of the older page."""
    draw: Any = cell.draw
    return draw.args[:2] if cell.line.isdecimal() and " rounds," in cell.name else draw.args[0].args


@pytest.mark.parametrize("table", SAME[:4])
def test_the_recorded_launches_have_the_loss_that_the_setting_names(table: str) -> None:
    for cell in OLDER[table]:
        rates: list[Fraction] = []
        for launches in rounds_of(cell)[:2]:
            assert {len(launch) for launch in launches} == {cell.cases}
            passes = sum(launch.count("P") for launch in launches)
            rates.append(Fraction(passes, len(launches) * cell.cases))
        away = cell.margin - (rates[0] - rates[1])
        points = 5 if cell.line == "same" else int(cell.line)
        assert away == Fraction(points, 100) * {PASS: 1, BLOCK: -1, "": 0}[cell.right]


@pytest.mark.parametrize("table", ["miro", "decafclaw"])
def test_a_pair_has_the_results_of_recorded_launches(table: str) -> None:
    """In the record of miro both come from one round, and in the other one each on its own."""
    cell = OLDER[table][7]
    old, new = rounds_of(cell)[:2]
    results, chance, same = course(cell), Random(5), Random(5)
    assert results.cases == cell.cases
    for _ in range(300):
        (drawn,) = pairs(1, cell.cases, Random(3))
        at = same.randrange(len(old))
        other = at if table == "miro" else same.randrange(len(new))
        wanted = int(old[at][drawn.case] == "P"), int(new[other][drawn.case] == "P")
        assert results.group([drawn], chance) == [wanted]


def test_an_old_result_is_one_of_the_old_version() -> None:
    cell = next(cell for cell in OLDER["miro"] if cell.line == "10")
    old, _ = rounds_of(cell)[:2]
    results, chance = course(cell), Random(1)
    for case in range(0, cell.cases, 15):
        rate = sum(results.old(case, chance) for _ in range(2000)) / 2000
        assert rate == pytest.approx(sum(launch[case] == "P" for launch in old) / 40, abs=0.05)


def test_other_draws_are_refused() -> None:
    with pytest.raises(ValueError, match="no single runs"):
        course(older.TABLES["outages"].cells()[0])


# ---- made-up cases -----------------------------------------------------------------------------


@pytest.mark.parametrize("name", list(SUITES))
def test_the_loss_is_the_margin_in_all_moments_over_both_orders(name: str) -> None:
    truth, suite = campaigns.at_the_margin(name), SUITES[name]
    for first, second in product((-2.0, -0.6, 0.0, 0.6, 2.0), repeat=2):
        lost = 0.0
        for old, new in ((first, second), (second, first)):  # the moments of the two versions
            lost += sum(campaigns.chances(truth, 0, old)) - sum(campaigns.chances(truth, 1, new))
        assert lost / 2 / suite.cases == pytest.approx(float(suite.margin), abs=1e-12)


@pytest.mark.parametrize("at_once", [1, 8])
@pytest.mark.parametrize("ground", [STILL, SECOND, LASTING, FRESH])
def test_the_pairs_show_this_loss(ground: str, at_once: int) -> None:
    truth, chance = campaigns.at_the_margin("E"), Random(f"{ground} {at_once}")
    results = MadeUp(truth, campaigns.grounds(2.0)[ground])
    lost, size = 0, 40_000 // at_once
    for number in range(size):
        if number % 1000 == 0:
            results.start(chance)
        found = results.group(pairs(at_once, 12, chance), chance)
        lost += sum(old - new for old, new in filter(None, found))
    assert lost / size / at_once == pytest.approx(0.05, abs=0.01)


SURE = Truth(Suite(10, Fraction(1, 20), (0.5,) * 10), ((0.0, 0.0),) * 10)


def shown(kind: campaigns.Kind, at_once: int, groups: int, chance: Random) -> list[list[int]]:
    """The results of each group of runs, in the order of time. A strong moment decides them."""
    results = MadeUp(SURE, Ground(kind, 50.0))
    results.start(chance)
    steps: list[list[int]] = []
    for _ in range(groups):
        drawn = pairs(at_once, 10, chance)
        found = list(zip(drawn, filter(None, results.group(drawn, chance)), strict=True))
        steps.append([pair[0 if one.old_first else 1] for one, pair in found])
        steps.append([pair[1 if one.old_first else 0] for one, pair in found])
    return steps


@pytest.mark.parametrize("at_once", [1, 5])
def test_runs_that_start_together_have_the_same_moment(at_once: int) -> None:
    chance = Random(at_once)
    kinds: tuple[tuple[campaigns.Kind, float], ...]
    kinds = ("lasting", 0.1 * at_once / 10), ("fresh", 0.5)
    for kind, turns in kinds:
        steps = shown(kind, at_once, 4000, chance)
        assert all(len(set(step)) == 1 for step in steps)
        changed = sum(a[0] != b[0] for a, b in pairwise(steps)) / len(steps)
        assert changed == pytest.approx(turns, rel=0.2)


def test_the_second_run_of_a_pair_is_the_harder_one() -> None:
    steps = shown("second", 1, 1000, Random(1))
    assert not any(step[0] for step in steps[1::2])
    assert 400 < sum(step[0] for step in steps[::2]) < 600


def test_cases_that_always_give_the_same_result() -> None:
    results = MadeUp(campaigns.real_loss("B"), Ground("lasting", 2.0))
    chance = Random(1)
    results.start(chance)
    sure = SUITES["B"].cases - SUITES["B"].always_wrong
    for case in range(len(SUITES["B"].open), SUITES["B"].cases):
        wanted = int(case < sure)
        assert results.old(case, chance) == wanted
        assert results.group([Drawn(1, case, True)], chance) == [(wanted, wanted)]


# ---- kinds of suites ---------------------------------------------------------------------------


def test_the_kinds_are_what_their_names_say() -> None:
    cells = settings.kind_cells()
    assert [cell.right for cell in cells] == [PASS, BLOCK] * len(settings.KINDS)
    for cell in cells:
        results, chance = course(cell), Random(cell.name)
        assert (results.cases, cell.margin) == (50, Fraction(1, 10))
        rates = [sum(results.old(case, chance) for _ in range(300)) / 300 for case in range(50)]
        always, never = rates.count(1.0), rates.count(0.0)
        named = {
            word: int(number)
            for number, word in re.findall(r"(\d+) (always pass|always fail|can go)", cell.name)
        }
        assert always == named.get("always pass", 0)
        assert never == named.get("always fail", 0)
        assert 50 - always - never == named.get("can go", 0)
        if share := re.search(r"\((\d+)%\)", cell.name):
            open_ones = [rate for rate in rates if 0 < rate < 1]
            assert sum(open_ones) / len(open_ones) == pytest.approx(int(share[1]) / 100, abs=0.03)
        found = results.group([Drawn(1, case, True) for case in range(50)] * 200, chance)
        lost = sum(old - new for old, new in filter(None, found)) / len(found)
        assert lost == pytest.approx(0.2 if cell.right == BLOCK else 0.0, abs=0.02)
        assert f"loss {0.2 if cell.right == BLOCK else 0:.0%}" in cell.name


# ---- outages -----------------------------------------------------------------------------------

GOOD = Truth(Suite(10, Fraction(1, 20), ()), ())  # all cases always pass


def with_outage(failing: Failing, seed: int, size: int) -> list[tuple[int, int]]:
    results, chance = MadeUp(GOOD, Ground("still"), failing), Random(seed)
    results.start(chance)
    found = results.group(pairs(size, 10, chance), chance)
    return [pair for pair in found if pair is not None]


def test_an_outage_begins_in_the_first_hundred_pairs_and_stays() -> None:
    begins: set[int] = set()
    for seed in range(1500):
        found = with_outage(Failing(0.0), seed, 120)
        begin = found.index((0, 0))
        assert found == [(1, 1)] * begin + [(0, 0)] * (120 - begin)
        begins.add(begin)
    assert begins == set(range(settings.WITHIN)) == set(range(100))


def test_some_right_answers_can_still_come() -> None:
    late = with_outage(Failing(0.4), 1, 20_000)[100:]
    for side in (0, 1):
        assert sum(pair[side] for pair in late) / len(late) == pytest.approx(0.4, abs=0.015)
    one = with_outage(Failing(0.0, both=False), 1, 20_000)[100:]
    assert set(one) == {(0, 1), (1, 0)}
    assert sum(old for old, _ in one) / len(one) == pytest.approx(0.5, abs=0.015)


def test_each_outage_is_what_its_name_says() -> None:
    assert len(OUTAGES) == 7 * 2 * 6
    for what, failing in settings.OUTAGES.items():
        share = re.match(r"(\d+)% of the right answers still come$", what)
        works = {"no outage": None}.get(what, 0.0) if not share else int(share[1]) / 100
        assert (failing.working if failing else None) == works
        assert (failing is not None and not failing.both) == what.endswith("one run of each pair")
        for name, suite in SUITES.items():
            for right, loss in ((PASS, 0.0), (BLOCK, 2 * float(suite.margin))):
                cell = OUTAGES[f"{right}; {name}; {what}"]
                assert (cell.suite, cell.right, cell.failing) == (name, right, failing)
                assert cell.truth.loss() == pytest.approx(loss)


# ---- one campaign ------------------------------------------------------------------------------


def setting(table: str, name: str) -> replay.Setting:
    return next(s for s in replay.TABLES[table].settings() if s.name == name)


@pytest.mark.parametrize("way", list(replay.WAYS))
def test_the_rule_is_the_one_of_arci_with_the_cap_of_the_others(
    monkeypatch: pytest.MonkeyPatch, way: str
) -> None:
    made: list[RandomCasesRule] = []

    def seen(*args: Any, **named: Any) -> RandomCasesRule:
        made.append(build_rule(*args, **named))
        return made[-1]

    monkeypatch.setattr(replay, "build_rule", seen)
    one = setting("margin", f"margin; E; {STILL}; 0.0")
    chance = Random(1)
    ends = [replay.campaign(one, replay.WAYS[way], chance) for _ in range(8)]
    assert len({rule.draw_seed for rule in made}) == 8
    for rule in made:
        assert (rule.margin, len(rule.tasks)) == ("1/20", 12)
        assert rule.max_pairs == 40 * 12
        assert rule.pairs_at_once == replay.WAYS[way].at_once
        assert set(rule.old_runs) == {replay.WAYS[way].old_results}
    assert all(n == 480 for verdict, n in ends if verdict is Verdict.INCONCLUSIVE)
    assert Verdict.INCONCLUSIVE in [verdict for verdict, _ in ends]


def test_a_short_list_with_a_small_margin_cannot_get_a_pass_under_this_cap() -> None:
    """The README says so. ARCI would refuse this plan, and the replay plays it."""
    cell = next(
        cell for cell in OLDER["decafclaw"] if cell.name.startswith("b29df38f-luna undone, 3")
    )
    assert (cell.cases, cell.right) == (12, PASS)
    old = {f"case-{case:02}": (int(case < 9), 1) for case in range(12)}  # as many as usual there
    rule = build_rule("s", old, margin=str(cell.margin), max_pairs=40 * 12)
    with pytest.raises(ValueError, match="cannot establish PASS"):
        rule.check_plan()
    build_rule("s", old, margin=str(cell.margin)).check_plan()  # with the default it could


def test_a_dead_service_is_seen() -> None:
    dead = setting("outages", "PASS; C; nothing works any more")
    said = [replay.campaign(dead, replay.WAYS[NEW], Random(seed))[0].value for seed in range(12)]
    assert said.count("ERROR") >= 9


# ---- counts, parts and seeds -------------------------------------------------------------------


def test_counts_read_back_what_was_written(tmp_path: Path) -> None:
    found = {
        'a, "b"; 1': {"x": Count(5, 1, 2, 1, 70, 1100), "y": Count(5, 0, 0, 0, 9, 81)},
        "c": {"x": Count(5, 5, 0, 0, 50, 500)},
    }
    write(tmp_path / "new" / "one.csv", found)
    assert read(tmp_path / "new" / "one.csv") == found
    assert add([found, found])["c"]["x"] == Count(10, 10, 0, 0, 100, 1000)
    (tmp_path / "bad.csv").write_text(",".join(HEADER[:-1]) + "\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="other columns"):
        read(tmp_path / "bad.csv")


def test_the_seeds_are_fixed() -> None:
    one = setting("outages", "BLOCK; E; nothing works any more")
    assert replay.play(one, NEW, 0, 4) == replay.play(one, NEW, 0, 4)
    others = [replay.play(one, NEW, 1, 4), replay.play(one, "with 10 old results", 0, 4)]
    assert replay.play(one, NEW, 0, 4) not in others


@pytest.fixture
def few(monkeypatch: pytest.MonkeyPatch) -> str:
    """A table with two quick settings, three campaigns each, and two campaigns for each seed."""
    names = ["PASS; E; nothing works any more", "BLOCK; E; nothing works any more"]
    quick = [setting("outages", name) for name in names]
    monkeypatch.setitem(replay.TABLES, "outages", replay.Table(lambda: quick, 3))
    monkeypatch.setattr(replay, "TOGETHER", 2)
    return "outages"


def test_parts_make_the_same_table(
    few: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    whole = replay.play_part(few, 1, 1, 3)
    assert {count.campaigns for ways in whole.values() for count in ways.values()} == {3}
    for part in (1, 2, 3):
        if part == 3:
            with pytest.raises(SystemExit, match="not one complete run"):
                replay.join(tmp_path, few)
        replay.main(["play", few, "--part", f"{part}/3", "--out", str(tmp_path)])
    assert len(re.findall(r"outages, part \d of 3: \d+ campaigns", capsys.readouterr().out)) == 3
    assert replay.join(tmp_path, few) == whole
    replay.main(["play", few, "--part", "1/2", "--out", str(tmp_path)])
    with pytest.raises(SystemExit, match="not one complete run"):
        replay.join(tmp_path, few)


def test_parts_of_different_runs_do_not_fit(few: str, tmp_path: Path) -> None:
    for part, runs in (("1/2", "2"), ("2/2", "1")):
        replay.main(["play", few, "--part", part, "--runs", runs, "--out", str(tmp_path)])
    with pytest.raises(SystemExit, match="do not fit together"):
        replay.join(tmp_path, few)


def test_the_older_rules_play_the_kinds(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    cells = settings.kind_cells()[:2]
    monkeypatch.setattr(replay, "kind_cells", lambda: cells)
    replay.main(["play", "kinds-rounds", "--runs", "2", "--out", str(tmp_path)])
    found = older_counts.read(tmp_path / "kinds-rounds.csv")
    assert list(found) == [cell.name for cell in cells]
    assert [(count.passes, count.blocks) for count in found[cells[0].name]] == [(2, 0)] * 3
    assert [(count.passes, count.blocks) for count in found[cells[1].name]] == [(0, 2)] * 3


# ---- the numbers of the page -------------------------------------------------------------------


def row(name: str, group: str, cases: int, scores: Mapping[str, page.Score]) -> page.Row:
    return page.Row(name, cases, "", group, PASS, scores)


def test_the_cost_is_counted_alike_for_all_rules() -> None:
    """Ten rounds of a list with 20 cases are as many single runs as 200 pairs."""
    rounds = page.with_rounds(older_counts.Count(4, 1, 2, 40, 400))
    pairs = page.with_pairs(Count(4, 1, 2, 1, 800, 160_000), 20)
    assert rounds == page.Score(4, 1, 2, 0, 21.0, 0.0)
    assert pairs == page.Score(4, 1, 2, 1, 21.0, 0.0)
    one = row("", "", 20, {"a": rounds, "b": pairs})
    assert page.case_runs(one, rounds)[0] == 20 * (1 + 2 * 10)
    assert page.case_runs(one, pairs)[0] == 20 + 2 * 200
    # The noise: pairs of 100 and 300 have a variance of 10,000, so their mean one of 5,000.
    spread = page.with_pairs(Count(2, 0, 0, 0, 400, 100_000), 20)
    assert spread.variance == pytest.approx(5_000 * (2 / 20) ** 2)
    assert page.case_runs(one, spread) == pytest.approx((420, 4 * 5_000))


def test_the_shares_of_all_ends_make_one() -> None:
    score = page.Score(8, 1, 2, 3, 1.0, 0.0)
    assert [page.share(score, end)[0] for end in page.ENDS] == [3 / 8, 1 / 8, 2 / 8, 2 / 8]
    assert page.share(score, PASS)[1] == pytest.approx(1 / 8 * 7 / 8 / 8)


def test_the_means_are_over_the_settings_and_then_over_the_groups() -> None:
    def one(group: str, passes: int, cost: float) -> page.Row:
        return row("", group, 1, {"x": page.Score(100, passes, 0, 0, cost, 0.0)})

    rows = [one("a", 50, 10), one("a", 50, 20), one("b", 100, 30)]
    mean, error = page.average(rows, "x", page.right)
    assert mean == pytest.approx(0.75)
    # Two settings with a variance of 0.25 / 100 each, then two groups. The second has none.
    assert error == pytest.approx(2 * (2 * 0.0025 / 4 / 4) ** 0.5)
    assert page.average(rows, "x", page.lists) == pytest.approx((22.5, 0))


def test_how_often_chance_alone_goes_over_the_limit() -> None:
    assert page.chance_over(0.025, 1) == pytest.approx(0.025)
    assert page.chance_over(0.025, 60) == pytest.approx(1 - 0.975**60 - 60 * 0.025 * 0.975**59)
    # Exactly 1 of 40 is not over the limit, and 2 of 40 are.
    assert page.chance_over(0.01, 40) == pytest.approx(1 - 0.99**40 - 40 * 0.01 * 0.99**39)


def test_the_saving_is_against_the_cheapest_older_rule() -> None:
    costs = dict(zip(page.RULES, (9.0, 5.0, 7.0, 3.0, 2.0, 10.0), strict=True))
    one = row("", "", 50, {rule: page.Score(1, 1, 0, 0, c, 0.0) for rule, c in costs.items()})
    assert page.saving(one) == pytest.approx(3 / 5)
    assert page.saving(one, "8 pairs at a time") == pytest.approx(2)
    dear = row("", "", 50, {rule: page.Score(1, 1, 0, 0, 6.0, 0.0) for rule in page.RULES})
    assert page.fewer_runs([one, one, dear]) == (
        "Of the 3 lines, the new rule needs fewer runs than the standard rule in 2, than the "
        "case-history rule in 2 and than the random-order rule in 2. It is the cheapest of all in "
        "2, and in the other 1 it is not."
    )
    assert page.fewer_runs([one, one]).endswith("It is the cheapest of all in each of them.")


def test_a_long_bad_time_is_named_as_the_reason_for_errors() -> None:
    def errors(ground: str, count: int) -> page.Row:
        return row(
            ground, "", 50, {rule: page.Score(100, 0, 0, count, 1.0, 0.0) for rule in page.RULES}
        )

    lasting = errors(f"margin; A; {LASTING}; 2.0", 40)
    still = errors(f"margin; A; {STILL}; 0.0", 0)
    assert "120 came in the good and bad stretches that last" in page.highest_errors(
        [lasting, still]
    )
    assert "Of these" not in page.highest_errors([errors(f"margin; A; {STILL}; 0.0", 40), still])


# ---- the pages ---------------------------------------------------------------------------------


@cache
def results() -> tuple[page.Results, page.Rounds]:
    """The real ones. They are there only after the big run was joined."""
    rounds = older_counts.read(replay.RESULTS / f"{replay.ROUNDS_TABLE}.csv")
    return {name: read(replay.RESULTS / f"{name}.csv") for name in replay.TABLES}, rounds


def invented(campaigns: int) -> tuple[dict[str, dict[str, Counts]], page.Rounds]:
    """Counts that nobody played, to look at the words of the page only."""
    chance = Random(campaigns)
    found: dict[str, dict[str, Counts]] = {}
    for name, table in replay.TABLES.items():
        found[name] = {}
        for one in table.settings():
            ways: dict[str, Count] = {}
            for way in replay.WAYS:
                spent = [chance.randint(20, 40 * one.cases) for _ in range(campaigns)]
                squares = sum(n * n for n in spent)
                ways[way] = Count(campaigns, campaigns // 2, 1, 1, sum(spent), squares)
            found[name][one.name] = ways
    count = older_counts.Count(campaigns, campaigns, 0, 9 * campaigns, 100 * campaigns)
    return found, {cell.name: (count,) * 3 for cell in settings.kind_cells()}


def words(text: str) -> list[str]:
    return re.sub(r"\d[\d,.]*\d|\d", "#", " ".join(text.split())).split()


def test_a_small_run_is_called_so() -> None:
    small, large = invented(8), invented(1000)
    assert page.notice(*large) == []
    (warning,) = page.notice(*small)
    assert "come from a small run" in warning
    assert page.notice(large[0], small[1]) == [warning]
    assert page.notice(large[0] | {"outages": small[0]["outages"]}, large[1]) == [warning]
    for text in (page.tables(*small), page.with_numbers(f"{page.BEGIN}{page.END}", *small)):
        assert " ".join(page.wrapped(warning).split()) in " ".join(text.split())
    assert "small run" not in page.tables(*large)


def test_the_page_has_every_setting_and_plain_words() -> None:
    text = page.tables(*invented(8))
    assert [line for line in text.splitlines() if line.startswith("## ")] == [
        "## Table 1: recorded launches, and one verdict is right",
        "## Table 2: the margin exactly at the loss, and both verdicts are wrong",
        "## Table 3: made-up suites with a known loss",
        "## Table 4: where the new rule saves runs, and where it does not",
        "## Table 5: a service goes down and stays down",
    ]
    for name in (*SUITES, *settings.KINDS, *settings.OUTAGES, *page.RULES):
        assert f"| {name} |" in text
    assert all(len(line) <= 100 for line in text.splitlines() if not line.startswith("|"))
    assert "—" not in text
    assert "nan" not in text


def test_the_page_is_made_from_the_results() -> None:
    assert (replay.HERE / "TABLES.md").read_text("utf-8") == page.tables(*results())


def test_the_numbers_in_the_readme_are_those_of_the_tables() -> None:
    readme = (replay.HERE / "README.md").read_text("utf-8")
    assert readme == page.with_numbers(readme, *results())
    before, rest = readme.split(page.BEGIN)
    written, after = rest.split(page.END)
    tables = page.tables(*results())
    for pattern, least in ((r"\d+\.\d+%", 150), (r"(?<=\| )\d[\d,.]*(?= \|)", 100)):
        numbers = set(re.findall(pattern, written))
        assert len(numbers) > least
        assert numbers <= set(re.findall(pattern, tables)) | set(re.findall(r"[\d,.]+", tables))
    # Outside this part there is no other share than the limit, so nothing can get old there.
    assert set(re.findall(r"\d+(?:\.\d+)?%", before + after)) == {"2.5%"}


def test_the_sentences_of_the_pages_hold() -> None:
    """Most sentences about the results are made from the counts. These are not."""
    kinds = {(row.group, row.right): row for row in page.rows_of("kinds", *results())}
    names = list(settings.KINDS)
    for right in (PASS, BLOCK):  # it saves most where most cases always give the same result
        first, last = (
            [page.saving(kinds[name, right]) for name in half] for half in (names[:3], names[3:])
        )
        assert max(first) < min(last)
        for name in names[3:]:  # old results help if many cases can go either way
            row = kinds[name, right]
            assert page.saving(row, "with 10 old results") < page.saving(row)
    strong = [row for row in page.rows_of("margin", *results()) if page.strength(row) == "strong"]
    for ground in (SECOND, LASTING, FRESH):  # the standard rule goes far over the limit
        rows = page.of_line(strong, ground)
        assert page.average(rows, "Standard", page.saying(PASS))[0] > 5 * page.LIMIT


@pytest.mark.parametrize(
    ("table", "line"), [("miro", "10"), ("decafclaw", "10"), ("outages", "nothing works any more")]
)
def test_the_counts_of_a_setting_come_again(table: str, line: str) -> None:
    """The seeds, the draws and the rule are still those of the results."""
    saved = results()[0][table]
    if table == "outages":
        name = "BLOCK; E; nothing works any more"
    else:
        # The quickest setting of this line.
        name = min(
            (cell.name for cell in OLDER[table] if cell.line == line),
            key=lambda name: saved[name][NEW].pairs,
        )
    count = saved[name][NEW]
    parts = [
        {name: {NEW: replay.play(setting(table, name), NEW, seed, replay.TOGETHER)}}
        for seed in range(count.campaigns // replay.TOGETHER)
    ]
    assert add(parts)[name][NEW] == count


def test_the_commands_of_the_readme_name_every_table() -> None:
    readme = (replay.HERE / "README.md").read_text("utf-8")
    assert f"for table in {' '.join(replay.TABLES)}; do" in readme
    assert f"play {replay.ROUNDS_TABLE}" in readme
