"""The verdict and the numbers in the README follow from the grades in results/."""

from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

import pytest

from arci.cli import main

RESULTS = Path(__file__).parents[3] / "bench" / "decafclaw_trial" / "results"
README = (RESULTS.parent / "README.md").read_text(encoding="utf-8")
CELLS = [
    [cell.strip(" *`") for cell in line.strip().split("|")[1:-1]]
    for line in README.splitlines()
    if line.strip().startswith("|")
]


def grades(version: str) -> list[dict[str, str]]:
    with (RESULTS / f"{version}.csv").open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def right(rows: list[dict[str, str]]) -> str:
    return f"{sum(row['outcome'] == 'pass' for row in rows)} of {len(rows)}"


def test_the_readme_has_the_verdict_and_the_totals(capsys: pytest.CaptureFixture[str]) -> None:
    files = [str(RESULTS / name) for name in ("rule.yaml", "old.csv", "new.csv")]
    code = main(["verdict", files[0], "--baseline", files[1], "--candidate", files[2]])
    rows = [line for line in capsys.readouterr().out.splitlines() if line.endswith("| PASS |")]
    assert (code, len(rows)) == (0, 1)
    table = {cells[0]: cells[1] for cells in CELLS if len(cells) == 2}
    assert table["Verdict"] == f"PASS after round {rows[0].split('|')[1].strip()}"
    assert table["Old version, right tool"] == right(grades("old"))
    assert table["New version, right tool"] == right(grades("new"))


def test_the_readme_has_the_cases_that_differ() -> None:
    old, new = ({(row["round"], row["task_id"]): row for row in grades(v)} for v in ("old", "new"))
    outcomes: defaultdict[str, set[str]] = defaultdict(set)
    for (_, case), row in [*old.items(), *new.items()]:
        outcomes[case].add(row["outcome"])
    assert sum(len(found) == 1 for found in outcomes.values()) == 64
    assert sum(found == {"fail"} for found in outcomes.values()) == 20
    lost = [key for key in old if old[key]["outcome"] == "pass" != new[key]["outcome"]]
    won = [key for key in old if new[key]["outcome"] == "pass" != old[key]["outcome"]]
    assert (len(lost), len(won)) == (8, 2)
    listed = {cells[0]: cells for cells in CELLS if len(cells) == 5 and cells[0] in outcomes}
    fewer = {
        case
        for case in outcomes
        if sum(key[1] == case for key in lost) > sum(key[1] == case for key in won)
    }
    assert set(listed) == fewer
    for case, (_, tool, before, after, instead) in listed.items():
        ours, theirs = (
            [row for row in rows.values() if row["task_id"] == case] for rows in (old, new)
        )
        assert {row["picked"] for row in ours if row["outcome"] == "pass"} == {tool}
        assert (before, after) == (right(ours), right(theirs))
        picked = {row["picked"] for row in theirs if row["outcome"] == "fail"}
        assert {name.strip(" `") for name in instead.split(",")} == picked
