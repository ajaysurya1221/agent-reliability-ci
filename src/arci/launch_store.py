"""Durable, serial launch accounting on one trusted local filesystem.

The small .owner database holds a stream identity and a writer mutex. Its
transaction never changes data after initialization. SQLite releases the mutex
on process death. The separate ledger makes short durable commits before
discovery, before *each* dispatch and at settlement, even with the mutex held.

Only the final PENDING entry may change. An abandoned entry blocks all admissions
until explicit recovery forfeits the reservation. Do not clone, restore or reset
the files. Local hashes detect corruption, not rollback of the whole stream.
"""

from __future__ import annotations

import os
import re
import secrets
import sqlite3
import stat
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Literal, NamedTuple

from arci.hashing import hash_record
from arci.launch_ledger import POLICY, advance, check_windows, limit

_COMPLETE = ("PASS", "BLOCK", "INCONCLUSIVE")
_FAILURE = ("ERROR", "CANCELLED")
_RESERVED = ("PENDING", "FORFEITED", "RECOVERED")
_SIDECARS = ("-journal", "-wal", "-shm")


def _id(campaign_id: str) -> str:
    if type(campaign_id) is not str or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", campaign_id
    ):
        raise ValueError("invalid ledger campaign ID")
    return hash_record({"campaign_id": campaign_id})


def _digest(value: str) -> str:
    if type(value) is not str or not re.fullmatch(r"[a-f0-9]{64}", value):
        raise ValueError("invalid ledger digest")
    return value


def _owner(path: Path) -> Path:
    return path.with_name(path.name + ".owner")


def _ledger_path(path: Path) -> Path:
    path = path.absolute()
    # A ledger must never double as another database's transient journal or mutex.
    # Windows also aliases trailing spaces and dots and accepts alternate streams.
    name = path.name.rstrip(" .")
    if name.casefold().endswith((".owner", *_SIDECARS)) or (
        os.name == "nt" and (":" in name or name != path.name)
    ):
        raise ValueError("reserved ledger filename")
    return path


def storage_paths(path: Path) -> tuple[Path, ...]:
    """Return both database names and all the sidecar names reserved by SQLite."""
    ledger = _ledger_path(path)
    databases = (ledger, _owner(ledger))
    return databases + tuple(
        db.with_name(db.name + suffix) for db in databases for suffix in _SIDECARS
    )


def _file(path: Path) -> os.stat_result:
    try:
        s = path.lstat()
    except OSError as exc:
        raise ValueError("ledger file missing or inaccessible") from exc
    if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1:
        raise ValueError("ledger requires regular files without symlinks or hard links")
    return s


@contextmanager
def _open(
    path: Path, *, create: bool = False, readonly: bool = False, timeout: float = 0
) -> Generator[sqlite3.Connection, None, None]:
    if create:
        try:
            os.close(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
        except FileExistsError as exc:
            raise ValueError("ledger or owner already exists") from exc
        except OSError as exc:
            raise ValueError("cannot create ledger file") from exc
    info = _file(path)
    try:
        uri = path.as_uri() + ("?mode=ro" if readonly else "?mode=rw")
        db = sqlite3.connect(uri, uri=True, isolation_level=None, timeout=timeout)
        try:
            if not os.path.samestat(info, _file(path)):
                raise ValueError("ledger replaced while opening")
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA synchronous=EXTRA")
            if db.execute("PRAGMA synchronous").fetchone() != (3,) or db.execute(
                "PRAGMA journal_mode"
            ).fetchone() != ("delete",):
                raise ValueError("ledger requires durable rollback journal")
            yield db
        finally:
            db.close()
    except sqlite3.Error as exc:
        raise ValueError("ledger unavailable, busy or corrupt") from exc


def _only(db: sqlite3.Connection, table: str) -> tuple[object, ...]:
    rows = db.execute(f"SELECT * FROM {table} LIMIT 2").fetchall()
    if len(rows) != 1:
        raise ValueError("invalid ledger metadata")
    return rows[0]


class _Store(NamedTuple):
    db: sqlite3.Connection
    stream: str
    files: tuple[tuple[Path, os.stat_result], ...]

    def check(self) -> None:
        if any(not os.path.samestat(info, _file(p)) for p, info in self.files):
            raise ValueError("ledger files changed during campaign")


@contextmanager
def _owned(
    path: Path, mode: Literal["write", "status", "receipt"]
) -> Generator[_Store, None, None]:
    # A reader can inspect a pending reservation. No second writer can acquire
    # ownership, even a recovery process willing to forfeit the entire budget.
    path = _ledger_path(path)
    owner = _owner(path)
    files = tuple((p, _file(p)) for p in (owner, path))
    # Keep ownership nonblocking. Give external readers bounded time to drain.
    # Status allows SQLite hot journal recovery. Receipt lookup is strictly read-only.
    readonly = mode == "receipt"
    with _open(owner, readonly=readonly) as mutex, _open(path, readonly=readonly, timeout=30) as db:
        if mode == "write":
            try:
                mutex.execute("BEGIN IMMEDIATE")
            except sqlite3.OperationalError as exc:
                raise ValueError("ledger ownership unavailable or campaign active") from exc
        row = _only(mutex, "owner")
        if len(row) != 1 or not isinstance(row[0], str):
            raise ValueError("invalid ledger owner")
        store = _Store(db, _digest(row[0]), files)
        store.check()
        yield store


def _genesis(stream: str) -> str:
    return hash_record({"stream": stream, "policy": POLICY})


def init(path: Path) -> dict[str, object]:
    """Initialize once. Never overwrite an existing stream or orphaned owner."""
    path = _ledger_path(path)
    if os.path.lexists(path):
        raise ValueError("ledger already exists")
    # SQLite can consume or remove an existing sidecar merely by opening a DB.
    # Check both namespaces before creating either file. Only init does this:
    # opening a known ledger must allow SQLite to recover a hot rollback journal.
    for sidecar in storage_paths(path)[2:]:
        try:
            sidecar.lstat()
        except FileNotFoundError:
            continue
        except OSError as exc:
            raise ValueError("cannot check ledger sidecars") from exc
        raise ValueError("ledger sidecar already exists")
    stream = secrets.token_hex(32)
    with _open(_owner(path), create=True) as mutex, _open(path, create=True) as db:
        with mutex:
            mutex.execute("BEGIN IMMEDIATE")
            mutex.execute("CREATE TABLE owner(stream TEXT NOT NULL)")
            mutex.execute("INSERT INTO owner VALUES (?)", (stream,))
        with db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE state(stream TEXT, policy TEXT, count INTEGER, head TEXT)")
            db.execute("INSERT INTO state VALUES (?,?,0,?)", (stream, POLICY, _genesis(stream)))
            db.execute("""CREATE TABLE receipts(
                sequence INTEGER PRIMARY KEY, campaign_sha256 TEXT UNIQUE NOT NULL,
                opening INTEGER NOT NULL, ceiling INTEGER NOT NULL, attempts INTEGER NOT NULL,
                verdict TEXT NOT NULL, manifest_sha256 TEXT, charged INTEGER NOT NULL,
                balance INTEGER NOT NULL, previous_sha256 TEXT NOT NULL, sha256 TEXT NOT NULL
            )""")
    return status(path)


class _Receipt(NamedTuple):
    sequence: int
    campaign_sha256: str
    opening: int
    limit: int
    attempts: int
    verdict: str
    manifest_sha256: str | None
    charged: int
    balance: int
    previous_sha256: str

    def digest(self, stream: str) -> str:
        return hash_record(dict(stream=stream, policy=POLICY, **self._asdict()))

    def export(self, stream: str) -> dict[str, object]:
        return dict(stream=stream, policy=POLICY, **self._asdict(), sha256=self.digest(stream))

    def finish(self, verdict: str, manifest: str | None, attempts: int) -> _Receipt:
        if type(attempts) is not int or not 0 <= attempts <= self.limit:
            raise ValueError("launch reservation exceeded")
        if type(verdict) is not str or verdict not in _COMPLETE + _FAILURE + _RESERVED:
            raise ValueError("invalid ledger verdict")
        if manifest is not None:
            _digest(manifest)
        if verdict in _COMPLETE and (
            manifest is None or attempts % 2 == 0 or (attempts == 1 and verdict != "INCONCLUSIVE")
        ):
            raise ValueError("invalid completed launch count or missing manifest")
        if verdict in _RESERVED and manifest is not None:
            raise ValueError("unverified reservation with manifest")
        earn = verdict in _COMPLETE and attempts >= 3
        charged = self.limit if verdict in _RESERVED else attempts
        return self._replace(
            verdict=verdict,
            manifest_sha256=manifest,
            attempts=attempts,
            charged=charged,
            balance=advance(self.opening, charged, earn=earn),
        )


class _History(NamedTuple):
    balance: int
    length: int
    head: str
    pending: _Receipt | None
    max_excess: int
    found: _Receipt | None


def _audit(store: _Store, *, snapshot: bool = False, lookup: str | None = None) -> _History:
    """Recompute the chain, all admissions, settlements and the window certificate."""
    store.check()
    db, stream, _ = store
    query = "SELECT * FROM receipts ORDER BY sequence"
    if snapshot:
        # Release the shared SQLite lock before the expensive Python replay.
        # Rows and metadata must still come from the very same read transaction.
        with db:
            db.execute("BEGIN")
            rows = db.execute(query).fetchall()
            state = _only(db, "state")
    else:
        # Writer replay stays inside the caller's immediate transaction.
        rows = db.execute(query)
        state = _only(db, "state")
    head = _genesis(stream)
    balance = count = 0
    pending = found = None
    charges: list[int] = []
    seen: set[str] = set()
    for row in rows:
        if len(row) != 11 or pending is not None:
            raise ValueError("unexpected ledger row")
        item = _Receipt(*row[:-1])
        count += 1
        if (
            type(item.sequence) is not int
            or item.sequence != count
            or item.opening != balance
            or item.previous_sha256 != head
            or _digest(item.campaign_sha256) in seen
            or limit(balance, item.limit) != item.limit
            or item.finish(item.verdict, item.manifest_sha256, item.attempts) != item
            or item.digest(stream) != row[-1]
        ):
            raise ValueError("invalid ledger chain or settlement")
        seen.add(item.campaign_sha256)
        charges.append(item.charged)
        balance, head = item.balance, row[-1]
        if item.verdict == "PENDING":
            pending = item
        if item.campaign_sha256 == lookup:
            found = item
    if state != (stream, POLICY, count, head) or type(state[2]) is not int:
        raise ValueError("ledger identity or head mismatch")
    store.check()
    return _History(balance, count, head, pending, check_windows(charges), found)


def status(path: Path) -> dict[str, object]:
    """Available credit after charging any unresolved reservation in full."""
    with _owned(path, "status") as store:
        history = _audit(store, snapshot=True)
        return dict(
            policy=POLICY,
            stream=store.stream,
            count=history.length,
            head_sha256=history.head,
            balance=history.balance,
            pending=history.pending.campaign_sha256 if history.pending else None,
            max_excess=history.max_excess,
        )


def verify(path: Path) -> dict[str, object]:
    """Require complete, consistent history before certifying the stream."""
    result = status(path)
    if result["pending"] is not None:
        raise ValueError("ledger contains a pending campaign")
    return result


def receipt(path: Path, campaign_id: str) -> dict[str, object]:
    """Retrieve a settled debit after replaying a complete read-only snapshot.

    A receipt alone does not verify campaign evidence or authorize publication.
    """
    key = _id(campaign_id)
    with _owned(path, "receipt") as store:
        found = _audit(store, snapshot=True, lookup=key).found
        if found is None:
            raise ValueError("unknown ledger campaign ID")
        if found.verdict == "PENDING":
            raise ValueError("ledger campaign is still pending")
        return found.export(store.stream)


def _persist(store: _Store, old: _Receipt, new: _Receipt) -> dict[str, object]:
    """Advance exactly the reserved row and head in a single immediate transaction."""
    db = store.db
    stream = store.stream
    result = new.export(stream)
    digest = result["sha256"]
    with db:
        db.execute("BEGIN IMMEDIATE")
        store.check()
        current = db.execute("SELECT * FROM receipts WHERE sequence=?", (old.sequence,)).fetchone()
        prior = old.digest(stream)
        if current != (*old, prior) or _only(db, "state") != (stream, POLICY, old.sequence, prior):
            raise ValueError("stale ledger reservation")
        db.execute(
            """UPDATE receipts SET attempts=?,verdict=?,manifest_sha256=?,charged=?,
               balance=?,sha256=? WHERE sequence=?""",
            (
                new.attempts,
                new.verdict,
                new.manifest_sha256,
                new.charged,
                new.balance,
                digest,
                new.sequence,
            ),
        )
        db.execute("UPDATE state SET head=?", (digest,))
        if new.verdict != "PENDING":
            _audit(store)
    return result


class Ticket:
    """Usable by the reserving process only, until settlement or context exit."""

    def __init__(self, store: _Store, pending: _Receipt):
        self._store = store
        self._row = pending
        self._pid = os.getpid()

    @property
    def attempts(self) -> int:
        return self._row.attempts

    @property
    def limit(self) -> int:
        return self._row.limit

    def _post(self, verdict: str, manifest: str | None, attempts: int) -> dict[str, object]:
        if self._row.verdict != "PENDING" or self._pid != os.getpid():
            raise ValueError("inactive launch reservation")
        new = self._row.finish(verdict, manifest, attempts)
        try:
            result = _persist(self._store, self._row, new)
        except sqlite3.Error as exc:
            # An in-context caller sees this error before _open can translate it.
            raise ValueError("ledger unavailable, busy or corrupt") from exc
        self._row = new
        return result

    def attempt(self) -> None:
        """Commit the debit before calling the sole launch primitive."""
        self._post("PENDING", None, self.attempts + 1)

    def settle(self, verdict: str, manifest_sha256: str | None = None) -> dict[str, object]:
        """Complete a verified campaign or charge a known failure with no credit."""
        if verdict not in _COMPLETE + _FAILURE:
            raise ValueError("invalid ledger settlement")
        return self._post(verdict, manifest_sha256, self.attempts)

    def close(self) -> None:
        """Forfeit an outstanding ticket. Never release uncertain savings."""
        if self._row.verdict == "PENDING" and self._pid == os.getpid():
            self._post("FORFEITED", None, self.attempts)


@contextmanager
def reservation(
    path: Path, campaign_id: str, user_limit: int | None = None
) -> Generator[Ticket, None, None]:
    """A unique admitted campaign. Unsettled normal exits forfeit the full limit."""
    key = _id(campaign_id)
    with _owned(path, "write") as store:
        db = store.db
        with db:
            db.execute("BEGIN IMMEDIATE")
            history = _audit(store)
            if history.pending:
                raise ValueError("recover the pending ledger campaign before admission")
            if db.execute("SELECT 1 FROM receipts WHERE campaign_sha256=?", (key,)).fetchone():
                raise ValueError("duplicate ledger campaign ID")
            balance = history.balance
            ceiling = limit(balance, user_limit)
            item = _Receipt(
                history.length + 1,
                key,
                balance,
                ceiling,
                0,
                "PENDING",
                None,
                ceiling,
                advance(balance, ceiling, earn=False),
                history.head,
            )
            digest = item.digest(store.stream)
            db.execute("INSERT INTO receipts VALUES (?,?,?,?,?,?,?,?,?,?,?)", (*item, digest))
            db.execute("UPDATE state SET count=?,head=?", (item.sequence, digest))
        ticket = Ticket(store, item)
        try:
            yield ticket
        finally:
            ticket.close()


def recover(path: Path, campaign_id: str) -> dict[str, object]:
    """After checking orphan cleanup, charge the entire orphaned reservation."""
    key = _id(campaign_id)
    with _owned(path, "write") as store:
        with store.db:
            store.db.execute("BEGIN IMMEDIATE")
            pending = _audit(store).pending
            if pending is None or pending.campaign_sha256 != key:
                raise ValueError("no matching pending ledger campaign")
        return _persist(store, pending, pending.finish("RECOVERED", None, pending.attempts))
