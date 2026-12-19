"""How much room can a fixed lottery over existing whole-stream policies buy?

Only the four pre-screen development files are read for performance data.
These are empirical feasibility bounds, never population or selection claims.
"""

from __future__ import annotations

from fractions import Fraction
from hashlib import sha256
from itertools import combinations

from bench import ledger_study
from bench.frontier import report, selection
from bench.frontier.beacon.publication import REGISTRATION_DIGEST

Point = tuple[Fraction, Fraction]


def upper(points: tuple[Point, ...], *, joint: bool = False) -> Fraction:
    """Bound the second coordinate subject to nonnegative first coordinate.

    If joint, maximize the smaller of the two coordinates instead. The upper
    envelope of finitely many lines is minimized at an endpoint or crossing.
    """
    if not points:
        raise ValueError("no policies")
    if not joint and max(x for x, _ in points) < 0:
        raise ValueError("infeasible first condition")
    lines = [(x - y if joint else x, y) for x, y in points]
    weights = {Fraction(0)}
    if joint:
        weights.add(Fraction(1))
    for (a, b), (c, d) in combinations(lines, 2):
        if a != c:
            w = (d - b) / (a - c)
            if w >= 0 and (not joint or w <= 1):
                weights.add(w)
    return min(max(a * w + b for a, b in lines) for w in weights)


def bounds() -> dict[str, Fraction]:
    root = selection.EVIDENCE
    protocol = selection.read(root / "selection_lock.json")["protocol"]
    if ledger_study.digest(protocol) != REGISTRATION_DIGEST:
        raise ValueError("wrong development registration")
    files = [root / f"f_{s}.json" for s in ("mixed", "contexts", "strata", "guard")]
    for f in files:
        if (
            f.is_symlink()
            or sha256(f.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            != (protocol["inputs"][f"evidence/{f.name}"])
        ):
            raise ValueError("changed development evidence")
    data = report.summarize(files)["sections"]

    def pct(section: str, group: str, arm: str) -> Fraction:
        raw = data[section]["scores"][group]["methods"][arm]
        return Fraction(100 * raw["correct"], raw["count"])

    points: list[Point] = []
    external: list[Point] = []
    for arm in report.METHODS:
        if arm == "K10":
            continue
        gain = pct("mixed", "q3", arm) - pct("mixed", "q3", "pr95") - 1
        protection = pct("mixed", "B200m2q5", arm) - pct("mixed", "B200m2q5", "apex") + 1
        gap = pct("outside", "all", arm) - pct("outside", "all", "K10")
        points.append((gain, protection))
        external.append((protection, gap))
    return {
        "joint_slack_pp": upper(tuple(points), joint=True),
        "block_slack_given_gain_pp": upper(tuple(points)),
        "embedded_vs_raw_given_block_pp": upper(tuple(external)),
    }


if __name__ == "__main__":
    for key, value in bounds().items():
        print(key, value, f"({float(value):+.6f})")
