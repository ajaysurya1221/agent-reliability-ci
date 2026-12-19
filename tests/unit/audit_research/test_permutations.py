"""Verify the packed Monte Carlo implementation against a small direct slot calculation."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from fractions import Fraction
from itertools import pairwise, permutations
from random import Random

from research.audit.permutations import SEED, diagnostics, holm
from research.audit.records import Submission, Trial


def test_holm_monotone_ties_and_cap() -> None:
    assert holm([1, 4, 4, 5, 96], 100) == [5, 16, 16, 16, 96]
    assert holm([65, 65, 82], 100) == [100, 100, 100]


def test_permutation_against_direct_unpacked_fixed_slots() -> None:
    # Each task is observed in five slots. Their chronological order interleaves.
    outcomes = ["pfeff", "ppepf", "epfpp"]
    flags = ["nnnyy", "nnyny", "yynnn"]
    start = datetime(2026, 1, 1, tzinfo=UTC)
    rows = tuple(
        tuple(
            Trial(
                "j",
                str(i),
                start + timedelta(seconds=j * 3 + i),
                {"p": "pass", "e": "error", "f": "fail"}[token],
                flags[i][j] == "y",
                "checksum",
                None,
            )
            for j, token in enumerate(task)
        )
        for i, task in enumerate(outcomes)
    )
    s = Submission("s00", "illustration", rows, 0)
    rng = Random(SEED + ":" + s.name)
    orders = list(permutations(range(5)))

    def direct(permute: bool) -> list[Fraction]:
        raw = [0] * 5
        graded = [0] * 5
        denom = [0] * 5
        residuals: dict[datetime, tuple[int, int]] = {}
        for row in rows:
            order = rng.choice(orders) if permute else orders[0]
            shuffled = [row[j] for j in order]
            observed = iter(t for t in shuffled if not t.error)
            for j, (slot, t) in enumerate(zip(row, shuffled, strict=True)):
                raw[j] += t.passed
                if not slot.error:
                    denom[j] += 1
                    graded[j] += next(observed).passed
                residuals[slot.start] = (
                    5 * int(t.passed) - sum(v.passed for v in row),
                    5 * int(t.timeout) - sum(v.timeout for v in row),
                )
        rates = [Fraction(g, n) for g, n in zip(graded, denom, strict=True)]
        by_time = [residuals[t] for t in sorted(residuals)]
        return [
            Fraction(sum(v * v for v in raw)),
            Fraction(5 * sum(q * q for q in rates) - sum(rates) ** 2),
            *(Fraction(sum(x[c] * y[c] for x, y in pairwise(by_time))) for c in (0, 1)),
        ]

    obs = direct(False)
    n = 401
    simulated = [direct(True) for _ in range(n)]
    expected = [sum(v[i] >= value for v in simulated) for i, value in enumerate(obs)]
    got = diagnostics(s, n)
    assert [got[k] for k in ("round", "graded", "lag", "timeout")] == expected
