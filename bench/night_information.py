"""Information ceilings for the 80 independent endpoint cells.

Run with python -m bench.night_information --out NEW.json. All inputs are
specified here. The noisy paired cells follow the iid law of v21_worlds.
No agent, sampling code or external statistical library is used.

P is the endpoint law and Q is a concrete iid null at equality, where both
directional false declarations must be controlled. A task reveals both
binary labels. Q can change the baseline success rate since the directional
null constrains average loss alone. We retain the conditional distribution
of the two kinds of tie, hence no information in the four labels is omitted.

Assume one unscored discovery launch with identical law under P and Q, no
side information distinguishing them, and fresh independent tasks within
each paired round and across rounds. Sampling and decision rules, including
any randomization, must be identical functions of the observed past in
the two worlds. For T completed paired rounds, the KL chain rule adds
Pr_P(T >= t) n KL(P || Q) at step t. Thus for the stopped experiment

    KL(stopped P || stopped Q) <= E_P[T] n KL(P || Q).

Equality holds for a full transcript. Data processing also applies when
only a coarsening is retained. With power s for the correct endpoint event
and probability q <= alpha of that event under Q, binary data processing
gives kl(s || alpha) <= kl(s || q) <= E_P[T] n KL(P || Q) when s >= alpha.
If s < alpha the upper bound is automatic. The power ceiling assumes at
most 9.5 expected paired rounds at this particular alternative. Equivalently
this is at most 20 expected launches using 1 + 2 T. Inverting at 94% gives
a necessary mean cost without this cap. Neither bound implies attainability.

All calculations use exact rational arithmetic. A finite series with an
explicit tail encloses every logarithm. Rounding always enlarges a ceiling
or reduces a necessary cost. The iid assumptions concern these specified
laws only. The bounds do not describe historical bootstrap panels.
"""

from __future__ import annotations

import argparse
import json
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from itertools import product
from pathlib import Path
from typing import Any

VERSION = "night-information/1"
NOISE = (10, 20, 30, 35, 40, 50, 55, 60, 70, 80)
ALPHA = F(1, 40)
TARGET = F(47, 50)
ROUNDS = F(19, 2)
GRID = 10**12
TERMS = 18
Law = tuple[F, F, F, F]


def endpoint(m: int, noise: int, j: int) -> Law:
    """Order is old/new equal to 10, 01, 11 and 00 respectively."""
    if (
        any(type(v) is not int for v in (m, noise, j))
        or m not in (2, 3)
        or noise not in NOISE
        or j not in (0, 8)
    ):
        raise ValueError("expected a registered iid endpoint")
    loss = noise + 5 * j * m
    return F(loss, 2000), F(noise, 2000), F(1600 - loss, 2000), F(400 - noise, 2000)


def boundary(p: Law, m: int) -> Law:
    """Return a feasible null using bisection on Q(gain) to tighten the bound.

    With z = Q(gain) and d = m/100, Q(loss) = z+d and Q(tie) = 1-d-2z.
    Minimizing over the split of ties gives Q(11 | tie) = P(11 | tie).
    The derivative of KL as a function of z is strictly increasing. Any
    interior grid point is a valid witness even without exact optimality.
    """
    loss, gain, passed, failed = p
    ties = passed + failed
    d = F(m, 100)
    lo, hi = 0, (GRID - m * (GRID // 100)) // 2
    while hi - lo > 1:
        k = (lo + hi) // 2
        z = F(k, GRID)
        slope = 2 * ties / (1 - d - 2 * z) - loss / (z + d) - gain / z
        if slope < 0:
            lo = k
        else:
            hi = k
    z = F(hi, GRID)
    remaining = 1 - d - 2 * z
    q = (z + d, z, remaining * passed / ties, remaining * failed / ties)
    if min(q) <= 0 or sum(q) != 1 or q[0] - q[1] != d:
        raise ArithmeticError("invalid boundary witness")
    return q


def _unit_log(x: F) -> tuple[F, F]:
    """Bound log x for 1 <= x <= 2 by a positive atanh series."""
    if not 1 <= x <= 2:
        raise ValueError("logarithm outside reduced range")
    z = (x - 1) / (x + 1)
    square = z * z
    power = z
    lower = F(0)
    for i in range(TERMS):
        lower += 2 * power / (2 * i + 1)
        power *= square
    # Replace each denominator in the omitted tail by its minimum.
    return lower, lower + 2 * power / ((2 * TERMS + 1) * (1 - square))


LOG_TWO = _unit_log(F(2))


@lru_cache(maxsize=8192)
def log_interval(x: F) -> tuple[F, F]:
    if x <= 0:
        raise ValueError("expected positive rational")
    k = x.numerator.bit_length() - x.denominator.bit_length()
    y = x / (F(2) ** k)
    if y < 1:
        k -= 1
        y *= 2
    a, b = _unit_log(y)
    c, d = LOG_TWO if k >= 0 else LOG_TWO[::-1]
    return a + k * c, b + k * d


def binary_lower(s: F, alpha: F) -> F:
    """Lower bound for binary kl(s || alpha), in nats."""
    if not 0 <= s <= 1 or not 0 < alpha < 1:
        raise ValueError("invalid binary probabilities")
    first = s * log_interval(s / alpha)[0] if s else F(0)
    second = (1 - s) * log_interval((1 - s) / (1 - alpha))[0] if s < 1 else F(0)
    return first + second


def decimal(x: F, digits: int, *, upper: bool) -> str:
    if x < 0 or digits < 1:
        raise ValueError("nonnegative quantity and positive precision required")
    scale = 10**digits
    ticks = (
        -((-x.numerator * scale) // x.denominator)
        if upper
        else x.numerator * scale // x.denominator
    )
    whole, part = divmod(ticks, scale)
    return f"{whole}.{part:0{digits}d}"


def bounds(info: F, alpha: F) -> tuple[str, str]:
    """Outward-rounded power and necessary launch cost at the fixed target."""
    if info <= 0 or not 0 < alpha < TARGET:
        raise ValueError("invalid information or error rate")
    ticks = 10**8
    lo, hi = int(alpha * ticks), ticks
    # A candidate above alpha is ruled out only when its lower KL bound
    # already exceeds the upper information budget. Otherwise retain it.
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if binary_lower(F(mid, ticks), alpha) > info:
            hi = mid
        else:
            lo = mid
    required = 1 + 2 * ROUNDS * binary_lower(TARGET, alpha) / info
    return decimal(F(hi, ticks), 8, upper=True), decimal(required, 8, upper=False)


def cell(n: int, m: int, noise: int, j: int) -> dict[str, Any]:
    if type(n) is not int or n not in (100, 200):
        raise ValueError("unregistered task count")
    p = endpoint(m, noise, j)
    q = boundary(p, m)
    kl = sum((a * log_interval(a / b)[1] for a, b in zip(p, q, strict=True)), F(0))
    kl_upper = decimal(kl, 15, upper=True)
    info = ROUNDS * n * F(kl_upper)
    alpha = ALPHA if n == 100 else F(1, 72 if j == 0 else 50)
    power, cost = bounds(info, alpha)
    generic_power, generic_cost = (power, cost) if alpha == ALPHA else bounds(info, ALPHA)
    return dict(
        n=n,
        m=m,
        noise=noise,
        j=j,
        direction="PASS" if j == 0 else "BLOCK",
        p=list(map(str, p)),
        q=list(map(str, q)),
        task_kl_upper=kl_upper,
        information_upper=decimal(info, 16, upper=True),
        alpha=str(alpha),
        power_upper=power,
        launches_lower_94=cost,
        power_upper_025=generic_power,
        launches_lower_94_025=generic_cost,
    )


def report() -> dict[str, Any]:
    source = Path(__file__).read_bytes().replace(b"\r\n", b"\n")
    return dict(
        version=VERSION,
        eligible_for_ci=False,
        source_sha256=sha256(source).hexdigest(),
        scope="Independent iid noise endpoints. One unscored, uninformative discovery, no "
        "side information. Ceilings assume at most 9.5 paired rounds in expectation "
        "at the alternative. The 94% cost lower bound relaxes that budget.",
        order=["10", "01", "11", "00"],
        labels="baseline/candidate",
        probabilities="P endpoint and Q directional null at equality. Exact fractions.",
        units="Nats. Power fractions rounded up and launch requirements rounded down. "
        "The _025 columns use 1/40 in every design.",
        target=str(TARGET),
        paired_rounds=str(ROUNDS),
        grid=GRID,
        log_terms=TERMS,
        rows=[cell(*args) for args in product((100, 200), (2, 3), NOISE, (0, 8))],
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    data = json.dumps(report(), sort_keys=True, separators=(",", ":"), allow_nan=False)
    with args.out.open("xb") as f:
        f.write(data.encode("ascii") + b"\n")


if __name__ == "__main__":
    main()
