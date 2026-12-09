"""The bundled Terminal-Bench example: two real harbor runs with the same score.

The output pasted into the example README and the front page must be what `arci verdict`
prints on the bundled files, and the bundled rule must be the default one `arci verdict-rule`
writes for them.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

import pytest

from arci.cli import main

ROOT = Path(__file__).resolve().parents[3]
EXAMPLE = ROOT / "examples" / "terminal_bench"
OLD, NEW, RULE = (
    EXAMPLE / "forge-opus-4.6.jsonl",
    EXAMPLE / "forge-gpt-5.4.jsonl",
    EXAMPLE / "rule.yaml",
)
SOURCES = {
    OLD: "bbad5c51fdf1ff8f15cc695887b38982e12f3e90a598278dbd9721919ab00c50",
    NEW: "b753b54350615be64e8fa0472bb4eefe98b7d20eb408be04503d2097eafe6c31",
}
ROUND_2 = "| 2 | 178 | 11 | 157 | 10 | 0 | 1.62201e+02 | 5.91786e-03 | True | False | PASS |"
FENCE = re.compile(r"^```(\w*)\n(.*?)^```$", re.M | re.S)


def verdict(capsys: pytest.CaptureFixture[str]) -> str:
    capsys.readouterr()
    code = main(["verdict", str(RULE), "--baseline", str(OLD), "--candidate", str(NEW)])
    out = capsys.readouterr().out
    assert code == 0
    return out


def in_order(shown: str, printed: str) -> None:
    """Every shown line except '...' is a printed line, in the printed order."""
    lines = iter(printed.splitlines())
    for line in shown.splitlines():
        if line != "...":
            assert any(candidate == line for candidate in lines), line


@pytest.mark.parametrize("path", [OLD, NEW])
def test_each_run_has_445_trials_and_364_passes(path: Path) -> None:
    rows = [json.loads(line) for line in path.read_text("utf-8").splitlines()]
    assert len(rows) == 445
    assert Counter(row["outcome"] for row in rows) == {"pass": 364, "fail": 81}
    assert Counter(row["round"] for row in rows) == dict.fromkeys(range(1, 6), 89)
    assert len({row["task_id"] for row in rows}) == 89
    assert {row["source_sha256"] for row in rows} == {SOURCES[path]}
    assert {row["reader"] for row in rows} == {"harbor/1"}


def test_bundled_rule_is_the_default_rule(tmp_path: Path) -> None:
    written = tmp_path / "rule.yaml"
    assert main(["verdict-rule", "--tasks", str(OLD), str(NEW), "--out", str(written)]) == 0
    assert written.read_text("utf-8") == RULE.read_text("utf-8")
    assert "fixed_before_runs: false" in RULE.read_text("utf-8")


def test_verdict_is_a_descriptive_pass_at_round_2(capsys: pytest.CaptureFixture[str]) -> None:
    out = verdict(capsys)
    lines = out.splitlines()
    assert lines[0].startswith("Descriptive verdict: the rule file declares it was written after")
    assert lines[1] == "VERDICT: PASS (exit 0)"
    assert ROUND_2 in lines
    assert "| regex-chess | 2 | 2 | 0 | 2 | 0 | 0 | 0 |" in lines


def test_example_readme_shows_the_printed_output(capsys: pytest.CaptureFixture[str]) -> None:
    out = verdict(capsys)
    readme = (EXAMPLE / "README.md").read_text("utf-8")
    command = (
        "arci verdict rule.yaml --baseline forge-opus-4.6.jsonl --candidate forge-gpt-5.4.jsonl"
    )
    assert command in readme.splitlines()
    full = next(body for kind, body in FENCE.findall(readme) if kind == "text")
    assert full == out
    for digest in SOURCES.values():
        assert digest in readme


def test_front_page_shows_the_printed_output(capsys: pytest.CaptureFixture[str]) -> None:
    out = verdict(capsys)
    quickstart = (ROOT / "README.md").read_text("utf-8").split("\n## Quickstart\n")[1]
    section = quickstart.split("\n### 2 ", 1)[1].split("\n### ", 1)[0]
    (command, shown) = [body for kind, body in FENCE.findall(section) if kind in ("sh", "text")]
    assert "arci verdict examples/terminal_bench/rule.yaml \\\n" in command
    assert "--baseline examples/terminal_bench/forge-opus-4.6.jsonl" in command
    assert "--candidate examples/terminal_bench/forge-gpt-5.4.jsonl" in command
    assert ROUND_2 in shown.splitlines()
    in_order(shown, out)
