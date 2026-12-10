"""Gate-2, the second count. Written from PREREGISTRATION-gate-2-part-2.md alone.

    recount.py --data DIR --out DIR [--test-scale]

Reads `state.json` and the round folders in DIR and writes the nine files the page lists
under "What is written down" into the output folder. The first program is `analyze.py`. This
one shares no code with it. The two outputs must be equal byte for byte.

Only the standard library and the released kernel (`src/arci/change_interval.py`) are used.
Every count is an integer or an exact fraction. The only floating point is where the page
asks for it: the rates given to the generator, and the cost and seconds of the meta files.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from dataclasses import dataclass
from fractions import Fraction
from functools import cache
from math import comb, floor, isqrt
from pathlib import Path
from typing import Any, NamedTuple

STUDY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parents[6] / "src"))

from arci.change_interval import crossed, limits, stake_unit  # noqa: E402

# --- what the page fixes ---------------------------------------------------------

CELLS = (
    ("an-agent", 96, "agent_suite_ids.txt"),
    ("an-tool", 500, "tool_suite_ids.txt"),
    ("oa-agent", 96, "agent_suite_ids.txt"),
    ("oa-tool", 500, "tool_suite_ids.txt"),
)
LABELS = tuple(f"round-{number:02d}" for number in range(1, 49))
MIN_ROUNDS = 30  # a cell with fewer complete rounds is not evaluated
MIN_PART = 10  # complete rounds each half (or each parity) needs
HALF = 24  # the first half is the labels numbered 1 to 24
MOST = 10**6  # the largest `cost_usd` or `seconds` a meta file may hold; the smallest is 0

# Class C: (name, old, new) by short names.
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
PLANTED = (2, 5, 10)
BUDGETS = (3, 5, 10)
JUDGED_K = 5  # every criterion is judged at k = 5
DRAWS = 200
BLOCK_J, PASS_J = 4, 10  # the two margins on the grid of half points
TAU, DELTA = Fraction(2, 100), Fraction(5, 100)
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
WORDS = ("BLOCK", "PASS", "INCONCLUSIVE")
WORD_OF = {"B": "BLOCK", "P": "PASS", "I": "INCONCLUSIVE"}

T_TOST = {96: Fraction("1.985251"), 500: Fraction("1.964729")}
T_BONF = {
    96: {3: Fraction("2.437110"), 5: Fraction("2.628576"), 10: Fraction("2.874073")},
    500: {3: Fraction("2.402079"), 5: Fraction("2.585718"), 10: Fraction("2.819573")},
}
T_RUN = {3: Fraction("2.776445"), 5: Fraction("2.306004"), 10: Fraction("2.100922")}

# By degrees of freedom M - 1: the 97.5th percentile of Student's t, the 10th of chi-square.
PERCENTILES = {
    29: ("2.045230", "19.767744"),
    30: ("2.042272", "20.599235"),
    31: ("2.039513", "21.433565"),
    32: ("2.036933", "22.270594"),
    33: ("2.034515", "23.110197"),
    34: ("2.032245", "23.952253"),
    35: ("2.030108", "24.796655"),
    36: ("2.028094", "25.643300"),
    37: ("2.026192", "26.492094"),
    38: ("2.024394", "27.342950"),
    39: ("2.022691", "28.195785"),
    40: ("2.021075", "29.050523"),
    41: ("2.019541", "29.907091"),
    42: ("2.018082", "30.765423"),
    43: ("2.016692", "31.625454"),
    44: ("2.015368", "32.487126"),
    45: ("2.014103", "33.350381"),
    46: ("2.012896", "34.215167"),
    47: ("2.011741", "35.081432"),
}

SIZES = (96, 500)  # the two suite sizes, in the order they are judged
U1_BAR = 3  # U1 is met when fewer comparisons than this have p <= 0.01

HEADLINE_START = "On fresh reruns of hosted models, wrong statements about an unchanged agent "
HEADLINE_WITHIN = HEADLINE_START + "stayed within the 2.5% bound at 96 and at 500 tasks."
HEADLINE_EXCEEDED = HEADLINE_START + "exceeded the 2.5% bound at {sizes}."
HEADLINE_SIZES = {(96,): "96 tasks", (500,): "500 tasks", (96, 500): "96 and at 500 tasks"}
ADDED_BLOCKS = "Separate blocks of rounds held more wrong statements than the bound allows."
ADDED_ROUNDS = (
    "Two identical runs differed from round to round by more than independent tasks would give."
)
ADDED_TOTALS = "Run totals varied more than independent tasks would give."
ADDED_FORECAST = "Forecasts of the verdict shares did not hold on the later rounds."

PASSED, FAILED, VOID = 1, 0, -1  # one task's outcome in one run


@dataclass(frozen=True)
class Scale:
    """How many shuffled versions, reference studies and forecast campaigns are run."""

    versions: int
    studies: int
    forecast: int


FULL_SCALE = Scale(199, 199, 1000)
TEST_SCALE = Scale(9, 9, 100)


# --- small tools -----------------------------------------------------------------


def digest(text: str) -> str:
    """H of the page: the SHA-256 of the UTF-8 bytes, as lowercase hex."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def fraction_text(value: Fraction | int) -> str:
    value = Fraction(value)
    return f"{value.numerator}/{value.denominator}"


def root100(value: Fraction) -> int:
    """floor(100 * sqrt(value)), and 0 for a value that is not positive."""
    return isqrt(floor(value * 10**4)) if value > 0 else 0


def sample_variance(values: list[int] | tuple[int, ...]) -> Fraction:
    """The variance with divisor len - 1, exactly."""
    count, total = len(values), sum(values)
    return Fraction(count * sum(x * x for x in values) - total * total, count * (count - 1))


def write_lines(path: Path, lines: list[dict[str, Any]]) -> None:
    text = "".join(json.dumps(x, sort_keys=True, separators=(",", ":")) + "\n" for x in lines)
    path.write_bytes(text.encode("utf-8"))


# --- records ---------------------------------------------------------------------


@dataclass
class Run:
    """One configuration in one complete round."""

    outcomes: list[int]  # one of PASSED, FAILED, VOID per task, in suite order
    at_limit: int
    cost_microusd: int
    tenths_of_seconds: int


@dataclass
class Cell:
    name: str
    n: int
    tasks: list[str]
    configs: list[dict[str, Any]]  # the cell's entries of configs.json, in file order
    complete: list[str]  # labels of the complete rounds
    left_out: list[dict[str, str]]
    runs: dict[str, list[Run]]  # short name -> one run per complete round

    @property
    def rounds(self) -> int:
        return len(self.complete)

    @property
    def evaluated(self) -> bool:
        return self.rounds >= MIN_ROUNDS

    @property
    def numbers(self) -> list[int]:
        return [int(label[-2:]) for label in self.complete]

    def positions(self, part: str) -> list[int]:
        """Positions (from 0) of the complete rounds of a half or of a parity."""
        keep = {
            "all": lambda number: True,
            "first": lambda number: number <= HALF,
            "second": lambda number: number > HALF,
            "odd": lambda number: number % 2 == 1,
            "even": lambda number: number % 2 == 0,
        }[part]
        return [at for at, number in enumerate(self.numbers) if keep(number)]

    def short(self, config: dict[str, Any]) -> str:
        return config["id"][len(self.name) + 1 :]


def file_text(path: Path) -> str:
    """A file's text, as the page reads every file: UTF-8, and a byte that is not UTF-8
    becomes U+FFFD. Lines are those of `str.splitlines`.
    """
    return path.read_bytes().decode("utf-8", errors="replace")


def number_in_range(value: Any) -> bool:
    """A JSON number from 0 to 1,000,000, both ends included, as `json.loads` gives it.

    `true` and `false` are not numbers. The comparison is exact for an int of any size and
    false for an infinity or a NaN, so nothing overflows here or in the later `round`.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return 0 <= value <= MOST


def read_meta(path: Path) -> dict[str, Any] | None:
    """The meta file, or None when it cannot be read: check 2 of the page."""
    try:
        meta = json.loads(file_text(path))
    except (OSError, ValueError, RecursionError):
        return None
    if not isinstance(meta, dict):
        return None
    if not (number_in_range(meta.get("cost_usd")) and number_in_range(meta.get("seconds"))):
        return None
    return meta


def read_lines(path: Path) -> list[dict[str, Any]] | None:
    """The lines of a row file, or None when one cannot be read: check 2 of the page."""
    try:
        lines = file_text(path).splitlines()
    except OSError:
        return None
    rows = []
    for line in lines:
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except (ValueError, RecursionError):
            return None
        if not isinstance(row, dict) or not isinstance(row.get("task_id"), str):
            return None
        rows.append(row)
    return rows


def read_rows(rows: list[dict[str, Any]], place: dict[str, int]) -> tuple[list[int], bool, int]:
    """A row file: the outcome of every task, whether a task id is unknown, lines at a limit."""
    said: dict[str, list[Any]] = {}
    unknown = False
    at_limit = 0
    for row in rows:
        if row.get("limit") is not None:
            at_limit += 1
        task = row["task_id"]
        if task not in place:
            unknown = True
            continue
        said.setdefault(task, []).append(row.get("outcome"))
    outcomes = [VOID] * len(place)
    for task, lines in said.items():
        if len(lines) == 1 and lines[0] == "pass":
            outcomes[place[task]] = PASSED
        elif len(lines) == 1 and lines[0] == "fail":
            outcomes[place[task]] = FAILED
    return outcomes, unknown, at_limit


def check_round(
    folder: Path, configs: list[dict[str, Any]], place: dict[str, int]
) -> tuple[str | None, list[Run]]:
    """The runs of one cell in one round that is done, or the first reason it is left out."""
    runs: list[Run] = []
    for config in configs:
        name = config["id"]
        row_file, meta_file = folder / f"{name}.jsonl", folder / f"{name}.meta.json"
        if not (row_file.is_file() and meta_file.is_file()):
            return f"{name}: file missing", []
        meta, rows = read_meta(meta_file), read_lines(row_file)
        if meta is None or rows is None:
            return f"{name}: unreadable", []
        if meta.get("inspect_status") != "success":
            return f"{name}: status", []
        if meta.get("returned_models") != [config["model"].split("/", 1)[1]]:
            return f"{name}: model name", []
        outcomes, unknown, at_limit = read_rows(rows, place)
        if unknown:
            return f"{name}: unknown task", []
        if 50 * outcomes.count(VOID) > len(place):
            return f"{name}: void tasks", []
        cost, tenths = round(meta["cost_usd"] * 10**6), round(meta["seconds"] * 10)
        runs.append(Run(outcomes, at_limit, cost, tenths))
    return None, runs


def load_cell(data: Path, done: list[Any], name: str, n: int, ids: str, config: Any) -> Cell:
    tasks = file_text(STUDY / ids).splitlines()
    if len(tasks) != n or len(set(tasks)) != n:
        raise SystemExit(f"{ids} does not list {n} different tasks")
    place = {task: at for at, task in enumerate(tasks)}
    configs = [c for c in config["configs"] if c["id"].startswith(name + "-")]
    cell = Cell(name, n, tasks, configs, [], [], {})
    for c in configs:
        cell.runs[cell.short(c)] = []
    for label in LABELS:
        if label in done:
            reason, runs = check_round(data / label, configs, place)
        else:
            reason, runs = "not done", []
        if reason is not None:
            cell.left_out.append({"round": label, "reason": reason})
            continue
        cell.complete.append(label)
        for c, run in zip(configs, runs, strict=True):
            cell.runs[cell.short(c)].append(run)
    return cell


# --- comparisons -----------------------------------------------------------------


class PairRound(NamedTuple):
    """One comparison in one complete round."""

    minus: int
    zero: int
    plus: int
    void: int
    old_passes: int
    new_passes: int
    moves: tuple[tuple[int, int], ...]  # (task, +1 for a plus or -1 for a minus)
    kinds: tuple[int, ...]  # per task: 0 minus, 1 zero, 2 plus, 3 void

    @property
    def counts(self) -> tuple[int, int, int, int]:
        return self.minus, self.zero, self.plus, self.void


@dataclass
class Comparison:
    name: str
    letter: str  # the class: A, B or C
    loss: int | None  # the true loss in points, None for class C
    rounds: list[PairRound]  # one per complete round


def pair_round(old: list[int], new: list[int]) -> PairRound:
    kinds = []
    for before, after in zip(old, new, strict=True):
        if before == VOID or after == VOID:
            kinds.append(3)
        elif before == PASSED and after == FAILED:
            kinds.append(0)
        elif before == FAILED and after == PASSED:
            kinds.append(2)
        else:
            kinds.append(1)
    moves = tuple((task, kind - 1) for task, kind in enumerate(kinds) if kind in (0, 2))
    return PairRound(
        kinds.count(0),
        kinds.count(1),
        kinds.count(2),
        kinds.count(3),
        old.count(PASSED),
        new.count(PASSED),
        moves,
        tuple(kinds),
    )


def planted_runs(cell: Cell, loss: int) -> list[list[int]] | None:
    """`base-2` with passes turned into fails, round by round. None when it is skipped."""
    base = [run.outcomes for run in cell.runs["base-2"]]
    passes = sum(outcomes.count(PASSED) for outcomes in base)
    wanted = loss * cell.rounds * cell.n
    if 100 * passes < 2 * wanted:
        return None
    result = []
    for label, outcomes in zip(cell.complete, base, strict=True):
        changed = list(outcomes)
        for at, task in enumerate(cell.tasks):
            if changed[at] == PASSED:
                u = int(digest(f"gate-2|flip|{cell.name}|{task}|{label}")[:16], 16)
                if u * 100 * passes < wanted * 2**64:
                    changed[at] = FAILED
        result.append(changed)
    return result


def comparisons(cell: Cell) -> list[Comparison]:
    """The cell's comparisons, in the order they are written."""
    runs = {short: [run.outcomes for run in series] for short, series in cell.runs.items()}

    def pairs(old: list[list[int]], new: list[list[int]]) -> list[PairRound]:
        return [pair_round(a, b) for a, b in zip(old, new, strict=True)]

    result = [Comparison("same", "A", 0, pairs(runs["base-1"], runs["base-2"]))]
    for loss in PLANTED:
        new = planted_runs(cell, loss)
        if new is not None:
            result.append(Comparison(f"planted-{loss}", "B", loss, pairs(runs["base-1"], new)))
    for name, old, new_name in CLASS_C[cell.name]:
        result.append(Comparison(name, "C", None, pairs(runs[old], runs[new_name])))
    return result


# --- campaigns -------------------------------------------------------------------


def drawn(cell: Cell, kind: str, k: int, among: list[int]) -> list[list[int]]:
    """200 draws: each the k rounds of `among` with the smallest hash, in round order."""
    campaigns = []
    for i in range(DRAWS):
        start = f"gate-2|{kind}|{cell.name}|k={k}|i={i}|"
        by_hash = sorted(among, key=lambda at, start=start: digest(start + cell.complete[at]))
        campaigns.append(sorted(by_hash[:k]))
    return campaigns


def campaign_plan(cell: Cell) -> list[tuple[int, str, list[list[int]]]]:
    """(k, kind, campaigns) in the order they are written. A campaign is a list of positions."""
    first, second = cell.positions("first"), cell.positions("second")
    odd, even = cell.positions("odd"), cell.positions("even")
    plan = []
    for k in BUDGETS:
        blocks = [list(range(b * k, (b + 1) * k)) for b in range(cell.rounds // k)]
        plan.append((k, "block", blocks))
        plan.append((k, "draw", drawn(cell, "draw", k, cell.positions("all"))))
        if k == JUDGED_K and min(len(first), len(second)) >= MIN_PART:
            plan.append((k, "late", drawn(cell, "late", k, second)))
        if k == JUDGED_K and min(len(odd), len(even)) >= MIN_PART:
            plan.append((k, "even", drawn(cell, "even", k, even)))
    return plan


# --- the rule under test ---------------------------------------------------------

stake = cache(stake_unit)
look = cache(limits)  # the kernel as it is; equal counts are asked once


def rule(a: int, rounds: list[tuple[int, int, int, int]]) -> tuple[int, int, str, int]:
    """(lo, hi, verdict, used) of one campaign, from the counts of its rounds in order."""
    minus = zero = plus = void = 0
    lows, highs = [], []
    verdict, used = "INCONCLUSIVE", len(rounds)
    for r, counts in enumerate(rounds, 1):
        minus += counts[0]
        zero += counts[1]
        plus += counts[2]
        void += counts[3]
        lo_r, hi_r = look(a, minus, zero, plus, void)
        lows.append(lo_r)
        highs.append(hi_r)
        if verdict == "INCONCLUSIVE" and (lo_r >= BLOCK_J or hi_r <= PASS_J):
            verdict, used = ("BLOCK" if lo_r >= BLOCK_J else "PASS"), r
    return max(lows), min(highs), verdict, used


@cache
def first_look(a: int, minus: int, zero: int, plus: int) -> int:
    """One look without void pairs, by the two crossings: 0 BLOCK, 1 PASS, 2 no decision."""
    if crossed("block", BLOCK_J, a, minus, zero, plus):
        return 0
    if crossed("pass", PASS_J, a, minus, zero, plus):
        return 1
    return 2


def simulated_verdict(a: int, n: int, rounds: list[tuple[int, int]]) -> int:
    """The verdict (an index into WORDS) on simulated rounds, each a (minus, plus) of n pairs."""
    minus = plus = 0
    for r, (lost, gained) in enumerate(rounds, 1):
        minus += lost
        plus += gained
        decided = first_look(a, minus, n * r - minus - plus, plus)
        if decided != 2:
            return decided
    return 2


# --- the other gates -------------------------------------------------------------


@cache
def sign_blocks(minus: int, plus: int) -> bool:
    if minus <= plus:
        return False
    m = minus + plus
    return 40 * sum(comb(m, x) for x in range(minus, m + 1)) < 2**m


def margin_gate(loss: Fraction, w: Fraction) -> str:
    """The gate with two margins, for a loss and a squared half-width."""
    if loss > TAU and (loss - TAU) ** 2 > w:
        return "B"
    if loss < DELTA and (DELTA - loss) ** 2 > w:
        return "P"
    return "I"


def tost(n: int, r: int, minus: int, plus: int, squares: int, t: Fraction) -> str:
    """The paired test after r rounds.

    A task's d is its balance (plus pairs less minus pairs) over r. `squares` is the sum of
    the squared balances, and plus - minus is the sum of the balances.
    """
    loss = Fraction(minus - plus, n * r)
    s2 = Fraction(n * squares - (plus - minus) ** 2, n * (n - 1) * r * r)
    return margin_gate(loss, t * t * s2 / n)


def other_gates(n: int, k: int, rounds: list[PairRound]) -> str:
    """The eight other gates on one campaign, one letter each."""
    old = new = old_squares = new_squares = 0
    minus = plus = squares = 0
    balance: dict[int, int] = {}
    sign = peek = False
    bonf = "I"
    for r, here in enumerate(rounds, 1):
        old += here.old_passes
        new += here.new_passes
        old_squares += here.old_passes**2
        new_squares += here.new_passes**2
        minus += here.minus
        plus += here.plus
        for task, step in here.moves:
            before = balance.get(task, 0)
            squares += 2 * before * step + 1
            balance[task] = before + step
        sign = sign_blocks(minus, plus)
        peek = peek or sign
        if bonf == "I":
            bonf = tost(n, r, minus, plus, squares, T_BONF[n][k])
    pairs = n * k
    spread = old_squares - Fraction(old * old, k) + new_squares - Fraction(new * new, k)
    v = spread / ((2 * k - 2) * n * n)
    letters = (
        "B" if new < old else "P",
        "B" if 50 * (old - new) >= pairs else "P",
        "B" if 20 * (old - new) >= pairs else "P",
        "B" if sign else "P",
        "B" if peek else "P",
        tost(n, k, minus, plus, squares, T_TOST[n]),
        bonf,
        margin_gate(Fraction(old - new, pairs), T_RUN[k] ** 2 * v * 2 / k),
    )
    return "".join(letters)


# --- the reference loss of class C -----------------------------------------------


def reference_line(cell: Cell, comparison: Comparison) -> dict[str, Any]:
    n, rounds = cell.n, cell.rounds
    losses = [here.minus - here.plus for here in comparison.rounds]
    mean = Fraction(sum(losses), rounds)
    t = Fraction(PERCENTILES[rounds - 1][0])
    w = t * t * sample_variance(losses) / rounds
    points = 100 * mean / n
    low, high = Fraction(2 * n, 100) - mean, mean - Fraction(5 * n, 100)
    hundredths = floor(abs(points) * 100)
    return {
        "cell": cell.name,
        "comparison": comparison.name,
        "minus": sum(here.minus for here in comparison.rounds),
        "plus": sum(here.plus for here in comparison.rounds),
        "void": sum(here.void for here in comparison.rounds),
        "loss_points": fraction_text(points),
        "loss_hundredths": -hundredths if points < 0 else hundredths,
        "half_width_hundredths": root100(w * 10**4 / (n * n)),
        "below_2": low > 0 and w < low * low,
        "above_5": high > 0 and w < high * high,
    }


# --- campaigns and counts of one cell --------------------------------------------


def count_cell(
    cell: Cell,
    listed: list[Comparison],
    plan: list[tuple[int, str, list[list[int]]]],
    references: dict[str, dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The lines of campaigns.jsonl and of counts.jsonl for one evaluated cell."""
    campaign_lines, count_lines = [], []
    numbers = cell.numbers
    for comparison in listed:
        for k, kind, campaigns in plan:
            a = stake(cell.n, k)
            gates = {gate: dict.fromkeys(WORDS, 0) for gate in GATES}
            against = dict.fromkeys(GATES, 0)
            width = rounds_used = t = more = less = 0
            for index, where in enumerate(campaigns):
                rounds = [comparison.rounds[at] for at in where]
                lo, hi, verdict, used = rule(a, [here.counts for here in rounds])
                others = other_gates(cell.n, k, rounds)
                campaign_lines.append(
                    {
                        "cell": cell.name,
                        "comparison": comparison.name,
                        "k": k,
                        "kind": kind,
                        "index": index,
                        "rounds": [numbers[at] for at in where],
                        "lo": lo,
                        "hi": hi,
                        "verdict": verdict,
                        "used": used,
                        "others": others,
                    }
                )
                decided = [verdict] + [WORD_OF[letter] for letter in others]
                for gate, word in zip(GATES, decided, strict=True):
                    gates[gate][word] += 1
                    if comparison.letter == "C":
                        reference = references[comparison.name]
                        if (word == "BLOCK" and reference["below_2"]) or (
                            word == "PASS" and reference["above_5"]
                        ):
                            against[gate] += 1
                width += hi - lo
                rounds_used += used
                t += max(lo, -hi)
                if comparison.loss is not None:
                    more += lo >= 2 * comparison.loss
                    less += hi <= 2 * comparison.loss
            line: dict[str, Any] = {
                "cell": cell.name,
                "comparison": comparison.name,
                "class": comparison.letter,
                "k": k,
                "kind": kind,
                "campaigns": len(campaigns),
                "gates": gates,
                "width": width,
                "rounds_used": rounds_used,
                "t": t,
            }
            if comparison.letter == "C":
                line["against_reference"] = against
            else:
                line["claims_more"] = more
                line["claims_less"] = less
            count_lines.append(line)
    return campaign_lines, count_lines


# --- whole runs and shuffled versions ----------------------------------------------


@dataclass
class Series:
    """One series of D1 or D2: a number per task and complete round, summed by round."""

    test: str
    name: str
    values: list[tuple[int, ...]]  # per task, one value per complete round
    expected: Fraction  # E: the sum over tasks of the task's variance

    def totals(self) -> list[int]:
        return [sum(column) for column in zip(*self.values, strict=True)]


def cell_series(cell: Cell, same: Comparison) -> list[Series]:
    """D1 for each configuration in order, then D2 for the `same` comparison."""
    result = []
    for config in cell.configs:
        short = cell.short(config)
        by_round = [[int(x == PASSED) for x in run.outcomes] for run in cell.runs[short]]
        result.append(("D1", short, by_round))
    result.append(
        (
            "D2",
            "same",
            [[kind - 1 if kind < 3 else 0 for kind in here.kinds] for here in same.rounds],
        )
    )
    series = []
    for test, name, by_round in result:
        values = list(zip(*by_round, strict=True))
        expected = sum((sample_variance(row) for row in values), Fraction(0))
        series.append(Series(test, name, values, expected))
    return series


def drift_line(cell: Cell, series: Series) -> dict[str, Any]:
    n, rounds = cell.n, cell.rounds
    s2 = sample_variance(series.totals())
    q = Fraction(PERCENTILES[rounds - 1][1])
    upper = s2 * (rounds - 1) / q - series.expected
    return {
        "test": series.test,
        "cell": cell.name,
        "series": series.name,
        "s2": fraction_text(s2),
        "expected": fraction_text(series.expected),
        "shift_hundredths": root100((s2 - series.expected) * 10**4 / (n * n)),
        "upper_hundredths": root100(upper * 10**4 / (n * n)),
        "one_point_not_excluded": upper * 10**4 > n * n,
    }


def ratio_sum(series: list[Series], totals: list[list[int]], test: str) -> Fraction:
    """The statistic of D1 or D2: the sum of s2 / E over the series with E > 0."""
    result = Fraction(0)
    for one, by_round in zip(series, totals, strict=True):
        if one.test == test and one.expected > 0:
            result += sample_variance(by_round) / one.expected
    return result


def interval_sum(a: int, draws: list[list[int]], counts: list[tuple[int, int, int, int]]) -> int:
    """The V2 sum of a cell: max(lo, -hi) over its draws, on the given counts by round."""
    total = 0
    for where in draws:
        lo, hi, _, _ = rule(a, [counts[at] for at in where])
        total += max(lo, -hi)
    return total


class ShuffledCell:
    """What a shuffled version of one evaluated cell needs.

    A task whose records are the same in every round is not changed by any shuffle. Its
    numbers are added once, here, and its hashes are never computed.
    """

    def __init__(
        self, cell: Cell, series: list[Series], same: Comparison, draws: list[list[int]]
    ) -> None:
        self.cell = cell
        self.series = series
        self.a = stake(cell.n, JUDGED_K)
        self.draws = draws  # the cell's class A draws at k = 5, as positions
        self.labels = [label.encode("utf-8") for label in cell.complete]
        self.kinds = [tuple(here.kinds[task] for here in same.rounds) for task in range(cell.n)]
        rounds = cell.rounds
        self.still_totals = [[0] * rounds for _ in series]
        self.still_counts = [[0, 0, 0, 0] for _ in range(rounds)]
        self.moving = []
        for task in range(cell.n):
            rows = [one.values[task] for one in series] + [self.kinds[task]]
            if any(len(set(row)) > 1 for row in rows):
                self.moving.append(task)
                continue
            for totals, one in zip(self.still_totals, series, strict=True):
                for at in range(rounds):
                    totals[at] += one.values[task][at]
            for at in range(rounds):
                self.still_counts[at][self.kinds[task][at]] += 1

    def version(self, v: int) -> tuple[list[list[int]], list[tuple[int, int, int, int]]]:
        """Run totals of every series and pair counts of `same`, by shuffled round."""
        cell, rounds = self.cell, range(self.cell.rounds)
        totals = [list(row) for row in self.still_totals]
        counts = [list(row) for row in self.still_counts]
        for task in self.moving:
            start = hashlib.sha256(f"gate-2|shuffle|{v}|{cell.name}|{cell.tasks[task]}|".encode())
            keys = []
            for label in self.labels:
                whole = start.copy()
                whole.update(label)
                keys.append(whole.digest())  # bytes order as their hex digits do
            source = sorted(rounds, key=keys.__getitem__)
            for row, one in zip(totals, self.series, strict=True):
                values = one.values[task]
                for at, origin in enumerate(source):
                    row[at] += values[origin]
            kinds = self.kinds[task]
            for at, origin in enumerate(source):
                counts[at][kinds[origin]] += 1
        return totals, [(row[0], row[1], row[2], row[3]) for row in counts]


# --- the forecast (U1) -----------------------------------------------------------


def stream(name: str) -> random.Random:
    return random.Random(int(digest(name)[:16], 16))


def simulate(
    source: random.Random, n: int, loss_rate: Fraction, gain_rate: Fraction, rounds: int
) -> list[tuple[int, int]]:
    """Simulated rounds as (minus, plus), taken from the stream as the page's generator says."""
    lose = loss_rate.numerator / loss_rate.denominator
    gain = gain_rate.numerator / gain_rate.denominator
    result = []
    for _ in range(rounds):
        minus = source.binomialvariate(n, lose) if loss_rate != 0 else 0
        if gain_rate != 0 and minus != n:
            plus = source.binomialvariate(n - minus, min(1.0, gain / (1 - lose)))
        else:
            plus = 0
        result.append((minus, plus))
    return result


def forecast_error(
    name: str,
    n: int,
    fitted: list[tuple[int, int]],
    campaigns: int,
    observed: list[int],
) -> tuple[Fraction, Fraction, list[int], Fraction]:
    """Rates from the fitted rounds, a forecast from the stream `name`, and its error.

    `fitted` holds (minus, plus) of the rounds the rates come from. `observed` holds the three
    verdict counts the forecast is compared with. Returns (loss rate, gain rate, F, e).
    """
    pairs = n * len(fitted)
    loss_rate = Fraction(sum(minus for minus, _ in fitted), pairs)
    gain_rate = Fraction(sum(plus for _, plus in fitted), pairs)
    a = stake(n, JUDGED_K)
    rounds = simulate(stream(name), n, loss_rate, gain_rate, JUDGED_K * campaigns)
    forecast = [0, 0, 0]
    for start in range(0, len(rounds), JUDGED_K):
        forecast[simulated_verdict(a, n, rounds[start : start + JUDGED_K])] += 1
    seen = sum(observed)
    error = max(
        abs(Fraction(f, campaigns) - Fraction(o, seen))
        for f, o in zip(forecast, observed, strict=True)
    )
    return loss_rate, gain_rate, forecast, error


def forecast_line(
    cell: Cell,
    comparison: Comparison,
    split: str,
    plan: list[tuple[int, str, list[list[int]]]],
    observed_words: dict[str, int] | None,
    scale: Scale,
) -> dict[str, Any]:
    """One line of forecast.jsonl: U1 for one comparison and one split."""
    fit_part, kind = {"halves": ("first", "late"), "odd-even": ("odd", "even")}[split]
    line: dict[str, Any] = {
        "cell": cell.name,
        "comparison": comparison.name,
        "class": comparison.letter,
        "split": split,
        "judged": observed_words is not None,
    }
    if observed_words is None:
        return line
    n, a = cell.n, stake(cell.n, JUDGED_K)
    fit = cell.positions(fit_part)
    (campaigns,) = [c for k, name, c in plan if k == JUDGED_K and name == kind]
    observed = [observed_words[word] for word in WORDS]
    base = f"gate-2|U1|{split}|{cell.name}|{comparison.name}"
    real = [(here.minus, here.plus) for here in comparison.rounds]
    loss_rate, gain_rate, forecast, error = forecast_error(
        base + "|F", n, [real[at] for at in fit], scale.forecast, observed
    )
    at_least = 0
    for q in range(scale.studies):
        study = simulate(stream(f"{base}|R|{q}"), n, loss_rate, gain_rate, cell.rounds)
        read = [0, 0, 0]
        for where in campaigns:
            read[simulated_verdict(a, n, [study[at] for at in where])] += 1
        fitted = [study[at] for at in fit]
        *_, error_q = forecast_error(f"{base}|R|{q}|F", n, fitted, scale.forecast, read)
        at_least += error_q >= error
    line["loss_rate"] = fraction_text(loss_rate)
    line["gain_rate"] = fraction_text(gain_rate)
    line["forecast"] = dict(zip(WORDS, forecast, strict=True))
    line["observed"] = dict(zip(WORDS, observed, strict=True))
    line["error"] = fraction_text(error)
    line["p_numerator"] = 1 + at_least
    return line


# --- the summary -----------------------------------------------------------------


def block_bar(blocks: int) -> int:
    """The smallest c with P(Binomial(blocks, 1/40) >= c) <= 1/50, exactly."""
    p = Fraction(1, 40)
    tail = Fraction(1)  # P(X >= c)
    c = 0
    while tail > Fraction(1, 50):
        tail -= comb(blocks, c) * p**c * (1 - p) ** (blocks - c)
        c += 1
    return c


def pooled(count_lines: list[dict[str, Any]], cells: set[str], name: str, kind: str) -> list[int]:
    """[claims_more, claims_less, campaigns, lines] of one comparison at k = 5, pooled."""
    total = [0, 0, 0, 0]
    for line in count_lines:
        if (
            line["cell"] in cells
            and line["comparison"] == name
            and line["k"] == JUDGED_K
            and line["kind"] == kind
        ):
            total[0] += line["claims_more"]
            total[1] += line["claims_less"]
            total[2] += line["campaigns"]
            total[3] += 1
    return total


def bound_line(
    criterion: str, n: int, name: str, count_lines: list[dict[str, Any]], cells: list[Cell]
) -> dict[str, Any]:
    """A line of V1 or V3: wrong statements over draws against the 2.5% bound, pooled by size."""
    names = {cell.name for cell in cells if cell.evaluated and cell.n == n}
    more, less, draws, lines = pooled(count_lines, names, name, "draw")
    line: dict[str, Any] = {"criterion": criterion, "n": n, "comparison": name}
    if lines == 0:
        line["met"] = None
        return line
    line["claims_more"] = more
    line["claims_less"] = less
    line["draws"] = draws
    line["met"] = 40 * more <= draws and 40 * less <= draws
    return line


def p_denominator(simulated: int) -> int:
    """The denominator of a p: 1 + the number of versions or studies run, as the page says.

    That is 200 at full scale and 10 with `--test-scale`.
    """
    return 1 + simulated


def rank_line(
    criterion: str, real: Fraction | int, versions: list[Fraction] | list[int], level: int
) -> dict[str, Any]:
    """A line of V2, D1 or D2 when it is judged: the statistic against the shuffled versions.

    The flag is p <= 1/level: 1/40 for V2 at one size, 1/20 for D1 and D2.
    """
    numerator = 1 + sum(version >= real for version in versions)
    denominator = p_denominator(len(versions))
    return {
        "criterion": criterion,
        "statistic": real if isinstance(real, int) else fraction_text(real),
        "p_numerator": numerator,
        "p_denominator": denominator,
        "flag": level * numerator <= denominator,
    }


def forecast_summary(criterion: str, lines: list[dict[str, Any]], split: str, scale: Scale) -> dict:
    judged = [line for line in lines if line["split"] == split and line["judged"]]
    denominator = p_denominator(scale.studies)
    small = sum(100 * line["p_numerator"] <= denominator for line in judged)
    return {
        "criterion": criterion,
        "comparisons": len(judged),
        "p_at_most_1_in_100": small,
        "met": small < U1_BAR if judged else None,
    }


def headline(
    v1: list[dict[str, Any]],
    blocks: dict[str, Any],
    v2: list[dict[str, Any]],
    d1: dict[str, Any],
    d2: dict[str, Any],
    u1: dict[str, Any],
) -> str:
    """The headline sentence, from the summary lines of V1, V1-blocks, V2, D1, D2 and U1.

    A line that is not judged (null) is neither "not met" nor "flagged": it adds nothing.
    """
    if any(line["met"] is None for line in v1):
        return "not judged"
    exceeded = tuple(line["n"] for line in v1 if not line["met"])
    if exceeded:
        sentences = [HEADLINE_EXCEEDED.format(sizes=HEADLINE_SIZES[exceeded])]
    else:
        sentences = [HEADLINE_WITHIN]
    if blocks["met"] is False:
        sentences.append(ADDED_BLOCKS)
    if any(line["flag"] is True for line in v2) or d2["flag"] is True:
        sentences.append(ADDED_ROUNDS)
    if d1["flag"] is True:
        sentences.append(ADDED_TOTALS)
    if u1["met"] is False:
        sentences.append(ADDED_FORECAST)
    return " ".join(sentences)


# --- the whole count -------------------------------------------------------------


def recount(data: Path, out: Path, scale: Scale) -> None:
    config = json.loads(file_text(STUDY / "configs.json"))
    try:
        state = json.loads(file_text(data / "state.json"))
    except (OSError, ValueError, RecursionError) as problem:
        raise SystemExit(f"state.json cannot be read: {problem}") from None
    done = state.get("done") if isinstance(state, dict) else None
    if not isinstance(done, list):
        raise SystemExit("state.json is not a JSON object with a list `done`")
    cells = [load_cell(data, done, name, n, ids, config) for name, n, ids in CELLS]
    evaluated = [cell for cell in cells if cell.evaluated]
    out.mkdir(parents=True, exist_ok=True)

    write_lines(
        out / "rounds.jsonl",
        [
            {
                "cell": cell.name,
                "n": cell.n,
                "M": cell.rounds,
                "evaluated": cell.evaluated,
                "complete": cell.complete,
                "left_out": cell.left_out,
                "first_half": len(cell.positions("first")),
                "second_half": len(cell.positions("second")),
            }
            for cell in cells
        ],
    )
    write_lines(
        out / "runs.jsonl",
        [
            {
                "cell": cell.name,
                "config": c["id"],
                "passes": [run.outcomes.count(PASSED) for run in cell.runs[cell.short(c)]],
                "void": [run.outcomes.count(VOID) for run in cell.runs[cell.short(c)]],
                "at_limit": sum(run.at_limit for run in cell.runs[cell.short(c)]),
                "cost_microusd": sum(run.cost_microusd for run in cell.runs[cell.short(c)]),
                "tenths_of_seconds": sum(run.tenths_of_seconds for run in cell.runs[cell.short(c)]),
            }
            for cell in cells
            for c in cell.configs
        ],
    )

    # Campaigns, counts, the reference losses and the series of D1 and D2, on the real rounds.
    campaign_lines, count_lines, reference_lines, drift_lines = [], [], [], []
    listed: dict[str, list[Comparison]] = {}
    plans: dict[str, list[tuple[int, str, list[list[int]]]]] = {}
    shuffled: list[ShuffledCell] = []
    for cell in evaluated:
        listed[cell.name] = comparisons(cell)
        plans[cell.name] = campaign_plan(cell)
        references = {
            comparison.name: reference_line(cell, comparison)
            for comparison in listed[cell.name]
            if comparison.letter == "C"
        }
        reference_lines.extend(references.values())
        some_campaigns, some_counts = count_cell(
            cell, listed[cell.name], plans[cell.name], references
        )
        campaign_lines.extend(some_campaigns)
        count_lines.extend(some_counts)
        same = listed[cell.name][0]
        series = cell_series(cell, same)
        drift_lines.extend(drift_line(cell, one) for one in series)
        (draws,) = [c for k, kind, c in plans[cell.name] if k == JUDGED_K and kind == "draw"]
        shuffled.append(ShuffledCell(cell, series, same, draws))
    write_lines(out / "campaigns.jsonl", campaign_lines)
    write_lines(out / "counts.jsonl", count_lines)
    write_lines(out / "reference.jsonl", reference_lines)
    write_lines(out / "drift.jsonl", drift_lines)
    del campaign_lines
    counted = {
        (line["cell"], line["comparison"], line["k"], line["kind"]): line for line in count_lines
    }

    # The real statistics of V2, D1 and D2, then the same on every shuffled version.
    real_t = {
        one.cell.name: counted[one.cell.name, "same", JUDGED_K, "draw"]["t"] for one in shuffled
    }
    real_d1 = sum(
        (ratio_sum(one.series, [s.totals() for s in one.series], "D1") for one in shuffled),
        Fraction(0),
    )
    real_d2 = sum(
        (ratio_sum(one.series, [s.totals() for s in one.series], "D2") for one in shuffled),
        Fraction(0),
    )
    shuffle_lines = []
    version_t: list[dict[str, int]] = []
    version_d1: list[Fraction] = []
    version_d2: list[Fraction] = []
    for v in range(scale.versions):
        d1, d2, t = Fraction(0), Fraction(0), {}
        for one in shuffled:
            totals, counts = one.version(v)
            d1 += ratio_sum(one.series, totals, "D1")
            d2 += ratio_sum(one.series, totals, "D2")
            t[one.cell.name] = interval_sum(one.a, one.draws, counts)
        version_t.append(t)
        version_d1.append(d1)
        version_d2.append(d2)
        shuffle_lines.append(
            {"version": v, "d1": fraction_text(d1), "d2": fraction_text(d2), "t": t}
        )
    write_lines(out / "shuffles.jsonl", shuffle_lines)

    # The forecasts.
    forecast_lines = []
    for cell in evaluated:
        for comparison in listed[cell.name]:
            for split, kind in (("halves", "late"), ("odd-even", "even")):
                line = counted.get((cell.name, comparison.name, JUDGED_K, kind))
                observed = line["gates"]["arci_interval"] if line else None
                forecast_lines.append(
                    forecast_line(cell, comparison, split, plans[cell.name], observed, scale)
                )
    write_lines(out / "forecast.jsonl", forecast_lines)

    # The summary.
    summary: list[dict[str, Any]] = [
        {
            "criterion": "scale",
            "versions": scale.versions,
            "reference_studies": scale.studies,
            "forecast_campaigns": scale.forecast,
            "evaluated": [cell.name for cell in evaluated],
        }
    ]
    v1_lines = [bound_line("V1", n, "same", count_lines, cells) for n in SIZES]
    summary.extend(v1_lines)
    more, less, blocks, _ = pooled(count_lines, {cell.name for cell in evaluated}, "same", "block")
    blocks_line: dict[str, Any]
    if blocks:
        bar = block_bar(blocks)
        blocks_line = {
            "criterion": "V1-blocks",
            "blocks": blocks,
            "bar": bar,
            "claims_more": more,
            "claims_less": less,
            "met": more < bar and less < bar,
        }
    else:
        blocks_line = {"criterion": "V1-blocks", "met": None}
    summary.append(blocks_line)
    for n in SIZES:
        for loss in PLANTED:
            summary.append(bound_line("V3", n, f"planted-{loss}", count_lines, cells))
    v2_lines: list[dict[str, Any]] = []
    for n in SIZES:
        names = [cell.name for cell in evaluated if cell.n == n]
        if names:
            real = sum(real_t[name] for name in names)
            line = rank_line("V2", real, [sum(t[name] for name in names) for t in version_t], 40)
            line["n"] = n
        else:
            line = {"criterion": "V2", "n": n, "flag": None}
        v2_lines.append(line)
    summary.extend(v2_lines)
    drift: dict[str, dict[str, Any]] = {}
    for criterion, real_d, versions in (("D1", real_d1, version_d1), ("D2", real_d2, version_d2)):
        counts_something = any(
            s.test == criterion and s.expected > 0 for one in shuffled for s in one.series
        )
        if counts_something:
            drift[criterion] = rank_line(criterion, real_d, versions, 20)
        else:
            drift[criterion] = {"criterion": criterion, "flag": None}
        summary.append(drift[criterion])
    for cell in evaluated:
        line = rank_line("V2-cell", real_t[cell.name], [t[cell.name] for t in version_t], 40)
        del line["flag"]  # per cell the p is descriptive
        line["cell"] = cell.name
        summary.append(line)
    u1_line = forecast_summary("U1", forecast_lines, "halves", scale)
    summary.append(u1_line)
    summary.append(forecast_summary("U1-odd-even", forecast_lines, "odd-even", scale))
    sentence = headline(v1_lines, blocks_line, v2_lines, drift["D1"], drift["D2"], u1_line)
    summary.append({"criterion": "headline", "sentence": sentence})
    write_lines(out / "summary.jsonl", summary)


def main() -> None:
    parser = argparse.ArgumentParser(description="Gate-2, the second count.")
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--test-scale", action="store_true")
    options = parser.parse_args()
    recount(options.data, options.out, TEST_SCALE if options.test_scale else FULL_SCALE)


if __name__ == "__main__":
    main()
