"""grade.py against a small stand-in for decafclaw's evaluation."""

from __future__ import annotations

import asyncio
import csv
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bench.decafclaw_trial import grade

PACKAGE = {
    "__init__.py": "",
    "config.py": """
        import os
        from types import SimpleNamespace
        assert os.environ["DECACLAW_LOAD_DOTENV"] == "0"
        assert not os.listdir(os.environ["DATA_HOME"])
        def load_config():
            return SimpleNamespace(default_model="default")
    """,
    "llm/__init__.py": """
        def init_providers(config):
            config.ready = True
    """,
    "eval/__init__.py": "",
    "eval/tool_choice/__init__.py": "",
    "eval/tool_choice/case.py": """
        import json
        from types import SimpleNamespace
        def load_cases(path):
            return [SimpleNamespace(**case) for case in json.loads(path.read_text())]
    """,
    "eval/tool_choice/loadout.py": """
        def build_full_tool_loadout(config):
            return [{"function": {"name": name}} for name in ("read", "write")]
    """,
    "eval/tool_choice/runner.py": """
        from types import SimpleNamespace
        NO_TOOL = "<no_tool>"
        async def call_llm(config, messages, tools=None, model_name=None):
            assert config.ready and model_name == "default"
            tool = messages[1]["content"]
            if tool == "broken":
                raise ValueError("no such model")
            if tool == NO_TOOL:
                return {"content": "Hello!", "tool_calls": None}
            return {"content": None, "tool_calls": [{"function": {"name": tool}}]}
        async def run_cases(cases, *, model, config, tool_loadout, concurrency):
            results = []
            for case in cases:
                messages = [{"role": "system"}, {"role": "user", "content": case.picks}]
                try:
                    reply = await call_llm(config, messages, tools=tool_loadout, model_name=model)
                except Exception:
                    results.append(SimpleNamespace(case=case, passed=False, rep_picks=[]))
                    continue
                calls = reply["tool_calls"]
                pick = calls[0]["function"]["name"] if calls else NO_TOOL
                passed = pick == case.expected
                results.append(SimpleNamespace(case=case, passed=passed, rep_picks=[pick]))
            return results
    """,
}


@pytest.fixture
def source(tmp_path: Path) -> Path:
    for name, text in PACKAGE.items():
        path = tmp_path / "old" / "src" / "decafclaw" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(line[8:] for line in text.splitlines()) + "\n")
    return tmp_path / "old"


def run(
    source: Path, cases: list[tuple[str, str, str]], **environment: str
) -> tuple[subprocess.CompletedProcess[str], Path]:
    listed = source.parent / "cases.json"
    listed.write_text(
        json.dumps([{"name": n, "expected": e, "picks": p, "scenario": p} for n, e, p in cases])
    )
    out = source.parent / "out.csv"
    done = subprocess.run(
        [sys.executable, grade.__file__, "--source", source, "--cases", listed, "--out", out],
        env={"PATH": os.environ["PATH"], **environment},
        capture_output=True,
        text=True,
        check=False,
    )
    return done, out


def test_a_case_without_an_answer_is_an_error_and_not_a_wrong_answer(source: Path) -> None:
    done, out = run(
        source,
        [
            ("right", "read", "read"),
            ("wrong", "read", "write"),
            ("none", "<no_tool>", "<no_tool>"),
            ("lost", "read", "broken"),
        ],
        DATA_HOME="/a/real/agent",
        DECACLAW_LOAD_DOTENV="1",
    )
    assert done.returncode == 0, done.stderr
    with out.open(newline="") as stream:
        rows = {row["task_id"]: row["outcome"] for row in csv.DictReader(stream)}
    assert rows == {"right": "pass", "wrong": "fail", "none": "pass", "lost": "error"}
    note = json.loads(done.stdout.partition("\n")[0])
    assert (note["source"], note["tools"], len(note["sent"])) == (str(source), 2, 1)


@pytest.mark.parametrize(
    ("cases", "message"),
    [
        ([("a", "read", "broken"), ("b", "read", "broken")], "answered none of the 2 cases"),
        ([("a", "fly", "read")], r"did not load: ['fly']"),
        ([("a", "read", "read"), ("a", "write", "write")], "two with one name"),
        ([], "no cases"),
    ],
)
def test_a_run_that_cannot_be_graded_writes_no_result(
    source: Path, cases: list[tuple[str, str, str]], message: str
) -> None:
    done, out = run(source, cases)
    assert done.returncode != 0
    assert message in done.stderr
    assert not out.exists()


def test_another_decafclaw_is_refused(source: Path, tmp_path: Path) -> None:
    (source / "src" / "decafclaw").rename(tmp_path / "decafclaw")
    done, out = run(source, [("a", "read", "read")], PYTHONPATH=str(tmp_path))
    assert "and not from" in done.stderr
    assert not out.exists()


class Failure(Exception):
    def __init__(self, status: int | None, **headers: str) -> None:
        super().__init__(f"status {status}")
        if status is not None:
            self.response = SimpleNamespace(status_code=status, headers=headers)


GOOD = {"tool_calls": [{"function": {"name": "read"}}], "content": None}


def call(*replies: Any) -> tuple[grade.Model, list[float], BaseException | None]:
    """Make one call that gets these replies in turn."""
    waits: list[float] = []
    left = list(replies)

    async def reply(*_: object, **__: object) -> dict[str, Any]:
        answer = left.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    async def sleep(seconds: float) -> None:
        waits.append(seconds)

    model = grade.Model(reply, sleep)
    try:
        assert asyncio.run(model(None, [{"content": "prompt"}], tools=[])) == GOOD
    except (Failure, grade.NoAnswer) as error:
        return model, waits, error
    return model, waits, None


@pytest.mark.parametrize(
    "passing",
    [
        Failure(429),
        Failure(503),
        Failure(None),
        {"tool_calls": None, "content": None, "finish_reason": "stop"},
        {"tool_calls": None, "content": "", "finish_reason": "length"},
        {"tool_calls": None, "content": "half an ans", "finish_reason": "error"},
    ],
)
def test_a_passing_failure_is_tried_again(passing: Any) -> None:
    model, waits, error = call(passing, passing, GOOD)
    assert error is None
    assert (model.calls, waits, len(model.errors)) == (3, [1.0, 2.0], 2)


def test_it_waits_as_long_as_the_provider_asks_but_not_for_ever() -> None:
    asked = [{"retry-after": "7"}, {"retry-after": "900"}, {"retry-after": "tomorrow"}]
    _, waits, _ = call(*(Failure(429, **headers) for headers in asked), GOOD)
    assert waits == [7.0, 30.0, 4.0]


@pytest.mark.parametrize("status", [400, 401, 402, 404])
def test_a_final_failure_is_not_tried_again(status: int) -> None:
    model, waits, error = call(Failure(status), GOOD)
    assert isinstance(error, Failure)
    assert (model.calls, waits) == (1, [])


def test_it_gives_up_after_five_attempts() -> None:
    model, _, error = call(*[Failure(503)] * 6)
    assert isinstance(error, Failure)
    assert model.calls == 5
