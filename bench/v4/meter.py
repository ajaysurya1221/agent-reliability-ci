"""Offline rehearsal of atomic trial debits. No credentials, dispatch or refund path.

Use one private, never-restored SQLite database on a trusted local filesystem.
Keep the returned checkpoint separately. Losing an acknowledgement consumes a
reservation and stops the rehearsal until the operator reconciles the archive.
See QUALIFICATION.md for the separate provider and launch audits.
"""

from __future__ import annotations

import os
import secrets
import sqlite3
import stat
from collections import Counter
from collections.abc import Generator
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Literal, cast

from pydantic import Field

from arci.hashing import hash_record
from arci.schema import Model, Sha256
from bench.v4 import budget


class Request(Model, strict=True):
    """One billable task execution. No attempt number or retry changes its key."""

    stage: Literal["preflight", "generated", "natural_arci", "natural_k10", "natural_reference"]
    ordinal: int = Field(ge=1)
    key_sha256: Sha256
    input_tokens: int = Field(gt=0)
    max_output: int = Field(gt=0)


class Checkpoint(Model, strict=True):
    sequence: int = Field(ge=0)
    reserved: int = Field(ge=0)
    sha256: Sha256
    dispatch_authorized: Literal[False] = False


class Journal:
    """Bind a verified offline quote before creating or reopening the journal."""

    def __init__(self, path: Path, config: budget.Config, expected_sha256: str):
        self._path = path.absolute()
        self._config = budget.Config.model_validate(config.model_dump(), strict=True)
        q = budget.quote(self._config)
        if not q["passed"] or q["sha256"] != expected_sha256:
            raise ValueError("unfunded or changed quote")
        self._digest = expected_sha256
        self._limits = cast(dict[str, int], q["requests"])
        self._overhead = config.fixed_fees + cast(int, q["tax"])
        self._ceiling = cast(int, q["reserved"])

    @contextmanager
    def _db(self, *, write: bool) -> Generator[sqlite3.Connection, None, None]:
        try:
            info = self._path.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError("untrusted journal path")
            uri = self._path.as_uri() + ("?mode=rw" if write else "?mode=ro")
            with closing(sqlite3.connect(uri, uri=True, isolation_level=None)) as db, db:
                db.execute("PRAGMA trusted_schema=OFF")
                db.execute("PRAGMA synchronous=EXTRA")
                if db.execute("PRAGMA synchronous").fetchone() != (3,) or db.execute(
                    "PRAGMA journal_mode"
                ).fetchone() != ("delete",):
                    raise ValueError("expected durable rollback journal")
                db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                yield db
        except (OSError, sqlite3.Error) as exc:
            raise ValueError("journal inaccessible, duplicate or unresolved debit") from exc

    def _opening(self, db: sqlite3.Connection) -> Checkpoint:
        rows = db.execute("SELECT quote, stream FROM contract LIMIT 2").fetchall()
        if len(rows) != 1 or rows[0][0] != self._digest:
            raise ValueError("journal belongs to a different quote")
        return Checkpoint(
            sequence=0,
            reserved=self._overhead,
            sha256=hash_record(
                dict(protocol="arci-v4-meter/1", quote=self._digest, stream=rows[0][1])
            ),
        )

    def initialize(self) -> Checkpoint:
        """Initialize once and reserve all fixed fees and the full tax allowance."""
        suffixes = ("-journal", "-wal", "-shm")
        if self._path.name.casefold().endswith(suffixes) or any(
            os.path.lexists(str(self._path) + suffix) for suffix in suffixes
        ):
            raise ValueError("reserved SQLite sidecar")
        try:
            os.close(os.open(self._path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
        except OSError as exc:
            raise ValueError("cannot create a new private journal") from exc
        with self._db(write=True) as db:
            db.execute("CREATE TABLE contract(quote TEXT, stream TEXT)")
            db.execute("INSERT INTO contract VALUES (?, ?)", (self._digest, secrets.token_hex(32)))
            db.execute("""CREATE TABLE debits(
                sequence INTEGER PRIMARY KEY, stage TEXT NOT NULL, ordinal INTEGER NOT NULL,
                task_key TEXT UNIQUE NOT NULL, inputs INTEGER NOT NULL, outputs INTEGER NOT NULL,
                reserved INTEGER NOT NULL, digest TEXT NOT NULL, UNIQUE(stage, ordinal)
            )""")
            return self._opening(db)

    def _advance(self, previous: Checkpoint, request: Request, ordinal: int) -> Checkpoint:
        if request.ordinal != ordinal or ordinal > self._limits[request.stage]:
            raise ValueError("out-of-order or exhausted stage")
        generated, natural = budget.CAPS[self._config.profile]
        caps = generated if request.stage == "generated" else natural
        if request.input_tokens > caps[0] or request.max_output > caps[1]:
            raise ValueError("request exceeds the quoted token caps")
        total = previous.reserved + self._config.price(caps)
        if total > self._ceiling or total + self._config.prior_spend > budget.LIMIT:
            raise ValueError("trial ceiling exceeded")
        return Checkpoint(
            sequence=previous.sequence + 1,
            reserved=total,
            sha256=hash_record(
                dict(previous=previous.sha256, request=request.model_dump(), reserved=total)
            ),
        )

    def debit(self, previous: Checkpoint, request: Request) -> Checkpoint:
        """Commit a full-price reservation even for a short or interrupted request."""
        request = Request.model_validate(request.model_dump(), strict=True)
        with self._db(write=True) as db:
            genesis = self._opening(db)
            row = db.execute(
                "SELECT sequence,reserved,digest FROM debits ORDER BY sequence DESC LIMIT 1"
            ).fetchone()
            current = (
                Checkpoint(sequence=row[0], reserved=row[1], sha256=row[2]) if row else genesis
            )
            if current != previous:
                raise ValueError("stale or unacknowledged journal head")
            last = db.execute(
                "SELECT MAX(ordinal) FROM debits WHERE stage=?", (request.stage,)
            ).fetchone()[0]
            new = self._advance(current, request, (last or 0) + 1)
            db.execute(
                "INSERT INTO debits VALUES (?,?,?,?,?,?,?,?)",
                (
                    new.sequence,
                    request.stage,
                    request.ordinal,
                    request.key_sha256,
                    request.input_tokens,
                    request.max_output,
                    new.reserved,
                    new.sha256,
                ),
            )
            return new

    def audit(self, expected: Checkpoint) -> dict[str, int]:
        """Recompute every debit and reconcile with the independently archived checkpoint."""
        counts: Counter[str] = Counter()
        seen: set[str] = set()
        with self._db(write=False) as db:
            current = self._opening(db)
            for row in db.execute("SELECT * FROM debits ORDER BY sequence"):
                index, stage, ordinal, key, inputs, outputs, total, digest = row
                request = Request(
                    stage=stage,
                    ordinal=ordinal,
                    key_sha256=key,
                    input_tokens=inputs,
                    max_output=outputs,
                )
                counts[stage] += 1
                current = self._advance(current, request, counts[stage])
                if (
                    key in seen
                    or index != current.sequence
                    or total != current.reserved
                    or digest != current.sha256
                ):
                    raise ValueError("invalid debit chain")
                seen.add(key)
        if current != expected:
            raise ValueError("journal differs from archived checkpoint")
        return dict(counts)
