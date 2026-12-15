"""Independent rational check of the research campaigns, including selective missingness.

Each observation is bounded by the latent observation with the same pre-round
action. We do not compare two paths that use different imputations to choose
future actions. Monte Carlo results from this module are implementation checks.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from importlib import import_module
from random import Random
from typing import Any

from arci.centered import Pair
from arci.schema import Verdict

SEED = 1320012565
METHODS = ("night_stake", "night_stop", "night_shrink", "night_best")
ADDITIONAL = ("next_predict", "next_stop", "next_best")
DESIGNS = ((100, 2), (100, 3), (200, 2), (200, 3))


def products(
    bet: tuple[Sequence[int], int, int],
    rows: Sequence[Pair],
    complete: Sequence[Pair],
    m: int,
    side: int,
    floor: Fraction,
) -> tuple[Fraction, Fraction, Fraction]:
    shifts, den, a = bet
    if type(a) is not int or not 0 <= a < 64 or den < 1 or len(shifts) != len(rows) or sum(shifts):
        raise ArithmeticError("invalid predictable stake")
    sign = 1 - 2 * side
    q = Fraction(sign * a * 100, 64 * (100 - sign * m))
    real = observed = Fraction(1)
    minimum = Fraction(1)
    for (x, (before, after), (old, new)), count in Counter(
        zip(shifts, rows, complete, strict=True)
    ).items():
        if old is None or new is None or before not in (None, old) or after not in (None, new):
            raise ValueError("bad latent completion")
        intercept = 1 + q * (Fraction(m, 100) - Fraction(x, den))
        minimum = min(minimum, intercept - sign * q)
        lower = after if after is not None else side
        upper = before if before is not None else 1 - side
        worst = intercept + q * (lower - upper)
        actual = intercept + q * (new - old)
        if worst > actual or minimum < floor:
            raise ArithmeticError("support floor or monotonicity failed")
        observed *= worst**count
        real *= actual**count
    return observed, real, minimum


def trial(rng: Random, n: int, m: int, k: int) -> tuple[list[Pair], list[Pair]]:
    # Vary background noise, sparse swaps and partial labels. Hiding a
    # success or a failure can depend on the latent observation itself.
    noise = k % 13
    data: list[Pair] = []
    masked: list[Pair] = []
    fixed = n * m // 50
    for j in range(n):
        a = int(rng.randrange(100) < 80)
        b = a ^ int(rng.randrange(100) < noise)
        if k % 4 and j < fixed:
            a, b = 1, int(rng.randrange(4) == 0 and k % 4 == 2)
        elif k % 4 in (1, 2) and j < fixed * 2:
            a, b = 0, int(rng.randrange(4) != 0 or k % 4 == 1)
        data.append((a, b))
        label: Pair = (a, b)
        if k % 5 and a != b and rng.randrange(12) == 0:
            label = (a, None) if a else (None, b)
        elif k % 11 == 0 and j < 2:
            label = (None, None)
        masked.append(label)
    return masked, data


def check(name: str, n: int, m: int, repeats: int = 128) -> dict[str, Any]:
    if name not in (*METHODS, *ADDITIONAL) or (n, m) not in DESIGNS or repeats < 1:
        raise ValueError("invalid oracle design")
    method = import_module("bench." + name)
    digest = method.policy(n, m).digest
    rng = Random(SEED + 10 * n + m)
    rounds = shifted = partial = 0
    smallest = Fraction(1)
    terminations: Counter[str] = Counter()
    for k in range(repeats):
        st = method.state(n, m)
        baseline: list[int] = []
        errors = 0
        veto = False
        expected = [Fraction(1), Fraction(1)] if n == 100 else [Fraction(5, 9), Fraction(4, 5)]
        if st.wealths() != tuple(expected) or st.round:
            raise ArithmeticError("incorrect initial budget")
        # Each research family declares its own support constraint.
        if type(st).__module__ in (
            "bench.night_stake",
            "bench.next_predict",
            "bench.next_predict_model",
        ):
            minimum = Fraction(st.rule.config.floor, 64)
        else:
            minimum = Fraction(1, 2)
        while not st.held and st.verdict == Verdict.INCONCLUSIVE:
            if st.round >= 20:
                raise ArithmeticError("launch limit")
            forecasts = st.forecast(0), st.forecast(1)
            masked, complete = trial(rng, n, m, k)
            if k % 31 == 30 and st.round == 0:
                masked[: n // 10] = [(None, None)] * (n // 10)
            if k % 31 == 29 and st.round < 2:
                masked = complete = [(0, 0)] * n
            if forecasts != (st.forecast(0), st.forecast(1)):
                raise ArithmeticError("forecast instability")
            partial += any(None in pair for pair in masked)
            for i, bet in enumerate(forecasts):
                shifted += any(bet[0])
                observed, latent, bound = products(bet, masked, complete, m, i, minimum)
                if not 0 < observed <= latent:
                    raise ArithmeticError("completion outside latent bound")
                expected[i] *= observed
                smallest = min(smallest, bound)
            before = st.round
            decision = st.step_pairs(masked)
            rounds += 1
            if (
                st.round != before + 1
                or st.wealths() != tuple(expected)
                or st.crossings != tuple(w >= 40 for w in expected)
            ):
                raise ArithmeticError("exact wealth mismatch")
            missing = sum(x is None for pair in masked for x in pair)
            errors += missing
            baseline.append(sum(a == 1 for a, _ in masked))
            veto |= Fraction(missing, 2 * n) > Fraction(1, 20)
            t = len(baseline)
            if t >= 4:
                mid = t // 2
                first = Fraction(sum(baseline[:mid]), mid * n)
                last = Fraction(sum(baseline[mid:]), (t - mid) * n)
                veto |= abs(first - last) >= Fraction(1, 5)
            passed, blocked = (w >= 40 for w in expected)
            error = Fraction(errors, 2 * n * t) > Fraction(1, 20)
            want = Verdict.INCONCLUSIVE
            if not (passed and blocked):
                if blocked:
                    want = Verdict.BLOCK
                elif error:
                    want = Verdict.ERROR
                elif passed and not veto:
                    want = Verdict.PASS
            terminal = passed or blocked or error or t == 20
            if (
                bool(st.flags) != veto
                or st.errored_arms != errors
                or st.verdict != want
                or decision != want
                or (terminal and want == Verdict.INCONCLUSIVE and not st.held)
            ):
                raise ArithmeticError("incorrect crossing, veto or insufficient-evidence status")
        terminations[st.verdict.name] += 1
    return dict(
        method=name,
        n=n,
        m=m,
        digest=digest,
        runs=repeats,
        rounds=rounds,
        partial_rounds=partial,
        shifted=shifted,
        minimum=str(smallest),
        verdicts=dict(terminations),
    )


def main() -> None:
    import argparse
    from pathlib import Path

    from bench.tuned.archive import write

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--method", action="append", choices=(*METHODS, *ADDITIONAL))
    args = cli.parse_args()
    rows = [check(name, n, m) for name in args.method or METHODS for n, m in DESIGNS]
    write(args.out, dict(seed=SEED, rows=rows, eligible_for_ci=False))
    print(
        f"Checked {sum(r['runs'] for r in rows)} paths "
        f"and {sum(r['rounds'] for r in rows)} exact updates."
    )


if __name__ == "__main__":
    main()
