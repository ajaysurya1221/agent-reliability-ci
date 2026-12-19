"""Replay the two supported archived tool changes on v8 without resampling.

Run python -m bench.v8_real --lock-sha256 SHA --out results.json in the
isolated validator. This reads local, digest-checked Git objects only.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterator
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from typing import Any

from arci.change_tuned import TunedState, build_rule
from arci.schema import Verdict
from bench import real_changes
from bench.tuned.archive import dump, read, write
from bench.tuned.competitor import COMPARATOR, Gate
from bench.tuned_history import COMMIT, DIGEST, History, history, load

ROOT = Path(__file__).parent
LOCK = ROOT / "v8_lock.json"
RECEIPT = "b2e14dc06d59368a3464c2c245f89d9beba3f59ecbae70f44f5e997b31dbac19"
TOOLS = ("an-tool-effort", "oa-tool-swap")


def historical_receipt() -> dict[str, Any]:
    previous = read(real_changes.OUTPUT)
    if sha256(dump(previous)).hexdigest() != RECEIPT or previous["K10"] != COMPARATOR:
        raise ValueError("unexpected v7 historical receipt")
    return previous


def paths() -> Iterator[tuple[str, History]]:
    baseline, changes = load(), real_changes.load_candidates()
    configs = {x["id"]: x["model"] for x in json.loads(baseline["configs.json"])["configs"]}
    for name in TOOLS:
        original = history(baseline, name.rsplit("-", 1)[0])
        source = real_changes.paired(original, changes, name, configs[name])
        yield name, source


def replay(source: History, points: int, policy_digest: str) -> dict[str, Any]:
    n = len(source.tasks)
    rows = source.rounds[:20]
    if n not in (100, 200) or points not in (2, 3) or len(rows) != 20:
        raise ValueError("unsupported historical design")
    if any(len(row.old) != n or len(row.new) != n for row in rows):
        raise ValueError("invalid task count")
    real_changes.describe(rows)
    rule = build_rule(
        "history",
        [f"t{i:03d}" for i in range(n)],
        20,
        margin=str(Fraction(points, 100)),
        centered_v2=True,
    )
    rule.check_plan()
    if rule.stake != "centered/2:" + policy_digest:
        raise ValueError("v8 policy does not match lock")
    state = TunedState(rule)
    for row in rows:
        state.step_pairs(
            [(int(a), None if b == "?" else int(b)) for a, b in zip(row.old, row.new, strict=True)]
        )
        if state.held or state.verdict is not Verdict.INCONCLUSIVE:
            break
    return dict(
        verdict=state.verdict.value,
        rounds=state.round,
        launches=1 + 2 * state.round,
        stake=rule.stake,
        held=state.held,
        flags=list(state.flags),
    )


def study(fingerprint: str) -> dict[str, Any]:
    from bench.v8_compare import registered

    locked = registered(LOCK, fingerprint)
    previous = historical_receipt()
    gate = Gate()
    cells: list[dict[str, Any]] = []
    for name, source in paths():
        original = previous["changes"][name]
        if real_changes.describe(source.rounds) != original["all"]:
            raise ValueError("historical full-series summary changed")
        designs = [(n, m) for n in (100, 200) for m in (2, 3)]
        for (n, points), archived in zip(designs, original["replays"], strict=True):
            panel = source.subset(n)
            # Includes one fixed full-package K10 call plus fresh v7 and sparse replays.
            observed = real_changes.replay(panel, points, gate)
            if observed != archived:
                raise ValueError(f"historical replay changed for {name}, {n}, {points}")
            v8 = replay(panel, points, locked[f"{n}:{points}"]["digest"])
            cells.append(
                dict(
                    change=name,
                    tasks=n,
                    margin_points=points,
                    prefix_sha256=sha256(dump(panel.rounds[:20])).hexdigest(),
                    first_10=observed["first_10"],
                    first_20=observed["first_20"],
                    K10=observed["K10"],
                    v7=observed["centered"],
                    v8=v8,
                )
            )
    return dict(
        version="arci-v8-real/1",
        diagnostic_only=True,
        lock_sha256=fingerprint,
        historical_receipt_sha256=RECEIPT,
        comparator=COMPARATOR,
        source_commit=COMMIT,
        baseline_manifest_sha256=DIGEST,
        change_manifest_sha256=real_changes.CHANGE_DIGEST,
        design=[
            "Two tool changes each contribute four nested replays. "
            "The 100-task panel is the first half of the 200-task panel in task-ID hash order.",
            "Both margins use the same chronological pairs. K10 takes one look at ten rounds "
            "per arm. ARCI pays discovery plus two launches per round, up to 20 rounds.",
            "K10, v7, sparse and the paired summaries reproduce the historical receipt. "
            "V8 uses the locked policy and all standard monitors.",
        ],
        limits=[
            "These two previously inspected changes have no known ground truth. "
            "Eight overlapping paths cannot estimate power, error rates or superiority.",
            "Dependence within rounds is possible. Launch counts are hypothetical replay costs.",
            "The five 96-task agent suites are outside both centered registrations.",
        ],
        cells=cells,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lock-sha256", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError(args.out)
    write(args.out, study(args.lock_sha256))


if __name__ == "__main__":
    main()
