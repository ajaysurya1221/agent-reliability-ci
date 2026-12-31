"""Run the same bets and complete paths through ARCI and the proved executable rule.

Run from the pinned checkout with PYTHONPATH=src:. using
python -m bench.random_order.lean.compare. No expected result is an input to Lean.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from itertools import product
from pathlib import Path
from random import Random
from typing import NamedTuple
from unittest.mock import patch

from arci import random_order_offers as ref
from arci.change_random_order import (
    RandomOrderRule,
    RandomOrderState,
    _reached,  # pyright: ignore[reportPrivateUsage]
    build_rule,
)
from arci.random_order_bets import Forecasts, Play, Side
from arci.random_order_offers import (
    SCALE,
    UNIT,
    Bet,
    Boundary,
    CaseList,
    Choice,
    CountBet,
    IllegalBet,
    Order,
    OrderBet,
    Pair,
    SlackBet,
    Total,
)
from arci.schema import Verdict
from arci.suite_stats import SuitePlanError
from bench.random_order.lean import samples

ROOT = Path(__file__).resolve().parent
EXE = ROOT / ".lake" / "build" / "bin" / "arci_rule"
ORDERS: tuple[Order, Order] = (0, 1)
FAMILIES = sorted(set(samples.FAMILIES))
Test = tuple[str, str]  # request, reference output


def batch(tests: list[Test]) -> None:
    data = "".join(line + "\n" for line, _ in tests)
    out = subprocess.run([EXE], input=data, text=True, capture_output=True, check=False)
    if out.returncode:
        raise SystemExit(f"Lean exited with {out.returncode}\n{out.stderr}")
    for (line, expected), actual in zip(tests, out.stdout.splitlines(), strict=True):
        if expected != actual:
            raise SystemExit(f"Disagreement on {line}\nPython or page {expected}\nLean {actual}")


def compare(title: str, tests: list[Test], size: int = 1500) -> str:
    """Independent subprocesses. Fingerprints summarize the entire input and output."""
    total = hashlib.sha256()
    for line, expected in tests:
        total.update(f"{line}\n{expected}\n".encode("ascii"))
    workers = max(1, min(3, int(os.environ.get("LEAN_NUM_THREADS", "3"))))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        groups = (tests[i : i + size] for i in range(0, len(tests), size))
        list(pool.map(batch, groups))
    print(f"{title} matched {len(tests)} requests, SHA-256 {total.hexdigest()}", flush=True)
    return total.hexdigest()


def forecast(f: CaseList | Total) -> str:
    return f"{'L' if isinstance(f, CaseList) else 'T'} {f[0]} {f[1]} {f.pay}"


def encode(b: Bet) -> str:
    if isinstance(b, OrderBet):
        return f"F {forecast(b.forecasts[0])} {forecast(b.forecasts[1])}"
    if isinstance(b, SlackBet):
        (a, b1), (c, d) = b.lists
        return f"S {a} {b1} {c} {d}"
    (a, b1), (c, d) = b.limits
    tag = f"A {b.use}" if b.need is None else f"W {b.use} {b.need[0]} {b.need[1]}"
    return f"{tag} {a} {b1} {c} {d}"


def family(b: Bet) -> str:
    if isinstance(b, OrderBet):
        return "".join("L" if isinstance(f, CaseList) else "T" for f in b.forecasts)
    if isinstance(b, CountBet):
        return "A" if b.need is None else "W"
    return "S"


def encode_choice(c: Choice | None) -> str:
    if c is None:
        return "K"
    if c.other is not None:
        if c.share == 0:
            raise ValueError("A supplied zero-share bet must be excluded from the comparison")
        return f"2 {c.cash} {c.share} {encode(c.bet)} {encode(c.other)}"
    return f"1 {c.cash} {c.share} {encode(c.bet)}"


def digits(row: list[int]) -> str:
    return "".join(map(str, row))


def signs(row: list[int], side: Side) -> tuple[int, int]:
    good = sum(1 << i for i, c in enumerate(row) if c == 1 + side)
    bad = sum(1 << i for i, c in enumerate(row) if c == 2 - side or c >= 4)
    return good, bad


class Payment(NamedTuple):
    n: int
    offset: int
    bet: CountBet
    order: Order
    good: int
    bad: int
    paid: int


class Run:
    """The sample and all summary counters are constructed afresh on every run."""

    def __init__(self) -> None:
        self.legal = Counter[str]()
        self.illegal = Counter[str]()
        self.distinct = set[tuple[int, str]]()
        self.direct = Counter[str]()
        self.count_payments: list[Payment] = []
        self.choices = Counter[str]()
        self.chosen = Counter[str]()
        self.individual: list[Test] = []
        self.verdicts = Counter[str]()
        self.looks = Counter[str]()
        self.plans = set[tuple[int, int]]()

    def bets(self, repetitions: int) -> list[Test]:
        rng = Random(samples.BET_SEED)
        tests: list[Test] = []
        for i, (n, k, m, side, b) in enumerate(samples.trials(rng, repetitions)):
            r = ref.offsets(n, m)[side]
            self.distinct.add((n, encode(b)))
            start = f"B {n} {k} {m.numerator} {m.denominator} {1 - side} {encode(b)}"
            try:
                ref.check(n, r, b)
            except IllegalBet:
                legal = False
            else:
                legal = True
            (self.legal if legal else self.illegal)[family(b)] += 1
            self.direct["PASS" if side == 0 else "BLOCK"] += 1
            for e in ORDERS:
                clean, hidden = samples.observations(rng, n, side, b, e, i == 0)
                for row in (clean, hidden):
                    good, bad = signs(row, side)
                    try:
                        paid = ref.pay(n, r, Choice(0, b), e, good, bad)
                    except IllegalBet:
                        assert not legal
                        answer = "ILLEGAL"
                    else:
                        assert legal and 0 <= paid <= 2 * UNIT
                        if i == 0 and e == 0 and row == clean:
                            assert paid == UNIT
                        answer = f"OK {paid}"
                        self.direct["payments"] += 1
                        self.direct["positive"] += int(paid > 0)
                        if isinstance(b, CountBet):
                            self.count_payments.append(Payment(n, r, b, e, good, bad, paid))
                    tests.append((f"{start} {1 - e} {digits(row)}", answer))
        return tests

    def record(
        self, c: Choice | None, n: int, k: int, m: Fraction, e: Order, row: list[int], side: Side
    ) -> None:
        if c is None:
            self.choices["keep"] += 1
            return
        self.choices["one" if c.other is None else "split"] += 1
        self.choices["cash positive"] += int(c.cash > 0)
        r = ref.offsets(n, m)[side]
        good, bad = signs(row, side)
        for b in (c.bet, c.other):
            if b is not None:
                self.chosen[family(b)] += 1
                # A rounded balance alone can conceal a discrepancy in a small stake.
                paid = ref.pay(n, r, Choice(0, b), e, good, bad)
                head = f"B {n} {k} {m.numerator} {m.denominator} {1 - side}"
                self.individual.append((f"{head} {encode(b)} {1 - e} {digits(row)}", f"OK {paid}"))
                if isinstance(b, CountBet):
                    self.count_payments.append(Payment(n, r, b, e, good, bad, paid))

    def campaigns(self, repetitions: int) -> list[Test]:
        rng = Random(samples.CAMPAIGN_SEED)
        tests: list[Test] = []
        for n in range(1, 31):
            for j in range(repetitions):
                k = 6 + (13 * j + 3 * n) % 35
                rule = plan(rng, n, k)
                state = RandomOrderState(rule)
                m = Fraction(rule.margin)
                play = Recorded(n, k, m)
                state.play = play
                fields = [f"C {n} {k} {m.numerator} {m.denominator}"]
                seen: list[str] = []
                for t in range(1, k + 1):
                    old = rule.old_first(t)
                    e: Order = 0 if old else 1
                    row = samples.campaign_row(rng, n, j, t, old, rule.max_errored_pairs)
                    pairs: list[Pair] = [None if c >= 4 else (c >> 1, c & 1) for c in row]
                    live = state.verdict == Verdict.INCONCLUSIVE
                    play.decisions.clear()
                    look = state.advance(pairs)
                    assert look.old_first == old and look.round == t
                    if live:
                        assert [s for s, _ in play.decisions] == [0, 1]
                        for side, c in play.decisions:
                            self.record(c, n, k, m, e, row, side)
                            fields.append(encode_choice(c))
                        self.looks["played"] += 1
                        self.looks["played with losses"] += int(None in pairs)
                    else:
                        assert not play.decisions
                        self.looks["frozen"] += 1
                        fields.append("K K")
                    fields.append(f"{int(old)} {digits(row)}")
                    v = look.verdict.value
                    if look.verdict == Verdict.INCONCLUSIVE and t < k:
                        v = "RUNNING"  # the page distinguishes a live prefix from the final look
                    a, b = play.wealth
                    seen.append(f"{play.round} {look.errored_pairs} {a} {b} {v}")
                self.verdicts[state.verdict.value] += 1
                self.plans.add((n, k))
                tests.append((" ".join(fields), " | ".join(seen)))
        return tests


def plan(rng: Random, n: int, k: int) -> RandomOrderRule:
    seed = f"{rng.getrandbits(256):064x}"
    tasks = [f"case{i}" for i in range(n)]
    # Every recorded plan also passes ARCI's separate, draw-independent preflight.
    first = rng.randrange(len(samples.MARGINS))
    for m in samples.MARGINS[first:]:
        rule = build_rule("lean-random-order", tasks, k, margin=m, order_seed=seed)
        try:
            rule.check_plan()
        except SuitePlanError:
            continue
        return rule
    raise ValueError(f"No feasible plan for {n}, {k}")


class Recorded(Play):
    """Observe the actual two calls made before Play.advance reads the current pairs."""

    def __init__(self, n: int, k: int, m: Fraction) -> None:
        super().__init__(n, k, m)
        self.decisions: list[tuple[Side, Choice | None]] = []

    def _stake(self, side: Side, forecasts: Forecasts | None) -> Choice | None:
        c = super()._stake(side, forecasts)
        self.decisions.append((side, c))
        return c


class Query(NamedTuple):
    n: int
    a: int
    b: int
    d: int
    o: int
    x: int

    def line(self) -> int:
        """Independent page test for the line. The slope sign is monotone up to the cut."""
        from bench.random_order.lean.exact_count import dh, h

        n, a, b, d, o, x = self
        if o == 0:
            return 0
        if x <= -(n + d * o) * SCALE:
            return 1
        if a == 0 and b == n:
            return 2
        if x >= 0:
            return 3
        y = Fraction(x, SCALE)
        if y > -n and d * dh(n, a, b, y) <= h(n, a, b, y):
            return 3
        return 4

    def text(self) -> str:
        return "G " + " ".join(map(str, self))


def grid(payments: list[Payment]) -> tuple[list[Test], Counter[tuple[int, str]], Counter[str]]:
    """Trace bound calls in a separate replay of the count payments.

    All primary comparisons have already run with ARCI unchanged. In this replay bypass
    only the outer offer cache so every payment contributes its logical calls, even on
    a cache hit. The observer returns both endpoints unchanged. Verify the payment again.
    """
    original = ref.bound
    values: dict[Query, tuple[int, int]] = {}
    visits = Counter[Query]()
    paths = Counter[str]()
    calls: list[Query] = []

    def observe(c: int, x: int, ab: Boundary, d: int, o: int) -> tuple[int, int]:
        pair = original(c, x, ab, d, o)
        a, b = ab
        q = Query(c if d == 1 and o == 0 else max(c, b), a, b, d, o, x)
        visits[q] += 1
        calls.append(q)
        prior = values.setdefault(q, pair)
        assert prior == pair
        return pair

    with patch.object(ref, "bound", observe), patch.object(ref, "offer", ref.offer.__wrapped__):
        for n, r, b, e, good, bad, paid in payments:
            calls.clear()
            if ref.pay_count(n, r, b, e, good, bad) != paid:
                raise SystemExit("The diagnostic replay changed a reference payment")

            if not calls:
                paths["no offer or zero raw"] += 1
            elif len(calls) == 2:
                # The two baseline queries, with no reflected cap.
                low = sum(values[q][0] for q in calls)
                paths["zero baseline" if low == 0 else "linear"] += 1
            else:
                # Two baselines, an own-order query per update, then the opposite cap.
                steps = len(calls) - 3
                assert 0 <= steps <= 10
                paths[f"updates {steps}"] += 1

    tests: list[Test] = []
    counts = Counter[tuple[int, str]]()
    for q, times in visits.items():
        low, high = values[q]
        tag = q.line()
        tests.append((q.text(), f"{low} {high} {tag}"))
        label = str(tag)
        if tag == 2:
            label += "a" if q.b * SCALE + q.x >= q.d * SCALE else "b"
        counts[q.d, label] += times
    return tests, counts, paths


def witness() -> list[Test]:
    bet = OrderBet((CaseList(1, 0, 2 * UNIT), CaseList(1, 0, 0)))
    tests: list[Test] = []
    blocks = 0
    for path in product((False, True), repeat=6):
        fields, rows = ["C 1 6 1 2"], list[str]()
        wealth = UNIT
        for t, old in enumerate(path, 1):
            fields.append(f"K {encode_choice(Choice(0, bet))} {int(old)} {2 if old else 3}")
            factor = ref.pay(1, -8192, Choice(0, bet), 0 if old else 1, int(old), 0)
            wealth = wealth * factor // UNIT
            result = "BLOCK" if wealth >= 40 * UNIT else ("INCONCLUSIVE" if t == 6 else "RUNNING")
            rows.append(f"{t} 0 {UNIT} {wealth} {result}")
        tests.append((" ".join(fields), " | ".join(rows)))
        blocks += int(wealth >= 40 * UNIT)
    assert blocks == 1
    return tests


def small_laws() -> list[Test]:
    """Maximize over all loss masks separately for each order and each true vector.

    For a given order each site's true diff has a law on -1, 0, 1 with masses
    in halves. A pair of equally likely entries, allowing repeats, represents
    such a law. For n sites the product law has 2**n equally likely entries.
    Across orders C4 needs only the sum of the two expected total diffs.
    """
    rng = Random(samples.BET_SEED + 1)
    choices = ((-1, -1), (-1, 0), (-1, 1), (0, 0), (0, 1), (1, 1))
    tests: list[Test] = []
    eligible = equal = bets = 0
    maximum = Fraction(0)
    for n in range(1, 4):
        # Keep twice the expected sum of true diffs and all support points.
        laws = [
            (sum(map(sum, sites)), list(product(*sites))) for sites in product(choices, repeat=n)
        ]
        for side in (0, 1):
            for m in (Fraction(1, 4), Fraction(1, 3)):
                r = ref.offsets(n, m)[side]
                for tag in FAMILIES:
                    b = samples.offer_bet(rng, n, r, tag, False)
                    ref.check(n, r, b)
                    bets += 1
                    head = f"B {n} 6 {m.numerator} {m.denominator} {1 - side} {encode(b)}"
                    totals: list[dict[int, tuple[int, int]]] = []
                    for e in ORDERS:
                        largest: dict[tuple[int, ...], int] = {}
                        for ds in product((-1, 0, 1), repeat=n):
                            best = 0
                            for lost in range(1 << n):
                                row = [
                                    {-1: 2, 0: 3, 1: 1}[d] + 4 * ((lost >> i) & 1)
                                    for i, d in enumerate(ds)
                                ]
                                paid = ref.pay(n, r, Choice(0, b), e, *signs(row, side))
                                assert 0 <= paid <= 2 * UNIT
                                tests.append((f"{head} {1 - e} {digits(row)}", f"OK {paid}"))
                                best = max(best, paid)
                            largest[ds] = best
                        # Group by mean. Retain the worst return and number of laws.
                        groups: dict[int, tuple[int, int]] = {}
                        for mean2, support in laws:
                            prior, num = groups.get(mean2, (0, 0))
                            total = sum(largest[ds] for ds in support)
                            groups[mean2] = max(prior, total), num + 1
                        totals.append(groups)
                    for a, (u, count_a) in totals[0].items():
                        for z, (v, count_z) in totals[1].items():
                            loss = Fraction(-a - z, 4 * n)
                            wrong = loss >= m if side == 0 else loss <= m
                            if not wrong:
                                continue
                            eligible += count_a * count_z
                            equal += count_a * count_z * int(loss == m)
                            ratio = Fraction(u + v, 2 * 2**n * UNIT)
                            assert ratio <= 1, (head, loss, ratio)
                            maximum = max(maximum, ratio)
    assert (bets, eligible, equal, maximum) == (84, 718473, 93282, 1)
    print(
        f"Tested {bets} bets across {eligible} eligible bet/law combinations, "
        f"{equal} at equality, maximum mean return {maximum} stake"
    )
    return tests


def simultaneous() -> list[Test]:
    """Two accounts cross on one path of orders. Each conditional loss is 1/4."""
    m = Fraction(1, 4)
    bet = OrderBet((CaseList(0, 0, 2 * UNIT), CaseList(1, 0, 0)))
    for r in ref.offsets(1, m):
        ref.check(1, r, bet)
    c = Choice(0, bet)
    message = encode_choice(c)

    class Both(Play):
        def _stake(self, side: Side, forecasts: Forecasts | None) -> Choice:
            return c

    # H contains both earlier bits per round, even if a result bit was unused.
    history: dict[tuple[tuple[int, int], ...], Counter[tuple[int, int]]] = {}
    tests: list[Test] = []
    crossed = 0
    for path in product(((0, 0), (0, 1), (1, 0), (1, 1)), repeat=6):
        fields, rows = ["C 1 6 1 4"], list[str]()
        play = Both(1, 6, m)
        expected = UNIT
        result = ""
        for t, (first, extra) in enumerate(path, 1):
            code = 3 if first or extra else 2
            history.setdefault(path[: t - 1], Counter())[(first, code)] += 1
            fields.append(f"{message} {message} {first} {code}")
            play.advance(bool(first), [(1, code & 1)])
            a, b = play.wealth
            expected = expected * 2 if first else 0
            assert a == b == expected and (t == 6 or a < 40 * UNIT)
            result = _reached(play).value if t == 6 else "RUNNING"
            assert (result == "BLOCK") == (a >= 40 * UNIT)
            rows.append(f"{t} 0 {a} {b} {result}")
        crossed += int(result == "BLOCK")
        tests.append((" ".join(fields), " | ".join(rows)))
    assert len(history) == 1365
    for counts in history.values():
        size = counts.total()
        assert Fraction(counts[1, 3], size) == Fraction(1, 2)
        assert Fraction(counts[0, 2], size) == Fraction(counts[0, 3], size) == m
    assert Fraction(crossed, len(tests)) == Fraction(1, 64)
    return tests


def paper_examples() -> list[Test]:
    """Two small checks for steps 3 and 5 of the contract."""
    assert [Fraction(ref.race(1, b), UNIT) for b in (2, 1, 0)] == [
        Fraction(5, 4),
        Fraction(1, 2),
        Fraction(0),
    ]
    b = CountBet(1, None, ((0, 1), (0, 1)))
    r = ref.offsets(1, Fraction(1, 2))[0]
    ref.check(1, r, b)
    tests: list[Test] = []
    # The witness has an old-only pass in order + and two passes in order -.
    for e in ORDERS:
        row = [2 if e == 0 else 3]
        paid = ref.pay(1, r, Choice(0, b), e, *signs(row, 0))
        assert paid == (0 if e == 0 else 2 * UNIT)
        tests.append((f"B 1 6 1 2 1 {encode(b)} {1 - e} {digits(row)}", f"OK {paid}"))
    return tests


def page_tests() -> list[Test]:
    """Lean versus hand-computed page cases only. No use of ARCI for these requests."""
    # In order + both sides get 2P on a tie, even with the first two pairs lost.
    # N=6, m=1/4, gap on BLOCK is (-3 - 2 + 6) S, strictly positive.
    full = f"F L 0 3 {2 * UNIT} L 63 0 0"
    double = f"1 0 0 {full}"
    bad = "A 0 -1 2 0 1"
    tests: list[Test] = []

    def add(left: str, right: str, row: str, lost: int, a: int, b: int, result: str) -> None:
        start = "C 6 7 1 4 "
        first = f"{double} {double} 1 333333 "
        tail = f" 1 0 0 {bad} K 0 777777"
        final = f"6 {lost} {a * UNIT} {b * UNIT} {result}"
        readings = [f"{t} 0 {UNIT << t} {UNIT << t} RUNNING" for t in range(1, 6)]
        tests.append(
            (
                start + first * 5 + f"{left} {right} 1 {row}" + tail,
                " | ".join([*readings, final, final]),
            )
        )

    # At the loss cutoff and one past it. A crossing at exactly 40P.
    exact = f"1 {3 * UNIT // 4} 0 {full}"
    add(double, double, "733333", 1, 64, 64, "BLOCK")
    add(double, double, "773333", 2, 64, 64, "ERROR")
    add(exact, "K", "333333", 0, 40, 32, "PASS")
    add(f"1 {UNIT} 0 {full}", exact, "333333", 0, 32, 40, "BLOCK")
    add(f"2 0 0 {full} {full}", "K", "333333", 0, 64, 32, "PASS")
    for choice in (
        f"1 -1 0 {full}",
        f"1 {UNIT + 1} 0 {full}",
        f"2 0 -1 {full} {full}",
        f"2 0 {UNIT + 1} {full} {full}",
        f"1 0 1 {full}",
        f"1 {UNIT} 0 {bad}",
        f"2 0 {UNIT} {bad} {full}",
        f"2 0 1 {full} {bad}",
        f"2 0 0 {full} {bad}",  # the stricter rule on the page
    ):
        add(choice, double, "333333", 0, 32, 32, "ERROR")
        add(double, choice, "777777", 0, 32, 32, "ERROR")
    return tests


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", type=Path, help="write the measured coverage and fingerprints")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Run without Python optimization so all consistency checks are active")
    if ref.UNIT != 2**48 or ref.SCALE != 2**14:
        raise SystemExit("Unexpected ARCI scale")
    print(f"Seeds {samples.BET_SEED:#x} (bets), {samples.CAMPAIGN_SEED:#x} (campaigns)", flush=True)
    run = Run()
    hashes = {
        "page": compare("Page cases", page_tests()),
        "normalization": compare("Step 5 example", paper_examples()),
        "witness": compare("Witness", witness()),
        "simultaneous": compare("Both cross", simultaneous(), 100),
        "small_laws": compare("Worst observed reports", small_laws(), 500),
        "bets": compare("Direct bets", run.bets(100)),
    }
    assert len(run.distinct) >= 20000
    assert all(run.legal[t] and run.illegal[t] for t in FAMILIES)
    print(f"Distinct (N, bet) pairs {len(run.distinct)}, {dict(run.direct)}", flush=True)
    hashes["campaigns"] = compare("ARCI campaigns", run.campaigns(40), 20)
    assert len(run.individual) == run.chosen.total()
    hashes["chosen"] = compare("Individual ARCI bets", run.individual, 300)
    assert run.verdicts.total() >= 1000
    assert set(run.verdicts) == {"INCONCLUSIVE", "PASS", "BLOCK", "ERROR"}
    assert run.plans == set(product(range(1, 31), range(6, 41)))
    assert run.looks["played with losses"] > 0 and run.choices["split"] > 0
    assert all(run.chosen[t] for t in ("A", "W", "LL", "S"))
    print("Kind   direct legal   direct illegal   ARCI chosen")
    for t in FAMILIES:
        print(f"{t:4} {run.legal[t]:14} {run.illegal[t]:16} {run.chosen[t]:13}")
    print(f"Verdicts {dict(run.verdicts)}")
    print(f"Round ends {dict(run.looks)}")
    print(f"Choices {dict(run.choices)}", flush=True)
    tests, counts, paths = grid(run.count_payments)
    assert paths["updates 10"] and paths["zero baseline"]
    assert paths.total() == len(run.count_payments)
    hashes["grid"] = compare("Distinct LOW and HIGH queries", tests, 500)
    labels = ("0", "1", "2a", "2b", "3", "4")
    print("Depth   o=0     (1)    (2a)    (2b)     (3)     (4)")
    for d in (1, 2):
        assert all(counts[d, t] for t in labels)
        print(f"{d:3}" + "".join(f"{counts[d, t]:8}" for t in labels))
    print(
        f"Compared {counts.total()} LOW/HIGH visits from {len(run.count_payments)} count payments"
    )
    if args.save:
        report = {
            "bet_seed": samples.BET_SEED,
            "campaign_seed": samples.CAMPAIGN_SEED,
            "legal": run.legal,
            "illegal": run.illegal,
            "distinct_bets_with_case_count": len(run.distinct),
            "direct": run.direct,
            "campaigns": run.verdicts.total(),
            "verdicts": run.verdicts,
            "distinct_n_k": len(run.plans),
            "looks": run.looks,
            "choices": run.choices,
            "chosen": {f: run.chosen[f] for f in FAMILIES},
            "low_high": {f"depth {d} line {t}": v for (d, t), v in counts.items()},
            "distinct_queries": len(tests),
            "offer_paths": paths,
            "mismatches": 0,
            "sha256": hashes,
        }
        args.save.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(
        f"All {run.legal.total() + run.illegal.total()} bets and "
        f"{run.verdicts.total()} ARCI campaigns matched."
    )


if __name__ == "__main__":
    main()
