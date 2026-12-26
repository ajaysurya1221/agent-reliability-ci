"""The verdicts in the README follow from the grades in results/."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from arci.cli import main

RESULTS = Path(__file__).parents[3] / "bench" / "hermes_trial" / "results"
README = (RESULTS.parent / "README.md").read_text(encoding="utf-8")


def right(file: Path) -> str:
    with file.open(newline="", encoding="utf-8") as stream:
        outcomes = [row["outcome"] for row in csv.DictReader(stream)]
    return f"{outcomes.count('pass')} of {len(outcomes)}"


@pytest.mark.parametrize(("column", "model"), [(2, "haiku-5.5"), (3, "sonnet-5.6")])
def test_the_readme_says_what_the_grades_say(
    column: int, model: str, capsys: pytest.CaptureFixture[str]
) -> None:
    old, new = (RESULTS / model / f"{version}.csv" for version in ("old", "new"))
    code = main(
        ["verdict", str(RESULTS / "rule.yaml"), "--baseline", str(old), "--candidate", str(new)]
    )
    rows = [line for line in capsys.readouterr().out.splitlines() if line.endswith("| PASS |")]
    assert (code, len(rows)) == (0, 1)
    table = {
        cells[1].strip(" *"): cells[column].strip(" *")
        for cells in (line.split("|") for line in README.splitlines() if line.startswith("|"))
        if len(cells) == 5
    }
    assert table["Verdict"] == f"PASS after round {rows[0].split('|')[1].strip()}"
    assert table["Old version, tasks done right"] == right(old)
    assert table["New version, tasks done right"] == right(new)
