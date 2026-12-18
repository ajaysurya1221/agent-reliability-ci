"""Exact launch-budget wrapper for the selected Apex policy. Offline research only.

The outer deadline is chosen before seeing this campaign. Inside it the original
state machine, including its 20-round statistical horizon, runs unmodified. There
is no switch for changing the initial capitals under this study's policy identity.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping, Sequence
from functools import cache
from hashlib import sha256
from pathlib import Path
from types import MappingProxyType
from typing import NamedTuple

from arci.centered import Pair
from arci.launch_ledger import HORIZON, advance, limit
from arci.schema import Verdict
from bench import apex_stop
from bench.sparse_arrays import Design

CHOICE = Path(__file__).with_name("apex_choice.json")
CHOICE_SHA256 = "1b9ad371122a866797d2fd9d05adb3dbc420125f3c835987347979111b1815a6"

BLOCK, INC, PASS, ERROR = range(4)
CODES = {
    Verdict.BLOCK: BLOCK,
    Verdict.INCONCLUSIVE: INC,
    Verdict.PASS: PASS,
    Verdict.ERROR: ERROR,
}


class Outcome(NamedTuple):
    launches: int
    code: int

    def settle(self, balance: int) -> int:
        """An error pays for its attempted launches and never earns savings."""
        if (
            type(self.code) is not int
            or self.code not in range(4)
            or type(self.launches) is not int
            or self.launches not in range(1, HORIZON + 1, 2)
            or (self.launches == 1 and self.code != INC)
        ):
            raise ValueError("invalid completed outcome")
        return advance(balance, self.launches, earn=self.code != ERROR and self.launches > 1)


@cache
def choices() -> Mapping[tuple[int, int], str]:
    raw = CHOICE.read_bytes().replace(b"\r\n", b"\n")
    if sha256(raw).hexdigest() != CHOICE_SHA256:
        raise ValueError("unexpected Apex selection")
    choice = json.loads(raw)
    found: dict[tuple[int, int], str] = {}
    for n, m in apex_stop.DESIGNS:
        key = f"{n}:{m}"
        rule = apex_stop.policy(n, m, choice["selected"][key])
        if rule.digest != choice["digests"][key] or rule.name == apex_stop.PREVIOUS:
            raise ValueError("Apex selection differs from the locked policy")
        found[n, m] = rule.name
    return MappingProxyType(found)


def selected(design: Design) -> str:
    n, m = design.tasks, design.points
    if type(n) is not int or type(m) is not int or (n, m) not in apex_stop.DESIGNS:
        raise ValueError("requires 100 or 200 tasks and a 2- or 3-point margin")
    return choices()[n, m]


def prefix(
    design: Design, rows: Iterable[Sequence[Pair]], balance: int, user_limit: int | None = None
) -> Outcome:
    """Read only admitted pairs. A decision at the deadline is still a decision."""
    rounds = (limit(balance, user_limit) - 1) // 2
    state = apex_stop.state(design.tasks, design.points, selected(design))
    iterator = iter(rows)
    for number in range(1, rounds + 1):
        row = next(iterator, None)
        if row is None:
            raise ValueError("missing admitted round")
        verdict = state.step_pairs(row)
        if state.round != number:
            raise ArithmeticError("incorrect round count")
        if state.held or verdict != Verdict.INCONCLUSIVE:
            return Outcome(1 + 2 * number, CODES[verdict])
    return Outcome(1 + 2 * rounds, INC)


def project(natural: Outcome, balance: int, user_limit: int | None = None) -> Outcome:
    """Apply a bank to one full-horizon record. Future errors are also censored."""
    n, code = natural
    if (
        type(n) is not int
        or n not in range(3, HORIZON + 1, 2)
        or type(code) is not int
        or code not in range(4)
    ):
        raise ValueError("invalid natural Apex outcome")
    cap = limit(balance, user_limit)
    if n <= cap:
        return natural
    return Outcome(cap - int(cap % 2 == 0), INC)
