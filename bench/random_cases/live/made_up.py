"""Made-up records of the live test, from chances that we assume. They test the report.

    python -m bench.random_cases.live.made_up [--times 20] [--half openai]

It prints how often each mark is reached if the chances are like those below. No call is made.
"""

from __future__ import annotations

import argparse
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from random import Random
from typing import Any

from arci.change_random_cases import CaseCampaign, build_rule
from bench.random_cases.live.design import (
    HALVES,
    LUNA,
    PROJECTS,
    TASKS,
    added,
    campaigns_of,
    part_1,
    repeats,
)
from bench.random_cases.live.report import Half, all_plays, alone, marks, rows

SHORT = {("mapbox", "oct13-old"): 34, ("mapbox", "oct13-new"): 34}
ROUNDS = 3  # so many rounds of the repeats of part 2


def tasks_of(project: str, model: str, version: str) -> int:
    tasks = SHORT.get((project, version), TASKS[project])
    return tasks // 2 if project == "mapbox" and model == LUNA else tasks  # no tool search


def chances(tasks: int, passed: float, loose: float = 0.15) -> list[float]:
    """Chances with the mean passed/tasks: most tasks nearly always pass or fail, some are loose.

    Fewer are loose if nearly all tasks pass, or the mean could not be so high.
    """
    some = round(min(loose * tasks, 2 * passed, 2 * (tasks - passed)))
    middle = [(i + 1) / (some + 1) for i in range(some)]
    sure = min(tasks - some, max(0, round(passed - sum(middle))))
    return [0.995] * sure + middle + [0.005] * (tasks - some - sure)


def record(
    half: str, chance_of: Callable[[str, str, str], Sequence[float]], seed: str
) -> dict[str, Any]:
    """A whole half of the test with both parts, in the form of record.py."""
    rng = Random(seed)
    names: dict[str, list[str]] = {}
    campaigns: dict[str, Any] = {}
    full: dict[str, Any] = {}

    def once(chance: Sequence[float]) -> str:
        return "".join("P" if rng.random() < each else "F" for each in chance)

    more = [job for job in repeats(half) if job.number <= campaigns_of(job.model) + ROUNDS]
    for job in [*part_1(half), *added(half), *more]:
        old, new = (chance_of(job.project, job.model, version) for version in (job.old, job.new))
        suite = f"{job.project} {len(old)}"
        tasks = names.setdefault(suite, [f"{job.project} {i:03}" for i in range(len(old))])
        about = {"began": 0.0, "minutes": 1.0, "usd": 0.01, "suite": suite}
        if job.what == "full":
            full[job.name] = {**about, "results": once(old)}
            continue
        first = once(old)
        rule = build_rule(
            "made-up",
            {task: (int(result == "P"), 1) for task, result in zip(tasks, first, strict=True)},
            margin="1/10",
            draw_seed=f"{rng.getrandbits(256):064x}",
        )
        state, pairs = CaseCampaign(rule), list[str]()
        while drawn := state.draw():
            case = drawn[0].case
            sides = once([old[case]]), once([new[case]])
            pairs.append(f"{case}{'o' if drawn[0].old_first else 'n'}{''.join(sides)}")
            state.settle([(int(sides[0] == "P"), int(sides[1] == "P"))])
        campaigns[job.name] = {
            **about,
            "rule": {k: v for k, v in rule.model_dump(mode="json").items() if k != "tasks"},
            "rule_sha256": rule.digest(),
            "first_run": first,
            "pairs": " ".join(pairs),
            "verdict": state.verdict.value,
            "report": state.verdict.value,
            "decided": True,
        }
    done = {"half": half, "models": list(HALVES[half]), "missing": [], "not_started": []}
    about = {"again": [], "lost_tasks": {}, "stops": [], "tasks": names}
    return {**done, **about, "campaigns": campaigns, "full": full}


def guessed(
    passed: Mapping[tuple[str, str], Mapping[str, int]],
) -> Callable[[str, str, str], list[float]]:
    return lambda project, model, version: chances(
        tasks_of(project, model, version), passed[project, model][version]
    )


def one_test(
    passed: Mapping[tuple[str, str], Mapping[str, int]], half: str, seed: int
) -> list[bool]:
    """The five marks of part 1, and then those of both parts."""
    data = record(half, guessed(passed), f"made-up test {seed}")
    plays = all_plays(Half(data, both=True), jobs=1)
    found: list[bool] = []
    for part in (Half(data), Half(data, both=True)):
        single = {project: alone([part], project) for project in PROJECTS}
        found += [mark.yes for mark in marks(rows(part, plays), single)]
    return found


def main(argv: Sequence[str] | None = None) -> None:
    from bench.random_cases.live.step_0 import PASSED

    parser = argparse.ArgumentParser()
    parser.add_argument("--times", type=int, default=20)
    parser.add_argument("--half", choices=tuple(HALVES), default="anthropic")
    args = parser.parse_args(argv)
    times = args.times
    with ProcessPoolExecutor() as pool:
        done = list(pool.map(partial(one_test, PASSED, args.half), range(times)))
    print(f"Of {times} made-up tests, so many reached each mark, and all of them:")
    for name, part in (("part 1", slice(0, 5)), ("both parts", slice(5, 10))):
        each = [sum(one) for one in zip(*(marks[part] for marks in done), strict=True)]
        print(f"{name:10}  {each}  {sum(all(marks[part]) for marks in done)}")


if __name__ == "__main__":
    main()
