"""Writes result/curves.json: how the evidence grew in every planned campaign, draw by draw.

    python -m bench.random_cases.live.curves [--folder FOLDER]

The website shows these lines. ARCI's own module plays the recorded pairs again and gives the two
balances after each pair. A line stands at 0 when no side is above its start, at 1 when the balance
for PASS is 40 times its start, and at -1 when the one for BLOCK is. ARCI decides there, not before.
The steps are logarithms, so equal steps are equal factors.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping, Sequence
from fractions import Fraction
from math import log
from pathlib import Path
from typing import Any

from arci.case_accounts import TARGET
from arci.change_random_cases import CaseCampaign, RandomCasesRule
from bench.random_cases.live.design import HALVES, part_1
from bench.random_cases.live.report import split

HERE = Path(__file__).parent
DIGITS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
TOP = 2000  # a height is a whole number from -TOP to TOP, written with two digits
# What happened in one draw: both right, only the new or only the old one wrong, both wrong.
WORDS = {"PP": "b", "PF": "n", "FP": "o", "FF": "w"}  # everything else is "e": no result


def height(passing: Fraction, blocking: Fraction, verdict: str) -> int:
    """Where the line stands. It touches an edge only with the verdict of that side."""
    if verdict in {"PASS", "BLOCK"}:
        return TOP if verdict == "PASS" else -TOP
    up, down = (log(max(Fraction(1), x)) / log(TARGET) for x in (passing, blocking))
    return max(1 - TOP, min(TOP - 1, round((up - down) * TOP)))


def digits(value: int) -> str:
    high, low = divmod(value + TOP, 64)
    return DIGITS[high] + DIGITS[low]


def curve(entry: Mapping[str, Any], tasks: Sequence[str]) -> dict[str, Any]:
    """One campaign: its number of tasks, what each draw gave, and the line after each draw.

    The report says if a record does not give its verdict again. The line then goes as far as the
    rule makes the recorded draws, and stays at that height.
    """
    rule = RandomCasesRule.from_mapping({**entry["rule"], "tasks": list(tasks)})
    state = CaseCampaign(rule, digest=entry["rule_sha256"])
    draws = line = ""
    at, same = 0, True
    for task, old_first, old, new in split(entry["pairs"]):
        draws += WORDS.get(old + new, "e")
        drawn = state.draw() if same else ()
        same = [(one.case, one.old_first) for one in drawn] == [(task, old_first)]
        if same:
            state.settle([None if "E" in old + new else (int(old == "P"), int(new == "P"))])
            accounts = state.accounts
            at = height(accounts.passing.wealth, accounts.blocking.wealth, state.verdict.value)
        line += digits(at)
    return {"tasks": len(tasks), "draws": draws, "line": line}


def curves(data: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    return {
        job.name.removeprefix("campaign-"): curve(entry, one["tasks"][entry["suite"]])
        for one in data
        for job in part_1(one["half"])
        if job.what == "campaign"
        for entry in [one["campaigns"][job.name]]
    }


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--folder", type=Path, default=HERE / "result")
    folder: Path = parser.parse_args(argv).folder
    files = [folder / f"{half}.json" for half in HALVES]
    data = [json.loads(path.read_text(encoding="utf-8")) for path in files if path.exists()]
    lines = [f"{json.dumps(name)}: {json.dumps(one)}" for name, one in curves(data).items()]
    (folder / "curves.json").write_text("{\n" + ",\n".join(lines) + "\n}\n", encoding="utf-8")


if __name__ == "__main__":
    main()
