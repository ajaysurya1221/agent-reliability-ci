"""Registered Live-2 dependence count. Run from the repository root.

Supply --roster analysis/roster.json (the registered bytes), --dispositions FILE,
and --out FILE. Both inputs are ordered JSON arrays. Disposition rows contain
only label and disposition. Roster paths are repository-relative, with Size-0
claims.zip unpacked beside the archive. Size-0 runs are sorted by run ID.

Void and unstarted campaigns consume no draws. Counted, error-prefix and
interrupted-prefix campaigns contribute their complete evaluated rounds.
Each treatment shuffles the original round order in sorted task ID order.
The stream advances in complete-case, minus, plus order even for constant
columns. JSON uses null for undefined statistics. Decisions use unrounded values.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
import shlex
from collections import defaultdict
from collections.abc import Iterator, Sequence
from dataclasses import asdict, dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any

ROSTER_SHA256 = "ea033b3b4759f4671c5c3536d5cc298eb90b45bc8b3d3f10b71bc81bfd67de6b"
SEED = 20261201
DRAWS = 10_000
QUANTILE_RANK = 9_750
SIDES = {"baseline": "old", "candidate": "new"}
SCORES = {"pass": 1, "fail": 0, "error": None}
UNKNOWN = "not recorded"
Row = dict[str, Any]


@dataclass(frozen=True)
class Pair:
    old: int | None
    new: int | None
    first: str = UNKNOWN

    @property
    def d(self) -> int | None:
        return None if self.old is None or self.new is None else self.new - self.old

    @property
    def error(self) -> str | None:
        if self.old is None:
            return "both" if self.new is None else "old_only"
        return "new_only" if self.new is None else None


@dataclass
class Campaign:
    tasks: tuple[str, ...]
    rounds: dict[int, dict[str, Pair]]


def _load(path: Path) -> Any:
    return json.loads(path.read_bytes())


def _lines(path: Path) -> Iterator[Row]:
    with path.open(encoding="utf-8-sig") as stream:
        for number, line in enumerate(stream, 1):
            if line.strip():
                try:
                    yield json.loads(line)
                except ValueError as exc:
                    raise ValueError(f"{path}:{number}: invalid JSON") from exc


def _tasks(values: object) -> tuple[str, ...]:
    if not isinstance(values, (tuple, list)) or not all(isinstance(x, str) and x for x in values):
        raise ValueError("invalid task inventory")
    if len(values) != len(set(values)):
        raise ValueError("duplicate task in inventory")
    return tuple(sorted(values))


def _snapshot(path: Path, number: int, arm: str, tasks: tuple[str, ...]) -> dict[str, int | None]:
    scores: dict[str, int | None] = {}
    for row in _lines(path):
        task = row["task_id"]
        if task not in tasks or task in scores:
            raise ValueError(f"{path}: unknown or duplicate task {task!r}")
        if row.get("round", number) != number or row.get("arm", arm) != arm:
            raise ValueError(f"{path}: conflicting round or arm")
        scores[task] = SCORES[row["outcome"]]
    if not scores:
        raise ValueError(f"{path}: empty evaluated snapshot")
    return scores


def _check_label(root: Path, plan: Row, label: str) -> None:
    # The archived Claude plugin run has no Live agent or --campaign option.
    if label == "Claude":
        if plan.get("format") != "claude-plugin-eval":
            raise ValueError(f"{root}: campaign format differs from roster label Claude")
        return

    templates = [plan[arm] for arm in SIDES] if plan else []
    command = root.parent / "command.json"
    if command.is_file():
        argv = _load(command)
        for flag in ("--baseline", "--candidate", "--out-dir"):
            if (
                not isinstance(argv, list)
                or argv.count(flag) != 1
                or argv.index(flag) + 1 >= len(argv)
            ):
                raise ValueError(f"{root}: missing or ambiguous command label")
            value = argv[argv.index(flag) + 1]
            if flag == "--out-dir":
                if Path(value).parts[-3:] != ("campaigns", label, "campaign"):
                    raise ValueError(f"{root}: output directory differs from roster label")
            else:
                templates.append(value)
    if not templates:
        raise ValueError(f"{root}: missing campaign label")
    for template in templates:
        args = shlex.split(template)
        flags = [arg for arg in args if arg == "--campaign" or arg.startswith("--campaign=")]
        if flags != [f"--campaign={label}"]:
            raise ValueError(f"{root}: campaign command differs from roster label {label}")


def read_check_change(
    root: Path, disposition: str = "counted", *, label: str | None = None
) -> Campaign:
    transcript = root / "verdict.txt"
    lines = transcript.read_text(encoding="utf-8").splitlines() if transcript.exists() else []
    verdicts = [line for line in lines if line.startswith("VERDICT:")]
    cancelled = "ERROR: the campaign was cancelled, so there is no verdict." in lines
    error = verdicts == ["VERDICT: ERROR (exit 3)"]
    if (cancelled and verdicts) or (
        cancelled != (disposition == "interrupted-prefix")
        or error != (disposition == "error-prefix")
    ):
        raise ValueError(f"{root}: disposition disagrees with campaign conclusion")

    manifest_path = root / "manifest.json"
    inventories: list[set[str]] = []
    if manifest_path.is_file():
        manifest = _load(manifest_path)
        conclusion = (
            "ERROR: the campaign was cancelled, so there is no verdict."
            if cancelled
            else "VERDICT: ERROR (exit 3)"
        )
        if (cancelled or error) and (
            manifest["stop_reason"] != ("cancelled" if cancelled else "error")
            or manifest["verdict_line"] != conclusion
        ):
            raise ValueError(f"{root}: disposition disagrees with manifest")
        inventories.append({entry["path"] for entry in manifest["files"]})
    for i, line in enumerate(lines):
        if line.startswith("Files in ") and line.endswith(":"):
            inventories.append({entry[2:] for entry in lines[i + 1 :] if entry.startswith("  ")})
            break
    plan_path = root / "plan.json"
    if not plan_path.exists() and not (root / "discovery").is_dir() and not (cancelled or error):
        raise ValueError(f"{root}: missing campaign plan and discovery directory")
    plan = _load(plan_path) if plan_path.exists() else {}
    if label is not None:
        _check_label(root, plan, label)
    tasks = _tasks(plan.get("tasks", []))
    order = plan.get("arm_order")
    launches: dict[int, list[str]] = defaultdict(list)
    mentioned: set[int] = set()
    for line in lines:
        if match := re.match(r"^  round-(\d+)/", line):
            mentioned.add(int(match[1]))
        if launch := re.match(r"^  round-(\d+)/(baseline|candidate):", line):
            launches[int(launch[1])].append(launch[2])
    directories: dict[int, Path] = {}
    for path in root.glob("round-*"):
        number = int(path.name.removeprefix("round-"))
        if number < 1 or path.name != f"round-{number:03d}" or not path.is_dir():
            raise ValueError(f"invalid round directory {path}")
        directories[number] = path
    if mentioned - directories.keys():
        raise ValueError(f"{root}: missing recorded round")
    decisions = {
        f"{d.name}/decision.json" for d in directories.values() if (d / "decision.json").is_file()
    }
    existing = {directory.name for directory in directories.values()}
    # A cancellation can leave an empty directory before ARCI has a file to index.
    nonempty = {directory.name for directory in directories.values() if any(directory.iterdir())}
    for paths in inventories:
        indexed = {p for p in paths if p.startswith("round-")}
        folders = {p.partition("/")[0] for p in indexed}
        if (
            folders - existing
            or nonempty - folders
            or decisions != {p for p in indexed if p.endswith("/decision.json")}
        ):
            raise ValueError(f"{root}: indexed round inventory differs from store")
    rounds: dict[int, dict[str, Pair]] = {}
    for expected, number in enumerate(sorted(directories), 1):
        directory = directories[number]
        if expected != number:
            raise ValueError(f"{directory}: missing earlier round")
        decision_path = directory / "decision.json"
        if not decision_path.exists() and number == len(directories):
            relative = decision_path.relative_to(root).as_posix()
            if "  " + relative in lines:
                raise ValueError(f"{directory}: missing recorded decision")
            if not (cancelled or error):
                raise ValueError(f"{directory}: missing decision without a recorded prefix stop")
            break
        decision = _load(decision_path)
        if decision["last_round_evaluated"] != number:
            raise ValueError(f"{decision_path}: wrong evaluated round")
        if not tasks:
            tasks = _tasks([row["task_id"] for row in decision["tasks"]])
        if not tasks:
            raise ValueError(f"{directory}: empty evaluated task inventory")
        old, new = (
            _snapshot(directory / f"{arm}.snapshot.jsonl", number, arm, tasks) for arm in SIDES
        )
        logged = launches.get(number)
        planned = None
        if order is not None:
            if not isinstance(order, list) or len(order) < number:
                raise ValueError(f"{directory}: missing planned arm order")
            planned = order[number - 1]
        for sequence in (planned, logged):
            if sequence is not None and sequence not in (list(SIDES), list(reversed(SIDES))):
                raise ValueError(f"{directory}: invalid arm order")
        if planned and logged and planned != logged:
            raise ValueError(f"{directory}: planned and logged arm order disagree")
        sequence = logged or planned
        first = SIDES[sequence[0]] if sequence else UNKNOWN
        # check-change scores a missing registered task on either side as an error.
        rounds[number] = {t: Pair(old.get(t), new.get(t), first) for t in tasks}
    return Campaign(tasks, rounds)


def _size_order(digest: bytes, index: int, number: int) -> str:
    # v2.4.1 suite_schedule.arm_order on the sorted (task_id, condition_id) cells.
    key = b"arci-suite/1 order" + digest + index.to_bytes(4, "big") + number.to_bytes(4, "big")
    return "new" if hashlib.sha256(key).digest()[0] & 1 else "old"


def _final_state_score(trial: Row) -> int | None:
    outcome = trial["outcome"]
    if outcome == "ERROR":
        return None
    grade = trial["contract"]
    if outcome not in ("PASS", "FAIL") or (grade is not None and grade["grader_error"] is not None):
        raise ValueError(f"invalid outcome/grade for {trial['trial_id']}")
    if grade is None:  # A crash or budget stop can lack a grade.
        if outcome == "PASS":
            raise ValueError(f"missing passing grade for {trial['trial_id']}")
        return 0
    if type(grade["success"]) is not bool or (grade["success"] and trial["final_state"] is None):
        raise ValueError(f"invalid final-state grade for {trial['trial_id']}")
    return int(grade["success"])


def read_size_zero(path: Path, disposition: str = "counted") -> Campaign:
    if (path / "manifest.json").is_file():
        store, claim = path, path.parent.parent
    else:
        claim = path
        stores = list((claim / "store").glob("*/manifest.json"))
        if len(stores) != 1:
            raise ValueError(f"{claim}: expected one store/<experiment_id>/manifest.json")
        store = stores[0].parent
    manifest = _load(store / "manifest.json")
    run = manifest["suite_id"]
    experiment = manifest["experiment_id"]
    match = re.fullmatch(r"([\w.-]+)@([a-f0-9]{64})", experiment)
    if not match or match[1] != run or store.name != experiment:
        raise ValueError(f"{store}: invalid suite experiment ID")
    digest = bytes.fromhex(match[2])
    tasks = _tasks([task["task_id"] for task in manifest["tasks"]])
    orders = {task["task_id"]: task["task"]["order_id"] for task in manifest["tasks"]}
    if not tasks or len(manifest["conditions"]) != 1:
        raise ValueError(f"{store}: Size-0 requires tasks and a single condition")
    condition = manifest["conditions"][0]["condition_id"]
    assignments_path = claim / "snapshot" / "prepared" / f"{run}.assignments.json"
    assignments: dict[str, Row] = {}
    for a in _load(assignments_path):
        number, task, arm = a["round"], a["task_id"], a["arm"]
        if (
            type(number) is not int
            or not 1 <= number <= manifest["max_rounds"]
            or a["run"] != run
            or arm not in SIDES
            or task not in orders
            or a["order_id"] != orders[task]
        ):
            raise ValueError(f"{assignments_path}: invalid assignment")
        trial_id = f"r{number:06d}:{task}:{condition}:{arm}"
        if trial_id != a["trial_id"] or trial_id in assignments:
            raise ValueError(f"{assignments_path}: wrong or duplicate trial ID {trial_id}")
        assignments[trial_id] = a
    if len(assignments) != 2 * len(tasks) * manifest["max_rounds"]:
        raise ValueError(f"{assignments_path}: incomplete frozen assignments")

    observed: dict[int, dict[tuple[str, str], int | None]] = defaultdict(dict)
    for trial in _lines(store / "trials.jsonl"):
        trial_id = trial["trial_id"]
        assignment = assignments.get(trial_id)
        if (
            assignment is None
            or trial["experiment_id"] != experiment
            or trial["condition_id"] != condition
            or trial["pair_id"] != trial_id.rsplit(":", 1)[0]
            or any(trial[k] != assignment[k] for k in ("task_id", "arm", "seed"))
        ):
            raise ValueError(f"{store}: unmatched trial or inconsistent assignment {trial_id}")
        row = observed[assignment["round"]]
        key = (assignment["task_id"], assignment["arm"])
        if key in row:
            raise ValueError(f"{store}: duplicate trial {trial_id}")
        row[key] = _final_state_score(trial)

    decision_path = store / "decision.json"
    decision = _load(decision_path) if decision_path.exists() else None
    if decision is None:
        if (
            disposition not in ("interrupted-prefix", "error-prefix")
            or (claim / "finished.json").exists()
        ):
            raise ValueError(f"{store}: incomplete rounds without a confirmed prefix")
        execution = _load(claim / "execution.json")
        code = execution["exit_code"]
        if type(code) is not int or not (
            (disposition == "error-prefix" and code == 3)
            or (
                disposition == "interrupted-prefix"
                and (
                    code < 0
                    or 128 < code < 256
                    or execution.get("status") == "interrupted, worker survived"
                )
            )
        ):
            raise ValueError(f"{store}: disposition disagrees with execution")
    elif disposition != ("error-prefix" if decision.get("verdict") == "ERROR" else "counted"):
        raise ValueError(f"{store}: disposition disagrees with decision")
    rounds: dict[int, dict[str, Pair]] = {}
    for expected, number in enumerate(sorted(observed), 1):
        if expected != number:
            raise ValueError(f"{store}: missing earlier round")
        scores = observed[number]
        if len(scores) != len(tasks) * 2:
            if decision is None and number == len(observed):
                break
            raise ValueError(f"{store}: incomplete round {number}")
        rounds[number] = {
            task: Pair(
                scores[task, "baseline"], scores[task, "candidate"], _size_order(digest, i, number)
            )
            for i, task in enumerate(tasks)
        }
    if decision is not None:
        history = decision["history"]
        if [entry["round"] for entry in history] != list(rounds):
            raise ValueError(f"{decision_path}: history disagrees with completed rounds")
    return Campaign(tasks, rounds)


def _ss(values: Sequence[int]) -> int:
    """Integer numerator of the sample variance, over n*(n-1)."""
    return len(values) * sum(x * x for x in values) - sum(values) ** 2


def lag_one(totals: dict[int, int]) -> tuple[int, float | None]:
    adjacent = [(value, totals[r + 1]) for r, value in totals.items() if r + 1 in totals]
    count = len(adjacent)
    if count < 3:
        return count, None
    x, y = zip(*adjacent, strict=True)
    variance_product = _ss(x) * _ss(y)
    if not variance_product:
        return count, None
    cross = count * sum(a * b for a, b in adjacent) - sum(x) * sum(y)
    return count, math.copysign(math.sqrt(Fraction(cross * cross, variance_product)), cross)


@dataclass(frozen=True)
class Estimate:
    n: int
    k: int
    r: Fraction | None
    q975: Fraction | None
    p: Fraction | None
    at_least_observed: int | None
    flagged: bool | None
    lag_pairs: int
    lag_one: float | None


def estimate(campaign: Campaign, substitute: int | None, rng: random.Random) -> Estimate:
    """Drop entire error rounds for None, otherwise replace only the affected pairs."""
    if substitute not in (None, -1, 1):
        raise ValueError("substitute must be None, -1, or +1")
    tasks = _tasks(campaign.tasks)
    columns: list[list[int]] = [[] for _ in tasks]
    totals: dict[int, int] = {}
    for number, pairs in sorted(campaign.rounds.items()):
        if number < 1 or not tasks or pairs.keys() != set(tasks):
            raise ValueError(f"round {number}: unequal or empty task inventory")
        values: list[int] = []
        for task in tasks:
            d = pairs[task].d
            if d is None:
                if substitute is None:
                    break
                d = substitute
            values.append(d)
        else:
            totals[number] = sum(values)
            for column, value in zip(columns, values, strict=True):
                column.append(value)

    n, k = len(totals), len(tasks)
    lag_pairs, correlation = lag_one(totals)
    # Both variances have the same divisor. The denominator and the grand
    # total are invariant under every within-column permutation, including ties.
    denominator = sum(_ss(column) for column in columns)
    observed = _ss(list(totals.values()))
    grand_total_squared = sum(totals.values()) ** 2
    numerators: list[int] = []
    if n >= 2:
        for _ in range(DRAWS):
            shuffled = [column.copy() for column in columns]
            for column in shuffled:
                rng.shuffle(column)
            if denominator:
                sum_squares = sum(sum(row) ** 2 for row in zip(*shuffled, strict=True))
                numerators.append(n * sum_squares - grand_total_squared)
    if not numerators:
        return Estimate(n, k, None, None, None, None, None, lag_pairs, correlation)

    quantile = sorted(numerators)[QUANTILE_RANK - 1]
    tail = sum(value >= observed for value in numerators)
    return Estimate(
        n,
        k,
        Fraction(observed, denominator),
        Fraction(quantile, denominator),
        Fraction(1 + tail, DRAWS + 1),
        tail,
        observed > 2 * denominator and observed > quantile,
        lag_pairs,
        correlation,
    )


def _error_bins() -> dict[str, int]:
    return dict(old_only=0, new_only=0, both=0)


def count_campaign(campaign: Campaign, rng: random.Random) -> Row:
    by_side = _error_bins()
    by_round = {number: _error_bins() for number in sorted(campaign.rounds)}
    by_first = {first: _error_bins() for first in ("old", "new", UNKNOWN)}
    pair_rows: list[Row] = []
    for number, pairs in sorted(campaign.rounds.items()):
        for task, pair in sorted(pairs.items()):
            if pair.error is not None:
                for group in (by_side, by_round[number], by_first[pair.first]):
                    group[pair.error] += 1
            pair_rows.append(dict(round=number, task=task, **asdict(pair), d=pair.d))
    treatments: dict[str, Row] = {}
    for name, substitute in (("complete_cases", None), ("minus_one", -1), ("plus_one", 1)):
        result = estimate(campaign, substitute, rng)
        treatments[name] = {
            key: round(float(value), 6) if isinstance(value, (Fraction, float)) else value
            for key, value in asdict(result).items()
        }
    return dict(
        pairs=pair_rows,
        errors=dict(by_side=by_side, by_round=by_round, by_first=by_first),
        treatments=treatments,
    )


def count(roster: list[Row], dispositions: object, repo: Path) -> Row:
    if not isinstance(dispositions, list) or not all(isinstance(d, dict) for d in dispositions):
        raise ValueError("expected ordered roster and disposition arrays")
    labels = [row["label"] for row in roster]
    if len(set(labels)) != len(labels) or labels != [d["label"] for d in dispositions]:
        raise ValueError("disposition labels must match the unique ordered roster exactly")
    seen: set[Path | tuple[int, int]] = set()
    for row, disposition in zip(roster, dispositions, strict=True):
        status = disposition["disposition"]
        if set(disposition) != {"label", "disposition"} or status not in {
            "void",
            "unstarted",
            "counted",
            "error-prefix",
            "interrupted-prefix",
        }:
            raise ValueError("invalid disposition")
        store = (repo / row["path"]).resolve()
        if status == "unstarted":
            if row["format"] == "check-change":
                wrapper = store.parent
                evidence = (
                    "command.json",
                    "environment.json",
                    "wrapper.stdout",
                    "wrapper.stderr",
                    "receipts",
                )
            else:
                wrapper = store.parent.parent
                evidence = ("execution.json", "finished.json")
            if store.exists() or any((wrapper / name).exists() for name in evidence):
                raise ValueError(f"{store}: campaign evidence contradicts unstarted disposition")
        identity: Path | tuple[int, int] = store
        if store.exists():
            stat = store.stat()
            identity = (stat.st_dev, stat.st_ino)
        if identity in seen:
            raise ValueError(f"duplicate store: {store}")
        seen.add(identity)
    rng = random.Random(SEED)
    campaigns: list[Row] = []
    examined = 0
    for row, d in zip(roster, dispositions, strict=True):
        status = d["disposition"]
        result = dict(row, status=status)
        if status not in ("void", "unstarted"):
            location = repo / row["path"]
            if row["format"] == "check-change":
                campaign = read_check_change(location, status, label=row["label"])
            elif row["format"] == "size-0":
                if (
                    not (location / "manifest.json").is_file()
                    or location.resolve().name.split("@")[0] != row["label"]
                ):
                    raise ValueError(f"{location}: registered Size-0 store identity differs")
                campaign = read_size_zero(location, status)
            else:
                raise ValueError(f"unknown format {row['format']}")
            result.update(count_campaign(campaign, rng))
            examined += 1
        campaigns.append(result)
    return dict(seed=SEED, permutations=DRAWS, campaigns_examined=examined, campaigns=campaigns)


def disposition_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate field in dispositions")
    return fields


def _display(value: object) -> str:
    if value is None:
        return "undefined"
    return f"{value:.6f}" if isinstance(value, float) else str(value)


def markdown(report: Row) -> str:
    lines = [
        "| Campaign | Treatment | n | k | R | q0.975 | p | Flag | Lag-one |",
        "|---|---|---:|---:|---:|---:|---:|---|---:|",
    ]
    for campaign in report["campaigns"]:
        label = campaign["label"].replace("|", r"\|")
        if "treatments" not in campaign:
            lines.append(f"| {label} | {campaign['status']} | — | — | — | — | — | — | — |")
            continue
        for name, result in campaign["treatments"].items():
            cells = [
                _display(result[k]) for k in ("n", "k", "r", "q975", "p", "flagged", "lag_one")
            ]
            lines.append("| " + " | ".join([label, name, *cells]) + " |")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--roster", required=True, type=Path)
    parser.add_argument("--dispositions", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        raw = args.roster.read_bytes()
        if hashlib.sha256(raw).hexdigest() != ROSTER_SHA256:
            raise ValueError("roster differs from the registered SHA-256")
        report = count(
            json.loads(raw),
            json.loads(args.dispositions.read_bytes(), object_pairs_hook=disposition_fields),
            Path.cwd(),
        )
        args.out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(2, f"depcount: {exc}\n")
    print(markdown(report))


if __name__ == "__main__":
    main()
