"""Offline checks of v2 broker receipts against local request-clock evidence.

This module never accepts credentials, generates live tickets, or sends requests.
A passing fixture exercises the protocol. It cannot authenticate an external trace.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from hashlib import sha256
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from bench import paired_reservations as book
from bench.paired_pilot import MAXIMUM, Hex, schedule_digest

NS = 1_000_000


class Clock(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)
    washout_ms: int = Field(gt=0)
    max_skew_ms: int = Field(gt=0)
    timeout_ms: int = Field(gt=0)


class Stamp(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)
    call_id: Hex
    request_sha256: Hex
    attempts: int
    evaluator_ns: int
    dispatch_ns: int
    completed_ns: int
    cost_microusd: int | None
    complete: bool


class Wave(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)
    index: int
    reserved_ns: int
    target_ns: int
    released_ns: int
    stamps: tuple[Stamp, ...]


class Audit:
    """One uninterrupted study, one local monotonic clock, no resumed dispatch."""

    def __init__(self, db: sqlite3.Connection, clock: Clock, *, digest: str) -> None:
        state = book.status(db)
        if (
            db.execute("PRAGMA user_version").fetchone()[0] != 2
            or state["state"] != "READY"
            or state["next_wave"] != 0
            or state["schedule_sha256"] != digest
        ):
            raise ValueError("expected a fresh v2 ledger matching the registered schedule")
        self.db = db
        self.clock = clock
        self.seen: set[str] = set()
        self.index = 0
        self.ended_ns = 0
        self.peak_skew_ns = 0
        self.held: tuple[book.Ticket, ...] = ()

    def reserve(self) -> tuple[book.Ticket, ...]:
        self.held = book.reserve(self.db, self.index)
        return self.held

    def _check(self, wave: Wave) -> list[book.Receipt]:
        latest = wave.target_ns + self.clock.max_skew_ms * NS
        deadline = latest + self.clock.timeout_ms * NS
        if (
            not self.held
            or wave.index != self.index
            or len(wave.stamps) != len(self.held)
            or not self.ended_ns <= wave.reserved_ns < wave.target_ns <= wave.released_ns <= latest
            or (self.index and wave.target_ns < self.ended_ns + self.clock.washout_ms * NS)
        ):
            raise ValueError("invalid reservation, washout or wave barrier")
        receipts: list[book.Receipt] = []
        for ticket, stamp in zip(self.held, wave.stamps, strict=True):
            if (
                stamp.call_id != ticket.call_id
                or stamp.request_sha256 in self.seen
                or stamp.request_sha256 == "0" * 64
                or stamp.attempts != 1
                or not wave.released_ns <= stamp.evaluator_ns <= stamp.dispatch_ns <= latest
                or not stamp.dispatch_ns <= stamp.completed_ns < deadline
            ):
                raise ValueError("invalid broker mapping, timing or attempt count")
            self.seen.add(stamp.request_sha256)
            receipts.append(book.Receipt(stamp.call_id, stamp.cost_microusd, stamp.complete))
        return receipts

    def settle(self, wave: Wave) -> None:
        try:
            receipts = self._check(wave)
        except ValueError as err:
            # Ambiguous or duplicated dispatches close the ledger permanently.
            # Keep all reservations, including slots missing timing evidence.
            try:
                book.settle(self.db, [])
            except ValueError:
                raise err from None
            raise
        book.settle(self.db, receipts)
        self.peak_skew_ns = max(
            self.peak_skew_ns, max(s.dispatch_ns for s in wave.stamps) - wave.target_ns
        )
        self.ended_ns = max(s.completed_ns for s in wave.stamps)
        self.index += 1
        self.held = ()


def dry_wave(audit: Audit) -> Wave:
    """Public synthetic timings only. Claim one full ceiling per request."""
    tickets = audit.reserve()
    target = audit.ended_ns + audit.clock.washout_ms * NS
    return Wave(
        index=audit.index,
        reserved_ns=target - 1,
        target_ns=target,
        released_ns=target,
        stamps=tuple(
            Stamp(
                call_id=t.call_id,
                request_sha256=sha256(f"fixture/{audit.index}/{lane}".encode("ascii")).hexdigest(),
                attempts=1,
                evaluator_ns=target + lane,
                dispatch_ns=target + lane + 1,
                completed_ns=target + NS,
                cost_microusd=t.request.ceiling_microusd,
                complete=True,
            )
            for lane, t in enumerate(tickets)
        ),
    )


def run(path: Path) -> dict[str, object]:
    clock = Clock(washout_ms=1000, max_skew_ms=100, timeout_ms=2000)
    book.initialize(path, balanced=True)
    with book.ledger(path) as db:
        audit = Audit(db, clock, digest=schedule_digest(MAXIMUM["connect"], MAXIMUM["aa"], True))
        for _ in range(4104):
            audit.settle(dry_wave(audit))
        report = book.status(db)
        if report["state"] != "COMPLETE" or len(audit.seen) != report["reserved_calls"]:
            raise ValueError("incomplete clock or ledger rehearsal")
        return {
            **report,
            "scope": "Synthetic reservations, request IDs and clocks only. No provider calls.",
            "fixture_clock": clock.model_dump(),
            "unique_request_ids": len(audit.seen),
            "synthetic_max_dispatch_offset_ns": audit.peak_skew_ns,
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.ledger), sort_keys=True, indent=2))
    except (ValueError, OSError, sqlite3.Error):
        parser.exit(3, "Offline clock audit failed. Preserve the rehearsal ledger.\n")
