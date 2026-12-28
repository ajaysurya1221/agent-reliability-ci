"""Play the same campaigns through the rule of the proof and through the rule of this checkout.

    python -m bench.case_history.lean.compare [--jobs 2] [--save FILE]
    python -m bench.case_history.lean.compare --limit 500
    python -m bench.case_history.lean.compare --case 7

The first one is the program that Lean compiled from Main.lean, so build it with check.sh before.
The second one is CaseHistoryState. All balances, slopes, crossings, holds, error counts and
verdicts must be equal after every round, also after the round that decides. The full run must
count what reference.json says.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import subprocess
import sys
from collections import Counter
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from itertools import zip_longest
from pathlib import Path
from typing import IO

from arci import change_case_history as ch

ROOT = Path(__file__).resolve().parent
EXE = ROOT / ".lake" / "build" / "bin" / "arci_rule"
RULE = ROOT.parents[2] / "src" / "arci" / "change_case_history.py"
SEED = 0x6F423273
RANDOM = 10_000
DRAWN = RANDOM + 2_000
# In these, a side that has crossed meets the third point of the waiting rule exactly at its limit:
# 3 G = 4 I, or H^2 (t - 3) = 10 G, once for PASS and once for BLOCK. So it does not have to wait.
# Only one drawn campaign does that, for PASS and 3 G = 4 I. They are written as encode writes them.
AT_A_LIMIT = (
    "2 6 1 2 33 00 00 11 22 33",
    "4 7 1 2 2330 2011 2332 0010 0110 0320 0010",
    "5 7 1 10 32200 32000 22000 32220 32200 30000 33333",
    "5 8 1 5 00022 02223 22222 00023 22222 20022 20223 33333",
)
TOTAL = DRAWN + len(AT_A_LIMIT)
MARGINS = [
    (1, 50),
    (1, 20),
    (3, 10),
    (1, 2),
    (1, 3),
    (3, 83),
    (1, 9999999),
    (9999998, 9999999),
    (4095, 4096),
    (1, 4096),
    (1, 10),
    (9, 10),
]
SIDES: tuple[ch.Side, ch.Side] = ("pass", "block")
PAIRS: list[ch.Pair] = [(0, 0), (0, 1), (1, 0), (1, 1), None, None, None, None]
Campaign = tuple[int, Fraction, list[bytearray]]  # the cases, the margin and the rounds
Coverage = tuple[Counter[str], set[bytes], set[tuple[int, int]]]
FIELDS = [
    "round",
    "errors",
    "pass.qA",
    "pass.qB",
    "pass.A",
    "pass.B",
    "pass.crossed",
    "pass.hold",
    "block.qA",
    "block.qB",
    "block.A",
    "block.B",
    "block.crossed",
    "block.hold",
    "verdict",
    "done",
]


def random_case(index: int, rng: random.Random) -> Campaign:
    # The first 7000 indices cover every (N, K) in the full Cartesian grid.
    n = index % 200 + 1
    k = 6 + ((index % 200 + 13 * (index // 200)) % 35)
    b = rng.randint(2, 9_999_999)
    m = Fraction(rng.randrange(1, b), b) if index % 3 == 0 else Fraction(*rng.choice(MARGINS))
    # Some cases have essentially permanent outcomes. Others change in bursts,
    # or have independent old and new results. Whole launches can fail too.
    mode = index % 5
    fixed = rng.randbytes(n)
    change = rng.randrange(k + 1)
    loss_rate = rng.choice((0.0, 0.001, 0.005, 0.01, 0.03, 0.12))
    rows = []
    for t in range(k):
        if t == change:
            fixed = rng.randbytes(n)
        row = bytearray(n)
        flip = rng.choice((0, 0, 0, 1, 2, 3))
        for i, u in enumerate(rng.randbytes(n)):
            v = fixed[i]
            if mode == 0:
                x = u & 3
            elif mode == 1:
                x = (v if u < 240 else u) & 3
            elif mode == 2:
                x = (v ^ flip) & 3
            elif mode == 3:
                x = (v & 3) if u < 120 else ((u & 1) * 3)
            else:
                x = int(u < v) * 2 + int(((u + flip) % 256) < 128)
            # Some masks explicitly select by latent grade and by other cases.
            if rng.random() < loss_rate and (mode != 2 or x == (fixed[-1] & 3)):
                x |= 4
            row[i] = x
        if mode == 4 and rng.randrange(40) == 0:
            row = bytearray(x | 4 for x in row)
        rows.append(row)
    rows[rng.randrange(k)][rng.randrange(n)] |= 4
    return n, m, rows


def unusual_case(index: int, rng: random.Random) -> Campaign:
    n = rng.choice((1, 2, 3, 5, 9, 10, 16, 25, 50, 83, 99, 100, 101, 199, 200))
    k = rng.choice((6, 7, 10, 11, 12, 13, 20, 21, 39, 40))
    m = Fraction(*rng.choice(MARGINS))
    seq, kind = divmod(index - RANDOM, 16)
    if kind < 4:  # ties, systematic improvement or regression, wealth underflow
        n = 1 + (seq * 17 + kind * 15) % 200
        rows = [bytearray([kind] * n) for _ in range(k)]
    elif kind < 6:  # the lead is exactly zero after the turn, then changes sign
        n, k = 5 + seq % 25, 26 + seq // 25
        m = Fraction(1, 2) if kind == 4 else Fraction(1, 5)
        first = kind - 3
        rows = [bytearray([first if t < 6 else 3 - first] * n) for t in range(k)]
    elif kind < 9:  # just below, on and just above the error budget
        n, k = 20 + seq, 6
        good = rng.choice((1, 2))
        m = Fraction(1, 10)
        rows = [bytearray([good] * n) for _ in range(k)]
        lost = (n * k + 99) // 100 + kind - 7
        for i in range(lost):
            rows[-1][i] |= 4
    elif kind == 9:  # both sides see their own worst pair everywhere
        n = 1 + seq
        rows = [bytearray(4 | (u & 3) for u in rng.randbytes(n)) for _ in range(k)]
    elif kind in (10, 11):  # large spread around the halfway switch
        n = 10 + seq
        rows = [bytearray([1 if (t + kind) % 3 else 2] * n) for t in range(k)]
    elif kind == 12:  # persistent deterministic heterogeneity, exact mean margin
        n, k = 2 + 2 * (seq % 100), 6 + (seq // 100)
        m = Fraction(1, n)
        rows = [bytearray([2] + [0, 3] * ((n - 1) // 2) + [3]) for _ in range(k)]
    elif kind == 13:  # same whole launch totals, different case histories
        n = 20 + seq
        base = [i % 4 for i in range(n)]
        rows = []
        for _ in range(k):
            rng.shuffle(base)
            rows.append(bytearray(base))
    elif kind == 14:  # late errors after an early decision
        n, k, m = 50 + seq, 20, Fraction(1, 20)
        rows = [bytearray([rng.choice((1, 2))] * n) for _ in range(k)]
        for t in range(6):
            rows[t] = bytearray([1] * n)
        rows[6] = bytearray([4] * n)
    else:  # exact zero in both accounts of one side can occur
        n, k, m = 200, 40, Fraction(1, 50)
        rows = [bytearray(2 if u < 192 else 1 for u in rng.randbytes(n)) for _ in range(k)]
    return n, m, rows


def written_case(line: str) -> Campaign:
    n, _, a, b, *rows = line.split()
    return int(n), Fraction(int(a), int(b)), [bytearray(map(int, row)) for row in rows]


def campaign(index: int) -> Campaign:
    if index >= DRAWN:
        return written_case(AT_A_LIMIT[index - DRAWN])
    generate = random_case if index < RANDOM else unusual_case
    return generate(index, random.Random(SEED + index))


def encode(n: int, m: Fraction, rows: list[bytearray]) -> str:
    data = " ".join(bytes(48 + x for x in row).decode("ascii") for row in rows)
    return f"{n} {len(rows)} {m.numerator} {m.denominator} {data}\n"


# Collapse all four latent codes for a lost pair to a single observed value.
VISIBLE = bytes.maketrans(bytes([5, 6, 7]), bytes([4, 4, 4]))


def observed_id(n: int, m: Fraction, rows: list[bytearray]) -> bytes:
    digest = hashlib.sha256(f"{n} {m} {len(rows)} ".encode("ascii"))
    for row in rows:
        digest.update(row.translate(VISIBLE))
    return digest.digest()


def play(case: Campaign, counts: Counter[str]) -> Iterator[list[str]]:
    """The FIELDS that ARCI gives after each round, written as Main.lean writes them."""
    n, m, rows = case
    k = len(rows)
    state = ch.CaseHistoryState(
        ch.build_rule("lean", [f"t{i:03}" for i in range(n)], k, margin=str(m))
    )
    finished = False
    for t, row in enumerate(rows, 1):
        # The slopes for this round come from the state before it.
        slopes: dict[ch.Side, tuple[int, int]] = {}
        for side, book in state.sides.items():
            sums = [new - old for old, new in zip(book.old, book.new, strict=True)]
            slopes[side] = book._slopes(sums)  # pyright: ignore[reportPrivateUsage]  under test
        look = state.advance([PAIRS[x] for x in row])
        fields = [str(look.round), str(look.errored_pairs)]
        for side in SIDES:
            book = state.sides[side]
            crossed = getattr(look, f"{side}_crossed")
            hold = getattr(look, f"{side}_hold") or "-"
            fields.extend(map(str, (*slopes[side], *book.accounts, int(crossed), hold)))
            counts[f"{side}.hold.{hold}"] += 1
            counts[f"{side}.crossed"] += crossed
            counts["zero_balances"] += book.accounts.count(0)
            counts["remembered_crossings"] += crossed and book.wealth() < ch.THRESHOLD
        done = look.verdict.value != "INCONCLUSIVE" or t == k
        yield [*fields, look.verdict.value, str(int(done))]
        counts["after_stopping"] += finished
        finished = done
        counts["looks"] += 1
        counts["pairs"] += n
        counts["both_crossed"] += look.pass_crossed and look.block_crossed
    counts["lost_pairs"] += state.errors
    counts["campaigns_with_loss"] += state.errors > 0
    counts["campaigns"] += 1
    counts[f"verdict.{state.verdict.value}"] += 1


def compare_one(
    index: int, case: Campaign, send: IO[str], receive: IO[str], counts: Counter[str]
) -> None:
    n, m, rows = case
    send.write(encode(*case))
    send.flush()
    for t, fields in enumerate(play(case, counts), 1):
        got = receive.readline().split()
        if got != fields:
            detail = {f: (x, y) for f, x, y in zip_longest(FIELDS, fields, got) if x != y}
            raise AssertionError(
                f"campaign {index}, round {t}, N={n}, K={len(rows)}, m={m}, "
                f"got {len(got)} fields, disagreements (ARCI, Lean) {detail}. "
                f"Play it again with --case {index}"
            )
    if index < RANDOM and not any(x & 4 for row in rows for x in row):
        raise AssertionError(f"random campaign {index} has no lost pair")
    counts["random" if index < RANDOM else "unusual" if index < DRAWN else "at_a_limit"] += 1


def worker(indices: range) -> Coverage:
    if Path(ch.__file__).resolve() != RULE:
        raise SystemExit(f"{ch.__file__} is not the rule of this checkout: set PYTHONPATH to src")
    # Balances in deliberately one-sided campaigns can exceed Python's limit for decimal digits.
    # Both inputs are generated here.
    sys.set_int_max_str_digits(0)
    counts: Counter[str] = Counter()
    inputs: set[bytes] = set()
    plans: set[tuple[int, int]] = set()
    with subprocess.Popen(
        [str(EXE)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="ascii"
    ) as proc:
        assert proc.stdin and proc.stdout
        try:
            for i in indices:
                n, m, rows = case = campaign(i)
                compare_one(i, case, proc.stdin, proc.stdout, counts)
                inputs.add(observed_id(n, m, rows))
                plans.add((n, len(rows)))
            proc.stdin.close()
            if proc.stdout.read() or proc.wait() != 0:
                raise RuntimeError("unexpected trailing Lean output or nonzero exit")
        finally:
            if proc.poll() is None:
                proc.terminate()
    return counts, inputs, plans


def check_coverage(counts: Counter[str]) -> None:
    if counts["campaigns"] != TOTAL or counts["campaigns_with_loss"] < RANDOM:
        raise AssertionError("incomplete campaign coverage")
    if counts["distinct_inputs"] != TOTAL or counts["distinct_n_k"] != 200 * 35:
        raise AssertionError("repeated campaign or incomplete (N,K) coverage")
    for key in (
        "zero_balances",
        "remembered_crossings",
        "both_crossed",
        "after_stopping",
        *(f"verdict.{v}" for v in ("PASS", "BLOCK", "INCONCLUSIVE", "ERROR")),
        *(f"{s}.hold.{h}" for s in SIDES for h in ("round", "lead", "spread", "-")),
    ):
        if not counts[key]:
            raise AssertionError(f"missing coverage for {key}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m bench.case_history.lean.compare")
    parser.add_argument("--jobs", type=int, choices=(1, 2), default=2)
    subset = parser.add_mutually_exclusive_group()
    subset.add_argument("--case", type=int, help="run just one zero-based case")
    subset.add_argument("--limit", type=int, help="smoke test just the first NUM campaigns")
    subset.add_argument("--input", type=int, help="print just the input for one campaign")
    parser.add_argument("--save", type=Path, help="write the counts to this file too")
    args = parser.parse_args()
    if args.input is not None:
        print(encode(*campaign(args.input)), end="")
        return
    if args.case is not None:
        indices = range(args.case, args.case + 1)
    else:
        indices = range(args.limit if args.limit is not None else TOTAL)
    if args.jobs == 1 or args.case is not None:
        counts, inputs, plans = worker(indices)
    else:
        # A worker and its Lean child use at most two cores together.
        batches = [indices[i : i + 250] for i in range(0, len(indices), 250)]
        counts, inputs, plans = Counter(), set(), set()
        with ProcessPoolExecutor(max_workers=args.jobs) as pool:
            for result, ids, nk in pool.map(worker, batches):
                counts.update(result)
                inputs.update(ids)
                plans.update(nk)
                if counts["campaigns"] % 1000 == 0:
                    print(f"checked {counts['campaigns']} campaigns", file=sys.stderr, flush=True)
    counts["distinct_inputs"] = len(inputs)
    counts["distinct_n_k"] = len(plans)
    if indices == range(TOTAL):
        if plans != {(n, k) for n in range(1, 201) for k in range(6, 41)}:
            raise AssertionError("campaigns did not cover the exact requested (N,K) grid")
        check_coverage(counts)
    report = dict(counts, seed=SEED, mismatches=0)
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    print(text, end="")
    if args.save:
        args.save.write_text(text)


if __name__ == "__main__":
    main()
