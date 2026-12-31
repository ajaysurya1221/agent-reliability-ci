"""The recorder of the live test, practised with a stand-in for the model on this machine."""

from __future__ import annotations

import json
import math
import os
import signal
import socket
import subprocess
import sys
import threading
import time
from collections import Counter
from collections.abc import Callable, Generator, Iterator
from contextlib import contextmanager
from pathlib import Path
from random import Random
from types import SimpleNamespace
from typing import Any

import pytest

from bench.case_history.miro import record as miro
from bench.random_order.live import design, record, stand_in
from bench.random_order.live.stand_in import StandIn, no_trouble

KEY = "sk-stand-in-0123456789"
SIZE, SHORT = 6, 8  # cases for each launch and rounds, for tests of a few seconds
ALL = 2 * 2 * SHORT * SIZE  # the calls of two short tracks
WORSE = design.COMMANDS[1]
Program = subprocess.Popen[bytes]


def two_tracks(names: list[str]) -> list[design.Track]:
    return design.tracks(names, 2, SIZE)


def no_tracks(_: list[str]) -> list[design.Track]:
    return []


def only_tracks(patch: pytest.MonkeyPatch) -> None:
    patch.setattr(record, "ROUNDS", SHORT)
    patch.setattr(record, "tracks", two_tracks)
    patch.setattr(record, "COMMANDS", ())


def only_worse(patch: pytest.MonkeyPatch) -> None:
    """One run of the command. ARCI and each of its launches are programs of their own."""
    patch.setattr(record, "ROUNDS", SHORT)
    patch.setattr(record, "tracks", no_tracks)
    patch.setattr(record, "COMMANDS", (WORSE,))


@pytest.fixture
def folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A folder with made-up texts and a plan for two short tracks."""

    def cases(_: Path) -> miro.Cases:
        return {name: (f"Please do {name}", "right") for name in design.case_names()}

    def unchecked(_: record.RandomOrderRule) -> None:
        """So few rounds could not give a verdict, and this is no question here."""

    monkeypatch.setenv("ANTHROPIC_API_KEY", KEY)
    for name in ("http_proxy", "https_proxy", "all_proxy"):  # nothing may leave this machine
        monkeypatch.delenv(name, raising=False)
        monkeypatch.delenv(name.upper(), raising=False)
    monkeypatch.setattr(miro, "cases", cases)
    monkeypatch.setattr(record, "tracks", two_tracks)
    monkeypatch.setattr(record, "ROUNDS", SHORT)
    monkeypatch.setattr(record.RandomOrderRule, "check_plan", unchecked)
    (tmp_path / "texts").mkdir()
    for version in record.versions():
        tools = [{"name": n, "description": f"{n} of {version}"} for n in ("right", "wrong")]
        (tmp_path / "texts" / f"{version}.json").write_text(json.dumps(tools), encoding="utf-8")
    record.draw(tmp_path, tmp_path)
    return tmp_path


@contextmanager
def listening(
    folder: Path, trouble: Callable[[int], str | None] | None = None, wait: float = 0.0
) -> Generator[StandIn]:
    with StandIn(folder, trouble=trouble, wait=wait) as server:
        thread = threading.Thread(target=server.serve_forever, args=(0.05,))
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()


@pytest.fixture
def signals() -> Iterator[None]:
    """`run` listens to signals. Afterwards, this process has its own answers back."""
    all_of_them = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)
    kept = [(one, signal.getsignal(one)) for one in all_of_them]
    signal.signal(signal.SIGHUP, signal.SIG_DFL)  # in case that the tests run under nohup
    yield
    for one, handler in kept:
        signal.signal(one, handler)


def plan_again(folder: Path) -> None:
    (folder / "plan.json").write_text(json.dumps(record.settings(folder)), encoding="utf-8")


@pytest.fixture
def no_commands(folder: Path, signals: None, monkeypatch: pytest.MonkeyPatch) -> None:
    only_tracks(monkeypatch)
    plan_again(folder)


@pytest.fixture
def one_command(folder: Path, signals: None, monkeypatch: pytest.MonkeyPatch) -> None:
    only_worse(monkeypatch)
    plan_again(folder)


def lines(folder: Path) -> list[dict[str, Any]]:
    text = (folder / "calls.jsonl").read_text(encoding="utf-8")
    return [json.loads(line) for line in text[: text.rfind("\n") + 1].splitlines()]


def paid(folder: Path) -> Counter[str]:
    """How often each call was answered and paid."""
    return Counter(line["reply"] for line in lines(folder) if "tool" in line)


def dear(folder: Path) -> int:
    """How many calls paid for the texts of the tools."""
    return sum(line["tokens"]["kept"] > 0 for line in lines(folder) if "tool" in line)


def knows_the_texts(server: StandIn) -> None:
    """As if somebody had used them just before."""
    server.used = {(version, False): time.time() for version in record.versions()}


def bill(server: StandIn) -> float:
    """What the service would want, from its public prices for a million tokens."""
    asked = server.tokens
    price = {
        "input_tokens": 0.10,
        "cache_creation_input_tokens": 0.125,
        "cache_read_input_tokens": 0.01,
        "output_tokens": 0.50,
    }
    return sum(price[name] * asked[name] for name in price) / 1e6


def dollars(folder: Path) -> float:
    return record.Ledger(folder / "calls.jsonl", 0.0).dollars()


def nothing_forgotten(folder: Path, server: StandIn) -> bool:
    """The ledger never says less than what the service would want."""
    return dollars(folder) > bill(server) - 1e-9


def result(folder: Path) -> dict[str, Any]:
    """What run.json says after `write`."""
    record.write(folder, folder / "result")
    return json.loads((folder / "result" / "run.json").read_text(encoding="utf-8"))


def no_key_in(folder: Path) -> bool:
    return not any(KEY[:8].encode() in f.read_bytes() for f in folder.rglob("*") if f.is_file())


# ---- the plan ----------------------------------------------------------------------------------


def test_every_track_has_its_own_fresh_order(folder: Path) -> None:
    rules = [
        record.load_rule(folder, track.name) for track in record.tracks([*design.case_names()])
    ]
    assert len({rule.order_seed for rule in rules}) == len(rules) == 2
    assert rules[0].tasks[-1] == design.planted_name(1)
    with pytest.raises(SystemExit, match="already has a plan"):
        record.draw(folder, folder)


@pytest.mark.usefixtures("no_commands")
def test_nothing_runs_if_the_plan_was_changed(folder: Path) -> None:
    path = folder / "rules" / "T01.yaml"
    before = path.read_text(encoding="utf-8")
    after = before.replace(f"margin: {design.readings()[0].margin}\n", "margin: 1/9\n")
    assert after != before
    path.write_text(after, encoding="utf-8")
    with listening(folder) as server:
        with pytest.raises(SystemExit, match="other settings"):
            record.run(folder, server.url, 1.0, 1)
        assert server.calls == 0


@pytest.mark.usefixtures("no_commands")
def test_nothing_runs_if_a_mark_was_changed(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    changed = {**design.fixed(), "marks": {"wrong": "1/2"}}
    monkeypatch.setattr(record, "fixed", lambda: changed)
    with listening(folder) as server:
        with pytest.raises(SystemExit, match="other settings"):
            record.run(folder, server.url, 1.0, 1)
        assert server.calls == 0


@pytest.mark.usefixtures("no_commands")
def test_a_changed_program_is_named_and_a_changed_rule_stops_the_test(
    folder: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def change(name: str) -> None:
        found: dict[str, Any] = design.fixed()
        assert name in found["files"]
        found["files"][name] = "0" * 64
        monkeypatch.setattr(record, "fixed", lambda: found)

    with listening(folder) as server:
        change("src/arci/random_order_bets.py")
        assert record.run(folder, server.url, 5.0, 2) == 3
        assert server.calls == 0
        assert "random_order_bets.py changed since the plan, so" in capsys.readouterr().out
        change("bench/random_order/live/design.py")  # it holds the marks
        assert record.run(folder, server.url, 5.0, 2) == 3
        assert server.calls == 0
        change("bench/random_order/live/record.py")
        assert record.run(folder, server.url, 5.0, 2) == 0
        said = "changed since the plan: bench/random_order/live/record.py\n"
        assert said in capsys.readouterr().out


def test_the_calls_are_those_of_the_older_test(folder: Path) -> None:
    """Byte for byte. In an easy launch, one setting is another one."""
    tools = json.loads((folder / "texts" / f"{design.VERSION}.json").read_text(encoding="utf-8"))
    older = miro.request(tools, "What now?")
    assert record.request(tools, "What now?", False) == older
    easy = older.replace(b'"tool_choice": {"type": "auto"}', b'"tool_choice": {"type": "any"}')
    assert record.request(tools, "What now?", True) == easy != older


# ---- the key, the address and the limit --------------------------------------------------------


def test_the_key_goes_only_over_https_or_to_this_machine(folder: Path) -> None:
    for url in ("http://api.example.com", "http://localhost:80@api.example.com", "ftp://localhost"):
        with pytest.raises(SystemExit, match="use https"):
            record.Caller(folder, url, 1.0)
    record.Caller(folder, "https://api.example.com", 1.0)


@pytest.mark.usefixtures("no_commands")
def test_a_line_end_after_the_key_does_no_harm(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Files with Windows line ends have one. Python then puts the key into the text of an error."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", f" {KEY}\r\n")
    monkeypatch.setattr(record, "PAUSE", 0.0)
    with listening(folder) as server:
        assert record.run(folder, server.url, 5.0, 2) == 0
        assert server.keys == {KEY}
    assert no_key_in(folder)


@pytest.mark.usefixtures("no_commands")
@pytest.mark.parametrize("key", [None, "", " \n", "two words", "zwei\r\nlines", "schlüssel", 'a"b'])
def test_without_a_good_key_it_stops_with_one_sentence(
    folder: Path, key: str | None, monkeypatch: pytest.MonkeyPatch
) -> None:
    if key is None:
        monkeypatch.delenv("ANTHROPIC_API_KEY")
    else:
        monkeypatch.setenv("ANTHROPIC_API_KEY", key)
    with pytest.raises(SystemExit) as stopped:
        record.run(folder, "http://127.0.0.1:9", 5.0, 2)
    empty = not (key or "").strip()
    why = "is not set" if empty else "has characters that do not belong in a key"
    assert stopped.value.code == f"stopped: ANTHROPIC_API_KEY {why}"
    assert not (folder / "calls.jsonl").exists()


@pytest.mark.usefixtures("no_commands")
@pytest.mark.parametrize("limit", [math.nan, math.inf, 0.0, -1.0])
def test_the_limit_is_a_real_sum(folder: Path, limit: float) -> None:
    with listening(folder) as server:
        with pytest.raises(SystemExit, match="limit"):
            record.run(folder, server.url, limit, 2)
        assert server.calls == 0


def test_the_limit_is_seven_dollars_if_nobody_says_more(monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[object] = []

    def run(*options: object) -> int:
        asked.extend(options)
        return 0

    monkeypatch.setattr(record, "run", run)
    assert record.main(["run", "here", design.ADDRESS]) == 0
    assert asked == [Path("here"), design.ADDRESS, 7.0, 4, False]


@pytest.mark.usefixtures("no_commands")
def test_answers_of_the_stand_in_never_mix_with_others(folder: Path) -> None:
    with listening(folder) as server:
        assert record.run(folder, f"{server.url}/", 0.02, 2, anyway=True) == 3
        assert lines(folder)[0]["address"] == server.url
    with pytest.raises(SystemExit, match=f"came from {server.url}"):
        record.run(folder, "https://api.example.com", 5.0, 2)
    run = result(folder)
    assert run["address"] == server.url and run["practice"] is True


# ---- the calls ---------------------------------------------------------------------------------


@pytest.mark.usefixtures("no_commands")
def test_all_launches_run_as_drawn_and_each_call_is_paid_once(folder: Path) -> None:
    with listening(folder) as server:
        knows_the_texts(server)
        assert record.run(folder, server.url, 5.0, 2) == 0
        assert record.run(folder, server.url, 5.0, 2) == 0  # nothing is left to do
        assert server.calls == ALL
        assert server.keys == {KEY}
    assert len(paid(folder)) == ALL and set(paid(folder).values()) == {1}
    assert no_key_in(folder)
    run = result(folder)
    assert run["dollars"] == pytest.approx(bill(server), abs=1e-4)
    assert run["stopped"] is None and run["lost"] == run["tries without a reply"] == 0
    assert run["models"] == {miro.MODEL: ALL}

    with (folder / "result" / "launches.csv").open(encoding="utf-8") as table:
        rows = [row.split(",") for row in table.read().splitlines()[1:]]
    launches = {row[0]: row[1:] for row in rows}
    easy = 0
    for track in record.tracks(design.case_names()):
        rule, before = record.load_rule(folder, track.name), 0.0
        for number in range(1, SHORT + 1):
            sides = ["old", "new"] if rule.old_first(number) else ["new", "old"]
            for half, side in enumerate(sides, 1):
                found = launches.pop(f"{track.name}/{number}/{half}")
                planned = track.easy[2 * (number - 1) + half - 1]
                assert found[:2] == [side, "easy" if planned else "hard"]
                assert before <= float(found[2]) <= float(found[3])  # one after the other
                before, easy = float(found[3]), easy + SIZE * planned
    assert not launches
    assert {kind: sums["calls"] for kind, sums in run["tokens"].items()} == {
        "easy": easy,
        "hard": ALL - easy,
    }
    hard = ALL - easy
    assert run["tokens"]["hard"] == {
        "calls": hard,
        "new": 182 * hard,
        "kept": 0,
        "read": 20090 * hard,
        "output": 265 * hard,
    }


@pytest.mark.usefixtures("no_commands")
def test_each_answer_keeps_its_ids(folder: Path) -> None:
    with listening(folder) as server:
        knows_the_texts(server)
        assert record.run(folder, server.url, 5.0, 2) == 0
    record.write(folder, folder / "result")
    text = (folder / "result" / "answers.jsonl").read_text(encoding="utf-8")
    answers = [json.loads(line) for line in text.splitlines()]
    assert len({one["id"] for one in answers}) == len(answers) == ALL
    for one in answers:
        assert one["request_id"] == one["id"].replace("msg", "req")
        assert one["launch"].startswith(f"{one['track']}/")
        assert one["passed"] == (one["tool"] == "right") and one["model"] == miro.MODEL
        assert one["blocks"][-1] == ("tool_use" if one["tool"] else "text")
        assert one["tokens"]["read"] == 20090
    assert {len(one["blocks"]) for one in answers} == {1, 2}  # hard calls think first
    # The text of an answer without a tool stays in calls.jsonl.
    came = [line for line in lines(folder) if "tool" in line]
    assert {bool(line["tool"]) for line in came} == {True, False}
    assert all(line["text"] == ("" if line["tool"] else "?") for line in came)
    assert not any("text" in one for one in answers)


@pytest.mark.usefixtures("no_commands")
def test_an_answer_without_an_id_does_not_count(
    folder: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with listening(folder, {30: "no id"}.get) as server:
        assert record.run(folder, server.url, 5.0, 1) == 3
        assert "an answer had no id" in capsys.readouterr().out
        assert len(paid(folder)) == server.calls - 1
        assert nothing_forgotten(folder, server)
        assert record.run(folder, server.url, 5.0, 1) == 0
        assert server.calls == ALL + 1


@pytest.mark.usefixtures("no_commands")
def test_after_another_model_the_test_goes_on_only_with_anyway(
    folder: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with listening(folder, {30: "another model"}.get) as server:
        assert record.run(folder, server.url, 5.0, 1) == 3
        assert "another model answered: another-model" in capsys.readouterr().out
        calls = server.calls
        assert record.run(folder, server.url, 5.0, 1) == 3
        assert "cannot be a yes any more. --anyway goes on" in capsys.readouterr().out
        assert server.calls == calls
        assert "another model answered, so" in result(folder)["stopped"]
        assert record.run(folder, server.url, 5.0, 1, anyway=True) == 0
        assert server.calls == ALL
    assert result(folder)["models"] == {miro.MODEL: ALL - 1, "another-model": 1}


def test_no_call_starts_that_could_cost_more_than_what_is_left(tmp_path: Path) -> None:
    """Two programs write to the same file, as the real command and its launches do."""
    one, two = (record.Ledger(tmp_path / "calls.jsonl", 0.010) for _ in range(2))
    assert one.send("a", 0.004) == 1
    assert two.send("b", 0.004) == 2
    assert one.send("c", 0.004) is None
    two.write({"reply": "b", "try": 2, "status": 200, "trouble": "", "dollars": 0.001})
    assert one.send("c", 0.004) == 3
    assert two.send("d", 0.004) is None
    assert two.dollars() == pytest.approx(0.009)


def test_a_clock_that_goes_back_does_not_mix_up_the_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = iter([100.0, 90.0, 80.0, 110.0])
    monkeypatch.setattr(time, "time", lambda: next(clock))
    ledger = record.Ledger(tmp_path / "calls.jsonl", 1.0)
    ledger.write({"began": "T01/1/1", "version": "a", "easy": True}, {"ended": "T01/1/1"})
    again = record.Ledger(tmp_path / "calls.jsonl", 1.0)
    again.write({"began": "T01/1/2", "version": "a", "easy": True}, {"ended": "T01/1/2"})
    assert [line["at"] for line in lines(tmp_path)] == [100, 100, 100, 110]


@pytest.mark.usefixtures("no_commands")
def test_it_uses_the_money_up_to_the_limit_and_goes_on_with_more(
    folder: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """12 calls are open at once, and each keeps $0.002 aside. That must not end the test early."""
    body = record.request([{"name": "right", "description": ""}], "Please do it", True)
    limit = 0.04
    with listening(folder, wait=0.02) as server:
        assert record.run(folder, server.url, limit, 2, anyway=True) == 3
        assert "the limit of $0.04 is reached" in capsys.readouterr().out
        assert limit - 1.1 * record.most_dollars(body) < dollars(folder) <= limit
        assert bill(server) == pytest.approx(dollars(folder))
        calls = server.calls
        assert record.run(folder, server.url, limit, 2, anyway=True) == 3  # and it stays so
        assert server.calls == calls < ALL
        assert record.run(folder, server.url, 5.0, 2) == 0
        assert server.calls == ALL
    assert set(paid(folder).values()) == {1}


@pytest.mark.usefixtures("no_commands")
def test_the_tracks_only_go_on_if_the_money_can_be_enough(
    folder: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """144 of the calls are hard ones and 48 are easy ones."""
    need = 144 * design.call_cost(design.VERSION, "hard")
    need += 48 * design.call_cost(design.VERSION, "easy")
    said = f"the tracks still need about ${need:.2f}, and the limit leaves only "
    with listening(folder) as server:
        assert record.run(folder, server.url, 0.9 * need, 2) == 3
        assert f"stopped: {said}${0.9 * need:.2f}." in capsys.readouterr().out
        assert server.calls == 0

        def stop(call: int) -> None:
            if call == 100:
                signal.pthread_kill(threading.main_thread().ident or 0, signal.SIGINT)

        server.trouble = stop
        assert record.run(folder, server.url, 1.2 * need, 2) == 3
        calls = server.calls
        assert 100 <= calls < ALL
        # What the first launches cost still counts, but nobody asks for it again.
        assert record.run(folder, server.url, 0.9 * need, 2) == 3
        assert "the tracks still need about" in capsys.readouterr().out
        assert server.calls == calls
        assert record.run(folder, server.url, 1.2 * need, 2) == 0
        assert server.calls == ALL


@pytest.mark.usefixtures("no_commands")
@pytest.mark.parametrize("number", [signal.SIGINT, signal.SIGTERM, signal.SIGHUP])
def test_a_stop_lets_the_open_calls_come_in(folder: Path, number: signal.Signals) -> None:
    def press(call: int) -> None:
        if call == 40:
            signal.pthread_kill(threading.main_thread().ident or 0, number)

    with listening(folder, press) as server:
        assert record.run(folder, server.url, 5.0, 2) == 3
        stopped = server.calls
        assert 40 <= stopped < ALL
        assert len(paid(folder)) == stopped
        assert result(folder)["stopped"] == "asked to stop"
        server.trouble = no_trouble
        assert record.run(folder, server.url, 5.0, 2) == 0
        assert server.calls == ALL
    assert set(paid(folder).values()) == {1}


@pytest.mark.usefixtures("no_commands")
def test_calls_that_fail_are_tried_again(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(record, "PAUSE", 0.0)
    kinds = {5: "busy", 25: "down", 45: "cut off", 65: "nonsense", 85: "failed"}
    with listening(folder, kinds.get) as server:
        assert record.run(folder, server.url, 5.0, 2) == 0
        assert server.calls == ALL + 5
        assert nothing_forgotten(folder, server)
    assert len(paid(folder)) == ALL
    failed = [line for line in lines(folder) if "reply" in line and "tool" not in line]
    assert [line["status"] for line in failed] == [429, 529, 0, 0, 500]
    # A refused call is free. A lost answer may have been paid, so it counts with the most.
    assert [line["dollars"] > 0.002 for line in failed] == [False, False, True, True, True]
    assert failed[1]["trouble"].endswith("...<key>")
    assert [line["trouble"] for line in failed[2:4]] == ["RemoteDisconnected", "JSONDecodeError"]
    assert no_key_in(folder)


@pytest.mark.parametrize("trouble", ["no such name", "no TLS", "refused", "refused by a proxy"])
def test_a_call_that_never_left_costs_nothing(
    folder: Path, trouble: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unknown(*_: object, **__: object) -> None:
        raise socket.gaierror(-2, "Name or service not known")

    monkeypatch.setattr(record, "PAUSE", 0.0)
    with listening(folder) as server:
        url = server.url.replace("http", "https")  # the stand-in speaks no TLS
        if trouble == "no such name":
            monkeypatch.setattr(socket, "getaddrinfo", unknown)
        elif trouble == "refused":
            url = "https://127.0.0.1:9"
        elif trouble == "refused by a proxy":  # the stand-in knows no CONNECT
            monkeypatch.setenv("https_proxy", server.url)
            url = "https://api.example.com"
        caller = record.Caller(folder, url, 1.0)
        caller.ask("a call", b"{}")
        assert server.calls == 0
    tries = [line for line in lines(folder) if "reply" in line]
    assert len(tries) == record.TRIES and caller.ledger.dollars() == 0
    assert {line["status"] for line in tries} == {0} and not caller.ledger.answers


def test_it_is_patient_but_arci_is_more_patient(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pauses: list[float] = []

    def wait(_: record.Caller, pause: float) -> None:
        pauses.append(pause)

    monkeypatch.setattr(record.Caller, "wait", wait)
    with listening(folder, lambda _: "busy") as server:
        record.Caller(folder, server.url, 1.0).ask("a call", b"{}")
        assert server.calls == 8
    assert pauses == [2, 4, 8, 16, 32, 60, 60]
    # One call brings the texts back, and then the others come in turns of AT_ONCE.
    turns = 1 + math.ceil((max(c.cases for c in design.COMMANDS) - 1) / record.AT_ONCE)
    longest = turns * (record.TRIES * record.TIMEOUT + sum(pauses))
    assert turns == 3 and longest == 3426 < record.LAUNCH_TIMEOUT


@pytest.mark.usefixtures("no_commands")
def test_it_stops_if_the_service_does_not_keep_the_texts(
    folder: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with listening(folder) as server:

        def forget(call: int) -> None:
            if call > 60:
                server.keeps = 0.0

        server.trouble = forget
        assert record.run(folder, server.url, 5.0, 1) == 3
        assert server.calls == 60 + SIZE and dear(folder) == 1 + SIZE
        assert "the service does not keep the texts" in capsys.readouterr().out
        assert dollars(folder) == pytest.approx(bill(server))
        assert record.run(folder, server.url, 5.0, 1, anyway=True) == 0


@pytest.mark.usefixtures("no_commands")
@pytest.mark.parametrize("apart", [False, True])
def test_only_the_first_call_of_each_kind_pays_for_the_texts(folder: Path, apart: bool) -> None:
    """Nobody knows if the service keeps them once for all calls, or apart for easy and hard."""
    with listening(folder, wait=0.05) as server:
        server.apart = apart
        assert record.run(folder, server.url, 5.0, 2) == 0
    assert 0 < dear(folder) <= 2


@pytest.mark.usefixtures("no_commands")
def test_it_goes_on_if_a_long_pause_made_the_service_forget_the_texts(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """All open calls of a launch hang, and when they are made again, each pays for the texts.

    The clock stands still but for that pause, so a slow machine changes nothing."""
    now = [time.time()]
    hung = threading.Barrier(SIZE, lambda: now.append(now[-1] + 400), timeout=60)
    asked_again = threading.Barrier(SIZE, timeout=60)
    call_of = threading.local()  # the stand-in answers each call in a thread of its own

    def hang(call: int) -> str | None:
        call_of.this_thread = call
        if not 30 < call <= 30 + SIZE:
            return None
        hung.wait()
        return "down"

    def sleep(_: float) -> None:
        """The first answer would bring the texts back, so it waits until all have asked again."""
        if 30 + SIZE < getattr(call_of, "this_thread", 0) <= 30 + 2 * SIZE:
            asked_again.wait()

    clock = SimpleNamespace(time=lambda: now[-1], monotonic=lambda: now[-1], sleep=sleep)
    monkeypatch.setattr(record, "PAUSE", 0.0)
    monkeypatch.setattr(record, "time", clock)
    monkeypatch.setattr(stand_in, "time", clock)
    with listening(folder, hang) as server:
        assert record.run(folder, server.url, 5.0, 1) == 0
        assert server.calls == ALL + SIZE
    assert len(now) == 2 and dear(folder) == 1 + SIZE


@pytest.mark.usefixtures("no_commands")
def test_while_the_service_is_down_only_one_call_is_tried(
    folder: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(record, "PAUSE", 0.0)
    with listening(folder, lambda _: "failed") as server:
        assert record.run(folder, server.url, 5.0, 1) == 3
        assert server.calls == record.TRIES
        assert "the first answer of a launch never came" in capsys.readouterr().out
        assert nothing_forgotten(folder, server)


@pytest.mark.usefixtures("no_commands")
@pytest.mark.parametrize(
    "trouble,why", [("no money", "said 402"), ("moved", "said 302"), ("down", "never came")]
)
def test_it_stops_if_more_tries_cannot_help(
    folder: Path,
    trouble: str,
    why: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(record, "PAUSE", 0.0)
    with listening(folder, lambda n: trouble if n > 30 else None) as server:
        assert record.run(folder, server.url, 5.0, 1) == 3
        assert server.calls <= 30 + SIZE * record.TRIES
    assert why in capsys.readouterr().out
    assert why in result(folder)["stopped"]
    done = [line for line in lines(folder) if "ended" in line]
    assert len(done) == 30 // SIZE


# ---- a hard kill -------------------------------------------------------------------------------


def start(folder: Path, server: StandIn, small: Callable[[pytest.MonkeyPatch], None]) -> Program:
    """`run` as a program of its own, with the same small design as in this process."""
    code = f"from {__name__} import *; start_here({small.__name__})"
    with (folder.parent / f"{folder.name}.said").open("ab") as said:
        return subprocess.Popen(
            [sys.executable, "-c", code, "run", str(folder), server.url, "--limit", "5"],
            cwd=record.ROOT,
            env={**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)},
            stdout=said,
            stderr=subprocess.STDOUT,
        )


def start_here(small: Callable[[pytest.MonkeyPatch], None]) -> None:
    patch = pytest.MonkeyPatch()
    small(patch)
    patch.setattr(record, "PAUSE", 0.01)
    raise SystemExit(record.main(sys.argv[1:]))


def wait_for(server: StandIn, calls: int, program: Program) -> None:
    until = time.monotonic() + 60
    while server.calls < calls and program.poll() is None and time.monotonic() < until:
        time.sleep(0.002)


def cut_last_line(path: Path, chance: Random) -> None:
    """As if the program had died while it wrote. A call is only made after its line is whole, so
    for a call we add a part of the next line, and for a reply we cut the line itself."""
    data = path.read_bytes()
    last = data[data.rfind(b"\n", 0, -1) + 1 :]
    if b'"reply"' in last:
        path.write_bytes(data[: -chance.randrange(1, len(last))])
    else:
        path.write_bytes(data + last[: chance.randrange(len(last))])


def ids(folder: Path) -> dict[str, str]:
    return {line["reply"]: line["id"] for line in lines(folder) if "tool" in line}


@pytest.mark.usefixtures("no_commands")
def test_kills_at_any_moment_lose_nothing(folder: Path) -> None:
    """Also in the middle of a line. No answer is paid twice, and no money is forgotten."""
    chance, kills = Random("kills"), 6
    known: dict[str, str] = {}
    with listening(folder, {50: "cut off", 90: "failed"}.get, wait=0.03) as server:
        for number in range(1, kills + 1):
            program = start(folder, server, only_tracks)
            wait_for(server, number * ALL // (kills + 1), program)
            time.sleep(chance.random() / 50)
            program.kill()
            assert program.wait() == -signal.SIGKILL
            time.sleep(0.2)  # the stand-in finishes what it was asked
            if number % 2:
                cut_last_line(folder / "calls.jsonl", chance)
            assert known.items() <= ids(folder).items()
            known = ids(folder)
            assert nothing_forgotten(folder, server)
        assert start(folder, server, only_tracks).wait() == 0
        assert nothing_forgotten(folder, server) and dollars(folder) < 5
    assert known.items() <= ids(folder).items()
    assert len(paid(folder)) == ALL and set(paid(folder).values()) == {1}
    # Each call that was made again is one that failed, or one that a kill took away.
    ledger = record.Ledger(folder / "calls.jsonl", 0.0)
    failed = sum("reply" in line and "tool" not in line for line in lines(folder))
    assert server.calls <= ledger.tries == ALL + failed + len(ledger.unsure)
    assert 0 < len(ledger.unsure) <= kills * 2 * SIZE
    assert no_key_in(folder)


# ---- the real command --------------------------------------------------------------------------


def make_clear(server: StandIn) -> None:
    """So clear that the verdict comes early."""
    for case in design.case_names():
        server.rates[WORSE.old, False, case] = 1.0
        server.rates[WORSE.new, False, case] = 0.0


def codes(folder: Path) -> dict[str, str]:
    record.write(folder, folder / "result")
    text = (folder / "result" / "commands.csv").read_text(encoding="utf-8")
    return dict(line.split(",") for line in text.splitlines()[1:])


@pytest.mark.usefixtures("one_command")
def test_the_real_command_after_a_stop_and_two_kills(folder: Path) -> None:
    """A stop ends the spending at once, and so does a kill. A broken run is played again."""

    def arci() -> int:
        """The program that `run` started. Its name is in no other command line."""
        mark = f"--out-dir\0{folder}/commands/".encode()
        for path in Path("/proc").glob("[0-9]*/cmdline"):
            words = path.read_bytes()
            if mark in words and b"check-change\0" in words:
                return int(path.parent.name)
        raise AssertionError("ARCI does not run")

    if not Path("/proc/self/cmdline").exists():
        pytest.skip("needs /proc to find the program")
    with listening(folder, wait=0.05) as server:
        make_clear(server)
        for number, (who, how) in enumerate(
            [("run", signal.SIGTERM), ("run", signal.SIGKILL), ("arci", signal.SIGKILL)], 1
        ):
            program = start(folder, server, only_worse)
            wait_for(server, server.calls + 60, program)  # in the second launch
            os.kill(program.pid if who == "run" else arci(), how)
            at = server.calls
            assert program.wait(20) == (-how if (who, how) == ("run", signal.SIGKILL) else 3)
            exit_code = folder / "commands" / f"worse.{number}.exit"
            until = time.monotonic() + 20
            while not exit_code.exists() and time.monotonic() < until:
                time.sleep(0.05)
            time.sleep(0.5)
            assert server.calls <= at + record.AT_ONCE
            assert nothing_forgotten(folder, server)
        assert start(folder, server, only_worse).wait() == 0
        assert dollars(folder) == pytest.approx(bill(server))  # no call got lost
    assert record.whole_run(folder, WORSE) == (4, 1)  # so it is not played again
    wanted = {"worse.1": "stopped", "worse.2": "stopped", "worse.3": "killed", "worse.4": "1"}
    assert codes(folder) == wanted
    assert set(paid(folder).values()) == {1}
    assert no_key_in(folder)
    record.write(folder, folder / "result")
    assert {path.stem for path in (folder / "result" / "rules").iterdir()} >= set(wanted)


@pytest.mark.usefixtures("one_command")
def test_a_stop_inside_the_real_command_allows_one_more_run(
    folder: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with listening(folder, lambda n: "no money" if n > 60 else None) as server:
        assert record.run(folder, server.url, 5.0, 1) == 3
        assert "said 402" in capsys.readouterr().out
        assert codes(folder) == {"worse.1": "stopped"}
        assert record.run(folder, server.url, 0.1, 1) == 3  # not enough money for all of it
        assert "the limit leaves less" in capsys.readouterr().out


def fake_run(folder: Path, code: str, *results: bool) -> None:
    """The files of a run of the command, and for each launch whether it left its results."""
    made = folder / "commands"
    for number, whole in enumerate(results):
        place = made / "worse.1" / (f"round-{number:03}" if number else "discovery")
        place.mkdir(parents=True, exist_ok=True)
        (place / "baseline.stdout").touch()
        if whole:
            (place / "baseline.csv").touch()
    made.mkdir(exist_ok=True)
    (made / "worse.1.txt").touch()
    (made / "worse.1.exit").write_text(code, encoding="utf-8")


@pytest.mark.parametrize(
    "code,results,wanted",
    [
        ("0\n", [True, True], 0),
        ("1\n", [True, True], 1),
        ("2\n", [True, True], 2),
        ("3\n", [True, True], 3),  # an ERROR of ARCI after launches that worked
        ("3\n", [True, False], "stopped"),
        ("0\n", [True, False], "stopped"),
        ("1\n", [], "stopped"),  # Python itself ends so after a fault, and here 1 is a BLOCK
        ("2\n", [], "stopped"),
        ("3\n", [], "stopped"),
        ("137\n", [True, True], "killed"),
        ("143\n", [True, False], "killed"),
        ("", [True, True], "killed"),  # the machine died while the shell wrote the code
    ],
)
def test_only_a_run_that_came_to_its_end_counts(
    folder: Path, code: str, results: list[bool], wanted: int | str
) -> None:
    fake_run(folder, code, *results)
    assert record.state(folder, "worse.1") == wanted
    whole = isinstance(wanted, int)
    assert record.whole_run(folder, WORSE) == ((1, wanted) if whole else (2, None))


@pytest.mark.usefixtures("no_commands")
@pytest.mark.parametrize("code,hope", [("0", False), ("1", True), ("2", False), ("3", False)])
def test_after_a_wrong_end_of_the_command_the_test_goes_on_only_with_anyway(
    folder: Path,
    code: str,
    hope: bool,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(record, "COMMANDS", (WORSE,))
    plan_again(folder)
    fake_run(folder, code, True)
    with listening(folder) as server:
        assert record.run(folder, server.url, 5.0, 2) == (0 if hope else 3)
        if not hope:
            assert "worse did not end as it should, so" in capsys.readouterr().out
            assert server.calls == 0
            assert record.run(folder, server.url, 5.0, 2, anyway=True) == 0
        assert server.calls == ALL


@pytest.mark.usefixtures("signals")
def test_a_fault_in_a_launch_of_the_command_is_no_fault_of_arci(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def full(*_: object) -> None:
        raise OSError(28, f"No space left, and here is {KEY}")

    (folder / "commands").mkdir()
    (folder / "commands" / "worse.1.go").touch()
    monkeypatch.setattr(record.Caller, "launch", full)
    out = folder / "baseline.csv"
    with listening(folder) as server, pytest.raises(OSError):
        record.one(folder, "worse.1", "old", server.url, 5.0, out)
    assert not out.exists() and no_key_in(folder)
    stopped = record.Ledger(folder / "calls.jsonl", 0.0).stopped
    assert stopped == {"worse.1": "OSError 28 in a launch of worse.1"}


@pytest.mark.usefixtures("one_command")
def test_arci_waits_long_enough_for_a_launch(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    said: list[str] = []

    def shell(command: str, **_: object) -> None:
        said.append(command)
        fake_run(folder, "1", True)

    monkeypatch.setattr(subprocess, "run", shell)
    assert record.run(folder, "http://127.0.0.1:9", 5.0, 1) == 0
    assert "--timeout-seconds 3600 " in said[0]
