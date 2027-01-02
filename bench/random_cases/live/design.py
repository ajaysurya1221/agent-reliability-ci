"""What the live test runs: the versions, the comparisons, how often, and in which order.

    python -m bench.random_cases.live.design        prints the list of jobs

Nothing for the Anthropic models was changed after the first campaign started. The entries for
the two OpenAI models in WORSE and EXTRA came later, but before their first campaign. PLAN.md says
why.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from random import Random

MARGIN = Fraction(1, 10)  # the default of ARCI
HAIKU, SONNET = "claude-haiku-5-5", "claude-sonnet-5-6"
LUNA, TERRA = "gpt-6-luna", "gpt-6.1-terra"
HALVES = {"anthropic": (HAIKU, SONNET), "openai": (LUNA, TERRA)}
SMALL = (HAIKU, LUNA)  # they play all projects, and "same" too
TASKS = {"apify": 84, "deepagents": 120, "mapbox": 58}
PROJECTS = tuple(TASKS)

# The old and the new version of the real change, and the version that is compared with itself.
CHANGE = {
    "apify": ("before-docs", "docs"),
    "deepagents": ("trim-old", "trim-new"),
    "mapbox": ("oct13-old", "oct13-new"),
}
SAME = {"apify": "docs", "deepagents": "head", "mapbox": "today"}
# The version that we made worse, and the steps to make it worse. Step 0 chose one for each model:
# the first one that lost 15 points or more, or else the last. Haiku and Luna begin with the first
# step of each project, Sonnet and Terra with the second one of Apify.
GOOD = {"apify": "head", "deepagents": "head", "mapbox": "today"}
STEPS = {
    "apify": ("head-cut", "head-ask", "head-ask-all"),
    "deepagents": ("head-short",),
    "mapbox": ("no-guidance", "no-guidance-ask", "no-guidance-ask-all"),
}
WORSE = {
    ("apify", HAIKU): "head-ask",
    ("apify", SONNET): "head-ask-all",
    ("deepagents", HAIKU): "head-short",
    ("mapbox", HAIKU): "no-guidance-ask",
    ("apify", LUNA): "head-ask",
    ("apify", TERRA): "head-ask",
    ("deepagents", LUNA): "head-short",
    ("mapbox", LUNA): "no-guidance-ask",
}
REPEATS = 10  # at most so many more campaigns for each comparison in part 2, if the money lasts


@dataclass(frozen=True)
class Comparison:
    project: str
    model: str
    kind: str  # change, worse or same, and in part 2 also later, commit, wording, tools or close
    old: str
    new: str

    @property
    def name(self) -> str:
        return f"{self.project} {self.model} {self.kind}"


def more_comparisons(small: str, large: str) -> tuple[Comparison, ...]:
    """What part 2 adds. "close" is a step of STEPS that lost less than 15 points."""
    return (
        Comparison("apify", small, "later", "docs", "head"),
        Comparison("apify", small, "close", "head", "head-cut"),
        Comparison("deepagents", small, "later", "trim-new", "head"),
        Comparison("deepagents", small, "commit", "sentence-old", "sentence-new"),
        Comparison("mapbox", small, "wording", "texts-before-oct13", "today"),
        Comparison("mapbox", small, "tools", "before-tilesets", "today"),
        Comparison("apify", large, "later", "docs", "head"),
        Comparison("apify", large, "same", "docs", "docs"),
    )


EXTRA = {half: more_comparisons(*models) for half, models in HALVES.items()}


@dataclass(frozen=True)
class Job:
    """One campaign of `arci check-change`, or one run of all tasks with one version."""

    what: str  # campaign or full
    project: str
    model: str
    old: str  # the only version of a full run
    new: str
    kind: str
    number: int

    @property
    def name(self) -> str:
        middle = self.kind if self.what == "campaign" else self.old
        return f"{self.what}-{self.project}-{self.model}-{middle}-{self.number}"


def campaigns_of(model: str) -> int:
    return 4 if model in SMALL else 3


def full_runs_of(model: str) -> int:
    return 8 if model in SMALL else 4


def comparisons(half: str) -> list[Comparison]:
    """The comparisons of part 1."""
    found: list[Comparison] = []
    for model in HALVES[half]:
        for project in PROJECTS if model in SMALL else ("apify",):
            found.append(Comparison(project, model, "change", *CHANGE[project]))
            worse = WORSE[project, model]
            found.append(Comparison(project, model, "worse", GOOD[project], worse))
            if model in SMALL:
                found.append(Comparison(project, model, "same", SAME[project], SAME[project]))
    return found


def campaign(c: Comparison, number: int) -> Job:
    return Job("campaign", c.project, c.model, c.old, c.new, c.kind, number)


def first_jobs(wanted: Sequence[Comparison], without: Sequence[Comparison] = ()) -> list[Job]:
    """The first campaigns of these comparisons, and the full runs of versions that are new."""
    found = [campaign(c, n + 1) for c in wanted for n in range(campaigns_of(c.model))]
    there = {(c.project, c.model, version) for c in without for version in (c.old, c.new)}
    versions = {(c.project, c.model, version): None for c in wanted for version in (c.old, c.new)}
    for project, model, version in versions:
        if (project, model, version) not in there:
            for number in range(1, full_runs_of(model) + 1):
                found.append(Job("full", project, model, version, version, "", number))
    return found


def shuffled(found: list[Job], name: str) -> list[Job]:
    Random(f"live test of Random Case Draw; {name}").shuffle(found)
    return found


def part_1(half: str) -> list[Job]:
    """The jobs that give the answer of the test, in the order in which they start."""
    return shuffled(first_jobs(comparisons(half)), half)


def added(half: str) -> list[Job]:
    """The jobs of part 2 that bring more comparisons."""
    return shuffled(first_jobs(EXTRA[half], comparisons(half)), f"{half}; more comparisons")


def repeats(half: str) -> list[Job]:
    """One more campaign of every comparison in each round, until the money is used."""
    found: list[Job] = []
    if EXTRA[half]:
        every = [*comparisons(half), *EXTRA[half]]
        for more in range(1, REPEATS + 1):
            one = [campaign(c, campaigns_of(c.model) + more) for c in every]
            found += shuffled(one, f"{half}; round {more} of the repeats")
    return found


def jobs(half: str) -> list[Job]:
    return [*part_1(half), *added(half), *repeats(half)]


if __name__ == "__main__":
    for half in HALVES:
        for job in jobs(half):
            print(half, job.name, job.old, job.new)
