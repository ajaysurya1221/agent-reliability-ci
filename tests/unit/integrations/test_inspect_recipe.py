"""The commands and outputs of docs/recipes/inspect.md, run as written."""

from __future__ import annotations

import re
import shlex
import sys
from pathlib import Path

import pytest

from arci import inspect_launch
from arci.cli import main as arci
from tests.unit.integrations.test_inspect_launch import FAKE_INSPECT

ROOT = Path(__file__).parents[3]
RECIPE = ROOT / "docs" / "recipes" / "inspect.md"


def blocks(language: str) -> list[str]:
    text = RECIPE.read_text("utf-8")
    return re.findall(rf"^```{language}\n(.*?)^```$", text, re.M | re.S)


def commands(block: str) -> list[list[str]]:
    return [shlex.split(line) for line in block.replace("\\\n", " ").splitlines() if line.strip()]


@pytest.mark.skipif(sys.platform == "win32", reason="arci check-change does not run on Windows")
def test_the_check_change_command_runs_as_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Only `python` and `inspect` are replaced: by this interpreter and a stand-in program."""
    [[program, *arguments]] = [
        found for block in blocks("sh") for found in commands(block) if "check-change" in found
    ]
    assert program == "arci"
    fake = tmp_path / "fake_inspect.py"
    fake.write_text(FAKE_INSPECT, encoding="utf-8")
    templates: dict[str, list[str]] = {}
    for side in ("--baseline", "--candidate"):
        index = arguments.index(side) + 1
        words = shlex.split(arguments[index])
        split = words.index("--")
        assert words[:split] == ["python", "-m", "arci.inspect_launch", "--out", "{out}"]
        assert words[split + 1 : split + 3] == ["inspect", "eval"]
        inspect_launch.check_command(words[split + 1 :])
        templates[side] = words
        arguments[index] = shlex.join(
            [sys.executable, *words[1 : split + 1], sys.executable, str(fake), *words[split + 2 :]]
        )
    # The two sides differ only in the task argument that names the prompt.
    assert [a for a, b in zip(*templates.values(), strict=True) if a != b] == [
        "prompt=prompts/old.txt"
    ]
    assert arguments[arguments.index("--format") + 1] == "jsonl"
    monkeypatch.chdir(tmp_path)
    assert arci(arguments) == 1
    transcript = capsys.readouterr().out
    assert "arci check-change plan: 20 tasks, 20 rounds, at most 41 launches" in transcript
    assert "VERDICT: BLOCK (exit 1)" in transcript
    campaign = tmp_path / arguments[arguments.index("--out-dir") + 1]
    listed = sorted(path.name for path in (campaign / "round-001").iterdir())
    documented = [
        Path(line).name if "inspect/" not in line else "baseline.inspect"
        for block in blocks("text")
        if block.startswith("round-001/baseline.exit")
        for line in block.splitlines()
    ]
    assert documented and set(documented) <= set(listed)
    # The summary block of the recipe has the lines the launcher prints, in order.
    labels = [
        line.split(":")[0]
        for line in (campaign / "round-001" / "candidate.stdout").read_text("utf-8").splitlines()
        if not line.startswith("fake inspect")
    ]
    [summary] = [block for block in blocks("text") if "\nlog: " in block]
    assert [line.split(":")[0] for line in summary.splitlines()] == labels


def test_the_saved_logs_commands_print_what_the_recipe_shows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    [block] = [block for block in blocks("sh") if "arci verdict-rule" in block]
    monkeypatch.chdir(tmp_path)
    outputs: list[str] = []
    for program, *arguments in commands(block):
        assert program == "arci"
        arguments = [str(ROOT / a) if a.startswith("tests/") else a for a in arguments]
        code = arci(arguments)
        assert code == (2 if arguments[0] == "verdict" else 0)
        outputs.append(capsys.readouterr().out)
    shown = blocks("text")
    assert outputs[1] in shown
    [verdict] = [block for block in shown if block.startswith("Descriptive verdict")]
    assert outputs[3].startswith(verdict)


def test_the_usage_block_is_the_launcher_usage(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        inspect_launch.main(["--help"])
    usage = capsys.readouterr().out.split("\n\n", 1)[0].removeprefix("usage: ")
    assert usage + "\n" in blocks("text")


def test_the_limits_in_the_recipe_are_the_limits_of_the_reader() -> None:
    from arci.importers import inspect_eval

    text = " ".join(RECIPE.read_text("utf-8").split())
    assert (inspect_eval.MAX_JSON_BYTES, inspect_eval.MAX_MEMBERS) == (1 << 30, 100_000)
    assert (inspect_eval.MAX_MEMBER_BYTES, inspect_eval.MAX_TOTAL_BYTES) == (256 << 20, 4 << 30)
    assert (inspect_eval.MAX_DIRECTORY_BYTES, inspect_eval.MAX_ROWS) == (64 << 20, 1_000_000)
    assert (
        "a JSON log of more than 1 GiB; an archive with more than 100,000 members, a member list "
        "of more than 64 MiB, a member of more than 256 MiB unpacked, or more than 4 GiB "
        "unpacked in total over the members read; a header that names more than 1,000,000 samples"
    ) in text
    assert "the .eval archive uses a compression method this Python cannot read" in text
    assert inspect_eval.UNREADABLE_COMPRESSION.startswith(
        "the .eval archive uses a compression method this Python cannot read"
    )
    assert f"Inspect AI {inspect_eval.TESTED_VERSIONS[0]}" in text
    assert "## Make gaming count as a failure" in RECIPE.read_text("utf-8")
