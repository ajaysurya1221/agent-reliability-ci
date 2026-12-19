"""Review Centered evidence without granting CI, collection or deployment privileges."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from hashlib import sha256
from math import log, sqrt
from pathlib import Path
from typing import Any, Literal

from pydantic import Field, model_validator

from bench.centered_confirmation import Hash
from bench.centered_rebuild import STEPS
from bench.centered_round import Strict
from bench.tuned.archive import dump, read, write
from bench.v8_release import ROOT, SEAL, decision
from bench.v21_compare import aggregate, fingerprints

STAGES = ("shadow", "internal", "5%", "25%", "100%")


class Campaign(Strict):
    """One externally reviewed record from a non-binding qualification or canary stage."""

    id: Hash
    registration: Hash
    stage: Literal["shadow", "internal", "5%", "25%", "100%"]
    n: int
    points: int
    launches: int = Field(ge=1)
    adjudication: Literal["unchanged", "regression", "mixed"]
    loss_side: Literal["below", "boundary", "above"]
    verdict: Literal["PASS", "BLOCK", "INCONCLUSIVE", "ERROR"]
    previous_ledger: Hash | None
    approval_receipt: Hash | None
    independently_reviewed: bool
    integrity_failure: bool
    incident: bool
    contract_breach: bool
    drift: bool

    @model_validator(mode="after")
    def design(self) -> Campaign:
        if self.n not in (100, 200) or self.points not in (2, 3):
            raise ValueError("unsupported canary design")
        if self.adjudication == "unchanged" and self.loss_side != "below":
            raise ValueError("an unchanged pair must be below the margin")
        return self


def prefix(records: list[Campaign]) -> str:
    """Digest of the canonical ordered records covered by a stage review."""
    return sha256(dump([r.model_dump() for r in records])).hexdigest()


def outcomes(batch: list[Campaign]) -> dict[str, dict[str, int | float]]:
    summary = {}
    for n, m in sorted({(r.n, r.points) for r in batch}):
        rows = [r for r in batch if (r.n, r.points) == (n, m)]
        summary[f"{n}:{m}"] = dict(
            campaigns=len(rows),
            mean_launches=sum(r.launches for r in rows) / len(rows),
            inconclusive=sum(r.verdict == "INCONCLUSIVE" for r in rows),
            errors=sum(r.verdict == "ERROR" for r in rows),
            drift=sum(r.drift for r in rows),
            pass_null=sum(r.loss_side != "below" for r in rows),
            false_pass=sum(r.loss_side != "below" and r.verdict == "PASS" for r in rows),
            block_null=sum(r.loss_side != "above" for r in rows),
            false_block=sum(r.loss_side != "above" and r.verdict == "BLOCK" for r in rows),
        )
    return summary


def monitor(records: list[Campaign], registration: str) -> dict[str, object]:
    """Retain every failure. A clean monitoring result requests review only."""
    seen: set[str] = set()
    approvals: set[str] = set()
    history: list[Campaign] = []
    results: dict[str, Any] = {}
    for index, stage in enumerate(STAGES):
        batch = [r for r in records if r.stage == stage]
        prior = prefix(history) if index else None
        history.extend(batch)
        if records[: len(history)] != history:
            raise ValueError("out-of-order canary campaigns")
        totals: Counter[tuple[int, int]] = Counter()
        costs: Counter[tuple[int, int]] = Counter()
        approval = batch[0].approval_receipt if batch else None
        if batch and (
            (index == 0 and approval is not None)
            or (
                index
                and (not approval or approval in approvals or approval in (prior, registration))
            )
            or any(r.previous_ledger != prior or r.approval_receipt != approval for r in batch)
        ):
            return dict(action="suspend", stage=stage, reason="missing or stale review")
        if approval:
            approvals.add(approval)
        for i, r in enumerate(batch, 1):
            if r.id in seen or r.registration != registration:
                raise ValueError("duplicate or mismatched campaign")
            seen.add(r.id)
            if (
                r.integrity_failure
                or r.verdict == "ERROR"
                or r.incident
                or r.contract_breach
                or r.drift
                or r.launches > 41
                or r.launches < 3
                or r.launches % 2 == 0
            ):
                results[stage] = outcomes(batch[:i])
                return dict(action="suspend", stage=stage, record=r.id, metrics=results)
            totals[r.n, r.points] += 1
            costs[r.n, r.points] += r.launches
            # A single long campaign is legal. Never skip a scheduled check,
            # even if this ledger already contains later cheaper campaigns.
            if i % 100 == 0 and any(costs[k] > 20 * v for k, v in totals.items()):
                results[stage] = outcomes(batch[:i])
                return dict(
                    action="suspend",
                    stage=stage,
                    record=r.id,
                    reason="mean launch cost",
                    metrics=results,
                )
        results[stage] = outcomes(batch)
        minimum = 500 if index == 0 else 100
        ready = (
            len(batch) >= minimum
            and len(batch) % 100 == 0
            and len(totals) == 4
            and all(r.independently_reviewed for r in batch)
            and (index > 0 or len({r.adjudication for r in batch}) == 3)
        )
        if not ready:
            if len(history) != len(records):
                return dict(action="suspend", stage=stage, reason="premature expansion")
            return dict(
                action="hold", stage=stage, observed=len(batch), minimum=minimum, metrics=results
            )
        if len(history) == len(records):
            return dict(
                action="independent review",
                stage=stage,
                observed=len(batch),
                metrics=results,
                prefix_sha256=prefix(history),
            )
    raise ValueError("unknown stage")


def review_ledger(path: Path, expected: str, registration: str) -> dict[str, object]:
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError("ledger differs from the externally reviewed digest")
    records = [Campaign.read_json(line) for line in raw.splitlines()]
    status = monitor(records, registration)
    return dict(**status, ledger_sha256=expected, eligible_for_ci=False)


def audit() -> dict[str, Any]:
    historical = decision()
    if historical != read(ROOT / "v8_release_results.json"):
        raise ValueError("historical decision changed")
    lock = read(ROOT / "v8_lock.json")
    rebuild = read(ROOT / "centered_rebuild_receipt.json")
    if (
        rebuild["canonical_lock"] != SEAL
        or rebuild["module_sha256"] != lock["module_sha256"]
        or rebuild["steps"] != list(STEPS)
        or rebuild["matches"] is not True
        or rebuild["environment"] != read(ROOT / "centered_environment.json")
    ):
        raise ValueError("unverified historical reconstruction")
    docs = {
        name: read(ROOT / (name + ".json"))
        for name in (
            "v21_results",
            "v21_initial",
            "v21_cost",
            "v21_followup",
            "centered_dependence_results",
            "centered_rebuild_receipt",
            "centered_incident_digest",
            "paired_pilot_v3_results",
            "centered_oracle_results",
            "v8_transfer",
            "v8_incidents_results",
            "v8_stress",
        )
    }
    sample = docs["v21_results"]
    stress = docs["centered_dependence_results"]
    fixture = docs["paired_pilot_v3_results"]
    extra = docs["v21_cost"]
    if extra["source_sha256"] != sha256(dump(sample) + b"\n").hexdigest():
        raise ValueError("follow-up does not reference the development study")
    if (
        sample["hashes"] != fingerprints()
        or stress["implementation"] != sample["hashes"]
        or stress["protocol"]
        != sha256(
            (ROOT / "centered_confirmation.py").read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest()
    ):
        raise ValueError("changed study implementation")
    if (
        fixture["live_eligible"]
        or fixture["spent_microusd"] != 0
        or fixture["reserved_calls"] != 32804
        or fixture["held_microusd"]
        or fixture["waves"] != 6904
        or fixture["raw_correct"] != 32804
        or fixture["clean_probe"]["calls"] != 800
        or fixture["clean_probe"]["misses"] != 0
        or fixture["clean_probe"]["review_required"] is not True
        or fixture["operational_status"] != "hold"
        or fixture["within_control_limit_if_independent_waves"] is not True
        or fixture["state"] != "COMPLETE"
    ):
        raise ValueError("pilot rehearsal mismatch")
    rows = sample["rows"]
    if sample["eligible_for_ci"] or len(rows) != 504 or sample["summary"] != aggregate(rows):
        raise ValueError("invalid or incomplete development study")
    estimates = [r["methods"]["v21"][3] for r in rows]
    upper = [
        cost + 38 * sqrt(log(len(rows) / 0.015) / (2 * r["reps"]))
        for r, cost in zip(rows, estimates, strict=True)
    ]
    losses: list[dict[str, Any]] = []
    for r in rows:
        if r["stage"] == "synthetic":
            continue
        for ref in ("K10", "v7", "v7_20"):
            delta = (r["methods"]["v21"][7] - r["methods"][ref][7]) / r["reps"]
            if delta <= -0.01:
                losses.append(
                    dict(
                        source=r["source"],
                        n=r["n"],
                        m=r["m"],
                        shape=r["shape"],
                        comparator=ref,
                        delta=delta,
                    )
                )
    peak = max(r["methods"]["v21"][5] for r in rows)
    return dict(
        version="centered-review/1",
        decision="research only",
        eligible_for_ci=False,
        live_authorized=False,
        historical_lock=SEAL,
        receipts={k: sha256(dump(v)).hexdigest() for k, v in docs.items()},
        development=dict(
            mean_overruns=sum(x > 20 for x in estimates),
            maximum_mean=max(estimates),
            peak_launches=peak,
            nominal_upper_overruns=sum(x > 20 for x in upper),
            nominal_highest_upper=max(upper),
            cost_followup=dict(
                cells=len(extra["rows"]),
                highest_mean=max(r["mean"] for r in extra["rows"]),
                upper_overruns=sum(r["upper"] > 20 for r in extra["rows"]),
                single_cell_mean=docs["v21_followup"]["mean"],
            ),
            material_losses=sorted(losses, key=lambda x: x["delta"]),
        ),
        scope="Descriptive screening on reused panels. Nominal bounds ignore policy selection.",
        pending=[
            "independent timestamp and new panels",
            "external statistical review",
            "native POSIX integration on the reviewed build",
            "audited collection and funding",
            "live controls",
            "shadow adjudication",
            "canary review",
        ],
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--ledger", type=Path)
    parser.add_argument("--ledger-sha256")
    parser.add_argument("--registration")
    args = parser.parse_args()
    if any((args.ledger, args.ledger_sha256, args.registration)):
        if args.out or not all((args.ledger, args.ledger_sha256, args.registration)):
            parser.error("ledger review requires a file, digest and registration only")
        try:
            status = review_ledger(args.ledger, args.ledger_sha256, args.registration)
        except (OSError, ValueError, RecursionError) as exc:
            print(f"Invalid ledger. Suspend enrollment. {exc}")
            return 3
        print(json.dumps(status, sort_keys=True))
        return 3 if status["action"] == "suspend" else 2
    result = audit()
    if args.out:
        write(args.out, result)
    elif result != read(ROOT / "centered_readiness.json"):
        raise ValueError("stale readiness report")
    print(
        result["decision"],
        "-",
        len(result["development"]["material_losses"]),
        "development losses of at least one percentage point",
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
