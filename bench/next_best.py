"""Fixed design-only choice among the two intermittent predictors and the prior rule."""

from __future__ import annotations

from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from types import ModuleType
from typing import Any

from bench import next_predict, next_stop, night_best, v21
from bench.centered_worlds import Result
from bench.sparse_arrays import Design
from bench.tuned.archive import dump, read

LOCK = "aebb842ac00cb8799146d43c4011689862b38fb930b2f0a395eeb8f505175562"
NEXT_INPUTS = ("bench/next_selection.json",)
SELECTION = Path(__file__).with_name("next_selection.json")
FAMILIES = {"next_predict": next_predict, "next_stop": next_stop, "night_best": night_best}


@lru_cache(maxsize=4, typed=True)
def chosen(n: int, points: int) -> ModuleType:
    if type(n) is not int or type(points) is not int or (n, points) not in v21.BANDS:
        raise ValueError("unsupported research design")
    doc = read(SELECTION)
    if sha256(dump(doc)).hexdigest() != LOCK or doc["eligible_for_ci"] is not False:
        raise ValueError("unrecognized second selection")
    key = f"{n}:{points}"
    name = doc["designs"][key]["pick"]
    family = FAMILIES[name]
    if family.policy(n, points).digest != doc["policies"][name][key]:
        raise ValueError("changed policy")
    return family


def policy(n: int, points: int) -> v21.Policy:
    return chosen(n, points).policy(n, points)


def state(n: int, points: int) -> v21.State:
    return chosen(n, points).state(n, points)


def score(d: Design, old: Any, new: Any, checks: int = 8) -> tuple[Result, int]:
    return chosen(d.tasks, d.points).score(d, old, new, checks=checks)
