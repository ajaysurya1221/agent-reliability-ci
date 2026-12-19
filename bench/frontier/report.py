"""Independent arithmetic audit of paired frontier development summaries.

Run python -m bench.frontier.report FILE... [--output NEW.json]. Exit 3 for
invalid evidence, 4 for missing panels or failed point guards. Even exit 0
is development only. Aggregate counts cannot prove chronology, randomness,
model provenance, exact error control or fitness for a production release.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from collections.abc import Iterable, Sequence
from fractions import Fraction
from math import sqrt
from pathlib import Path
from typing import Any

from bench.frontier import study
from bench.night_eval_stats import Row

METHODS = ("K10", "released", "matched", "apex", "pr95", "local", "scaled", "hybrid")
PRIMARY = ("mixed", "single", "outside")
REQUIRED = (*PRIMARY, "homogeneous", "transfer", "transition")
SCORE = ("count", "correct", "wrong", "errors", "charges", "paired_sum", "paired_squares")
Groups = dict[str, list[tuple[int, Row]]]


def _require(ok: bool, name: str) -> None:
    if not ok:
        raise ValueError(f"invalid {name}")


def _keys(row: Any, keys: Iterable[str], name: str) -> None:
    _require(type(row) is dict and row.keys() == set(keys), name)


def _unique(pairs: list[tuple[str, Any]]) -> Row:
    _require(len(dict(pairs)) == len(pairs), "duplicate JSON key")
    return dict(pairs)


def _counts(values: Iterable[Any], name: str) -> None:
    _require(all(type(x) is int and x >= 0 for x in values), name)


def _charges(key: str, paid: int, count: int) -> None:
    if key == "K10":
        _require(paid == 20 * count, "K10 launch count")
    else:
        _require(3 * count <= paid <= 41 * count and (paid - count) % 2 == 0, "paired launch count")


def _positions(panel: Row, cells: list[Row], size: int) -> None:
    rows: Any = panel["positions"]
    _require(type(rows) is list and len(rows) == len(cells), "position count")
    for i, cell in enumerate(cells):
        pos: Row = panel["positions"][i]
        _keys(pos, ("counts", "key", "exposures"), "position fields")
        _counts([pos["exposures"]], "exposures")
        _require(
            pos["exposures"] == size and pos["key"] == cell.get("key", str(i)),
            "cell order/exposure",
        )
        _keys(pos["counts"], METHODS, "position methods")
        for name, values in pos["counts"].items():
            _require(type(values) is list and len(values) == 4, "position shape")
            _counts(values, "position values")
            values0: list[int] = pos["counts"][name]
            _charges(name, values0[0], size)
            _require(sum(values0[1:]) <= size, "position outcomes")
    _keys(panel["accounts"], METHODS[1:], "ledger methods")
    for name, a in panel["accounts"].items():
        fields = ("launches", "pass_count", "block_count", "maximum", "window")
        _keys(a, (*fields, "prefix", "max_cell_mean"), "account fields")
        _counts([a[k] for k in fields], "ledger totals")
        totals = [r["counts"][name] for r in panel["positions"]]
        _require(
            [a[k] for k in fields[:3]] == [sum(x) for x in zip(*totals, strict=True)][:3],
            "ledger outcomes",
        )
        mx, peak = a["maximum"], a["max_cell_mean"]
        _require(
            type(peak) is float and round(max(r[0] for r in totals) / size, 4) <= peak <= mx,
            "cell mean",
        )
        _require(
            type(a["prefix"]) is int
            and -17 <= a["prefix"] <= 0
            and 3 <= mx <= 41
            and mx % 2 == 1
            and mx - 20 <= a["window"] <= 60
            and a["launches"] <= 20 * panel["campaigns"],
            "ledger envelope",
        )


def _validate_score(row: Row, streams: int, width: int) -> None:
    _keys(row, METHODS, "score methods")
    n = streams * width
    for name, v in row.items():
        _keys(v, (*SCORE, "pct", "mean"), "score fields")
        _counts([v[k] for k in SCORE if k != "paired_sum"], "score values")
        _require(v["count"] == n and v["correct"] + v["wrong"] + v["errors"] <= n, "score totals")
        _charges(name, v["charges"], n)
        _require(
            type(v["pct"]) is float
            and type(v["mean"]) is float
            and v["pct"] == round(100 * v["correct"] / n, 5)
            and v["mean"] == round(v["charges"] / n, 5),
            "rounded score",
        )
    best = row["hybrid"]["correct"]
    for name, v in row.items():
        s, ss = v["paired_sum"], v["paired_squares"]
        total = best + v["correct"]
        _require(
            type(s) is int
            and s == best - v["correct"]
            and (ss - s) % 2 == 0
            and s * s <= ss * streams
            and ss <= width * min(total, 2 * n - total)
            and (name != "hybrid" or ss == 0),
            "paired moments",
        )


def _bank(section: str, panel: Row, cells: list[Row], streams: int, reps: int, out: Groups) -> None:
    _keys(panel, ("scores", "positions", "accounts", "direct", "local", "campaigns"), "bank fields")
    _counts([panel[k] for k in ("direct", "local", "campaigns")], "bank counts")
    n = streams * reps
    _require(
        panel["campaigns"] == n * len(cells)
        and panel["direct"] + panel["local"] <= panel["campaigns"],
        "campaigns and routing",
    )
    _positions(panel, cells, n)
    subsets: dict[str, list[int]] = defaultdict(list)
    for i, c in enumerate(cells):
        q = c.get("quarters")
        low = c.get("family") == "loss_curve" and c["population"] in ("D", "B") and q in (2, 3, 5)
        if c.get("target") is None or (section == "outside" and not low):
            continue
        subsets["all"].append(i)
        if q in (2, 3, 5):
            subsets[f"q{q}"].append(i)
            if low and (c["n"], c["m"]) == (200, 2):
                subsets[f"{c['population']}200m2q{q}"].append(i)
    lags = (
        {
            f"{d}{i}": w
            for i in (0, 1, 2, 4, 8, 16)
            for d, w in (("quiet_to_noisy", 2), ("noisy_to_quiet", 1))
        }
        if section == "transition"
        else {}
    )
    _keys(panel["scores"], {"all", *subsets, *lags}, "score subsets")
    if not subsets:
        _keys(panel["scores"]["all"], (), "boundary power")
    for key, row in panel["scores"].items():
        if key not in subsets and key not in lags:
            continue
        indices = subsets.get(key, [])
        _validate_score(row, streams, lags[key] if key in lags else reps * len(indices))
        # Transition lags are chronological. Position counts have no ordering.
        if indices:
            for name, stats in row.items():
                expected = [0] * 4
                for i in indices:
                    cost, a, b, e = panel["positions"][i]["counts"][name]
                    values = (cost, a, b, e) if cells[i]["target"] == 1 else (cost, b, a, e)
                    for j, x in enumerate(values):
                        expected[j] += x
                _require(
                    expected == [stats[k] for k in ("charges", "correct", "wrong", "errors")],
                    f"{section}/{key}/{name} versus position counts",
                )
        out[key].append((streams, row))


def _pool(banks: list[tuple[int, Row]]) -> Row:
    """Every contributing design has identical exposure per index.

    Pool counts, never rounded rates. Add the independent banks' variances of
    paired stream totals. Each stream's campaigns can have arbitrary dependence.
    """
    methods: Row = {}
    for name in METHODS:
        merged = {k: sum(b[name][k] for _, b in banks) for k in SCORE}
        count = merged["count"]
        var = Fraction(0)
        for n, bank in banks:
            if n == 1:
                break
            values = bank[name]
            var += Fraction(n * values["paired_squares"] - values["paired_sum"] ** 2, n - 1)
        se = None if any(n == 1 for n, _ in banks) else round(100 * sqrt(var) / count, 6)
        methods[name] = dict(
            **merged,
            pct=round(100 * merged["correct"] / count, 6),
            mean=round(merged["charges"] / count, 6),
            gap_pp=round(100 * merged["paired_sum"] / count, 6),
            paired_se_pp=se,
        )
    return dict(independent_streams=sum(n for n, _ in banks), methods=methods)


def audit_section(name: str, submissions: dict[int, Row]) -> Row:
    cells, reps, banks = study.roster(name)
    _require(
        banks == {"single": 8, "homogeneous": 24}.get(name, 1) and len(cells) % banks == 0,
        "roster partition",
    )
    stride = len(cells) // banks
    groups: Groups = defaultdict(list)
    streams = 0
    panels: list[Row] = []
    for index in sorted(submissions):
        case = submissions[index]
        _counts([case["streams"], case["banks"]], "stream and bank counts")
        _require(
            case["streams"] > 0
            and case["banks"] == banks
            and type(case["panels"]) is list
            and len(case["panels"]) == banks,
            "bank layout",
        )
        streams += case["streams"]
        for j, panel in enumerate(case["panels"]):
            _bank(name, panel, cells[j * stride : (j + 1) * stride], case["streams"], reps, groups)
            panels.append(panel)
    accounts: Row = {}
    count = sum(p["campaigns"] for p in panels)
    for method in METHODS[1:]:
        totals = [p["accounts"][method] for p in panels]
        accounts[method] = dict(
            mean=round(sum(v["launches"] for v in totals) / count, 6),
            **{k: sum(v[k] for v in totals) for k in ("launches", "pass_count", "block_count")},
            **{
                k: max(v[k] for v in totals)
                for k in ("prefix", "window", "maximum", "max_cell_mean")
            },
        )
    return dict(
        campaigns=count,
        streams=streams,
        banks=banks,
        independent_streams=streams * banks,
        accounts=accounts,
        scores={k: _pool(v) for k, v in groups.items()},
        tape_sha256={str(i): v["tape_sha256"] for i, v in submissions.items()},
    )


def point_failures(sections: Row) -> list[str]:
    """Integer checks only. These thresholds do not test confidence bounds."""
    checks = [(s, "all", m, 0) for s in PRIMARY for m in ("pr95", "released")]
    checks += [
        ("mixed", "q3", "pr95", 1),
        ("mixed", "D200m2q3", "pr95", 0),
        ("mixed", "B200m2q3", "pr95", 0),
        ("mixed", "B200m2q5", "apex", -1),
        ("mixed", "q2", "pr95", -1),
        ("mixed", "q5", "pr95", -1),
        ("transfer", "all", "pr95", -1),
        ("transition", "all", "pr95", -1),
    ]
    failures = []
    for panel, score, method, minimum in checks:
        if panel not in sections:
            continue
        row = sections[panel]["scores"][score]["methods"][method]
        delta = 100 * row["paired_sum"]
        if delta < minimum * row["count"] or (minimum == 0 and delta == 0):
            op = ">" if minimum == 0 else ">="
            failures.append(f"{panel}/{score} vs {method} requires {op} {minimum} pp")
    return failures


def summarize(paths: Sequence[Path]) -> Row:
    _require(bool(paths), "empty input")
    sections: dict[str, dict[int, Row]] = defaultdict(dict)
    hashes: set[str] = set()
    policy: Row = {}
    for path in paths:
        doc = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique)
        _keys(doc, ("stage", "qualified", "index", "policy", "studies"), "study fields")
        _require(doc["stage"] == "development" and doc["qualified"] is False, "stage")
        index = doc["index"]
        _require(type(index) is int, "index")
        submitted = doc["policy"]
        fields = study.online.control.Policy._fields
        # Earlier development receipts predated the two optional stake overrides.
        legacy = fields[: fields.index("block_bonus") + 1]
        _keys(submitted, legacy if len(submitted) == len(legacy) else fields, "policy fields")
        _require(
            all(type(v) is (bool if k == "terminal" else int) for k, v in submitted.items())
            and (not policy or submitted == policy),
            "policy mismatch",
        )
        policy = submitted
        _require(type(doc["studies"]) is dict and bool(doc["studies"]), "studies")
        for name, case in doc["studies"].items():
            _require(name in study.SECTIONS and index not in sections[name], "section/index")
            _keys(case, ("streams", "banks", "panels", "tape_sha256"), "section fields")
            digest = case["tape_sha256"]
            _require(
                type(digest) is str
                and bool(re.fullmatch("[a-f0-9]{64}", digest))
                and digest not in hashes,
                "tape digest or duplicate tape",
            )
            hashes.add(digest)
            sections[name][index] = case
    results = {k: audit_section(k, v) for k, v in sorted(sections.items())}
    return dict(
        stage="development only",
        qualified=False,
        policy=policy,
        comparison="hybrid minus named method, percentage points",
        missing=[s for s in REQUIRED if s not in results],
        failures=point_failures(results),
        sections=results,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", type=Path, nargs="+")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        result = summarize(args.files)
        if args.output:
            with args.output.open("x", encoding="ascii", newline="\n") as handle:
                json.dump(result, handle, sort_keys=True, indent=2, allow_nan=False)
                handle.write("\n")
    except (ValueError, TypeError, KeyError, OverflowError, OSError) as exc:
        print("Invalid development report", exc)
        return 3
    print("Development only. No release authority. Gaps in points, hybrid minus comparator.")
    for name, row in result["sections"].items():
        for key in ("all", "q3", "D200m2q3", "B200m2q3", "B200m2q5"):
            if key not in row["scores"]:
                continue
            m = row["scores"][key]["methods"]
            gaps = " ".join(
                f"{v}={m[v]['gap_pp']:+.3f}" for v in ("pr95", "released", "apex", "K10")
            )
            print(name, key, f"{m['hybrid']['pct']:.3f}%", gaps)
    for label in ("missing", "failures"):
        for reason in result[label]:
            print(label, reason)
    return 4 if result["missing"] or result["failures"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
