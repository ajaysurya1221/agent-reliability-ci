"""Offline cost-bearing export for the budget admission tests."""

import json
import os
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path


def main() -> None:
    target, mode = sys.argv[1:]
    number = int(os.environ["ARCI_CHANGE_ROUND"])
    arm = os.environ["ARCI_CHANGE_ARM"]
    start = datetime(2026, 1, 1, tzinfo=UTC) + timedelta(
        minutes=number * 2 + int(arm == "candidate")
    )
    stamp = start.isoformat()
    # Discovery costs $1, then $2 per arm. Both runs contribute to the fallback.
    cost = 1 if number == 0 else 2
    cases: list[dict[str, object]] = []
    for i, task in enumerate(("first", "second")):
        run: dict[str, object] = dict(
            caseId=task,
            trial=1,
            score=1,
            passed=True,
            error=None,
            skippedPaidGraders=False,
            scored=True,
            startedAt=(start + timedelta(seconds=i)).isoformat(),
            tracePath=f"{task}-{arm}-{number}.json",
            judgeCostUsd=99,
            graders=[dict(name="test", type="test", score=1, weight=1, scored=True, passed=True)],
        )
        if mode == "top":
            run["costUsd"] = 50
        elif mode != "missing" or number == 0:
            run["costUsd"] = cost * (0.25 if i == 0 else 0.75)
        cases.append(
            dict(
                id=task,
                name=task,
                arms={"with": [run]},
                promptMarkdown="test",
                timeoutSeconds=30,
                maxTurns=1,
                graders=[dict(type="test", name="test", weight=1, config={})],
            )
        )
    doc = dict(
        schemaVersion=1,
        partial=False,
        claudeVersion="fixture",
        startedAt=stamp,
        suite=dict(
            name="fixture",
            threshold=0,
            ablation="none",
            modelOverride="fixture",
            judgeModel="fixture",
            plugins=[dict(name="fixture", source="fixture", path="fixture")],
        ),
        cases=cases,
    )
    if mode == "top":
        doc["costUsd"] = cost
    Path(target).write_text(json.dumps(doc))


if __name__ == "__main__":
    main()
