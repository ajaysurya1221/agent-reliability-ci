"""Campaigns that land on a locked futility threshold, for the scalar and the shared pass.

Each campaign comes from the standard library generator alone, seeded by the SHA-256 of
apex-tuning/3/futility-edge/<tasks>:<points>/<index>, so that it exists without NumPy.
The indices below were found by a search on that tuning stream. At the named look the
smaller of the two distances of plus(0,0) equals its locked threshold exactly, or exceeds
it by one. Nothing measured on these campaigns is evidence.
"""

from __future__ import annotations

from hashlib import sha256
from random import Random

DOMAIN = "apex-tuning/3/futility-edge"
ROUNDS = 20
LOSSES = (0.0, 0.5, 0.75, 1.0, 1.25, 1.5)
Arm = list[list[int]]
# Tasks, points, campaign index, completed rounds at the look, distance above the threshold.
EDGES = (
    (100, 2, 584, 6, 0),
    (100, 2, 2888, 8, 1),
    (100, 3, 249, 6, 0),
    (100, 3, 500, 17, 1),
    (200, 2, 1205, 18, 0),
    (200, 2, 4728, 11, 1),
    (200, 3, 29, 8, 0),
    (200, 3, 28, 6, 1),
)


def campaign(n: int, m: int, index: int) -> tuple[Arm, Arm]:
    """Both arms [round][task] of one campaign with a mean loss near a multiple of the margin."""
    seed = sha256(f"{DOMAIN}/{n}:{m}/{index}".encode()).digest()
    rng = Random(int.from_bytes(seed, "big"))
    loss = rng.choice(LOSSES) * m / 100
    old: Arm = []
    new: Arm = []
    for _ in range(ROUNDS):
        x = [int(rng.random() < 0.8) for _ in range(n)]
        y = [
            int((v ^ (rng.random() < (0.01 if v else 0.04))) and rng.random() >= loss / 0.8)
            for v in x
        ]
        old.append(x)
        new.append(y)
    return old, new
