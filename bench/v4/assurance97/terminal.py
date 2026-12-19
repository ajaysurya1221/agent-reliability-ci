"""Verify terminal dispatch and the identity of the packed Bellman policy.

At t == cap - 1, paths.paths uses decide only for the retirement score.
Its ordinary product stakes do not price the last observation. The final
verdict instead consumes the side-specific entry from final_table.
"""

from __future__ import annotations

from hashlib import sha256
from importlib import import_module

from bench.frontier import control as frontier
from bench.frontier import tables
from bench.v4 import control, scalar

BLOCK_SHA256 = "c95b2fd0c8afeb9c3900c6a3c03bc2a7f276b3ad4139540e0969193803088107"
ACTIONS_SHA256 = "51269aad45a4e5de9e57154dddfa9ff2ea80b9efb2bce9c71aa8d337141c3170"
VARIANT = control.Variant(100, True, True, True)


class ExactnessVeto(ArithmeticError):
    """A specific disagreement between independent implementations."""


def check_policy() -> None:
    """Read actual files too, even if the validator has warm caches. Never refit."""
    if (
        control.OPTIONS["bellman"] != VARIANT
        or control.BLOCK.is_symlink()
        or tables.TABLE.is_symlink()
        or sha256(control.BLOCK.read_bytes()).hexdigest() != BLOCK_SHA256
        or sha256(control.packed()).hexdigest() != BLOCK_SHA256
        or sha256(tables.TABLE.read_bytes()).hexdigest() != ACTIONS_SHA256
        or sha256(tables.arrays()).hexdigest() != tables.DIGEST
    ):
        raise ValueError("different packed Bellman policy")


def check() -> int:
    """Exercise both noise classes and every distance bin at every final pair."""
    check_policy()
    np = import_module("numpy")
    cases = 0
    for n, m in ((100, 2), (100, 3), (200, 2), (200, 3)):
        last = [frontier.final_table(n, m, side, control.BASE.terminal) for side in (0, 1)]
        for cap in range(9, 21):
            t = cap - 1
            # Test the action on each side of the strict noise threshold.
            cutoff = control.BASE.noise * n * t // 1000
            for noise in (0, 1):
                dp = np.arange(321, dtype=np.int32)
                db = dp[::-1]
                losses = dp
                gains = np.full_like(dp, cutoff + noise)
                _, _, score = control.decide(n, m, t, losses, gains, dp, db, VARIANT, cap)
                for i in range(321):
                    a, b, value = control.choose(
                        n, m, t, i, cutoff + noise, i, 320 - i, VARIANT, cap
                    )
                    executed = (int(last[0][noise, i]), int(last[1][noise, 320 - i]), int(score[i]))
                    if (a, b, value) != executed:
                        raise ExactnessVeto(f"terminal dispatch {n}/{m}/{cap}/{noise}/{i}")
                    scalar.validate_bet(n, m, 0, a, True)
                    scalar.validate_bet(n, m, 1, b, True)
                    cases += 1
    return cases
