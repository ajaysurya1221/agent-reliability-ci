"""Write docs/results/compare-check.md from the two result files next to this script.

Usage: page.py count   counts the public Terminal-Bench pairs again into terminal-bench.json
       page.py write   writes the page from results.json and terminal-bench.json
"""

# The page text is easier to read unwrapped here. _wrapped() sets its lines.
# ruff: noqa: E501
from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from fractions import Fraction
from itertools import combinations
from pathlib import Path
from textwrap import fill
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import run  # noqa: E402

from arci.compare.bounds import TOUCH, lower, upper  # noqa: E402

PAGE = run.ROOT / "docs/results/compare-check.md"
RESEARCH = "../../research/compare-check"
REPO = "https://github.com/ajaysurya1221/agent-reliability-ci"
SIDE = Fraction(1, 40)
FEW = 10
# The counts of the first registered run, on commit 023474b2.
FIRST_RUN = "9ca8239dc3b89b46e5ad967e9a33037b9df1b6f15308553c00bb9d1793c78dcc"
METHODS = ("main", "plain", "strict")


# --- public Terminal-Bench pairs


def _settled(worst: Sequence[Fraction], best: Sequence[Fraction]) -> str:
    if lower(worst) > TOUCH:
        return "better"
    return "worse" if upper(best) < -TOUCH else "cannot tell"


def _by_chance(changes: Sequence[int]) -> Fraction:
    """The usual exact paired test: how often random signs give a sum at least this high."""
    ways = Counter({0: 1})
    moved = [abs(change) for change in changes if change]
    for size in moved:
        ways = Counter(
            {
                total: ways[total - size] + ways[total + size]
                for total in {*(t - size for t in ways), *(t + size for t in ways)}
            }
        )
    found = sum(changes)
    return Fraction(sum(n for total, n in ways.items() if total >= found), 2 ** len(moved))


def count(marks: Mapping[str, Mapping[str, str]]) -> dict[str, int]:
    """What three ways of treating missing grades say about every pair of submissions."""
    counts, decided = Counter[str](), hashlib.sha256()
    every = "".join(text for tests in marks.values() for text in tests.values())
    counts["runs"], counts["runs without a grade"] = len(every), every.count("E")
    lost_by = {name: "".join(tests.values()).count("E") for name, tests in marks.items()}
    many = {name for name, tests in marks.items() if lost_by[name] > len(tests) / 2}
    counts["submissions"], counts["over a tenth missing"] = len(marks), len(many)
    counts["over a tenth missing, runs without a grade"] = sum(lost_by[name] for name in many)
    for first, second in combinations(sorted(marks), 2):
        counts["pairs"] += 1
        pairs = [(old, marks[second][name]) for name, old in marks[first].items()]
        complete = all("E" not in old + new for old, new in pairs)
        worst = [new.count("P") - old.count("P") - old.count("E") for old, new in pairs]
        best = [new.count("P") + new.count("E") - old.count("P") for old, new in pairs]
        word = _settled([Fraction(x, 5) for x in worst], [Fraction(x, 5) for x in best])
        counts["counted both ways, settled"] += word != "cannot tell"
        if complete:
            counts["complete pairs"] += 1
            counts["complete pairs, settled"] += word != "cannot tell"
        graded = [
            Fraction(new.count("P"), 5 - new.count("E"))
            - Fraction(old.count("P"), 5 - old.count("E"))
            for old, new in pairs
            if old != "EEEEE" and new != "EEEEE"
        ]
        ignored = _settled(graded, graded)
        clear, undone = ignored != "cannot tell", ignored not in ("cannot tell", word)
        counts["ignored, settled"] += clear
        counts["ignored, settled, could be undone"] += undone
        fails = [Fraction(new.count("P") - old.count("P"), 5) for old, new in pairs]
        as_fails = _settled(fails, fails)
        counts["undone, same winner if missing is a fail"] += undone and as_fails == ignored
        if undone:
            # Every gap goes against the winner. Can the other side win, or at least be ahead?
            against = [Fraction(x, 5) for x in (worst if ignored == "better" else best)]
            counts["undone, other winner"] += _settled(against, against) != "cannot tell"
            lead = sum(against) if ignored == "better" else -sum(against)
            counts["undone, other side could be ahead"] += lead < 0
        counts["ignored, a test left out"] += len(graded) < len(pairs)
        counts["ignored, most tests left out"] = max(
            counts["ignored, most tests left out"], len(pairs) - len(graded)
        )
        decided.update(f"{first},{second},{ignored},{word},{as_fails}\n".encode())
        for part, member in (
            ("without the over a tenth", not many & {first, second}),
            ("at most 10 missing each", max(lost_by[first], lost_by[second]) <= FEW),
        ):
            counts[f"{part}, pairs"] += member
            counts[f"{part}, settled"] += member and clear
            counts[f"{part}, could be undone"] += member and undone
        if _by_chance(worst) <= SIDE or _by_chance([-change for change in best]) <= SIDE:
            counts["usual paired test, settled"] += 1
        passes = [sum(side.count("P") for side in half) for half in zip(*pairs, strict=True)]
        lost = [sum(side.count("E") for side in half) for half in zip(*pairs, strict=True)]
        runs = 5 * len(pairs)
        rates = [Fraction(p, runs - e) for p, e in zip(passes, lost, strict=True)]
        if (rates[1] - rates[0]) * (passes[1] - passes[0]) < 0:
            counts["rate and passes disagree"] += 1
            counts["rate and passes disagree, settled"] += word != "cannot tell"
    # The website counts again in JavaScript. One number shows that all pairs agree.
    counts["fingerprint of all pairs"] = int(decided.hexdigest()[:12], 16)
    return dict(sorted(counts.items()))


# --- the page


def _table(head: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    lines = [head, ["---", *["---:"] * (len(head) - 1)], *rows]
    return "\n".join("| " + " | ".join(line) + " |" for line in lines)


def _percent(value: Fraction) -> str:
    return f"{float(value):.1f}%"


def _wrapped(text: str) -> str:
    """Wrap the prose again, because numbers of any length were put into it."""
    blocks: list[str] = []
    for block in text.split("\n\n"):
        if block.startswith(("#", "|", "```")):
            blocks.append(block)
            continue
        items = block.replace("\n- ", "\n\0- ").split("\n\0")
        blocks.append(
            "\n".join(
                fill(
                    " ".join(item.split()),
                    100,
                    subsequent_indent="  " if item.startswith("- ") else "",
                    break_long_words=False,
                    break_on_hyphens=False,
                )
                for item in items
            )
        )
    return "\n\n".join(blocks).rstrip("\n") + "\n"


def render(results: Mapping[str, Any], pairs: Mapping[str, int]) -> str:
    cells = {(cell["situation"], cell["tests"], cell["change"]): cell for cell in results["cells"]}
    verdicts = run.judge(results)
    whole = not run.unregistered(results)
    go = whole and all(met for *_, met in verdicts)

    def sizes(situation: str) -> tuple[int, ...]:
        return (3,) if situation == "three tests" else run.SIZES

    def false(situations: Sequence[str]) -> str:
        return _table(
            ["Situation", "Tests", "`arci compare`", "Plain script", "Strict script"],
            [
                [
                    name,
                    str(size),
                    *(
                        _percent(max(run._false(cells[name, size, kind], way) for kind in run.ZERO))
                        for way in METHODS
                    ),
                ]
                for name in situations
                for size in sizes(name)
            ],
        )

    def right(situations: Sequence[str]) -> str:
        head = ["Situation", "Tests", "+20: `arci`", "+20: plain", "+20: strict"]
        head += ["-20: `arci`", "-20: second answer", "-20: plain", "-20: strict"]
        return _table(
            head,
            [
                [
                    name,
                    str(size),
                    *(_percent(run._right(cells[name, size, "better"], way)) for way in METHODS),
                    *(
                        _percent(run._right(cells[name, size, "worse"], way))
                        for way in ("main", "second", "plain", "strict")
                    ),
                ]
                for name in situations
                for size in sizes(name)
            ],
        )

    hidden = [name for name in run.FORMATS if name not in (*run.VISIBLE, run.NO_RUNS)]
    limits = _table(
        ["Check", "Found", "Limit"],
        [[name, found, "met" if met else "**missed**"] for name, found, met in verdicts],
    ).replace("| --- | ---: | ---: |", "| --- | --- | --- |")
    total = sum(cell["comparisons"] for cell in results["cells"])
    visible = sum(
        cell["comparisons"]
        for cell in results["cells"]
        if cell["situation"] in (*run.VISIBLE, run.NO_RUNS)
    )
    gaps = _percent(Fraction(100 * pairs["runs without a grade"], pairs["runs"]))
    settled, usual = pairs["counted both ways, settled"], pairs["usual paired test, settled"]
    undone, opposite = pairs["ignored, settled, could be undone"], pairs["rate and passes disagree"]
    headline = (
        "Yes, by the limits set before the run."
        if go
        else "No. It missed a limit that was set before the run."
    )
    real = _table(
        ["Missing grades are", "Settled"],
        [
            ["a reason to refuse the pair", str(pairs["complete pairs, settled"])],
            [
                "ignored",
                f"{pairs['ignored, settled']:,}, and the missing grades could undo {undone} of them",
            ],
            ["counted both ways, as `arci compare` does", f"{settled:,}"],
        ],
    )
    over = {3: "Three"}[pairs["over a tenth missing"]]
    none = {0: "none"}[pairs["undone, other winner"]]
    uneven = _table(
        ["Submissions compared", "Pairs", "Clear winners, gaps left out", "Could be undone"],
        [
            [
                name,
                f"{pairs[whole]:,}",
                f"{pairs[clear]:,}",
                f"{pairs[lost]}, 1 in {round(pairs[clear] / pairs[lost])}",
            ]
            for name, whole, clear, lost in (
                (
                    f"All {pairs['submissions']}",
                    "pairs",
                    "ignored, settled",
                    "ignored, settled, could be undone",
                ),
                *(
                    (label, f"{part}, pairs", f"{part}, settled", f"{part}, could be undone")
                    for label, part in (
                        ("Without those three", "without the over a tenth"),
                        (
                            f"At most {FEW} of 445 grades missing on each side",
                            "at most 10 missing each",
                        ),
                    )
                ),
            )
        ],
    )
    counted = {name: results[name] for name in ("public", "hidden", "cells")}
    if hashlib.sha256(json.dumps(counted, sort_keys=True).encode()).hexdigest() != FIRST_RUN:
        raise ValueError("the second run differs from the first: say on the page where and why")
    same = "Every count is the same as in the first."
    text = f"""# Does `arci compare` earn its place?

Result of 25 December 2026. [Registration]({RESEARCH}/REGISTRATION.md),
[raw counts]({RESEARCH}/results.json), [design record 0044](../design/0044-compare-saved-results.md)

**{headline}** `arci compare` reads two saved results, tries each missing grade both as the
best and as the worst result, and says better, worse or cannot tell. It was tried on {total:,} comparisons with made-up results, written to
files the way real tools write them. {visible:,} of them count for the limits, next to public files.
The others hold faults that leave no mark in a file. Two simple scripts saw the same results. The plain script matches
the tests by name, averages what is graded and uses an exact sign test. The strict script does the
same, but refuses any gap.

## The limits

{limits}

A false winner is a winner in a comparison where nothing changed on average, or the wrong one.
"Cannot tell" and a refusal are neither right nor false. Two rows compare right answers with those of
another method, so "96% as many" is not a chance of 96%. The tables below show how often each method is
right. Each of their cells holds 1,000 comparisons.

## False winners when nothing changed on average

The worse of two cases: no test changed, or half the tests got better and half got worse.

{false(run.VISIBLE)}

## Right answers when NEW is truly 20 points better or worse

{right(run.VISIBLE)}

The price of the safe answer is in this table. On complete files with 60 tests the plain script finds
a true change more often. When the failures of NEW crash or vanish, the first answer almost never says
"worse", because each missing grade could have been a pass. That is what the second answer is for.
When a judge fails on a quarter of the runs, `arci compare` almost never settles anything.

## Faults that leave no mark

A judge that is down and saves a zero, a changed check without a version, a test gone from both files
without a list, a rerun that replaced the failed run. No reader of the file can see them, so they did
not decide. **They fool `arci compare` too.** False winners when nothing changed on average:

{false(hidden)}

## Real results: public Terminal-Bench submissions

These are {pairs["pairs"]:,} pairs of public submissions with 89 tests each and five runs per test,
from the [table of an earlier review](../../research/independent-review-2026-12/data/). The table holds
75 submissions, and 64 of them count here. Three ran each test only once. In eight, the checksum of at
least one test differs from the usual one. Two have more than five runs on some tests, and their first
five count. When missing grades are ignored, a test that one side has no grade for is left out. That is
at most {pairs["ignored, most tests left out"]} of the 89.

**Only {gaps} of these runs have no grade, and they could undo {undone} of the
{pairs["ignored, settled"]:,} clear winners that you get when you leave them out. That is 1 in
{round(pairs["ignored, settled"] / undone)}.** Only {pairs["complete pairs"]} pairs have every grade. "Settled" means better or worse. All three rows use
the range of `arci compare`. No other tool was run.

{real}

- In {opposite} pairs, dividing all passes by all graded runs puts a different submission ahead than
  counting the passes does. `arci compare` settles {pairs["rate and passes disagree, settled"]} of them.
- The usual exact paired test, with missing grades at their worst, settles {usual:,} pairs. That is
  {usual - settled} more. It is exact when no test behaves differently, so that OLD and NEW could be
  exchanged within each test. It is not proven when only the average did not move, because some tests
  improved and others got worse.

**The gaps are uneven.** {over} of the {pairs["submissions"]} submissions each lack more than a tenth of their grades.
Together they hold {pairs["over a tenth missing, runs without a grade"]} of the {pairs["runs without a grade"]} missing grades. Without them, fewer winners could be undone:

{uneven}

**Undone means undecided.** However the gaps are filled, the other side becomes the clear winner in {none} of the
{undone} pairs. In {pairs["undone, other side could be ahead"]} of them it could be ahead. In the other {undone - pairs["undone, other side could be ahead"]} the winner stays ahead however the gaps are filled, but no longer clearly if all of them go against it. If
every missing grade counts as a fail, {pairs["undone, same winner if missing is a fail"]} of the {undone} winners stay and the other {undone - pairs["undone, same winner if missing is a fail"]} become "cannot
tell". I added this and the table above after the run, on 25 December 2026.

The counts of pairs in the first table were known before the registration. They describe the submissions as published, and they
are not a ranking of the agents. The 95% is meant for one comparison, planned in advance, of independent
tests. Here the same rule describes 2,016 pairs that share submissions. A benchmark can have its own rule for runs without a grade, such as
counting them as fails.

## What was seen before, and what changed on the way

- A rough copy of the rules had met the simulated limits on 25 December 2026, before the registration.
- The test script had two trials with other seeds and 40 comparisons per cell. The first met every
  limit. The second missed one, on 60 complete tests, with 42% where half was needed.
- Four reviews of the command and of the script came before the first run. The faults they found were
  fixed first, and no number in a limit was changed. The Reading limit was reworded twice: it leaves
  out the faults that no file can show, and it checks the grades test by test.
- The run was done twice with the same seeds. The first, on commit
  [023474b2]({REPO}/commit/023474b2), met every limit. Three more reviews then changed the advice,
  several refusals and one rule: a table without an `outcome` and without a `score` column is refused.
  So the whole run was repeated. This page shows the second run. {same}
- The narrowest limit was the second answer at 60 tests, when failures are gone from NEW: 91% where
  90% was needed.
- The made-up results are simple: pass or fail, one run per test, independent tests. Real tests can
  fail together, and then the 95% does not hold.

## Do it again

```sh
python -B research/compare-check/run.py all --out results.json
python -B research/compare-check/run.py judge results.json
python -B research/compare-check/page.py count
python -B research/compare-check/page.py write
```

The first command took 78 minutes with 9 workers. A slice of it runs in the test suite on every
change.
"""
    return _wrapped(text)


def main(argv: Sequence[str]) -> int:
    counts = HERE / "terminal-bench.json"
    if list(argv) == ["count"]:
        counts.write_text(
            json.dumps(count(run.terminal_bench()), indent=1) + "\n", encoding="utf-8", newline="\n"
        )
        return 0
    if list(argv) == ["write"]:
        results = json.loads((HERE / "results.json").read_text("utf-8"))
        page = render(results, json.loads(counts.read_text("utf-8")))
        PAGE.write_text(page, encoding="utf-8", newline="\n")
        return 0
    print(__doc__)
    return 3


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
