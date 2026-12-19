"""K10 held to the contract's bound in each direction separately. Not registered.

    PYTHONPATH=src:. .venv/validator/bin/python -B bench/apex_notes/matched_per_direction.py

A recomputation from the scored pack's integer counts, written by a fact-checker of
bench/APEX_RESULTS.md and rerun by the orchestrator. It draws nothing.

- PASS side: the registered K10@contract value (false PASS at most 1/40 or 1/72).
- BLOCK side at 100 tasks: K10's own 1.96 (worst false BLOCK 2.32%, inside 2.5%).
- BLOCK side at 200 tasks: the registered K10@2.5% value (worst false BLOCK 1.95%,
  inside 2.0%).

The gate's PASS and BLOCK decisions are separate one-sided events, so the counts of the
registered lines combine exactly.
"""

from __future__ import annotations

from typing import Any

from bench import apex_eval as ev

Row = dict[str, Any]
ORDER = ("BLOCK", "INC", "PASS")
CONTRACT = "K10@contract"
LOOSE = "K10@2.5%"


def correct(r: Row, leg: str) -> int:
    return r["methods"][leg][ORDER[r["target"] + 1]]


def k10(r: Row) -> int:
    if r["target"] == 1:
        return correct(r, CONTRACT)
    return correct(r, "K10") if r["n"] == 100 else correct(r, LOOSE)


def gap(rows: list[Row], leg: str, per_direction: bool) -> float:
    n = sum(r["reps"] for r in rows)
    theirs = sum(k10(r) if per_direction else correct(r, CONTRACT) for r in rows)
    return round(100 * (sum(correct(r, leg) for r in rows) - theirs) / n, 4)


def main() -> None:
    rows: list[Row] = ev.unpack(ev.HERE / "apex_scored.json.gz")["rows"]
    alt = [r for r in rows if r["study"] == "stress" and r["target"] is not None]
    quiet = [r for r in alt if not r["shape"].startswith("swap_")]
    groups = (
        ("100", [r for r in quiet if r["n"] == 100]),
        ("200", [r for r in quiet if r["n"] == 200]),
        ("all 216", quiet),
        ("taskwise 100", [r for r in quiet if r["n"] == 100 and r["layout"] == "taskwise"]),
        ("taskwise 200", [r for r in quiet if r["n"] == 200 and r["layout"] == "taskwise"]),
    )
    for name, found in groups:
        print(
            name,
            len(found),
            "registered line: selected",
            gap(found, "apex", False),
            "previous",
            gap(found, "slack_stop", False),
            "| per direction: selected",
            gap(found, "apex", True),
            "previous",
            gap(found, "slack_stop", True),
        )
    edge = [r for r in rows if r["target"] is None and r["layout"] in ("independent", "taskwise")]
    for n, m in ((100, 2), (100, 3), (200, 2), (200, 3)):
        found = [r for r in edge if (r["n"], r["m"]) == (n, m)]
        block = "K10" if n == 100 else LOOSE
        worst_pass = max(r["methods"][CONTRACT]["PASS"] / r["reps"] for r in found)
        worst_block = max(r["methods"][block]["BLOCK"] / r["reps"] for r in found)
        print((n, m), "worst false PASS %", round(100 * worst_pass, 4), end=" ")
        print("worst false BLOCK %", round(100 * worst_block, 4))


if __name__ == "__main__":
    main()
