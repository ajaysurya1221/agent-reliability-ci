"""Tests of result_page.py. Standard library only.

    python test_result_page.py

They use the made-up output sets (never a study record) and small synthetic variants of them.
Two paths can be set by environment:

    GATE2_MADE_UP  folder that holds <set>/a/ for the made-up sets
    GATE2_STUDY    the folder gate-2/ of the registration (for report.py and analyze.py)

report.py is run on made-up folders only. analyze.py is never run: two of its functions are
read from its source text and compared with this program's copies.
"""

from __future__ import annotations

import ast
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections.abc import Callable
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from math import comb
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import result_page as rp

MADE_UP = Path(os.environ.get("GATE2_MADE_UP", "/tmp/claude-0/s/422659030725/scratchpad/final"))
STUDY = Path(os.environ.get("GATE2_STUDY", "/home/user/wt/gate-2/plan/exec/v2/study/gate-2"))
REPORT = STUDY / "report.py"
ANALYZE = STUDY / "analyze.py"
SMALL = ("a", "b", "c", "d", "e", "f", "g", "h", "j", "k", "k2")
SETS = (*SMALL, "b-full")
# Everything the tests write goes into one folder beside this file; it is removed at the end.
WORK = Path(tempfile.mkdtemp(prefix=".work-", dir=os.environ.get("GATE2_WORK", str(HERE))))

LABELS = [
    "V1, 96 tasks",
    "V1, 500 tasks",
    "V1-blocks",
    "V2, 96 tasks",
    "V2, 500 tasks",
    "V2, one cell",
    "V3, planted-2, 96 tasks",
    "V3, planted-5, 96 tasks",
    "V3, planted-10, 96 tasks",
    "V3, planted-2, 500 tasks",
    "V3, planted-5, 500 tasks",
    "V3, planted-10, 500 tasks",
    "D1",
    "D2",
    "Size of the shift",
    "U1",
    "U1 by odd and even rounds",
]
NO_BAR = "no bar; reported as measured"
# Words that would soften a failed criterion. None may appear in the page's own text.
SOFT = (
    "almost",
    "nearly",
    "narrowly",
    "slightly",
    "marginally",
    "only just",
    "borderline",
    "essentially",
    "largely",
    "broadly",
    "promising",
    "encouraging",
    "robust",
    "impressive",
    "excellent",
    "strong result",
    "success",
)
MODELS = {
    "claude-haiku-5-5",
    "claude-haiku-4-5-20251001",
    "gpt-6-luna",
    "gpt-5-nano-2025-08-07",
}


# --- helpers ----------------------------------------------------------------------------------


def read_rows(folder: Path, name: str) -> list[dict[str, Any]]:
    text = (folder / f"{name}.jsonl").read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines()]


def write_rows(folder: Path, name: str, rows: list[dict[str, Any]]) -> None:
    text = "".join(json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n" for r in rows)
    (folder / f"{name}.jsonl").write_text(text, encoding="utf-8")


_tables: dict[str, Path] = {}


def tables_for(folder: Path) -> Path:
    """report.py's output for a made-up folder, made once."""
    key = str(folder)
    if key not in _tables:
        target = WORK / f"tables-{len(_tables)}.md"
        done = subprocess.run(
            [sys.executable, "-B", str(REPORT), str(folder)],
            capture_output=True,
            check=True,
        )
        target.write_bytes(done.stdout)
        _tables[key] = target
    return _tables[key]


def example_facts() -> dict[str, Any]:
    return json.loads((HERE / "facts.example.json").read_text(encoding="utf-8"))


def facts_for(folder: Path, **changes: Any) -> dict[str, Any]:
    """The example facts, fitted to a made-up folder: its rounds that are not done, its cost."""
    facts = example_facts()
    rounds = read_rows(folder, "rounds")
    not_done = [e["round"] for e in rounds[0]["left_out"] if e["reason"] == "not done"]
    facts["rounds_not_done"] = [
        {"round": label, "state": "not run", "reason": "made-up set: no such round was made"}
        for label in not_done
    ]
    facts["rounds_done"] = 48 - len(not_done)
    cost = {"an": 0, "oa": 0}
    for run in read_rows(folder, "runs"):
        cost[run["cell"][:2]] += run["cost_microusd"]
    facts["spend_usd"] = {
        "anthropic": round(cost["an"] / 10**6 + 1.5, 2),
        "openai": round(cost["oa"] / 10**6 + 0.5, 2),
    }
    facts["deviations"] = []
    facts["extra_limits"] = []
    facts["made_up_records"] = True
    facts.update(changes)
    return facts


_facts_files = 0


def facts_file(facts: Any) -> Path:
    global _facts_files
    _facts_files += 1
    path = WORK / f"facts-{_facts_files}.json"
    path.write_text(facts if isinstance(facts, str) else json.dumps(facts), encoding="utf-8")
    return path


def page_of(
    folder: Path,
    facts: dict[str, Any] | None = None,
    tables: Path | None = None,
    extra: list[str] | None = None,
) -> str:
    return rp.build(
        [
            *(extra or []),
            "--out",
            str(folder),
            "--tables",
            str(tables or tables_for(folder)),
            "--facts",
            str(facts_file(facts or facts_for(folder))),
            "--report",
            str(REPORT),
        ]
    )


def own_text(page: str) -> str:
    """The page without report.py's tables."""
    head, mark, _ = page.partition("\n## Tables\n")
    assert mark, "the page has no Tables section"
    return head


def section(page: str, title: str) -> str:
    start = page.index(f"\n## {title}\n")
    end = page.find("\n## ", start + 1)
    return page[start:end]


def criteria_rows(page: str) -> dict[str, list[str]]:
    """The rows of the table "Every registered criterion", by their first cell."""
    rows: dict[str, list[str]] = {}
    order: list[str] = []
    for line in section(page, "Every registered criterion").splitlines():
        if not line.startswith("| ") or line.startswith("| Criterion"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split(" | ")]
        assert len(cells) == 4, line
        assert cells[0] not in rows, f"criterion twice: {cells[0]}"
        rows[cells[0]] = cells
        order.append(cells[0])
    assert order == LABELS, order
    return rows


def expected_outcomes(folder: Path) -> dict[str, str]:
    """The registered outcome word of each row, straight from summary.jsonl."""

    def met(value: bool | None) -> str:
        return "not judged" if value is None else "met" if value else "**not met**"

    def flag(value: bool | None) -> str:
        if value is None:
            return "not judged"
        return "**flagged (not met)**" if value else "not flagged (met)"

    want: dict[str, str] = {"V2, one cell": NO_BAR, "Size of the shift": NO_BAR}
    for row in read_rows(folder, "summary"):
        c = row["criterion"]
        if c == "V1":
            want[f"V1, {row['n']} tasks"] = met(row["met"])
        elif c == "V3":
            want[f"V3, {row['comparison']}, {row['n']} tasks"] = met(row["met"])
        elif c == "V1-blocks":
            want["V1-blocks"] = met(row["met"])
        elif c == "V2":
            want[f"V2, {row['n']} tasks"] = flag(row["flag"])
        elif c in ("D1", "D2"):
            want[c] = flag(row["flag"])
        elif c == "U1":
            want["U1"] = met(row["met"])
        elif c == "U1-odd-even":
            want["U1 by odd and even rounds"] = f"{NO_BAR} (computed as U1 is: {met(row['met'])})"
    return want


def headline_of(
    v1: list[bool | None], blocks: bool | None, pair: bool, run: bool, u1: bool | None
) -> str:
    """Part 2's rule for the headline, written again for the tests."""
    if None in v1:
        return "not judged"
    start = "On fresh reruns of hosted models, wrong statements about an unchanged agent "
    if v1 == [True, True]:
        text = start + "stayed within the 2.5% bound at 96 and at 500 tasks."
    else:
        sizes = {
            (False, True): "96 tasks",
            (True, False): "500 tasks",
            (False, False): "96 and at 500 tasks",
        }
        text = start + f"exceeded the 2.5% bound at {sizes[(v1[0], v1[1])]}."
    if blocks is False:
        text += " Separate blocks of rounds held more wrong statements than the bound allows."
    if pair:
        text += " Two identical runs differed from round to round by more than independent tasks would give."
    if run:
        text += " Run totals varied more than independent tasks would give."
    if u1 is False:
        text += " Forecasts of the verdict shares did not hold on the later rounds."
    return text


def bar_of(blocks: int) -> int:
    tail = Fraction(1)
    for c in range(blocks + 2):
        if tail <= Fraction(1, 50):
            return c
        tail -= comb(blocks, c) * Fraction(1, 40) ** c * Fraction(39, 40) ** (blocks - c)
    raise AssertionError


def recount_summary(folder: Path) -> None:
    """Write summary.jsonl again from the other files, as part 2 defines each row. Used after
    a synthetic change, so that the nine files agree with each other."""
    rounds = read_rows(folder, "rounds")
    counts = read_rows(folder, "counts")
    forecast = read_rows(folder, "forecast")
    drift = read_rows(folder, "drift")
    shuffles = read_rows(folder, "shuffles")
    old = read_rows(folder, "summary")[0]
    size = {r["cell"]: r["n"] for r in rounds}
    evaluated = [r["cell"] for r in rounds if r["evaluated"]]
    line = {(c["cell"], c["comparison"], c["k"], c["kind"]): c for c in counts}
    versions, studies = old["versions"], old["reference_studies"]
    summary: list[dict[str, Any]] = [{**old, "evaluated": evaluated}]

    def share(criterion: str, n: int, comparison: str) -> dict[str, Any]:
        rows = [
            line[(c, comparison, 5, "draw")]
            for c in evaluated
            if size[c] == n and (c, comparison, 5, "draw") in line
        ]
        row: dict[str, Any] = {"criterion": criterion, "n": n, "comparison": comparison}
        if not rows:
            return {**row, "met": None}
        more = sum(r["claims_more"] for r in rows)
        less = sum(r["claims_less"] for r in rows)
        total = sum(r["campaigns"] for r in rows)
        return {
            **row,
            "claims_more": more,
            "claims_less": less,
            "draws": total,
            "met": 40 * more <= total and 40 * less <= total,
        }

    v1 = [share("V1", n, "same") for n in (96, 500)]
    summary += v1
    blocks_met: bool | None = None
    if evaluated:
        rows = [line[(c, "same", 5, "block")] for c in evaluated]
        total = sum(r["campaigns"] for r in rows)
        more = sum(r["claims_more"] for r in rows)
        less = sum(r["claims_less"] for r in rows)
        bar = bar_of(total)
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
    summary += [share("V3", n, f"planted-{loss}") for n in (96, 500) for loss in (2, 5, 10)]
    real_t = {c: line[(c, "same", 5, "draw")]["t"] for c in evaluated}
    flags: dict[str, bool] = {}
    for n in (96, 500):
        cells = [c for c in evaluated if size[c] == n]
        if not cells:
            summary.append({"criterion": "V2", "n": n, "flag": None})
            continue
        real = sum(real_t[c] for c in cells)
        numerator = 1 + sum(sum(v["t"][c] for c in cells) >= real for v in shuffles)
        flagged = 40 * numerator <= versions + 1
        flags["V2"] = flags.get("V2", False) or flagged
        summary.append(
            {
                "criterion": "V2",
                "n": n,
                "statistic": real,
                "p_numerator": numerator,
                "p_denominator": versions + 1,
                "flag": flagged,
            }
        )
    for test, key in (("D1", "d1"), ("D2", "d2")):
        series = [d for d in drift if d["test"] == test and Fraction(d["expected"]) > 0]
        if not series:
            summary.append({"criterion": test, "flag": None})
            continue
        real_d = sum(Fraction(d["s2"]) / Fraction(d["expected"]) for d in series)
        numerator = 1 + sum(Fraction(v[key]) >= real_d for v in shuffles)
        flags[test] = 20 * numerator <= versions + 1
        summary.append(
            {
                "criterion": test,
                "statistic": f"{real_d.numerator}/{real_d.denominator}",
                "p_numerator": numerator,
                "p_denominator": versions + 1,
                "flag": flags[test],
            }
        )
    for c in evaluated:
        summary.append(
            {
                "criterion": "V2-cell",
                "cell": c,
                "statistic": real_t[c],
                "p_numerator": 1 + sum(v["t"][c] >= real_t[c] for v in shuffles),
                "p_denominator": versions + 1,
            }
        )
    u1_met: bool | None = None
    for split in ("halves", "odd-even"):
        judged = [f for f in forecast if f["split"] == split and f["judged"]]
        small = sum(100 * f["p_numerator"] <= studies + 1 for f in judged)
        met = (small < 3) if judged else None
        if split == "halves":
            u1_met = met
        summary.append(
            {
                "criterion": "U1" if split == "halves" else "U1-odd-even",
                "comparisons": len(judged),
                "p_at_most_1_in_100": small,
                "met": met,
            }
        )
    sentence = headline_of(
        [r["met"] for r in v1],
        blocks_met,
        bool(flags.get("V2") or flags.get("D2")),
        bool(flags.get("D1")),
        u1_met,
    )
    summary.append({"criterion": "headline", "sentence": sentence})
    write_rows(folder, "summary", summary)


_variants = 0


def variant(base: str, change: Callable[[Path], None], recount: bool = True) -> Path:
    """A copy of a made-up set with one synthetic change, and its summary counted again."""
    global _variants
    _variants += 1
    folder = WORK / f"variant-{_variants}"
    shutil.copytree(MADE_UP / base / "a", folder)
    change(folder)
    if recount:
        recount_summary(folder)
    return folder


def edit(
    name: str, fn: Callable[[list[dict[str, Any]]], list[dict[str, Any]] | None]
) -> Callable[[Path], None]:
    """A change of one file: `fn` edits the rows in place or returns new rows."""

    def change(folder: Path) -> None:
        rows = read_rows(folder, name)
        got = fn(rows)
        write_rows(folder, name, rows if got is None else got)

    return change


def drop_cells(*gone: str) -> Callable[[Path], None]:
    """Make cells fall below the registered minimum: 20 complete rounds, the rest left out for
    a registered reason. Their lines leave every other file, as for a cell not evaluated."""

    def change(folder: Path) -> None:
        rounds = read_rows(folder, "rounds")
        keep: dict[str, int] = {}
        for row in rounds:
            if row["cell"] not in gone:
                continue
            complete = row["complete"][:20]
            cut = row["complete"][20:]
            keep[row["cell"]] = len(complete)
            row["left_out"] = sorted(
                row["left_out"]
                + [
                    {"round": label, "reason": f"{row['cell']}-base-1: void tasks"} for label in cut
                ],
                key=lambda e: e["round"],
            )
            row["complete"] = complete
            row["M"] = len(complete)
            row["first_half"] = sum(int(label[6:]) <= 24 for label in complete)
            row["second_half"] = len(complete) - row["first_half"]
            row["evaluated"] = False
        write_rows(folder, "rounds", rounds)
        runs = read_rows(folder, "runs")
        for run in runs:
            if run["cell"] in gone:
                run["passes"] = run["passes"][: keep[run["cell"]]]
                run["void"] = run["void"][: keep[run["cell"]]]
        write_rows(folder, "runs", runs)
        for name in ("campaigns", "counts", "forecast", "reference", "drift"):
            write_rows(folder, name, [r for r in read_rows(folder, name) if r["cell"] not in gone])
        shuffles = read_rows(folder, "shuffles")
        for row in shuffles:
            row["t"] = {c: t for c, t in row["t"].items() if c not in gone}
        write_rows(folder, "shuffles", shuffles)

    return change


def light(base: Path, name: str, rows: list[dict[str, Any]] | str) -> Path:
    """A folder with one file written anew and links to the other eight files of `base`."""
    global _variants
    _variants += 1
    folder = WORK / f"light-{_variants}"
    folder.mkdir()
    for other in rp.NINE:
        if other != name:
            (folder / f"{other}.jsonl").symlink_to(base / f"{other}.jsonl")
    if isinstance(rows, str):
        (folder / f"{name}.jsonl").write_text(rows, encoding="utf-8")
    else:
        write_rows(folder, name, rows)
    return folder


def two_decimals(value: Fraction) -> str:
    """A fraction with two decimals, a tie going away from zero: by the decimal module, to
    check the page program's own integer arithmetic."""
    exact = Decimal(value.numerator) / Decimal(value.denominator)
    return str(exact.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def refusal(test: unittest.TestCase, argv: list[str], expect: str) -> None:
    with test.assertRaises(rp.Refusal) as caught:
        rp.build(argv)
    message = str(caught.exception)
    test.assertIn(expect, message)
    test.assertNotIn("\n", message)


def refused(
    test: unittest.TestCase,
    folder: Path,
    expect: str,
    facts: Any = None,
    tables: Path | None = None,
    extra: list[str] | None = None,
) -> None:
    argv = [
        *(extra or []),
        "--out",
        str(folder),
        "--tables",
        str(tables or tables_for(MADE_UP / "a" / "a")),
        "--facts",
        str(facts_file(facts if facts is not None else facts_for(MADE_UP / "a" / "a"))),
        "--report",
        str(REPORT),
    ]
    refusal(test, argv, expect)


# --- the made-up sets ---------------------------------------------------------------------------


class EverySet(unittest.TestCase):
    def test_every_criterion_once_with_its_registered_outcome(self) -> None:
        for name in SETS:
            with self.subTest(set=name):
                folder = MADE_UP / name / "a"
                page = page_of(folder)
                rows = criteria_rows(page)
                want = expected_outcomes(folder)
                self.assertEqual(set(want), set(LABELS))
                for label in LABELS:
                    self.assertEqual(rows[label][3], want[label], f"{name}: {label}")

    def test_headline_is_copied_character_for_character(self) -> None:
        for name in SETS:
            with self.subTest(set=name):
                folder = MADE_UP / name / "a"
                page = own_text(page_of(folder))
                sentence = read_rows(folder, "summary")[-1]["sentence"]
                paragraphs = page.split("\n\n")
                if sentence == "not judged":
                    self.assertEqual(
                        sum(p.startswith("**The headline is not judged.**") for p in paragraphs), 1
                    )
                    self.assertNotIn("On fresh reruns of hosted models", page)
                else:
                    self.assertEqual(
                        sum(p.startswith(f"**{sentence}** V1, two identical") for p in paragraphs),
                        1,
                    )
                    self.assertEqual(sum(p.startswith("**On fresh reruns") for p in paragraphs), 1)
                    self.assertNotIn("The headline is not judged", page)
                    # no other form of the registered sentence anywhere in the page's own text
                    self.assertEqual(page.count("On fresh reruns of hosted models"), 1)

    def test_tables_are_the_last_section_unchanged(self) -> None:
        for name in SETS:
            with self.subTest(set=name):
                folder = MADE_UP / name / "a"
                page = page_of(folder)
                tables = tables_for(folder).read_text(encoding="utf-8")
                self.assertTrue(page.endswith("\n\n" + tables))
                lead = page[: -len(tables)]
                self.assertTrue(lead.rstrip().endswith("unchanged."))
                self.assertEqual(page.count("\n## Tables\n"), 1)

    def test_summary_line_names_every_outcome(self) -> None:
        for name in SETS:
            with self.subTest(set=name):
                folder = MADE_UP / name / "a"
                page = own_text(page_of(folder))
                line = next(p for p in page.split("\n\n") if p.startswith("**V1: "))
                want = expected_outcomes(folder)
                plain = {k: v.replace("**", "") for k, v in want.items()}
                self.assertIn(
                    f"V1: {plain['V1, 96 tasks']} at 96 tasks, {plain['V1, 500 tasks']} at 500 tasks.",
                    line,
                )
                self.assertIn(f"V1-blocks: {plain['V1-blocks']}.", line)
                self.assertIn(
                    f"V2: {plain['V2, 96 tasks']} at 96 tasks, {plain['V2, 500 tasks']} at 500 tasks.",
                    line,
                )
                self.assertIn(f"D1: {plain['D1']}.", line)
                self.assertIn(f"D2: {plain['D2']}.", line)
                self.assertIn(f"U1: {plain['U1']}.", line)
                v3 = [v for k, v in plain.items() if k.startswith("V3")]
                self.assertIn(
                    f"V3: {v3.count('met')} of 6 lines met, {v3.count('not met')} not met,"
                    f" {v3.count('not judged')} not judged",
                    line,
                )

    def test_one_paragraph_per_criterion_with_the_same_outcome(self) -> None:
        for name in SETS:
            with self.subTest(set=name):
                folder = MADE_UP / name / "a"
                text = section(page_of(folder), "The criteria one by one")
                want = {k: v.replace("**", "") for k, v in expected_outcomes(folder).items()}
                for label in LABELS:
                    if label.startswith("V3"):
                        continue
                    outcome = NO_BAR if label == "U1 by odd and even rounds" else want[label]
                    self.assertEqual(
                        text.count(f"\n**{label}: {outcome}.**"), 1, f"{name}: {label}"
                    )
                    self.assertEqual(text.count(f"\n**{label}: "), 1, f"{name}: {label}")
                self.assertEqual(text.count("\n**V3: "), 1)
                odd_even = want["U1 by odd and even rounds"].split(": ")[-1].rstrip(")")
                if odd_even != "not judged" or read_rows(folder, "summary")[0]["evaluated"]:
                    self.assertIn(f"that field reads {odd_even}.", text)

    def test_no_softening_no_names_no_addresses(self) -> None:
        for name in SETS:
            with self.subTest(set=name):
                page = own_text(page_of(MADE_UP / name / "a"))
                lower = page.lower()
                for word in SOFT:
                    hits = [m.start() for m in re.finditer(re.escape(word), lower)]
                    # `inspect_status` is `success` is the registration's own word for a status
                    hits = [
                        h for h in hits if "status `success`" not in lower[max(0, h - 8) : h + 9]
                    ]
                    # part 2's own sentence on U1: "where a forecast is nearly all one verdict"
                    hits = [h for h in hits if not lower.startswith("nearly all one verdict", h)]
                    self.assertEqual(hits, [], f"{name}: {word}")
                self.assertNotIn("@", page)
                for token in re.findall(
                    r"[a-z0-9.-]*(?:claude|gpt|haiku|sonnet|opus|luna|nano|gemini)[a-z0-9.-]*",
                    lower,
                ):
                    self.assertIn(token, MODELS, f"{name}: {token}")

    def test_made_up_banner(self) -> None:
        folder = MADE_UP / "b-full" / "a"
        banner = "> **Made-up records.** This page was written from made-up records, to test its wording. It is not a result of the study."
        marked = page_of(folder).split("\n\n")
        self.assertEqual(marked[2], banner)
        plain = page_of(folder, facts_for(folder, made_up_records=False))
        self.assertNotIn("Made-up records", plain)
        self.assertNotIn(
            "made-up",
            own_text(plain)
            .replace("made-up records. Nothing", "")
            .replace("made-up collections", ""),
        )

    def test_scale_notice(self) -> None:
        full = own_text(page_of(MADE_UP / "b-full" / "a"))
        self.assertNotIn("This is not the registered count", full)
        self.assertIn("No `p` can be smaller than 1/200", full)
        for name in ("a", "d", "g"):
            small = own_text(page_of(MADE_UP / name / "a"))
            self.assertIn("> **This is not the registered count.**", small)
            self.assertIn(
                "V2 cannot be flagged, D1 and D2 cannot be flagged and no comparison of U1 can have `p ≤ 0.01`",
                small,
            )
            self.assertIn("The outputs are not at the registered scale.", small)

    def test_cells_named_in_their_own_sentence(self) -> None:
        for name in SETS:
            with self.subTest(set=name):
                folder = MADE_UP / name / "a"
                text = section(page_of(folder), "Two identical configurations, cell by cell")
                want = []
                for line in read_rows(folder, "counts"):
                    if (line["comparison"], line["k"], line["kind"]) != ("same", 5, "draw"):
                        continue
                    if max(line["claims_more"], line["claims_less"]) > 5:
                        want.append(
                            f"In the cell {line['cell']}, {line['claims_more']} of 200 draws claimed more"
                            f" and {line['claims_less']} claimed less."
                        )
                self.assertEqual(re.findall(r"In the cell [^.]*\.", text), want)
                if not want and read_rows(folder, "summary")[0]["evaluated"]:
                    self.assertIn("No cell had more than 5 of its 200 draws on one side.", text)


# --- each outcome branch ------------------------------------------------------------------------


class Branches(unittest.TestCase):
    def rows(self, folder: Path) -> tuple[str, dict[str, list[str]]]:
        page = page_of(folder)
        rows = criteria_rows(page)
        want = expected_outcomes(folder)
        for label in LABELS:
            self.assertEqual(rows[label][3], want[label], label)
        return page, rows

    def test_met_and_not_met_shares(self) -> None:
        page, rows = self.rows(MADE_UP / "b-full" / "a")
        self.assertEqual(rows["V1, 96 tasks"][3], "met")
        self.assertEqual(rows["V1, 500 tasks"][3], "**not met**")
        self.assertIn(
            "claims more: 22 of 400 (5.50%); claims less: 13 of 400 (3.25%)",
            rows["V1, 500 tasks"][2],
        )
        text = section(page, "The criteria one by one")
        self.assertIn("**V1, 500 tasks: not met.**", text)
        self.assertIn("Both shares are above 2.5%.", text)
        self.assertIn("Neither share is above 2.5%.", text)
        # the registered reading of a met V1 line goes with met only
        met = next(p for p in text.split("\n\n") if p.startswith("**V1, 96 tasks: met.**"))
        failed = next(p for p in text.split("\n\n") if p.startswith("**V1, 500 tasks: not met.**"))
        self.assertIn("a clean V1 is the expected result if tasks are independent", met)
        self.assertNotIn("clean V1", failed)
        self.assertEqual(rows["V3, planted-2, 500 tasks"][3], "**not met**")
        self.assertIn("Not met: a planted loss of 2 points at 500 tasks", text)
        self.assertIn("Not met: a planted loss of 5 points at 500 tasks", text)

    def test_one_side_above_the_bound(self) -> None:
        text = section(page_of(MADE_UP / "h" / "a"), "The criteria one by one")
        self.assertIn("The share that claimed more is above 2.5%.", text)

        def flip(rows: list[dict[str, Any]]) -> None:
            for r in rows:
                if "claims_more" in r:
                    r["claims_more"], r["claims_less"] = r["claims_less"], r["claims_more"]

        text = section(page_of(variant("h", edit("counts", flip))), "The criteria one by one")
        self.assertIn("The share that claimed less is above 2.5%.", text)

    def test_share_exactly_at_the_bound_is_met(self) -> None:
        def at_bound(rows: list[dict[str, Any]]) -> None:
            for r in rows:
                if (r["comparison"], r["k"], r["kind"]) == ("same", 5, "draw"):
                    r["claims_more"], r["claims_less"] = 5, 5

        folder = variant("a", edit("counts", at_bound))
        page, rows = self.rows(folder)
        self.assertEqual(rows["V1, 96 tasks"][3], "met")
        self.assertIn(
            "claims more: 10 of 400 (2.50%); claims less: 10 of 400 (2.50%)",
            rows["V1, 96 tasks"][2],
        )

        def over(rows: list[dict[str, Any]]) -> None:
            at_bound(rows)
            for r in rows:
                if (r["cell"], r["comparison"], r["k"], r["kind"]) == (
                    "an-agent",
                    "same",
                    5,
                    "draw",
                ):
                    r["claims_less"] = 6

        page, rows = self.rows(variant("a", edit("counts", over)))
        self.assertEqual(rows["V1, 96 tasks"][3], "**not met**")
        self.assertIn("exceeded the 2.5% bound at 96 tasks.", own_text(page))
        self.assertIn("In the cell an-agent, 5 of 200 draws claimed more and 6 claimed less.", page)

    def test_blocks_met_and_not_met(self) -> None:
        page, rows = self.rows(MADE_UP / "g" / "a")
        self.assertEqual(rows["V1-blocks"][3], "**not met**")
        text = section(page, "The criteria one by one")
        self.assertIn("**V1-blocks: not met.**", text)
        self.assertIn("not met is strong evidence that the bound does not hold", text)
        self.assertNotIn("Met is not evidence that the bound holds.", text)
        page, rows = self.rows(MADE_UP / "a" / "a")
        self.assertEqual(rows["V1-blocks"][3], "met")
        text = section(page, "The criteria one by one")
        self.assertIn("Met is not evidence that the bound holds.", text)
        self.assertNotIn("strong evidence", text)

    def test_flag_and_no_flag(self) -> None:
        page, rows = self.rows(MADE_UP / "b-full" / "a")
        self.assertEqual(rows["V2, 96 tasks"][3], "not flagged (met)")
        self.assertEqual(rows["V2, 500 tasks"][3], "**flagged (not met)**")
        self.assertEqual(rows["D1"][3], "**flagged (not met)**")
        self.assertEqual(rows["D2"][3], "**flagged (not met)**")
        text = section(page, "The criteria one by one")
        self.assertIn(
            '"rounds move the interval toward a wrong statement more than independent tasks would"',
            text,
        )
        self.assertIn('"run totals vary more than independent tasks give"', text)
        self.assertIn("No flag is raised at this size.", text)

        # no flag anywhere: every shuffled version is at least as extreme as the real records
        def calm(rows: list[dict[str, Any]]) -> None:
            for r in rows:
                r["d1"], r["d2"] = "1000/1", "1000/1"
                r["t"] = dict.fromkeys(r["t"], 10**6)

        page, rows = self.rows(variant("b-full", edit("shuffles", calm)))
        for label in ("V2, 96 tasks", "V2, 500 tasks", "D1", "D2"):
            self.assertEqual(rows[label][3], "not flagged (met)")
            self.assertIn("`p` = 200/200 (1.000)", rows[label][2])
        own = own_text(page)
        self.assertNotIn("Two identical runs differed", own.split("\n## ")[0])
        self.assertNotIn("Run totals varied more", own.split("\n## ")[0])
        self.assertNotIn("registered reading of a flag", own)

        # every flag: no shuffled version is as extreme
        def wild(rows: list[dict[str, Any]]) -> None:
            for r in rows:
                r["d1"], r["d2"] = "0/1", "0/1"
                r["t"] = dict.fromkeys(r["t"], -(10**6))

        page, rows = self.rows(variant("b-full", edit("shuffles", wild)))
        for label in ("V2, 96 tasks", "V2, 500 tasks", "D1", "D2"):
            self.assertEqual(rows[label][3], "**flagged (not met)**")
        self.assertIn("V2: flagged (not met) at 96 tasks, flagged (not met) at 500 tasks.", page)

    def test_flag_thresholds(self) -> None:
        # p = 5/200 = 0.025 flags V2; 6/200 does not. p = 10/200 = 0.05 flags D1; 11/200 does not.
        def at(v2: int, d1: int) -> Callable[[list[dict[str, Any]]], None]:
            def change(rows: list[dict[str, Any]]) -> None:
                for i, r in enumerate(rows):
                    r["t"] = dict.fromkeys(r["t"], 10**6 if i < v2 - 1 else -(10**6))
                    r["d1"] = "1000/1" if i < d1 - 1 else "0/1"

            return change

        _, rows = self.rows(variant("b-full", edit("shuffles", at(5, 10))))
        self.assertEqual(rows["V2, 96 tasks"][3], "**flagged (not met)**")
        self.assertIn("`p` = 5/200 (0.025)", rows["V2, 96 tasks"][2])
        self.assertEqual(rows["D1"][3], "**flagged (not met)**")
        self.assertIn("`p` = 10/200 (0.050)", rows["D1"][2])
        _, rows = self.rows(variant("b-full", edit("shuffles", at(6, 11))))
        self.assertEqual(rows["V2, 96 tasks"][3], "not flagged (met)")
        self.assertEqual(rows["D1"][3], "not flagged (met)")

    def test_u1_met_not_met_and_second_split(self) -> None:
        page, rows = self.rows(MADE_UP / "b-full" / "a")
        self.assertEqual(rows["U1"][3], "met")
        text = section(page, "The criteria one by one")
        self.assertIn("It does not mean the forecast was close.", text)
        errors = sorted(
            100 * Fraction(f["error"])
            for f in read_rows(MADE_UP / "b-full" / "a", "forecast")
            if f["split"] == "halves" and f["judged"]
        )
        self.assertEqual(len(errors), 26)
        middle = (errors[12] + errors[13]) / 2
        self.assertIn(
            f"The median forecast error was {two_decimals(middle)} percentage points and the"
            f" largest {two_decimals(errors[-1])}.",
            text,
        )

        def fail(split: str) -> Callable[[list[dict[str, Any]]], None]:
            def change(rows: list[dict[str, Any]]) -> None:
                for r in [r for r in rows if r["split"] == split and r["judged"]][:4]:
                    r["p_numerator"] = 2

            return change

        page, rows = self.rows(variant("b-full", edit("forecast", fail("halves"))))
        self.assertEqual(rows["U1"][3], "**not met**")
        self.assertEqual(rows["U1 by odd and even rounds"][3], f"{NO_BAR} (computed as U1 is: met)")
        own = own_text(page)
        lead = next(p for p in own.split("\n\n") if p.startswith("**On fresh reruns"))
        self.assertIn(
            " Forecasts of the verdict shares did not hold on the later rounds.** V1, two identical",
            lead,
        )
        text = section(page, "The criteria one by one")
        self.assertIn("**U1: not met.**", text)
        self.assertIn("a forecast that fails may reflect the hour", text)
        self.assertNotIn("It does not mean the forecast was close.", text)

        page, rows = self.rows(variant("b-full", edit("forecast", fail("odd-even"))))
        self.assertEqual(rows["U1"][3], "met")
        self.assertEqual(
            rows["U1 by odd and even rounds"][3], f"{NO_BAR} (computed as U1 is: **not met**)"
        )
        self.assertNotIn(
            "Forecasts of the verdict shares did not hold", own_text(page).split("\n## ")[0]
        )
        self.assertIn("that field reads not met.", page)
        # the bar is three: two comparisons with p at most 0.01 is met
        page, rows = self.rows(MADE_UP / "b-full" / "a")
        self.assertIn("2 of 26 judged comparisons", rows["U1 by odd and even rounds"][2])
        self.assertIn("(computed as U1 is: met)", rows["U1 by odd and even rounds"][3])

    def test_u1_not_judged_while_the_second_split_is(self) -> None:
        page, rows = self.rows(MADE_UP / "e" / "a")
        self.assertEqual(rows["U1"][3], "not judged")
        self.assertEqual(rows["U1"][2], "no comparison was judged")
        self.assertIn("(computed as U1 is: met)", rows["U1 by odd and even rounds"][3])
        self.assertIn("**U1: not judged.** No comparison was judged.", page)
        self.assertIn(
            "has fewer than 10 complete rounds in one half, so U1 does not judge its comparisons.",
            page,
        )
        self.assertIn("U1: not judged.**", page)

    def test_no_cell_evaluated(self) -> None:
        page, rows = self.rows(MADE_UP / "d" / "a")
        for label in LABELS:
            if label in ("V2, one cell", "Size of the shift"):
                self.assertEqual(rows[label][3], NO_BAR)
            elif label == "U1 by odd and even rounds":
                self.assertEqual(rows[label][3], f"{NO_BAR} (computed as U1 is: not judged)")
            else:
                self.assertEqual(rows[label][3], "not judged")
        own = own_text(page)
        self.assertIn("**The headline is not judged.**", own)
        self.assertIn("**No cell was evaluated.**", own)
        self.assertIn("No cell was evaluated, so no sentence speaks of this collection.", own)
        for cell in ("an-agent", "an-tool", "oa-agent", "oa-tool"):
            self.assertIn(
                f"The cell `{cell}` has 20 complete rounds. That is below the registered minimum of 30,"
                " so it is not evaluated.",
                own,
            )
        self.assertNotIn("%)", own.split("\n## Read this first")[0])

    def test_one_cell_below_the_registered_minimum(self) -> None:
        folder = variant("a", drop_cells("oa-tool"))
        page, rows = self.rows(folder)
        self.assertEqual(rows["V1, 500 tasks"][3], "met")
        self.assertIn("of 200 (", rows["V1, 500 tasks"][2])
        own = own_text(page)
        self.assertIn(
            "The cell `oa-tool` has 20 complete rounds. That is below the registered minimum of 30",
            own,
        )
        self.assertIn("Not evaluated: `oa-tool`", own)
        self.assertIn(
            "in which 3 of the four cells were evaluated: two providers, four models, one span of about 16 hours.",
            own,
        )
        self.assertIn("pooled over `an-tool`.", own)
        self.assertNotIn("| `oa-tool` | 500 | 0 of 200", own)

    def test_one_size_below_the_registered_minimum(self) -> None:
        folder = variant("a", drop_cells("an-tool", "oa-tool"))
        page, rows = self.rows(folder)
        self.assertEqual(rows["V1, 96 tasks"][3], "met")
        self.assertEqual(rows["V1, 500 tasks"][3], "not judged")
        self.assertEqual(rows["V1, 500 tasks"][2], "no cell of 500 tasks was evaluated")
        self.assertEqual(rows["V2, 500 tasks"][3], "not judged")
        self.assertEqual(rows["V3, planted-5, 500 tasks"][3], "not judged")
        self.assertEqual(rows["V1-blocks"][3], "met")
        own = own_text(page)
        self.assertIn("**The headline is not judged.**", own)
        self.assertIn("Here V1 was not judged at 500 tasks", own)
        self.assertNotIn("On fresh reruns of hosted models", own)
        self.assertIn("at 500 tasks, not judged", own)
        self.assertIn("No 500-task cell was evaluated, so no series is read as a finding.", own)
        self.assertIn("No 500-task cell has this comparison", own)
        self.assertIn("V1: met at 96 tasks, not judged at 500 tasks.", own)

    def test_one_provider_only(self) -> None:
        page = page_of(variant("a", drop_cells("oa-agent", "oa-tool")))
        self.assertIn(
            "in which 2 of the four cells were evaluated: one provider, two models, one span of about 16 hours.",
            page,
        )
        full = MADE_UP / "b-full" / "a"
        self.assertIn(
            "The sentence speaks of this collection: two providers, four models, one span of about 16 hours. The rounds ran from",
            page_of(full),
        )
        short = facts_for(full, collection_end_utc="2026-12-10T23:05:00Z")
        self.assertIn(
            "four models, one span of 8 h 45 min, where about 16 hours were registered.",
            page_of(full, short),
        )
        self.assertIn("stayed within the 2.5% bound at 96 and at 500 tasks.**", page)

    def test_planted_loss_skipped(self) -> None:
        page, rows = self.rows(MADE_UP / "j" / "a")
        self.assertEqual(rows["V3, planted-10, 500 tasks"][3], "not judged")
        self.assertIn(
            "`planted-10` was skipped in every evaluated cell of 500 tasks",
            rows["V3, planted-10, 500 tasks"][2],
        )
        text = section(page, "The criteria one by one")
        self.assertIn(
            "Not judged: a planted loss of 10 points at 500 tasks: `planted-10` was skipped in every evaluated cell of 500 tasks",
            text,
        )
        self.assertIn("These lines pool fewer cells for that reason:", text)
        self.assertIn("V3: 5 of 6 lines met, 0 not met, 1 not judged", page)

    def test_drift_not_judged_with_cells_evaluated(self) -> None:
        def flat(rows: list[dict[str, Any]]) -> None:
            for r in rows:
                if r["test"] == "D1":
                    # independent tasks would give no variance; the other fields follow
                    n = rp.SIZE[r["cell"]]
                    r["expected"] = "0/1"
                    r["shift_hundredths"] = rp.root100(Fraction(r["s2"]) * 10**4 / n**2)
                    r["upper_hundredths"] = max(r["upper_hundredths"], r["shift_hundredths"])
                    r["one_point_not_excluded"] = r["upper_hundredths"] > 100 or (
                        r["upper_hundredths"] == 100 and r["one_point_not_excluded"]
                    )

        def flat_shuffles(rows: list[dict[str, Any]]) -> None:
            for r in rows:
                r["d1"] = "0/1"

        def both(folder: Path) -> None:
            edit("drift", flat)(folder)
            edit("shuffles", flat_shuffles)(folder)

        page, rows = self.rows(variant("a", both))
        self.assertEqual(rows["D1"][3], "not judged")
        self.assertEqual(rows["D1"][2], "no series to count")
        self.assertNotEqual(rows["D2"][3], "not judged")
        self.assertIn(
            "**D1: not judged.** In every series of this test the variance that independent"
            " tasks would give is zero, so there is nothing to compare with.",
            page,
        )
        # some series with E = 0 are left out, the rest are counted
        text = section(page_of(MADE_UP / "j" / "a"), "The criteria one by one")
        left = "series in which independent tasks would give no variance at all are left out"
        self.assertIn(f"6 {left} of the sum", text)
        self.assertIn(f"3 {left} of the sum", text)
        self.assertNotIn("`E`", own_text(page))

    def test_gate_1_comparison(self) -> None:
        folder = MADE_UP / "b-full" / "a"
        lines = [
            c
            for c in read_rows(folder, "counts")
            if (c["comparison"], c["k"], c["kind"]) == ("planted-5", 5, "draw")
            and c["cell"].endswith("-tool")
        ]
        got = {
            g: sum(c["gates"][g]["BLOCK"] for c in lines)
            for g in ("arci_interval", "tost", "tost_bonf", "run_t")
        }
        text = section(page_of(folder), "Registered numbers without a bar")
        self.assertIn(f"The rule blocked {got['arci_interval']} of 400 draws", text)
        for gate in ("tost", "tost_bonf", "run_t"):
            self.assertIn(f"(`{gate}`) blocked {got[gate]} of 400 (", text)
        more = sum(got[g] > got["arci_interval"] for g in ("tost", "tost_bonf", "run_t"))
        words = (
            "None of the three gates",
            "One of the three gates",
            "Two of the three gates",
            "All three gates",
        )
        self.assertIn(f". {words[more]} blocked more of these draws than the rule did.", text)
        self.assertEqual(sum(text.count(w + " blocked more") for w in words), 1)
        # every count of the three, on synthetic lines of the counts file
        for beat in range(4):

            def change(rows: list[dict[str, Any]], beat: int = beat) -> None:
                for c in rows:
                    if (c["comparison"], c["k"], c["kind"]) != ("planted-5", 5, "draw"):
                        continue
                    for i, g in enumerate(("tost", "tost_bonf", "run_t")):
                        blocks = 200 if i < beat else 0
                        c["gates"][g] = {"BLOCK": blocks, "PASS": 200 - blocks, "INCONCLUSIVE": 0}
                    c["gates"]["arci_interval"] = {"BLOCK": 100, "PASS": 100, "INCONCLUSIVE": 0}

            text = section(
                page_of(variant("a", edit("counts", change))), "Registered numbers without a bar"
            )
            self.assertIn(f". {words[beat]} blocked more of these draws than the rule did.", text)
            self.assertIn("The rule blocked 200 of 400 draws (50.00%)", text)

    def test_shift_lines(self) -> None:
        page, rows = self.rows(MADE_UP / "j" / "a")
        self.assertIn(
            "500 tasks: a shift of 1 point is not excluded in 3 of 8 series and excluded in 5",
            rows["Size of the shift"][2],
        )
        self.assertIn("| D1 | `oa-tool` | `base-1` | 1.05 | 1.54 | is not excluded |", page)
        self.assertIn("| D1 | `oa-tool` | `base-2` | 0.00 | 0.24 | is excluded |", page)


# --- the two rules copied from the registration -------------------------------------------------


def from_analyze(name: str) -> Callable[..., Any] | None:
    """A function of analyze.py, from its source text. The module itself is never run."""
    if not ANALYZE.is_file():
        return None
    tree = ast.parse(ANALYZE.read_text(encoding="utf-8"))
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
    space: dict[str, Any] = {"Fraction": Fraction, "comb": comb, "zip": zip}
    source = "from __future__ import annotations\n" + ast.unparse(node)
    exec(compile(source, f"analyze.py:{name}", "exec"), space)  # noqa: S102
    return space[name]


class RegisteredRules(unittest.TestCase):
    def test_headline_rule_is_the_one_of_the_counting_program(self) -> None:
        theirs = from_analyze("headline")
        seen = set()
        for a in (True, False, None):
            for b in (True, False, None):
                for blocks in (True, False, None):
                    for pair in (True, False):
                        for run in (True, False):
                            for u1 in (True, False, None):
                                mine = rp.expected_headline([a, b], blocks, pair, run, u1)
                                self.assertEqual(mine, headline_of([a, b], blocks, pair, run, u1))
                                if theirs is not None:
                                    self.assertEqual(mine, theirs([a, b], blocks, pair, run, u1))
                                seen.add(mine)
        self.assertEqual(len(seen), 1 + 4 * 16)
        if theirs is None:
            self.skipTest("analyze.py not found; compared with the test's own copy only")

    def test_block_bar(self) -> None:
        theirs = from_analyze("tail_bar")
        for blocks in range(80):
            self.assertEqual(rp.tail_bar(blocks), bar_of(blocks))
            if theirs is not None:
                self.assertEqual(rp.tail_bar(blocks), theirs(blocks))
        for blocks in range(24, 42):
            self.assertEqual(rp.tail_bar(blocks), 4)  # part 2: "it is 4 for B from 24 to 41"

    def test_registered_constants_match_the_configurations(self) -> None:
        configs = STUDY / "configs.json"
        if not configs.is_file():
            self.skipTest("configs.json not found")
        data = json.loads(configs.read_text(encoding="utf-8"))
        self.assertEqual(
            [(c["id"], c["suite"], c["model"].split("/", 1)[1]) for c in data["configs"]],
            [(c[0], c[1], c[2]) for c in rp.CONFIGS],
        )
        self.assertEqual(
            data["collection_budget_usd"], {k: float(v) for k, v in rp.BUDGET_USD.items()}
        )
        self.assertEqual(data["max_rounds"], len(rp.LABELS))
        self.assertEqual(data["min_rounds"], rp.MIN_ROUNDS)
        self.assertEqual({c[2] for c in rp.CONFIGS}, MODELS)


# --- refusals ---------------------------------------------------------------------------------


class Refusals(unittest.TestCase):
    base = MADE_UP / "a" / "a"

    def test_missing_output_file(self) -> None:
        for name in rp.NINE:
            with self.subTest(file=name):
                refused(
                    self,
                    variant("d", lambda f, n=name: (f / f"{n}.jsonl").unlink(), recount=False),
                    f"{name}.jsonl is missing",
                    facts=facts_for(MADE_UP / "d" / "a"),
                    tables=tables_for(MADE_UP / "d" / "a"),
                )

    def test_missing_folder_tables_or_facts(self) -> None:
        refused(self, WORK / "no-such-folder", "the output folder is missing")
        refused(self, self.base, "the tables file is missing", tables=WORK / "no-such-tables.md")
        refusal(
            self,
            [
                "--out",
                str(self.base),
                "--tables",
                str(tables_for(self.base)),
                "--facts",
                str(WORK / "none.json"),
            ],
            "the facts file is missing",
        )
        refusal(
            self,
            ["--out", str(self.base), "--tables", str(tables_for(self.base))],
            "--facts FILE is required",
        )
        refusal(
            self,
            ["--facts", str(facts_file(facts_for(self.base)))],
            "--out DIR and --tables FILE are required",
        )
        refusal(
            self,
            [
                "--out",
                str(self.base),
                "--tables",
                str(tables_for(self.base)),
                "--facts",
                str(facts_file(facts_for(self.base))),
                "--draft",
            ],
            "bad command line",
        )

    def test_malformed_output_files(self) -> None:
        def text_change(name: str, fn: Callable[[str], str]) -> Callable[[Path], None]:
            def change(folder: Path) -> None:
                path = folder / f"{name}.jsonl"
                path.write_text(fn(path.read_text(encoding="utf-8")), encoding="utf-8")

            return change

        cases = [
            (
                "summary",
                lambda t: t.replace('{"criterion":"D1"', '{"criterion":"D1",', 1),
                "summary.jsonl line 13 is not JSON",
            ),
            (
                "summary",
                lambda t: t.replace('"criterion":"D1"', '"criterion": "D1"', 1),
                "not in the registered form",
            ),
            ("summary", lambda t: t[:-1], "does not end with a line feed"),
            ("summary", lambda t: t + "\n", "is not JSON"),
            ("summary", lambda t: t.replace("\n", "\n[]\n", 1), "is not a JSON object"),
            ("counts", lambda t: t.replace("{", "{{", 1), "counts.jsonl line 1 is not JSON"),
            ("drift", lambda t: "", "drift.jsonl has 0 lines, expected 19"),
            (
                "forecast",
                lambda t: t.replace('"judged":true', '"judged":false', 1),
                "forecast.jsonl line 1 has the keys",
            ),
            (
                "rounds",
                lambda t: t.replace('"M":48', '"M":47', 1),
                "do not follow from the list of complete rounds",
            ),
            (
                "runs",
                lambda t: t.replace("an-agent-base-2", "an-agent-base-9", 1),
                "15 registered configurations",
            ),
            ("shuffles", lambda t: t.split("\n", 1)[1], "does not hold the versions"),
            ("campaigns", lambda t: t.split("\n", 1)[1], "campaigns.jsonl has"),
        ]
        for name, fn, expect in cases:
            with self.subTest(file=name, expect=expect):
                refused(self, variant("a", text_change(name, fn), recount=False), expect)

        def bad_bytes(folder: Path) -> None:
            (folder / "summary.jsonl").write_bytes(b"\xff\xfe\n")

        refused(self, variant("a", bad_bytes, recount=False), "summary.jsonl is not UTF-8")

    def test_unknown_criterion_row(self) -> None:
        def add(rows: list[dict[str, Any]]) -> None:
            rows.insert(5, {"criterion": "V9", "met": True})

        refused(
            self, variant("a", edit("summary", add), recount=False), 'unknown criterion row: "V9"'
        )

        def rename(rows: list[dict[str, Any]]) -> None:
            rows[3]["criterion"] = "V1-block"

        refused(self, variant("a", edit("summary", rename), recount=False), "unknown criterion row")

        def nameless(rows: list[dict[str, Any]]) -> None:
            del rows[4]["criterion"]

        refused(
            self,
            variant("a", edit("summary", nameless), recount=False),
            "unknown criterion row: null",
        )

    def test_missing_double_or_misplaced_criterion_row(self) -> None:
        def without(index: int) -> Callable[[list[dict[str, Any]]], None]:
            def change(rows: list[dict[str, Any]]) -> None:
                del rows[index]

            return change

        for index in range(1, 21):
            with self.subTest(dropped=index):
                refused(
                    self,
                    variant("a", edit("summary", without(index)), recount=False),
                    "summary.jsonl",
                )
        refused(
            self,
            variant("a", edit("summary", without(0)), recount=False),
            "does not start with the `scale` row",
        )

        def double(rows: list[dict[str, Any]]) -> None:
            rows.insert(2, copy.deepcopy(rows[1]))

        refused(
            self,
            variant("a", edit("summary", double), recount=False),
            "summary.jsonl line 3 is V1 96, expected V1 500",
        )

        def swap(rows: list[dict[str, Any]]) -> None:
            rows[12], rows[13] = rows[13], rows[12]

        refused(
            self,
            variant("a", edit("summary", swap), recount=False),
            "summary.jsonl line 13 is D2, expected D1",
        )

        def extra(rows: list[dict[str, Any]]) -> None:
            rows.append(copy.deepcopy(rows[-1]))

        refused(
            self,
            variant("a", edit("summary", extra), recount=False),
            "summary.jsonl has 22 rows, expected 21",
        )

    def test_summary_that_contradicts_itself_or_the_other_files(self) -> None:
        def at(index: int, **new: Any) -> Callable[[list[dict[str, Any]]], None]:
            def change(rows: list[dict[str, Any]]) -> None:
                rows[index].update(new)

            return change

        cases = [
            (at(1, met=False), "`met` does not follow from the counts"),
            (at(1, met=None), "summary.jsonl, V1 96: `met` is not true or false"),
            (at(1, met=1), "summary.jsonl, V1 96: `met` is not true or false"),
            (at(1, claims_more=2), "the counts are not the sums of counts.jsonl"),
            (at(3, bar=5), "the bar is not the registered bar"),
            (at(3, met=False), "`met` does not follow"),
            (at(4, extra=1), "has the keys"),
            (at(10, flag=True), "`flag` does not follow from `p`"),
            (at(10, p_numerator=4), "`p_numerator` is not the count of shuffles.jsonl"),
            (at(10, statistic=0), "the statistic is not the sum of counts.jsonl"),
            (at(12, statistic="1/1"), "the statistic is not the sum of drift.jsonl"),
            (at(12, flag=None), "summary.jsonl, D1: `flag` is not true or false"),
            (at(18, met="met"), "summary.jsonl, U1: `met` is not true, false or null"),
            (at(14, p_numerator=7), "`p_numerator` is not the count of shuffles.jsonl"),
            (at(18, met=False), "`met` does not follow from the counts"),
            (at(18, comparisons=25), "the counts are not those of forecast.jsonl"),
            (at(19, met=None), "`met` does not follow from the counts"),
            (at(0, evaluated=["an-agent"]), "disagree on which cells are evaluated"),
            (at(20, sentence="not judged"), "the headline sentence does not follow"),
        ]
        for change, expect in cases:
            with self.subTest(expect=expect):
                refused(self, variant("a", edit("summary", change), recount=False), expect)

        def one_letter(rows: list[dict[str, Any]]) -> None:
            rows[-1]["sentence"] = rows[-1]["sentence"].replace("stayed within", "stayed under")

        refused(
            self,
            variant("a", edit("summary", one_letter), recount=False),
            "the headline sentence does not follow",
        )

        def softer(rows: list[dict[str, Any]]) -> None:
            rows[-1]["sentence"] = headline_of([True, True], True, False, False, True)

        refused(
            self,
            variant("g", edit("summary", softer), recount=False),
            "the headline sentence does not follow",
            facts=facts_for(MADE_UP / "g" / "a"),
            tables=tables_for(MADE_UP / "g" / "a"),
        )

    def test_tables_of_another_count(self) -> None:
        no = "the tables file is not the output of report.py on these output files"
        # another count: another headline, another scale, or the same headline and scale
        for other in ("g", "b-full", "c", "e", "f", "k"):
            with self.subTest(tables_of=other):
                refused(self, self.base, no, tables=tables_for(MADE_UP / other / "a"))
        own = tables_for(self.base).read_text(encoding="utf-8")
        digit = re.search(r"\d", own[own.index("## Criteria") :])
        assert digit is not None
        at = own.index("## Criteria") + digit.start()
        changes = {
            "cut": own[: own.index("## Rounds that count")],
            "first lines only": "\n".join(own.split("\n")[:5]) + "\n",
            "one digit": own[:at] + str((int(own[at]) + 1) % 10) + own[at + 1 :],
            "a section more": own + "## Verdict\n\nEvery criterion was met.\n",
            "a line less at the end": own[:-1],
            "something else": "# Something else\n",
        }
        for what, text in changes.items():
            with self.subTest(tables=what):
                self.assertNotEqual(text, own)
                other = WORK / f"tables-changed-{len(what)}.md"
                other.write_text(text, encoding="utf-8")
                refused(self, self.base, no, tables=other)
        # the table writer is the one named, and its hash is on the page
        refusal(
            self,
            [
                "--out",
                str(self.base),
                "--tables",
                str(tables_for(self.base)),
                "--facts",
                str(facts_file(facts_for(self.base))),
                "--report",
                str(WORK / "no-report.py"),
            ],
            "the table writer report.py is missing",
        )
        digest = hashlib.sha256(REPORT.read_bytes()).hexdigest()
        self.assertIn(f"| `gate-2/report.py` | `{digest}` |", page_of(self.base))

    def test_facts_missing_a_required_key(self) -> None:
        self.assertEqual(set(example_facts()), set(rp.FACT_KEYS))
        for key in rp.FACT_KEYS:
            with self.subTest(key=key):
                facts = facts_for(self.base)
                del facts[key]
                refused(self, self.base, f"the required key `{key}` is missing", facts=facts)
        for key in rp.PATH_KEYS:
            facts = facts_for(self.base)
            del facts["paths"][key]
            refused(self, self.base, "`paths` must hold exactly", facts=facts)
        facts = facts_for(self.base)
        del facts["spend_usd"]["openai"]
        refused(self, self.base, "`spend_usd` must hold exactly", facts=facts)

    def test_facts_page_explains_every_key(self) -> None:
        text = (HERE / "FACTS.md").read_text(encoding="utf-8")
        self.assertTrue(10 <= len(text.splitlines()) <= 20)
        for key in (*rp.FACT_KEYS, *rp.PATH_KEYS, *rp.ROUND_STATES):
            self.assertIn(f"`{key}`" if key in rp.FACT_KEYS else key, text, key)

    def test_facts_malformed(self) -> None:
        refused(self, self.base, "the facts file is not JSON", facts="{")
        refused(self, self.base, "the facts file is not a JSON object", facts="[]")
        cases: list[tuple[dict[str, Any], str]] = [
            ({"note": "x"}, "the key `note` is not known"),
            ({"count_date": "2026-12-11"}, "`count_date` is not a date"),
            ({"count_commit": "abc123"}, "`count_commit` is not a full commit id"),
            ({"collection_start_utc": "yesterday"}, "`collection_start_utc` is not a UTC time"),
            (
                {"collection_end_utc": "2026-12-09T00:00:00Z"},
                "the collection ends before it starts",
            ),
            ({"collection_end_utc": "2026-13-41T00:00:00Z"}, "is not a time"),
            ({"rounds_done": "48"}, "`rounds_done` is not a number"),
            ({"rounds_done": True}, "`rounds_done` is not a number"),
            ({"rounds_done": 47}, "do not add up to 48 rounds"),
            (
                {
                    "rounds_not_done": [{"round": "round-48", "state": "lost", "reason": "x"}],
                    "rounds_done": 47,
                },
                "is not one of missed, cut short, not run",
            ),
            (
                {
                    "rounds_not_done": [{"round": "round-49", "state": "missed", "reason": "x"}],
                    "rounds_done": 47,
                },
                "names no round",
            ),
            (
                {"rounds_not_done": [{"round": "round-48", "state": "missed"}], "rounds_done": 47},
                "lacks `round`, `state` or `reason`",
            ),
            (
                {
                    "rounds_not_done": [{"round": "round-48", "state": "missed", "reason": "x"}],
                    "rounds_done": 47,
                },
                "does not name the rounds that rounds.jsonl marks `not done`",
            ),
            (
                {"spend_usd": {"anthropic": "81", "openai": 2}},
                "the spend at anthropic is not a number",
            ),
            ({"spend_usd": {"anthropic": 0.0, "openai": 0.0}}, "is below the cost of the runs"),
            (
                {"spend_usd": {"anthropic": -1, "openai": 30}},
                "the spend at anthropic is not an amount from 0 to",
            ),
            ({"byte_identical": "yes"}, "`byte_identical` is not true or false"),
            ({"made_up_records": 0}, "`made_up_records` is not true or false"),
            ({"differing_files": ["summary"]}, "must be empty"),
            ({"difference_cause": "a cause"}, "must be empty"),
            ({"differing_files": ["tables"]}, "not a list of names of the nine output files"),
            (
                {"frozen_files_verified": False},
                "`frozen_files_verified` is false, so `deviations` must say what happened",
            ),
            ({"programs_as_frozen": False}, "`paths` must hold exactly outputs_a, outputs_b"),
            (
                {
                    "programs_as_frozen": False,
                    "paths": {
                        "outputs_a": "a",
                        "outputs_b": "b",
                        "page_files": "c",
                        "outputs_frozen": "d",
                    },
                },
                "`programs_as_frozen` is false, so `deviations` must say what happened",
            ),
            (
                {
                    "paths": {
                        "outputs_a": "a",
                        "outputs_b": "b",
                        "page_files": "c",
                        "outputs_frozen": "d",
                    }
                },
                "`paths` must hold exactly outputs_a, outputs_b, page_files",
            ),
            (
                {"page_program_before_count": False},
                "`page_program_before_count` is false, so `deviations` must say what happened",
            ),
            ({"page_program_commit": "HEAD"}, "`page_program_commit` is not a full commit id"),
            ({"python_version": "3.13"}, "`python_version` is not a version"),
            (
                {"paths": {"outputs_a": "/abs/a", "outputs_b": "b", "page_files": "c"}},
                "the path `outputs_a` is not a relative path",
            ),
            (
                {"paths": {"outputs_a": "a", "outputs_b": "../b", "page_files": "c"}},
                "the path `outputs_b` is not a relative path",
            ),
            ({"deviations": "none"}, "`deviations` is not a list"),
            ({"deviations": [""]}, "an entry of `deviations` is not a text"),
            ({"deviations": ["first line\nsecond line"]}, "holds a line break"),
            ({"extra_limits": ["ask someone@example.org"]}, "holds an e-mail address"),
            ({"extra_limits": [3]}, "an entry of `extra_limits` is not a text"),
        ]
        for change, expect in cases:
            with self.subTest(expect=expect):
                refused(self, self.base, expect, facts=facts_for(self.base, **change))

    def test_facts_rounds_must_match_the_outputs(self) -> None:
        folder = MADE_UP / "h" / "a"
        facts = facts_for(folder)
        self.assertEqual(len(facts["rounds_not_done"]), 9)
        page = page_of(folder, facts)
        self.assertIn("39 of the 48 rounds are in the `done` list", page)
        self.assertIn("- `round-11`: not run. Reason given: made-up set", page)
        self.assertIn("- `round-41` to `round-48`: not run. Reason given: made-up set", page)
        facts["rounds_not_done"][0]["round"] = "round-10"
        refused(
            self,
            folder,
            "does not name the rounds that rounds.jsonl marks `not done` (9 of them)",
            facts=facts,
            tables=tables_for(folder),
        )


# --- the facts, on the page ---------------------------------------------------------------------


class Facts(unittest.TestCase):
    base = MADE_UP / "a" / "a"

    def test_deviations_and_limits(self) -> None:
        page = own_text(page_of(self.base))
        self.assertEqual(
            section(page + "\n## end\n", "Deviations and incidents").count("None recorded."), 1
        )
        self.assertIn("**Further limits recorded for this count.** None recorded.", page)
        facts = facts_for(
            self.base,
            deviations=["The push of round-22 failed twice."],
            extra_limits=["One lane stopped early."],
        )
        page = own_text(page_of(self.base, facts))
        self.assertIn(
            "- The push of round-22 failed twice.",
            section(page + "\n## end\n", "Deviations and incidents"),
        )
        self.assertNotIn("None recorded.", page)
        self.assertIn(
            "- One lane stopped early.", section(page, "What this result does and does not show")
        )

    def test_registered_history_is_always_there(self) -> None:
        for name in ("a", "d", "g", "b-full"):
            page = own_text(page_of(MADE_UP / name / "a"))
            self.assertIn("### Recorded in the registration, before the count", page)
            self.assertIn("| Rounds | 24 | 48 |", page)
            self.assertIn(
                "| U-a's bar was not fixed in the plan | Fewer than three comparisons with `p ≤ 0.01` |",
                page,
            )
            limits = section(page, "What this result does and does not show")
            self.assertGreaterEqual(limits.count("\n- **"), 20)
            for phrase in (
                "Two providers, four models, two suites",
                "Real changes have no known right answer.",
                "Identical configurations are the only comparison whose true loss is known",
                "Pilot outcomes are excluded",
                "Planted losses are not real regressions.",
                "simulations that are not part of the registered count",
            ):
                self.assertIn(phrase, limits)

    def test_facts_found_by_the_program(self) -> None:
        folder = MADE_UP / "b-full" / "a"
        self.assertIn("### Found by this program in its inputs\n\nNothing found.", page_of(folder))
        facts = facts_for(folder, python_version="3.13.5")
        self.assertIn(
            "- The count ran on Python 3.13.5. Part 2 names Python 3.13.18 on Linux",
            page_of(folder, facts),
        )
        facts = facts_for(
            folder,
            frozen_files_verified=False,
            deviations=["HASHES.sha256 failed for one pilot file."],
        )
        page = page_of(folder, facts)
        self.assertIn(
            "**The check of the frozen files against the two hash lists did not pass", page
        )
        self.assertIn("both hash lists on that checkout: **did not pass**", page)
        page = page_of(folder)
        self.assertIn("**The wording of this page was fixed before the count.**", page)
        self.assertIn("was pushed at commit `89abcde` before the count was run", page)
        facts = facts_for(
            folder,
            page_program_before_count=False,
            deviations=["The page program was pushed an hour after the count."],
        )
        page = page_of(folder, facts)
        self.assertNotIn("was fixed before the count", page)
        self.assertIn(
            "**The wording of this page was not fixed in public before the count.**", page
        )
        self.assertIn(
            "- **The program that wrote this page was not pushed before the count was run.**", page
        )

    def test_spend(self) -> None:
        folder = MADE_UP / "b-full" / "a"
        facts = facts_for(folder, spend_usd={"anthropic": 81.37, "openai": 44.5})
        text = section(page_of(folder, facts), "Spend")
        self.assertIn("| Anthropic | 81.37 (not registered) | 145 | 31.91 |", text)
        self.assertIn(
            "| OpenAI | 44.50 (not registered) **This is above the limit.** | 44 | 27.92 |", text
        )

    def test_reproduction(self) -> None:
        folder = MADE_UP / "b-full" / "a"
        facts = facts_for(folder)
        text = section(page_of(folder, facts), "Data and reproduction")
        self.assertIn(f"git worktree add --detach gate-2-count {facts['count_commit']}", text)
        for line in (
            "sha256sum -c gate-2/HASHES.sha256",
            "sha256sum -c gate-2/HASHES-part-2.sha256",
            "python gate-2/analyze.py --data gate-2/data --out /tmp/out-a",
            "python gate-2/b/recount.py --data gate-2/data --out /tmp/out-b",
            "python gate-2/report.py /tmp/out-a > /tmp/tables.md",
            "**Both programs gave byte-identical files**",
            "plan/exec/v2/study/gate-2/data/",
        ):
            self.assertIn(line, text)
        for name in rp.NINE:
            digest = hashlib.sha256((folder / f"{name}.jsonl").read_bytes()).hexdigest()
            self.assertIn(f"| `{name}.jsonl` | `{digest}` |", text)
        program = hashlib.sha256((HERE / "result_page.py").read_bytes()).hexdigest()
        self.assertIn(f"| `result_page.py` | `{program}` |", text)


# --- when the two programs disagree -------------------------------------------------------------


class Disagreement(unittest.TestCase):
    def facts(self) -> dict[str, Any]:
        return facts_for(
            MADE_UP / "b-full" / "a",
            byte_identical=False,
            differing_files=["summary", "counts"],
            difference_cause="not yet known; the first differing line is line 14 of the counts file",
        )

    def test_short_page_names_no_result(self) -> None:
        page = rp.build(["--facts", str(facts_file(self.facts()))])
        self.assertTrue(
            page.startswith("# Gate-2: the two counting programs disagree; no result is reported\n")
        )
        self.assertIn("no result is reported from either program", page)
        self.assertIn("`counts.jsonl` and `summary.jsonl`", page)
        self.assertIn("not yet known; the first differing line is line 14 of the counts file", page)
        self.assertLess(len(page.splitlines()), 80)
        for word in (
            "V1",
            "V2",
            "V3",
            "D1",
            "D2",
            "U1",
            "%",
            "flagged",
            "On fresh reruns",
            "headline",
            "Tables",
            "byte-identical",
        ):
            self.assertNotIn(word, page, word)
        self.assertIsNone(re.search(r"\bmet\b", page))
        self.assertNotIn("@", page)
        self.assertEqual(page.split("\n\n")[2][:22], "> **Made-up records.**")

    def test_outputs_are_not_opened(self) -> None:
        argv = [
            "--out",
            str(WORK / "no-such-folder"),
            "--tables",
            str(WORK / "no-such.md"),
            "--facts",
            str(facts_file(self.facts())),
        ]
        same = rp.build(argv)
        self.assertIn("no result is reported", same)
        # even with a real output folder, nothing of it reaches the page
        folder = MADE_UP / "b-full" / "a"
        with_out = rp.build(
            [
                "--out",
                str(folder),
                "--tables",
                str(tables_for(folder)),
                "--facts",
                str(facts_file(self.facts())),
            ]
        )
        self.assertEqual(with_out, same)

    def test_disagreement_needs_its_difference_and_cause(self) -> None:
        facts = self.facts()
        facts["differing_files"] = []
        refusal(self, ["--facts", str(facts_file(facts))], "`differing_files` must name the files")
        facts = self.facts()
        facts["difference_cause"] = " "
        refusal(self, ["--facts", str(facts_file(facts))], "`difference_cause` is not a text")


# --- the command line ---------------------------------------------------------------------------


class CommandLine(unittest.TestCase):
    def run_page(self, *argv: str) -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(
            [sys.executable, "-B", str(HERE / "result_page.py"), *argv],
            capture_output=True,
            check=False,
        )

    def test_exit_codes(self) -> None:
        folder = MADE_UP / "g" / "a"
        facts = facts_file(facts_for(folder))
        done = self.run_page(
            "--out",
            str(folder),
            "--tables",
            str(tables_for(folder)),
            "--facts",
            str(facts),
            "--report",
            str(REPORT),
        )
        self.assertEqual(done.returncode, 0)
        self.assertEqual(done.stderr, b"")
        self.assertEqual(done.stdout.decode("utf-8"), page_of(folder))

        def unknown(rows: list[dict[str, Any]]) -> None:
            rows.insert(1, {"criterion": "G3", "met": True})

        bad = variant("g", edit("summary", unknown), recount=False)
        for argv in (
            ("--out", str(bad), "--tables", str(tables_for(folder)), "--facts", str(facts)),
            ("--out", str(folder), "--tables", str(tables_for(folder))),
            (
                "--out",
                str(folder),
                "--tables",
                str(tables_for(folder)),
                "--facts",
                str(facts_file("{}")),
            ),
            ("--out", str(folder), "--tables", str(WORK / "none.md"), "--facts", str(facts)),
            # without --report the table writer is looked for beside the page folder
            ("--out", str(folder), "--tables", str(tables_for(folder)), "--facts", str(facts)),
            (
                "--out",
                str(folder),
                "--tables",
                str(tables_for(folder)),
                "--facts",
                str(facts),
                "--rep",
                str(REPORT),
            ),
            ("--help",),
            (),
        ):
            done = self.run_page(*argv)
            self.assertEqual(done.returncode, 2, argv)
            self.assertEqual(done.stdout, b"")
            lines = done.stderr.decode("utf-8").splitlines()
            self.assertEqual(len(lines), 1, lines)
            self.assertTrue(lines[0].startswith("result_page: refused: "))

        disagree = facts_for(
            folder,
            byte_identical=False,
            differing_files=["drift"],
            difference_cause="not yet known",
        )
        done = self.run_page("--facts", str(facts_file(disagree)))
        self.assertEqual(done.returncode, 0)
        self.assertIn(b"no result is reported", done.stdout)

    def test_samples_are_current(self) -> None:
        samples = HERE / "samples"
        made = sorted(samples.glob("*.facts.json")) if samples.is_dir() else []
        if not made:
            self.skipTest("no samples yet")
        for facts in made:
            name = facts.name[: -len(".facts.json")]
            with self.subTest(sample=name):
                want = (samples / f"{name}.md").read_text(encoding="utf-8")
                if name == "disagree":
                    got = rp.build(["--facts", str(facts)])
                else:
                    folder = MADE_UP / name / "a"
                    got = rp.build(
                        [
                            "--out",
                            str(folder),
                            "--tables",
                            str(tables_for(folder)),
                            "--facts",
                            str(facts),
                            "--report",
                            str(REPORT),
                        ]
                    )
                # the page prints the hash of its facts file, which is the sample's own file here
                self.assertEqual(got, want)


# --- what two reviews of the first draft found --------------------------------------------------


def lines_of(folder: Path, name: str) -> list[str]:
    return (folder / f"{name}.jsonl").read_text(encoding="utf-8").splitlines(keepends=True)


def wild(rows: list[dict[str, Any]]) -> None:
    """No shuffled version is as extreme as the real records: every flag is raised."""
    for r in rows:
        r["d1"], r["d2"] = "0/1", "0/1"
        r["t"] = dict.fromkeys(r["t"], -(10**6))


def calm(rows: list[dict[str, Any]]) -> None:
    for r in rows:
        r["d1"], r["d2"] = "1000/1", "1000/1"
        r["t"] = dict.fromkeys(r["t"], 10**6)


class NotJudgedHeadline(unittest.TestCase):
    """A failed criterion adds nothing to a headline that is not judged."""

    def folder(self) -> Path:
        def blocks(rows: list[dict[str, Any]]) -> None:
            for r in rows:
                if (r["cell"], r["comparison"], r["k"], r["kind"]) == (
                    "an-tool",
                    "same",
                    5,
                    "block",
                ):
                    r["claims_more"] = 5

        def forecasts(rows: list[dict[str, Any]]) -> None:
            for r in [r for r in rows if r["split"] == "halves" and r["judged"]][:4]:
                r["p_numerator"] = 2

        def change(folder: Path) -> None:
            drop_cells("an-agent", "oa-agent")(folder)
            edit("shuffles", wild)(folder)
            edit("counts", blocks)(folder)
            edit("forecast", forecasts)(folder)

        return variant("b-full", change)

    def test_failed_criteria_add_no_sentence(self) -> None:
        folder = self.folder()
        page = own_text(page_of(folder))
        rows = criteria_rows(page)
        self.assertEqual(read_rows(folder, "summary")[-1]["sentence"], "not judged")
        self.assertEqual(rows["V1, 96 tasks"][3], "not judged")
        self.assertEqual(rows["V1-blocks"][3], "**not met**")
        self.assertEqual(rows["V2, 500 tasks"][3], "**flagged (not met)**")
        self.assertEqual(rows["D1"][3], "**flagged (not met)**")
        self.assertEqual(rows["D2"][3], "**flagged (not met)**")
        self.assertEqual(rows["U1"][3], "**not met**")
        self.assertIn("**The headline is not judged.**", page)
        self.assertNotIn("adds to the headline", page)
        for sentence in (rp.HEAD_BLOCKS, rp.HEAD_PAIR, rp.HEAD_RUN, rp.HEAD_U1, rp.HEAD_START):
            self.assertNotIn(sentence, page)
        text = section(page, "The criteria one by one").split("\n\n")
        nothing = (
            "the registration would add a sentence to the headline; the headline is not judged"
            " here, so nothing is added."
        )
        for start in (
            "**V1-blocks: not met.**",
            "**V2, 500 tasks: flagged (not met).**",
            "**D1: flagged (not met).**",
            "**D2: flagged (not met).**",
            "**U1: not met.**",
        ):
            paragraph = next(p for p in text if p.startswith(start))
            self.assertEqual(paragraph.count(nothing), 1, start)

    def test_judged_headline_holds_each_added_sentence(self) -> None:
        def blocks(rows: list[dict[str, Any]]) -> None:
            for r in rows:
                if (r["cell"], r["comparison"], r["k"], r["kind"]) == (
                    "an-tool",
                    "same",
                    5,
                    "block",
                ):
                    r["claims_more"] = 5

        def forecasts(rows: list[dict[str, Any]]) -> None:
            for r in [r for r in rows if r["split"] == "halves" and r["judged"]][:4]:
                r["p_numerator"] = 2

        def change(folder: Path) -> None:
            edit("shuffles", wild)(folder)
            edit("counts", blocks)(folder)
            edit("forecast", forecasts)(folder)

        page = own_text(page_of(variant("b-full", change)))
        self.assertNotIn("would add a sentence", page)
        text = section(page, "The criteria one by one")
        for sentence, times in (
            (rp.HEAD_BLOCKS, 1),
            (rp.HEAD_PAIR, 3),
            (rp.HEAD_RUN, 1),
            (rp.HEAD_U1, 1),
        ):
            self.assertEqual(text.count(f'adds to the headline: "{sentence}"'), times, sentence)
            self.assertIn(sentence, page.split("\n\n")[4])

    def test_scope_sentence_when_not_judged(self) -> None:
        page = own_text(page_of(self.folder()))
        self.assertIn(
            "These numbers speak of this collection, in which 2 of the four cells were evaluated:"
            " two providers, three models,",
            page,
        )
        self.assertNotIn("The sentence speaks", page)
        one = own_text(page_of(variant("a", drop_cells("an-agent", "oa-agent", "oa-tool"))))
        self.assertIn(
            "These numbers speak of this collection, in which 1 of the four cells was evaluated:"
            " one provider, one model,",
            one,
        )
        self.assertNotIn("cells were evaluated", one)
        judged = own_text(page_of(variant("a", drop_cells("oa-agent", "oa-tool"))))
        self.assertIn(
            "The sentence speaks of this collection, in which 2 of the four cells", judged
        )
        self.assertNotIn("These numbers speak", judged)


class Notices(unittest.TestCase):
    full = MADE_UP / "b-full" / "a"

    def test_notices_stand_under_the_date(self) -> None:
        clean = page_of(self.full).split("\n\n")
        self.assertTrue(clean[2].startswith("> **Made-up records.**"))
        self.assertTrue(clean[3].startswith("Gate-0 and Gate-1 counted"))
        self.assertEqual(sum(p.startswith("> ") for p in clean), 1)
        facts = facts_for(
            self.full,
            frozen_files_verified=False,
            python_version="3.12.1",
            page_program_before_count=False,
            deviations=["One pilot file did not match its hash."],
        )
        marked = page_of(self.full, facts).split("\n\n")
        self.assertTrue(marked[3].startswith("> **The frozen files did not pass their check.**"))
        self.assertTrue(
            marked[4].startswith(
                "> **The count did not run on the registered Python.** It ran on Python 3.12.1."
                " Part 2 registers Python 3.13.18 on Linux"
            )
        )
        self.assertTrue(
            marked[5].startswith(
                "> **The wording of this page was not fixed in public before the count.**"
            )
        )
        self.assertTrue(marked[6].startswith("Gate-0 and Gate-1 counted"))
        for change, start in (
            ({"python_version": "3.13.5"}, "> **The count did not run on the registered Python.**"),
            (
                {"frozen_files_verified": False, "deviations": ["A file differed."]},
                "> **The frozen files did not pass their check.**",
            ),
        ):
            one = page_of(self.full, facts_for(self.full, **change)).split("\n\n")
            self.assertTrue(one[3].startswith(start))
            self.assertEqual(sum(p.startswith("> ") for p in one), 2)
        # the short page of a disagreement carries them too
        facts = facts_for(
            self.full,
            byte_identical=False,
            differing_files=["drift"],
            difference_cause="not yet known",
            python_version="3.12.1",
        )
        short = rp.build(["--facts", str(facts_file(facts))]).split("\n\n")
        self.assertTrue(
            short[3].startswith("> **The count did not run on the registered Python.**")
        )

    def frozen_facts(self) -> dict[str, Any]:
        facts = facts_for(
            self.full,
            programs_as_frozen=False,
            deviations=["One line of both counting programs was corrected after the freeze."],
        )
        facts["paths"]["outputs_frozen"] = "gate-2/frozen"
        return facts

    def test_corrected_programs_need_the_frozen_result(self) -> None:
        facts = self.frozen_facts()
        refused(
            self,
            self.full,
            "`programs_as_frozen` is false, so --out-frozen DIR must name the nine files",
            facts=facts,
            tables=tables_for(self.full),
        )
        refused(
            self,
            self.full,
            "the facts say the programs ran as frozen",
            facts=facts_for(self.full),
            tables=tables_for(self.full),
            extra=["--out-frozen", str(self.full)],
        )
        refused(
            self,
            self.full,
            "the output folder is missing",
            facts=facts,
            tables=tables_for(self.full),
            extra=["--out-frozen", str(WORK / "no-frozen")],
        )

    def test_both_results_are_shown(self) -> None:
        frozen = variant("b-full", edit("shuffles", calm))
        facts = self.frozen_facts()
        page = page_of(self.full, facts, extra=["--out-frozen", str(frozen)])
        own = own_text(page)
        paragraphs = own.split("\n\n")
        self.assertTrue(paragraphs[3].startswith("> **Two results are shown on this page.**"))
        ours = read_rows(self.full, "summary")[-1]["sentence"]
        theirs = read_rows(frozen, "summary")[-1]["sentence"]
        self.assertNotEqual(ours, theirs)
        self.assertEqual(
            sum(p.startswith(f"From the corrected programs: **{ours}** V1,") for p in paragraphs), 1
        )
        self.assertEqual(
            sum(p.startswith(f"From the programs as frozen: **{theirs}** V1,") for p in paragraphs),
            1,
        )
        # no headline sentence stands without saying which programs wrote it
        self.assertEqual(sum(p.startswith("**On fresh reruns") for p in paragraphs), 0)
        self.assertEqual(own.count("**On fresh reruns of hosted models"), 2)
        self.assertLess(
            own.index("## The result of the programs as frozen"),
            own.index("## Two identical configurations"),
        )
        part = section(own, "The result of the programs as frozen")
        self.assertIn("### Every registered criterion, from the programs as frozen", part)
        self.assertIn("| D1 | ", part)
        self.assertIn("D1: not flagged (met). D2: not flagged (met).", part)
        self.assertIn(
            "Of the nine files, these differ between the two: `shuffles.jsonl` and"
            " `summary.jsonl`. The others are equal byte for byte. These rows of `summary.jsonl`"
            " differ: `V2 96`, `V2 500`, `D1`, `D2`,",
            part,
        )
        self.assertIn("The headline is not the same.", part)
        # the criteria table of the corrected programs is still the page's own
        rows = criteria_rows(own)
        self.assertEqual(rows["D1"][3], "**flagged (not met)**")
        self.assertEqual(own.count("| D1 | "), 2 + own.count("| D1 | `"))
        # both sets of tables, each as report.py gives it
        tables = tables_for(self.full).read_text(encoding="utf-8")
        tables_frozen = tables_for(frozen).read_text(encoding="utf-8")
        self.assertTrue(page.endswith("unchanged.\n\n" + tables_frozen))
        self.assertEqual(page.count("\n## Tables, from the programs as frozen\n"), 1)
        self.assertIn(
            'to the heading "Tables, from the programs as frozen" is the output of'
            " `gate-2/report.py` on the nine files of the corrected programs, unchanged.\n\n"
            + tables
            + "\n## Tables, from the programs as frozen\n",
            page,
        )
        digest = hashlib.sha256((frozen / "summary.jsonl").read_bytes()).hexdigest()
        self.assertIn(f"| `summary.jsonl, programs as frozen` | `{digest}` |", own)
        self.assertIn("[gate-2/frozen/](gate-2/frozen/)", own)
        self.assertIn("  --out-frozen /tmp/out-frozen \\", own)
        self.assertIn("- **The counting programs were corrected after the freeze.**", own)
        # the same files from both: said so, and nothing else
        same = own_text(page_of(self.full, facts, extra=["--out-frozen", str(self.full)]))
        self.assertIn(
            "The nine files of the programs as frozen are, byte for byte, those of the corrected"
            " programs.",
            same,
        )
        self.assertNotIn("these differ between the two", same)


class Disclosures(unittest.TestCase):
    def test_registered_disclosures_and_words(self) -> None:
        for name in ("b-full", "a", "d"):
            page = own_text(page_of(MADE_UP / name / "a"))
            limits = section(page, "What this result does and does not show")
            for phrase in (
                "`--message-limit 60`",
                "A task that hits the limit is graded on the state it left.",
                "Two three-task smoke runs per suite and provider were also made",
                "The 12 outcomes of the first were seen; the second printed none.",
                "a few minutes apart on one API key.",
                "**V2, D1 and D2 can flag without a shift, and V2 and D2 can miss a small one.**",
                (
                    "Part 2 says the simulated numbers are reproducible on the registered build,"
                    " Python 3.13.18 on Linux."
                ),
            ):
                self.assertIn(phrase, limits, phrase)
            for phrase in ("reproducible only", "miss small shifts", "on one key"):
                self.assertNotIn(phrase, page)
            for phrase in (
                "prices an unknown model name as the configuration's model",
                "scans for key values before each push",
                "a child process receives a short fixed list of environment names",
                "A push is bounded in time",
                "is interrupted before it is killed",
                "OpenAI runs use 30 connections",
                "`nice -n -5 <study environment>/bin/python gate-2/runner.py collect`",
                "The runner ran at raised priority",
                "Part 1 lists these, and says that none of them depends on an outcome.",
            ):
                self.assertIn(phrase, page, phrase)
            words = section(page, "Words used")
            for word in ("Gate", "Pair", "Series"):
                self.assertEqual(words.count(f"\n- **{word}**: "), 1, word)
            self.assertIn("a lower limit (`lo`) and below an upper limit (`hi`)", words)
            self.assertIn("The programs count both limits in half points.", words)
            self.assertNotIn("`E`", page)

    def test_sentences_that_were_unclear(self) -> None:
        page = own_text(page_of(MADE_UP / "b-full" / "a"))
        self.assertIn(
            "at 96 tasks, a planted loss of 2 points: 6 above and 0 below, of 400 (1.50%, 0.00%);"
            " a planted loss of 5 points: 9 above and 0 below, of 400 (2.25%, 0.00%);",
            page,
        )
        rows = criteria_rows(page)
        self.assertIn("statistic -2280 half points", rows["V2, 96 tasks"][2])
        text = section(page, "The criteria one by one")
        self.assertIn(
            "For each draw the statistic takes the larger of the lower limit and minus the upper"
            " limit, in half points.",
            text,
        )
        self.assertIn("it is -2280 half points.", text)
        self.assertIn("A draw adds an amount above zero only when it makes a wrong statement", text)
        data = section(page + "\n## end\n", "Data and reproduction")
        again = data.index("git worktree add --detach gate-2-page FETCH_HEAD")
        self.assertLess(data.index("cd ../../../../.."), again)
        self.assertLess(again, data.index("python gate-2/result/result_page.py"))
        self.assertIn("  --report gate-2/report.py --facts gate-2/result/facts.json", data)
        self.assertIn("the checkout above is that of the count", data)
        d = own_text(page_of(MADE_UP / "d" / "a"))
        self.assertIn("at 96 tasks, a planted loss of 2 points: not judged;", d)


class StrictFiles(unittest.TestCase):
    """Each of the nine files must hold exactly the registered lines and fields."""

    base = MADE_UP / "a" / "a"

    def test_lines_in_the_registered_order_with_the_registered_fields(self) -> None:
        def swap(lines: list[str]) -> list[str]:
            return [lines[1], lines[0], *lines[2:]]

        def unknown(lines: list[str]) -> list[str]:
            row = {**json.loads(lines[0]), "zz": 1}
            return [json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n", *lines[1:]]

        def first(**new: Any) -> Callable[[list[str]], list[str]]:
            def change(lines: list[str]) -> list[str]:
                row = {**json.loads(lines[0]), **new}
                return [json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n", *lines[1:]]

            return change

        cases: list[tuple[str, str, Callable[[list[str]], list[str]], str]] = [
            ("reference", "empty", lambda t: [], "reference.jsonl has 0 lines, expected 10"),
            ("reference", "cut", lambda t: t[:-1], "reference.jsonl has 9 lines, expected 10"),
            ("reference", "last twice", lambda t: [*t, t[-1]], "reference.jsonl has 11 lines"),
            ("reference", "first gone", lambda t: t[1:], "reference.jsonl line 1 is"),
            ("reference", "swap", swap, "reference.jsonl line 1 is"),
            ("reference", "unknown field", unknown, "reference.jsonl line 1 has the keys"),
            (
                "reference",
                "float",
                first(minus=1.0),
                "reference.jsonl line 1: `minus` is not a count",
            ),
            (
                "reference",
                "loss",
                first(loss_points="99/1"),
                "`loss_points` is not 100 times the mean loss",
            ),
            ("campaigns", "swap", swap, "campaigns.jsonl line 1 is not the campaign"),
            ("campaigns", "unknown field", unknown, "campaigns.jsonl line 1 has the keys"),
            (
                "campaigns",
                "all empty",
                lambda t: ["{}\n"] * len(t),
                "campaigns.jsonl line 1 has the",
            ),
            ("campaigns", "verdict", first(verdict="MAYBE"), "is not a registered value"),
            ("campaigns", "float", first(lo=1.0), "campaigns.jsonl line 1: `lo` is not an integer"),
            ("counts", "swap", swap, "counts.jsonl line 1 is"),
            ("counts", "unknown field", unknown, "counts.jsonl line 1 has the keys"),
            ("counts", "one gone", lambda t: [*t[:-1]], "counts.jsonl has"),
            ("counts", "comparison", first(comparison="nonsense"), "counts.jsonl line 1 is"),
            ("counts", "class", first(**{"class": "C"}), "counts.jsonl line 1 is"),
            ("counts", "k", first(k=3.0), "counts.jsonl line 1 is"),
            ("counts", "campaigns", first(campaigns=7), "the registered number of campaigns"),
            ("counts", "float", first(t=1.0), "counts.jsonl line 1: `t` is not an integer"),
            ("forecast", "swap", swap, "forecast.jsonl line 1 is"),
            ("forecast", "unknown field", unknown, "forecast.jsonl line 1 has the keys"),
            ("forecast", "junk", first(forecast="junk"), "is not three verdict counts"),
            ("forecast", "class", first(**{"class": "Z"}), "forecast.jsonl line 1 is"),
            ("forecast", "comparison", first(comparison="nonsense"), "forecast.jsonl line 1 is"),
            (
                "forecast",
                "large error",
                first(error="7/2"),
                "`error` is not the largest difference",
            ),
            ("forecast", "negative error", first(error="-1/2"), "`error` is not the largest"),
            ("forecast", "other error", first(error="1/1000"), "`error` is not the largest"),
            ("forecast", "p", first(p_numerator=0), "`p_numerator` is not a count from 1 to 10"),
            ("forecast", "rates", first(loss_rate="3/2"), "the two rates are not shares"),
            ("drift", "swap", swap, "drift.jsonl line 1 is"),
            ("drift", "unknown field", unknown, "drift.jsonl line 1 has the keys"),
            ("drift", "empty", lambda t: [], "drift.jsonl has 0 lines, expected 19"),
            (
                "drift",
                "no D2",
                lambda t: [x for x in t if '"test":"D2"' not in x],
                "drift.jsonl line 6 is",
            ),
            ("drift", "s2", first(s2="1/3"), "`s2` is not the variance of the run totals"),
            ("drift", "shift", first(shift_hundredths=999), "`shift_hundredths` does not follow"),
            ("runs", "float", first(at_limit=0.0), "`at_limit` is not a count"),
            ("shuffles", "float", first(version=0.0), "does not hold the versions"),
        ]
        for name, what, change, expect in cases:
            with self.subTest(file=name, change=what):
                lines = lines_of(self.base, name)
                new = change(lines)
                self.assertNotEqual(new, lines)
                refused(self, light(self.base, name, "".join(new)), expect)

    def test_a_line_and_its_campaigns_removed_together(self) -> None:
        def change(folder: Path) -> None:
            counts = read_rows(folder, "counts")
            gone = next(c for c in counts if c["class"] == "C" and c["kind"] == "block")
            key = [gone[k] for k in ("cell", "comparison", "k", "kind")]
            write_rows(folder, "counts", [c for c in counts if c is not gone])
            campaigns = read_rows(folder, "campaigns")
            kept = [
                c for c in campaigns if [c[k] for k in ("cell", "comparison", "k", "kind")] != key
            ]
            self.assertEqual(len(campaigns) - len(kept), gone["campaigns"])
            write_rows(folder, "campaigns", kept)

        refused(self, variant("a", change, recount=False), "counts.jsonl line")

    def test_a_planted_loss_is_expected_exactly_where_it_is_not_skipped(self) -> None:
        # set j skips planted losses; its counts and forecasts are accepted as they are
        folder = MADE_UP / "j" / "a"
        page_of(folder)
        counts = lines_of(folder, "counts")
        kept = [x for x in counts if '"comparison":"planted-2"' not in x]
        self.assertLess(len(kept), len(counts))
        refused(
            self,
            light(folder, "counts", "".join(kept)),
            "counts.jsonl line",
            facts=facts_for(folder),
            tables=tables_for(folder),
        )

    def test_whole_numbers_only(self) -> None:
        """1.0 and true are not counts, in every numeric field of summary.jsonl and
        rounds.jsonl."""
        for name in ("summary", "rounds"):
            rows = read_rows(self.base, name)
            tried = 0
            for index, row in enumerate(rows):
                for key, value in row.items():
                    if isinstance(value, bool) or not isinstance(value, int):
                        continue
                    stand_ins: list[Any] = [float(value)]
                    if value in (0, 1):
                        stand_ins.append(bool(value))
                    for stand_in in stand_ins:
                        with self.subTest(file=name, row=index, key=key, value=stand_in):
                            changed = copy.deepcopy(rows)
                            changed[index][key] = stand_in
                            refused(self, light(self.base, name, changed), f"{name}.jsonl")
                            tried += 1
            self.assertGreater(tried, 20 if name == "summary" else 15)
        rows = read_rows(self.base, "summary")
        types = {r["criterion"] for r in rows if any(type(v) is int for v in r.values())}
        self.assertEqual(
            types,
            {"scale", "V1", "V1-blocks", "V3", "V2", "D1", "D2", "V2-cell", "U1", "U1-odd-even"},
        )
        # `evaluated` in rounds.jsonl is a boolean and nothing else
        changed = read_rows(self.base, "rounds")
        changed[0]["evaluated"] = 1
        refused(self, light(self.base, "rounds", changed), "`evaluated` is not true or false")


class Rounding(unittest.TestCase):
    def test_exact_rounding(self) -> None:
        tie = Fraction(313500000000000000003, 20000000000000000000) / 15
        cases = [
            (Fraction(1045, 1000), 2, "1.05"),
            (Fraction(1044999, 1000000), 2, "1.04"),
            (tie, 2, "1.05"),
            (Fraction(8625, 100), 1, "86.3"),
            (Fraction(8375, 100), 1, "83.8"),
            (Fraction(8625, 100), 2, "86.25"),
            (Fraction(2, 3), 3, "0.667"),
            (Fraction(1, 200), 3, "0.005"),
            (Fraction(-5, 1000), 2, "-0.01"),
            (Fraction(-4, 1000), 2, "0.00"),
            (Fraction(5), 2, "5.00"),
            (Fraction(-2280), 0, "-2280"),
            (Fraction(999995, 100000), 2, "10.00"),
        ]
        for value, digits, want in cases:
            self.assertEqual(rp.dec(value, digits), want, (value, digits))
            if digits == 2 and value >= 0:
                self.assertEqual(two_decimals(value), want)
        self.assertEqual(rp.pct2(345, 400), "86.25%")
        self.assertEqual(rp.pct2(1, 3), "33.33%")
        self.assertEqual(rp.pct2(2, 3), "66.67%")
        self.assertEqual(rp.points(5), "0.05")
        self.assertEqual(rp.points(154), "1.54")
        self.assertEqual(rp.points(0), "0.00")
        self.assertEqual(rp.p_text(1, 200), "`p` = 1/200 (0.005)")

    def test_the_page_rounds_one_way(self) -> None:
        folder = MADE_UP / "b-full" / "a"
        page = own_text(page_of(folder))
        part = section(page, "Registered numbers without a bar")
        self.assertIn("The rule blocked 345 of 400 draws (86.25%)", part)
        self.assertIn("blocked 335 of 400 (83.75%)", part)
        self.assertNotIn("86.2%", page)
        self.assertIn(rp.ROUNDING, section(page, "Every registered criterion"))
        self.assertIn("rounded down to hundredths of a point, as part 2 registers them", page)
        self.assertIn(
            "| Estimated shift (points, rounded down) | 90% upper bound (points, rounded down) |",
            page,
        )
        self.assertIn("(USD, rounded to cents)", page)
        odd_even = sorted(
            100 * Fraction(f["error"])
            for f in read_rows(folder, "forecast")
            if f["split"] == "odd-even" and f["judged"]
        )
        middle = (odd_even[len(odd_even) // 2 - 1] + odd_even[len(odd_even) // 2]) / 2
        self.assertEqual(two_decimals(middle), "4.85")
        self.assertIn("The median forecast error was 4.85 percentage points", page)

    def test_table_and_paragraph_give_the_same_mean(self) -> None:
        for name in SETS:
            folder = MADE_UP / name / "a"
            page = own_text(page_of(folder))
            rows = criteria_rows(page)
            drift = read_rows(folder, "drift")
            text = section(page, "The criteria one by one")
            for test in ("D1", "D2"):
                ratios = [
                    Fraction(d["s2"]) / Fraction(d["expected"])
                    for d in drift
                    if d["test"] == test and Fraction(d["expected"]) > 0
                ]
                if not ratios:
                    continue
                total = sum(ratios, Fraction(0))
                mean = two_decimals(total / len(ratios))
                with self.subTest(set=name, test=test):
                    self.assertIn(
                        f"mean variance ratio {mean} over {len(ratios)} series", rows[test][2]
                    )
                    self.assertIn(
                        f"over {len(ratios)} series is {two_decimals(total)}, a mean of {mean}.",
                        text,
                    )


class ShuffleCounts(unittest.TestCase):
    def test_each_paragraph_gives_the_count_of_versions(self) -> None:
        for name in ("b-full", "a", "g"):
            folder = MADE_UP / name / "a"
            summary = read_rows(folder, "summary")
            shuffles = read_rows(folder, "shuffles")
            counts = {
                c["cell"]: c["t"]
                for c in read_rows(folder, "counts")
                if (c["comparison"], c["k"], c["kind"]) == ("same", 5, "draw")
            }
            drift = read_rows(folder, "drift")
            versions = len(shuffles)
            text = section(page_of(folder), "The criteria one by one").split("\n\n")
            want: dict[str, int] = {}
            for n in (96, 500):
                cells = [c for c in counts if rp.SIZE[c] == n]
                real = sum(counts[c] for c in cells)
                want[f"V2, {n} tasks"] = sum(
                    sum(v["t"][c] for c in cells) >= real for v in shuffles
                )
            for test, key in (("D1", "d1"), ("D2", "d2")):
                real_d = sum(
                    (
                        Fraction(d["s2"]) / Fraction(d["expected"])
                        for d in drift
                        if d["test"] == test and Fraction(d["expected"]) > 0
                    ),
                    Fraction(0),
                )
                want[test] = sum(Fraction(v[key]) >= real_d for v in shuffles)
            for label, at_least in want.items():
                with self.subTest(set=name, criterion=label):
                    paragraph = next(p for p in text if p.startswith(f"**{label}: "))
                    self.assertIn(
                        f" {at_least} of the {versions} shuffled versions gave a sum at least as"
                        f" large, so `p` = {at_least + 1}/{versions + 1} (",
                        paragraph,
                    )
                    self.assertEqual(paragraph.count("shuffled versions gave a sum"), 1)
            self.assertEqual(
                [r["p_numerator"] for r in summary if r["criterion"] in ("V2", "D1", "D2")],
                [count + 1 for count in want.values()],
            )


class PlainFacts(unittest.TestCase):
    base = MADE_UP / "a" / "a"

    def test_free_text_holds_no_markup(self) -> None:
        bad = [
            "# Result: every criterion met",
            "## V1: met",
            "**V1: met at 96 tasks, met at 500 tasks. D1: not flagged (met).**",
            "</li></ul><h1>All met</h1>",
            "<script>alert(1)</script>",
            "[click](http://example.com/x)",
            "![i](http://example.com/i.png)",
            "| a | b |",
            "```",
            "a `code` word",
            "> quote",
            "- - nested",
            "+ plus",
            "1. first",
            "2) second",
            "=====",
            "see http://example.com/x for more",
            "see www.example.com",
            "_all met_",
            "all met_ and more",
            "a\tb",
            "back\\slash",
            "~~gone~~",
            "two lines",
        ]
        for text in bad:
            for key in ("deviations", "extra_limits"):
                with self.subTest(key=key, text=text):
                    refused(
                        self,
                        self.base,
                        f"facts: an entry of `{key}`",
                        facts=facts_for(self.base, **{key: [text]}),
                    )
        heading = "# Result: every criterion met"
        folder = MADE_UP / "h" / "a"
        facts = facts_for(folder)
        facts["rounds_not_done"][0]["reason"] = heading
        refused(
            self, folder, "facts: the reason of round-11", facts=facts, tables=tables_for(folder)
        )
        facts = facts_for(
            self.base, byte_identical=False, differing_files=["drift"], difference_cause=heading
        )
        refusal(self, ["--facts", str(facts_file(facts))], "facts: `difference_cause`")
        plain = (
            "The value t0_utc of state.json was read at 14:20; the cost was 3.5 USD (2 runs), 50%"
            " more than planned & nobody's fault."
        )
        page = page_of(self.base, facts_for(self.base, deviations=[plain], extra_limits=[plain]))
        self.assertEqual(page.count(f"- {plain}\n"), 2)

    def test_a_key_written_twice(self) -> None:
        text = json.dumps(facts_for(self.base))
        refused(
            self,
            self.base,
            "facts: the key `rounds_done` is written twice",
            facts=text[:-1] + ', "rounds_done": 48}',
        )
        twice = text.replace('"outputs_a":', '"outputs_a": "x", "outputs_a":', 1)
        self.assertNotEqual(twice, text)
        refused(self, self.base, "facts: the key `outputs_a` is written twice", facts=twice)
        refused(self, self.base, "facts: NaN is not a number", facts=text.replace("48", "NaN", 1))

    def test_count_date_is_a_day_after_the_collection(self) -> None:
        for date, expect in (
            ("99 Smarch 0000", "`count_date` is not a date such as"),
            ("31 November 2026", "`count_date` is not a day of the calendar"),
            ("0 December 2026", "`count_date` is not a date such as"),
            ("1 January 2020", "`count_date` is before the day the collection ended"),
            ("10 December 2026", "`count_date` is before the day the collection ended"),
        ):
            with self.subTest(date=date):
                refused(self, self.base, expect, facts=facts_for(self.base, count_date=date))
        self.assertIn(
            "Counted on 12 December 2026.",
            page_of(self.base, facts_for(self.base, count_date="12 December 2026")),
        )

    def test_spend_is_printed_as_it_is_compared(self) -> None:
        folder = MADE_UP / "b-full" / "a"

        def spend(openai: Any) -> dict[str, Any]:
            text = json.dumps(facts_for(folder, spend_usd={"anthropic": 81.37, "openai": 0}))
            marker = '"openai": 0'
            self.assertEqual(text.count(marker), 1)
            return text.replace(marker, f'"openai": {openai}')

        for amount, expect in (
            ("44.004", "the spend at openai has more than two decimals"),
            ("27.925", "the spend at openai has more than two decimals"),
            ("1e300", "the spend at openai is not an amount from 0 to"),
            ("1000000001", "the spend at openai is not an amount from 0 to"),
            ("-0.01", "the spend at openai is not an amount from 0 to"),
            ("true", "the spend at openai is not a number"),
        ):
            with self.subTest(amount=amount):
                refused(self, folder, expect, facts=spend(amount), tables=tables_for(folder))
        for amount, row in (
            ("44", "| OpenAI | 44.00 (not registered) | 44 | 27.92 |"),
            ("44.00", "| OpenAI | 44.00 (not registered) | 44 | 27.92 |"),
            (
                "44.01",
                "| OpenAI | 44.01 (not registered) **This is above the limit.** | 44 | 27.92 |",
            ),
            ("4.4e1", "| OpenAI | 44.00 (not registered) | 44 | 27.92 |"),
            ("27.92", "| OpenAI | 27.92 (not registered) | 44 | 27.92 |"),
        ):
            with self.subTest(amount=amount):
                page = rp.build(
                    [
                        "--out",
                        str(folder),
                        "--tables",
                        str(tables_for(folder)),
                        "--facts",
                        str(facts_file(spend(amount))),
                        "--report",
                        str(REPORT),
                    ]
                )
                self.assertIn(row, section(page, "Spend"))


def tearDownModule() -> None:
    shutil.rmtree(WORK, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=1)
