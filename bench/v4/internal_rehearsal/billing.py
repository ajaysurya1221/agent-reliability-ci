"""Synthetic adaptive billing. This module has no network, credentials or live mode.

Each predebit covers all task positions of one known launch. Its ordered
vector commits to every request before the fixture runs. A reader reconstructs
the complete archive in order, including the invoice and the last chain digest.
All monetary values below are hypothetical integer microdollars.
"""

from __future__ import annotations

import os
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from arci.hashing import canonical_json, hash_bytes, hash_record
from bench.v4 import budget

DOMAIN = "arci-internal-fixture-billing/1"
Stage = Literal["natural_arci", "natural_k10", "natural_reference"]
Arm = Literal["baseline", "candidate"]
LIMITS = {"natural_arci": 41, "natural_k10": 20, "natural_reference": 40}
TERMS = budget.Config(
    profile="compact",
    openai_available=50_000_000,  # illustrative arithmetic only
    prior_spend=0,
    input_per_million=125_000,
    output_per_million=500_000,
    per_request_fee=0,
    fixed_fees=200,
    tax_bps=250,
    evidence_sha256=hash_record({"domain": DOMAIN}),
)
INPUT, OUTPUT = budget.CAPS["compact"][1]
PRICE = TERMS.price((INPUT, OUTPUT))


@dataclass(frozen=True)
class Launch:
    stage: Stage
    campaign: str
    number: int
    arm: Arm

    def check(self) -> None:
        # Baseline discovery precedes the adaptive pairs. Fixed rosters omit it.
        discovery = int(self.stage == "natural_arci")
        if (
            self.stage not in LIMITS
            or type(self.number) is not int
            or not 1 <= self.number <= LIMITS[self.stage]
            or self.arm
            != (
                "baseline"
                if self.number == discovery or (self.number - discovery) % 2
                else "candidate"
            )
        ):
            raise ValueError("invalid launch")


@dataclass(frozen=True)
class Item:
    task: str
    payload: bytes  # actual synthetic request including fixture overhead


@dataclass(frozen=True)
class Grade:
    answer: str
    snapshot: str
    passed: bool


@dataclass(frozen=True)
class Reservation:
    launch: Launch
    items: tuple[Item, ...]
    digest: str


@dataclass(frozen=True)
class Invoice:
    reserved: int
    gross: int
    discount: int
    fees: int
    tax: int
    net: int


def invoice(reserved: int, gross: int, discount: int) -> Invoice:
    """Apply a synthetic discount once, then tax the aggregate without freeing credit."""
    if (
        any(type(n) is not int for n in (reserved, gross, discount))
        or not 0 <= discount <= gross <= reserved
    ):
        raise ValueError("inconsistent provider invoice")
    taxable = gross - discount + TERMS.fixed_fees
    tax = (taxable * TERMS.tax_bps + 9_999) // 10_000
    return Invoice(reserved, gross, discount, TERMS.fixed_fees, tax, taxable + tax)


class Book:
    """Single-use writer or deterministic read-only reconciliation of a fixture book."""

    def __init__(self, path: Path, roster: str, *, replay: bool = False):
        if not replay:
            path.mkdir()
        if not path.is_dir() or path.is_symlink():
            raise ValueError("invalid rehearsal directory")
        self.path = path
        self.replay = replay
        quote = budget.quote(TERMS)
        if not quote["passed"]:
            raise ValueError("unfunded synthetic quote")
        self.anchor = hash_record(dict(domain=DOMAIN, roster=roster, quote=quote["sha256"]))
        self.sequence = self.reserved = self.gross = self.discount = 0
        self.counts: Counter[Stage] = Counter()
        self.last: Counter[tuple[Stage, str]] = Counter()
        self.pending: Reservation | None = None
        self.closed = False

    def _record(self, name: str, value: object) -> str:
        data = canonical_json(dict(previous=self.anchor, name=name, value=value)) + b"\n"
        target = self.path / f"{self.sequence:05d}-{name}.json"
        if not self.replay:
            with target.open("xb") as file:
                file.write(data)
                file.flush()
                os.fsync(file.fileno())
        if target.is_symlink() or not target.is_file() or target.read_bytes() != data:
            raise ValueError("missing or changed reservation, grade or bill")
        self.anchor = hash_bytes(data)
        return self.anchor

    def reserve(self, key: Launch, items: tuple[Item, ...]) -> Reservation:
        """Freeze this arm's full cost before computing any synthetic answers."""
        key.check()
        identity = key.stage, key.campaign
        if self.closed or self.pending is not None or key.number != self.last[identity] + 1:
            raise ValueError("duplicate or unacknowledged launch")
        if len(items) not in (100, 200) or len({i.task for i in items}) != len(items):
            raise ValueError("incomplete or duplicate task roster")
        if any(not 0 < len(i.payload) <= INPUT for i in items):
            raise ValueError("synthetic token cap exceeded")
        # A byte is one unit of the fixture tokenizer. The fixed revision and
        # the upper bound including reasoning enter the predebit.
        stage_limit = LIMITS[key.stage] * sum(n for _, n, _ in budget.CELLS)
        count = self.counts[key.stage] + len(items)
        if count > stage_limit:
            raise ValueError("exhausted stage")
        payment = len(items) * PRICE
        self.closed = True  # Any uncertain write poisons this book. Never retry.
        self.last[identity] = key.number
        self.sequence += 1
        digest = self._record(
            "debit",
            dict(
                launch=vars(key),
                model="synthetic-byte/1",
                tasks=[(i.task, hash_bytes(i.payload), len(i.payload), OUTPUT) for i in items],
                last_ordinal=count,
                cumulative_reserved=self.reserved + payment,
            ),
        )
        self.counts[key.stage] = count
        self.reserved += payment
        self.pending = Reservation(key, items, digest)
        self.closed = False
        return self.pending

    def settle(self, entry: Reservation, grades: tuple[Grade, ...]) -> None:
        if self.closed:
            raise ValueError("closed billing book")
        self.closed = True
        if self.pending != entry or self.anchor != entry.digest:
            raise ValueError("unknown admission or stale acknowledgement")
        if len(grades) != len(entry.items):
            raise ValueError("missing synthetic reply")
        rows: list[tuple[object, ...]] = []
        gross = discount = 0
        for seq, (item, grade) in enumerate(zip(entry.items, grades, strict=True)):
            # Include a fixed synthetic reasoning allowance in *actual* usage.
            outputs = len(grade.answer.encode()) + 4
            if outputs > OUTPUT or type(grade.passed) is not bool:
                raise ValueError("invalid billed output or grade")
            cost = TERMS.price((len(item.payload), outputs))
            rebate = cost // 4 if seq % 4 == 0 else 0
            gross += cost
            discount += rebate
            # Sequential fixture timestamps, one pair per synthetic request ID.
            start = 2 * (200 * self.sequence + seq)
            rows.append(
                (
                    entry.digest,
                    seq,
                    item.task,
                    start,
                    start + 1,
                    outputs,
                    hash_bytes(grade.answer.encode()),
                    grade.snapshot,
                    grade.passed,
                    cost,
                    rebate,
                )
            )
        if gross > PRICE * len(rows):
            raise ValueError("request exceeded reservation")
        self._record("provider", rows)
        self.gross += gross
        self.discount += discount
        self.pending = None
        self.closed = False

    def close(self) -> Invoice:
        if self.pending is not None or self.closed or not self.sequence:
            raise ValueError("incomplete or already closed journal")
        self.closed = True
        result = invoice(self.reserved, self.gross, self.discount)
        if result.net > invoice(self.reserved, self.reserved, 0).net:
            raise ValueError("invoice exceeds conservative reserve")
        self._record("invoice", vars(result))
        if sum(1 for _ in self.path.iterdir()) != 2 * self.sequence + 1:
            raise ValueError("extra journal artifacts")
        return result
