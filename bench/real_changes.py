"""Chronological, descriptive replay of the seven actual Gate 2 changes.

Run python -m bench.real_changes in the isolated agentstats validator to
verify the archived receipt. Supply --out to write a new aggregate file.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

from arci.change_tuned import TunedState, build_rule
from arci.schema import Verdict
from bench.tuned.competitor import COMPARATOR, Gate
from bench.tuned.worlds import Round, Sample, Scenario
from bench.tuned_history import COMMIT, DIGEST, DIR, LABELS, History, history, load, read_blobs

CHANGES = (
    "an-agent-bare",
    "an-agent-effort",
    "an-agent-old",
    "oa-agent-effort",
    "oa-agent-swap",
    "an-tool-effort",
    "oa-tool-swap",
)
CHANGE_DIGEST = "2e1c651edb2a289d544735c0adca372f31c1e42e867cca59262155a9858b0931"
OUTPUT = Path(__file__).with_name("real_changes_results.json")
LABEL_BITS = {"pass": "1", "fail": "0", "error": "?"}


def verify_candidates(blobs: dict[str, bytes]) -> None:
    manifest = "".join(f"{sha256(blobs[k]).hexdigest()}  {k}\n" for k in sorted(blobs))
    if len(blobs) != 448 or sha256(manifest.encode()).hexdigest() != CHANGE_DIGEST:
        raise ValueError("Gate 2 change data digest changed")


def load_candidates() -> dict[str, bytes]:
    names = sorted(
        f"data/{label}/{cell}.{suffix}"
        for cell in CHANGES
        for label in LABELS
        for suffix in ("jsonl", "meta.json")
    )
    data = subprocess.check_output(
        ["git", "cat-file", "--batch"],
        cwd=Path(__file__).resolve().parents[1],
        input="".join(f"{COMMIT}:{DIR}/{name}\n" for name in names).encode(),
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1"},
    )
    blobs = read_blobs(names, data)
    verify_candidates(blobs)
    return blobs


def candidate(data: bytes, tasks: list[str]) -> str:
    values: dict[str, str] = {}
    for line in data.splitlines():
        row = json.loads(line)
        key, label = row["task_id"], row["outcome"]
        if key in values or label not in LABEL_BITS:
            raise ValueError("invalid or duplicate candidate outcome")
        values[key] = LABEL_BITS[label]
    if len(tasks) != len(values) or set(tasks) != values.keys():
        raise ValueError("candidate tasks differ from registered suite")
    return "".join(values[key] for key in tasks)


def paired(baseline: History, changes: dict[str, bytes], cell: str, model: str) -> History:
    n = len(baseline.tasks)
    rounds: list[Round] = []
    for label, original in zip(LABELS, baseline.rounds, strict=True):
        prefix = f"data/{label}/{cell}"
        meta = json.loads(changes[f"{prefix}.meta.json"])
        bits = candidate(changes[f"{prefix}.jsonl"], baseline.tasks)
        expected = {
            "config": cell,
            "round": label,
            "task": cell.split("-")[1] + "_suite",
            "returncode": 0,
            "timed_out": False,
            "inspect_status": "success",
            "errors": bits.count("?"),
            "void_tasks": bits.count("?"),
            "rows": n,
            "expected_tasks": n,
            "dataset_samples": n,
            "returned_models": [model.split("/", 1)[1]],
        }
        if any(meta.get(k) != v for k, v in expected.items()):
            raise ValueError("candidate metadata and outcomes disagree")
        rounds.append(Round(original.old, bits))
    return History(baseline.tasks, rounds)


def describe(rows: Sequence[Round]) -> dict[str, object]:
    """The baseline is complete. Keep all error positions in both time halves."""
    if not rows or len(rows) % 2:
        raise ValueError("need two equal time halves")
    n = len(rows[0].old)
    half = len(rows) // 2
    outcomes: Counter[str] = Counter()
    counts = [Counter[str]() for _ in range(n)]
    later = [Counter[str]() for _ in range(n)]
    for i, row in enumerate(rows):
        if len(row.old) != n or set(row.old) - {"0", "1"} or set(row.new) - {"0", "1", "?"}:
            raise ValueError("invalid paired history")
        for j, (old, new) in enumerate(zip(row.old, row.new, strict=True)):
            outcomes[old + new] += 1
            (counts if i < half else later)[j][old + new] += 1
    pairs = len(rows) * n
    errors = outcomes["1?"] + outcomes["0?"]
    net = outcomes["10"] - outcomes["01"]
    # Candidate errors can change a baseline pass into a loss, or a failure into a gain.
    lower, upper = net - outcomes["0?"], net + outcomes["1?"]
    always: Counter[str] = Counter()
    repeated: Counter[str] = Counter()
    for a, b in zip(counts, later, strict=True):
        for label, direction in (("10", "loss"), ("01", "gain")):
            always[direction] += a[label] == b[label] == half
            repeated[direction] += 2 * min(a[label], b[label]) >= half
    return {
        "tasks": n,
        "rounds": len(rows),
        "pairs": pairs,
        "candidate_errors": errors,
        "losses": outcomes["10"],
        "gains": outcomes["01"],
        "ties": outcomes["11"] + outcomes["00"],
        "observed_loss_points": (100 * net / (pairs - errors) if pairs > errors else None),
        "loss_points_bounds": [100 * lower / pairs, 100 * upper / pairs],
        "always_loss_tasks": always["loss"],
        "always_gain_tasks": always["gain"],
        "repeated_loss_tasks": repeated["loss"],
        "repeated_gain_tasks": repeated["gain"],
    }


def arci_replay(rows: Sequence[Round], points: int, *, centered: bool) -> dict[str, object]:
    """Evaluate a single unmodified chronological prefix with the product monitors."""
    if len(rows) < 20:
        raise ValueError("need the first 20 complete rounds")
    n = len(rows[0].old)
    rule = build_rule(
        "history",
        [str(i) for i in range(n)],
        20,
        margin=str(Fraction(points, 100)),
        centered=centered,
        sparse=not centered,
    )
    rule.check_plan()
    state = TunedState(rule)
    for r, row in enumerate(rows[:20], 1):
        if len(row.old) != n or set(row.old) - {"0", "1"} or set(row.new) - {"0", "1", "?"}:
            raise ValueError("invalid paired history")
        pairs = [
            (int(a), None if b == "?" else int(b)) for a, b in zip(row.old, row.new, strict=True)
        ]
        if centered:
            verdict = state.step_pairs(pairs)
        else:
            verdict = state.step(
                pairs.count((1, 0)),
                pairs.count((0, 1)),
                known_losses=pairs.count((1, None)),
                known_gains=pairs.count((0, None)),
                baseline_successes=row.old.count("1"),
            )
        if state.held or verdict is not Verdict.INCONCLUSIVE or r == 20:
            return {
                "verdict": verdict.value,
                "rounds": r,
                "launches": 1 + 2 * r,
                "stake": rule.stake,
                "held": state.held,
                "flags": list(state.flags),
            }
    raise AssertionError("no terminal round")


def replay(source: History, points: int, gate: Gate) -> dict[str, object]:
    """K10 gets ten rounds once. Each sequential method sees the same prefix."""
    rows = source.rounds[:20]
    n = len(source.tasks)
    if n not in (100, 200) or points not in (2, 3) or len(rows) != 20:
        raise ValueError("unsupported real-change design")
    scenario = Scenario("primary", n, Fraction(points, 100), Fraction(0))
    sample = Sample(tuple(rows[:10]), ())
    verdict, k = gate.evaluate(scenario, sample, full=True)["fresh"]
    if k != 10:
        raise ValueError("K10 must use a single fixed look")
    return {
        "tasks": n,
        "margin_points": points,
        "first_10": describe(rows[:10]),
        "first_20": describe(rows),
        "centered": arci_replay(rows, points, centered=True),
        "sparse": arci_replay(rows, points, centered=False),
        "K10": {"verdict": verdict, "rounds": k, "launches": 2 * k},
    }


def run() -> dict[str, object]:
    base, changes = load(), load_candidates()
    configs = {item["id"]: item["model"] for item in json.loads(base["configs.json"])["configs"]}
    gate = Gate()
    cells: dict[str, object] = {}
    for cell in CHANGES:
        baseline = history(base, cell.rsplit("-", 1)[0])
        source = paired(baseline, changes, cell, configs[cell])
        cells[cell] = {
            "all": describe(source.rounds),
            "replays": [
                replay(source.subset(n), points, gate)
                for n in (100, 200)
                if len(source.tasks) >= n
                for points in (2, 3)
            ],
        }
    return {
        "scope": "Descriptive retrospective replay of actual changes. No ground truth, "
        "power, error-rate or superiority inference. Within-round dependence is possible.",
        "source": {
            "commit": COMMIT,
            "path": DIR,
            "baseline_manifest_sha256": DIGEST,
            "change_manifest_sha256": CHANGE_DIGEST,
            "change_blobs": len(changes),
            "rounds": LABELS,
            "baseline": "base-1",
        },
        "units": "Loss in percentage points is baseline minus candidate on complete pairs. "
        "Bounds retain every pair and allow both binary completions of each candidate error. "
        "Always counts a direction on every round. Repeated counts a direction on at least "
        "half the scheduled rounds in each chronological half, including always.",
        "design": "No resampling, arm swaps or synthetic flips. 96-task agent suites are "
        "descriptive only. Tool subsets use the first 100 or 200 tasks by ascending SHA-256 "
        "of UTF-8 ID. ARCI uses up to 20 rounds and includes one discovery launch. "
        "K10 uses one fixed look at 10 rounds per arm. Launches are replay costs.",
        "K10": COMPARATOR,
        "changes": cells,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    result = (json.dumps(run(), indent=2, allow_nan=False) + "\n").encode()
    if args.out is None:
        if json.loads(OUTPUT.read_bytes()) != json.loads(result):
            raise ValueError("historical replay differs from the archived receipt")
        print("All seven changes matched the historical receipt")
    else:
        with args.out.open("xb") as output:
            output.write(result)
