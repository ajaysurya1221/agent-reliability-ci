"""Durable shadow enrollment, admission and reconstruction of Bellman routing."""

from __future__ import annotations

import sqlite3
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from arci.hashing import canonical_json, hash_record
from arci.launch_ledger import ALLOWANCE, POLICY, limit

Digest = Annotated[str, Field(pattern="^[a-f0-9]{64}$")]
PREFIX = "arci-low-shadow/1:"


class Enrollment(BaseModel):
    """Private operator pins. Digest agreement cannot authenticate a signature."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    protocol: Literal["arci-low-shadow/1"]
    stream: Digest
    registration_sha256: Digest
    policy_sha256: Digest
    quote_sha256: Digest
    tables_sha256: Digest

    @classmethod
    def decode(cls, raw: bytes) -> Enrollment:
        """Keep private scheduler fields out of validation errors and CLI output."""
        from arci.importers import loads_json

        try:
            return cls.model_validate(loads_json(raw.decode()))
        except (ValueError, RecursionError):
            raise ValueError("invalid shadow registration") from None

    def check(self, stream: str) -> None:
        from arci.low_rule import TABLES_SHA256

        if self.stream != stream or self.tables_sha256 != TABLES_SHA256:
            raise ValueError("wrong shadow stream or policy tables")


class Opening(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    enrollment: Enrollment
    completed: int = Field(ge=0)
    opening_credit: int = Field(ge=0, le=60)
    previous_receipt_sha256: Digest
    campaign_sha256: Digest
    quiet: tuple[bool, ...]
    stable: tuple[bool, ...]

    @property
    def deadline(self) -> int:
        return (limit(self.opening_credit) - 1) // 2

    def plan(self) -> dict[str, object]:
        from arci.low_rule import route

        self.enrollment.check(self.enrollment.stream)
        if (
            len(self.quiet) != min(16, self.completed)
            or len(self.stable) != min(56, self.completed)
            or any(
                s and not q
                for s, q in zip(reversed(self.stable), reversed(self.quiet), strict=False)
            )
        ):
            raise ValueError("invalid history window")
        # A standalone report cannot authenticate earlier receipts. It can still
        # reject an impossible genesis or savings beyond all observed prefixes.
        # Credit needs discovery and a pair. Every quiet vote needs two pairs.
        genesis = hash_record({"stream": self.enrollment.stream, "policy": POLICY})
        savings = (ALLOWANCE - 3) * self.completed - 2 * sum(self.quiet)
        if (self.previous_receipt_sha256 == genesis) != (
            self.completed == 0
        ) or self.opening_credit > savings:
            raise ValueError("impossible shadow opening")
        state = hash_record(
            dict(
                protocol="arci-v4-bellman-5-history/1",
                registration_sha256=self.enrollment.registration_sha256,
                previous_receipt_sha256=self.previous_receipt_sha256,
                completed=self.completed,
                credit=self.opening_credit,
                quiet=self.quiet,
                stable=self.stable,
            )
        )
        return dict(
            admission=self.model_dump(mode="json"),
            opening_state_sha256=state,
            policy_sha256=self.enrollment.policy_sha256,
            quote_sha256=self.enrollment.quote_sha256,
            previous_receipt_sha256=self.previous_receipt_sha256,
            opening_credit=self.opening_credit,
            deadline=self.deadline,
            route=route(self.quiet, self.stable),
        )


def install(db: sqlite3.Connection, pins: Enrollment) -> None:
    raw = canonical_json(pins.model_dump())
    db.execute("CREATE TABLE low_pins(data BLOB NOT NULL)")
    db.execute("INSERT INTO low_pins VALUES (?)", (raw,))
    db.execute("""CREATE TABLE low_log(
        sequence INTEGER PRIMARY KEY, admission TEXT NOT NULL,
        quiet INTEGER, stable INTEGER, digest TEXT
    )""")
    db.execute("UPDATE state SET policy=?", (PREFIX + hash_record(pins.model_dump()),))


def record(db: sqlite3.Connection, opening: Opening) -> None:
    db.execute(
        "INSERT INTO low_log VALUES (?,?,NULL,NULL,NULL)",
        (opening.completed + 1, hash_record(opening.plan())),
    )


def finish(
    db: sqlite3.Connection, sequence: int, receipt: str, vote: tuple[bool, bool] | None
) -> None:
    row = db.execute(
        "SELECT admission FROM low_log WHERE sequence=? AND digest IS NULL", (sequence,)
    ).fetchone()
    if row is None:
        raise ValueError("missing pending admission")
    quiet, stable = vote if vote is not None else (None, None)
    digest = hash_record(dict(admission=row[0], receipt=receipt, quiet=quiet, stable=stable))
    db.execute(
        "UPDATE low_log SET quiet=?,stable=?,digest=? WHERE sequence=?",
        (quiet, stable, digest, sequence),
    )


class Journal:
    def __init__(self, db: sqlite3.Connection, stream: str, policy: object, count: object):
        rows = db.execute("SELECT data FROM low_pins LIMIT 2").fetchall()
        if len(rows) != 1 or type(rows[0][0]) is not bytes:
            raise ValueError("missing shadow registration")
        self.pins = Enrollment.decode(rows[0][0])
        if canonical_json(self.pins.model_dump()) != rows[0][0]:
            raise ValueError("noncanonical shadow registration")
        self.pins.check(stream)
        if policy != PREFIX + hash_record(self.pins.model_dump()):
            raise ValueError("shadow registration changed")
        self.rows = db.execute("SELECT * FROM low_log ORDER BY sequence").fetchall()
        if len(self.rows) != count:
            raise ValueError("incomplete admission log")
        self.quiet: tuple[bool, ...] = ()
        self.stable: tuple[bool, ...] = ()
        self.halted = False

    def opening(self, completed: int, credit: int, previous: str, key: str) -> Opening:
        if self.halted:
            raise ValueError("shadow stream halted after incomplete campaign")
        return Opening(
            enrollment=self.pins,
            completed=completed,
            opening_credit=credit,
            previous_receipt_sha256=previous,
            campaign_sha256=key,
            quiet=self.quiet,
            stable=self.stable,
        )

    def verify(
        self,
        seq: int,
        balance: int,
        head: str,
        key: str,
        ceiling: int,
        verdict: str,
        receipt: str,
        attempts: int,
        manifest: str | None,
    ) -> None:
        if seq > len(self.rows):
            raise ValueError("missing admission")
        number, admission, q, s, digest = self.rows[seq - 1]
        expected = self.opening(seq - 1, balance, head, key)
        if seq != number or ceiling != limit(balance) or admission != hash_record(expected.plan()):
            raise ValueError("admission differs from reconstructed history")
        if verdict == "PENDING":
            if (q, s, digest) != (None, None, None):
                raise ValueError("pending campaign has a vote")
            return
        if q is None and s is None and verdict in ("ERROR", "CANCELLED", "RECOVERED", "FORFEITED"):
            self.halted = True
            quiet = stable = None
        else:
            if (
                manifest is None
                or type(q) is not int
                or type(s) is not int
                or not 0 <= s <= q <= 1
                or attempts < 3
                or attempts % 2 == 0
                or (attempts < 5 and q != 0)
                # Missingness by the second pair rules out a quiet prefix.
                or (verdict == "ERROR" and attempts == 5 and q != 0)
                or verdict in ("CANCELLED", "RECOVERED", "FORFEITED")
            ):
                raise ValueError("invalid history votes")
            quiet, stable = bool(q), bool(s)
            self.quiet = (*self.quiet[-15:], quiet)
            self.stable = (*self.stable[-55:], stable)
        if digest != hash_record(
            dict(admission=admission, receipt=receipt, quiet=quiet, stable=stable)
        ):
            raise ValueError("history vote or receipt changed")
