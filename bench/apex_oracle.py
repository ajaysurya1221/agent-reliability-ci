"""Exact, offline implementation checks of the locked Apex finalists. Research only.

Run python -B -m bench.apex_oracle --out NEW.json in the validator environment with one
thread. Campaigns are drawn on the domain apex-tuning/3/oracle from benchmark settings of
all four designs and the three stress layouts, plus one historical and one synthetic
setting per design. These checks do not estimate power and are not evidence.

reference. Every sampled campaign of every locked candidate is driven round by round.
Both bets are copied before the round is handed over. This module then keeps its own
books with rational numbers and compares them with the scalar state after every round:
- wealth, as the starting capital times the product over tasks of
  1 + q (d + m - u), with q the signed stake over 64 (1 - sign m), d the paired difference,
  m the margin and u the task's shift. The shifts must sum to zero and the smallest
  possible factor of a task must be at least 1/64. Capitals are 1 and 1 at 100 tasks and
  5/9 and 4/5 at 200 tasks;
- the crossing, the baseline-shift veto and the verdict;
- both distances, as the smallest k from 0 to 320 with wealth * 2^(k/32) >= 40;
- the retirement at a look, from the candidate's cuts and effects rebuilt here from the
  two lock files with this module's own shift and correction arithmetic. The group and
  the 39 effect terms of a prefix come from the previous policy's unchanged encoding of
  its feature vector, whose first five entries are recomputed here;
- the futility class and decision, from this module's own recurrence mode.
All candidates must place identical bets on a common prefix. The vectorized scorer and
the committed-coin shares must then agree with this reference on the same campaigns.

predictability. (a) Every round after a candidate's stop is replaced by random outcomes
and the vectorized scorer must return the same verdict and launch count. (b) For a
round index r, round r and all later rounds are replaced by random outcomes before the
scalar state is driven again. Every bet up to and including the one for round r, and
every decision to continue before it, must be unchanged.

unit capital. The reference is repeated at 200 tasks with both capitals equal to one.

Any disagreement raises ArithmeticError, so a receipt exists only with zero mismatches.
The receipt records the SHA-256 of this module and of every file in apex_stop.INPUTS as
they were when the checks ran, so a receipt made before a later change to the candidate
code does not pass for it.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from collections.abc import Sequence
from fractions import Fraction as F
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from time import monotonic
from typing import Any, NamedTuple

from arci.schema import Verdict
from bench import apex_stop
from bench.edge_stop_features import single
from bench.tuned.archive import write

VERSION = "apex-oracle/1"
DOMAIN = "apex-tuning/3/oracle"
ROOT = Path(__file__).resolve().parents[1]
DESIGNS = ((100, 2), (100, 3), (200, 2), (200, 3))
STRESS = ("taskwise", "mixture50", "whole_round")
ROUNDS = 20
THRESHOLD = 40
EARLY = (2, 3, 4, 5)
LATE = (7, 9, 12, 16)
FUTILITY = (6, 8, 10, 11, 13, 14, 15, 17, 18, 19)
FIELDS = (2, 5, 6, 13, 22, 16, 21, 14, 25, 10, 4)
TOP = 320
RADIUS = 68
Row = dict[str, Any]
Bet = tuple[tuple[int, ...], int, int]
Pairs = list[tuple[int, int]]


class Rule(NamedTuple):
    cuts: dict[int, list[int]]
    effects: list[int]
    futility: dict[int, list[int]]
    forecast: int


class Outcome(NamedTuple):
    verdict: int
    launches: int
    reason: str
    shares: tuple[F, F]
    veto: bool


def rule(n: int, m: int, name: str) -> Rule:
    """A candidate's integers from the two lock files, with this module's own arithmetic."""
    key = f"{n}:{m}"
    previous = json.loads((ROOT / "bench/slack_stop_lock.json").read_bytes())["profiles"][key]
    lock = json.loads((ROOT / "bench/apex_stop_lock.json").read_bytes())
    if (
        lock["fields"] != list(FIELDS)
        or lock["futility_looks"] != list(FUTILITY)
        or lock["shifts"]["early_looks"] != list(EARLY)
        or lock["shifts"]["late_looks"] != list(LATE)
    ):
        raise ArithmeticError("the lock names other looks or blocks")
    early = late = 0
    kind = "slack_stop"
    if name != "slack_stop":
        found = re.fullmatch(r"(shift|plus)\((-?\d+),(-?\d+)\)", name)
        if found is None:
            raise ValueError("unknown candidate")
        kind, early, late = found[1], int(found[2]), int(found[3])
    cuts: dict[int, list[int]] = {}
    for t, row in zip((*EARLY, *LATE), previous["cuts"], strict=True):
        step = early if t in EARLY else late
        cuts[t] = [c if c in (-1, TOP) else min(TOP, max(-1, c + step)) for c in row]
    effects = [int(v) for v in previous["effects"]]
    futility: dict[int, list[int]] = {}
    if kind == "plus":
        profile = lock["profiles"][key]
        for block, row in zip(FIELDS, profile["delta"], strict=True):
            for j, z in enumerate(row):
                effects[100 * block + j] = min(600, max(-600, effects[100 * block + j] + 16 * z))
        futility = dict(zip(FUTILITY, profile["futility"], strict=True))
    return Rule(cuts, effects, futility, int(previous["rule"]["forecast"]))


def steps(a: int, b: int) -> int:
    """Smallest k >= 0 with 2^k b^32 >= a^32."""
    x, y = a**32, b**32
    k = max(0, x.bit_length() - y.bit_length() - 1)
    while (y << k) < x:
        k += 1
    return k


def distance(w: F) -> int:
    """Smallest k from 0 to 320 with w 2^(k/32) >= 40, and 320 when there is none."""
    if w >= THRESHOLD:
        return 0
    a, b = THRESHOLD * w.denominator, w.numerator
    cut = max(0, min(a.bit_length(), b.bit_length()) - 96)
    low, high = steps(a >> cut, (b >> cut) + 1), steps((a >> cut) + 1, b >> cut)
    return min(TOP, low if low == high else steps(a, b))


class Books:
    """This module's own record of the completed rounds of one campaign."""

    def __init__(self, n: int, m: int, forecast: int) -> None:
        self.n, self.m, self.forecast = n, m, forecast
        self.old = [0] * n
        self.new = [0] * n
        self.baseline = [0]
        self.losses = self.gains = self.rounds = 0
        self.veto = False

    def add(self, pairs: Pairs) -> None:
        for j, (x, y) in enumerate(pairs):
            self.old[j] += x
            self.new[j] += y
            self.losses += x > y
            self.gains += y > x
        self.baseline.append(self.baseline[-1] + sum(x for x, _ in pairs))
        self.rounds += 1
        t = self.rounds
        if t >= 4:
            k = t // 2
            first = F(self.baseline[k], k * self.n)
            second = F(self.baseline[t] - self.baseline[k], (t - k) * self.n)
            self.veto = self.veto or abs(first - second) >= F(1, 5)

    def mode(self) -> int:
        """Recurrence mode of the completed prefix: 0 none, 1 loss, 2 exchange, 3 mixed."""
        n, m, t = self.n, self.m, self.rounds
        size = 2 * m * n // 100
        discordant = self.losses + self.gains
        if t == 0:
            return 0
        if t == 1:
            if self.forecast == 1:
                return 3 if discordant >= 2 * size else 0
            both = self.gains >= size - 1 and self.losses >= size - 1
            return 3 if both and discordant >= 2 * size else 0
        tau = n * t * (t - 1)
        squared = sum((x - y) ** 2 for x, y in zip(self.old, self.new, strict=True))
        spread = sum(y * (t - y) for y in self.new) - sum(x * (t - x) for x in self.old)
        signal, noise = squared - discordant, max(0, spread)
        if 10000 * signal < 40 * m * tau:
            return 0
        stable_loss = sum(x - y == t for x, y in zip(self.old, self.new, strict=True))
        if t >= 3 and self.forecast >= 4:
            gained = sum(x == 0 and 3 * y >= 2 * t for x, y in zip(self.old, self.new, strict=True))
        else:
            gained = sum(y - x == t for x, y in zip(self.old, self.new, strict=True))
        if stable_loss >= size - 1 and 2 * gained >= size - 1:
            return 2
        return 1 if signal >= 6 * noise and 3 * signal >= 5 * noise else 3


class Trail:
    """Bets and this module's wealth along one campaign, shared by all candidates."""

    def __init__(self, n: int, m: int, capital: tuple[F, F]) -> None:
        self.n, self.m = n, m
        self.bets: list[tuple[Bet, Bet]] = []
        self.wealth: list[tuple[F, F]] = [capital]
        self.minimum = F(1)
        self.shifted = 0

    def advance(self, t: int, bets: tuple[Bet, Bet], pairs: Pairs) -> bool:
        """Record round t + 1, or compare with the record. True when it was new."""
        if t < len(self.bets):
            if self.bets[t] != bets:
                raise ArithmeticError("candidates place different bets on a common prefix")
            return False
        if t != len(self.bets):
            raise ArithmeticError("skipped round")
        margin = F(self.m, 100)
        grown: list[F] = []
        for side, (shifts, den, a) in enumerate(bets):
            sign = 1 - 2 * side
            if (
                type(a) is not int
                or not 0 < a < 64
                or type(den) is not int
                or den < 1
                or len(shifts) != self.n
                or sum(shifts)
            ):
                raise ArithmeticError("invalid stake or shifts that do not sum to zero")
            q = F(sign * a, 64) / (1 - sign * margin)
            top = bottom = 1
            for (u, (x, y)), count in Counter(zip(shifts, pairs, strict=True)).items():
                factor = 1 + q * (y - x + margin - F(u, den))
                least = 1 + q * (-sign + margin - F(u, den))
                if least < F(1, 64) or factor < least:
                    raise ArithmeticError("a task factor fell below 1/64")
                self.minimum = min(self.minimum, least)
                top *= factor.numerator**count
                bottom *= factor.denominator**count
            grown.append(self.wealth[t][side] * F(top, bottom))
            self.shifted += any(shifts)
        self.bets.append(bets)
        self.wealth.append((grown[0], grown[1]))
        return True


def snapshot(st: Any, side: int) -> Bet:
    committed = st.actions[side]
    shifts, den, a = st.forecast(side)
    if a != committed or any(type(v) is not int for v in shifts):
        raise ArithmeticError("forecast disagrees with the committed stake")
    return tuple(shifts), den, a


def share(w: F) -> F:
    return min(F(1), w / THRESHOLD)


def reference(
    n: int,
    m: int,
    name: str,
    r: Rule,
    old: list[list[int]],
    new: list[list[int]],
    trail: Trail,
    counts: Counter[str],
    *,
    unit: bool = False,
) -> Outcome:
    """Drive one campaign of one candidate and compare every round with the books."""
    st = apex_stop.state(n, m, name, unit_capital=unit)
    books = Books(n, m, r.forecast)
    scale = n // 100
    if st.wealths() != trail.wealth[0] or st.held or st.verdict != Verdict.INCONCLUSIVE:
        raise ArithmeticError("incorrect initial state")
    for t in range(ROUNDS):
        bets = snapshot(st, 0), snapshot(st, 1)
        pairs = list(zip(old[t], new[t], strict=True))
        if bets != (snapshot(st, 0), snapshot(st, 1)):
            raise ArithmeticError("unstable bets")
        counts["new_rounds"] += trail.advance(t, bets, pairs)
        decision = st.step_pairs(pairs)
        books.add(pairs)
        done = t + 1
        wealth = trail.wealth[done]
        counts["rounds"] += 1
        if st.round != done or st.wealths() != wealth:
            raise ArithmeticError("wealth differs from the product of the task factors")
        passed, blocked = wealth[0] >= THRESHOLD, wealth[1] >= THRESHOLD
        expected = Verdict.INCONCLUSIVE
        if blocked and not passed:
            expected = Verdict.BLOCK
        elif passed and not blocked and not books.veto:
            expected = Verdict.PASS
        reason = ""
        if passed or blocked:
            reason = "crossing" if expected != Verdict.INCONCLUSIVE else "held_crossing"
        elif done == ROUNDS:
            reason = "horizon"
        else:
            near = distance(wealth[0]), distance(wealth[1])
            mode = books.mode()
            if st.observation.mode != mode:
                raise ArithmeticError("recurrence mode differs")
            if done in r.cuts:
                x = st.stat()
                own = (*near, mode, (books.losses - books.gains) // scale)
                if x[:4] != own or x[4] != (books.losses + books.gains) // scale:
                    raise ArithmeticError("distances or counts differ at a look")
                code = single(x, done)
                if code.distance != min(near):
                    raise ArithmeticError("nearer distance differs")
                cut = r.cuts[done][code.group]
                if abs(code.distance - cut) <= RADIUS:
                    cut += sum(r.effects[j] for j in code.effects) // 16
                    counts["corrected_looks"] += 1
                counts["looks"] += 1
                if code.distance > cut:
                    reason = "look"
            elif done in r.futility:
                kind = 2 * int(mode > 0) + int(near[1] < near[0])
                counts["futility_looks"] += 1
                if min(near) > r.futility[done][kind]:
                    reason = "futility"
        if (
            decision != expected
            or st.verdict != expected
            or st.held != (bool(reason) and expected == Verdict.INCONCLUSIVE)
            or bool(st.flags) != books.veto
            or (st.held and not (passed or blocked) and st.reason != reason)
        ):
            raise ArithmeticError(f"decision differs after round {done} of {name}")
        if reason:
            code_ = {Verdict.PASS: 1, Verdict.BLOCK: -1, Verdict.INCONCLUSIVE: 0}[expected]
            counts["stop_" + reason] += 1
            return Outcome(
                code_, 2 * done + 1, reason, (share(wealth[0]), share(wealth[1])), books.veto
            )
    raise ArithmeticError("campaign ran past the horizon")


def altered(
    n: int,
    m: int,
    name: str,
    old: list[list[int]],
    new: list[list[int]],
    r: int,
    trail: Trail,
    unit: bool = False,
) -> int:
    """Drive a campaign whose rounds from index r on were replaced. Returns bets compared."""
    st = apex_stop.state(n, m, name, unit_capital=unit)
    for t in range(r + 1):
        if st.held or st.verdict != Verdict.INCONCLUSIVE:
            raise ArithmeticError("a replaced round changed an earlier decision to continue")
        if (snapshot(st, 0), snapshot(st, 1)) != trail.bets[t]:
            raise ArithmeticError("a replaced round changed a bet fixed before it")
        st.step_pairs(list(zip(old[t], new[t], strict=True)))
    return r + 1


def plan(n: int, m: int) -> list[Row]:
    """Benchmark settings for one design: every stress layout, one historical, one synthetic."""
    shortlist = import_module("bench.apex_shortlist")
    rows: list[Row] = shortlist.settings(n, m)
    chosen: list[Row] = []
    for layout in STRESS:
        part = sorted((r for r in rows if r["layout"] == layout), key=lambda r: r["key"])
        chosen += [part[(2 * i + 1) * len(part) // 8] for i in range(4)]
    for kind in ("historical", "synthetic"):
        part = sorted((r for r in rows if r["group"] == kind), key=lambda r: r["key"])
        chosen.append(part[len(part) // 2])
    return chosen


def check(n: int, m: int, exact: int, batch: int) -> list[Row]:
    """All locked candidates of one design on the sampled settings."""
    np = import_module("numpy")
    shortlist = import_module("bench.apex_shortlist")
    names = apex_stop.candidates(n, m)
    rules = {name: rule(n, m, name) for name in names}
    capital = (F(1), F(1)) if n == 100 else (F(5, 9), F(4, 5))
    rows: dict[str, Row] = {
        name: dict(
            name=name,
            n=n,
            m=m,
            digest=apex_stop.policy(n, m, name).digest,
            runs=0,
            settings=0,
            counts=Counter(),
            verdicts=Counter(),
            minimum_factor=F(1),
        )
        for name in names
    }
    for spec in plan(n, m):
        seed = sha256(f"{DOMAIN}/{spec['key']}".encode()).digest()
        rng = np.random.Generator(np.random.PCG64(int.from_bytes(seed, "big")))
        d, a, b = shortlist.draw(spec, rng, batch)
        fast = apex_stop.score_many(d, a, b, names, checks=0)
        trails = [Trail(n, m, capital) for _ in range(exact)]
        units = [Trail(n, m, (F(1), F(1))) for _ in range(exact)]
        lists = [(a[i].astype(int).tolist(), b[i].astype(int).tolist()) for i in range(exact)]
        noise = rng.integers(0, 2, size=(4, *a.shape), dtype=np.int8).astype(bool)
        noise_lists = [
            (noise[2, i].astype(int).tolist(), noise[3, i].astype(int).tolist())
            for i in range(exact)
        ]
        picks = rng.integers(0, 1000, size=batch)
        for name in names:
            row, r = rows[name], rules[name]
            counts: Counter[str] = row["counts"]
            verdict, launches = fast[name][0]
            row["settings"] += 1
            counts["fast_campaigns"] += batch
            counts["fast_replays"] += fast[name][1]
            found = apex_stop.stop(d, a[:exact], b[:exact], name, checks=0)
            for i, (old, new) in enumerate(lists):
                out = reference(n, m, name, r, old, new, trails[i], counts)
                row["runs"] += 1
                row["verdicts"][("BLOCK", "INCONCLUSIVE", "PASS")[out.verdict + 1]] += 1
                if (
                    (int(verdict[i]), int(launches[i])) != out[:2]
                    or (int(found.verdict[i]), int(found.launches[i])) != out[:2]
                    or bool(found.veto[i]) != out.veto
                ):
                    raise ArithmeticError(f"vectorized decision differs for {name}")
                for side, value in enumerate((found.passing[i], found.blocking[i])):
                    exact_share = out.shares[side]
                    if (value == 1.0) != (exact_share == 1) or abs(value - exact_share) > 1e-9:
                        raise ArithmeticError("committed-coin share differs")
                counts["shares"] += 2
                stop = (out.launches - 1) // 2
                for r_index in {stop - 1, (7 * i + len(name)) % stop}:
                    other = [
                        [row if t < r_index else fresh[t] for t, row in enumerate(arm)]
                        for arm, fresh in zip((old, new), noise_lists[i], strict=True)
                    ]
                    counts["bets_compared_after_replacing_the_coming_round"] += altered(
                        n, m, name, other[0], other[1], r_index, trails[i]
                    )
                    counts["replaced_coming_rounds_scalar"] += 1
                if n == 200 and i < max(1, exact // 4):
                    extra = reference(n, m, name, r, old, new, units[i], counts, unit=True)
                    one = apex_stop.score(d, a[i : i + 1], b[i : i + 1], name, 1, True)[0]
                    if (int(one.verdict[0]), int(one.launches[0])) != extra[:2]:
                        raise ArithmeticError("unit-capital decision differs")
                    counts["unit_capital_runs"] += 1
            # (a) Replace every round after this candidate's stop and score again.
            played = (launches.astype(np.int64) - 1) // 2
            index = np.arange(ROUNDS)[None, :, None]
            later = index >= played[:, None, None]
            again, _ = apex_stop.score(
                d, np.where(later, noise[0], a), np.where(later, noise[1], b), name, 0
            )
            if not (
                np.array_equal(again.verdict, verdict) and np.array_equal(again.launches, launches)
            ):
                raise ArithmeticError(f"rounds after the stop changed a decision of {name}")
            counts["campaigns_with_replaced_later_rounds"] += batch
            # (b) Replace the last round the candidate bet on, and everything after it,
            # and then an earlier round. The candidate must still bet on that round.
            for coming in (played - 1, (played - 1) * picks // 1000):
                later = index >= coming[:, None, None]
                moved, _ = apex_stop.score(
                    d, np.where(later, noise[2], a), np.where(later, noise[3], b), name, 0
                )
                if ((moved.launches.astype(np.int64) - 1) // 2 <= coming).any():
                    raise ArithmeticError(f"a coming round changed an earlier decision of {name}")
                counts["campaigns_with_replaced_coming_round"] += batch
        for name in names:
            rows[name]["minimum_factor"] = min(
                [rows[name]["minimum_factor"], *(t.minimum for t in (*trails, *units))]
            )
            rows[name]["counts"]["shifted_bets_seen"] += sum(t.shifted for t in trails)
    return [
        dict(
            r,
            counts=dict(sorted(r["counts"].items())),
            verdicts=dict(sorted(r["verdicts"].items())),
            minimum_factor=str(r["minimum_factor"]),
            mismatches=0,
        )
        for r in rows.values()
    ]


def fingerprint(ref: str) -> str:
    """SHA-256 of one repository file with its line endings normalized."""
    return sha256((ROOT / ref).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def inputs() -> dict[str, str]:
    """Every file that defines the candidates, as it is now."""
    return {ref: fingerprint(ref) for ref in apex_stop.INPUTS}


def audit(exact: int = 6, batch: int = 600) -> Row:
    if exact < 1 or batch < exact:
        raise ValueError("expected at least one exact campaign inside each batch")
    start = monotonic()
    before = inputs()
    rows: list[Row] = []
    for n, m in DESIGNS:
        rows += check(n, m, exact, batch)
        print(f"{n}:{m} done after {monotonic() - start:.0f}s", flush=True)
    counts: Counter[str] = Counter()
    verdicts: Counter[str] = Counter()
    for row in rows:
        counts.update(row["counts"])
        verdicts.update(row["verdicts"])
    if inputs() != before:
        raise ArithmeticError("a candidate input changed while the checks ran")
    return dict(
        version=VERSION,
        domain=DOMAIN,
        eligible_for_ci=False,
        lock_sha256=apex_stop.LOCK_SHA256,
        oracle_sha256=fingerprint("bench/apex_oracle.py"),
        inputs_sha256=before,
        settings_per_design=dict(
            stress_layouts=list(STRESS), per_layout=4, historical=1, synthetic=1
        ),
        exact_campaigns_per_setting=exact,
        vectorized_campaigns_per_setting=batch,
        candidates=len(rows),
        runs=sum(r["runs"] for r in rows),
        mismatches=0,
        counts=dict(sorted(counts.items())),
        verdicts=dict(sorted(verdicts.items())),
        minimum_factor=str(min(F(r["minimum_factor"]) for r in rows)),
        rows=rows,
    )


def main(argv: Sequence[str] | None = None) -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--exact", type=int, default=6)
    cli.add_argument("--batch", type=int, default=600)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args(argv)
    report = audit(args.exact, args.batch)
    write(args.out, report)
    print("Checked", report["runs"], "campaigns and", report["counts"]["rounds"], "rounds")


if __name__ == "__main__":
    main()
