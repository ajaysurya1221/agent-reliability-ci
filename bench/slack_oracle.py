"""Exact, offline implementation checks for the precommitted slack policies.

The reference updates use rational factors and a separate monitor. A masked
round is compared to its particular latent completion with the same bets.
These checks do not estimate power, establish conditional independence or
substitute for the directional proof.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from random import Random
from typing import Any

from arci.centered import Pair
from arci.schema import Verdict
from bench import night_oracle, slack_eval
from bench.next_stop_model import Controller
from bench.night_eval_stats import Row
from bench.slack_eval_paths import BASE, FINAL, NEW, resolve
from bench.tuned.archive import read, write

SEED = 0xAC170A
METHODS = (BASE, *NEW)
ERROR = "More than 5% of arms errored in a single round."
SHIFT = "Baseline pass rate shifted by at least 20 points between halves."
Bet = tuple[tuple[int, ...], int, int]


def path(rng: Random, n: int, m: int, k: int, t: int) -> tuple[list[Pair], list[Pair]]:
    """Force crossings, monitor equalities, vetoes and outcome-dependent masks."""
    case = k % 32
    if case >= 9:
        return night_oracle.trial(rng, n, m, k)
    complete: list[Pair]
    # Large gains and losses, with and without simultaneous error events.
    if case in (0, 1, 2, 3):
        label: Pair = (0, 1) if case % 2 == 0 else (1, 0)
        complete = [label] * n
        hidden = n // 10 if case >= 2 else 0
    elif case in (4, 5):
        complete = [(0, 0)] * n
        hidden = (n // 20 + int(case == 4)) if not t else 0
    elif case == 6:
        # A 10% second-round outage is exactly 5% cumulatively. An
        # otherwise favorable crossing on that round must be vetoed.
        complete = [(0, 1) if t else (0, 0)] * n
        hidden = n // 10 if t == 1 else 0
    else:
        # A shift of exactly 20 points across the first two halves, or
        # a full shift. Before a possible veto keep losses at the margin.
        loss = n * m // 100
        level = loss + (n // 5 if case == 7 else n - loss) * int(t >= 2)
        complete = [(int(i < level), int(loss <= i < level)) for i in range(n)]
        if t >= 4:
            complete = [(0, 1)] * n
        hidden = 0
    masked = complete.copy()
    masked[:hidden] = [(None, None)] * hidden
    return masked, complete


def snapshot(st: Any, side: int) -> Bet:
    """Copy shifts by value before the next labels are generated."""
    committed = st.actions[side]
    shifts, den, stake = st.forecast(side)
    if (
        type(den) is not int
        or den <= 0
        or type(stake) is not int
        or stake != committed
        or committed != st.actions[side]
        or len(shifts) != st.tasks
        or any(type(v) is not int for v in shifts)
    ):
        raise ArithmeticError("forecast disagrees with the committed action")
    return tuple(shifts), den, stake


def verdict(crossings: tuple[bool, bool], error: bool, veto: bool) -> Verdict:
    passed, blocked = crossings
    if passed and blocked:
        return Verdict.INCONCLUSIVE
    if blocked:
        return Verdict.BLOCK
    if error:
        return Verdict.ERROR
    if passed and not veto:
        return Verdict.PASS
    return Verdict.INCONCLUSIVE


@dataclass
class Reference:
    n: int
    baseline: list[int] = field(default_factory=lambda: [0])
    flags: list[str] = field(default_factory=list)
    missing: int = 0
    losses: int = 0
    gains: int = 0

    def observe(self, labels: Sequence[Pair]) -> int:
        if len(labels) != self.n:
            raise ValueError("incomplete reference round")
        count = sum(v is None for pair in labels for v in pair)
        self.missing += count
        self.losses += labels.count((1, 0))
        self.gains += labels.count((0, 1))
        self.baseline.append(self.baseline[-1] + sum(x == 1 for x, _ in labels))
        if F(count, 2 * self.n) > F(1, 20) and ERROR not in self.flags:
            self.flags.append(ERROR)
        t = len(self.baseline) - 1
        if t >= 4 and SHIFT not in self.flags:
            k = t // 2
            first = F(self.baseline[k], k * self.n)
            second = F(self.baseline[t] - self.baseline[k], (t - k) * self.n)
            if abs(first - second) >= F(1, 5):
                self.flags.append(SHIFT)
        return count

    def compare(self, st: Any, decision: Verdict, capital: list[F]) -> None:
        t = len(self.baseline) - 1
        crossing = capital[0] >= 40, capital[1] >= 40
        error = F(self.missing, 2 * self.n * t) > F(1, 20)
        expected = verdict(crossing, error, bool(self.flags))
        held = expected == Verdict.INCONCLUSIVE and (
            any(crossing) or t == 20 or st.actions == (0, 0)
        )
        if (
            st.round != t
            or st.wealths() != tuple(capital)
            or st.crossings != crossing
            or any(
                b <= 0 or a * value.denominator != b * value.numerator
                for (a, b), value in zip(st.wealth_ratios(), capital, strict=True)
            )
            or tuple(self.flags) != st.flags
            or st.errored_arms != self.missing
            or self.baseline != st.baseline
            or self.losses != st.losses
            or self.gains != st.gains
            or decision != expected
            or st.verdict != expected
            or st.held != held
        ):
            raise ArithmeticError("capital, crossing, monitor or terminal state mismatch")


def check(
    name: str, n: int, m: int, repeats: int = 128, *, selected: dict[str, str] | None = None
) -> Row:
    if (n, m) not in night_oracle.DESIGNS or type(repeats) is not int or repeats < 1:
        raise ValueError("invalid oracle design")
    if name == FINAL and selected is None:
        raise ValueError("selected policy requires a scored registration")
    method = resolve(name, n, m, selected or {})
    policy = method.policy(n, m)
    # The only original continuation rule in the incumbent uses the
    # one-half projection. All other rules declare their floor in units of 1/64.
    units = 32 if isinstance(policy, Controller) else policy.config.floor
    if type(units) is not int or not 0 < units < 64:
        raise ArithmeticError("missing or invalid support floor")
    floor, minimum = F(units, 64), F(1)
    counters: Counter[str] = Counter()
    outcomes: Counter[str] = Counter()
    for k in range(repeats):
        # Holding each path's stream fixed avoids earlier stops shifting later draws.
        rng = Random(SEED + 10 * n + m + 10000 * k)
        st = method.state(n, m)
        ref = Reference(n)
        capital = [F(1), F(1)] if n == 100 else [F(5, 9), F(4, 5)]
        if (
            st.round != 0
            or st.policy.digest != policy.digest
            or st.wealths() != tuple(capital)
            or st.held
            or st.verdict != Verdict.INCONCLUSIVE
        ):
            raise ArithmeticError("incorrect initial state")
        while not st.held and st.verdict == Verdict.INCONCLUSIVE:
            if st.round >= 20:
                raise ArithmeticError("launch limit")
            bets = snapshot(st, 0), snapshot(st, 1)
            masked, complete = path(rng, n, m, k, st.round)
            if bets != (snapshot(st, 0), snapshot(st, 1)):
                raise ArithmeticError("unstable pre-round forecasts")
            for i, bet in enumerate(bets):
                observed, latent, bound = night_oracle.products(bet, masked, complete, m, i, floor)
                if not 0 < observed <= latent:
                    raise ArithmeticError("masked factor exceeds latent factor")
                capital[i] *= observed
                minimum = min(minimum, bound)
                counters["shifted_bets"] += any(bet[0])
                counters["strict_completions"] += observed < latent
            missing = ref.observe(masked)
            counters["rounds"] += 1
            counters["partial_rounds"] += missing > 0
            counters["missing_arms"] += missing
            ref.compare(st, st.step_pairs(masked), capital)
        outcomes[st.verdict.name] += 1
        counters["error_flags"] += ERROR in ref.flags
        counters["shift_flags"] += SHIFT in ref.flags
        counters["held_crossings"] += st.held and any(st.crossings)
        counters["early_retirements"] += st.held and not any(st.crossings) and st.round < 20
        try:
            st.step_pairs([(0, 0)] * n)
        except ValueError:
            ref.compare(st, st.verdict, capital)
        else:
            raise ArithmeticError("continued after a terminal decision or hold")
    return dict(
        method=name,
        n=n,
        m=m,
        digest=policy.digest,
        runs=repeats,
        floor=str(floor),
        minimum_factor=str(minimum),
        counts=dict(counters),
        verdicts=dict(outcomes),
    )


def audit(
    methods: tuple[str, ...] = (), repeats: int = 128, registration: Row | None = None
) -> Row:
    selected = None
    if registration is not None:
        p = slack_eval.verify(registration)
        allowed = tuple(p["policies"])
        if p["mode"] == "scored":
            selected = p["choice"]["selected"]
            allowed += (FINAL,)
        methods = methods or tuple(p["candidates"])
    else:
        allowed = METHODS
        methods = methods or METHODS
    if set(methods) - set(allowed) or len(set(methods)) != len(methods):
        raise ValueError("unregistered or duplicate method")
    rows = [
        check(name, n, m, repeats, selected=selected)
        for name in methods
        for n, m in night_oracle.DESIGNS
    ]
    counts: Counter[str] = Counter()
    outcomes: Counter[str] = Counter()
    for row in rows:
        counts.update(row["counts"])
        outcomes.update(row["verdicts"])
    pins = {
        path.name: sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        for path in (Path(__file__), Path(night_oracle.__file__))
    }
    return dict(
        seed=SEED,
        eligible_for_ci=False,
        registration=registration and registration["registration"],
        oracle_sources=pins,
        runs=sum(r["runs"] for r in rows),
        counts=dict(counts),
        verdicts=dict(outcomes),
        minimum_factor=str(min(F(r["minimum_factor"]) for r in rows)),
        rows=rows,
    )


def main(argv: Sequence[str] | None = None) -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--registration", type=Path)
    cli.add_argument("--method", action="append", choices=(*METHODS, FINAL))
    cli.add_argument("--repeats", type=int, default=128)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args(argv)
    doc = read(args.registration) if args.registration else None
    report = audit(tuple(args.method or ()), args.repeats, doc)
    if args.out:
        write(args.out, report)
        print("Checked", report["runs"], "paths and", report["counts"]["rounds"], "rounds")
    else:
        print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
