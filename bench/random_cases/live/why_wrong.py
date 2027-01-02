"""Looks at one campaign with a wrong verdict. Was it bad luck, and how often does that happen?

    python -m bench.random_cases.live.why_wrong CAMPAIGN [--half openai] [--plays 3000]

It makes every draw of the campaign again. It counts how often the tasks were drawn that the new
version has lost, and how often that was to be expected. Then it plays new campaigns of the same
comparison. In these, each task passes as often as in the recorded full runs.
"""

from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path
from typing import Any

from arci.change_random_cases import CaseCampaign, RandomCasesRule
from arci.schema import Verdict
from bench.random_cases.live.design import HALVES, jobs
from bench.random_cases.live.report import split

HERE = Path(__file__).parent
BROKEN = 0.9  # a task that lost at least 90 points between the two versions


def chances(data: dict[str, Any], start: str) -> list[float]:
    """How often each task passed in the full runs of one version."""
    runs = [
        run["results"] for name, run in data["full"].items() if name.rpartition("-")[0] == start
    ]
    return [sum(run[at] == "P" for run in runs) / len(runs) for at in range(len(runs[0]))]


def drawn(
    entry: dict[str, Any], rule: RandomCasesRule, broken: Sequence[int]
) -> tuple[int, float, float]:
    """How often the broken tasks were drawn, how often that was to be expected, and the chance of
    so few or fewer, if each draw had kept the chance that it had."""
    state = CaseCampaign(rule, digest=entry["rule_sha256"])
    seen, expected, few = 0, 0.0, [1.0]
    for task, _, old, new in split(entry["pairs"]):
        state.draw()
        chance = float(sum(state.accounts.chance(case) for case in broken))
        seen, expected = seen + (task in broken), expected + chance
        few = [a * (1 - chance) + b * chance for a, b in zip([*few, 0.0], [0.0, *few], strict=True)]
        state.settle([None if "E" in old + new else (int(old == "P"), int(new == "P"))])
    return seen, expected, sum(few[: seen + 1])


def play(rule: dict[str, Any], old: Sequence[float], new: Sequence[float], seed: int) -> str:
    """One new campaign. The first run of all tasks is new too."""
    luck = random.Random(seed)
    first = [int(luck.random() < chance) for chance in old]
    state = CaseCampaign(
        RandomCasesRule.from_mapping({**rule, "old_passes": first}),
        digest=f"{luck.getrandbits(256):064x}",
    )
    while pairs := state.draw():
        state.settle(
            [(int(luck.random() < old[p.case]), int(luck.random() < new[p.case])) for p in pairs]
        )
    return state.verdict.value


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("campaign")
    parser.add_argument("--half", choices=sorted(HALVES), default="openai")
    parser.add_argument("--folder", type=Path, default=HERE / "result")
    parser.add_argument("--plays", type=int, default=3000)
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args(argv)
    data = json.loads((args.folder / f"{args.half}.json").read_text(encoding="utf-8"))
    job = next(job for job in jobs(args.half) if job.name == args.campaign)
    entry = data["campaigns"][args.campaign]
    rule = {**entry["rule"], "tasks": data["tasks"][entry["suite"]]}
    old, new = (
        chances(data, f"full-{job.project}-{job.model}-{version}") for version in (job.old, job.new)
    )
    broken = [at for at, (a, b) in enumerate(zip(old, new, strict=True)) if a - b >= BROKEN]
    seen, expected, few = drawn(entry, RandomCasesRule.from_mapping(rule), broken)
    print(f"{args.campaign}: {entry['verdict']} after {len(entry['pairs'].split())} pairs")
    print(f"tasks: {len(old)}, loss: {100 * (sum(old) - sum(new)) / len(old):.1f} points")
    print(f"tasks that the new version lost: {len(broken)}")
    print(f"drawn: {seen} times, expected: {expected:.1f}, chance of so few: {100 * few:.2f}%")
    with ProcessPoolExecutor(args.jobs) as pool:
        found = Counter(pool.map(partial(play, rule, old, new), range(args.plays), chunksize=20))
    for verdict in Verdict:
        print(f"{verdict.value}: {found[verdict.value]} of {args.plays} new campaigns")


if __name__ == "__main__":
    main()
