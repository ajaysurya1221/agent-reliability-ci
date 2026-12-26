"""The fake model must tell the versions apart, and refuse what decafclaw should not send."""

from __future__ import annotations

import json
import urllib.request
from pathlib import Path
from typing import Any

import pytest

from bench.decafclaw_trial.fake_model import MARKS, Case, FakeModel, read_cases

CASES = {
    "note this": Case("notes", "notes_append", "vault_write"),
    "hi there": Case("greeting", "<no_tool>", "web_fetch"),
}
TOOLS = ("notes_append", "vault_write", "web_fetch")


def request(version: str, text: str = "note this", checklist: str | None = None) -> bytes:
    tools = {name: "" for name in TOOLS} | {"checklist_create": MARKS[checklist or version][1]}
    return json.dumps(
        {
            "model": "fake",
            "messages": [
                {"role": "system", "content": f"You are an agent.\n{MARKS[version][0]}\n"},
                {"role": "user", "content": text},
            ],
            "tools": [
                {"type": "function", "function": {"name": name, "description": about}}
                for name, about in tools.items()
            ],
        }
    ).encode()


def model(old: float = 1.0, new: float = 1.0, **options: Any) -> FakeModel:
    return FakeModel(CASES, {"old": old, "new": new}, **options)


def picked(answer: dict[str, Any]) -> str | None:
    calls = answer["choices"][0]["message"]["tool_calls"]
    return calls[0]["function"]["name"] if calls else None


def test_each_version_gets_its_own_rate() -> None:
    fake = model(old=1.0, new=0.0)
    assert picked(fake.reply(request("old"))[1]) == "notes_append"
    assert picked(fake.reply(request("new"))[1]) == "vault_write"
    assert fake.requests == {"old": 1, "new": 1}


def test_no_tool_is_an_answer_in_words() -> None:
    status, answer = model().reply(request("old", "hi there"))
    assert (status, picked(answer)) == (200, None)
    assert answer["choices"][0]["message"]["content"]


def test_one_version_can_answer_with_nothing() -> None:
    fake = model(silent={"new": 1.0})
    assert picked(fake.reply(request("old"))[1]) == "notes_append"
    choice = fake.reply(request("new"))[1]["choices"][0]
    assert choice["message"] == {"role": "assistant", "content": None, "tool_calls": None}
    assert choice["finish_reason"] == "stop"
    assert fake.requests == {"old": 1, "new": 1}


def test_the_picks_do_not_depend_on_the_order_of_the_requests() -> None:
    bodies = [request(v, text) for v in MARKS for text in CASES for _ in range(20)]
    forward, backward = model(0.5, 0.5), model(0.5, 0.5)
    first = [picked(forward.reply(body)[1]) for body in bodies]
    second = [picked(backward.reply(body)[1]) for body in reversed(bodies)]
    assert sorted(map(str, first)) == sorted(map(str, second))
    assert len(set(first[:20])) == 2


@pytest.mark.parametrize(
    "body",
    [
        request("old", checklist="new"),
        request("old", "a text of no case"),
        request("old").replace(MARKS["old"][0].encode(), b""),
        request("old").replace(
            MARKS["old"][0].encode(), "".join(m[0] for m in MARKS.values()).encode()
        ),
        request("old").replace(b'"notes_append"', b'"another"'),
        b"no json",
    ],
    ids=["mixed", "unknown case", "no version", "both versions", "tool not offered", "no json"],
)
def test_an_unexpected_request_is_refused_and_noted(body: bytes) -> None:
    fake = model()
    assert fake.reply(body)[0] == 400
    assert len(fake.refused) == 1
    assert not fake.requests


def test_an_empty_account_refuses_every_later_request() -> None:
    fake = model(limit=2)
    assert [fake.reply(request("old"))[0] for _ in range(4)] == [200, 200, 402, 402]


def test_it_answers_over_http() -> None:
    with model().serve() as url:
        assert url.startswith("http://127.0.0.1:")
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"{url}/chat/completions", data=request("new"), timeout=10) as reply:
            assert picked(json.load(reply)) == "notes_append"


def test_two_cases_with_one_text_are_refused(tmp_path: Path) -> None:
    case = "- {{name: {}, scenario: same, expected: a, near_miss: [b]}}\n"
    (tmp_path / "cases.yaml").write_text(case.format("one"))
    assert read_cases(tmp_path) == {"same": Case("one", "a", "b")}
    (tmp_path / "more.yaml").write_text(case.format("two"))
    with pytest.raises(ValueError, match="same text"):
        read_cases(tmp_path)
