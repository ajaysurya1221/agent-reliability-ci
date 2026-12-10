"""Gate-2: the one count. Everything here follows PREREGISTRATION-gate-2-part-2.md.

    analyze.py --data DIR --out DIR

DIR for --data holds state.json and the round folders. The rule under test is the released
kernel, imported from this checkout's src/arci/change_interval.py and called as it is.
Every number written is an integer, a string or a fraction "a/b" in lowest terms, so that a
second program can reproduce the files byte for byte.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from fractions import Fraction
from math import comb, isqrt
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[4] / "src"))

from arci.change_interval import crossed, limits, stake_unit  # noqa: E402

CONFIG = json.loads((HERE / "configs.json").read_text(encoding="utf-8", errors="replace"))
BUDGETS = (3, 5, 10)
LOSSES = (2, 5, 10)
BLOCK_J, PASS_J = 4, 10
MIN_ROUNDS = 30
MIN_HALF = 10
VERSIONS = 199
DRAWS = 200
FORECAST_CAMPAIGNS = 1000
REFERENCE_STUDIES = 199
SIZE = {"an-agent": 96, "an-tool": 500, "oa-agent": 96, "oa-tool": 500}
CELLS = ("an-agent", "an-tool", "oa-agent", "oa-tool")
CLASS_C = {
    "an-agent": (
        ("bare", "base-1", "bare"),
        ("effort", "base-1", "effort"),
        ("downgrade", "base-1", "old"),
        ("upgrade", "old", "base-1"),
    ),
    "an-tool": (("effort", "base-1", "effort"),),
    "oa-agent": (
        ("swap", "base-1", "swap"),
        ("unswap", "swap", "base-1"),
        ("effort", "base-1", "effort"),
    ),
    "oa-tool": (("swap", "base-1", "swap"), ("unswap", "swap", "base-1")),
}
MILLION = 10**6
T_TOST = {96: Fraction(1985251, MILLION), 500: Fraction(1964729, MILLION)}
T_BONF = {
    (96, 3): Fraction(2437110, MILLION),
    (96, 5): Fraction(2628576, MILLION),
    (96, 10): Fraction(2874073, MILLION),
    (500, 3): Fraction(2402079, MILLION),
    (500, 5): Fraction(2585718, MILLION),
    (500, 10): Fraction(2819573, MILLION),
}
T_RUN = {
    3: Fraction(2776445, MILLION),
    5: Fraction(2306004, MILLION),
    10: Fraction(2100922, MILLION),
}
# By degrees of freedom 29 to 47, in millionths: the 97.5th percentile of Student's t, and
# the 10th percentile of chi-square.
T_975 = {
    29: 2045230, 30: 2042272, 31: 2039513, 32: 2036933, 33: 2034515, 34: 2032245, 35: 2030108,
    36: 2028094, 37: 2026192, 38: 2024394, 39: 2022691, 40: 2021075, 41: 2019541, 42: 2018082,
    43: 2016692, 44: 2015368, 45: 2014103, 46: 2012896, 47: 2011741,
}  # fmt: skip
CHI2_10 = {
    29: 19767744, 30: 20599235, 31: 21433565, 32: 22270594, 33: 23110197, 34: 23952253,
    35: 24796655, 36: 25643300, 37: 26492094, 38: 27342950, 39: 28195785, 40: 29050523,
    41: 29907091, 42: 30765423, 43: 31625454, 44: 32487126, 45: 33350381, 46: 34215167,
    47: 35081432,
}  # fmt: skip
TAU, DELTA = Fraction(2, 100), Fraction(5, 100)
PASS, FAIL, VOID = 1, 0, 2
VERDICTS = ("BLOCK", "PASS", "INCONCLUSIVE")
GATES = (
    "arci_interval",
    "drop_any",
    "drop_2pt",
    "drop_5pt",
    "sign",
    "sign_peek",
    "tost",
    "tost_bonf",
    "run_t",
)
Counts = tuple[int, int, int, int]  # minus, zero, plus, void


def H(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def frac(value: Fraction | int) -> str:
    value = Fraction(value)
    return f"{value.numerator}/{value.denominator}"


def root_hundredths(square: Fraction) -> int:
    """floor(100 * sqrt(square)) for a non-negative fraction, in integers."""
    return isqrt(square.numerator * 10**4 // square.denominator) if square > 0 else 0


def dump(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def write(path: Path, lines: list[Any]) -> None:
    path.write_text("".join(dump(line) + "\n" for line in lines), encoding="utf-8")


# --- records ----------------------------------------------------------------------------


def number(label: str) -> int:
    return int(label[6:])


def parsed(text: str) -> Any:
    """The JSON value of `text`, or None when it is not JSON."""
    try:
        return json.loads(text)
    except (ValueError, RecursionError):
        return None


def text_of(path: Path) -> str | None:
    """A file's text, with a byte that is not UTF-8 replaced, or None when it cannot be opened."""
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value <= MILLION


def read_run(
    folder: Path, config: dict[str, Any], ids: list[str]
) -> tuple[list[int] | None, str, dict[str, int]]:
    """One run's outcomes in the order of `ids`, or None and why the round is not complete."""
    rows_file = folder / f"{config['id']}.jsonl"
    meta_file = folder / f"{config['id']}.meta.json"
    if not rows_file.is_file() or not meta_file.is_file():
        return None, "file missing", {}
    meta_text, rows_text = text_of(meta_file), text_of(rows_file)
    if meta_text is None or rows_text is None:
        return None, "unreadable", {}
    meta = parsed(meta_text)
    rows = [parsed(line) for line in rows_text.splitlines() if line.strip()]
    if (
        not isinstance(meta, dict)
        or not is_number(meta.get("cost_usd"))
        or not is_number(meta.get("seconds"))
        or any(not isinstance(r, dict) or not isinstance(r.get("task_id"), str) for r in rows)
    ):
        return None, "unreadable", {}
    if meta.get("inspect_status") != "success":
        return None, "status", {}
    if meta.get("returned_models") != [config["model"].split("/", 1)[1]]:
        return None, "model name", {}
    seen: dict[str, list[Any]] = {}
    at_limit = 0
    for row in rows:
        seen.setdefault(row["task_id"], []).append(row.get("outcome"))
        at_limit += row.get("limit") is not None
    known = set(ids)
    if any(task not in known for task in seen):
        return None, "unknown task", {}
    out: list[int] = []
    for task in ids:
        got = seen.get(task, [])
        if got == ["pass"]:
            out.append(PASS)
        elif got == ["fail"]:
            out.append(FAIL)
        else:
            out.append(VOID)
    if 50 * out.count(VOID) > len(ids):
        return None, "void tasks", {}
    extra = {
        "at_limit": at_limit,
        "cost_microusd": round(meta["cost_usd"] * MILLION),
        "tenths_of_seconds": round(meta["seconds"] * 10),
    }
    return out, "", extra


class Cell:
    def __init__(self, name: str, data: Path, done: list[str], labels: list[str]) -> None:
        self.name = name
        self.n = SIZE[name]
        list_name = "agent_suite_ids.txt" if name.endswith("agent") else "tool_suite_ids.txt"
        self.ids = (HERE / list_name).read_text(encoding="utf-8", errors="replace").splitlines()
        assert len(set(self.ids)) == self.n == len(self.ids)
        self.configs = [c for c in CONFIG["configs"] if c["id"].startswith(name + "-")]
        self.labels: list[str] = []
        self.left_out: list[dict[str, str]] = []
        self.runs: dict[str, list[list[int]]] = {self.key(c): [] for c in self.configs}
        self.extra: dict[str, dict[str, int]] = {
            self.key(c): {"at_limit": 0, "cost_microusd": 0, "tenths_of_seconds": 0}
            for c in self.configs
        }
        for label in labels:
            if label not in done:
                self.left_out.append({"round": label, "reason": "not done"})
                continue
            got: dict[str, tuple[list[int], dict[str, int]]] = {}
            reason = ""
            for config in self.configs:
                run, why, extra = read_run(data / label, config, self.ids)
                if run is None:
                    reason = f"{config['id']}: {why}"
                    break
                got[self.key(config)] = (run, extra)
            if reason:
                self.left_out.append({"round": label, "reason": reason})
                continue
            self.labels.append(label)
            for key, (run, extra) in got.items():
                self.runs[key].append(run)
                for field, value in extra.items():
                    self.extra[key][field] += value
        self.M = len(self.labels)
        self.evaluated = self.M >= MIN_ROUNDS
        half = CONFIG["max_rounds"] // 2
        self.first = [r for r, label in enumerate(self.labels) if number(label) <= half]
        self.second = [r for r, label in enumerate(self.labels) if number(label) > half]
        self.all = list(range(self.M))
        self.odd = [r for r, label in enumerate(self.labels) if number(label) % 2 == 1]
        self.even = [r for r, label in enumerate(self.labels) if number(label) % 2 == 0]

    def key(self, config: dict[str, Any]) -> str:
        return config["id"][len(self.name) + 1 :]


def pair_rows(old: list[list[int]], new: list[list[int]]) -> list[list[int]]:
    """Per round, per task: -1 minus, +1 plus, 0 zero, 2 void."""
    out = []
    for a, b in zip(old, new, strict=True):
        row = []
        for x, y in zip(a, b, strict=True):
            if x == VOID or y == VOID:
                row.append(2)
            elif x == PASS and y == FAIL:
                row.append(-1)
            elif x == FAIL and y == PASS:
                row.append(1)
            else:
                row.append(0)
        out.append(row)
    return out


def counts(row: list[int]) -> Counts:
    return row.count(-1), row.count(0), row.count(1), row.count(2)


def planted(cell: Cell, loss: int) -> list[list[int]] | None:
    """base-2 with passes turned into fails for a loss of `loss` points, or None when skipped."""
    base = cell.runs["base-2"]
    passes = sum(run.count(PASS) for run in base)
    scale = loss * cell.M * cell.n
    if 100 * passes < 2 * scale:
        return None
    out = []
    for label, run in zip(cell.labels, base, strict=True):
        new = list(run)
        for t, task in enumerate(cell.ids):
            if new[t] == PASS:
                u = int(H(f"gate-2|flip|{cell.name}|{task}|{label}")[:16], 16)
                if u * 100 * passes < scale * 2**64:
                    new[t] = FAIL
        out.append(new)
    return out


def comparisons(cell: Cell) -> list[tuple[str, str, list[list[int]], list[list[int]]]]:
    """(name, class, old runs, new runs), in the order they are written."""
    runs = cell.runs
    out = [("same", "A", runs["base-1"], runs["base-2"])]
    for loss in LOSSES:
        new = planted(cell, loss)
        if new is not None:
            out.append((f"planted-{loss}", "B", runs["base-1"], new))
    for name, old, new_key in CLASS_C[cell.name]:
        out.append((name, "C", runs[old], runs[new_key]))
    return out


def shuffled(cell: Cell, version: int) -> dict[str, list[list[int]]]:
    out = {key: [[0] * cell.n for _ in range(cell.M)] for key in cell.runs}
    for t, task in enumerate(cell.ids):
        order = sorted(
            range(cell.M),
            key=lambda r: H(f"gate-2|shuffle|{version}|{cell.name}|{task}|{cell.labels[r]}"),
        )
        for j, source in enumerate(order):
            for key, runs in cell.runs.items():
                out[key][j][t] = runs[source][t]
    return out


# --- campaigns --------------------------------------------------------------------------


def blocks(m: int, k: int) -> list[list[int]]:
    return [list(range(b * k, (b + 1) * k)) for b in range(m // k)]


def draws(cell: Cell, k: int, prefix: str, among: list[int]) -> list[list[int]]:
    out = []
    for i in range(DRAWS):
        ranked = sorted(
            among,
            key=lambda r: H(f"gate-2|{prefix}|{cell.name}|k={k}|i={i}|{cell.labels[r]}"),
        )
        out.append(sorted(ranked[:k]))
    return out


def rule(n: int, k: int, per_round: list[Counts]) -> tuple[str, int, int, int]:
    """(verdict, lo, hi, rounds used) of the interval rule on one campaign."""
    a = stake_unit(n, k)
    minus = zero = plus = void = 0
    lo, hi = -200, 200
    verdict, used = "INCONCLUSIVE", k
    for r, (dm, dz, dp, dv) in enumerate(per_round, 1):
        minus, zero, plus, void = minus + dm, zero + dz, plus + dp, void + dv
        lo_r, hi_r = limits(a, minus, zero, plus, void)
        if verdict == "INCONCLUSIVE":
            if lo_r >= BLOCK_J:
                verdict, used = "BLOCK", r
            elif hi_r <= PASS_J:
                verdict, used = "PASS", r
        lo, hi = max(lo, lo_r), min(hi, hi_r)
    return verdict, lo, hi, used


_CROSSED: dict[tuple[str, int, int, int, int], bool] = {}


def reached(side: str, a: int, minus: int, zero: int, plus: int) -> bool:
    key = (side, a, minus, zero, plus)
    if key not in _CROSSED:
        j = BLOCK_J if side == "block" else PASS_J
        _CROSSED[key] = crossed(side, j, a, minus, zero, plus)  # type: ignore[arg-type]
    return _CROSSED[key]


def verdict_only(n: int, k: int, per_round: list[Counts]) -> str:
    """The verdict of `rule`, from two crossings a round instead of two limits."""
    a = stake_unit(n, k)
    minus = zero = plus = void = 0
    for dm, dz, dp, dv in per_round:
        minus, zero, plus, void = minus + dm, zero + dz, plus + dp, void + dv
        if reached("block", a, minus, zero, plus + void):
            return "BLOCK"
        if reached("pass", a, minus + void, zero, plus):
            return "PASS"
    return "INCONCLUSIVE"


def two_margin(loss: Fraction, w: Fraction) -> str:
    if loss > TAU and (loss - TAU) ** 2 > w:
        return "BLOCK"
    if loss < DELTA and (DELTA - loss) ** 2 > w:
        return "PASS"
    return "INCONCLUSIVE"


def sign_rule(minus: int, plus: int) -> bool:
    m = minus + plus
    return minus > plus and 40 * sum(comb(m, x) for x in range(minus, m + 1)) < 2**m


def tost_at(pairs: list[list[int]], n: int, t: Fraction) -> str:
    r = len(pairs)
    total = [0] * n
    for row in pairs:
        for i, d in enumerate(row):
            if d != 2:
                total[i] += d
    s1 = sum(total)
    s2 = sum(x * x for x in total)
    loss = Fraction(-s1, n * r)
    variance = (Fraction(s2, r * r) - Fraction(s1 * s1, r * r * n)) / (n - 1)
    return two_margin(loss, t * t * variance / n)


def other_gates(
    n: int, k: int, pairs: list[list[int]], old: list[list[int]], new: list[list[int]]
) -> dict[str, str]:
    """Verdicts of the simpler gates on one campaign; the arguments hold its rounds in order."""
    b = [run.count(PASS) for run in old]
    c = [run.count(PASS) for run in new]
    big_b, big_c, big_n = sum(b), sum(c), n * k
    out: dict[str, str] = {}
    out["drop_any"] = "BLOCK" if big_c < big_b else "PASS"
    out["drop_2pt"] = "BLOCK" if 50 * (big_b - big_c) >= big_n else "PASS"
    out["drop_5pt"] = "BLOCK" if 20 * (big_b - big_c) >= big_n else "PASS"
    minus = plus = 0
    peek = False
    for row in pairs:
        minus += row.count(-1)
        plus += row.count(1)
        peek = peek or sign_rule(minus, plus)
    out["sign"] = "BLOCK" if sign_rule(minus, plus) else "PASS"
    out["sign_peek"] = "BLOCK" if peek else "PASS"
    out["tost"] = tost_at(pairs, n, T_TOST[n])
    bonf = "INCONCLUSIVE"
    for r in range(1, k + 1):
        bonf = tost_at(pairs[:r], n, T_BONF[(n, k)])
        if bonf != "INCONCLUSIVE":
            break
    out["tost_bonf"] = bonf
    mean_b, mean_c = Fraction(big_b, k), Fraction(big_c, k)
    v = (sum((x - mean_b) ** 2 for x in b) + sum((x - mean_c) ** 2 for x in c)) / (
        (2 * k - 2) * n * n
    )
    out["run_t"] = two_margin(Fraction(big_b - big_c, big_n), T_RUN[k] ** 2 * v * 2 / k)
    return out


# --- whole-run shift --------------------------------------------------------------------


def variance(values: list[int]) -> Fraction:
    """Sample variance (divisor len - 1) as an exact fraction."""
    m = len(values)
    s1, s2 = sum(values), sum(x * x for x in values)
    return Fraction(m * s2 - s1 * s1, m * (m - 1))


def expected(series: list[list[int]]) -> Fraction:
    """The sum over tasks of the variance of the task's values across rounds."""
    return sum((variance([row[t] for row in series]) for t in range(len(series[0]))), Fraction(0))


def as_indicator(runs: list[list[int]]) -> list[list[int]]:
    return [[1 if x == PASS else 0 for x in run] for run in runs]


def as_difference(pairs: list[list[int]]) -> list[list[int]]:
    return [[0 if d == 2 else d for d in row] for row in pairs]


def series_of(cell: Cell, runs: dict[str, list[list[int]]]) -> list[tuple[str, str, Any]]:
    """(test, series name, rounds x tasks values) for D1 and D2 of one cell."""
    out: list[tuple[str, str, Any]] = [("D1", key, as_indicator(runs[key])) for key in runs]
    out.append(("D2", "same", as_difference(pair_rows(runs["base-1"], runs["base-2"]))))
    return out


# --- forecast ---------------------------------------------------------------------------


def stream(name: str) -> random.Random:
    return random.Random(int(H(name)[:16], 16))


def simulated_round(rng: random.Random, n: int, loss: Fraction, gain: Fraction) -> Counts:
    minus = rng.binomialvariate(n, loss.numerator / loss.denominator) if loss > 0 else 0
    if gain == 0 or minus == n:
        plus = 0
    else:
        share = (gain.numerator / gain.denominator) / (1 - loss.numerator / loss.denominator)
        plus = rng.binomialvariate(n - minus, min(1.0, share))
    return minus, n - minus - plus, plus, 0


def forecast(
    rng: random.Random, n: int, loss: Fraction, gain: Fraction, campaigns: int
) -> dict[str, int]:
    tally = dict.fromkeys(VERDICTS, 0)
    for _ in range(campaigns):
        tally[verdict_only(n, 5, [simulated_round(rng, n, loss, gain) for _ in range(5)])] += 1
    return tally


def rates(per_round: list[Counts], n: int, among: list[int]) -> tuple[Fraction, Fraction]:
    pairs = n * len(among)
    return (
        Fraction(sum(per_round[r][0] for r in among), pairs),
        Fraction(sum(per_round[r][2] for r in among), pairs),
    )


def observed(n: int, per_round: list[Counts], sets: list[list[int]]) -> dict[str, int]:
    tally = dict.fromkeys(VERDICTS, 0)
    for chosen in sets:
        tally[verdict_only(n, 5, [per_round[r] for r in chosen])] += 1
    return tally


def error(fore: dict[str, int], seen: dict[str, int], campaigns: int) -> Fraction:
    return max(abs(Fraction(fore[v], campaigns) - Fraction(seen[v], DRAWS)) for v in VERDICTS)


def forecast_check(
    cell: Cell,
    name: str,
    split: str,
    per_round: list[Counts],
    learn: list[int],
    sets: list[list[int]],
    campaigns: int,
    studies: int,
) -> dict[str, Any]:
    """Forecast from the rounds in `learn`, against the verdicts on the campaigns in `sets`."""
    n = cell.n
    loss, gain = rates(per_round, n, learn)
    base = f"gate-2|U1|{split}|{cell.name}|{name}"
    fore = forecast(stream(base + "|F"), n, loss, gain, campaigns)
    seen = observed(n, per_round, sets)
    e = error(fore, seen, campaigns)
    at_least = 0
    for q in range(studies):
        rng = stream(f"{base}|R|{q}")
        study = [simulated_round(rng, n, loss, gain) for _ in range(cell.M)]
        loss_q, gain_q = rates(study, n, learn)
        fore_q = forecast(stream(f"{base}|R|{q}|F"), n, loss_q, gain_q, campaigns)
        if error(fore_q, observed(n, study, sets), campaigns) >= e:
            at_least += 1
    return {
        "loss_rate": frac(loss),
        "gain_rate": frac(gain),
        "forecast": fore,
        "observed": seen,
        "error": frac(e),
        "p_numerator": 1 + at_least,
    }


# --- the count --------------------------------------------------------------------------


def tail_bar(blocks_total: int) -> int:
    """The smallest c with P(Binomial(B, 1/40) >= c) <= 1/50."""
    tail = Fraction(1)
    for c in range(blocks_total + 2):
        if tail <= Fraction(1, 50):
            return c
        tail -= (
            comb(blocks_total, c) * Fraction(1, 40) ** c * Fraction(39, 40) ** (blocks_total - c)
        )
    raise AssertionError


def headline(
    v1: list[bool | None],
    blocks_met: bool | None,
    pair_flag: bool,
    run_flag: bool,
    u1_met: bool | None,
) -> str:
    """The headline sentence. `v1` holds the two V1 results, 96 tasks first."""
    if any(met is None for met in v1):
        return "not judged"
    start = "On fresh reruns of hosted models, wrong statements about an unchanged agent "
    over = [size for size, met in zip(("96", "500"), v1, strict=True) if not met]
    if over == ["96", "500"]:
        sentence = start + "exceeded the 2.5% bound at 96 and at 500 tasks."
    elif over:
        sentence = start + f"exceeded the 2.5% bound at {over[0]} tasks."
    else:
        sentence = start + "stayed within the 2.5% bound at 96 and at 500 tasks."
    if blocks_met is False:
        sentence += " Separate blocks of rounds held more wrong statements than the bound allows."
    if pair_flag:
        sentence += (
            " Two identical runs differed from round to round by more than independent tasks"
            " would give."
        )
    if run_flag:
        sentence += " Run totals varied more than independent tasks would give."
    if u1_met is False:
        sentence += " Forecasts of the verdict shares did not hold on the later rounds."
    return sentence


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--test-scale", action="store_true", help="smaller simulations, for tests")
    options = parser.parse_args()
    versions = 9 if options.test_scale else VERSIONS
    studies = 9 if options.test_scale else REFERENCE_STUDIES
    campaigns = 100 if options.test_scale else FORECAST_CAMPAIGNS
    state_file = options.data / "state.json"
    state = parsed(state_file.read_text(encoding="utf-8", errors="replace"))
    if not isinstance(state, dict) or not isinstance(state.get("done"), list):
        raise SystemExit("state.json is not a JSON object with a list `done`: nothing is counted")
    labels = [f"round-{k + 1:02d}" for k in range(CONFIG["max_rounds"])]
    every = [Cell(name, options.data, state["done"], labels) for name in CELLS]
    options.out.mkdir(parents=True, exist_ok=True)

    write(
        options.out / "rounds.jsonl",
        [
            {
                "cell": c.name,
                "n": c.n,
                "M": c.M,
                "evaluated": c.evaluated,
                "complete": c.labels,
                "left_out": c.left_out,
                "first_half": len(c.first),
                "second_half": len(c.second),
            }
            for c in every
        ],
    )
    write(
        options.out / "runs.jsonl",
        [
            {
                "cell": c.name,
                "config": config["id"],
                "passes": [run.count(PASS) for run in c.runs[c.key(config)]],
                "void": [run.count(VOID) for run in c.runs[c.key(config)]],
                **c.extra[c.key(config)],
            }
            for c in every
            for config in c.configs
        ],
    )
    cells = [c for c in every if c.evaluated]

    campaigns_out: list[Any] = []
    counts_out: list[Any] = []
    forecast_out: list[Any] = []
    reference_out: list[Any] = []
    tallies: dict[tuple[str, str, int, str], dict[str, int]] = {}
    for cell in cells:
        halves_ok = len(cell.first) >= MIN_HALF and len(cell.second) >= MIN_HALF
        parity_ok = len(cell.odd) >= MIN_HALF and len(cell.even) >= MIN_HALF
        late = draws(cell, 5, "late", cell.second) if halves_ok else []
        even = draws(cell, 5, "even", cell.even) if parity_ok else []
        for name, kind_class, old, new in comparisons(cell):
            pairs = pair_rows(old, new)
            per_round = [counts(row) for row in pairs]
            for split, ok, learn, sets in (
                ("halves", halves_ok, cell.first, late),
                ("odd-even", parity_ok, cell.odd, even),
            ):
                line: dict[str, Any] = {
                    "cell": cell.name,
                    "comparison": name,
                    "class": kind_class,
                    "split": split,
                    "judged": ok,
                }
                if ok:
                    line.update(
                        forecast_check(
                            cell, name, split, per_round, learn, sets, campaigns, studies
                        )
                    )
                forecast_out.append(line)
            below_2 = above_5 = False
            if kind_class == "C":
                per = [c[0] - c[2] for c in per_round]
                mean = Fraction(sum(per), cell.M)
                half_sq = Fraction(T_975[cell.M - 1], MILLION) ** 2 * variance(per) / cell.M
                low_gap = Fraction(2 * cell.n, 100) - mean  # 2 points less the mean, in tasks
                high_gap = mean - Fraction(5 * cell.n, 100)
                below_2 = low_gap > 0 and half_sq < low_gap**2
                above_5 = high_gap > 0 and half_sq < high_gap**2
                loss_points = 100 * mean / cell.n
                reference_out.append(
                    {
                        "cell": cell.name,
                        "comparison": name,
                        "minus": sum(c[0] for c in per_round),
                        "plus": sum(c[2] for c in per_round),
                        "void": sum(c[3] for c in per_round),
                        "loss_points": frac(loss_points),
                        "loss_hundredths": (1 if loss_points >= 0 else -1)
                        * (abs(loss_points).numerator * 100 // abs(loss_points).denominator),
                        "half_width_hundredths": root_hundredths(half_sq * 10**4 / cell.n**2),
                        "below_2": below_2,
                        "above_5": above_5,
                    }
                )
            truth = {"A": 0, "B": int(name.split("-")[1]) if kind_class == "B" else 0}.get(
                kind_class
            )
            for k in BUDGETS:
                kinds = [("block", blocks(cell.M, k)), ("draw", draws(cell, k, "draw", cell.all))]
                if k == 5 and halves_ok:
                    kinds.append(("late", late))
                if k == 5 and parity_ok:
                    kinds.append(("even", even))
                for kind, chosen_sets in kinds:
                    tally = {gate: dict.fromkeys(VERDICTS, 0) for gate in GATES}
                    against = dict.fromkeys(GATES, 0)
                    extra = {
                        "claims_more": 0,
                        "claims_less": 0,
                        "width": 0,
                        "rounds_used": 0,
                        "t": 0,
                    }
                    for index, chosen in enumerate(chosen_sets):
                        rounds = [per_round[r] for r in chosen]
                        verdict, lo, hi, used = rule(cell.n, k, rounds)
                        assert verdict == verdict_only(cell.n, k, rounds)
                        others = other_gates(
                            cell.n,
                            k,
                            [pairs[r] for r in chosen],
                            [old[r] for r in chosen],
                            [new[r] for r in chosen],
                        )
                        verdicts = {"arci_interval": verdict, **others}
                        for gate, got in verdicts.items():
                            tally[gate][got] += 1
                            against[gate] += (got == "BLOCK" and below_2) or (
                                got == "PASS" and above_5
                            )
                        extra["width"] += hi - lo
                        extra["rounds_used"] += used
                        extra["t"] += max(lo, -hi)
                        if truth is not None:
                            extra["claims_more"] += lo >= 2 * truth
                            extra["claims_less"] += hi <= 2 * truth
                        campaigns_out.append(
                            {
                                "cell": cell.name,
                                "comparison": name,
                                "k": k,
                                "kind": kind,
                                "index": index,
                                "rounds": [number(cell.labels[r]) for r in chosen],
                                "lo": lo,
                                "hi": hi,
                                "verdict": verdict,
                                "used": used,
                                "others": "".join(others[g][0] for g in GATES[1:]),
                            }
                        )
                    line = {
                        "cell": cell.name,
                        "comparison": name,
                        "class": kind_class,
                        "k": k,
                        "kind": kind,
                        "campaigns": len(chosen_sets),
                        "gates": tally,
                        **extra,
                    }
                    if truth is None:
                        del line["claims_more"], line["claims_less"]
                        line["against_reference"] = against
                    counts_out.append(line)
                    tallies[(cell.name, name, k, kind)] = extra
    write(options.out / "campaigns.jsonl", campaigns_out)
    write(options.out / "counts.jsonl", counts_out)
    write(options.out / "forecast.jsonl", forecast_out)
    write(options.out / "reference.jsonl", reference_out)

    # Whole-run shift: the real series, then the shuffled versions.
    drift_out: list[Any] = []
    real: dict[str, Fraction] = {"D1": Fraction(0), "D2": Fraction(0)}
    spread: dict[tuple[str, str, str], Fraction] = {}
    t_real = {cell.name: tallies[(cell.name, "same", 5, "draw")]["t"] for cell in cells}
    for cell in cells:
        for test, key, series in series_of(cell, cell.runs):
            e = expected(series)
            spread[(cell.name, test, key)] = e
            s2 = variance([sum(row) for row in series])
            if e > 0:
                real[test] += s2 / e
            upper = s2 * (cell.M - 1) / Fraction(CHI2_10[cell.M - 1], MILLION) - e
            drift_out.append(
                {
                    "test": test,
                    "cell": cell.name,
                    "series": key,
                    "s2": frac(s2),
                    "expected": frac(e),
                    "shift_hundredths": root_hundredths(
                        max(Fraction(0), s2 - e) * 10**4 / cell.n**2
                    ),
                    "upper_hundredths": root_hundredths(
                        max(Fraction(0), upper) * 10**4 / cell.n**2
                    ),
                    "one_point_not_excluded": upper * 10**4 > cell.n**2,
                }
            )
    at_least = {"D1": 0, "D2": 0, 96: 0, 500: 0}
    v2_cell = {cell.name: 0 for cell in cells}
    shuffles_out: list[Any] = []

    def by_size(t: dict[str, int], n: int) -> int:
        return sum(t[cell.name] for cell in cells if cell.n == n)

    for version in range(versions):
        got = {"D1": Fraction(0), "D2": Fraction(0)}
        t_by_cell: dict[str, int] = {}
        for cell in cells:
            runs = shuffled(cell, version)
            for test, key, series in series_of(cell, runs):
                # a shuffle leaves each task's variance as it was
                e = spread[(cell.name, test, key)]
                if e > 0:
                    got[test] += variance([sum(row) for row in series]) / e
            per_round = [counts(row) for row in pair_rows(runs["base-1"], runs["base-2"])]
            t = 0
            for chosen in draws(cell, 5, "draw", cell.all):
                _, lo, hi, _ = rule(cell.n, 5, [per_round[r] for r in chosen])
                t += max(lo, -hi)
            t_by_cell[cell.name] = t
            v2_cell[cell.name] += t >= t_real[cell.name]
        at_least["D1"] += got["D1"] >= real["D1"]
        at_least["D2"] += got["D2"] >= real["D2"]
        for n in (96, 500):
            at_least[n] += by_size(t_by_cell, n) >= by_size(t_real, n)
        shuffles_out.append(
            {"version": version, "d1": frac(got["D1"]), "d2": frac(got["D2"]), "t": t_by_cell}
        )
    write(options.out / "drift.jsonl", drift_out)
    write(options.out / "shuffles.jsonl", shuffles_out)

    # The criteria.
    summary: list[Any] = [
        {
            "criterion": "scale",
            "versions": versions,
            "reference_studies": studies,
            "forecast_campaigns": campaigns,
            "evaluated": [c.name for c in cells],
        }
    ]

    def pooled(n: int, comparison: str, kind: str) -> tuple[int, int, int] | None:
        rows = [
            (tallies[key], len(blocks(c.M, 5)) if kind == "block" else DRAWS)
            for c in cells
            if c.n == n and (key := (c.name, comparison, 5, kind)) in tallies
        ]
        if not rows:
            return None
        return (
            sum(r["claims_more"] for r, _ in rows),
            sum(r["claims_less"] for r, _ in rows),
            sum(total for _, total in rows),
        )

    def share_line(criterion: str, n: int, comparison: str) -> dict[str, Any]:
        got = pooled(n, comparison, "draw")
        line: dict[str, Any] = {"criterion": criterion, "n": n, "comparison": comparison}
        if got is None:
            return {**line, "met": None}
        more, less, total = got
        return {
            **line,
            "claims_more": more,
            "claims_less": less,
            "draws": total,
            "met": 40 * more <= total and 40 * less <= total,
        }

    v1 = [share_line("V1", n, "same") for n in (96, 500)]
    summary.extend(v1)
    block_rows = [pooled(n, "same", "block") for n in (96, 500)]
    blocks_met: bool | None = None
    if any(block_rows):
        more = sum(r[0] for r in block_rows if r)
        less = sum(r[1] for r in block_rows if r)
        total = sum(r[2] for r in block_rows if r)
        bar = tail_bar(total)
        blocks_met = more < bar and less < bar
        summary.append(
            {
                "criterion": "V1-blocks",
                "blocks": total,
                "bar": bar,
                "claims_more": more,
                "claims_less": less,
                "met": blocks_met,
            }
        )
    else:
        summary.append({"criterion": "V1-blocks", "met": None})
    v3 = [share_line("V3", n, f"planted-{loss}") for n in (96, 500) for loss in LOSSES]
    summary.extend(v3)
    flags: dict[str, bool] = {}
    for n in (96, 500):
        if not any(cell.n == n for cell in cells):
            summary.append({"criterion": "V2", "n": n, "flag": None})
            continue
        flagged = 40 * (1 + at_least[n]) <= versions + 1
        flags["V2"] = flags.get("V2", False) or flagged
        summary.append(
            {
                "criterion": "V2",
                "n": n,
                "statistic": by_size(t_real, n),
                "p_numerator": 1 + at_least[n],
                "p_denominator": versions + 1,
                "flag": flagged,
            }
        )
    for test in ("D1", "D2"):
        if not any(e > 0 for (_, kind, _), e in spread.items() if kind == test):
            summary.append({"criterion": test, "flag": None})
            continue
        flags[test] = 20 * (1 + at_least[test]) <= versions + 1
        summary.append(
            {
                "criterion": test,
                "statistic": frac(real[test]),
                "p_numerator": 1 + at_least[test],
                "p_denominator": versions + 1,
                "flag": flags[test],
            }
        )
    for cell in cells:
        summary.append(
            {
                "criterion": "V2-cell",
                "cell": cell.name,
                "statistic": t_real[cell.name],
                "p_numerator": 1 + v2_cell[cell.name],
                "p_denominator": versions + 1,
            }
        )
    u1_met: bool | None = None
    for split in ("halves", "odd-even"):
        judged = [f for f in forecast_out if f["split"] == split and f["judged"]]
        small = sum(100 * f["p_numerator"] <= studies + 1 for f in judged)
        line_met = (small < 3) if judged else None
        if split == "halves":
            u1_met = line_met
        summary.append(
            {
                "criterion": "U1" if split == "halves" else "U1-odd-even",
                "comparisons": len(judged),
                "p_at_most_1_in_100": small,
                "met": line_met,
            }
        )
    sentence = headline(
        [line["met"] for line in v1],
        blocks_met,
        bool(flags.get("V2") or flags.get("D2")),
        bool(flags.get("D1")),
        u1_met,
    )
    summary.append({"criterion": "headline", "sentence": sentence})
    write(options.out / "summary.jsonl", summary)


if __name__ == "__main__":
    main()
