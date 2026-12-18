"""Read-only shadow study for one ordered stream of released check-change campaigns.

    python -B -m bench.ledger_shadow PRIVATE_INDEX.json --index-sha256 SHA256

Have the trusted scheduler record *every* consecutive campaign in order, errors
included. Pin the index digest independently before inspecting retention. Example
private index (directory names are absolute or relative to the index):

    {"schema":"arci-ledger-shadow/1","campaigns":[
        {"sequence":1,"directory":"job-1","manifest_sha256":"<64 hex characters>"}]}

Use the ordinary released runner with --provenance and no ledger or outer
launch/time/price limits. Its registered statistical horizon stays in force.
Only verified campaign artifacts are read. The verifier requires a POSIX host.
Gaps, repeats, pre-censored campaigns and unverifiable attempts invalidate the
entire study. The digest binds order and contents, not provenance or completeness
of the scheduler's source stream. Do not submit simulated or filtered evidence.

Preregister a complete chronological stream and its final enrollment count.
Require simultaneous confidence at the two fixed risk thresholds below.
Only aggregate counts and rates go to stdout. Exit 0 means the shadow thresholds
were reached, 4 means they were missed, and 3 means invalid evidence. Real runner
fault and enforcement checks, statistical qualification, and independent review
remain separate gates. No model or command is launched and no ledger is modified.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Literal

from pydantic import Field

from arci.change_manifest import verify_manifest
from arci.change_report import verified_report
from arci.hashing import hash_bytes
from arci.importers import loads_json
from arci.launch_ledger import ALLOWANCE, CAPACITY, POLICY, advance, check_windows, limit
from arci.schema import Model, Sha256


class _Entry(Model):
    sequence: int = Field(ge=1)
    directory: str = Field(min_length=1)
    manifest_sha256: Sha256


class _Index(Model):
    schema_id: Literal["arci-ledger-shadow/1"] = Field(alias="schema")
    campaigns: list[_Entry] = Field(min_length=1)


@dataclass(frozen=True)
class _Outcome:
    tasks: int
    cluster: str
    verdict: str
    attempts: int
    history: tuple[str, ...]


def _load(index: Path, expected: str) -> Iterator[_Outcome]:
    if index.is_symlink() or not index.is_file():
        raise ValueError("missing private index")
    raw = index.read_bytes()
    if hash_bytes(raw) != expected:
        raise ValueError("index digest differs")
    roster = _Index.model_validate(loads_json(raw.decode()), strict=True)
    seen: set[str] = set()
    directories: set[Path] = set()
    last: datetime | None = None
    for position, entry in enumerate(roster.campaigns, 1):
        root = index.parent / entry.directory
        directory = root.resolve(strict=True)
        if (
            entry.sequence != position
            or entry.manifest_sha256 in seen
            or directory in directories
            or root.is_symlink()
            or not directory.is_dir()
        ):
            raise ValueError("invalid shadow roster")
        seen.add(entry.manifest_sha256)
        directories.add(directory)
        manifest = verify_manifest(directory, expected_sha256=entry.manifest_sha256)
        provenance = loads_json(manifest.evidence["provenance.json"].decode())
        start = datetime.fromisoformat(provenance["started_at"])
        if start.utcoffset() is None or (last is not None and start <= last):
            raise ValueError("campaign start order differs from roster")
        last = start
        report, _ = verified_report(directory, redact_task_ids=True)
        if hash_bytes((directory / "manifest.json").read_bytes()) != entry.manifest_sha256:
            raise ValueError("campaign changed during replay")
        spend = report.budget
        if spend is None or spend.caps or spend.reasons:
            raise ValueError("reference stream requires uncensored version-2 campaigns")
        # A launch failure can account for one or both attempts in an incomplete pair.
        n = spend.launches
        rounds = report.rounds
        verdict = report.verdict
        history = tuple(r.verdict for r in report.history)
        if (
            type(n) is not int
            or len(history) != rounds
            or verdict not in ("PASS", "BLOCK", "INCONCLUSIVE", "ERROR")
            or not 1 + 2 * rounds <= n <= 1 + 2 * rounds + (2 if verdict == "ERROR" else 0)
            or (rounds == 0 and verdict != "ERROR")
            or (rounds and (report.pairs <= 0 or report.pairs % rounds))
            or (
                report.cluster not in ("none", "round")
                and not (report.cluster is None and verdict == "ERROR" and n == 1)
            )
            or any(h != "INCONCLUSIVE" for h in history[:-1])
            or (rounds and history[-1] != (verdict if n == 1 + 2 * rounds else "INCONCLUSIVE"))
        ):
            raise ValueError("inconsistent launch or verdict trace")
        tasks = report.pairs // rounds if rounds else 0
        if not rounds and "plan.json" in manifest.evidence:
            # A failure on either arm of the first pair has no decision history,
            # but the verifier already matched the plan to the registered rule.
            registered = loads_json(manifest.evidence["plan.json"].decode())["tasks"]
            if not isinstance(registered, list) or not registered:
                raise ValueError("missing registered task list")
            tasks = len(registered)
        yield _Outcome(
            tasks,
            report.cluster or "unknown",
            verdict,
            n,
            history,
        )


@dataclass
class _Counts:
    campaigns: int = 0
    reference_launches: int = 0
    ledger_launches: int = 0
    decisive: int = 0
    retained: int = 0
    truncated: int = 0
    source_errors: int = 0
    projected_errors: int = 0

    def add(self, row: _Outcome, used: int, projected: str) -> None:
        self.campaigns += 1
        self.reference_launches += row.attempts
        self.ledger_launches += used
        self.truncated += used < row.attempts
        self.source_errors += row.verdict == "ERROR"
        self.projected_errors += projected == "ERROR"
        if row.verdict in ("PASS", "BLOCK"):
            self.decisive += 1
            self.retained += projected == row.verdict

    def report(self) -> dict[str, object]:
        return dict(
            **vars(self),
            reference_mean_launches=self.reference_launches / self.campaigns,
            ledger_mean_launches=self.ledger_launches / self.campaigns,
            lost=self.decisive - self.retained,
            retention=self.retained / self.decisive if self.decisive else None,
        )


def retention_gates(campaigns: int, decisive: int, retained: int) -> dict[str, bool]:
    """Two fixed one-sided confidence tests on a dependent chronology.

    M indicates a lost reference decision. For H = reference decisive or
    H = 1, take r = 1/20 or 1/100 respectively, and X = 4/5 (r H - M).
    Given the prior history F, E[(1+X) exp(-E[X|F]) | F] <= 1.
    Thus with probability >= .975 the product of (1+X) cannot reach 40
    while the cumulative conditional expected X is nonpositive. The two
    simultaneous tests control summed conditional risks on this stream.
    No independence of campaigns, extrapolation or post-hoc choice of r.
    Compare integer powers exactly. No floating point decides the gates.
    """
    if any(type(x) is not int for x in (campaigns, decisive, retained)) or not (
        0 <= retained <= decisive <= campaigns
    ):
        raise ValueError("inconsistent shadow counts")
    lost = decisive - retained
    return {
        "coverage": campaigns >= 1000,
        "decisive": decisive >= 100,
        "retention": decisive > 0 and 20 * lost <= decisive,
        "absolute_loss": campaigns > 0 and 100 * lost <= campaigns,
        "retention_confidence": 26**retained * 6**lost >= 40 * 25**decisive,
        "absolute_confidence": 126 ** (campaigns - lost) * 26**lost >= 40 * 125**campaigns,
    }


def evaluate(index: Path, expected: str) -> dict[str, object]:
    """Project the same stopping rule on retained prefixes, with one empty bank at entry."""
    total = _Counts()
    breakdown: dict[str, dict[str, _Counts]] = {
        key: {} for key in ("size", "cluster", "reference_verdict", "stop", "opening_balance")
    }
    cold: dict[str, dict[str, object]] = {}
    charges: list[int] = []
    balance = 0
    for row in _load(index, expected):
        ceiling = limit(balance)
        used = min(row.attempts, ceiling)
        # Reached errors charge all attempts and never earn. A budget stop
        # *before* a later error sees only the earlier, complete prefix.
        verdict = row.verdict
        if used < row.attempts:
            verdict = row.history[(used - 1) // 2 - 1]
            if verdict != "INCONCLUSIVE":
                raise ValueError("unexpected early crossing")
        opening = (
            "0"
            if not balance
            else "1-20"
            if balance <= 20
            else "21-59"
            if balance < CAPACITY
            else "60"
        )
        total.add(row, used, verdict)
        stop = (
            "ledger_budget"
            if used < row.attempts
            else {"PASS": "crossing", "BLOCK": "crossing", "ERROR": "error", "INCONCLUSIVE": "cap"}[
                verdict
            ]
        )
        for key, label in (
            ("size", str(row.tasks) if row.tasks else "unknown"),
            ("cluster", row.cluster),
            ("reference_verdict", row.verdict),
            ("stop", stop),
            ("opening_balance", opening),
        ):
            breakdown[key].setdefault(label, _Counts()).add(row, used, verdict)
        charges.append(used)
        balance = advance(balance, used, earn=used >= 3 and verdict != "ERROR")
        if total.ledger_launches > ALLOWANCE * total.campaigns:
            raise ValueError("prefix overspend")
        if total.campaigns in (1, 5, 20, 100):
            cold[str(total.campaigns)] = total.report() | {"balance": balance}
    worst = check_windows(charges)
    gates = retention_gates(total.campaigns, total.decisive, total.retained)
    return dict(
        schema="arci-ledger-shadow-result/2",
        joint_confidence=0.95,
        absolute_loss=(total.decisive - total.retained) / total.campaigns,
        policy=POLICY,
        capacity=CAPACITY,
        opening=0,
        closing=balance,
        max_window_excess=worst,
        total=total.report(),
        cold_start=cold,
        by={
            key: {label: v.report() for label, v in group.items()}
            for key, group in breakdown.items()
        },
        gates=gates,
        shadow_pass=all(gates.values()),
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only ledger shadow replay")
    parser.add_argument("index", type=Path)
    parser.add_argument("--index-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        report = evaluate(args.index, args.index_sha256)
    except Exception:
        # Verifier exceptions can contain paths, task IDs, command strings and
        # excerpts of private evidence. Never echo one into the study output.
        print("Invalid or incomplete shadow evidence.", file=sys.stderr)
        return 3
    print(json.dumps(report, sort_keys=True, allow_nan=False))
    return 0 if report["shadow_pass"] else 4


if __name__ == "__main__":
    raise SystemExit(main())
