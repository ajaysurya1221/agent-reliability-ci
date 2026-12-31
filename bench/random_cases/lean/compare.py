"""Play the same campaigns with the rule in Lean and with ARCI, and compare every number.

    PYTHONPATH=src:. python -m bench.random_cases.lean.compare [--save FILE]

Run it from the root of the repository, after `lake build` in this folder. Main.lean says how a
request and its answer look. Lean gets only requests. The answers that they must have are made here:
by ARCI itself or, for the group `page`, by hand from the contract. The first difference stops this
program. COMPARISON.md explains the groups.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from collections import Counter
from collections.abc import Iterable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from itertools import product
from pathlib import Path
from random import Random
from types import ModuleType
from typing import Any, NamedTuple, Protocol
from unittest.mock import patch

from arci import case_accounts, change_random_cases
from arci.case_accounts import CAP, SCALE, TARGET, UNIT, Pair, Plan, Tickets
from arci.case_bets import Strategy
from arci.change_random_cases import RandomCasesRule, build_rule
from arci.schema import Verdict
from arci.suite_schema import parse_rational
from bench.random_cases.lean import samples

ROOT = Path(__file__).resolve().parent
EXE = ROOT / ".lake" / "build" / "bin" / "cases_rule"
WORKERS = 3
Test = tuple[str, str]  # a request, and the answer that it must have


# --- Lean ----------------------------------------------------------------------


def ask(requests: Sequence[str]) -> list[str]:
    """The answers of the program that Lean built from the rule."""
    text = "".join(line + "\n" for line in requests)
    out = subprocess.run([EXE], input=text, text=True, capture_output=True, check=False)
    if out.returncode:
        raise SystemExit(f"the program from Lean stopped with {out.returncode}: {out.stderr}")
    answers = out.stdout.splitlines()
    if len(answers) != len(requests):
        raise SystemExit(f"{len(requests)} requests got {len(answers)} answers")
    return answers


def differences(tests: Sequence[Test]) -> list[tuple[str, str, str]]:
    answers = ask([request for request, _ in tests])
    return [(r, a, b) for (r, a), b in zip(tests, answers, strict=True) if a != b]


def compare(title: str, tests: Iterable[Test], size: int) -> str:
    """Compare all answers. The SHA-256 is about every request and every answer, in this order."""
    found = hashlib.sha256()
    batches: list[list[Test]] = [[]]
    for request, answer in tests:
        found.update(f"{request}\n{answer}\n".encode("ascii"))
        if len(batches[-1]) == size:
            batches.append([])
        batches[-1].append((request, answer))
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for wrong in pool.map(differences, batches):
            for request, expected, actual in wrong[:1]:
                raise SystemExit(f"{title}: on {request}\nexpected {expected}\nLean says {actual}")
    number = size * (len(batches) - 1) + len(batches[-1])
    print(
        f"{title}: {number:,} requests with equal answers, SHA-256 {found.hexdigest()}", flush=True
    )
    return found.hexdigest()


# --- ARCI ----------------------------------------------------------------------


class Program(NamedTuple):
    """The two modules of the rule. Both are ARCI's own, except in `mistakes`."""

    accounts: Any = case_accounts
    campaign: Any = change_random_cases


REAL = Program()


class Bets(Protocol):
    """What a campaign asks for its bets. `new` is the last proposal, until it is noted."""

    plans: tuple[Plan, Plan]
    new: Tickets | None

    def propose(self) -> Tickets: ...

    def observe(self, case: int, pair: Pair) -> None: ...


class Own(Strategy):
    """ARCI's own way to choose the bets. It only notes each proposal."""

    new: Tickets | None = None

    def propose(self) -> Tickets:
        self.new = super().propose()
        return self.new


def numbers(values: Iterable[int]) -> str:
    return " ".join(map(str, values))


def by_case(t: Tickets) -> str:
    """The tickets as the contract has them, with a number for each case and not for each group."""
    return " ".join(numbers(row[g] for g in t.group) for row in (t.draw, *t.cash))


def table(plans: tuple[Plan, Plan], second: tuple[Sequence[int], Sequence[int]]) -> str:
    """The accounts of both sides: each stake with its weight, or with its balance."""
    return " ".join(
        numbers([len(p.stakes), *(v for pair in zip(p.stakes, values, strict=True) for v in pair)])
        for p, values in zip(plans, second, strict=True)
    )


def result(pair: Pair) -> int:
    return 4 if pair is None else 2 * pair[0] + pair[1]


def point_of(t: Tickets, case: int) -> int:
    """The first draw ticket of this case, counted as "The draw in ARCI" in the contract says."""
    mine = t.group[case]
    before = sum(t.draw[g] for g in t.group if g < mine)
    return before + t.draw[mine] * t.group[:case].count(mine)


def values(accounts: Any) -> list[int]:
    return [*accounts.passing.values, *accounts.blocking.values]


class Tally:
    """Counts what was compared. Nothing is counted from memory."""

    def __init__(self) -> None:
        self.campaigns = 0
        self.pairs = 0
        self.bets = 0  # one account and one pair
        self.verdicts = Counter[str]()
        self.errors = Counter[str]()
        self.seen = Counter[str]()
        self.cases = set[int]()
        self.at_once = set[int]()
        self.margins = set[Fraction]()

    def report(self) -> dict[str, Any]:
        return {
            "campaigns": self.campaigns,
            "pairs": self.pairs,
            "bets": self.bets,
            "verdicts": dict(self.verdicts),
            "errors": dict(self.errors),
            "seen": dict(self.seen),
            "different numbers of cases": len(self.cases),
            "different margins": len(self.margins),
            "margins that are no multiple of 1/S": sum(
                (m * SCALE).denominator > 1 for m in self.margins
            ),
        }


def play(
    rule: RandomCasesRule,
    bets: Bets,
    outcome: samples.Result,
    rng: Random,
    tally: Tally,
    *,
    program: Program = REAL,
) -> Test:
    """Play a campaign with ARCI to its end, and write down what went in and what came out."""
    margin = parse_rational(rule.margin)
    cases = len(rule.tasks)

    def chosen(_margin: Fraction, _old: object) -> Bets:
        return bets

    with patch.object(program.campaign, "Strategy", chosen):
        state = program.campaign.CaseCampaign(rule)
    # ARCI pays a whole group at once. This second set of its accounts pays the same pairs one after
    # the other, so the balances inside a group are compared too.
    single = program.accounts.Accounts(cases, margin, bets.plans)
    weights = (bets.plans[0].weights, bets.plans[1].weights)
    words = [
        f"C {cases} {rule.max_pairs} {rule.max_errored_pairs} {margin.numerator} "
        f"{margin.denominator} {table(bets.plans, weights)}"
    ]
    readings: list[str] = []
    offer = Tickets((), (), ())
    lost: list[bool] = []
    while drawn := state.draw():
        if bets.new is not None:
            offer, bets.new = bets.new, None
            single.offer(offer)
            words.append(f"T {by_case(offer)}")
        found = [outcome(d.pair, d.case) for d in drawn]
        state.settle(found)
        outage = 2 if state.outage else int(state.waiting)
        for left, d, pair in zip(range(len(drawn) - 1, -1, -1), drawn, found, strict=True):
            assert single.pick(point_of(offer, d.case)) == d.case
            single.pay([pair])
            lost.append(pair is None)
            # Inside a group, Lean is told that there is an outage. It must not look at that.
            sign = 2 if left else outage
            words.append(f"P {int(not left)} {sign} {d.case} {int(d.old_first)} {result(pair)}")
            word = "running"
            if not left and (state.verdict is not Verdict.INCONCLUSIVE or d.pair == rule.max_pairs):
                word = state.verdict.value.lower()
            readings.append(f"{d.pair} {sum(lost)} {word} {numbers(values(single))}")
        assert values(single) == values(state.accounts) and sum(lost) == state.errored
        tally.seen["group ends"] += 1
        tally.seen["groups of several pairs"] += len(drawn) > 1
        reached = state.accounts.passing.reached
        both = reached and state.accounts.blocking.reached
        tally.seen["group ends with 40 on both sides"] += both
        tally.seen["group ends with 40 on both sides and BLOCK"] += (
            both and state.verdict is Verdict.BLOCK
        )
        tally.seen["group ends at which PASS waits"] += (
            reached and state.verdict is Verdict.INCONCLUSIVE and state.waiting
        )
    played = len(lost)
    for _ in range(2):  # after the end nothing may change
        x = rng.randrange(5)
        words.append(f"P 1 0 {rng.randrange(cases)} {rng.randrange(2)} {x}")
        readings.append(readings[-1])
    tally.campaigns += 1
    tally.pairs += played
    tally.bets += played * len(values(single))
    tally.verdicts[state.verdict.value] += 1
    if state.verdict is Verdict.ERROR:
        reasons = {
            "the first pair was lost": lost[0],
            "three lost in a row": any(all(lost[i : i + 3]) for i in range(played - 2)),
            "too many lost": sum(lost) > rule.max_errored_pairs,
            "outage": state.outage,
        }
        tally.errors[" and ".join(name for name, true in reasons.items() if true)] += 1
    tally.seen["campaigns with lost pairs"] += any(lost)
    tally.seen["campaigns with a balance at its cap"] += CAP in values(single)
    tally.seen["campaigns with a balance of 0"] += 0 in values(single)
    tally.cases.add(cases)
    tally.at_once.add(rule.pairs_at_once)
    tally.margins.add(margin)
    return " ".join(words), " | ".join(readings)


def seed(rng: Random) -> str:
    return f"{rng.getrandbits(256):064x}"


def rule_for(
    rng: Random, cases: int, margin: str, pairs: int, at_once: int, allowed: int | None = None
) -> RandomCasesRule:
    """A rule file as ARCI writes it, with made-up old results. `allowed` changes one number."""
    old = {f"case{i:02}": (rng.randrange(0, 6), 5) for i in range(1, cases)}
    old["case00"] = (rng.randrange(1, 6), 5)
    rule = build_rule(
        "lean-random-cases",
        old,
        margin=margin,
        max_pairs=pairs,
        pairs_at_once=at_once,
        draw_seed=seed(rng),
    )
    return rule if allowed is None else rule.model_copy(update={"max_errored_pairs": allowed})


# --- the groups ------------------------------------------------------------------


def payments(
    rng: Random, repetitions: int, tally: Tally, program: Program = REAL
) -> Iterator[Test]:
    """One pair, paid from made-up balances with made-up stakes, tickets and margins."""
    for cases in range(1, samples.MOST_CASES + 1):
        for _ in range(repetitions):
            margin = samples.margin(rng)
            plans = (samples.plan(rng), samples.plan(rng))
            accounts = program.accounts.Accounts(cases, margin, plans)
            for side in (accounts.passing, accounts.blocking):
                side.values = [samples.balance(rng) for _ in side.values]
            before = (accounts.passing.values, accounts.blocking.values)
            head = f"B {cases} {margin.numerator} {margin.denominator} {table(plans, before)}"
            offer = samples.tickets(rng, cases, len(values(accounts)), (1, 3, 1000, 10**12, 10**17))
            accounts.offer(offer)
            case = accounts.pick(rng.randrange(accounts.chances))
            pair = rng.choice(samples.RESULTS)
            accounts.pay([pair])
            tally.pairs += 1
            tally.bets += len(values(accounts))
            tally.cases.add(cases)
            tally.margins.add(margin)
            tally.seen["pairs that were lost"] += pair is None
            tally.seen["balances at the cap"] += values(accounts).count(CAP)
            tally.seen["balances of 0"] += values(accounts).count(0)
            yield f"{head} {by_case(offer)} {case} {result(pair)}", numbers(values(accounts))


def own(rng: Random, repetitions: int, tally: Tally, program: Program = REAL) -> Iterator[Test]:
    """Whole campaigns exactly as ARCI plays them: its stakes, tickets, draws and outage search."""
    for cases in range(1, samples.MOST_CASES + 1):
        for i in range(repetitions):
            margin = samples.margin_text(rng)
            pairs = rng.choice((3, 20, 100, 250, 400))
            rule = rule_for(rng, cases, margin, pairs, 1 + (i + cases) % 8)
            bets = Own(parse_rational(margin), rule.old_results)
            outcome = samples.KINDS[i % len(samples.KINDS)].result(rng)
            yield play(rule, bets, outcome, rng, tally, program=program)


def made(rng: Random, repetitions: int, tally: Tally, program: Program = REAL) -> Iterator[Test]:
    """Whole campaigns with ARCI's course of a campaign, but with made-up stakes and tickets."""
    for cases in range(1, samples.MOST_CASES + 1):
        for i in range(repetitions):
            at_once = 1 + (i + cases) % 8
            rule = rule_for(
                rng,
                cases,
                samples.margin_text(rng),
                rng.randrange(1, 61),
                at_once,
                rng.randrange(7),
            )
            outcome = samples.KINDS[i % len(samples.KINDS)].result(rng)
            yield play(rule, samples.Made(rng, cases), outcome, rng, tally, program=program)


def lost_pairs(rng: Random, tally: Tally, program: Program = REAL) -> Iterator[Test]:
    """Every pattern of lost pairs in 8 pairs, for groups of 1 to 8 and 0 to 4 that may get lost."""
    for at_once, allowed in product(range(1, 9), range(5)):
        rule = rule_for(rng, 2, "1/3", 8, at_once, allowed)
        for pattern in product((False, True), repeat=8):

            def outcome(pair: int, _case: int, pattern: tuple[bool, ...] = pattern) -> Pair:
                return None if pattern[pair - 1] else rng.choice(samples.RESULTS[1:4])

            yield play(rule, samples.Same((1, 1)), outcome, rng, tally, program=program)


def limits(tally: Tally, program: Program = REAL) -> Iterator[Test]:
    """Balances of exactly 40 times the start, and of one unit less."""
    rng = Random(0)
    large = 4 * UNIT
    for draw, pair in (((1, 31), (0, 1)), ((1, 63), (1, 0)), ((1, 127), (1, 1)), ((1, 511), None)):
        for cash in (None, ((large, large + 1),) * 2):
            rule = rule_for(rng, 2, "1/2", 1, 1)
            while case_accounts.Draws(rule.digest()).point(1, sum(draw)):  # until case 0 is drawn
                rule = rule_for(rng, 2, "1/2", 1, 1)
            bets = samples.Same(draw, cash)
            yield play(rule, bets, lambda _pair, _case, x=pair: x, rng, tally, program=program)


def refused() -> Iterator[Test]:
    """Plans and tickets that the contract does not allow. ARCI refuses them, and so must Lean."""
    good = (Fraction(1, 3), (5, 6), (1, 2), (1, 1), (2, 3))

    def one(
        margin: Fraction,
        stakes: tuple[int, int],
        weights: tuple[int, int],
        draw: tuple[int, int],
        cash: tuple[int, int],
    ) -> Test:
        plans = (Plan(stakes[:1], weights[:1]), Plan(stakes[1:], weights[1:]))
        offer = Tickets((0, 1), draw, ((1, 1), cash))
        try:
            arci = case_accounts.Accounts(2, margin, plans)
            arci.offer(offer)
            arci.pick(0)
            arci.pay([(1, 1)])
            answer = f"1 0 inconclusive {numbers(values(arci))}"
        except (ValueError, case_accounts.IllegalTickets):
            answer = "refused"
        accounts = table(plans, (weights[:1], weights[1:]))
        head = f"C 2 1 0 {margin.numerator} {margin.denominator} {accounts}"
        return f"{head} T {by_case(offer)} P 1 0 0 1 3", answer

    first = one(*good)
    assert first[1] != "refused"
    yield first
    for place, wrong in (
        (0, (Fraction(0), Fraction(1), Fraction(4, 3))),
        (1, ((0, 6), (5, 0), (SCALE, 6), (5, SCALE), (5, SCALE + 1))),
        (2, ((0, 2), (1, 0))),
        (3, ((0, 1), (1, 0))),
        (4, ((0, 3), (2, 0))),
    ):
        for value in wrong:
            changed: list[Any] = list(good)
            changed[place] = value
            test = one(*changed)
            assert test[1] == "refused"
            yield test


def page() -> list[Test]:
    """Cases worked out by hand from the contract. ARCI has no part in these."""
    # The worked example of "The payment": 3 cases, a margin of 1/10, one account for each side.
    example = f"3 1 10 1 5000000 {UNIT} 1 2000000 {UNIT} 4 3 3 3 1 1 1 1 1"
    tests = [
        (f"B {example} 0 3", "87403192768227403 58956213303759219"),
        (f"B {example} 2 2", "24019198012642645 93165374109644199"),
        (f"B {example} 1 1", "112979190652059849 64051194700380387"),
        (f"B {example} 1 4", "24019198012642645 64051194700380387"),
    ]
    # Two cases and a margin of 1/2, so D is S/2 for PASS and 3S/2 for BLOCK. The stakes are S/2 and
    # 3S/4. With R/r = k and half of the cash tickets, a pair multiplies the balances by
    #   PASS  k/4 + k X/2, so k/4 for X = 0, 3k/4 for X = 1, 5k/4 for X = 2,
    #   BLOCK k/8 + k X/4, so k/8 for X = 0, 3k/8 for X = 1, 5k/8 for X = 2.
    u = UNIT

    def add(most: int, allowed: int, items: str, *readings: tuple[int, int, str, int, int]) -> None:
        head = f"C 2 {most} {allowed} 1 2 1 {SCALE // 2} 1 1 {3 * SCALE // 4} 1"
        tests.append((f"{head} {items}", " | ".join(" ".join(map(str, r)) for r in readings)))

    k2, k32, k64, k128, k512 = (f"T 1 {k - 1} 1 1 1 1" for k in (2, 32, 64, 128, 512))
    new, old, both = "0 1 1", "0 1 2", "0 1 3"  # case 0, the old version first, who passed
    gone = "0 1 4"
    end = "P 1 0"  # a group ends here, and there is no sign of an outage
    go = "P 0 0"
    # A wealth of exactly 40 is enough, and one unit of the balance less is not.
    less = f"{4 * u} {4 * u + 1}"
    add(3, 0, f"{k32} {end} {new}", (1, 0, "pass", 40 * u, 4 * u))
    add(3, 0, f"T 1 31 {less} 1 1 {end} {new}", (1, 0, "running", 40 * u - 1, 4 * u))
    add(3, 0, f"{k64} {end} {old}", (1, 0, "block", 16 * u, 40 * u))
    add(3, 0, f"T 1 63 1 1 {less} {end} {old}", (1, 0, "running", 16 * u, 40 * u - 1))
    # BLOCK comes before PASS, and ERROR before both. A suspicion holds only a PASS.
    add(3, 0, f"{k128} {end} {both}", (1, 0, "block", 96 * u, 48 * u))
    add(3, 0, f"{k128} P 1 1 {both}", (1, 0, "block", 96 * u, 48 * u))
    add(3, 0, f"{k128} P 1 2 {both}", (1, 0, "error", 96 * u, 48 * u))
    add(3, 9, f"{k512} {end} {gone}", (1, 1, "error", 128 * u, 64 * u))
    waited = f"{k32} P 1 1 {new} {k2} {end} {new}"
    add(3, 0, waited, (1, 0, "running", 40 * u, 4 * u), (2, 0, "pass", 100 * u, u))
    # Only the end of a group counts, and the last pair always is one.
    left = f"{k32} {go} {new} {k2} {end} {old}"
    add(2, 0, left, (1, 0, "running", 40 * u, 4 * u), (2, 0, "inconclusive", 20 * u, 5 * u))
    add(1, 0, f"{k32} {go} {new}", (1, 0, "pass", 40 * u, 4 * u))
    # Lost pairs: the first one, three in a row, and more than allowed.
    q, e = u // 2, u // 4  # a lost pair with k = 2 leaves a half and a quarter
    late = f"{k2} {go} {gone} {end} {new}"
    add(9, 9, late, (1, 1, "running", q, e), (2, 1, "error", 5 * q // 2, e // 4))
    start = (1, 0, "running", 3 * u // 2, 3 * u // 4)
    second = (2, 1, "running", 3 * u // 4, 3 * u // 16)
    third = (3, 2, "running", 3 * u // 8, 3 * u // 64)
    row = f"{k2} {end} {both} {end} {gone} {end} {gone}"
    add(
        9,
        9,
        f"{row} {end} {gone}",
        start,
        second,
        third,
        (4, 3, "error", 3 * u // 16, 3 * u // 256),
    )
    fine = (4, 2, "running", 9 * u // 16, 9 * u // 256)
    more = (5, 3, "running", 9 * u // 32, 9 * u // 1024)
    add(9, 3, f"{row} {end} {both} {end} {gone}", start, second, third, fine, more)
    add(
        9,
        2,
        f"{row} {end} {both} {end} {gone}",
        start,
        second,
        third,
        fine,
        (*more[:2], "error", *more[3:]),
    )
    return tests


# --- can this comparison fail? -----------------------------------------------------


def changed(module: ModuleType, old: str, new: str) -> ModuleType:
    """A copy of the module with one mistake in it."""
    path = Path(str(module.__file__))
    source = path.read_text(encoding="utf-8")
    if source.count(old) != 1:
        raise SystemExit(f"{path.name} has {source.count(old)} places with {old!r}, not one")
    copy = ModuleType(module.__name__)
    exec(compile(source.replace(old, new), f"{path.name}, changed", "exec"), copy.__dict__)
    return copy


KEPT = "kept //= SCALE * self._sums[row] * self._draw[g]"
WON = "won //= side.price * self.cases * self._draw[g]"
PAID = "side.values[bet] * (kept + won) // UNIT"
BLOCK_FIRST = """elif self.accounts.blocking.reached:
            self.verdict = Verdict.BLOCK
        elif self.accounts.passing.reached and not self.waiting:
            self.verdict = Verdict.PASS"""
PASS_FIRST = """elif self.accounts.passing.reached and not self.waiting:
            self.verdict = Verdict.PASS
        elif self.accounts.blocking.reached:
            self.verdict = Verdict.BLOCK"""
# In the accounts of ARCI. The payments have to show each of these.
PAYMENT_MISTAKES = (
    ("kept is rounded up", KEPT, "kept = -(-" + KEPT.replace("//= ", "// (") + "))"),
    ("won is rounded up", WON, "won = -(-" + WON.replace("//= ", "// (") + "))"),
    ("the balance is rounded up", PAID, "-(-side.values[bet] * (kept + won) // UNIT)"),
    ("no cap", "min(CAP, ", "min(CAP**2, "),
    (
        "D of PASS is rounded down",
        "SCALE - floor(margin * SCALE)",
        "(SCALE - ceil(margin * SCALE) or 1)",
    ),
    ("D of BLOCK is rounded down", "SCALE + ceil(margin * SCALE)", "SCALE + floor(margin * SCALE)"),
    ("a lost pair counts as a tie", "gain = 0 if pair is None", "gain = 1 if pair is None"),
)
# In ARCI's course of a campaign. The campaigns have to show these.
VERDICT_MISTAKES = (
    ("PASS before BLOCK", BLOCK_FIRST, PASS_FIRST),
    ("PASS does not wait", "reached and not self.waiting:", "reached:"),
    ("four lost in a row", "_LOST_IN_A_ROW = 3", "_LOST_IN_A_ROW = 4"),
    ("one lost pair less", "errored > self.rule", "errored >= self.rule"),
    ("the first pair may get lost", "self.pairs == self.errored == 1", "False"),
)


def mistakes() -> dict[str, int]:
    """Put one mistake at a time into a copy of ARCI. The comparison has to notice each of them."""
    found: dict[str, int] = {}

    def check(name: str, tests: list[Test]) -> None:
        found[name] = len(differences(tests))
        print(f"  {name}: {found[name]:,} of {len(tests):,} answers differ", flush=True)
        if not found[name]:
            raise SystemExit(f"the comparison does not notice this mistake: {name}")

    print("Copies of ARCI with one mistake each:")
    for name, old, new in PAYMENT_MISTAKES:
        wrong = REAL._replace(accounts=changed(case_accounts, old, new))
        check(name, list(payments(Random(samples.PAYMENT_SEED), 25, Tally(), wrong)))
    for name, old, new in VERDICT_MISTAKES:
        wrong = REAL._replace(campaign=changed(change_random_cases, old, new))
        tests = list(made(Random(samples.MADE_SEED), 80, Tally(), wrong))
        check(name, tests + list(lost_pairs(Random(samples.LOST_SEED), Tally(), wrong)))
    more = changed(case_accounts, "self.total >= TARGET", "self.total > TARGET")
    with patch.object(change_random_cases, "Accounts", more.Accounts):
        check("40 itself is not enough", list(limits(Tally())))
    return found


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--save", type=Path, help="write what was compared into this file")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("run Python without -O, so that every check is on")
    if (SCALE, UNIT, TARGET, CAP) != (10**7, 2**56, 40, 2**86):
        raise SystemExit("ARCI has other constants than the contract")
    tally = {name: Tally() for name in ("payments", "own", "made", "lost", "limits")}
    hashes = {
        "page": compare("Worked out by hand", page(), 100),
        "refused": compare("Not allowed", refused(), 100),
        "payments": compare(
            "Single payments", payments(Random(samples.PAYMENT_SEED), 300, tally["payments"]), 500
        ),
        "limits": compare("At the limit", limits(tally["limits"]), 100),
        "lost": compare("Lost pairs", lost_pairs(Random(samples.LOST_SEED), tally["lost"]), 500),
        "made": compare("Made-up bets", made(Random(samples.MADE_SEED), 80, tally["made"]), 50),
        "own": compare("ARCI's own bets", own(Random(samples.OWN_SEED), 40, tally["own"]), 10),
    }
    everything = set(range(1, samples.MOST_CASES + 1))
    assert all(tally[name].cases == everything for name in ("payments", "own", "made"))
    assert all(tally[name].at_once == set(range(1, 9)) for name in ("lost", "own", "made"))
    assert all(set(tally[name].verdicts) == set(Verdict) for name in ("own", "made"))
    noticed = mistakes()
    if args.save:
        report = {
            **{name: found.report() for name, found in tally.items()},
            "mistakes that were noticed": noticed,
            "sha256": hashes,
        }
        args.save.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    campaigns = sum(t.campaigns for t in tally.values())
    pairs = sum(t.pairs for t in tally.values())
    bets = sum(t.bets for t in tally.values())
    for name, found in tally.items():
        print(f"{name}: {json.dumps(found.report())}")
    print(
        f"No difference in {campaigns:,} campaigns and {tally['payments'].pairs:,} single "
        f"payments, with {pairs:,} pairs and {bets:,} bets in all."
    )


if __name__ == "__main__":
    main()
