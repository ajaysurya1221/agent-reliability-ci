"""Second implementation: reconstruct every first crossing without ARCI or the audit modules."""

from __future__ import annotations

import csv
import gzip
import io
import json
from collections import Counter, defaultdict
from datetime import UTC, datetime
from fractions import Fraction
from functools import cache
from hashlib import sha256
from itertools import combinations
from math import ceil, comb
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
INPUT = ROOT.parent / "independent-review-2026-12/data/tb2_trials.csv.gz"
EXPECTED = "f4740bb8b48ad7b2388379b536c3fc25527b3717a912153f93ccc8e41ee7430c"
# Each round is a pair of 89-bit masks: pass and ungraded.
Arm = list[tuple[int, int]]
MARGINS = {"10pt": 10, "5pt": 20, "2pt": 50, "screen": 1000}


def inputs(report: dict[str, Any]) -> dict[str, Arm]:
    raw = INPUT.read_bytes()
    assert sha256(raw).hexdigest() == EXPECTED == report["source"]["sha256"]
    table: dict[str, dict[str, list[tuple[datetime, int]]]] = defaultdict(lambda: defaultdict(list))
    count = 0
    for r in csv.DictReader(io.StringIO(gzip.decompress(raw).decode())):
        task = r["task"].split("/")[-1].replace("install-windows-3-11", "install-windows-3.11")
        when = datetime.fromisoformat(r["started_at"])
        if when.tzinfo is None:
            when = when.replace(tzinfo=UTC)
        value = -1 if not r["reward"] else int(float(r["reward"]))
        table[r["submission"]][task].append((when, value))
        count += 1
    assert (len(table), count) == (75, 32803)
    tasks = report["tasks"]
    assert len(tasks) == 89 and len(set(tasks)) == 89
    valid = sorted(
        n
        for n, groups in table.items()
        if set(groups) == set(tasks) and all(len(v) >= 5 for v in groups.values())
    )
    assert len(valid) == 72
    arms: dict[str, Arm] = {}
    for i, (s, name) in enumerate(zip(report["submissions"], valid, strict=True), 1):
        assert s["name"] == name and s["id"] == f"s{i:02d}"
        sample = [[v for _, v in sorted(table[name][t])[:5]] for t in tasks]
        assert [x.count(1) for x in sample] == s["n_pass"]
        assert [x.count(-1) for x in sample] == s["n_error"]
        rounds: Arm = []
        for j, col in enumerate(zip(*sample, strict=True)):
            p = sum(1 << slot for slot, v in enumerate(col) if v == 1)
            e = sum(1 << slot for slot, v in enumerate(col) if v == -1)
            assert p.bit_count() == s["round_passes"][j]
            assert e.bit_count() == s["round_errors"][j]
            rounds.append((p, e))
        assert sum(p.bit_count() for p, _ in rounds) == s["passes"]
        assert sum(e.bit_count() for _, e in rounds) == s["errors"]
        arms[s["id"]] = rounds
    return arms


@cache
def powers(base: int) -> tuple[int, ...]:
    return tuple(base**j for j in range(446))


def hit(b: int, sign: int, loss: int, tie: int, win: int) -> bool:
    """Common denominator for delta=1/b, stakes 1/4 and 2/4, threshold 40."""
    d = 4 * (b - sign)
    total = 0
    for q in (sign, 2 * sign):
        total += powers(d + q * (1 - b))[loss] * powers(d + q)[tie] * powers(d + q * (1 + b))[win]
    return total >= 80 * powers(d)[loss + tie + win]


def verify_path(
    a: Arm, b: Arm, record: dict[str, Any], prefix: str = "", *, aa: bool = False
) -> None:
    scope = {k: d for k, d in MARGINS.items() if not (aa and k == "screen")}
    pending = set(scope)
    failures = losses = wins = 0
    error_at = 0
    for i, ((old, u), (new, v)) in enumerate(zip(a, b, strict=True), 1):
        mask = u | v
        failures += mask.bit_count()
        if not error_at and failures > ceil(89 * len(a) / 100):
            error_at = i
        losses += (old & ~(mask | new)).bit_count()
        wins += (new & ~(mask | old)).bit_count()
        ties = i * 89 - losses - wins - failures
        for key in tuple(pending):
            denom = scope[key]
            if hit(denom, 1, losses + failures, ties, wins):
                verdict = "PASS"
            elif hit(denom, -1, losses, ties, wins + failures):
                verdict = "BLOCK"
            elif i < len(a):
                continue
            else:
                verdict = "INCONCLUSIVE"
            pending.remove(key)
            for treatment in ("default_tolerance", "adversarial"):
                if key == "screen" and treatment == "default_tolerance":
                    continue
                check = (
                    ("ERROR", error_at)
                    if treatment == "default_tolerance" and error_at
                    else (verdict, i)
                )
                if aa:
                    cell = record[key][treatment]
                    actual = cell["verdict"], cell["round"]
                else:
                    field = prefix + key + ("_" + treatment if key != "screen" else "")
                    actual = record[field], int(record[field + "_round"])
                assert actual == check, (key, treatment, check, actual)
    assert not pending


def verify_forge(report: dict[str, Any]) -> None:
    """Independent conditional mass via choosing 5 labels out of 10 at every task."""
    lookup = {s["name"]: s["n_pass"] for s in report["submissions"]}
    rows = list(zip(lookup["Forge__Opus-4.6"], lookup["Forge__GPT-5.4"], strict=True))
    for measure in ("l1", "differ"):
        ref = report["forge"][measure]
        observed = sum(abs(a - b) if measure == "l1" else int(a != b) for a, b in rows)
        assert ref["observed"] == observed
        weights = [1]
        for a, b in rows:
            n = a + b
            updated = [0] * (len(weights) + 5)
            for k in range(6):
                ways = comb(n, k) * comb(10 - n, 5 - k)
                if ways:
                    delta = abs(n - 2 * k) if measure == "l1" else int(n != 2 * k)
                    for i, w in enumerate(weights):
                        updated[i + delta] += ways * w
            weights = updated
        tail = Fraction(sum(weights[observed:]), comb(10, 5) ** len(rows))
        assert str(tail) == ref["exact"] and float(tail) == ref["p"]


def main() -> None:
    if not __debug__:
        raise RuntimeError("Run the independent checks without -O")
    report = json.loads((ROOT / "results.json").read_bytes())
    for filename in ("pairs.csv", "draws.json"):
        raw = (ROOT / filename).read_bytes().replace(b"\r\n", b"\n")
        assert sha256(raw).hexdigest() == report["sha256"][filename]
    arms = inputs(report)
    verify_forge(report)
    scores = {code: sum(p.bit_count() for p, _ in arm) for code, arm in arms.items()}
    for s in report["submissions"]:
        a = arms[s["id"]]
        verify_path(a[:2], a[2:4], s["aa"]["sequential"], aa=True)
        verify_path(a[:4:2], a[1:4:2], s["aa"]["interleaved"], aa=True)
    expected = set(combinations(sorted(arms, key=lambda x: (-scores[x], x)), 2))
    bands: Counter[int] = Counter()
    with (ROOT / "pairs.csv").open(encoding="utf8", newline="") as f:
        for row in csv.DictReader(f):
            left, right = row["baseline_id"], row["candidate_id"]
            expected.remove((left, right))
            gap = Fraction(100 * (scores[left] - scores[right]), 445)
            assert int(row["gap_passes"]) == scores[left] - scores[right]
            bands[sum(gap >= cut for cut in (2, 5, 10))] += 1
            verify_path(arms[left], arms[right], row)
            verify_path(arms[right], arms[left], row, "reverse_")
    assert not expected
    assert [bands[k] for k in range(4)] == [b["n"] for b in report["pairs"]["bands"]]
    print("Verified 32,040 selected outcomes, 2,556 pairs both ways, 144 A/A splits and Forge.")


if __name__ == "__main__":
    main()
