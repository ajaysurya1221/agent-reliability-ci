"""Run both no-checkout Inspect examples on the pinned logs, entirely offline."""

from __future__ import annotations

import json
import re
import shlex
from collections import Counter
from pathlib import Path

import pytest

from arci.cli import main
from arci.outcomes import load_rule

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = Path("tests/unit/outcomes/real/inspect")
RAW = "https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/v3.12.0"
EXAMPLE = ROOT / "examples/inspect/README.md"
RECIPE = ROOT / "docs/recipes/verdict.md"


def commands(page: Path) -> tuple[list[str], list[str]]:
    text = page.read_text("utf-8")
    blocks = re.findall(r"^```sh\n(.*?)^```$", text, re.M | re.S)
    [setup, compare] = [
        shlex.split(line)
        for block in blocks
        for line in block.splitlines()
        if line.startswith("arci ") and "inspect-rule.yaml" in line
    ]
    assert setup[:2] == ["arci", "verdict-rule"]
    assert compare[:2] == ["arci", "verdict"]
    return setup[1:], compare[1:]


@pytest.fixture
def logs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    for name in ("baseline.json", "candidate.json"):
        Path(name).write_bytes((ROOT / FIXTURES / name).read_bytes())


@pytest.mark.parametrize("page", [EXAMPLE, RECIPE])
def test_saved_example_from_empty_directory(
    page: Path, logs: None, capsys: pytest.CaptureFixture[str]
) -> None:
    text = page.read_text("utf-8")
    for name in ("baseline.json", "candidate.json"):
        assert f"[{name}]({RAW}/{FIXTURES.as_posix()}/{name})" in text
    setup, compare = commands(page)
    assert main(setup) == 0
    rule = load_rule(Path("inspect-rule.yaml"))
    assert rule.score == "match" and not rule.fixed_before_runs
    capsys.readouterr()
    assert main(compare) == 2
    output = capsys.readouterr().out
    assert output.startswith("Descriptive verdict:")
    assert "The error bound is not claimed." in output
    assert "python -m pip install agent-reliability-ci==3.12.0" in text
    for line in ("VERDICT: INCONCLUSIVE (exit 2)", "3 of 45 registered rounds supplied"):
        assert line in output and line in text
    assert "| 3 | 27 | 15 | 10 | 1 | 1 |" in output
    assert "| task-01 | 3 | 3 | 0 | 3 | 0 | 0 | 0 |" in output
    assert "| task-03 | 3 | 3 | 0 | 2 | 0 | 0 | 1 |" in output
    assert "Task counts through round 3" in Path("comparison.md").read_text("utf-8")


def test_published_attempt_counts_by_sample_and_epoch(logs: None) -> None:
    # The terminal groups pass/pass and fail/fail together. Check the split on the logs.
    def grades(name: str) -> dict[tuple[str, int], str]:
        samples = json.loads(Path(name).read_bytes())["samples"]
        values = {"C": "pass", "I": "fail"}
        rows = {
            (str(s["id"]), s["epoch"]): (
                "error" if s.get("error") else values[s["scores"]["match"]["value"]]
            )
            for s in samples
        }
        assert len(rows) == len(samples) == 27
        return rows

    old, new = grades("baseline.json"), grades("candidate.json")
    assert old.keys() == new.keys()
    pairs = Counter((old[key], new[key]) for key in old)
    assert pairs == {
        ("pass", "fail"): 15,
        ("fail", "pass"): 1,
        ("pass", "pass"): 9,
        ("fail", "fail"): 1,
        ("pass", "error"): 1,
    }
    assert new["task-03", 2] == "error"
    assert len({key[0] for key in old if (old[key], new[key]) == ("pass", "fail")}) == 8
    text = EXAMPLE.read_text("utf-8")
    for (before, after), count in pairs.items():
        assert f"| {before} | {after} | {count} |" in text


@pytest.mark.parametrize(
    "case", ["reordered", "missing", "unscored", "duplicate", "unknown", "summary"]
)
def test_inspect_pairing_and_incomplete_inputs(
    case: str, logs: None, capsys: pytest.CaptureFixture[str]
) -> None:
    setup, compare = commands(EXAMPLE)
    assert main(setup) == 0
    path = Path("candidate.json")
    data = json.loads(path.read_bytes())
    samples = data["samples"]
    if case == "reordered":
        samples.reverse()
    elif case == "missing":
        samples.pop()
    elif case == "unscored":
        del samples[0]["scores"]["match"]
    elif case == "duplicate":
        samples.append(samples[0])
    elif case == "unknown":
        samples[0]["id"] = "other-task"
    else:
        del data["samples"]
    path.write_text(json.dumps(data), encoding="utf-8")
    capsys.readouterr()
    code = main(compare)
    result = capsys.readouterr()
    if case in ("reordered", "missing", "unscored"):
        assert code == 2
        if case == "reordered":
            assert "| 3 | 27 | 15 | 10 | 1 | 1 |" in result.out
        else:
            assert "errored pairs through round 3: 2" in result.out
    else:
        assert code == 3 and result.err.startswith("error:")
        assert "VERDICT: ERROR (exit 3)" in Path("comparison.md").read_text("utf-8")
