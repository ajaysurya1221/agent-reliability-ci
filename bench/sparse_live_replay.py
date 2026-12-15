"""Offline replay of the preregistered Banking77 and CLINC150 live studies.

Only finalized pilot and study receipts are read. No keys, model calls, raw
text, identities or provider completion IDs are needed in the report.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from fractions import Fraction
from hashlib import sha256
from itertools import product
from pathlib import Path
from statistics import mean
from typing import Any

from arci.change_tuned import TunedRule, TunedState, build_rule
from arci.schema import Verdict
from bench.tuned.archive import digest, dump, write
from bench.tuned.competitor import COMPARATOR, Gate
from bench.tuned.worlds import Round, Sample, Scenario, counts

BENCH = Path(__file__).resolve().parent
LOCKS = {
    "sparse": "41405e7abd58dbb287324902591a47a3d2b44d2e3d1968a33a2ef1c9e8c4cbbf",
    "bellman": "b9eae4238396534a5557a7bcb2e64b108107250fdc25b78baf79f27daf0dc5c0",
}
ARMS = ("baseline", "candidate")
CONDITIONS = {"unchanged": 0, "loss_2m": 2, "boundary": 1}
METHODS = ("sparse", "bellman", "agentstats")
RESERVE = 1_047_576 * 400 + 6 * 1600
Row = dict[str, Any]


@dataclass(frozen=True)
class Design:
    name: str
    version: str
    protocol: str
    classes: int
    cap: int
    workers: int
    error_limit: int
    keep_missing: bool


BANKING = Design(
    "Banking77",
    "sparse-live/1",
    "220a9d235a1ad8c6c48932c27e05999e68bac4c620205f11a78609d2ceb3a262",
    77,
    6_000_000_000,
    14,
    2,
    False,
)
CLINC = Design(
    "CLINC150",
    "sparse-clinc/1",
    "5a9d2cc91685c44a6a5729bf413320cc7a18a6afadec1f726841e68fb6072c2f",
    150,
    16_000_000_000,
    26,
    12,
    True,
)
DESIGNS = {d.version: d for d in (BANKING, CLINC)}


def _check(condition: bool, reason: str) -> None:
    if not condition:
        raise ValueError(reason)


def _read(path: Path) -> Row:
    raw = path.read_bytes()
    obj = json.loads(raw)
    _check(isinstance(obj, dict) and raw == dump(obj) + b"\n", "noncanonical collector record")
    return obj


def _time(value: str) -> datetime:
    stamp = datetime.fromisoformat(value)
    _check(stamp.tzinfo == UTC, "expected UTC timestamp")
    return stamp


def _fingerprint(obj: object) -> str:
    return sha256(dump(obj)).hexdigest()


def validate_row(row: Row, protocol: Row, index: int, design: Design) -> None:
    _check(
        row["protocol_sha256"] == design.protocol
        and row["item_id"] == protocol["task_ids"][index]
        and row["body_sha256"] == protocol["body_sha256"][index],
        "request differs from protocol",
    )
    status = row.get("http_status")
    _check(status is None or (type(status) is int and 100 <= status < 600), "invalid status")
    if row["outcome"] == "ERROR":
        error = row["error"]
        _check(
            (
                error == "transport"
                or error == "protocol"
                or (error == "http" and status is not None and status != 200 and status < 500)
                or (error == "server" and status is not None and status >= 500)
            )
            and row["passed"] is None
            and row["charged_nanodollars"] == RESERVE
            and not {"input_tokens", "output_tokens", "prediction", "completion_sha256"}
            & row.keys(),
            "invalid infrastructure error",
        )
        return
    _check(
        "error" not in row
        and status == 200
        and row["model"] == protocol["request"]["model"]
        and re.fullmatch("[0-9a-f]{64}", row["completion_sha256"]) is not None,
        "unexpected model or status",
    )
    p = row["prediction"]
    success = p == protocol["gold"][index]
    _check(
        row["finish"] in ("stop", "length", "content_filter")
        and (p is None or (type(p) is int and 1 <= p <= design.classes and row["finish"] == "stop"))
        and row["passed"] is success
        and row["outcome"] == ("PASS" if success else "FAIL"),
        "invalid grading",
    )
    x, y = row["input_tokens"], row["output_tokens"]
    _check(
        type(x) is type(y) is int
        and 1 <= x <= 1_047_576
        and 0 <= y <= 6
        and row["charged_nanodollars"] == x * 400 + y * 1600,
        "invalid token count or cost",
    )


def stage(
    root: Path, protocol: Row, name: str, prior: int, seen: set[str], design: Design
) -> tuple[Row, list[Row]]:
    """Validate every persisted receipt, including those after an incomplete round."""
    folder = root / name
    summary = _read(folder / "summary.json")
    plan = _read(folder / "schedule.json")
    pilot = name == "pilot"
    target = 4 if pilot else 8000
    _check(
        plan["stage"] == name
        and plan["protocol_sha256"] == design.protocol
        and plan["prior_nanodollars"] == prior
        and plan["target"] == target
        and plan["rounds"] == (1 if pilot else 20)
        and plan["tasks"] == (4 if pilot else 200)
        and type(plan["workers"]) is int
        and 1 <= plan["workers"] <= (1 if pilot else design.workers)
        and (pilot or not design.keep_missing or plan["workers"] == design.workers)
        and 0 < plan["rps"] <= (2 if pilot else 30)
        and all(summary[k] == v for k, v in plan.items()),
        "unregistered schedule",
    )
    begin, end = _time(plan["started_utc"]), _time(summary["finished_utc"])
    _check(begin <= end, "invalid schedule timing")
    receipts = folder / "receipts"
    paths = sorted(receipts.glob("*.json"))
    _check(len(paths) == summary["done"] <= target, "missing or extra receipts")
    rows: list[Row] = []
    errors: list[Row] = []
    duplicates = 0
    for i, path in enumerate(paths):
        r, arm, index = (
            (0, "pilot", 200 + i) if pilot else (1 + i // 400, ARMS[(i // 200) % 2], i % 200)
        )
        row = _read(path)
        _check(
            path.name == f"{r:02d}-{arm}-{index:03d}.json"
            and (row["round"], row["arm"], row["index"]) == (r, arm, index)
            and begin <= _time(row["started_utc"]) <= end,
            "missing, reordered or invalid attempt",
        )
        validate_row(row, protocol, index, design)
        if row["outcome"] == "ERROR":
            errors.append(
                dict(
                    round=r,
                    arm=arm,
                    index=index,
                    error=row["error"],
                    http_status=row.get("http_status"),
                )
            )
        else:
            key = row["completion_sha256"]
            if key in seen:
                duplicates += 1
            seen.add(key)
        rows.append(row)
    charged = prior + sum(row["charged_nanodollars"] for row in rows)
    stopped = summary["stopped"]
    complete = (
        not stopped and len(rows) == target and (not errors or (design.keep_missing and not pilot))
    )
    should_stop = len(errors) >= design.error_limit or any(
        e["error"] in ("http", "protocol") for e in errors
    )
    _check(
        stopped in ("", "budget", "infrastructure", "duplicate")
        and (not should_stop or bool(stopped))
        and (stopped != "infrastructure" or should_stop)
        and (not duplicates or stopped == "duplicate")
        and (len(rows) == target or bool(stopped))
        and (not pilot or complete)
        and summary["complete"] is complete
        and len(errors) == summary["errors"]
        and _fingerprint(rows) == summary["rows_sha256"],
        "invalid completion status or receipt digest",
    )
    _check(
        charged == summary["charged_nanodollars"] <= design.cap
        and charged / 1e9 == summary["charged_usd"]
        and all(
            summary[k] == sum(row.get(k, 0) for row in rows)
            for k in ("input_tokens", "output_tokens")
        ),
        "summary cost or token mismatch",
    )
    info = dict(
        requests=len(rows),
        target=target,
        complete=complete,
        stopped=stopped,
        errors=errors,
        duplicates=duplicates,
        invalid_predictions=sum(
            row.get("prediction") is None and row["outcome"] != "ERROR" for row in rows
        ),
        input_tokens=summary["input_tokens"],
        output_tokens=summary["output_tokens"],
        stage_usd=(charged - prior) / 1e9,
        cumulative_nanodollars=charged,
        schedule_sha256=_fingerprint(plan),
        summary_sha256=_fingerprint(summary),
        rows_sha256=summary["rows_sha256"],
    )
    return info, rows


def prefix(rows: list[Row], design: Design = BANKING) -> tuple[Round, ...]:
    """Maintain one common complete prefix for the 100- and 200-task designs."""
    rounds: list[Round] = []
    ids: set[str] = set()
    for i in range(0, len(rows), 400):
        chunk = rows[i : i + 400]
        if len(chunk) < 400:
            break
        ids_in_round = [row["completion_sha256"] for row in chunk if row["outcome"] != "ERROR"]
        if not design.keep_missing and len(ids_in_round) != 400:
            break
        expected = len(ids) + len(ids_in_round)
        ids.update(ids_in_round)
        if len(ids) != expected:
            break
        bits = "".join(
            "?" if row["outcome"] == "ERROR" else "1" if row["passed"] else "0" for row in chunk
        )
        rounds.append(Round(bits[:200], bits[200:]))
    return tuple(rounds)


def planted(
    raw: tuple[Round, ...], tasks: list[str], flips: int, design: Design = BANKING
) -> tuple[Round, ...]:
    """Remove a deterministic absolute number of observed candidate passes per round."""
    n = len(tasks)
    output: list[Round] = []
    for r, (old, new) in enumerate(raw, 1):
        eligible = [i for i in range(n) if new[i] == "1"]
        _check(0 <= flips <= len(eligible), "insufficient candidate passes for planted loss")
        eligible.sort(
            key=lambda i, r=r: sha256(f"{design.version}|{r}|{tasks[i]}".encode()).digest()
        )
        adjusted = list(new[:n])
        for i in eligible[:flips]:
            adjusted[i] = "0"
        output.append(Round(old[:n], "".join(adjusted)))
    return tuple(output)


def policies(tasks: list[str], design: Design = BANKING) -> dict[tuple[str, int, int], TunedRule]:
    rules: dict[tuple[str, int, int], TunedRule] = {}
    for method, expected in LOCKS.items():
        raw = (BENCH / f"{method}_lock.json").read_bytes().replace(b"\r\n", b"\n")
        _check(sha256(raw).hexdigest() == expected, "registered lock changed")
        hashes = json.loads(raw)
        for n, m in product((100, 200), (2, 3)):
            rule = build_rule(
                design.name.lower(),
                tasks[:n],
                20,
                margin=f"{m}/100",
                sparse=method == "sparse",
                bellman=method == "bellman",
            )
            rule.check_plan()
            _check(rule.stake == f"{method}/1:" + hashes[f"{n}:{m}"], "registered tables changed")
            rules[method, n, m] = rule
    return rules


def score(rule: TunedRule, records: tuple[Round, ...]) -> Row:
    state = TunedState(rule)
    reason = "cap" if len(records) == 20 else "censored"
    for row in records:
        pair = counts(row)
        state.step(
            pair.losses,
            pair.gains,
            known_losses=pair.known_losses,
            known_gains=pair.known_gains,
            missing_both=pair.missing_both,
            baseline_successes=row.old.count("1"),
        )
        if state.verdict != Verdict.INCONCLUSIVE:
            reason = "infrastructure" if state.verdict == Verdict.ERROR else "crossing"
            break
        if state.held:
            reason = "monitor" if any(state.crossings) else "futility"
            break
    return dict(
        verdict=state.verdict.value,
        rounds=state.round,
        launches=1 + 2 * state.round,
        stop=reason,
        policy=rule.stake,
        missing_arms=state.errored_arms,
        missing_pairs=state.errored_pairs,
    )


def reference(gate: Gate, scenario: Scenario, data: tuple[Round, ...]) -> Row:
    """Use the installed no_regression gate. Only the unrelated bootstrap is disabled."""
    missing = sum(a.count("?") + b.count("?") for a, b in data[:10])
    try:
        verdict, k = gate.evaluate(scenario, Sample(data, ()), full=False)["fresh"]
    except (ArithmeticError, KeyError, TypeError, ValueError, RuntimeError):
        # A rejected input is a comparison error. Preserve the raw attempts.
        verdict, k = "ERROR", 10
    _check(k == 10, "unexpected agentstats horizon")
    return dict(verdict=verdict, rounds=k, launches=2 * k, missing_arms=missing)


def describe(data: tuple[Round, ...], size: int) -> Row:
    old = sum(a.count("1") for a, _ in data)
    new = sum(b.count("1") for _, b in data)
    miss_old = sum(a.count("?") for a, _ in data)
    miss_new = sum(b.count("?") for _, b in data)
    pairs = [counts(row) for row in data]
    valid = size - sum(p.errors for p in pairs)
    losses = sum(p.losses for p in pairs)
    gains = sum(p.gains for p in pairs)
    return dict(
        baseline_missing=miss_old,
        candidate_missing=miss_new,
        baseline_rate=old / (size - miss_old) if size > miss_old else None,
        candidate_rate=new / (size - miss_new) if size > miss_new else None,
        observed_pairs=valid,
        observed_loss=(losses - gains) / valid if valid else None,
        disagreement=(losses + gains) / valid if valid else None,
        full_loss_bounds=[(old - new - miss_new) / size, (old - new + miss_old) / size],
    )


def compare(raw: tuple[Round, ...], tasks: list[str], design: Design = BANKING) -> Row:
    _check(10 <= len(raw) <= 20, "expected 10 to 20 complete rounds")
    rules = policies(tasks, design)
    gate = Gate()
    scenarios: dict[str, Row] = {}
    for n, m, condition in product((100, 200), (2, 3), CONDITIONS):
        flips = n * m * CONDITIONS[condition] // 100
        data = planted(raw, tasks[:n], flips, design)
        scenario = Scenario("primary", n, Fraction(m, 100), Fraction(flips, n))
        scenarios[f"n{n}-m{m}-{condition}"] = dict(
            condition=condition,
            tasks=n,
            margin_points=m,
            flips_per_round=flips,
            **describe(data, n * len(data)),
            sparse=score(rules["sparse", n, m], data),
            bellman=score(rules["bellman", n, m], data),
            agentstats=reference(gate, scenario, data),
        )
    summary: dict[str, Row] = {}
    for condition in CONDITIONS:
        group = [row for row in scenarios.values() if row["condition"] == condition]
        summary[condition] = {
            method: dict(
                verdicts=dict(Counter(row[method]["verdict"] for row in group)),
                mean_launches=mean(row[method]["launches"] for row in group),
                max_launches=max(row[method]["launches"] for row in group),
            )
            for method in METHODS
        }
    return dict(
        missing_convention="Rates use observed arms, loss and disagreement use complete pairs. "
        "Bounds assign worst and best feasible labels to missing arms. Gates retain missing data.",
        summary=summary,
        scenarios=scenarios,
    )


def replay(root: Path) -> Row:
    _check((root / "study" / "summary.json").is_file(), "study is not finalized")
    protocol = _read(root / "protocol.json")
    design = DESIGNS[protocol["version"]]
    _check(
        _fingerprint(protocol) == design.protocol
        and digest(root / "collector.py") == protocol["source_sha256"],
        "unregistered protocol or collector",
    )
    seen: set[str] = set()
    pilot, _ = stage(root, protocol, "pilot", 0, seen, design)
    study, rows = stage(root, protocol, "study", pilot["cumulative_nanodollars"], seen, design)
    rounds = prefix(rows, design)
    status = (
        "complete"
        if study["complete"]
        else ("exploratory" if len(rounds) >= 10 else "diagnostics_only")
    )
    return dict(
        scope=f"Nested task subsets from one {design.name} collection. Planted losses are "
        "relative to the observed candidate. These replays do not estimate population power.",
        status=status,
        protocol_sha256=design.protocol,
        collector_sha256=protocol["source_sha256"],
        replay_sha256=digest(Path(__file__)),
        accounting=(
            "USD at standard token rates, ignoring cache discounts, including pilot. "
            "Each request with unknown charges reserves $0.41904. ARCI launch counts "
            "include an unscored discovery. Gate costs are replay projections."
        ),
        model=protocol["request"]["model"],
        comparator=COMPARATOR,
        policy_locks_sha256=LOCKS,
        pilot=pilot,
        study=study,
        charged_usd=study["cumulative_nanodollars"] / 1e9,
        complete_rounds=len(rounds),
        excluded_study_attempts=len(rows) - 400 * len(rounds),
        **(compare(rounds, protocol["task_ids"], design) if len(rounds) >= 10 else {}),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        _check(not args.out.exists(), "--out must be new")
        report = replay(args.input)
        write(args.out, report)
        print(
            report["status"],
            report["complete_rounds"],
            "complete rounds, USD",
            report["charged_usd"],
        )
    except (OSError, KeyError, ValueError, TypeError, ImportError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
