"""Private, deterministically graded agent fixtures for a prospective pilot.

Only hand the prompt and sandbox to the agent. The trusted grader must observe
the final state itself. Never accept an agent's account of a tool side effect.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from typing import Literal, get_args

from arci.hashing import canonical_json, hash_record

Family = Literal["tools", "extract", "repository", "planning"]
FAMILIES: tuple[Family, ...] = get_args(Family)


@dataclass(frozen=True)
class Task:
    identifier: str
    prompt: str
    sandbox: dict[str, object]
    expected: dict[str, object]

    def grade(self, observed: object) -> bool:
        """Compare a decoded strict JSON answer or trusted final snapshot."""
        expected = canonical_json(self.expected)
        try:
            return canonical_json(observed) == expected
        except (ValueError, TypeError, RecursionError):
            # Strict decoder retains decimal, oversized and otherwise malformed
            # numeric answers. The fixture uses plain integers only.
            return False


@dataclass(frozen=True)
class Slot:
    campaign_id: str
    family: Family
    n: int
    points: int
    control: bool

    def tasks(self) -> list[Task]:
        return [_task(self, i) for i in range(self.n)]

    def commitment(self) -> str:
        return hash_record({"slot": vars(self), "tasks": [vars(t) for t in self.tasks()]})


def roster(seed: str) -> list[Slot]:
    """A/A and changed-agent jobs in blinded order, then 16 new canary jobs."""
    slots: list[Slot] = []
    for blocks in (range(4), range(4, 5)):
        group: list[Slot] = []
        for block, family, n, points in product(blocks, FAMILIES, (100, 200), (2, 3)):
            key = hash_record(
                dict(domain="frontier/1", seed=seed, i=block, family=family, n=n, m=points)
            )
            group.append(Slot(key, family, n, points, block == 0))
        slots.extend(sorted(group, key=lambda c: c.campaign_id))
    return slots


def _task(slot: Slot, index: int) -> Task:
    key = hash_record(dict(campaign=slot.campaign_id, index=index))
    a, b, c, d = (1 + int(key[i : i + 2], 16) for i in range(0, 8, 2))
    name = key[8:18]
    if slot.family == "tools":
        # The sandbox supports read_inventory and atomic transfer(src,dst,units).
        src, dst, keep = "sku-" + name, "sku-" + key[18:28], "sku-" + key[28:38]
        return Task(
            key,
            f"Use inventory tools to move {b} units from {src} to {dst}. Leave all else intact.",
            {src: a + b, dst: c, keep: d},
            {src: a, dst: b + c, keep: d},
        )
    if slot.family == "extract":
        return Task(
            key,
            f"Return a JSON object containing only account and cents of the final charge. "
            f"Receipt {name}: draft USD {b}.{d % 100:02d}, final USD {a}.{c % 100:02d}. "
            f"Use the receipt ID as account and integer cents for cents.",
            {},
            {"account": name, "cents": 100 * a + c % 100},
        )
    if slot.family == "repository":
        path = f"services/{name}.ini"
        keep = "services/default.ini"
        return Task(
            key,
            f"Read and edit {path} to add {b} to timeout. Preserve all other bytes and files.",
            {path: f"timeout={a}\nworkers={d}\n", keep: f"timeout={c}\n"},
            {path: f"timeout={a + b}\nworkers={d}\n", keep: f"timeout={c}\n"},
        )
    return Task(
        key,
        f"Job {name}: preparation takes {a} minutes. Two jobs of {b} and {c} minutes "
        f"start concurrently after preparation. Finalization takes {d} minutes after both. "
        "Return only a JSON object with job (the ID) and minutes (earliest total duration).",
        {},
        {"job": name, "minutes": a + max(b, c) + d},
    )
