"""The Gate-2 result page, from the count's outputs, in wording fixed before the count.

    result_page.py --out DIR --tables FILE --facts FILE [--report FILE] [--out-frozen DIR]
        > RESULT-gate-2.md

DIR holds the nine files the count writes. FILE (tables) is the output of gate-2/report.py on
DIR; it becomes the last section, unchanged. FACTS is a small JSON file filled by hand after the
collection (see FACTS.md). --report names gate-2/report.py; without it the program looks for
report.py in the folder above its own. The program runs it on DIR and refuses unless the
tables file is its output, byte for byte. --out-frozen is given only when the counting
programs were corrected after the freeze: it holds the nine files of the programs as frozen,
and the page then shows both results.

Every sentence is chosen by the rows of the nine files and by the facts file. The program
refuses (exit 2, one line on stderr, nothing on stdout) on a missing or malformed input, on a
summary row it does not know, on a file that does not hold exactly the registered lines and
fields, on files that contradict each other, and on a facts file that lacks a key or holds one
it does not know. It never guesses.

If the facts file says the two counting programs did not write the same files, the program
prints a short page that says so and names no result, and exits 0. DIR and the tables file are
not opened in that case.

Standard library only. The meaning of every field is taken from
PREREGISTRATION-gate-2-part-2.md and gate-2/analyze.py.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import re
import sys
from datetime import date
from decimal import Decimal
from fractions import Fraction
from math import comb, isqrt
from pathlib import Path
from typing import Any, NoReturn

# --- what the registration fixes -----------------------------------------------------------

NINE = (
    "rounds",
    "runs",
    "campaigns",
    "counts",
    "forecast",
    "reference",
    "drift",
    "shuffles",
    "summary",
)
CELLS = (("an-agent", 96), ("an-tool", 500), ("oa-agent", 96), ("oa-tool", 500))
SIZE = dict(CELLS)
SIZES = (96, 500)
LOSSES = (2, 5, 10)
LABELS = tuple(f"round-{k:02d}" for k in range(1, 49))
MIN_ROUNDS = 30
MIN_HALF = 10
DRAWS = 200
REGISTERED_SCALE = {"versions": 199, "reference_studies": 199, "forecast_campaigns": 1000}
REGISTERED_PYTHON = "3.13.18"
PROVIDER = {"an": "Anthropic", "oa": "OpenAI"}
BUDGET_USD = {"anthropic": 145, "openai": 44}
PART_1_COMMIT = "6c1aa1b12ec9e5dad7c36dcac841ca0a4790aa6d"
PART_2_COMMIT = "63d227f2da42b459692a650a7850121db2b5339f"

# Copied from part 1, "Configurations". The model names are study data.
CONFIGS = (
    ("an-agent-base-1", "agent", "claude-haiku-5-5", "none; identical to `an-agent-base-2`"),
    ("an-agent-base-2", "agent", "claude-haiku-5-5", "none; identical to `an-agent-base-1`"),
    (
        "an-agent-bare",
        "agent",
        "claude-haiku-5-5",
        "prompt cut to its first sentence (`-T prompt=bare`)",
    ),
    ("an-agent-effort", "agent", "claude-haiku-5-5", "`--effort low`"),
    (
        "an-agent-old",
        "agent",
        "claude-haiku-4-5-20251001",
        "the previous model of the same line",
    ),
    ("an-tool-base-1", "tool", "claude-haiku-5-5", "none"),
    ("an-tool-base-2", "tool", "claude-haiku-5-5", "none"),
    ("an-tool-effort", "tool", "claude-haiku-5-5", "`--effort low`"),
    ("oa-agent-base-1", "agent", "gpt-6-luna", "none"),
    ("oa-agent-base-2", "agent", "gpt-6-luna", "none"),
    ("oa-agent-swap", "agent", "gpt-5-nano-2025-08-07", "a smaller, older model"),
    ("oa-agent-effort", "agent", "gpt-6-luna", "`--reasoning-effort low`"),
    ("oa-tool-base-1", "tool", "gpt-6-luna", "none"),
    ("oa-tool-base-2", "tool", "gpt-6-luna", "none"),
    ("oa-tool-swap", "tool", "gpt-5-nano-2025-08-07", "a smaller, older model"),
)
# Copied from part 2, "Comparisons".
CLASS_C = (
    ("an-agent", "bare", "base-1", "bare"),
    ("an-agent", "effort", "base-1", "effort"),
    ("an-agent", "downgrade", "base-1", "old"),
    ("an-agent", "upgrade", "old", "base-1"),
    ("an-tool", "effort", "base-1", "effort"),
    ("oa-agent", "swap", "base-1", "swap"),
    ("oa-agent", "unswap", "swap", "base-1"),
    ("oa-agent", "effort", "base-1", "effort"),
    ("oa-tool", "swap", "base-1", "swap"),
    ("oa-tool", "unswap", "swap", "base-1"),
)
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
CRITERIA = (
    "scale",
    "V1",
    "V1-blocks",
    "V3",
    "V2",
    "D1",
    "D2",
    "V2-cell",
    "U1",
    "U1-odd-even",
    "headline",
)
# The three gates part 2 sets beside the rule, with the names Gate-1's result page gave them.
GATE_1_GATES = (
    ("tost", "the paired test at one look"),
    ("tost_bonf", "the paired test after every round, corrected"),
    ("run_t", "the t test on run scores at one look"),
)
HEAD_START = "On fresh reruns of hosted models, wrong statements about an unchanged agent "
HEAD_BLOCKS = "Separate blocks of rounds held more wrong statements than the bound allows."
HEAD_PAIR = (
    "Two identical runs differed from round to round by more than independent tasks would give."
)
HEAD_RUN = "Run totals varied more than independent tasks would give."
HEAD_U1 = "Forecasts of the verdict shares did not hold on the later rounds."
MADE_UP = (
    "> **Made-up records.** This page was written from made-up records, to test its wording. It"
    " is not a result of the study."
)

FACT_KEYS = (
    "count_date",
    "count_commit",
    "collection_start_utc",
    "collection_end_utc",
    "rounds_done",
    "rounds_not_done",
    "spend_usd",
    "byte_identical",
    "differing_files",
    "difference_cause",
    "frozen_files_verified",
    "programs_as_frozen",
    "python_version",
    "paths",
    "page_program_commit",
    "page_program_before_count",
    "deviations",
    "extra_limits",
    "made_up_records",
)
ROUND_STATES = ("missed", "cut short", "not run")
PATH_KEYS = ("outputs_a", "outputs_b", "page_files")


class Refusal(Exception):
    """An input this program will not turn into a page."""


def refuse(reason: str) -> NoReturn:
    raise Refusal(" ".join(reason.split()))


# --- reading --------------------------------------------------------------------------------


def read_bytes(path: Path, what: str) -> bytes:
    if not path.is_file():
        refuse(f"{what} is missing or is not a file: {path}")
    try:
        return path.read_bytes()
    except OSError as error:
        refuse(f"{what} cannot be read: {path} ({error.__class__.__name__})")


def read_text(path: Path, what: str) -> tuple[str, str]:
    """The text of a file and the SHA-256 of its bytes."""
    data = read_bytes(path, what)
    try:
        return data.decode("utf-8"), hashlib.sha256(data).hexdigest()
    except UnicodeDecodeError:
        refuse(f"{what} is not UTF-8: {path}")


def canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def load_jsonl(folder: Path, name: str) -> tuple[list[dict[str, Any]], str]:
    """One output file, as part 2 fixes its form: one JSON object per line, keys sorted, no
    spaces, each line ended by one line feed."""
    what = f"{name}.jsonl"
    text, digest = read_text(folder / what, what)
    if text and not text.endswith("\n"):
        refuse(f"{what} does not end with a line feed")
    rows: list[dict[str, Any]] = []
    for number, line in enumerate(text.split("\n")[:-1], start=1):
        try:
            value = json.loads(line)
        except (ValueError, RecursionError):
            refuse(f"{what} line {number} is not JSON")
        if not isinstance(value, dict):
            refuse(f"{what} line {number} is not a JSON object")
        if canonical(value) != line:
            refuse(f"{what} line {number} is not in the registered form (sorted keys, no spaces)")
        rows.append(value)
    return rows, digest


def is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def need_keys(row: dict[str, Any], keys: tuple[str, ...], what: str) -> None:
    if set(row) != set(keys):
        refuse(f"{what} has the keys {sorted(row)}, expected {sorted(keys)}")


def need_count(row: dict[str, Any], key: str, what: str) -> int:
    value = row.get(key)
    if not is_int(value) or value < 0:
        refuse(f"{what}: `{key}` is not a count")
    return value


def need_int(row: dict[str, Any], key: str, what: str) -> int:
    value = row.get(key)
    if not is_int(value):
        refuse(f"{what}: `{key}` is not an integer")
    return value


def need_fraction(value: Any, what: str) -> Fraction:
    """A fraction as part 2 writes it: `a/b` in lowest terms with `b` positive."""
    if not isinstance(value, str) or not re.fullmatch(r"-?\d+/[1-9]\d*", value):
        refuse(f"{what} is not a fraction `a/b`")
    top, bottom = value.split("/")
    got = Fraction(int(top), int(bottom))
    if f"{got.numerator}/{got.denominator}" != value:
        refuse(f"{what} is not in lowest terms")
    return got


# --- the facts file -------------------------------------------------------------------------

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
UTC = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?Z")


MARKUP = "<>[]|*`~\\"
MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
# Part 2 lets one run cost at most 1,000,000 USD; 48 rounds of 15 runs stay below this.
MAX_SPEND_USD = 10**9


def free_text(value: Any, what: str) -> str:
    """A text entered by hand, as plain words. It is printed inside a list item, so anything
    that Markdown or HTML would read as markup is refused, not escaped."""
    if not isinstance(value, str) or not value.strip():
        refuse(f"facts: {what} is not a text")
    if any(not ch.isprintable() for ch in value):
        refuse(f"facts: {what} holds a line break or a control character")
    text = value.strip()
    if EMAIL.search(text):
        refuse(f"facts: {what} holds an e-mail address")
    for ch in MARKUP:
        if ch in text:
            refuse(f"facts: {what} holds the character {ch!r}, which would be read as markup")
    if "://" in text or "www." in text.lower():
        refuse(f"facts: {what} holds a link")
    if re.match(r"[#=+:-]|\d+[.)]", text):
        refuse(f"facts: {what} starts as a heading or a list item would")
    if re.search(r"(?<![A-Za-z0-9])_|_(?![A-Za-z0-9])", text):
        refuse(f"facts: {what} holds an underscore that is not inside a word")
    return text


def text_list(value: Any, what: str) -> list[str]:
    if not isinstance(value, list):
        refuse(f"facts: `{what}` is not a list")
    return [free_text(item, f"an entry of `{what}`") for item in value]


def minutes_of(stamp: str) -> int:
    """Minutes since a fixed day, for a time `YYYY-MM-DDTHH:MM[:SS]Z`."""
    hour, minute, second = int(stamp[11:13]), int(stamp[14:16]), int(stamp[17:19] or 0)
    try:
        day = date(int(stamp[0:4]), int(stamp[5:7]), int(stamp[8:10]))
    except ValueError:
        refuse(f"facts: {stamp} is not a time")
    if hour > 23 or minute > 59 or second > 59:
        refuse(f"facts: {stamp} is not a time")
    return day.toordinal() * 1440 + hour * 60 + minute


def no_repeated_key(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    keys = [key for key, _ in pairs]
    for key in keys:
        if keys.count(key) > 1:
            refuse(f"facts: the key `{key}` is written twice")
    return dict(pairs)


def no_constant(name: str) -> NoReturn:
    refuse(f"facts: {name} is not a number")


def day_of(written: str) -> int:
    """The day number of a date written like `11 December 2026`; refuses a date that does not
    exist."""
    found = re.fullmatch(r"([1-9]\d?) ([A-Z][a-z]+) (\d{4})", written)
    if not found or found[2] not in MONTHS:
        refuse("facts: `count_date` is not a date such as `11 December 2026`")
    try:
        day = date(int(found[3]), MONTHS.index(found[2]) + 1, int(found[1]))
    except ValueError:
        refuse(f"facts: `count_date` is not a day of the calendar: {written}")
    return day.toordinal()


def load_facts(path: Path) -> tuple[dict[str, Any], str]:
    text, digest = read_text(path, "the facts file")
    try:
        facts = json.loads(
            text,
            object_pairs_hook=no_repeated_key,
            parse_float=Decimal,
            parse_constant=no_constant,
        )
    except (ValueError, RecursionError, ArithmeticError):
        refuse("the facts file is not JSON")
    if not isinstance(facts, dict):
        refuse("the facts file is not a JSON object")
    for key in FACT_KEYS:
        if key not in facts:
            refuse(f"facts: the required key `{key}` is missing")
    for key in facts:
        if key not in FACT_KEYS:
            refuse(f"facts: the key `{key}` is not known")

    if not isinstance(facts["count_date"], str):
        refuse("facts: `count_date` is not a date such as `11 December 2026`")
    count_day = day_of(facts["count_date"])
    for key in ("count_commit", "page_program_commit"):
        commit = facts[key]
        if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
            refuse(f"facts: `{key}` is not a full commit id (40 lowercase hex digits)")
    for key in ("collection_start_utc", "collection_end_utc"):
        if not isinstance(facts[key], str) or not UTC.fullmatch(facts[key]):
            refuse(f"facts: `{key}` is not a UTC time such as `2026-12-10T14:20:00Z`")
    if minutes_of(facts["collection_end_utc"]) < minutes_of(facts["collection_start_utc"]):
        refuse("facts: the collection ends before it starts")
    if count_day < minutes_of(facts["collection_end_utc"]) // 1440:
        refuse("facts: `count_date` is before the day the collection ended")

    done = facts["rounds_done"]
    if not is_int(done) or not 0 <= done <= len(LABELS):
        refuse("facts: `rounds_done` is not a number from 0 to 48")
    not_done = facts["rounds_not_done"]
    if not isinstance(not_done, list):
        refuse("facts: `rounds_not_done` is not a list")
    seen: list[str] = []
    for entry in not_done:
        if not isinstance(entry, dict) or set(entry) != {"round", "state", "reason"}:
            refuse("facts: an entry of `rounds_not_done` lacks `round`, `state` or `reason`")
        if entry["round"] not in LABELS:
            refuse("facts: an entry of `rounds_not_done` names no round `round-01` to `round-48`")
        if entry["round"] in seen:
            refuse(f"facts: `rounds_not_done` names {entry['round']} twice")
        if entry["state"] not in ROUND_STATES:
            refuse(f"facts: the state of {entry['round']} is not one of {', '.join(ROUND_STATES)}")
        entry["reason"] = free_text(entry["reason"], f"the reason of {entry['round']}")
        seen.append(entry["round"])
    if seen != sorted(seen):
        refuse("facts: `rounds_not_done` is not in round order")
    if done + len(seen) != len(LABELS):
        refuse("facts: `rounds_done` and `rounds_not_done` do not add up to 48 rounds")

    spend = facts["spend_usd"]
    if not isinstance(spend, dict) or set(spend) != set(BUDGET_USD):
        refuse("facts: `spend_usd` must hold exactly `anthropic` and `openai`")
    for provider, amount in spend.items():
        if isinstance(amount, bool) or not isinstance(amount, (int, Decimal)):
            refuse(f"facts: the spend at {provider} is not a number")
        if isinstance(amount, Decimal) and not amount.is_finite():
            refuse(f"facts: the spend at {provider} is not a number")
        cents = Fraction(amount) * 100
        if cents.denominator != 1:
            refuse(f"facts: the spend at {provider} has more than two decimals")
        if not 0 <= cents <= 100 * MAX_SPEND_USD:
            refuse(f"facts: the spend at {provider} is not an amount from 0 to {MAX_SPEND_USD} USD")
        spend[provider] = Fraction(amount)

    for key in (
        "byte_identical",
        "frozen_files_verified",
        "programs_as_frozen",
        "page_program_before_count",
        "made_up_records",
    ):
        if not isinstance(facts[key], bool):
            refuse(f"facts: `{key}` is not true or false")
    differing = facts["differing_files"]
    if (
        not isinstance(differing, list)
        or any(name not in NINE for name in differing)
        or len(set(differing)) != len(differing)
    ):
        refuse("facts: `differing_files` is not a list of names of the nine output files")
    cause = facts["difference_cause"]
    if not isinstance(cause, str):
        refuse("facts: `difference_cause` is not a text")
    if facts["byte_identical"]:
        if differing or cause.strip():
            refuse(
                "facts: `byte_identical` is true, so `differing_files` and `difference_cause`"
                " must be empty"
            )
    else:
        if not differing:
            refuse("facts: `byte_identical` is false, so `differing_files` must name the files")
        facts["difference_cause"] = free_text(cause, "`difference_cause`")

    version = facts["python_version"]
    if not isinstance(version, str) or not re.fullmatch(r"\d+\.\d+\.\d+", version):
        refuse("facts: `python_version` is not a version such as `3.13.18`")
    paths = facts["paths"]
    path_keys = PATH_KEYS if facts["programs_as_frozen"] else (*PATH_KEYS, "outputs_frozen")
    if not isinstance(paths, dict) or set(paths) != set(path_keys):
        refuse(f"facts: `paths` must hold exactly {', '.join(path_keys)}")
    for key, value in paths.items():
        if (
            not isinstance(value, str)
            or not re.fullmatch(r"[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*", value)
            or ".." in value.split("/")
        ):
            refuse(f"facts: the path `{key}` is not a relative path below the study folder")

    facts["deviations"] = text_list(facts["deviations"], "deviations")
    facts["extra_limits"] = text_list(facts["extra_limits"], "extra_limits")
    for key in ("frozen_files_verified", "programs_as_frozen", "page_program_before_count"):
        if not facts[key] and not facts["deviations"]:
            refuse(f"facts: `{key}` is false, so `deviations` must say what happened")
    return facts, digest


# --- formatting -----------------------------------------------------------------------------


def dec(value: Fraction | int, digits: int) -> str:
    """A number with a fixed count of decimals. It is rounded exactly, by integer arithmetic,
    and a tie goes away from zero. No floating point is used."""
    value = Fraction(value)
    scaled = abs(value) * 10**digits
    whole = (2 * scaled.numerator + scaled.denominator) // (2 * scaled.denominator)
    sign = "-" if value < 0 and whole else ""
    if digits == 0:
        return f"{sign}{whole}"
    return f"{sign}{whole // 10**digits}.{whole % 10**digits:0{digits}d}"


def pct2(part: int, whole: int) -> str:
    """A share in percent with two decimals. Part 2 asks for two decimals where a share is set
    against the 2.5% bound; the page prints every share so."""
    return dec(Fraction(100 * part, whole), 2) + "%"


def p_text(numerator: int, denominator: int) -> str:
    return f"`p` = {numerator}/{denominator} ({dec(Fraction(numerator, denominator), 3)})"


def points(hundredths: int) -> str:
    """Hundredths of a point, as points with two decimals. The count is whole, so nothing is
    rounded here; part 2 rounds the hundredths down."""
    sign = "-" if hundredths < 0 else ""
    return f"{sign}{abs(hundredths) // 100}.{abs(hundredths) % 100:02d}"


def usd(amount: Fraction) -> str:
    return dec(amount, 2)


def join_words(items: list[str]) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def code_list(names: list[str]) -> str:
    return join_words([f"`{name}`" for name in names])


def number_word(count: int, noun: str, plural: str | None = None) -> str:
    words = ("no", "one", "two", "three", "four", "five", "six")
    word = words[count] if count < len(words) else str(count)
    return f"{word} {noun if count == 1 else (plural or noun + 's')}"


def table(head: list[str], rows: list[list[Any]]) -> str:
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(x) for x in row) + " |" for row in rows]
    return "\n".join(out)


def median(ordered: list[Fraction]) -> Fraction:
    """The middle value, or the mean of the two middle values (part 2, and report.py)."""
    half = len(ordered) // 2
    return ordered[half] if len(ordered) % 2 else (ordered[half - 1] + ordered[half]) / 2


def tail_bar(blocks_total: int) -> int:
    """The smallest c with P(Binomial(B, 1/40) >= c) <= 1/50, computed exactly."""
    tail = Fraction(1)
    for c in range(blocks_total + 2):
        if tail <= Fraction(1, 50):
            return c
        tail -= (
            comb(blocks_total, c) * Fraction(1, 40) ** c * Fraction(39, 40) ** (blocks_total - c)
        )
    raise AssertionError


def expected_headline(
    v1: list[bool | None],
    blocks_met: bool | None,
    pair_flag: bool,
    run_flag: bool,
    u1_met: bool | None,
) -> str:
    """The headline sentence as part 2 builds it, to check the one in summary.jsonl."""
    if any(met is None for met in v1):
        return "not judged"
    over = [size for size, met in zip(("96", "500"), v1, strict=True) if not met]
    if over == ["96", "500"]:
        sentence = HEAD_START + "exceeded the 2.5% bound at 96 and at 500 tasks."
    elif over:
        sentence = HEAD_START + f"exceeded the 2.5% bound at {over[0]} tasks."
    else:
        sentence = HEAD_START + "stayed within the 2.5% bound at 96 and at 500 tasks."
    if blocks_met is False:
        sentence += " " + HEAD_BLOCKS
    if pair_flag:
        sentence += " " + HEAD_PAIR
    if run_flag:
        sentence += " " + HEAD_RUN
    if u1_met is False:
        sentence += " " + HEAD_U1
    return sentence


# --- the nine files, checked against each other ---------------------------------------------

VERDICTS = ("BLOCK", "PASS", "INCONCLUSIVE")
KEYS_COUNTS = (
    "cell",
    "comparison",
    "class",
    "k",
    "kind",
    "campaigns",
    "gates",
    "width",
    "rounds_used",
    "t",
)
KEYS_FORECAST = ("cell", "comparison", "class", "split", "judged")
KEYS_JUDGED = ("loss_rate", "gain_rate", "forecast", "observed", "error", "p_numerator")
KEYS_REFERENCE = (
    "cell",
    "comparison",
    "minus",
    "plus",
    "void",
    "loss_points",
    "loss_hundredths",
    "half_width_hundredths",
    "below_2",
    "above_5",
)
KEYS_DRIFT = (
    "test",
    "cell",
    "series",
    "s2",
    "expected",
    "shift_hundredths",
    "upper_hundredths",
    "one_point_not_excluded",
)
KEYS_CAMPAIGN = (
    "cell",
    "comparison",
    "k",
    "kind",
    "index",
    "rounds",
    "lo",
    "hi",
    "verdict",
    "used",
    "others",
)


def need_bool(row: dict[str, Any], key: str, what: str) -> bool:
    value = row.get(key)
    if not isinstance(value, bool):
        refuse(f"{what}: `{key}` is not true or false")
    return value


def need_bool_or_null(row: dict[str, Any], key: str, what: str) -> bool | None:
    value = row.get(key)
    if value is not None and not isinstance(value, bool):
        refuse(f"{what}: `{key}` is not true, false or null")
    return value


def need_verdicts(value: Any, total: int, what: str) -> dict[str, int]:
    """Three verdict counts that add up to `total`."""
    if (
        not isinstance(value, dict)
        or set(value) != set(VERDICTS)
        or any(not is_int(v) or v < 0 for v in value.values())
        or sum(value.values()) != total
    ):
        refuse(f"{what} is not three verdict counts that add up to {total}")
    return value


def need_order(got: list[Any], want: list[Any], what: str) -> None:
    """The lines of a file must be exactly the registered ones, in the registered order."""
    for number, (have, need) in enumerate(zip(got, want, strict=False), start=1):
        if have != need:
            refuse(
                f"{what} line {number} is {' '.join(map(str, have))},"
                f" expected {' '.join(map(str, need))}"
            )
    if len(got) != len(want):
        refuse(f"{what} has {len(got)} lines, expected {len(want)}")


def root100(value: Fraction) -> int:
    """Part 2's `root100`: floor(100 * sqrt(x)) for x >= 0, and 0 below."""
    return isqrt(value.numerator * 10**4 // value.denominator) if value > 0 else 0


def sample_variance(values: list[int]) -> Fraction:
    mean = Fraction(sum(values), len(values))
    return sum(((v - mean) ** 2 for v in values), Fraction(0)) / (len(values) - 1)


class Count:
    """The rows this page uses, after every check."""

    def __init__(self, folder: Path) -> None:
        if not folder.is_dir():
            refuse(f"the output folder is missing or is not a folder: {folder}")
        self.folder = folder
        self.files: dict[str, list[dict[str, Any]]] = {}
        self.digests: dict[str, str] = {}
        for name in NINE:
            self.files[name], self.digests[name] = load_jsonl(folder, name)
        self.read_rounds()
        self.read_runs()
        self.read_scale()
        self.read_counts()
        self.read_forecast()
        self.read_drift()
        self.read_reference()
        self.read_summary()
        self.check_shuffles()
        self.check_campaigns()

    # rounds.jsonl
    def read_rounds(self) -> None:
        rows = self.files["rounds"]
        if [r.get("cell") for r in rows] != [name for name, _ in CELLS]:
            refuse("rounds.jsonl does not hold the four cells in the registered order")
        self.rounds: dict[str, dict[str, Any]] = {}
        not_done_sets = []
        for row in rows:
            cell = row["cell"]
            what = f"rounds.jsonl, {cell}"
            need_keys(
                row,
                (
                    "cell",
                    "n",
                    "M",
                    "evaluated",
                    "complete",
                    "left_out",
                    "first_half",
                    "second_half",
                ),
                what,
            )
            for key in ("n", "M", "first_half", "second_half"):
                need_count(row, key, what)
            need_bool(row, "evaluated", what)
            complete, left = row["complete"], row["left_out"]
            if not isinstance(complete, list) or not isinstance(left, list):
                refuse(f"{what}: `complete` or `left_out` is not a list")
            for entry in left:
                if (
                    not isinstance(entry, dict)
                    or set(entry) != {"round", "reason"}
                    or not isinstance(entry["reason"], str)
                    or not entry["reason"]
                ):
                    refuse(f"{what}: an entry of `left_out` is not a round with a reason")
            left_labels = [entry["round"] for entry in left]
            if any(
                not isinstance(label, str) or label not in LABELS
                for label in [*complete, *left_labels]
            ):
                refuse(f"{what}: a round label is not `round-01` to `round-48`")
            if sorted([*complete, *left_labels]) != list(LABELS) or complete != sorted(complete):
                refuse(f"{what}: `complete` and `left_out` do not split the 48 rounds")
            if left_labels != sorted(left_labels):
                refuse(f"{what}: `left_out` is not in label order")
            first = sum(int(label[6:]) <= 24 for label in complete)
            if (
                row["n"] != SIZE[cell]
                or row["M"] != len(complete)
                or row["first_half"] != first
                or row["second_half"] != len(complete) - first
                or row["evaluated"] is not (len(complete) >= MIN_ROUNDS)
            ):
                refuse(f"{what}: the numbers do not follow from the list of complete rounds")
            row["odd"] = sum(int(label[6:]) % 2 == 1 for label in complete)
            row["even"] = len(complete) - row["odd"]
            not_done_sets.append([e["round"] for e in left if e["reason"] == "not done"])
            self.rounds[cell] = row
        if any(labels != not_done_sets[0] for labels in not_done_sets):
            refuse("rounds.jsonl: the cells disagree on which rounds are `not done`")
        self.not_done: list[str] = not_done_sets[0]
        self.evaluated = [name for name, _ in CELLS if self.rounds[name]["evaluated"]]

    def cells_of(self, n: int) -> list[str]:
        return [cell for cell in self.evaluated if SIZE[cell] == n]

    def halves_ok(self, cell: str) -> bool:
        info = self.rounds[cell]
        return min(info["first_half"], info["second_half"]) >= MIN_HALF

    def parity_ok(self, cell: str) -> bool:
        info = self.rounds[cell]
        return min(info["odd"], info["even"]) >= MIN_HALF

    # runs.jsonl
    def read_runs(self) -> None:
        rows = self.files["runs"]
        if [r.get("config") for r in rows] != [config[0] for config in CONFIGS]:
            refuse("runs.jsonl does not hold the 15 registered configurations in order")
        self.cost_microusd = {"an": 0, "oa": 0}
        self.passes: dict[str, list[int]] = {}
        for row in rows:
            what = f"runs.jsonl, {row['config']}"
            need_keys(
                row,
                (
                    "cell",
                    "config",
                    "passes",
                    "void",
                    "at_limit",
                    "cost_microusd",
                    "tenths_of_seconds",
                ),
                what,
            )
            cell = row["cell"]
            if (
                not isinstance(cell, str)
                or cell not in SIZE
                or not row["config"].startswith(cell + "-")
            ):
                refuse(f"{what}: the cell does not fit the configuration")
            for key in ("passes", "void"):
                values = row[key]
                if (
                    not isinstance(values, list)
                    or len(values) != self.rounds[cell]["M"]
                    or any(not is_int(v) or not 0 <= v <= SIZE[cell] for v in values)
                ):
                    refuse(f"{what}: `{key}` is not one count per complete round")
            if any(p + v > SIZE[cell] for p, v in zip(row["passes"], row["void"], strict=True)):
                refuse(f"{what}: a run has more passes and void tasks than tasks")
            self.cost_microusd[cell[:2]] += need_count(row, "cost_microusd", what)
            need_count(row, "at_limit", what)
            need_count(row, "tenths_of_seconds", what)
            self.passes[row["config"]] = row["passes"]

    def comparisons_of(self, cell: str) -> list[tuple[str, str]]:
        """The comparisons of an evaluated cell with their class, in the registered order. A
        planted loss is skipped when `100·P < 2·L·M·n`, with `P` the passes of `base-2`."""
        n, m = SIZE[cell], self.rounds[cell]["M"]
        passes = sum(self.passes[f"{cell}-base-2"])
        out = [("same", "A")]
        out += [(f"planted-{loss}", "B") for loss in LOSSES if 100 * passes >= 2 * loss * m * n]
        out += [(name, "C") for c, name, _, _ in CLASS_C if c == cell]
        return out

    # the first row of summary.jsonl, which the other files are read against
    def read_scale(self) -> None:
        rows = self.files["summary"]
        for number, row in enumerate(rows, start=1):
            if row.get("criterion") not in CRITERIA:
                refuse(
                    f"summary.jsonl line {number} is an unknown criterion row:"
                    f" {canonical(row.get('criterion'))}"
                )
        if not rows or rows[0]["criterion"] != "scale":
            refuse("summary.jsonl does not start with the `scale` row")
        scale = rows[0]
        need_keys(
            scale,
            ("criterion", "versions", "reference_studies", "forecast_campaigns", "evaluated"),
            "summary.jsonl, scale",
        )
        for key in REGISTERED_SCALE:
            if need_count(scale, key, "summary.jsonl, scale") < 1:
                refuse(f"summary.jsonl, scale: `{key}` is below 1")
        if scale["evaluated"] != self.evaluated:
            refuse("summary.jsonl and rounds.jsonl disagree on which cells are evaluated")
        self.scale = scale
        self.registered_scale = all(scale[key] == value for key, value in REGISTERED_SCALE.items())

    # counts.jsonl
    def read_counts(self) -> None:
        want = []
        for cell in self.evaluated:
            for comparison, cls in self.comparisons_of(cell):
                for k in (3, 5, 10):
                    kinds = ["block", "draw"]
                    if k == 5 and self.halves_ok(cell):
                        kinds.append("late")
                    if k == 5 and self.parity_ok(cell):
                        kinds.append("even")
                    want += [(cell, comparison, cls, k, kind) for kind in kinds]
        rows = self.files["counts"]
        got = [
            tuple(canonical(row.get(key)) for key in ("cell", "comparison", "class", "k", "kind"))
            for row in rows
        ]
        need_order(got, [tuple(canonical(x) for x in key) for key in want], "counts.jsonl")
        self.counts: dict[tuple[str, str, int, str], dict[str, Any]] = {}
        for number, row in enumerate(rows, start=1):
            what = f"counts.jsonl line {number}"
            known = row["class"] in ("A", "B")
            need_keys(
                row,
                (
                    *KEYS_COUNTS,
                    *(("claims_more", "claims_less") if known else ("against_reference",)),
                ),
                what,
            )
            total = need_count(row, "campaigns", what)
            blocks = self.rounds[row["cell"]]["M"] // row["k"]
            if total != (blocks if row["kind"] == "block" else DRAWS):
                refuse(f"{what} does not hold the registered number of campaigns")
            need_int(row, "t", what)
            need_int(row, "width", what)
            if not total <= need_count(row, "rounds_used", what) <= total * row["k"]:
                refuse(f"{what}: `rounds_used` does not fit the campaigns")
            gates = row["gates"]
            if not isinstance(gates, dict) or set(gates) != set(GATES):
                refuse(f"{what}: `gates` does not hold the nine registered gates")
            for gate, verdicts in gates.items():
                need_verdicts(verdicts, total, f"{what}: `gates` of `{gate}`")
            if known:
                for key in ("claims_more", "claims_less"):
                    if need_count(row, key, what) > total:
                        refuse(f"{what}: `{key}` is larger than the number of campaigns")
            else:
                against = row["against_reference"]
                if (
                    not isinstance(against, dict)
                    or set(against) != set(GATES)
                    or any(not is_int(v) or not 0 <= v <= total for v in against.values())
                ):
                    refuse(f"{what}: `against_reference` is not a count per gate")
            self.counts[(row["cell"], row["comparison"], row["k"], row["kind"])] = row

    def pooled(self, n: int, comparison: str) -> tuple[int, int, int, list[str]] | None:
        """Claims more, claims less, draws and the cells, pooled by size at k = 5."""
        lines = [
            self.counts[(cell, comparison, 5, "draw")]
            for cell in self.cells_of(n)
            if (cell, comparison, 5, "draw") in self.counts
        ]
        if not lines:
            return None
        return (
            sum(line["claims_more"] for line in lines),
            sum(line["claims_less"] for line in lines),
            sum(line["campaigns"] for line in lines),
            [line["cell"] for line in lines],
        )

    # forecast.jsonl
    def read_forecast(self) -> None:
        want = [
            (cell, comparison, cls, split)
            for cell in self.evaluated
            for comparison, cls in self.comparisons_of(cell)
            for split in ("halves", "odd-even")
        ]
        rows = self.files["forecast"]
        got = [
            tuple(canonical(row.get(key)) for key in ("cell", "comparison", "class", "split"))
            for row in rows
        ]
        need_order(got, [tuple(canonical(x) for x in key) for key in want], "forecast.jsonl")
        self.forecast: dict[str, list[dict[str, Any]]] = {"halves": [], "odd-even": []}
        self.forecast_lines = {"halves": 0, "odd-even": 0}
        studies, made = self.scale["reference_studies"], self.scale["forecast_campaigns"]
        for number, row in enumerate(rows, start=1):
            what = f"forecast.jsonl line {number}"
            judged = row.get("judged")
            if not isinstance(judged, bool):
                refuse(f"{what}: `judged` is not true or false")
            need_keys(row, (*KEYS_FORECAST, *(KEYS_JUDGED if judged else ())), what)
            cell, split = row["cell"], row["split"]
            ok = self.halves_ok(cell) if split == "halves" else self.parity_ok(cell)
            if judged is not ok:
                refuse(f"{what}: `judged` does not follow from the rounds of {cell}")
            self.forecast_lines[split] += 1
            if not judged:
                continue
            loss = need_fraction(row["loss_rate"], f"{what}: `loss_rate`")
            gain = need_fraction(row["gain_rate"], f"{what}: `gain_rate`")
            if loss < 0 or gain < 0 or loss + gain > 1:
                refuse(f"{what}: the two rates are not shares of the pairs")
            fore = need_verdicts(row["forecast"], made, f"{what}: `forecast`")
            seen = need_verdicts(row["observed"], DRAWS, f"{what}: `observed`")
            error = need_fraction(row["error"], f"{what}: `error`")
            if error != max(
                abs(Fraction(fore[v], made) - Fraction(seen[v], DRAWS)) for v in VERDICTS
            ):
                refuse(f"{what}: `error` is not the largest difference of the verdict shares")
            if not 1 <= need_count(row, "p_numerator", what) <= studies + 1:
                refuse(f"{what}: `p_numerator` is not a count from 1 to {studies + 1}")
            row["error_points"] = 100 * error
            self.forecast[split].append(row)

    # drift.jsonl
    def read_drift(self) -> None:
        want = []
        for cell in self.evaluated:
            want += [
                ("D1", cell, config[len(cell) + 1 :])
                for config, _, _, _ in CONFIGS
                if config.startswith(cell + "-")
            ]
            want.append(("D2", cell, "same"))
        self.drift = self.files["drift"]
        got = [
            tuple(canonical(row.get(key)) for key in ("test", "cell", "series"))
            for row in self.drift
        ]
        need_order(got, [tuple(canonical(x) for x in key) for key in want], "drift.jsonl")
        self.drift_sum = {"D1": Fraction(0), "D2": Fraction(0)}
        self.drift_series = {"D1": 0, "D2": 0}
        self.drift_left_out = {"D1": 0, "D2": 0}
        for number, row in enumerate(self.drift, start=1):
            what = f"drift.jsonl line {number}"
            need_keys(row, KEYS_DRIFT, what)
            n = SIZE[row["cell"]]
            excluded_not = need_bool(row, "one_point_not_excluded", what)
            shift = need_count(row, "shift_hundredths", what)
            upper = need_count(row, "upper_hundredths", what)
            s2 = need_fraction(row["s2"], f"{what}: `s2`")
            expected = need_fraction(row["expected"], f"{what}: `expected`")
            if s2 < 0 or expected < 0:
                refuse(f"{what}: a variance is below zero")
            if row["test"] == "D1" and s2 != sample_variance(
                self.passes[f"{row['cell']}-{row['series']}"]
            ):
                refuse(f"{what}: `s2` is not the variance of the run totals in runs.jsonl")
            if shift != root100(max(Fraction(0), s2 - expected) * 10**4 / n**2):
                refuse(f"{what}: `shift_hundredths` does not follow from `s2` and `expected`")
            if upper < shift or (upper < 100 if excluded_not else upper > 100):
                refuse(f"{what}: the upper bound does not fit the other fields")
            if expected > 0:
                self.drift_sum[row["test"]] += s2 / expected
                self.drift_series[row["test"]] += 1
            else:
                self.drift_left_out[row["test"]] += 1

    # reference.jsonl
    def read_reference(self) -> None:
        want = [(cell, name) for cell, name, _, _ in CLASS_C if cell in self.evaluated]
        rows = self.files["reference"]
        got = [tuple(canonical(row.get(key)) for key in ("cell", "comparison")) for row in rows]
        need_order(got, [tuple(canonical(x) for x in key) for key in want], "reference.jsonl")
        for number, row in enumerate(rows, start=1):
            what = f"reference.jsonl line {number}"
            need_keys(row, KEYS_REFERENCE, what)
            n, m = SIZE[row["cell"]], self.rounds[row["cell"]]["M"]
            minus, plus = need_count(row, "minus", what), need_count(row, "plus", what)
            if minus + plus + need_count(row, "void", what) > n * m:
                refuse(f"{what}: more pairs than the complete rounds hold")
            loss = need_fraction(row["loss_points"], f"{what}: `loss_points`")
            if loss != Fraction(100 * (minus - plus), n * m):
                refuse(f"{what}: `loss_points` is not 100 times the mean loss over the tasks")
            floor_abs = abs(loss).numerator * 100 // abs(loss).denominator
            if need_int(row, "loss_hundredths", what) != (floor_abs if loss >= 0 else -floor_abs):
                refuse(f"{what}: `loss_hundredths` does not follow from `loss_points`")
            need_count(row, "half_width_hundredths", what)
            if need_bool(row, "below_2", what) and need_bool(row, "above_5", what):
                refuse(f"{what}: the estimate is both below 2 and above 5 points")
            need_bool(row, "above_5", what)

    # summary.jsonl
    def read_summary(self) -> None:
        rows = self.files["summary"]
        versions = self.scale["versions"]

        expected = (
            [("scale",)]
            + [("V1", n) for n in SIZES]
            + [("V1-blocks",)]
            + [("V3", n, f"planted-{loss}") for n in SIZES for loss in LOSSES]
            + [("V2", n) for n in SIZES]
            + [("D1",), ("D2",)]
            + [("V2-cell", cell) for cell in self.evaluated]
            + [("U1",), ("U1-odd-even",), ("headline",)]
        )
        got: list[tuple[Any, ...]] = []
        for row in rows:
            c = row["criterion"]
            if c == "V1":
                got.append((c, row.get("n")))
                if row.get("comparison") != "same":
                    refuse("summary.jsonl: a V1 row is not for the comparison `same`")
            elif c == "V3":
                got.append((c, row.get("n"), row.get("comparison")))
            elif c == "V2":
                got.append((c, row.get("n")))
            elif c == "V2-cell":
                got.append((c, row.get("cell")))
            else:
                got.append((c,))
        if [canonical(list(key)) for key in got] != [canonical(list(key)) for key in expected]:
            for number, (have, want) in enumerate(zip(got, expected, strict=False), start=1):
                if canonical(list(have)) != canonical(list(want)):
                    refuse(
                        f"summary.jsonl line {number} is {' '.join(map(str, have))},"
                        f" expected {' '.join(map(str, want))}"
                    )
            refuse(f"summary.jsonl has {len(got)} rows, expected {len(expected)}")
        by: dict[tuple[Any, ...], dict[str, Any]] = dict(zip(expected, rows, strict=True))
        self.summary = by

        # V1 and V3: pooled shares against the 2.5% bound.
        for key in [k for k in expected if k[0] in ("V1", "V3")]:
            row = by[key]
            what = "summary.jsonl, " + " ".join(map(str, key))
            comparison = "same" if key[0] == "V1" else key[2]
            pooled = self.pooled(key[1], comparison)
            if pooled is None:
                need_keys(row, ("criterion", "n", "comparison", "met"), what)
                if row["met"] is not None:
                    refuse(f"{what}: `met` is not null, but counts.jsonl has nothing to count")
                row["cells"] = []
                continue
            need_keys(
                row,
                ("criterion", "n", "comparison", "claims_more", "claims_less", "draws", "met"),
                what,
            )
            more, less, total, cells = pooled
            got3 = tuple(need_count(row, k, what) for k in ("claims_more", "claims_less", "draws"))
            if got3 != (more, less, total):
                refuse(f"{what}: the counts are not the sums of counts.jsonl")
            if need_bool(row, "met", what) is not (40 * more <= total and 40 * less <= total):
                refuse(f"{what}: `met` does not follow from the counts")
            row["cells"] = cells

        # V1-blocks.
        row = by[("V1-blocks",)]
        what = "summary.jsonl, V1-blocks"
        if not self.evaluated:
            need_keys(row, ("criterion", "met"), what)
            if row["met"] is not None:
                refuse(f"{what}: `met` is not null, but no cell is evaluated")
        else:
            need_keys(
                row, ("criterion", "blocks", "bar", "claims_more", "claims_less", "met"), what
            )
            lines = [self.counts[(cell, "same", 5, "block")] for cell in self.evaluated]
            sums = tuple(
                sum(line[k] for line in lines) for k in ("campaigns", "claims_more", "claims_less")
            )
            got3 = tuple(need_count(row, k, what) for k in ("blocks", "claims_more", "claims_less"))
            if got3 != sums:
                refuse(f"{what}: the counts are not the sums of counts.jsonl")
            if need_count(row, "bar", what) != tail_bar(sums[0]):
                refuse(f"{what}: the bar is not the registered bar for {sums[0]} blocks")
            if need_bool(row, "met", what) is not (sums[1] < row["bar"] and sums[2] < row["bar"]):
                refuse(f"{what}: `met` does not follow from the counts")

        # V2 by size, D1, D2, V2 per cell.
        for n in SIZES:
            row = by[("V2", n)]
            what = f"summary.jsonl, V2 {n}"
            cells = self.cells_of(n)
            if not cells:
                need_keys(row, ("criterion", "n", "flag"), what)
                if row["flag"] is not None:
                    refuse(f"{what}: `flag` is not null, but no cell of that size is evaluated")
                row["cells"] = cells
                continue
            need_keys(
                row, ("criterion", "n", "statistic", "p_numerator", "p_denominator", "flag"), what
            )
            row["cells"] = cells
            if need_int(row, "statistic", what) != sum(
                self.counts[(c, "same", 5, "draw")]["t"] for c in cells
            ):
                refuse(f"{what}: the statistic is not the sum of counts.jsonl")
            self.check_p(row, what, versions)
            if need_bool(row, "flag", what) is not (
                40 * row["p_numerator"] <= row["p_denominator"]
            ):
                refuse(f"{what}: `flag` does not follow from `p`")
        for test in ("D1", "D2"):
            row = by[(test,)]
            what = f"summary.jsonl, {test}"
            if not self.drift_series[test]:
                need_keys(row, ("criterion", "flag"), what)
                if row["flag"] is not None:
                    refuse(f"{what}: `flag` is not null, but drift.jsonl has no series to count")
                continue
            need_keys(row, ("criterion", "statistic", "p_numerator", "p_denominator", "flag"), what)
            if need_fraction(row["statistic"], f"{what}: `statistic`") != self.drift_sum[test]:
                refuse(f"{what}: the statistic is not the sum of drift.jsonl")
            self.check_p(row, what, versions)
            if need_bool(row, "flag", what) is not (
                20 * row["p_numerator"] <= row["p_denominator"]
            ):
                refuse(f"{what}: `flag` does not follow from `p`")
        for cell in self.evaluated:
            row = by[("V2-cell", cell)]
            what = f"summary.jsonl, V2-cell {cell}"
            need_keys(row, ("criterion", "cell", "statistic", "p_numerator", "p_denominator"), what)
            if need_int(row, "statistic", what) != self.counts[(cell, "same", 5, "draw")]["t"]:
                refuse(f"{what}: the statistic is not that of counts.jsonl")
            self.check_p(row, what, versions)

        # U1 and its second split.
        studies = self.scale["reference_studies"]
        for criterion, split in (("U1", "halves"), ("U1-odd-even", "odd-even")):
            row = by[(criterion,)]
            what = f"summary.jsonl, {criterion}"
            need_keys(row, ("criterion", "comparisons", "p_at_most_1_in_100", "met"), what)
            judged = self.forecast[split]
            small = sum(100 * f["p_numerator"] <= studies + 1 for f in judged)
            got2 = (
                need_count(row, "comparisons", what),
                need_count(row, "p_at_most_1_in_100", what),
            )
            if got2 != (len(judged), small):
                refuse(f"{what}: the counts are not those of forecast.jsonl")
            if need_bool_or_null(row, "met", what) is not ((small < 3) if judged else None):
                refuse(f"{what}: `met` does not follow from the counts")

        # The headline.
        row = by[("headline",)]
        need_keys(row, ("criterion", "sentence"), "summary.jsonl, headline")
        want_sentence = expected_headline(
            [by[("V1", n)]["met"] for n in SIZES],
            by[("V1-blocks",)]["met"],
            any(by[key]["flag"] is True for key in (("V2", 96), ("V2", 500), ("D2",))),
            by[("D1",)]["flag"] is True,
            by[("U1",)]["met"],
        )
        if row["sentence"] != want_sentence:
            refuse("summary.jsonl: the headline sentence does not follow from the criteria rows")
        self.headline: str = row["sentence"]

    def check_p(self, row: dict[str, Any], what: str, versions: int) -> None:
        numerator = need_count(row, "p_numerator", what)
        if (
            need_count(row, "p_denominator", what) != versions + 1
            or not 1 <= numerator <= versions + 1
        ):
            refuse(f"{what}: `p` is not a count out of {versions + 1}")

    # shuffles.jsonl
    def check_shuffles(self) -> None:
        rows = self.files["shuffles"]
        versions = self.scale["versions"]
        if [canonical(r.get("version")) for r in rows] != [str(v) for v in range(versions)]:
            refuse(f"shuffles.jsonl does not hold the versions 0 to {versions - 1}")
        at_least: dict[Any, int] = {
            "D1": 0,
            "D2": 0,
            96: 0,
            500: 0,
            **dict.fromkeys(self.evaluated, 0),
        }
        real_t = {cell: self.counts[(cell, "same", 5, "draw")]["t"] for cell in self.evaluated}
        for row in rows:
            what = f"shuffles.jsonl, version {row['version']}"
            need_keys(row, ("version", "d1", "d2", "t"), what)
            t = row["t"]
            if (
                not isinstance(t, dict)
                or list(t) != self.evaluated
                or any(not is_int(v) for v in t.values())
            ):
                refuse(f"{what}: `t` does not hold the evaluated cells")
            for test, key in (("D1", "d1"), ("D2", "d2")):
                value = need_fraction(row[key], f"{what}: `{key}`")
                if value < 0 or (value > 0 and not self.drift_series[test]):
                    refuse(f"{what}: `{key}` does not fit the series of drift.jsonl")
                at_least[test] += value >= self.drift_sum[test]
            for n in SIZES:
                cells = self.cells_of(n)
                at_least[n] += sum(t[c] for c in cells) >= sum(real_t[c] for c in cells)
            for cell in self.evaluated:
                at_least[cell] += t[cell] >= real_t[cell]
        checks: list[tuple[tuple[Any, ...], Any]] = [
            *[(("V2", n), n) for n in SIZES if self.cells_of(n)],
            *[((test,), test) for test in ("D1", "D2") if self.drift_series[test]],
            *[(("V2-cell", cell), cell) for cell in self.evaluated],
        ]
        for key, counter in checks:
            if self.summary[key]["p_numerator"] != 1 + at_least[counter]:
                refuse(
                    f"summary.jsonl, {' '.join(map(str, key))}: `p_numerator` is not the count"
                    " of shuffles.jsonl"
                )

    # campaigns.jsonl
    def check_campaigns(self) -> None:
        """Every line has the registered fields, and the lines follow counts.jsonl: for each
        of its lines, in order, that many campaigns with the indices 0, 1, 2 and so on."""
        rows = self.files["campaigns"]
        want = sum(line["campaigns"] for line in self.counts.values())
        if len(rows) != want:
            refuse(f"campaigns.jsonl has {len(rows)} lines; counts.jsonl counts {want} campaigns")
        at = 0
        for (cell, comparison, k, kind), line in self.counts.items():
            for index in range(line["campaigns"]):
                row = rows[at]
                at += 1
                what = f"campaigns.jsonl line {at}"
                need_keys(row, KEYS_CAMPAIGN, what)
                head = [row[key] for key in ("cell", "comparison", "k", "kind", "index")]
                if canonical(head) != canonical([cell, comparison, k, kind, index]):
                    refuse(f"{what} is not the campaign that counts.jsonl has at this place")
                rounds = row["rounds"]
                if (
                    not isinstance(rounds, list)
                    or len(rounds) != k
                    or any(not is_int(r) or not 1 <= r <= len(LABELS) for r in rounds)
                    or rounds != sorted(set(rounds))
                ):
                    refuse(f"{what}: `rounds` is not {k} label numbers in round order")
                need_int(row, "lo", what)
                need_int(row, "hi", what)
                if not 1 <= need_count(row, "used", what) <= k or row["verdict"] not in VERDICTS:
                    refuse(f"{what}: the verdict or `used` is not a registered value")
                others = row["others"]
                if not isinstance(others, str) or not re.fullmatch(r"[BPI]{8}", others):
                    refuse(f"{what}: `others` is not eight letters `B`, `P` or `I`")


# --- the page -------------------------------------------------------------------------------


ROUNDING = (
    "Numbers are rounded by exact arithmetic, a tie going away from zero: shares in percent,"
    " sums and means of variance ratios and forecast errors to two decimals, and `p` to three."
    " The sizes of a shift are rounded down to hundredths of a point, as part 2 registers them."
    " The tables of the last section come from another program, which prints some shares and"
    " the forecast errors with one decimal; a figure there can differ from this page in its"
    " last digit."
)


def outcome_met(value: bool | None) -> str:
    return "not judged" if value is None else "met" if value else "**not met**"


def outcome_flag(value: bool | None) -> str:
    if value is None:
        return "not judged"
    return "**flagged (not met)**" if value else "not flagged (met)"


def plain(outcome: str) -> str:
    return outcome.replace("**", "")


def shares(row: dict[str, Any]) -> str:
    d = row["draws"]
    return (
        f"claims more: {row['claims_more']} of {d} ({pct2(row['claims_more'], d)}); "
        f"claims less: {row['claims_less']} of {d} ({pct2(row['claims_less'], d)})"
    )


def why_no_share(count: Count, n: int, comparison: str) -> str:
    """Why a V1 or V3 line has nothing to count."""
    if not count.cells_of(n):
        return f"no cell of {n} tasks was evaluated"
    return (
        f"`{comparison}` was skipped in every evaluated cell of {n} tasks (planting it would"
        " need to flip more than half of the passes of `base-2`)"
    )


def u1_numbers(count: Count, split: str) -> dict[str, Any]:
    """The numbers of a U1 sentence, computed as report.py computes them."""
    judged = count.forecast[split]
    studies = count.scale["reference_studies"]
    errors = sorted(f["error_points"] for f in judged)
    small = [f["error_points"] for f in judged if 100 * f["p_numerator"] <= studies + 1]
    return {
        "judged": len(judged),
        "written": count.forecast_lines[split],
        "errors": errors,
        "small": small,
    }


def collection_scope(count: Count, facts: dict[str, Any]) -> str:
    """The registered closing of the headline paragraph, with what was in fact evaluated."""
    providers = sorted({PROVIDER[cell[:2]] for cell in count.evaluated})
    models = sorted(
        {
            model
            for config, _, model, _ in CONFIGS
            if any(config.startswith(cell + "-") for cell in count.evaluated)
        }
    )
    start, end = facts["collection_start_utc"], facts["collection_end_utc"]
    span = minutes_of(end) - minutes_of(start)
    length = f"{span // 60} h {span % 60:02d} min"
    if 15 * 60 <= span <= 17 * 60:
        hours = "one span of about 16 hours"
    else:
        hours = f"one span of {length}, where about 16 hours were registered"
    scope = (
        f"{number_word(len(providers), 'provider')}, {number_word(len(models), 'model')}, {hours}"
    )
    times = (
        f" The rounds ran from {start} to {end}, which is {length}; the two times are from the"
        " runner's state file and are not registered numbers."
    )
    subject = "These numbers speak" if count.headline == "not judged" else "The sentence speaks"
    if len(count.evaluated) == len(CELLS):
        return f"{subject} of this collection: {scope}.{times}"
    verb = "was" if len(count.evaluated) == 1 else "were"
    return (
        f"{subject} of this collection, in which {len(count.evaluated)} of the four cells"
        f" {verb} evaluated: {scope}.{times}"
    )


def not_done_lines(facts: dict[str, Any]) -> list[str]:
    """One line per run of consecutive rounds with the same state and reason."""
    groups: list[list[dict[str, str]]] = []
    for entry in facts["rounds_not_done"]:
        last = groups[-1][-1] if groups else None
        if (
            last
            and (last["state"], last["reason"]) == (entry["state"], entry["reason"])
            and int(last["round"][6:]) + 1 == int(entry["round"][6:])
        ):
            groups[-1].append(entry)
        else:
            groups.append([entry])
    lines = []
    for group in groups:
        first, last = group[0]["round"], group[-1]["round"]
        name = f"`{first}`" if first == last else f"`{first}` to `{last}`"
        lines.append(f"- {name}: {group[0]['state']}. Reason given: {group[0]['reason']}")
    return lines


def scale_notice(count: Count) -> list[str]:
    scale = count.scale
    versions, studies = scale["versions"], scale["reference_studies"]
    cannot = []
    if 40 > versions + 1:
        cannot.append("V2 cannot be flagged")
    if 20 > versions + 1:
        cannot.append("D1 and D2 cannot be flagged")
    if 100 > studies + 1:
        cannot.append("no comparison of U1 can have `p ≤ 0.01`")
    text = (
        "> **This is not the registered count.** These outputs were written at another scale:"
        f" {versions} shuffled versions, {studies} reference studies and forecasts of"
        f" {scale['forecast_campaigns']} campaigns. The registered count uses 199, 199 and"
        " 1,000. Part 2 keeps the other scale for tests on made-up records. Nothing on this page"
        " is a result of the study."
        f" At this scale the smallest `p` is 1/{versions + 1} against shuffled versions and"
        f" 1/{studies + 1} against reference studies"
    )
    text += f", so {join_words(cannot)}." if cannot else "."
    return [text]


def headline_block(count: Count, facts: dict[str, Any], source: str = "") -> list[str]:
    """The headline paragraph and the line of outcomes. `source` is empty when one result is
    shown; when two are shown it says which programs wrote this one."""
    s = count.summary
    out: list[str] = []
    if count.headline == "not judged":
        missing = [str(n) for n in SIZES if s[("V1", n)]["met"] is None]
        lead = (
            "**The headline is not judged.** The registration writes `not judged` in place of the"
            " headline sentence unless both V1 lines were judged. Here V1 was not judged at"
            f" {' and at '.join(missing)} tasks, because no cell of that size has the registered"
            f" minimum of {MIN_ROUNDS} complete rounds."
        )
        note = (
            "The registration asks for the numbers of V1 and V3 and for V2, D1 and D2 with their"
            " `p` in the paragraph of the headline. They are given above as far as they were"
            " judged."
        )
    else:
        lead = f"**{count.headline}**"
        note = (
            "The sentence in bold in the paragraph above is the headline sentence fixed in the"
            " registration, as the counting programs wrote it into `summary.jsonl`."
            " It rests on V1. A fixed sentence is added to it for each of V1-blocks, V2 or D2, D1"
            " and U1 that failed. V3 is reported beside it and is not part of it. The rest of"
            " the paragraph is what the registration asks for beside the sentence."
        )

    def pair(row: dict[str, Any]) -> str:
        d = row["draws"]
        return (
            f"{row['claims_more']} of {d} draws ({pct2(row['claims_more'], d)}) claimed a loss"
            f" above the true one and {row['claims_less']} of {d}"
            f" ({pct2(row['claims_less'], d)}) claimed one below it"
        )

    v1 = []
    for n in SIZES:
        row = s[("V1", n)]
        v1.append(f"at {n} tasks, " + ("not judged" if row["met"] is None else pair(row)))
    v3 = []
    for n in SIZES:
        parts = []
        for loss in LOSSES:
            row = s[("V3", n, f"planted-{loss}")]
            if row["met"] is None:
                parts.append(f"a planted loss of {loss} points: not judged")
            else:
                d = row["draws"]
                parts.append(
                    f"a planted loss of {loss} points: {row['claims_more']} above and"
                    f" {row['claims_less']} below, of {d}"
                    f" ({pct2(row['claims_more'], d)}, {pct2(row['claims_less'], d)})"
                )
        v3.append(f"at {n} tasks, " + "; ".join(parts))

    def p_of(row: dict[str, Any]) -> str:
        return (
            "not judged"
            if row["flag"] is None
            else p_text(row["p_numerator"], row["p_denominator"])
        )

    numbers = (
        "V1, two identical configurations, the true loss being zero: "
        + "; ".join(v1)
        + ". The bound is 2.5% on each side. "
        "V3, planted losses, counted as draws that claimed a loss above the planted one and"
        " draws that claimed one below it: " + ". And ".join(v3) + ". "
        f"V2: {p_of(s[('V2', 96)])} at 96 tasks and {p_of(s[('V2', 500)])} at 500 tasks."
        f" D1: {p_of(s[('D1',)])}. D2: {p_of(s[('D2',)])}. "
    )
    if count.evaluated:
        numbers += collection_scope(count, facts)
    else:
        numbers += "No cell was evaluated, so no sentence speaks of this collection."
    out.append(f"{source}{lead} {numbers}")
    out.append(note)

    v3_rows = [s[("V3", n, f"planted-{loss}")] for n in SIZES for loss in LOSSES]
    v3_text = (
        f"V3: {sum(r['met'] is True for r in v3_rows)} of 6 lines met,"
        f" {sum(r['met'] is False for r in v3_rows)} not met,"
        f" {sum(r['met'] is None for r in v3_rows)} not judged"
    )
    failed = [f"{r['comparison']} at {r['n']} tasks" for r in v3_rows if r["met"] is False]
    if failed:
        v3_text += f" (not met: {join_words(failed)})"
    out.append(
        "**"
        + " ".join(
            [
                (
                    f"V1: {plain(outcome_met(s[('V1', 96)]['met']))} at 96 tasks,"
                    f" {plain(outcome_met(s[('V1', 500)]['met']))} at 500 tasks."
                ),
                f"V1-blocks: {plain(outcome_met(s[('V1-blocks',)]['met']))}.",
                (
                    f"V2: {plain(outcome_flag(s[('V2', 96)]['flag']))} at 96 tasks,"
                    f" {plain(outcome_flag(s[('V2', 500)]['flag']))} at 500 tasks."
                ),
                v3_text + ".",
                f"D1: {plain(outcome_flag(s[('D1',)]['flag']))}.",
                f"D2: {plain(outcome_flag(s[('D2',)]['flag']))}.",
                f"U1: {plain(outcome_met(s[('U1',)]['met']))}.",
            ]
        )
        + "**"
    )
    out.append(
        "These are the registration's words. Part 1 promised every criterion as met, not met or"
        " not judged. For V2, D1 and D2 part 2 says that flagged is not met. A criterion with"
        " nothing to count is not judged. The size of the shift, V2 for one cell and U1 by odd"
        " and even rounds have no bar and are reported as measured."
    )
    return out


def cell_section(count: Count) -> list[str]:
    out = ["## Two identical configurations, cell by cell"]
    if not count.evaluated:
        out.append("No cell was evaluated, so there is no class A count to give.")
        return out
    out.append(
        "Class A compares `base-1` with `base-2`, which are identical, so the true loss is zero"
        " and every claim below is a wrong statement. Draws and blocks are campaigns of 5"
        " rounds."
    )
    rows = []
    named = []
    for cell in count.evaluated:
        draw = count.counts[(cell, "same", 5, "draw")]
        block = count.counts[(cell, "same", 5, "block")]
        rows.append(
            [
                f"`{cell}`",
                SIZE[cell],
                f"{draw['claims_more']} of {draw['campaigns']}",
                f"{draw['claims_less']} of {draw['campaigns']}",
                f"{block['claims_more']} of {block['campaigns']}",
                f"{block['claims_less']} of {block['campaigns']}",
            ]
        )
        if max(draw["claims_more"], draw["claims_less"]) > 5:
            named.append(
                f"In the cell {cell}, {draw['claims_more']} of 200 draws claimed more and"
                f" {draw['claims_less']} claimed less."
            )
    out.append(
        table(
            [
                "Cell",
                "Tasks",
                "Draws that claimed more",
                "Draws that claimed less",
                "Blocks that claimed more",
                "Blocks that claimed less",
            ],
            rows,
        )
    )
    lead = (
        "The registration names, in a sentence of its own, each cell with more than 5 of its 200"
        " draws on one side, because pooling by size can hide one such cell. More than 5 of 200"
        " is more than 2.5% in that cell alone. The registration sets no bar for one cell."
    )
    if named:
        out.append(lead + " " + " ".join(named))
    else:
        out.append(lead + " No cell had more than 5 of its 200 draws on one side.")
    return out


def page_program_bullet(facts: dict[str, Any]) -> str:
    commit = facts["page_program_commit"]
    common = (
        " It chooses every sentence from the count's output files and from a short file of facts"
        " entered by hand. It was written after part 2 was pushed. It is not among the"
        " registration's frozen files, and no second program checks it."
    )
    if facts["page_program_before_count"]:
        return (
            "**The wording of this page was fixed before the count.** The page is the unchanged"
            " output of a program, `result_page.py`. The orchestrator states that the program"
            f" was pushed at commit `{commit[:7]}` before the count was run; the section on data"
            " gives the full id and the program's SHA-256, so this can be checked." + common
        )
    return (
        "**The wording of this page was not fixed in public before the count.** The page is the"
        " unchanged output of a program, `result_page.py`. The program was first pushed at"
        f" commit `{commit[:7]}`, which was not before the count was run. The orchestrator's"
        " entries under the deviations say why." + common
    )


def read_first(count: Count, facts: dict[str, Any]) -> list[str]:
    out = ["## Read this first"]
    bullets = [
        (
            "**This is a new collection, not a count on records that other people published.**"
            " Gate-0 and Gate-1 replayed published reruns. Here a round runs 15 configurations once"
            " each, on two hosted providers, with 96 agent tasks or 500 tool-calling tasks per run."
            f" {facts['rounds_done']} of the 48 registered rounds are in the `done` list of the"
            " collection."
        ),
        (
            "**The collection rules and the analysis were fixed before any outcome of a study round"
            " was opened.** Part 1, the collection, is commit"
            f" `{PART_1_COMMIT[:7]}`. The remote held it at 14:11 UTC on 10 December 2026, before"
            " the first study round. Part 2, the analysis with both counting programs, is commit"
            f" `{PART_2_COMMIT[:7]}`. The remote held it at 17:04 UTC the same day. At that time 9"
            " of the 48 rounds"
            " were finished, and no row file and no raw log of a study round had been opened"
            " ([receipts](gate-2/RECEIPT.md)). The orchestrator is an AI agent working for the"
            " maintainer."
        ),
        page_program_bullet(facts),
    ]
    if count.evaluated:
        not_evaluated = [name for name, _ in CELLS if name not in count.evaluated]
        text = f"**Cells that count.** Evaluated: {code_list(count.evaluated)}."
        if not_evaluated:
            text += (
                f" Not evaluated: {code_list(not_evaluated)}, with fewer than the registered"
                f" minimum of {MIN_ROUNDS} complete rounds. Nothing is counted for a cell that is"
                " not evaluated."
            )
        bullets.append(text)
    else:
        bullets.append(
            "**No cell was evaluated.** No cell has the registered minimum of"
            f" {MIN_ROUNDS} complete rounds. Every criterion is not judged."
        )
    bullets += [
        (
            "**Two programs counted separately.** The second was written from part 2 alone, by"
            " another agent, without sight of the first. They wrote the same nine files, byte for"
            " byte. In six places the second program was later changed by an agent that could read"
            " both; part 2 lists them."
        ),
        (
            "**A criterion that failed is called not met.** Nothing on this page weighs one"
            " criterion against another. The registration fixes no overall verdict beyond the"
            " headline sentence."
        ),
        (
            "**Numbers that the nine output files do not hold are marked as not registered.** They"
            " are the times of the collection, the reasons for rounds that were not done, the spend"
            " and the facts about the count itself. The orchestrator entered them by hand."
        ),
    ]
    out.append("\n".join(f"- {b}" for b in bullets))
    return out


WORDS = """## Words used

- **ARCI**: the tool under test. It compares an old and a new version of an agent on the same tasks.
- **Configuration**: one agent setup: a model, a prompt and its settings.
- **Run, round**: a run is one pass of one configuration over every task of a suite. A round is one run of every configuration.
- **Cell**: a provider and a suite. The four cells are `an-agent` and `oa-agent` (96 tasks) and `an-tool` and `oa-tool` (500 tasks).
- **Void**: a task run with no single row saying `pass` or `fail`, whatever the reason.
- **Complete round**: a round that counts for a cell. It is in the `done` list, every configuration of the cell has its two files, each run ended with status `success` and reported its own model name, no task id is foreign, and each run has at most 2% void tasks. A cell with fewer than 30 complete rounds is **not evaluated**.
- **Point**: one hundredth of a pass rate.
- **Pair**: one task in the old and in the new run of one round. It is a **minus** pair if the old run passed and the new one failed, a **plus** pair if the old failed and the new passed, void if either outcome is void, and a zero pair otherwise.
- **Comparison**: an old and a new configuration of one cell. **Class A** compares two identical configurations, so the true loss is zero. **Class B** is class A with a planted loss of 2, 5 or 10 points: passes of the new run, chosen by a fixed hash, are turned into fails. **Class C** compares two different configurations, and the true loss is not known.
- **Campaign**: a comparison on 3, 5 or 10 of the cell's complete rounds, taken in round order. A **block** is a campaign on consecutive complete rounds; blocks share no round. A **draw** is one of 200 campaigns on rounds chosen by a fixed hash; draws reuse rounds and are not independent of each other. Every criterion is judged on campaigns of 5 rounds.
- **The rule under test**: the released code of ARCI's interval rule, at commit `975ac44`, called as it is. After each round of a campaign it states that the loss is above a lower limit (`lo`) and below an upper limit (`hi`). The programs count both limits in half points. **The proof** (design record 0030) says that, for tasks that vary independently within a round, each limit is wrong with probability at most 2.5%, however many rounds are looked at.
- **Wrong statement**: **claims more** is a lower limit at or above the true loss. **Claims less** is an upper limit at or below the true loss. A limit equal to the true loss counts as wrong.
- **Verdict**: the first round at which the lower limit is at or above 2 points, or the upper limit is at or below 5 points, decides: BLOCK in the first case, otherwise PASS. If no round of the campaign decides, the verdict is INCONCLUSIVE.
- **Gate**: a rule that turns a campaign into one of the three verdicts. The rule under test is one gate, `arci_interval`. Eight simpler gates are counted beside it on the same campaigns; part 2 defines them. Three of them are named on this page as Gate-1's result page named them: `tost` is the paired test at one look, `tost_bonf` the paired test after every round, corrected, and `run_t` the t test on run scores at one look.
- **Series**: the numbers that D1 or D2 looks at over a cell's complete rounds. For D1 a series is the run totals of one configuration, that is its passes in each run. For D2 it is, for the `same` comparison of one cell, the plus pairs less the minus pairs of each round.
- **Shuffled version**: a copy of a cell's records in which each task's outcomes are moved between the complete rounds by a fixed hash. A task keeps its pass count and its pairing between configurations. Anything that moved a whole run or a whole round together is destroyed. A `p` against shuffled versions is 1 plus the number of versions at least as extreme as the real records, over 1 plus the number of versions.
- **Planning model**: every pair of a comparison is a loss with one fixed probability and a gain with another, independently. U1 tests forecasts made with it.
- **Shift**: a move of the pass rate shared by all tasks of one run.
- **Met, not met, not judged**: the registration's three outcomes. For V2, D1 and D2, **flagged** is not met."""


def what_was_run(count: Count, facts: dict[str, Any]) -> list[str]:
    out = ["## What was run"]
    out.append(
        "Inspect AI 0.3.297 and `inspect_evals` 0.30.0. The `agent` suite is 96 benign user tasks"
        " of `inspect_evals/agentdojo`; the agent calls tools in a loop. The `tool` suite is a"
        " fixed subset of 500 tasks of `inspect_evals/bfcl`; one model answer per task. Both"
        " graders are programs. No model grades anything. No seed is set and no sampling setting"
        " is changed. The model names are study data, copied from part 1."
    )
    out.append(
        table(
            ["Configuration", "Suite", "Model", "Difference from the base"],
            [[f"`{c}`", suite, f"`{model}`", diff] for c, suite, model, diff in CONFIGS],
        )
    )
    out.append(
        "Each cell has the class A comparison `same` (old `base-1`, new `base-2`), the class B"
        " comparisons `planted-2`, `planted-5` and `planted-10` on the same two runs, and these"
        " class C comparisons: "
        + "; ".join(
            f"`{cell}` `{name}` (old `{old}`, new `{new}`)" for cell, name, old, new in CLASS_C
        )
        + "."
    )
    out.append("### Rounds that count")
    rows = []
    for cell, n in CELLS:
        info = count.rounds[cell]
        reasons: dict[str, int] = {}
        for entry in info["left_out"]:
            word = entry["reason"].split(": ", 1)[-1]
            reasons[word] = reasons.get(word, 0) + 1
        rows.append(
            [
                f"`{cell}`",
                n,
                info["M"],
                info["first_half"],
                info["second_half"],
                info["odd"],
                info["even"],
                "yes" if info["evaluated"] else "**no**",
                "; ".join(f"{word}: {k}" for word, k in reasons.items()) or "none",
            ]
        )
    out.append(
        table(
            [
                "Cell",
                "Tasks",
                "Complete rounds",
                "First half",
                "Second half",
                "Odd",
                "Even",
                "Evaluated",
                "Rounds left out, by registered reason",
            ],
            rows,
        )
    )
    for cell, _ in CELLS:
        info = count.rounds[cell]
        if not info["evaluated"]:
            out.append(
                f"The cell `{cell}` has {info['M']} complete rounds. That is below the registered"
                f" minimum of {MIN_ROUNDS}, so it is not evaluated. It appears in `rounds.jsonl`"
                " and `runs.jsonl` and nowhere else."
            )
            continue
        if min(info["first_half"], info["second_half"]) < MIN_HALF:
            out.append(
                f"The cell `{cell}` has fewer than {MIN_HALF} complete rounds in one half, so U1"
                " does not judge its comparisons."
            )
        if min(info["odd"], info["even"]) < MIN_HALF:
            out.append(
                f"The cell `{cell}` has fewer than {MIN_HALF} odd or fewer than {MIN_HALF} even"
                " complete rounds, so U1 by odd and even rounds does not judge its comparisons."
            )
    out.append(
        "The first half is the complete rounds among `round-01` to `round-24`, the second half"
        " those among `round-25` to `round-48`. The table in the last section lists every round"
        " left out, with its reason."
    )
    done = len(LABELS) - len(count.not_done)
    text = (
        f"{done} of the 48 rounds are in the `done` list of the last pushed `state.json`;"
        f" `rounds.jsonl` marks the other {len(count.not_done)} as `not done`."
    )
    if count.not_done:
        text += (
            " The lines below say what happened to each. The orchestrator entered them by hand"
            " from the runner's log and its state file. They are not registered."
        )
        out.append(text)
        out.append("\n".join(not_done_lines(facts)))
    else:
        out.append(text)
    return out


def criteria_table(count: Count) -> list[str]:
    s = count.summary
    rows: list[list[str]] = []
    share_bar = "claims more at most 2.5% of the pooled draws, and claims less at most 2.5%"
    for n in SIZES:
        row = s[("V1", n)]
        rows.append(
            [
                f"V1, {n} tasks",
                f"class A, draws, pooled by size: {share_bar}",
                shares(row) if row["met"] is not None else why_no_share(count, n, "same"),
                outcome_met(row["met"]),
            ]
        )
    row = s[("V1-blocks",)]
    rows.append(
        [
            "V1-blocks",
            (
                "class A, separate blocks, all evaluated cells: claims more and claims less each"
                " below the bar that the number of blocks gives"
            ),
            f"claims more: {row['claims_more']}; claims less: {row['claims_less']}; of"
            f" {row['blocks']} blocks; bar {row['bar']}"
            if row["met"] is not None
            else "no cell was evaluated",
            outcome_met(row["met"]),
        ]
    )
    for n in SIZES:
        row = s[("V2", n)]
        rows.append(
            [
                f"V2, {n} tasks",
                (
                    "class A, draws, pooled by size, against shuffled versions: flagged when"
                    " `p ≤ 0.025`"
                ),
                f"{p_text(row['p_numerator'], row['p_denominator'])}; statistic"
                f" {row['statistic']} half points"
                if row["flag"] is not None
                else f"no cell of {n} tasks was evaluated",
                outcome_flag(row["flag"]),
            ]
        )
    rows.append(
        [
            "V2, one cell",
            "none; the registration calls it descriptive",
            "; ".join(
                f"`{cell}` `p` = {s[('V2-cell', cell)]['p_numerator']}/"
                f"{s[('V2-cell', cell)]['p_denominator']}"
                for cell in count.evaluated
            )
            or "no cell was evaluated",
            "no bar; reported as measured",
        ]
    )
    for n in SIZES:
        for loss in LOSSES:
            comparison = f"planted-{loss}"
            row = s[("V3", n, comparison)]
            rows.append(
                [
                    f"V3, {comparison}, {n} tasks",
                    f"class B, draws, pooled by size, true loss {loss} points: {share_bar}",
                    shares(row) if row["met"] is not None else why_no_share(count, n, comparison),
                    outcome_met(row["met"]),
                ]
            )
    for test, what in (
        ("D1", "the run totals of every configuration, one series each"),
        ("D2", "plus pairs less minus pairs of `same`, round by round, one series per cell"),
    ):
        row = s[(test,)]
        rows.append(
            [
                test,
                f"{what}, against shuffled versions: flagged when `p ≤ 0.05`",
                f"{p_text(row['p_numerator'], row['p_denominator'])}; mean variance ratio"
                f" {dec(count.drift_sum[test] / count.drift_series[test], 2)} over"
                f" {count.drift_series[test]} series"
                if row["flag"] is not None
                else "no series to count",
                outcome_flag(row["flag"]),
            ]
        )
    big = [d for d in count.drift if SIZE[d["cell"]] == 500]
    small = [d for d in count.drift if SIZE[d["cell"]] == 96]
    if count.drift:
        open_ = sum(d["one_point_not_excluded"] for d in big)
        measured = (
            f"500 tasks: a shift of 1 point is not excluded in {open_} of {len(big)} series and"
            f" excluded in {len(big) - open_}; 96 tasks: {len(small)} series, not read as a"
            " finding"
        )
    else:
        measured = "no series: no cell was evaluated"
    rows.append(
        [
            "Size of the shift",
            "none",
            measured,
            "no bar; reported as measured",
        ]
    )
    row = s[("U1",)]
    rows.append(
        [
            "U1",
            (
                "forecast from the first half against the second half: fewer than three judged"
                " comparisons with `p ≤ 0.01`"
            ),
            f"{row['p_at_most_1_in_100']} of {row['comparisons']} judged comparisons with"
            " `p ≤ 0.01`"
            if row["met"] is not None
            else "no comparison was judged",
            outcome_met(row["met"]),
        ]
    )
    row = s[("U1-odd-even",)]
    rows.append(
        [
            "U1 by odd and even rounds",
            "none; descriptive, it decides nothing",
            f"{row['p_at_most_1_in_100']} of {row['comparisons']} judged comparisons with"
            " `p ≤ 0.01`"
            if row["met"] is not None
            else "no comparison was judged",
            "no bar; reported as measured (computed as U1 is: " + outcome_met(row["met"]) + ")",
        ]
    )
    return [
        "## Every registered criterion",
        "Every criterion is judged on campaigns of 5 rounds. The rows are in the order of part 2."
        ' "Claims more" and "claims less" are the two kinds of wrong statement. ' + ROUNDING,
        table(["Criterion", "Registered bar", "Measured", "Outcome"], rows),
    ]


def adds_to_headline(count: Count, outcome: str, sentence: str) -> str:
    """What a failed criterion does to the headline. Part 2 adds its sentences to a judged
    headline only: unless both V1 lines were judged, the headline is the string `not judged`."""
    if count.headline == "not judged":
        return (
            f" For {outcome} the registration would add a sentence to the headline; the headline"
            " is not judged here, so nothing is added."
        )
    if sentence not in count.headline:
        raise AssertionError("the headline lacks a sentence that the rows require")
    return f' For {outcome} the registration adds to the headline: "{sentence}"'


def one_by_one(count: Count) -> list[str]:
    s = count.summary
    scale = count.scale
    out = [
        "## The criteria one by one",
        (
            "Each paragraph is fixed wording for the outcome that the summary rows give. Where the"
            " registration says how an outcome is to be read, its reading is used."
        ),
    ]

    # V1
    for n in SIZES:
        row = s[("V1", n)]
        if row["met"] is None:
            out.append(
                f"**V1, {n} tasks: not judged.** No cell of {n} tasks was evaluated. A cell is"
                f" evaluated when it has at least {MIN_ROUNDS} complete rounds."
            )
            continue
        d, more, less = row["draws"], row["claims_more"], row["claims_less"]
        text = (
            f"**V1, {n} tasks: {plain(outcome_met(row['met']))}.** Two identical configurations,"
            f" draws of 5 rounds, pooled over {code_list(row['cells'])}. {more} of {d} draws"
            f" ({pct2(more, d)}) claimed a loss above the true one, which is zero, and {less} of"
            f" {d} ({pct2(less, d)}) claimed one below it. The bar is at most 2.5% on each side."
        )
        over = [40 * more > d, 40 * less > d]
        if over == [True, True]:
            text += " Both shares are above 2.5%."
        elif over[0]:
            text += " The share that claimed more is above 2.5%."
        elif over[1]:
            text += " The share that claimed less is above 2.5%."
        else:
            text += " Neither share is above 2.5%."
        text += (
            " This compares an estimate with the bound the proof gives. It is not a test with a"
            " known error rate, because draws share rounds."
        )
        if row["met"]:
            text += (
                " The registration says of this outcome: a clean V1 is the expected result if"
                " tasks are independent, so it does not show much by itself; and a count from 1"
                " to 10 of 400 does not show that the true share is under 2.5%."
            )
        out.append(text)

    # V1-blocks
    row = s[("V1-blocks",)]
    if row["met"] is None:
        out.append("**V1-blocks: not judged.** No cell was evaluated, so there is no block.")
    else:
        text = (
            f"**V1-blocks: {plain(outcome_met(row['met']))}.** Two identical configurations,"
            f" separate blocks of 5 rounds, all evaluated cells together: {row['blocks']} blocks."
            f" {row['claims_more']} claimed more and {row['claims_less']} claimed less. The bar"
            f" is {row['bar']}: the criterion is met when each count is below {row['bar']}. The"
            " bar is the smallest count that a binomial count of that many blocks, at 1/40 per"
            " block, reaches with probability at most 1/50. Two cells of one provider share an"
            " API key and run at the same time, so the 1/50 is approximate. This criterion sees"
            " only a gross failure."
        )
        if row["met"]:
            text += " Met is not evidence that the bound holds."
        else:
            text += (
                " The registration reads this outcome so: not met is strong evidence that the"
                " bound does not hold." + adds_to_headline(count, "this outcome", HEAD_BLOCKS)
            )
        out.append(text)

    # V2
    for n in SIZES:
        row = s[("V2", n)]
        if row["flag"] is None:
            out.append(f"**V2, {n} tasks: not judged.** No cell of {n} tasks was evaluated.")
            continue
        num, den = row["p_numerator"], row["p_denominator"]
        text = (
            f"**V2, {n} tasks: {plain(outcome_flag(row['flag']))}.** For each draw the statistic"
            " takes the larger of the lower limit and minus the upper limit, in half points. A"
            " limit that no margin has reached enters as −200 or 200, as the released code"
            " returns it. A draw adds an amount above zero only when it makes a wrong statement,"
            " and the sum is larger when intervals sit closer to, or beyond, a wrong statement."
            f" Summed over the class A draws of {code_list(row['cells'])}, 200 for a cell, it"
            f" is {row['statistic']} half points."
            f" {num - 1} of the {den - 1} shuffled versions gave a sum at least as large, so"
            f" {p_text(num, den)}. A flag needs `p ≤ 0.025` at one size; the two sizes together"
            " keep the 0.05 level."
        )
        if row["flag"]:
            text += (
                ' The registered reading of a flag is: "rounds move the interval toward a wrong'
                ' statement more than independent tasks would".'
                + adds_to_headline(count, "a flag of V2 or D2", HEAD_PAIR)
            )
        else:
            text += " No flag is raised at this size."
        text += (
            " A shift shared by both runs of a round cancels in the pair. V2 and D2 do not look"
            " for it. D1 sees it."
        )
        out.append(text)
    if count.evaluated:
        out.append(
            "**V2, one cell: no bar; reported as measured.** The same `p` for each cell alone: "
            + "; ".join(
                f"`{cell}` {s[('V2-cell', cell)]['p_numerator']}/"
                f"{s[('V2-cell', cell)]['p_denominator']}"
                for cell in count.evaluated
            )
            + ". The registration calls these descriptive. They decide nothing."
        )
    else:
        out.append(
            "**V2, one cell: no bar; reported as measured.** No cell was evaluated, so there is"
            " nothing to report."
        )

    # V3
    v3_rows = [s[("V3", n, f"planted-{loss}")] for n in SIZES for loss in LOSSES]
    text = (
        f"**V3: {sum(r['met'] is True for r in v3_rows)} of 6 lines met,"
        f" {sum(r['met'] is False for r in v3_rows)} not met,"
        f" {sum(r['met'] is None for r in v3_rows)} not judged.** Each line pools the draws of"
        " one planted loss at one size and sets the two shares of wrong statements against 2.5%,"
        " as V1 does."
    )
    for r in v3_rows:
        loss = r["comparison"].split("-")[1]
        if r["met"] is False:
            d = r["draws"]
            text += (
                f" Not met: a planted loss of {loss} points at {r['n']} tasks, pooled over"
                f" {code_list(r['cells'])}. {r['claims_more']} of {d} draws"
                f" ({pct2(r['claims_more'], d)}) claimed a loss above the planted one and"
                f" {r['claims_less']} of {d} ({pct2(r['claims_less'], d)}) claimed one below it."
            )
        elif r["met"] is None:
            text += (
                f" Not judged: a planted loss of {loss} points at {r['n']} tasks:"
                f" {why_no_share(count, r['n'], r['comparison'])}."
            )
    partial = [
        f"`{r['comparison']}` at {r['n']} tasks ({code_list(r['cells'])} only)"
        for r in v3_rows
        if r["met"] is not None and r["cells"] != count.cells_of(r["n"])
    ]
    if partial:
        text += (
            " The registration skips a planted loss in a cell where planting it would need to"
            " flip more than half of the passes of `base-2`. These lines pool fewer cells for"
            f" that reason: {join_words(partial)}."
        )
    text += (
        " V3 is reported beside the headline and is not part of it. Its lines use the same two"
        " base runs as V1, and with twelve counts at least one is above 2.5% in about 6% of"
        " collections even when tasks are independent. V3 tests the rule's arithmetic at a loss"
        " that is not zero. It is not a second set of runs."
    )
    out.append(text)

    # D1, D2
    for test in ("D1", "D2"):
        row = s[(test,)]
        if row["flag"] is None:
            why = (
                "No cell was evaluated, so there is no series."
                if not count.evaluated
                else "In every series of this test the variance that independent tasks would give"
                " is zero, so there is nothing to compare with."
            )
            out.append(f"**{test}: not judged.** {why}")
            continue
        num, den = row["p_numerator"], row["p_denominator"]
        k = count.drift_series[test]
        total = count.drift_sum[test]
        if test == "D1":
            lead = (
                "For each configuration of the evaluated cells, the variance of its run totals is"
                " divided by the variance that independently varying tasks would give."
            )
        else:
            lead = (
                "For the `same` comparison of each evaluated cell, the variance of the round's"
                " plus pairs less its minus pairs is divided by the variance that independently"
                " varying tasks would give. This is the quantity the rule's proof needs to be"
                " free of round effects."
            )
        text = (
            f"**{test}: {plain(outcome_flag(row['flag']))}.** {lead} The sum of these ratios"
            f" over {k} series is {dec(total, 2)}, a mean of {dec(total / k, 2)}."
        )
        if count.drift_left_out[test]:
            text += (
                f" {count.drift_left_out[test]} series in which independent tasks would give no"
                " variance at all are left out of the sum, as registered."
            )
        text += (
            f" {num - 1} of the {den - 1} shuffled versions gave a sum at least as large, so"
            f" {p_text(num, den)}. A flag needs `p ≤ 0.05`."
        )
        if row["flag"] and test == "D1":
            text += (
                ' The registered reading of a flag is: "run totals vary more than independent'
                ' tasks give".' + adds_to_headline(count, "this outcome", HEAD_RUN)
            )
        elif row["flag"]:
            text += adds_to_headline(count, "a flag of V2 or D2", HEAD_PAIR)
        else:
            text += " No flag is raised."
        out.append(text)

    # the size of the shift
    big = [d for d in count.drift if SIZE[d["cell"]] == 500]
    small = [d for d in count.drift if SIZE[d["cell"]] == 96]
    text = "**Size of the shift: no bar; reported as measured.**"
    if not count.drift:
        text += " No cell was evaluated, so there is no series."
    else:
        text += (
            " For each series of D1 and D2 the registration estimates the standard deviation of"
            " a shift shared by a whole run, with a 90% upper bound. A series whose upper bound"
            ' is above 1 point is reported as "a shift of 1 point is not excluded".'
        )
        if big:
            open_ = [d for d in big if d["one_point_not_excluded"]]
            text += (
                f" At 500 tasks, a shift of 1 point is not excluded in {len(open_)} of"
                f" {len(big)} series and is excluded in {len(big) - len(open_)}. The table below"
                " gives each one."
            )
        else:
            text += " No 500-task cell was evaluated, so no series is read as a finding."
        if small:
            open_small = sum(d["one_point_not_excluded"] for d in small)
            text += (
                f" At 96 tasks there are {len(small)} series, and {open_small} of them carry"
                ' "not excluded". The registration says that at 96 tasks and 48 rounds this'
                " line cannot exclude 1 point: in simulation a series with no shift at all got"
                ' it in 3 to 8 cases of 10. So "excluded" or "not excluded" is read as a'
                " finding only for the 500-task cells. The 96-task estimates are in the tables"
                " of the last section."
            )
        text += (
            " The estimate is above zero in about half of the series that have no shift. The"
            " bound treats the run totals as normal, which is rough. For D2 the shift is that of"
            " the difference of two runs: 1 point there is about 0.7 point per run."
        )
    out.append(text)
    if big:
        out.append(
            table(
                [
                    "Test",
                    "Cell",
                    "Series",
                    "Estimated shift (points, rounded down)",
                    "90% upper bound (points, rounded down)",
                    "A shift of 1 point",
                ],
                [
                    [
                        d["test"],
                        f"`{d['cell']}`",
                        f"`{d['series']}`",
                        points(d["shift_hundredths"]),
                        points(d["upper_hundredths"]),
                        "is not excluded" if d["one_point_not_excluded"] else "is excluded",
                    ]
                    for d in big
                ],
            )
        )

    # U1 and its second split
    for criterion, split in (("U1", "halves"), ("U1-odd-even", "odd-even")):
        row = s[(criterion,)]
        got = u1_numbers(count, split)
        descriptive = criterion == "U1-odd-even"
        name = "U1 by odd and even rounds" if descriptive else "U1"
        if descriptive:
            head = (
                f"**{name}: no bar; reported as measured.** This second split is descriptive. It"
                " decides nothing, and the headline and U1 do not use it. Its summary line"
                " carries the same field as U1, computed the same way; that field reads"
                f" {plain(outcome_met(row['met']))}."
            )
        else:
            head = f"**{name}: {plain(outcome_met(row['met']))}.**"
        if row["met"] is None:
            if not count.evaluated:
                why = "No cell was evaluated."
            elif descriptive:
                why = (
                    "No comparison was judged. A comparison is judged when its cell has at least"
                    f" {MIN_HALF} odd and at least {MIN_HALF} even complete rounds."
                )
            else:
                why = (
                    "No comparison was judged. A comparison is judged when its cell has at least"
                    f" {MIN_HALF} complete rounds in each half."
                )
            out.append(f"{head} {why}")
            continue
        learn, test_on = (
            ("the odd rounds", "200 campaigns on the even rounds")
            if descriptive
            else ("the first half", "200 campaigns on the second half")
        )
        text = (
            f"{head} {got['judged']} of the {got['written']} comparisons of the evaluated cells"
            f" were judged. For each, the planning model was fitted on {learn}, its forecast of"
            f" the three verdict shares was set against {test_on}, and the largest difference"
            f" was ranked against {scale['reference_studies']} simulated studies in which the"
            f" planning model is true. {row['p_at_most_1_in_100']} of {row['comparisons']}"
            " comparisons had `p ≤ 0.01`."
        )
        text += " U1's bar is fewer than three." if descriptive else " The bar is fewer than three."
        text += (
            f" The median forecast error was {dec(median(got['errors']), 2)} percentage points"
            f" and the largest {dec(got['errors'][-1], 2)}."
        )
        if got["small"]:
            text += f" The largest among those with `p ≤ 0.01` was {dec(max(got['small']), 2)}."
        if descriptive:
            text += (
                " This split does not confound the forecast with the hour. It also shares any"
                " slow drift between its two sets. It says whether the planning model fits"
                " interleaved rounds, not whether a forecast holds later, and its `p` has the"
                " same limits as U1's."
            )
        else:
            if row["met"]:
                text += (
                    " The registration reads this outcome so: U1 met means the forecast error"
                    " was not larger than the planning model itself gives from 24 rounds. That"
                    " error is often 10 to 30 percentage points at 96 tasks. It does not mean"
                    " the forecast was close."
                )
            else:
                text += (
                    adds_to_headline(count, "this outcome", HEAD_U1)
                    + " The first half of the rounds is also the earlier part of the span, so a"
                    " forecast that fails may reflect the hour. The split by odd and even rounds"
                    " is reported beside it for that reason."
                )
            text += (
                " This `p` is not exact: the reference uses rates estimated from the first half,"
                " and where a forecast is nearly all one verdict a difference of one or two"
                " percentage points already gets the smallest `p`. In simulated collections in"
                " which the planning model was true, `p ≤ 0.01` came up in 2% to 4% of"
                " comparisons. The bar of three allows for that."
            )
        out.append(text)
    return out


HOW_MANY_OF_THREE = (
    "None of the three gates",
    "One of the three gates",
    "Two of the three gates",
    "All three gates",
)


def no_bar_section(count: Count) -> list[str]:
    out = ["## Registered numbers without a bar"]
    pooled = [
        count.counts[(cell, "planted-5", 5, "draw")]
        for cell in count.cells_of(500)
        if (cell, "planted-5", 5, "draw") in count.counts
    ]
    if pooled:
        blocked = sum(line["gates"]["arci_interval"]["BLOCK"] for line in pooled)
        total = sum(line["campaigns"] for line in pooled)
        out.append(
            f"- **Planted 5-point losses at 500 tasks and 5 rounds.** The rule blocked {blocked}"
            f" of {total} draws ({pct2(blocked, total)}), pooled over"
            f" {code_list([line['cell'] for line in pooled])}. Gate-1 measured 79.75% on replayed"
            " records, against its bar of 80.6%. This share is not a criterion here."
        )
        others = []
        more = 0
        for gate, name in GATE_1_GATES:
            got = sum(line["gates"][gate]["BLOCK"] for line in pooled)
            others.append(f"{name} (`{gate}`) blocked {got} of {total} ({pct2(got, total)})")
            more += got > blocked
        out.append(
            "- **The same losses under three other gates.** In Gate-1 three gates blocked more"
            " planted 5-point losses than the rule's 79.75%: `tost` 92.00%, `run_t` 83.63% and"
            " `tost_bonf` 83.46%. On the same pooled draws here, "
            + join_words(others)
            + f". {HOW_MANY_OF_THREE[more]} blocked more of these draws than the rule did. No"
            " bar is set for this comparison. The tables give each"
            " gate's wrong verdicts beside its blocks."
        )
    else:
        out.append(
            "- **Planted 5-point losses at 500 tasks and 5 rounds.** No 500-task cell has this"
            " comparison, so the share that part 2 sets beside Gate-1's 79.75% is not given."
        )
    if not count.evaluated:
        out.append(
            "- **The other gates and the real changes.** The fourth question, how the rule"
            " compares with simpler ways of judging the same changes, has no criterion. No cell"
            " was evaluated, so the tables of the last section hold no campaign."
        )
        return ["\n".join(out[:1]), "\n".join(out[1:])]
    out.append(
        "- **The other gates.** The fourth question, how the rule compares with simpler ways of"
        " judging the same changes, has no criterion. The tables of the last section show, for"
        " classes A, B and C at 3, 5 and 10 rounds, what the rule and each of eight other gates"
        " decided. For class B they give the share of wrong verdicts: a BLOCK of `planted-2`, a"
        " PASS of `planted-5` or `planted-10`."
    )
    out.append(
        "- **The real changes.** Class C has no known truth. Its tables show what each gate did,"
        ' not which gate was right. The column "against the all-rounds estimate" compares a'
        " verdict with an estimate made from the same rounds the campaigns use, which favours"
        " agreement. It is not an error count. Where that estimate's interval reaches into the"
        " range from 2 to 5 points, nothing is counted for the comparison."
    )
    return ["\n".join(out[:1]), "\n".join(out[1:])]


LIMITS = """## What this result does and does not show

It shows what the registered counts were on this one collection. The limits below hold whatever the outcome. They are taken from the two registration pages.

- **Two providers, four models, two suites and one span of rounds, registered as about 16 hours.** Nothing here says how other models, suites or days behave.
- **Two model names carry no date.** `claude-haiku-5-5` and `gpt-6-luna` had no dated name on their providers' model lists when the study was registered. A provider could change what answers to such a name without changing the name. This study cannot see that.
- **No effect of the hour of the day is identified.** The first half of the rounds is also the earlier part of the span, so a forecast that fails in U1 may reflect the hour. One pass of a day could not separate the hour of the day from a single event in any case.
- **Rounds are 20 minutes apart.** A user's rounds follow each other at once. A shift that lasts a few minutes would be shared by a user's rounds and may not be seen here.
- **One setting differs from the published `agent` task.** Every configuration runs it with `--message-limit 60`, so that a looping agent cannot run without end. A task that hits the limit is graded on the state it left. The tables give, for each configuration, how many task runs were at a limit.
- **The two identical runs of a round are a few minutes apart on one API key.** That is the most favourable case for agreement between them.
- **Identical configurations are the only comparison whose true loss is known without planting it.** It is exactly zero. A planted loss is taken as exactly its nominal size, and the loss realised in one campaign of 5 rounds varies around it, with a standard deviation of about 0.6, 1.0 and 1.4 points at 96 tasks for 2, 5 and 10 points, and about 0.3, 0.4 and 0.6 points at 500 tasks. Real changes have no known right answer.
- **Planted losses are not real regressions.** A planted loss flips passes at random. A real regression concentrates on some tasks. V3 uses the same two runs as V1 and random flips. It is not a second set of runs.
- **Draws share rounds.** The shares in V1 and V3 are estimates from one collection of at most 48 rounds, and their own uncertainty is not computed. The pooled count over 400 draws varies 2.5 to 3.5 times as much as a binomial count.
- **A V1 line is a noisy reading, in both directions.** In the registration's simulations a line at 500 tasks was met in 95% of collections when the true share per side was 0.6%, in 65% at 1.5%, in 38% at 2.45%, in 22% at 3.1% and in 3% at 5.4%. A count from 1 to 10 of 400 does not show that the true share is under 2.5%.
- **What V1 can see depends on the size of the suite.** In the same simulations, with a shift of 1 point per run the true share of wrong statements at 500 tasks was 2.5% per side, right at the bound, and the 500-task line was met in 34% of collections. At 96 tasks the share was 0.4% and the line was met in 99%. With no shift both lines were met in 99.9% of collections, and with a shift of 0.5 point in 98%.
- **V1-blocks sees only a gross failure.** It reached its bar in about half of the simulated collections when the true error rate per block was 10%, and in about one in ten at 5%.
- **V2, D1 and D2 can flag without a shift, and V2 and D2 can miss a small one.** With no shift each was flagged in about 5% of simulated collections. With a shift of 0.5 point per run, D1 was flagged in 100% and D2 in 91%; V2 had `p ≤ 0.05` in 83% on the 500-task cells alone and in 14% on the 96-task cells alone. The registered flag for V2 at one size is `p ≤ 0.025`, which is reached less often; the simulation did not record that level.
- **U1's `p` is not exact, and U1 met does not mean the forecast was close.** With no shift, two or more comparisons had `p ≤ 0.01` in 12 of 120 simulated collections and three or more in 1 of 120. With a shift of 1 point three or more did in 20% of 98, and with a shift of 2 points in 65 of 68.
- **The size of the shift is a rough number.** Its bound treats the run totals as normal. Part 2 says that at 96 tasks and 48 rounds it cannot exclude 1 point.
- **The yardsticks are computed, not observed.** V2, D1 and D2 are ranked against {versions} shuffled versions of the same records, and U1 against {studies} simulated studies per comparison in which the planning model is true. No `p` can be smaller than 1/{versions_1} against shuffled versions or 1/{studies_1} against simulated studies. Part 2 says the simulated numbers are reproducible on the registered build, Python {python} on Linux.
- **The operating numbers quoted on this page come from simulations that are not part of the registered count.** A reviewer made them before part 2 was frozen, on made-up collections with one normal shift of the pass rate per run. They use no study record, and no second program checks them. Real runs may differ in other ways, and these numbers do not cover them.
- **Pilot outcomes are excluded, and one pilot was seen.** Four pilot rounds ran before part 1 was frozen. They are not part of any count. The outcomes of the first were read, task by task, before the registration, and settings were changed after it for reasons that part 1 states. The row files of the other three were not opened before part 2 was pushed. Two three-task smoke runs per suite and provider were also made before the registration. The 12 outcomes of the first were seen; the second printed none. Neither is kept in the repository.
- **Three thresholds were chosen without data.** They are the 2% rule for void tasks, the minimum of 30 complete rounds and the minimum of 10 complete rounds per half.
- **Campaigns with many void pairs are still judged.** A void pair is handled as the released rule handles an errored pair: as a gain on the BLOCK side and as a loss on the PASS side. The released rule also returns ERROR once a campaign has more void pairs than 1% of its pairs, rounded up. That limit is not applied here. `runs.jsonl` gives the void counts of every run.
- **U1 checks the planning model that part 2 states.** The planner being added to ARCI uses the same model, but its code is not what is run here.
- **`an-agent-old` differs from the base in more than the model's age.** The newer model reasons before it answers by default and the older one does not.
- **The second counting program is not independent everywhere.** For six places that part 2 lists, an agent that could read both programs changed the second one to follow the revised page.
- **Three things are not checked twice.** They are the table writer `gate-2/report.py`, the simulations in `gate-2/sim/` and the program that wrote this page. A wrong constant in part 2 would be copied by both counting programs.
- **The raw logs are not published.** They stay on the collecting machine. Each meta file has the SHA-256 of its log. If the machine was replaced, the rows of earlier rounds can no longer be checked against their logs."""


HISTORY = """### Recorded in the registration, before the count

**Changes to the plan the maintainer approved (part 1).** The maintainer approved a plan on 10 December 2026, before the pilots. The orchestrator changed these things after reading the pilots and before any study round. When part 1 was pushed the maintainer had not yet seen the changes.

| | Approved plan | Part 1 |
|---|---|---|
| Rounds | 24 | 48 |
| Time between rounds | 55 minutes | 20 minutes |
| Span | about 22 hours | about 16 hours |
| Minimum for a cell to be evaluated | 16 rounds | 30 complete rounds |
| Limit per run | 30 minutes | 8 minutes |
| Projected collection cost | about 98 USD and 33 USD | about 82 USD and 27 USD (48 rounds at the pilots' cost) |
| Spending limits | hard stops of 160 and 48 USD for the whole study | 145 and 44 USD for the collection. The pilots cost about 7 and 2 USD, and about 5 USD at Anthropic is kept for two later runs of the product. |

**Changes after the pilots (part 1).** Part 1 lists these, and says that none of them depends on an outcome.

- After the first pilot: `an-agent-effort` went from `--effort medium`, which is the provider's default, to `--effort low`. The smaller OpenAI model is called by the dated name its answers reported. `--max-connections` was added to every run, because Anthropic had refused calls for too many concurrent requests. Even rounds reverse the order of the odd round before them. The runner records a run that cannot start, prices an unknown model name as the configuration's model, checks that both keys are present before anything is written, and scans for key values before each push.
- After the second pilot: OpenAI runs use 30 connections, because one run at 10 connections took 423 seconds. Anthropic runs use 10.
- After the third pilot, with no change to any setting that reaches a model: a child process receives a short fixed list of environment names, and the runner stops at its start if a `.env` file exists in its working folder or above it. The limit per run went from 15 to 8 minutes, and no run starts later than 17 minutes after its round's due time. A restart never runs a round whose due time has passed, `collect` refuses to start over an existing collection, and a round or pilot label is never used twice. A push is bounded in time, cannot stop the collection, checks the branch, and recovers when the remote branch has moved ahead. A run that passes its limit is interrupted before it is killed, and Inspect processes do not outlive a stopped runner. The collection limit at Anthropic went from 150 to 145 USD.

**How the runner was started (receipt).** The receipt records the command: `nice -n -5 <study environment>/bin/python gate-2/runner.py collect`, with the keys file named by an environment variable. The runner ran at raised priority, which keeps other work on the machine from slowing the runs.

**Differences between the approved plan and the analysis (part 2).** The approved plan listed six hypotheses. Part 2 keeps them and changes these details.

| Approved plan | Part 2 | Why |
|---|---|---|
| V-a: 3 or more wrong among 16 blocks | V1-blocks: the bar is computed from the number of blocks; 4 for 24 to 41 blocks | There are 48 rounds, not 24, so about 36 blocks |
| V-b: wrong statements over 200 draws against 199 shuffled copies, per suite | V2: the sum of `max(lo, −hi)` in place of the count of wrong statements, pooled by size, per cell as description | Wrong statements are expected to be rare or absent, and a count of zeros cannot be ranked against shuffles |
| (not in the plan) | V1: the share of wrong statements over draws against the 2.5% bound | The direct reading of the proof's promise |
| V-c: bands set by simulation, 2-point and 5-point losses built from the large change | V3: the proof's 2.5% bound; losses of 2, 5 and 10 points planted on the identical pair | A planted loss on identical runs has a known size. A loss built from a real change does not |
| D: estimated shift with a 90% upper bound, reported as "not excluded" above 1 point | D1, D2 and the size of the shift, the same | — |
| U-a: forecast from rounds 1–12 against rounds 13–24, bar from simulated studies | U1: first half against second half, bar from 199 simulated studies per comparison; a second split by odd and even rounds | A reviewer noted that the halves confound the forecast with the hour |
| U-b: descriptive comparison with simpler gates | The tables of `counts.jsonl` | — |
| V-c's bands set by simulation | Dropped. Part 2 gives simulated operating numbers instead | A band per count would need a model of how runs shift, which is what the study measures |
| V-b per suite | V2 is judged per size at `p ≤ 0.025`; per cell it is descriptive | Summing 96-task and 500-task cells halves the power for a small shift |
| The six hypotheses each stand alone | The headline sentence rests on V1; V1-blocks, V2, D1, D2 and U1 add fixed sentences to it; V3 is reported beside it | One sentence must not hide a failed check |
| U-a's bar was not fixed in the plan | Fewer than three comparisons with `p ≤ 0.01` | With two, about 1 collection in 10 failed in simulation with no shift at all |

**Changes of criteria that reviews led to (part 2).** A limit equal to the true loss counts as wrong. The headline rests on V1 and names every failed check. V2 is judged by size. The U1 bar is three. All were decided before any outcome was known. The first two make the study harder to pass. The U1 bar makes it easier, for the reason part 2 gives under U1.

**Part 2 was pushed while the collection was running.** 9 of the 48 rounds were finished. The orchestrator had read, for those rounds, the runner's log and `state.json`: times, return codes, the number of void task runs of each run, cost, and that each round was pushed. No row file and no raw log of a study round had been opened.

**One check of part 2 is stricter than part 1.** A round whose files cannot be read as part 2 describes is left out for the cell (`unreadable`). This can leave out a round that part 1 would keep, never the reverse."""


def limits_section(count: Count, facts: dict[str, Any]) -> list[str]:
    versions, studies = count.scale["versions"], count.scale["reference_studies"]
    out = [
        LIMITS.replace("{versions}", str(versions))
        .replace("{studies}", str(studies))
        .replace("{versions_1}", str(versions + 1))
        .replace("{studies_1}", str(studies + 1))
        .replace("{python}", REGISTERED_PYTHON)
    ]
    if facts["extra_limits"]:
        out.append(
            "**Further limits recorded for this count.** The orchestrator entered them by hand"
            " after the collection.\n\n" + "\n".join(f"- {item}" for item in facts["extra_limits"])
        )
    else:
        out.append("**Further limits recorded for this count.** None recorded.")
    return out


def notices(facts: dict[str, Any], two_results: bool) -> list[str]:
    """What a reader must know before the first number: said at the top, under the date."""
    out = []
    if two_results:
        out.append(
            "> **Two results are shown on this page.** A fault was found in the counting programs"
            " after the freeze and was corrected in both. Part 2 says that the result of the"
            " frozen programs is then shown beside the corrected one. The headline paragraph,"
            " the line of outcomes and the table of every criterion are therefore given twice:"
            " first from the corrected programs, then from the programs as frozen. The rest of"
            " the page's own text is written from the outputs of the corrected programs. Both"
            " sets of tables are at the end. The orchestrator's entries under the deviations say"
            " what the fault was."
        )
    elif not facts["programs_as_frozen"]:
        out.append(
            "> **The counting programs were changed after the freeze.** The orchestrator's"
            " entries under the deviations say what changed."
        )
    if not facts["frozen_files_verified"]:
        out.append(
            "> **The frozen files did not pass their check.** On the checkout of the count, the"
            " check of the frozen files against the two hash lists did not pass. The"
            " orchestrator's entries under the deviations say what differed."
        )
    if facts["python_version"] != REGISTERED_PYTHON:
        out.append(
            f"> **The count did not run on the registered Python.** It ran on Python"
            f" {facts['python_version']}. Part 2 registers Python {REGISTERED_PYTHON} on Linux,"
            " the build of `gate-2/environment.txt`, and says the simulated numbers are"
            " reproducible on that build. The forecasts and reference studies of U1 are simulated."
        )
    if not facts["page_program_before_count"]:
        out.append(
            "> **The wording of this page was not fixed in public before the count.** The program"
            " that wrote it was not pushed before the count was run."
        )
    return out


def found_by_program(count: Count | None, facts: dict[str, Any], two_results: bool) -> list[str]:
    found = []
    if count is not None and not count.registered_scale:
        found.append(
            "The outputs are not at the registered scale. This is not the registered count."
        )
    if facts["python_version"] != REGISTERED_PYTHON:
        found.append(
            f"The count ran on Python {facts['python_version']}. Part 2 names Python"
            f" {REGISTERED_PYTHON} on Linux, the build of `gate-2/environment.txt`, and says the"
            " simulated numbers are reproducible on that build."
        )
    if not facts["frozen_files_verified"]:
        found.append(
            "**The check of the frozen files against the two hash lists did not pass on the"
            " checkout of the count.** The orchestrator's entries above say what differed."
        )
    if not facts["page_program_before_count"]:
        found.append(
            "**The program that wrote this page was not pushed before the count was run.** Its"
            " wording was therefore not fixed in public before the outcome was known."
        )
    if two_results:
        found.append(
            "**The counting programs were corrected after the freeze.** Part 2 says: if a fault"
            " is found in a program after the freeze, it is corrected in both programs, and the"
            " result of the frozen programs is shown beside the corrected one. This page shows"
            " both. The orchestrator's entries above say what the fault was."
        )
    elif not facts["programs_as_frozen"]:
        found.append(
            "**The counting programs were changed after the freeze.** The orchestrator's entries"
            " above say what changed."
        )
    return found


def deviations_section(
    count: Count | None, facts: dict[str, Any], two_results: bool = False
) -> list[str]:
    out = [
        "## Deviations and incidents",
        "### Recorded by the orchestrator for this collection and count",
    ]
    if facts["deviations"]:
        out.append(
            "The orchestrator entered these by hand. They are not checked by any program.\n\n"
            + "\n".join(f"- {item}" for item in facts["deviations"])
        )
    else:
        out.append("None recorded.")
    out.append("### Found by this program in its inputs")
    found = found_by_program(count, facts, two_results)
    out.append("\n".join(f"- {item}" for item in found) if found else "Nothing found.")
    return out


def spend_section(count: Count, facts: dict[str, Any]) -> list[str]:
    spend = facts["spend_usd"]
    rows = []
    for key, short in (("anthropic", "an"), ("openai", "oa")):
        cost = Fraction(count.cost_microusd[short], 10**6)
        if spend[key] + Fraction(1, 200) < cost:
            refuse(
                f"facts: the spend at {key} is below the cost of the runs of complete rounds in"
                " runs.jsonl"
            )
        over = " **This is above the limit.**" if spend[key] > BUDGET_USD[key] else ""
        rows.append(
            [
                PROVIDER[short],
                usd(spend[key]) + " (not registered)" + over,
                BUDGET_USD[key],
                dec(cost, 2),
            ]
        )
    return [
        "## Spend",
        table(
            [
                "Provider",
                "Spent on the collection (USD)",
                "Registered limit for the collection (USD)",
                "Cost of the runs of complete rounds, from `runs.jsonl` (USD, rounded to cents)",
            ],
            rows,
        ),
        (
            "Cost is computed from the token counts in each log at the list prices in"
            " `gate-2/configs.json`. The amounts spent are the runner's own sums, entered by hand"
            " from its state file; they include rounds that do not count. Part 1 gives the cost of"
            " the four pilot rounds as about 7 USD and 2 USD. They are not in this table."
        ),
    ]


def recount_commands(facts: dict[str, Any], identical: bool, two_results: bool) -> str:
    page = facts["paths"]["page_files"]
    if identical:
        again = [
            f"python {page}/result_page.py --out /tmp/out-a --tables /tmp/tables.md \\",
            *(["  --out-frozen /tmp/out-frozen \\"] if two_results else []),
            f"  --report gate-2/report.py --facts {page}/facts.json > /tmp/RESULT-gate-2.md",
        ]
    else:
        again = [f"python {page}/result_page.py --facts {page}/facts.json > /tmp/RESULT-gate-2.md"]
    return "\n".join(
        [
            "```",
            "git fetch origin study/gate-2",
            f"git worktree add --detach gate-2-count {facts['count_commit']}",
            "cd gate-2-count/plan/exec/v2/study",
            "sha256sum -c gate-2/HASHES.sha256",
            "sha256sum -c gate-2/HASHES-part-2.sha256",
            "python gate-2/analyze.py --data gate-2/data --out /tmp/out-a",
            "python gate-2/b/recount.py --data gate-2/data --out /tmp/out-b",
            "for f in rounds runs campaigns counts forecast reference drift shuffles summary; do",
            "  cmp /tmp/out-a/$f.jsonl /tmp/out-b/$f.jsonl",
            "done",
            *(["python gate-2/report.py /tmp/out-a > /tmp/tables.md"] if identical else []),
            "```",
            "",
            (
                "To write this page again, a checkout of the commit that holds this page is needed;"
                " the checkout above is that of the count, which is older. `FETCH_HEAD` is the head"
                " of the branch as fetched above. If the branch has moved on since this page was"
                " pushed, name the commit that holds this page in its place."
            )
            + (
                " The page program runs `gate-2/report.py` itself and refuses unless"
                " `/tmp/tables.md` is its output, byte for byte."
                if identical
                else ""
            ),
            "",
            "```",
            "cd ../../../../..",
            "git worktree add --detach gate-2-page FETCH_HEAD",
            "cd gate-2-page/plan/exec/v2/study",
            *again,
            "cmp /tmp/RESULT-gate-2.md RESULT-gate-2.md",
            "```",
        ]
    )


def data_section(
    count: Count | None,
    facts: dict[str, Any],
    digests: list[tuple[str, str]],
    two_results: bool = False,
) -> list[str]:
    paths = facts["paths"]
    out = ["## Data and reproduction"]
    bullets = [
        (
            "Registration: [part 1, collection](PREREGISTRATION-gate-2.md) and"
            " [part 2, analysis](PREREGISTRATION-gate-2-part-2.md). Receipts of both pushes:"
            " [gate-2/RECEIPT.md](gate-2/RECEIPT.md)."
        ),
        (
            "The two hash lists: [gate-2/HASHES.sha256](gate-2/HASHES.sha256) for part 1, the"
            " runner, its settings and the pilots, and"
            " [gate-2/HASHES-part-2.sha256](gate-2/HASHES-part-2.sha256) for part 2, both counting"
            " programs, the table writer, their tests and the simulations."
        ),
        (
            "Row files: on the branch `study/gate-2`, under `plan/exec/v2/study/gate-2/data/`. Each"
            " round has a folder `round-NN/` with, for every configuration, `<id>.jsonl` (one row"
            " per task with its outcome) and `<id>.meta.json`. `gate-2/data/state.json` holds"
            " the `done` list. The rows of every round are published, including rounds that do not"
            " count. The four pilot rounds are in `pilot/`, `pilot-2/`, `pilot-3/` and `pilot-4/`"
            " and are not part of any count."
        ),
        (
            "Programs: [gate-2/analyze.py](gate-2/analyze.py); the independent recount"
            " [gate-2/b/recount.py](gate-2/b/recount.py); the tables"
            " [gate-2/report.py](gate-2/report.py)."
        ),
        (
            f"The count ran on {facts['count_date']}, on a checkout of commit"
            f" `{facts['count_commit']}` of the branch `study/gate-2`, with Python"
            f" {facts['python_version']} (entered by hand; not registered). Part 2 says the count is"
            " run on a clean checkout of the commit of the last round's push."
        ),
    ]
    if count is None:
        bullets.append(
            f"Outputs: the files the first program wrote are in [{paths['outputs_a']}/]"
            f"({paths['outputs_a']}/), those of the second in [{paths['outputs_b']}/]"
            f"({paths['outputs_b']}/). They are published so that the difference can be checked."
            " They are not a result."
        )
        bullets.append(
            f"This page: the program and the facts file are in [{paths['page_files']}/]"
            f"({paths['page_files']}/) as `result_page.py` and `facts.json`. The program was"
            f" first pushed at commit `{facts['page_program_commit']}` (entered by hand)."
        )
    else:
        bullets.append(
            f"Outputs: the nine files of the first program are in [{paths['outputs_a']}/]"
            f"({paths['outputs_a']}/), those of the second in [{paths['outputs_b']}/]"
            f"({paths['outputs_b']}/). **Both programs gave byte-identical files**: the"
            " orchestrator compared the nine pairs with `cmp` and entered the result by hand."
        )
        if two_results:
            bullets.append(
                "Outputs of the programs as frozen: the nine files are in"
                f" [{paths['outputs_frozen']}/]({paths['outputs_frozen']}/). The programs as"
                f" frozen are `gate-2/analyze.py` and `gate-2/b/recount.py` at commit"
                f" `{PART_2_COMMIT}`. To count with them, take the two files from that commit"
                " and run them on the same `gate-2/data`. In the commands below, their output"
                " folder is `/tmp/out-frozen`. On the checkout of the count, the check of"
                " `gate-2/HASHES-part-2.sha256` names the corrected programs as changed."
            )
        bullets.append(
            "The check of the frozen files against both hash lists on that checkout: "
            + ("passed" if facts["frozen_files_verified"] else "**did not pass**")
            + " (entered by hand)."
        )
        bullets.append(
            f"This page: the program, the facts file and the tables are in"
            f" [{paths['page_files']}/]({paths['page_files']}/) as `result_page.py`,"
            " `facts.json` and `tables.md`. The program was first pushed at commit"
            f" `{facts['page_program_commit']}` (entered by hand). Its SHA-256 at the time of"
            " this page is in the table below."
        )
    out.append("\n".join(f"- {b}" for b in bullets))
    out.append(
        "The commands of the count, from the root of a clone. `python` is Python"
        f" {REGISTERED_PYTHON} in an environment that has ARCI's own dependencies; `analyze.py`"
        " imports the rule from the checkout."
    )
    out.append(recount_commands(facts, count is not None, two_results))
    out.append("SHA-256 of the files this page was written from:")
    out.append(
        table(["File", "SHA-256"], [[f"`{name}`", f"`{digest}`"] for name, digest in digests])
    )
    return out


def summary_names(count: Count) -> dict[str, str]:
    """Each row of summary.jsonl under a name, as its registered text."""
    names: dict[str, str] = {}
    for row in count.files["summary"]:
        parts = [row["criterion"]]
        parts += [str(row[key]) for key in ("n", "comparison", "cell") if key in row]
        names[" ".join(parts)] = canonical({k: v for k, v in row.items() if k != "cells"})
    return names


def frozen_section(count: Count, frozen: Count, facts: dict[str, Any]) -> list[str]:
    """The result of the programs as frozen, beside the corrected one, in the same wording."""
    out = [
        "## The result of the programs as frozen",
        (
            "This section is written from the nine files that the programs as frozen wrote, with the"
            " same fixed wording as the rest of the page."
        ),
    ]
    block = headline_block(frozen, facts, FROM_FROZEN)
    out += [block[0], block[2]]
    differing = [f"{name}.jsonl" for name in NINE if count.digests[name] != frozen.digests[name]]
    if not differing:
        out.append(
            "The nine files of the programs as frozen are, byte for byte, those of the corrected"
            " programs."
        )
    else:
        ours, theirs = summary_names(count), summary_names(frozen)
        rows = [name for name in {**ours, **theirs} if ours.get(name) != theirs.get(name)]
        text = (
            f"Of the nine files, these differ between the two: {code_list(differing)}. The"
            " others are equal byte for byte."
        )
        if rows:
            text += (
                f" These rows of `summary.jsonl` differ: {code_list(rows)}. The headline is "
                + ("the same in both." if count.headline == frozen.headline else "not the same.")
            )
        else:
            text += " Every row of `summary.jsonl` is the same in both, and so is every outcome."
        out.append(text)
    table_part = criteria_table(frozen)
    out.append("### Every registered criterion, from the programs as frozen")
    out += table_part[1:]
    return out


FROM_CORRECTED = "From the corrected programs: "
FROM_FROZEN = "From the programs as frozen: "
TABLES_ONE = (
    "Everything from the next line to the end of the page is the output of `gate-2/report.py` on"
    " the nine files, unchanged."
)
TABLES_CORRECTED = (
    'Everything from the next line to the heading "Tables, from the programs as frozen" is the'
    " output of `gate-2/report.py` on the nine files of the corrected programs, unchanged."
)
TABLES_FROZEN = (
    "Everything from the next line to the end of the page is the output of `gate-2/report.py` on"
    " the nine files of the programs as frozen, unchanged."
)


def render(
    count: Count,
    facts: dict[str, Any],
    tables: str,
    digests: list[tuple[str, str]],
    frozen: tuple[Count, str] | None = None,
) -> str:
    two = frozen is not None
    parts: list[str] = ["# Result, Gate-2: the interval rule on fresh reruns of hosted models"]
    parts.append(f"Counted on {facts['count_date']}.")
    if facts["made_up_records"]:
        parts.append(MADE_UP)
    if not count.registered_scale:
        parts += scale_notice(count)
    parts += notices(facts, two)
    parts.append(
        "Gate-0 and Gate-1 counted on reruns that other people published, with losses planted by"
        " a program. This study collected its own reruns on hosted models and asked four things"
        " about ARCI's interval rule. Does it stay within its error bound on live reruns of an"
        " unchanged agent? How far do whole runs of an unchanged agent shift together from run"
        " to run? Does a forecast of the verdicts made from the first half of the rounds hold on"
        " the second half? How does it compare with simpler ways of judging the same changes?"
    )
    parts += headline_block(count, facts, FROM_CORRECTED if two else "")
    if frozen is not None:
        parts += frozen_section(count, frozen[0], facts)
    parts += cell_section(count)
    parts += read_first(count, facts)
    parts.append(WORDS)
    parts += what_was_run(count, facts)
    parts += criteria_table(count)
    parts += one_by_one(count)
    parts += no_bar_section(count)
    parts += limits_section(count, facts)
    parts += deviations_section(count, facts, two)
    parts.append(HISTORY)
    parts += spend_section(count, facts)
    parts += data_section(count, facts, digests, two)
    parts.append("## Tables")
    if frozen is None:
        parts.append(TABLES_ONE)
        return "\n\n".join(parts) + "\n\n" + tables
    parts.append(TABLES_CORRECTED)
    return (
        "\n\n".join(parts)
        + "\n\n"
        + tables
        + "\n## Tables, from the programs as frozen\n\n"
        + TABLES_FROZEN
        + "\n\n"
        + frozen[1]
    )


def render_disagreement(facts: dict[str, Any], digests: list[tuple[str, str]]) -> str:
    """The page part 2 asks for when the two outputs differ: no result, the difference, its cause."""
    parts = [
        "# Gate-2: the two counting programs disagree; no result is reported",
        f"Counted on {facts['count_date']}.",
        *([MADE_UP] if facts["made_up_records"] else []),
        *notices(facts, False),
        (
            "The count was run by two programs, `gate-2/analyze.py` and `gate-2/b/recount.py`. The"
            " registration says their output files must be equal byte for byte. **They are not.**"
            " The registration fixes what follows: no result is reported from either program. The"
            " difference and its cause are published. Part 2 of the registration decides which"
            " program is wrong, only that program is corrected, and both are run again. If part 2"
            " is silent on the point, that is reported as a gap in the registration, and both"
            " readings are shown."
        ),
        "This page therefore gives no outcome of any criterion and no number from either output.",
        "## The difference",
        "These output files differ between the two programs: "
        + code_list([f"{name}.jsonl" for name in NINE if name in facts["differing_files"]])
        + ". The other files of the nine are equal. The orchestrator compared them with `cmp`"
        " and entered this by hand.",
        "## Its cause",
        "As the orchestrator recorded it: " + facts["difference_cause"],
    ]
    parts += deviations_section(None, facts)
    parts += data_section(None, facts, digests)
    return "\n\n".join(parts) + "\n"


def run_report(program: Path, folder: Path) -> str:
    """What gate-2/report.py prints for an output folder. The program is read, compiled and run
    here, so that the tables section is known to be its output on these files. Nothing is
    written beside it."""
    try:
        code = compile(read_bytes(program, "the table writer report.py"), str(program), "exec")
    except (SyntaxError, ValueError):
        refuse(f"the table writer is not a Python program: {program}")
    names: dict[str, Any] = {"__name__": "gate_2_report", "__file__": str(program)}
    printed = io.StringIO()
    argv = sys.argv
    sys.argv = [str(program), str(folder)]
    try:
        with contextlib.redirect_stdout(printed):
            exec(code, names)  # noqa: S102
            names["main"]()
    except (Exception, SystemExit) as error:  # noqa: BLE001 (any failure of it is a refusal)
        refuse(f"the table writer failed on {folder} ({error.__class__.__name__})")
    finally:
        sys.argv = argv
    return printed.getvalue()


USAGE = (
    "usage: result_page.py --out DIR --tables FILE --facts FILE [--report FILE] [--out-frozen DIR]"
)


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        refuse(f"bad command line ({message}); {USAGE}")


def build(argv: list[str]) -> str:
    parser = Parser(add_help=False, allow_abbrev=False)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--tables", type=Path)
    parser.add_argument("--facts", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--out-frozen", type=Path)
    options = parser.parse_args(argv)
    if options.facts is None:
        refuse("--facts FILE is required")
    facts, facts_digest = load_facts(options.facts)
    program = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    if not facts["byte_identical"]:
        return render_disagreement(
            facts, [("result_page.py", program), ("facts.json", facts_digest)]
        )
    if options.out is None or options.tables is None:
        refuse("--out DIR and --tables FILE are required when the two outputs are identical")
    if facts["programs_as_frozen"] and options.out_frozen is not None:
        refuse("--out-frozen DIR is given, but the facts say the programs ran as frozen")
    if not facts["programs_as_frozen"] and options.out_frozen is None:
        refuse(
            "facts: `programs_as_frozen` is false, so --out-frozen DIR must name the nine files"
            " that the programs as frozen wrote; part 2 says both results are shown. If the"
            " frozen programs wrote no such files, this program cannot write the page"
        )
    count = Count(options.out)
    not_done = [entry["round"] for entry in facts["rounds_not_done"]]
    if not_done != count.not_done:
        refuse(
            "facts: `rounds_not_done` does not name the rounds that rounds.jsonl marks `not done`"
            f" ({len(count.not_done)} of them)"
        )
    report = options.report or Path(__file__).resolve().parent.parent / "report.py"
    report_digest = hashlib.sha256(read_bytes(report, "the table writer report.py")).hexdigest()
    tables, tables_digest = read_text(options.tables, "the tables file")
    if tables != run_report(report, options.out):
        refuse(
            "the tables file is not the output of report.py on these output files, byte for byte"
        )
    digests = [(f"{name}.jsonl", count.digests[name]) for name in NINE]
    frozen = None
    if options.out_frozen is not None:
        frozen_count = Count(options.out_frozen)
        frozen = (frozen_count, run_report(report, options.out_frozen))
        digests += [
            (f"{name}.jsonl, programs as frozen", frozen_count.digests[name]) for name in NINE
        ]
    digests += [
        ("tables.md", tables_digest),
        ("gate-2/report.py", report_digest),
        ("facts.json", facts_digest),
        ("result_page.py", program),
    ]
    return render(count, facts, tables, digests, frozen)


def main(argv: list[str] | None = None) -> int:
    try:
        page = build(sys.argv[1:] if argv is None else argv)
    except Refusal as refusal:
        print(f"result_page: refused: {refusal}", file=sys.stderr)
        return 2
    sys.stdout.write(page)
    return 0


if __name__ == "__main__":
    sys.exit(main())
