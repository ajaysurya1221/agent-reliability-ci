"""The programs for the whole launches of another project must do what their plan says."""

from __future__ import annotations

import csv
import json
import threading
from collections.abc import Iterator, Mapping, Sequence
from fractions import Fraction
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from random import Random
from typing import Any

import pytest

from bench.case_history.miro import record, report
from bench.case_history.miro.report import Data, Played, Setting
from bench.case_history.replay import HISTORY, NONE, STANDARD, Cell, Ends, play
from bench.decafclaw_history.report import Run, exact_loss

MORE = "shared, with more shuffles"
QUIET = {"as a whole": 0.5, "shared": 0.5, "lasting": 0.5, MORE: 0.5}
VERSIONS = ("a", "b", "c", "d", "e", "f")


def made_up(shock: float = 0.0, lasts: int = 1, cases: int = 30, seed: int = 1) -> Data:
    """Two versions. A shock makes all cases of both better or worse, for some rounds in a row."""
    chance = Random(seed)
    drawn = [chance.choice((-shock, shock)) for _ in range(40 // lasts)]
    shocks = [one for one in drawn for _ in range(lasts)]
    rates = [chance.uniform(0.3, 0.7) for _ in range(cases)]
    return {
        version: {
            f"case {n:02}": "".join("P" if chance.random() < rate + s else "f" for s in shocks)
            for n, rate in enumerate(rates)
        }
        for version in ("old", "new")
    }


# ---- the campaigns -----------------------------------------------------------------------------

OLD, NEW = [f"old {n}" for n in range(40)], [f"new {n}" for n in range(40)]


def test_rounds_keep_both_launches_of_a_round_together() -> None:
    drawn = report.same_rounds(OLD, NEW, Random(1))
    assert len(drawn) == 40
    assert all(old[4:] == new[4:] for old, new in drawn)
    assert len(set(drawn)) < 40


def test_blocks_are_five_rounds_in_a_row_and_go_round() -> None:
    first: set[int] = set()
    for seed in range(60):
        drawn = [int(old[4:]) for old, _ in report.in_blocks(OLD, NEW, Random(seed))]
        assert len(drawn) == 40
        for start in range(0, 40, 5):
            assert drawn[start : start + 5] == [(drawn[start] + step) % 40 for step in range(5)]
        first |= set(drawn[::5])
    assert first == set(range(40))


def test_the_margins_are_exact_distances_from_the_recorded_loss() -> None:
    data = made_up()
    cells: list[Cell] = []

    def none(asked: Sequence[Cell]) -> list[Ends]:
        cells.extend(asked)
        return [{} for _ in asked]

    played = report.campaigns(data, none)
    run = Run(data["old"], data["new"])
    losses = {"": exact_loss(run), " swapped": -exact_loss(run)}
    for (setting, _), cell in zip(played, cells, strict=True):
        loss = losses[" swapped" if "swapped" in cell.name else ""]
        sign = {"PASS": 1, "BLOCK": -1, "": 0}[setting.right]
        assert cell.margin == loss + sign * Fraction(setting.distance, 100)
        assert Fraction(1, 100) <= cell.margin <= Fraction(30, 100)
        assert cell.runs == (100 if setting.right else 400)
        assert setting.way in cell.name
    ways = {(s.way, bool(s.right)) for s, _ in played}
    assert ("blocks", True) not in ways
    assert {way for way, right in ways if right} == {"rounds", "apart"}


# ---- the tables --------------------------------------------------------------------------------


def ends(rule_ends: Mapping[str, tuple[str, int]]) -> Ends:
    return {rule: [end] for rule, end in rule_ends.items()}


def test_the_mean_is_over_the_settings_and_then_over_the_pairs() -> None:
    right, wrong = {HISTORY: ("PASS", 6)}, {HISTORY: (NONE, 40)}
    played: Played = [
        (Setting(("a", "b"), "rounds", 2, "PASS"), ends(right)),
        (Setting(("a", "b"), "rounds", 2, "PASS"), ends(right)),
        (Setting(("a", "b"), "rounds", 2, "PASS"), ends(wrong)),
        (Setting(("a", "c"), "rounds", 2, "PASS"), ends(wrong)),
    ]
    assert report.right_share(HISTORY, played) == {("a", "b"): Fraction(2, 3), ("a", "c"): 0}


def test_the_interval_is_the_one_of_the_study() -> None:
    old, new = ("P" * 20 + "f" * 20, "P" * 40), ("P" * 10 + "f" * 30, "P" * 40)
    run = Run(dict(zip("xy", old, strict=True)), dict(zip("xy", new, strict=True)))
    loss = report.interval(run)
    # The launches have 100 or 50 percent, 20 and 20 of them against 10 and 30.
    half = 2.0227 * (50**2 * (0.25 + 0.1875) / 39) ** 0.5
    assert loss.mean == pytest.approx(12.5)
    assert (loss.low, loss.high) == pytest.approx((12.5 - half, 12.5 + half), abs=0.001)


def test_a_half_with_a_loss_of_exactly_the_margin_agrees_with_no_verdict() -> None:
    # 20 cases. In the first half the new version loses 3 of them, and in the second half one.
    old = {f"case {n:02}": "P" * 40 for n in range(20)}
    lost = {0: "f" * 40, 1: "f" * 20 + "P" * 20, 2: "f" * 20 + "P" * 20}
    new = {case: lost.get(n, "P" * 40) for n, case in enumerate(old)}
    lines = report.halves_table({"old": old, "new": new})
    first = next(line for line in lines if line.startswith("| 5 points | Case history"))
    # The second half has a loss of 5 points. Against it, the BLOCK of the first half is wrong. The
    # second half itself gives no verdict, and undone all is a gain, so both halves give PASS.
    assert first == "| 5 points | Case history, 20 rounds | 4 | 2 | 1 | 1 |"


def test_the_halves_need_all_rounds() -> None:
    short = {v: {c: x[:30] for c, x in grades.items()} for v, grades in made_up().items()}
    assert "all 40 rounds" in report.halves_table(short)[0]
    assert "Case history, 30 rounds" in report.order_table(short)[3]


# ---- do launches go up and down as a whole? ----------------------------------------------------


def test_the_tests_find_what_is_there(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(report, "SHUFFLES", 199)
    monkeypatch.setattr(report, "MORE_SHUFFLES", 299)

    def found(data: Data) -> list[bool]:
        return [test(data) <= 0.05 for test in report.TESTS.values()]

    assert found(made_up()) == [False, False, False, False]
    assert found(made_up(shock=0.2)) == [True, True, False, True]
    assert found(made_up(shock=0.2, lasts=5)) == [True, True, True, True]


def test_the_shuffles_keep_the_answers_of_each_case(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(report, "SHUFFLES", 50)
    monkeypatch.setattr(report, "MORE_SHUFFLES", 60)
    settled = {"old": {"x": "P" * 40, "y": "f" * 40}}
    # Nothing can be shuffled here, so all shuffles are as extreme as the launches.
    assert [test(settled) for test in report.TESTS.values()] == [1, 1, 1, 1]


def test_more_shuffles_begin_with_the_planned_ones(monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[int] = []

    def test(_: Data, shuffles: int = 0) -> float:
        asked.append(shuffles)
        return 0.5

    monkeypatch.setattr(report, "shared_test", test)
    assert report.more_shared_test({}) == 0.5
    assert (asked, report.SHUFFLES) == ([1_000_000], 10_000)


def test_the_noise_is_that_of_the_mean_over_the_pairs() -> None:
    def ends(right: int) -> Ends:
        return {HISTORY: [("PASS", 6)] * right + [(NONE, 40)] * (100 - right)}

    # The first pair has two settings, the second one has one.
    played: Played = [
        (Setting(("a", "b"), "rounds", 2, "PASS"), ends(50)),
        (Setting(("a", "b"), "rounds", 2, "PASS"), ends(20)),
        (Setting(("a", "c"), "rounds", 2, "PASS"), ends(10)),
    ]
    found = report.two_errors(played, lambda _, e: [v == "PASS" for v, _ in e[HISTORY]])
    first, second = (0.25 + 0.16) / 100 / 4, 0.09 / 100
    assert found == pytest.approx(2 * ((first + second) / 4) ** 0.5)


def test_rounds_in_a_row_are_compared_with_single_ones() -> None:
    flat = {"case": "P" * 40}
    # Every other launch fails: 5 in a row lose 2 or 3, and 5 single ones vary 5 times as much.
    assert report.tied({"a": flat, "b": {"case": "Pf" * 20}}, [("a", "b")]) == pytest.approx(0.2)
    # Ten good and ten bad rounds by turns vary more in a row.
    slow = {"case": ("P" * 10 + "f" * 10) * 2}
    assert report.tied({"a": flat, "b": slow}, [("a", "b")]) > 3
    assert report.tied({"a": flat, "b": flat}, [("a", "b")]) == 1


def test_the_page_says_what_right_and_wrong_mean() -> None:
    data = {"a": {"x": "PPPP", "y": "ffff"}, "b": {"x": "PPPf", "y": "PPPf"}}
    trials = {"first": {"x": "PPPf"}, "second": {"x": "ffff"}}
    said = report.without_a_tool(data, {"a": (0, 2), "b": (0, 1)}, trials)
    assert said.startswith("In 19% of the answers the model used no tool, and these are 50% of")
    assert "it was the right one in 77%." in said  # 10 of 13
    assert "it had to, and 75% of its answers were right" in said


# ---- how we read it ----------------------------------------------------------------------------


def played(
    wrong: Fraction = Fraction(1, 100),
    blocks: Fraction = Fraction(1, 100),
    standard: Fraction = Fraction(0),
    right: tuple[Fraction, Fraction] = (Fraction(1, 2), Fraction(3, 4)),
    versions: Sequence[str] = VERSIONS,
) -> Played:
    """All pairs of the versions, with these shares of wrong and of right verdicts."""

    def some(share: Fraction, verdict: str) -> list[tuple[str, int]]:
        hit = int(share * 400)
        return [(verdict, 9)] * hit + [(NONE, 40)] * (400 - hit)

    found: Played = []
    for place, a in enumerate(versions):
        for b in versions[place + 1 :]:
            for way in ("rounds", "apart", "blocks"):
                share = blocks if way == "blocks" else wrong
                each = {STANDARD: some(standard, "PASS"), HISTORY: some(share, "BLOCK")}
                found.append((Setting((a, b), way, 0, ""), each))
            each = {STANDARD: some(right[0], "PASS"), HISTORY: some(right[1], "PASS")}
            found.append((Setting((a, b), "rounds", 2, "PASS"), each))
    return found


def read(found: Played, versions: Sequence[str] = VERSIONS, **tests: float) -> list[str]:
    grades = made_up(shock=0.1)["old"]
    data: Data = dict.fromkeys(versions, grades)
    return report.readings(data, found, QUIET | {k.replace("_", " "): v for k, v in tests.items()})


def test_point_1_is_decided_by_the_mean_and_by_the_blocks() -> None:
    assert "Is it safe?** Yes" in read(played())[0]
    # Exactly 2.5% is still allowed.
    assert "Is it safe?** Yes" in read(played(wrong=Fraction(1, 40)))[0]
    assert "Is it safe?** No" in read(played(wrong=Fraction(11, 400)))[0]
    assert "only 6 pairs" in read(played(versions=VERSIONS[:4]), VERSIONS[:4])[0]
    over = "In blocks it is 5.00%, so there it is over the limit."
    assert over in read(played(blocks=Fraction(1, 20)))[0]
    assert over in read(played(blocks=Fraction(1, 20), versions=VERSIONS[:4]), VERSIONS[:4])[0]
    assert "over the limit" not in read(played(blocks=Fraction(1, 40)))[0]
    assert "Good and bad times lasted here" in read(played(), lasting=0.01)[0]
    assert "could not see good and bad times that last" in read(played(blocks=Fraction(1, 20)))[0]


def test_point_2_needs_a_lead_and_both_rules_within_their_limit() -> None:
    assert "Does it help?** Yes" in read(played())[1]
    assert "Does it help?** No." in read(played(right=(Fraction(3, 4), Fraction(3, 4))))[1]
    assert "A tie" in read(played(right=(Fraction(1), Fraction(1))))[1]
    high = Fraction(1, 20)
    assert "Not decided, because the standard rule gave" in read(played(standard=high))[1]
    assert "Not decided, because the case-history rule gave" in read(played(wrong=high))[1]
    both = read(played(wrong=high, standard=high))[1]
    assert "Not decided, because the standard rule and the case-history rule gave" in both
    assert "is 5.00%, and 0.00% with the standard rule" in read(played(wrong=high))[1]


def test_point_2_does_not_hang_on_one_version() -> None:
    found = [
        (setting, each if "a" in setting.pair else {**each, HISTORY: each[STANDARD]})
        for setting, each in played()
    ]
    said = read(found)[1]
    assert "Does it help?** No." in said
    assert "smallest without `a`, with 0.0 points" in said


def test_point_3_says_what_was_seen() -> None:
    data = made_up(shock=0.1)
    found = f"{report.spread(Run(data['old'], data['old']), data['old']):.2f}"
    assert (
        f"wanted?** Yes. Launches went up and down as a whole, with a spread of {found}"
        in (read(played(), as_a_whole=0.05)[2])
    )
    assert "wanted?** No" in read(played())[2]
    same, alike = "in the same rounds.", "in neighbouring rounds were alike."
    for tests, right in (
        ({"shared": 0.01, MORE: 0.01}, [True, False]),
        ({"lasting": 0.01}, [False, True]),
        ({"shared": 0.01, MORE: 0.01, "lasting": 0.01}, [True, True]),
    ):
        said = report.readings(data, played(versions=("old", "new")), QUIET | tests)[2]
        assert "Only in part" in said
        assert [same in said, alike in said] == right
        assert "on the other side" not in said


def test_the_exact_test_counts_and_not_the_planned_one() -> None:
    data = made_up(shock=0.1)
    for planned, exact, answer in ((0.049, 0.055, "No."), (0.051, 0.045, "Only in part.")):
        tests = QUIET | {"shared": planned, MORE: exact}
        safe, _, tested = report.readings(data, played(versions=("old", "new")), tests)
        assert f"wanted?** {answer}" in tested
        assert "the shared test is on the other side of its limit of 5%" in tested
        assert "after we had seen the first number" in tested
        assert "hardly went up" not in safe  # one pair is not enough for a yes


def test_a_yes_says_for_which_launches_it_holds() -> None:
    limited = "Yes, for launches like these, which hardly went up or down as a whole."
    assert limited in read(played())[0]
    for name in QUIET:
        tests = {name.replace(" ", "_"): 0.01}
        said = read(played(), VERSIONS, **tests)[0]
        assert (limited in said) == (name == "shared")
        assert "Is it safe?** Yes" in said


def test_the_lead_is_shown_for_the_real_changes_and_far_away() -> None:
    names = [*report.CHANGES["B"], "other"]
    found = played(versions=names)
    far = [
        (Setting(s.pair, "rounds", 10, "PASS"), {STANDARD: [("PASS", 2)], HISTORY: [("PASS", 6)]})
        for s, _ in found
        if s.distance == 2
    ]
    # 3 points away the standard rule is right in 9 of 10, for the real change only.
    some, others = [("PASS", 2)] * 9 + [(NONE, 40)], [(NONE, 40)] * 10
    wider = [
        (
            Setting(s.pair, "rounds", 3, "PASS"),
            {STANDARD: some if s.pair == report.CHANGES["B"] else others, HISTORY: some},
        )
        for s, _ in far
    ]
    said = read(found + wider + far, names)[1]
    assert (
        "played here (B), the lead is 25.0 points, and 0.0 points if the margin is 3 points away."
    ) in said
    assert "needed 13.0 launches on average and the standard rule 5.0" in said
    assert "real changes" not in read(played())[1]


def test_the_page_has_every_table(monkeypatch: pytest.MonkeyPatch) -> None:
    for name, number in {"RUNS": 1, "HARD_RUNS": 1, "SHUFFLES": 19, "MORE_SHUFFLES": 29}.items():
        monkeypatch.setattr(report, name, number)
    data: Data = dict(zip(("3d33e09", "d806f12"), made_up().values(), strict=True))
    missing = {"3d33e09": (1, 20), "d806f12": (0, 30)}
    tests = {name: test(data) for name, test in report.TESTS.items()}
    page = report.page(data, data, missing, lambda cells: list(map(play, cells)), tests)
    assert page.count("\n## ") == 7
    assert "| A | `3d33e09` | `d806f12` |" in page
    assert " | 1 | 20 |\n" in page
    assert all(len(line) <= 100 for line in page.splitlines() if not line.startswith("|"))


# ---- the recorder ------------------------------------------------------------------------------


def test_every_even_round_has_the_reverse_order() -> None:
    for number in range(1, 40, 2):
        first = record.order(number, VERSIONS)
        assert sorted(first) == list(VERSIONS)
        assert record.order(number + 1, VERSIONS) == first[::-1]
    assert len({tuple(record.order(number, VERSIONS)) for number in range(1, 40, 2)}) > 15


class Model(BaseHTTPRequestHandler):
    """Picks all tools in order, but none if asked for "none". For "down" its answer is broken."""

    seen: list[dict[str, Any]]

    def do_POST(self) -> None:
        asked = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.seen.append(asked)
        question = asked["messages"][0]["content"]
        content: list[dict[str, str]] = [{"type": "thinking", "thinking": ""}]
        if "none" not in question:
            content += [{"type": "tool_use", "name": tool["name"]} for tool in asked["tools"]]
        reply = {"content": content, "stop_reason": "end_turn", "model": "m", "usage": {}}
        body = b"{}" if "down" in question else json.dumps(reply).encode()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None: ...


class Server(HTTPServer):
    request_queue_size = 128  # with the usual 5, some of the 20 calls at once wait for seconds


@pytest.fixture
def url(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    monkeypatch.setattr(record.time, "sleep", abs)  # no waiting
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setattr(Model, "seen", [], raising=False)
    server = Server(("127.0.0.1", 0), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


TOOLS = [{"name": "one", "description": "1"}, {"name": "two", "description": "2"}]


def test_the_files_count_missing_answers_as_fails(
    tmp_path: Path, url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked = {f"c{n:02}": ("a question", "one") for n in range(37)} | {
        "x wrong": ("a question", "two"),
        "y none": ("none", "one"),
        "z down": ("down", "one"),
    }
    monkeypatch.setattr(record, "cases", {tmp_path: asked}.get)
    (tmp_path / "texts").mkdir()
    for version in "vw":
        (tmp_path / "texts" / f"{version}.json").write_text(json.dumps(TOOLS))
    record.run(tmp_path, tmp_path, url, 2, ["v", "w"])
    record.write(tmp_path, tmp_path)

    grades = report.read(tmp_path / "launches.csv")
    assert list(grades) == ["v", "w"]
    assert {case for case, letters in grades["v"].items() if letters == "PP"} == set(
        list(asked)[:37]
    )
    assert {case for case, letters in grades["v"].items() if letters == "ff"} == set(
        list(asked)[37:]
    )
    assert report.read_missing(tmp_path / "times.csv") == {"v": (2, 2), "w": (2, 2)}
    sent = Model.seen[0]
    assert (sent["model"], sent["tool_choice"]) == ("claude-haiku-5-5", {"type": "auto"})
    assert "thinking" not in sent
    assert sent["system"][0]["text"] == record.SYSTEM
    assert [tool["description"] for tool in sent["tools"]] == ["1", "2"]

    # Complete rounds are kept, and other settings are refused.
    calls = len(Model.seen)
    record.run(tmp_path, tmp_path, url, 2, ["v", "w"])
    assert len(Model.seen) == calls
    monkeypatch.setattr(record, "LONGEST", 1)
    with pytest.raises(SystemExit, match="other settings"):
        record.run(tmp_path, tmp_path, url, 2, ["v", "w"])


def test_the_recorder_stops_if_the_service_is_down(url: str) -> None:
    asked = {"a": ("fine", "one"), "b": ("down", "one")}
    with pytest.raises(SystemExit, match=r"never came|no answer"):
        record.launch(url, TOOLS, asked, Random(1))


# ---- the recorded launches ---------------------------------------------------------------------


def test_the_trial_runs_are_as_the_plan_says() -> None:
    trials = report.read(report.HERE / "trials.csv")
    shares = {
        name: (
            round(sum(x.count("f") for x in grades.values()) / 10.7, 1),
            sum(len(set(x)) > 1 for x in grades.values()),
        )
        for name, grades in trials.items()
    }
    assert shares == {"first trial run": (8.9, 2), "second trial run": (39.9, 45)}


def test_the_table_of_the_changes_is_the_one_of_the_plan() -> None:
    plan = (report.HERE / "PLAN.md").read_text(encoding="utf-8")
    for name, (old, new) in report.CHANGES.items():
        assert f"| {name} | `{old}` | `{new}` |" in plan


def test_the_csv_files_have_no_other_letters() -> None:
    with (report.HERE / "trials.csv").open(encoding="utf-8", newline="") as lines:
        for row in csv.DictReader(lines):
            assert set("".join(v for k, v in row.items() if k != "case")) <= set("Pf")


def test_the_main_run_is_complete() -> None:
    data = report.read(report.HERE / "launches.csv")
    missing = report.read_missing(report.HERE / "times.csv")
    versions = [version for change in report.CHANGES.values() for version in change]
    assert list(data) == versions
    assert set(missing) == set(versions)
    assert {len(grades) for grades in data.values()} == {106}
    assert {len(letters) for grades in data.values() for letters in grades.values()} == {40}
    assert set("".join(x for grades in data.values() for x in grades.values())) == set("Pf")
    for version, grades in data.items():
        never, none = missing[version]
        assert never + none <= sum(letters.count("f") for letters in grades.values())


def test_the_tables_that_need_no_draws_are_those_of_the_page() -> None:
    page = (report.HERE / "TABLES.md").read_text(encoding="utf-8")
    data = report.read(report.HERE / "launches.csv")
    missing = report.read_missing(report.HERE / "times.csv")
    for table in (
        report.changes_table(data),
        report.order_table(data),
        report.halves_table(data),
        report.launches_table(data, missing)[:10],
        report.launches_table(report.read(report.HERE / "trials.csv"))[:4],
    ):
        assert "\n".join(table) in page


def test_the_page_names_the_smallest_lead() -> None:
    """The first row of table 1 and the second point must tell the same story."""
    page = (report.HERE / "TABLES.md").read_text(encoding="utf-8")
    row = next(line for line in page.splitlines() if line.startswith("| rounds | 2 points from"))
    standard, history = (cell.split()[0] for cell in row.split("|")[4:6])
    point = " ".join(page.split("2. **Does it help?**")[1].split("3. **")[0].split())
    assert f"the right verdict came in {history} of the campaigns" in point
    assert f"with the standard rule in {standard}" in point


def test_each_way_of_drawing_is_the_one_it_is_called() -> None:
    def coded(right: str, wrong: str) -> dict[str, str]:
        """Six cases that say the number of the round, so that every launch is another one."""
        return {
            f"case {bit}": "".join(right if n >> bit & 1 else wrong for n in range(40))
            for bit in range(6)
        }

    run = Run(coded("P", "f"), coded("f", "P"))
    old, new = run.rounds(run.old), run.rounds(run.new)
    same: dict[str, bool] = {}
    in_a_row: dict[str, bool] = {}
    for way in report.WAYS:
        rounds = report.cell("x", run, way, Fraction(1, 20), 1).draw(Random(1))
        places = [(old.index(before), new.index(after)) for before, after in rounds]
        same[way] = all(before == after for before, after in places)
        in_a_row[way] = all(
            places[n + 1][0] == (places[n][0] + 1) % 40 for n in range(39) if n % 5 < 4
        )
    assert same == {"rounds": True, "apart": False, "blocks": True}
    assert in_a_row == {"rounds": False, "apart": False, "blocks": True}


def test_the_first_two_tables_show_the_means_and_their_noise() -> None:
    def ends(right: int, verdict: str, rounds: int) -> Ends:
        some = [(verdict, rounds)] * right + [(NONE, 40)] * (100 - right)
        return dict.fromkeys(report.RULES, some)

    one, two = ("a", "b"), ("a", "c")
    lines = report.right_table(
        [
            (Setting(one, "rounds", 2, "PASS"), ends(50, "PASS", 6)),
            (Setting(one, "rounds", 2, "BLOCK"), ends(100, "BLOCK", 10)),
            (Setting(two, "rounds", 2, "PASS"), ends(25, "PASS", 6)),
            (Setting(two, "apart", 2, "PASS"), ends(100, "PASS", 6)),
        ]
    )
    # Pair one has 50% and 100%, with 47 and 21 launches. Pair two has 25%, with 64.
    assert lines[2:6] == [
        "| rounds | 2 points from the loss | 2 |" + " 50.0% (49.0) |" * 3,
        "| rounds | 2 points above it, so PASS is right | 2 |" + " 37.5% (55.5) |" * 3,
        "| rounds | 2 points below it, so BLOCK is right | 1 |" + " 100.0% (21.0) |" * 3,
        "| apart | 2 points from the loss | 1 |" + " 100.0% (13.0) |" * 3,
    ]
    # The highest noise is in the second row: (0.25 + 0.1875) / 100, and 68 launches in between.
    share = 2 * ((0.25 + 0.1875) / 100) ** 0.5 / 2
    assert f"at most {100 * share:.1f} points and {68 * share:.1f} launches" in lines[-1]

    lines = report.wrong_table(
        [
            (Setting(one, "rounds", 0, ""), ends(1, "PASS", 6)),
            (Setting(one, "rounds", 0, ""), ends(2, "BLOCK", 6)),
            (Setting(two, "rounds", 0, ""), ends(4, "BLOCK", 6)),
        ]
    )
    assert lines[2].endswith("| 2 | 0.25% | 0.5% (a and b) | 2.50% | 4.0% (a and c) |")
    error = 100 * ((0.02 * 0.98 / 4 + 0.04 * 0.96) / 100) ** 0.5
    assert f"at most {error:.2f} points." in lines[-1]
    assert "A single row at the limit of 2.5% has about 1.6" in lines[-1]
    clean = report.wrong_table([(Setting(one, "blocks", 0, ""), ends(0, "PASS", 6))])
    assert clean[2] == "| blocks | Standard, 40 rounds | 1 | 0.00% | 0.0% | 0.00% | 0.0% |"


@pytest.mark.parametrize("verdict", ["PASS", "BLOCK"])
@pytest.mark.parametrize("way", report.WAYS)
def test_each_wrong_verdict_counts_in_each_way(way: str, verdict: str) -> None:
    def said(rule: str) -> list[str]:
        bad = [(verdict, 9)] * 20 + [(NONE, 40)] * 380
        return read(
            [
                (s, {**e, rule: bad} if s.way == way and not s.distance else e)
                for s, e in played(wrong=Fraction(0), blocks=Fraction(0))
            ]
        )

    safe, helps, _ = said(HISTORY)
    assert ("Is it safe?** No. The highest mean" in safe) == (way != "blocks")
    assert ("over the limit" in safe) == (way == "blocks")
    assert ("Not decided" in helps) == (way == "rounds")
    assert ("Not decided" in said(STANDARD)[1]) == (way == "rounds")


def test_the_number_of_shuffles_is_the_one_asked_for(monkeypatch: pytest.MonkeyPatch) -> None:
    # Nearly no shuffle is as extreme as this, so the share shows how many there were.
    data = {v: {"x": "P" * 20 + "f" * 20} for v in ("old", "new")}
    monkeypatch.setattr(report, "SHUFFLES", 3)
    monkeypatch.setattr(report, "MORE_SHUFFLES", 9)
    assert (report.shared_test(data), report.more_shared_test(data)) == (1 / 4, 1 / 10)


def test_the_lead_of_the_real_changes_is_not_that_of_all_pairs() -> None:
    names = [*report.CHANGES["B"], "other"]
    found = [
        (s, e if s.distance == 0 or s.pair == report.CHANGES["B"] else {**e, HISTORY: e[STANDARD]})
        for s, e in played(versions=names)
    ]
    said = read(found, names)[1]
    assert "the right verdict came in 58.3% of the campaigns" in said
    assert "played here (B), the lead is 25.0 points" in said


def test_a_tie_needs_both_rules() -> None:
    assert "Does it help?** Yes" in read(played(right=(Fraction(1, 2), Fraction(1))))[1]


def test_blocks_are_compared_for_the_pairs_of_table_2() -> None:
    flat, fast = {"case": "P" * 40}, {"case": "Pf" * 20}
    slow = {"case": ("P" * 10 + "f" * 10) * 2}
    for other, words in ((fast, "vary 80% less than"), (slow, "% more than")):
        data: Data = {"old": flat, "new": other, "third": slow if other is fast else fast}
        assert words in report.readings(data, played(versions=("old", "new")), QUIET)[0]


def test_the_page_has_the_other_numbers_that_need_no_draws() -> None:
    page = " ".join((report.HERE / "TABLES.md").read_text(encoding="utf-8").split())
    data = report.read(report.HERE / "launches.csv")
    missing = report.read_missing(report.HERE / "times.csv")
    trials = report.read(report.HERE / "trials.csv")
    assert report.without_a_tool(data, missing, trials) in page
    pairs = [
        (old, new)
        for old, new in report.combinations(data, 2)
        if report.allowed(abs(exact_loss(Run(data[old], data[new]))))
    ]
    assert f"vary {1 - report.tied(data, pairs):.0%} less than 5 single ones" in page
    assert f"{report.shared_test(data):.4f} (shared)" in page


def test_the_page_comes_also_if_table_2_is_empty() -> None:
    grades = {"x": "Pf" * 20, "y": "P" * 40}
    data: Data = {"old": grades, "new": grades}  # no loss, so the margin would be 0
    missing = {"old": (0, 0), "new": (0, 0)}

    def quick(cells: Sequence[Cell]) -> list[Ends]:
        return [{rule: [("PASS", 6)] for rule in report.RULES} for _ in cells]

    assert "table 2 has only 0 pairs" in report.page(data, data, missing, quick, QUIET)


def test_an_interrupted_round_is_recorded_again(
    tmp_path: Path, url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(record, "cases", {tmp_path: {"a": ("fine", "one")}}.get)
    (tmp_path / "texts").mkdir()
    (tmp_path / "texts" / "v.json").write_text(json.dumps(TOOLS))
    (tmp_path / "launches" / "01.part").mkdir(parents=True)
    record.run(tmp_path, tmp_path, url, 1, ["v"])
    kept, done = sorted((tmp_path / "launches").iterdir(), key=lambda p: p.name == "01")
    assert (kept.name.split("-")[0], done.name) == ("01.broken", "01")
    assert [p.name for p in done.iterdir()] == ["v.json"]


def test_a_service_that_fails_is_asked_again(url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    codes = [529, 500, 401]
    real = Model.do_POST

    def fails(self: Model) -> None:
        if codes and codes[0] != 401:
            self.rfile.read(int(self.headers["Content-Length"]))
            self.send_error(codes.pop(0))
        elif codes and "key" in self.path:
            self.send_error(401)
        else:
            real(self)

    monkeypatch.setattr(Model, "do_POST", fails)
    answer = record.ask(url, record.request(TOOLS, "x"))
    assert (answer["tool"], [said[:3] for said in answer["trouble"]]) == ("one", ["529", "500"])
    with pytest.raises(SystemExit, match="stopped: 401"):
        record.ask(f"{url}/key", record.request(TOOLS, "x"))


def test_a_question_that_comes_twice_counts_once(monkeypatch: pytest.MonkeyPatch) -> None:
    files = {
        "tool_selection": {"tests": [{"id": "a", "prompt": "Do it", "expected_tool": "miro_x"}]},
        "confusion_pairs": {
            "pairs": [
                {
                    "tools": ["miro_x", "miro_y"],
                    "tests": [
                        {"prompt": "do it", "expected_tool": "miro_x"},
                        {"prompt": "do it", "expected_tool": "miro_y"},
                    ],
                }
            ]
        },
    }

    def git(_: Path, *args: str) -> str:
        return json.dumps(files[Path(args[-1]).stem])

    monkeypatch.setattr(record, "git", git)
    assert record.cases(Path()) == {"a": ("Do it", "miro_x"), "x or y 2": ("do it", "miro_y")}
