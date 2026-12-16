"""Dry-run schedules and maximum reservations only. No broker or live execution."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from collections.abc import Iterator, Sequence
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from typing import Annotated, NamedTuple, TypeVar

from pydantic import BaseModel, ConfigDict, Field

from arci.importers import loads_json
from arci.paired_change_launch import require_posix

VERSION = "paired-pilot-v1"
BALANCED = "paired-pilot-v2"
CONTROLS = "paired-pilot-v3"
TASKS = 200
ROUNDS = 40
CONNECT = 4
WAVE = 8
LIMIT = {"connect": 2_000_000, "aa": 18_000_000}
CALLS = {"connect": CONNECT, "aa": TASKS * 2 * 2 * (ROUNDS + 1)}
MAXIMUM = {k: cap // CALLS[k] for k, cap in LIMIT.items()}
Hex = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
T = TypeVar("T", bound=BaseModel)


def read_strict(schema: type[T], data: bytes | str) -> T:
    """Reject ambiguous JSON, including duplicate keys in nested records."""
    try:
        loads_json(data.decode("utf-8") if isinstance(data, bytes) else data)
        return schema.model_validate_json(data)
    except (RecursionError, TypeError) as exc:
        raise ValueError("invalid pilot JSON") from exc


class Evidence(BaseModel):
    """Operator attestations referencing private, independently retained records."""

    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)
    posix_integration_passed: bool
    evaluator_isolated: bool
    per_call_broker_audited: bool
    public_ids_reviewed: bool
    credit_and_price_verified: bool
    posix_pass_sha256: Hex
    isolated_evaluator_audit_sha256: Hex
    broker_audit_sha256: Hex
    protocol_sha256: Hex
    public_id_review_sha256: Hex
    prior_id_hashes: tuple[Hex, ...] = Field(min_length=1)
    funding_and_price_review_sha256: Hex
    checked_utc: str
    available_microusd: int = Field(gt=0)
    connect_max_microusd: int = Field(gt=0)
    aa_max_microusd: int = Field(gt=0)


class BalancedEvidence(Evidence):
    """Review for the fixed eight-worker schedule, independent from v1."""

    schedule_sha256: Hex
    washout_ms: int = Field(gt=0)
    max_skew_ms: int = Field(gt=0)
    timeout_ms: int = Field(gt=0)
    clock_and_capacity_review_sha256: Hex
    collector_review_sha256: Hex
    independent_capacity_verified: bool
    single_attempt_verified: bool


class ControlEvidence(BalancedEvidence):
    """The v3 control study requires independent approvals in addition to v2."""

    offline_qualification_sha256: Hex
    protocol_timestamp_sha256: Hex
    assignment_commitment: Hex
    mask_commitment: Hex
    receipt_authentication_review_sha256: Hex
    independent_control_waves_verified: bool


def public_item(
    rank: int, *, balanced: bool = False, controls: bool = False
) -> tuple[str, str, str]:
    """Public synthetic tool-routing task, including a locally held answer key."""
    if not 0 <= rank < CONNECT + TASKS:
        raise ValueError("rank out of range")
    key = f"{CONTROLS if controls else BALANCED if balanced else VERSION}-{rank:03d}"
    raw = sha256(key.encode("ascii")).digest()
    question, answer = (
        ("sum", "add"),
        ("difference", "subtract"),
        ("product", "multiply"),
        ("ratio", "divide"),
    )[raw[0] % 4]
    prompt = (
        "Return only add, subtract, multiply or divide. "
        f"Which tool gives the {question} of {rank + 501} and {raw[1] + 1}?"
    )
    return key, prompt, answer


class Reservation(NamedTuple):
    phase: str
    design: str
    round: int
    task: str
    wave: int
    slot: int
    private_coin_index: int | None
    exposed: bool
    ceiling_microusd: int


def first_design(number: int, *, balanced: bool = False) -> str:
    """Preassign pseudorandom AB/BA order in blocks of two shocked rounds."""
    if not 0 <= number <= ROUNDS:
        raise ValueError("unknown pilot round")
    if not balanced or number == 0:
        return ("blocked", "paired")[number % 2]
    block, within = divmod(number - 1, 2)
    bit = sha256(f"{BALANCED}/order/{block}".encode("ascii")).digest()[0] & 1
    return ("blocked", "paired")[bit ^ within]


def control_designs(number: int) -> tuple[str, str]:
    """Balance order within the two separate strata, one control round in five."""
    if number == 0:
        return "blocked", "paired"
    controls = number % 5 == 0
    index = number // 5 if controls else number - number // 5
    block, position = divmod(index - 1, 2)
    bit = sha256(f"{CONTROLS}/order/{controls}/{block}".encode("ascii")).digest()[0] & 1
    designs = ("solo", "corun") if controls else ("blocked", "paired")
    return designs if bit == position else (designs[1], designs[0])


def schedule(
    connect: int, aa: int, *, balanced: bool = False, controls: bool = False
) -> Iterator[Reservation]:
    """Order, barriers and coin positions only. Never expose or generate live coins."""
    if (
        type(connect) is not int
        or type(aa) is not int
        or not 0 < connect <= MAXIMUM["connect"]
        or not 0 < aa <= MAXIMUM["aa"]
    ):
        raise ValueError("call ceilings cannot fund the complete schedule")
    for i in range(CONNECT):
        yield Reservation(
            "connect",
            "single",
            0,
            public_item(i, balanced=balanced, controls=controls)[0],
            i,
            0,
            None,
            False,
            connect,
        )
    ids = [public_item(i + CONNECT, balanced=balanced, controls=controls)[0] for i in range(TASKS)]
    for number in range(ROUNDS + 1):
        phase = "clean" if number == 0 else "control" if controls and number % 5 == 0 else "shock"
        coin_offset = number * (TASKS + 1)
        designs = (
            control_designs(number)
            if controls
            else (
                ("blocked", "paired")
                if first_design(number, balanced=balanced) == "blocked"
                else ("paired", "blocked")
            )
        )
        for design in designs:
            # A coin selects one ordering for both whole arm blocks. In paired
            # waves each task has a separate coin and simultaneous slots.
            for index in range(2 * TASKS):
                if design == "blocked":
                    slot, task = divmod(index, TASKS)
                    coin = coin_offset
                    wave = index // WAVE
                else:
                    task, slot = divmod(index, 2)
                    coin = coin_offset + 1 + task
                    wave = (
                        index
                        if design == "solo"
                        else index // WAVE
                        if balanced or controls
                        else task // WAVE
                    )
                yield Reservation(
                    phase,
                    design,
                    number,
                    ids[task],
                    wave,
                    slot,
                    coin,
                    phase == "shock" and slot == 1,
                    aa,
                )


@lru_cache(maxsize=4, typed=True)
def schedule_digest(connect: int, aa: int, balanced: bool, *, controls: bool = False) -> str:
    digest = sha256()
    for call in schedule(connect, aa, balanced=balanced, controls=controls):
        digest.update((json.dumps(call, separators=(",", ":")) + "\n").encode("ascii"))
    return digest.hexdigest()


def blockers(
    evidence: Evidence | None, now: datetime, *, balanced: bool = False, controls: bool = False
) -> list[str]:
    reasons: list[str] = []
    try:
        require_posix()
    except (ValueError, OSError):
        reasons.append("POSIX launch supervisor unavailable on this host")
    if evidence is None:
        return [
            *reasons,
            "missing passing POSIX integration record",
            "missing audited isolated evaluator, reservation broker and protocol",
            "missing public task and prior-ID review",
            "missing current funding and maximum price evidence",
            *(
                [
                    "missing schedule, cooldown and concurrency review",
                    "missing fixed-horizon collector, single-attempt and clock audit",
                ]
                if balanced or controls
                else []
            ),
            *(
                ["missing qualification, timestamp, commitments and authenticated controls"]
                if controls
                else []
            ),
        ]
    if (
        isinstance(evidence, BalancedEvidence) != (balanced or controls)
        or isinstance(evidence, ControlEvidence) != controls
    ):
        reasons.append("pilot evidence is for a different schedule")
    if isinstance(evidence, ControlEvidence):
        approval = (
            evidence.offline_qualification_sha256,
            evidence.protocol_timestamp_sha256,
            evidence.assignment_commitment,
            evidence.mask_commitment,
            evidence.receipt_authentication_review_sha256,
        )
        if (
            "0" * 64 in approval
            or len(set(approval)) != len(approval)
            or not evidence.independent_control_waves_verified
        ):
            reasons.append("missing qualification, distinct commitments or control review")
    if isinstance(evidence, BalancedEvidence):
        if (
            evidence.clock_and_capacity_review_sha256 == "0" * 64
            or not evidence.independent_capacity_verified
        ):
            reasons.append("missing equal concurrency, independent capacity and clock review")
        if evidence.collector_review_sha256 == "0" * 64 or not evidence.single_attempt_verified:
            reasons.append("missing fixed-horizon collector or single-attempt audit")
    documents = (
        evidence.posix_pass_sha256,
        evidence.isolated_evaluator_audit_sha256,
        evidence.broker_audit_sha256,
        evidence.protocol_sha256,
        evidence.public_id_review_sha256,
        evidence.funding_and_price_review_sha256,
    )
    if "0" * 64 in documents:
        reasons.append("missing review records")
    if not evidence.posix_integration_passed:
        reasons.append("POSIX integration has not passed")
    if not evidence.evaluator_isolated or not evidence.per_call_broker_audited:
        reasons.append("unverified evaluator isolation or per-call reservation broker")
    if not evidence.public_ids_reviewed:
        reasons.append("public ID inventory not reviewed")
    if not evidence.credit_and_price_verified:
        reasons.append("unverified account balance or price ceiling")
    if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", evidence.checked_utc):
        raise ValueError("invalid review time")
    review = datetime.fromisoformat(evidence.checked_utc)
    if not timedelta() <= now - review < timedelta(hours=24):
        reasons.append("funding or price check stale or in future")
    previous = set(evidence.prior_id_hashes)
    proposed = {
        sha256(public_item(i, balanced=balanced, controls=controls)[0].encode("ascii")).hexdigest()
        for i in range(CONNECT + TASKS)
    }
    if (
        proposed & previous
        or "0" * 64 in previous
        or len(previous) != len(evidence.prior_id_hashes)
    ):
        reasons.append("prior-ID conflict")
    if (
        evidence.connect_max_microusd > MAXIMUM["connect"]
        or evidence.aa_max_microusd > MAXIMUM["aa"]
    ):
        reasons.append("per-call ceiling exceeds phase budget")
    elif isinstance(evidence, BalancedEvidence) and evidence.schedule_sha256 != schedule_digest(
        evidence.connect_max_microusd, evidence.aa_max_microusd, True, controls=controls
    ):
        reasons.append("schedule digest differs from review")
    needed = CONNECT * evidence.connect_max_microusd + CALLS["aa"] * evidence.aa_max_microusd
    if needed > evidence.available_microusd:
        reasons.append("verified credit cannot cover complete schedule")
    return reasons


def preview(
    evidence: Evidence | None, now: datetime, *, balanced: bool = False, controls: bool = False
) -> dict[str, object]:
    reasons = blockers(evidence, now, balanced=balanced, controls=controls)
    # Missing or over-budget prices cannot create an executable reservation.
    connect, aa = MAXIMUM["connect"], MAXIMUM["aa"]
    if evidence is not None and not reasons:
        connect, aa = evidence.connect_max_microusd, evidence.aa_max_microusd
    counts: Counter[str] = Counter()
    totals: Counter[str] = Counter()
    waves = 0
    last_wave = None
    for call in schedule(connect, aa, balanced=balanced, controls=controls):
        wave = (call.phase, call.design, call.round, call.wave)
        if last_wave != wave:
            waves += 1
            last_wave = wave
        counts[call.phase] += 1
        phase = "connect" if call.phase == "connect" else "aa"
        totals[phase] += call.ceiling_microusd
        if totals[phase] > LIMIT[phase]:
            raise ValueError("phase ceiling exceeded")
    return {
        "version": CONTROLS if controls else BALANCED if balanced else VERSION,
        **(
            {"waves": waves, "workers_per_study_wave": WAVE, "workers_per_solo_wave": 1}
            if controls
            else {"waves": waves, "workers_per_study_wave": WAVE}
            if balanced
            else {}
        ),
        "scope": "offline rehearsal only, no authorization, no calls or reservations",
        "ready_for_external_review": not reasons,
        "blockers": reasons,
        "price_basis": "mathematical limits" if reasons else "attested per-call ceilings",
        "per_call_microusd": {"connect": connect, "aa": aa},
        "phase_limits_microusd": LIMIT,
        "projected_microusd": dict(totals),
        "calls": dict(counts),
        "schedule_sha256": schedule_digest(connect, aa, balanced, controls=controls),
        "spent_microusd": 0,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path)
    versions = parser.add_mutually_exclusive_group()
    versions.add_argument(
        "--v2", action="store_true", help="equal 8-request concurrency, four task pairs per wave"
    )
    versions.add_argument(
        "--v3", action="store_true", help="32 shock rounds and 8 solo/co-run controls"
    )
    args = parser.parse_args(argv)
    try:
        schema = ControlEvidence if args.v3 else BalancedEvidence if args.v2 else Evidence
        evidence = (
            None if args.evidence is None else read_strict(schema, args.evidence.read_bytes())
        )
        report = preview(evidence, datetime.now(UTC), balanced=args.v2, controls=args.v3)
    except (OSError, ValueError, OverflowError):
        print("Invalid pilot evidence. No action taken.")
        return 3
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0 if report["ready_for_external_review"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
