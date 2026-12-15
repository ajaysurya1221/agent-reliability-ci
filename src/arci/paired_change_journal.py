"""Sealed, write-ahead wave records for paired-change v2.

The journal links the previous completed round to the next round. A durable
intent with no matching receipt is an ambiguous wave and cannot be reissued.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Literal

from pydantic import Field, StrictInt

from arci.paired_change_records import NANO, Attempt, Design, Round
from arci.schema import Model, Sealed, Sha256


class Intent(Sealed):
    schema_version: Literal["arci-paired-intent/2"] = "arci-paired-intent/2"
    previous_sha256: Sha256
    number: StrictInt
    first_task: StrictInt
    pairs: StrictInt
    target_ns: StrictInt
    prepared_ns: StrictInt


class Dispatch(Model):
    attempt: Attempt
    evaluator_ns: StrictInt
    dispatch_ns: StrictInt


class Receipt(Sealed):
    schema_version: Literal["arci-paired-receipt/2"] = "arci-paired-receipt/2"
    intent_sha256: Sha256
    release_ns: StrictInt
    slots: tuple[Dispatch, ...] = Field(min_length=2, max_length=64)


class Abort(Sealed):
    schema_version: Literal["arci-paired-abort/2"] = "arci-paired-abort/2"
    previous_sha256: Sha256
    number: StrictInt
    # Conservative maximum. Even a worker whose status is unknown may have incurred a charge.
    pending_slots: StrictInt
    observed: tuple[Dispatch, ...] = Field(max_length=64)
    status: Literal["aborted"] = "aborted"


def wave_name(number: int, first: int, kind: Literal["intent", "receipt"]) -> str:
    return f"wave-{number:02}-{first:03}-{kind}.json"


def check_wave(
    design: Design,
    intent: Intent,
    receipt: Receipt,
    *,
    number: int,
    first: int,
    previous: str,
    target: int,
    last_end: int,
) -> int:
    """Check the common clock and ordered slot record before the next wave."""
    count = min(design.tasks - first, design.pairs_per_wave)
    if (
        not design.journaled
        or not intent.validate_seal()
        or not receipt.validate_seal()
        or intent.previous_sha256 != previous
        or intent.record_sha256 != receipt.intent_sha256
        or (intent.number, intent.first_task, intent.pairs, intent.target_ns)
        != (number, first, count, target)
        or not last_end <= intent.prepared_ns < target
        or not target <= receipt.release_ns <= target + design.max_skew_ms * NANO
        or len(receipt.slots) != 2 * count
    ):
        raise ValueError("invalid paired wave chain or timing")
    for worker, entry in enumerate(receipt.slots):
        slot = entry.attempt
        if (
            (slot.task, slot.slot, slot.worker) != (first + worker // 2, worker % 2, worker)
            or not receipt.release_ns
            <= slot.started_ns
            <= entry.evaluator_ns
            <= entry.dispatch_ns
            <= slot.ended_ns
            < target + design.window_ms * NANO
            or entry.dispatch_ns > target + design.max_skew_ms * NANO
            or (slot.ended_ns >= target + (design.max_skew_ms + design.timeout_ms) * NANO)
            != (slot.status == "timeout")
        ):
            raise ValueError("invalid evaluator or dispatch timestamps")
    return max(s.attempt.ended_ns for s in receipt.slots)


class Journal:
    """One coordinator-owned journal per round. Never resume after an abort."""

    def __init__(
        self,
        design: Design,
        number: int,
        previous: str,
        last_end: int,
        publish: Callable[[str, Sealed], None],
    ) -> None:
        self.design = design
        self.number = number
        self.previous = previous
        self.last_end = last_end
        self.publish = publish
        self.pending: Intent | None = None
        self.observed: list[Dispatch] = []
        self.first = 0

    def begin(self, first: int, target: int) -> None:
        if self.pending is not None or first != self.first or not 0 <= first < self.design.tasks:
            raise ValueError("unexpected or duplicate wave")
        prepared = time.monotonic_ns()
        if not self.last_end <= prepared < target:
            raise ValueError("expired wave preparation window")
        self.pending = Intent.create(
            previous_sha256=self.previous,
            number=self.number,
            first_task=first,
            pairs=min(self.design.pairs_per_wave, self.design.tasks - first),
            target_ns=target,
            prepared_ns=prepared,
        )
        self.publish(wave_name(self.number, first, "intent"), self.pending)

    def complete(self, release_ns: int) -> None:
        intent = self.pending
        if intent is None:
            raise ValueError("missing wave intent")
        receipt = Receipt.create(
            intent_sha256=intent.record_sha256, release_ns=release_ns, slots=tuple(self.observed)
        )
        self.last_end = check_wave(
            self.design,
            intent,
            receipt,
            number=self.number,
            first=self.first,
            previous=self.previous,
            target=intent.target_ns,
            last_end=self.last_end,
        )
        self.publish(wave_name(self.number, self.first, "receipt"), receipt)
        self.first += intent.pairs
        self.previous = receipt.record_sha256
        self.pending = None
        self.observed.clear()

    def abort(self) -> None:
        self.publish(
            "abort.json",
            Abort.create(
                previous_sha256=self.pending.record_sha256 if self.pending else self.previous,
                number=self.number,
                pending_slots=2 * self.pending.pairs if self.pending else 0,
                observed=tuple(self.observed),
            ),
        )


def replay(
    design: Design,
    record: Round,
    previous: str,
    last_end: int,
    read_intent: Callable[[str], Intent],
    read_receipt: Callable[[str], Receipt],
) -> tuple[str, int]:
    for first in range(0, design.tasks, design.pairs_per_wave):
        intent = read_intent(wave_name(record.number, first, "intent"))
        receipt = read_receipt(wave_name(record.number, first, "receipt"))
        last_end = check_wave(
            design,
            intent,
            receipt,
            number=record.number,
            first=first,
            previous=previous,
            target=design.target(record.first_target_ns, first),
            last_end=last_end,
        )
        if (
            tuple(s.attempt for s in receipt.slots)
            != record.attempts[first * 2 : (first + intent.pairs) * 2]
        ):
            raise ValueError("wave receipts differ from complete round")
        previous = receipt.record_sha256
    return previous, last_end
