"""One preselected offline rule per design, frozen before scoring.

The selector has no campaign inputs. In particular, it cannot choose a family
based on the provider, workload, disagreement, accumulated wealth or verdict.
"""

from __future__ import annotations

from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from types import ModuleType
from typing import Any

from bench import night_shrink, night_stake, night_stop, v21
from bench.centered_worlds import Result
from bench.sparse_arrays import Design
from bench.tuned.archive import dump, read

LOCK = "382bc8ad7585d5441166725bb21884184c379aa5ab8c80180b91e12f1a517390"
SELECTION = Path(__file__).with_name("night_selection.json")
FAMILIES = {"night_stop": night_stop, "night_shrink": night_shrink, "night_stake": night_stake}
NIGHT_INPUTS = (
    "bench/night_selection.json",
    *(name for module in FAMILIES.values() for name in getattr(module, "NIGHT_INPUTS", ())),
)


@lru_cache(maxsize=4, typed=True)
def chosen(n: int, points: int) -> ModuleType:
    if type(n) is not int or type(points) is not int or (n, points) not in v21.BANDS:
        raise ValueError("unsupported research design")
    manifest = read(SELECTION)
    if sha256(dump(manifest)).hexdigest() != LOCK or manifest.get("eligible_for_ci") is not False:
        raise ValueError("unexpected selection")
    key = f"{n}:{points}"
    name = manifest["designs"][key]["pick"]
    module = FAMILIES[name]
    if module.policy(n, points).digest != manifest["policies"][name][key]:
        raise ValueError("selected policy changed")
    return module


def state(n: int, points: int) -> v21.State:
    return chosen(n, points).state(n, points)


def policy(n: int, points: int) -> v21.Policy:
    return chosen(n, points).policy(n, points)


def score(d: Design, old: Any, new: Any, checks: int = 8) -> tuple[Result, int]:
    return chosen(d.tasks, d.points).score(d, old, new, checks=checks)
