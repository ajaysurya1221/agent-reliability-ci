"""Offline SQLite wave rehearsal. No credentials, live tickets, calls or payments."""

from __future__ import annotations

import argparse
import json
import secrets
import sqlite3
from collections.abc import Generator, Sequence
from contextlib import closing, contextmanager
from functools import lru_cache
from hashlib import sha256
from itertools import groupby
from pathlib import Path
from typing import NamedTuple

from bench.paired_pilot import CALLS, LIMIT, MAXIMUM, Reservation, schedule


class Ticket(NamedTuple):
    call_id: str
    request: Reservation


class Receipt(NamedTuple):
    call_id: str
    cost_microusd: int | None
    complete: bool = True


class Plan(NamedTuple):
    digest: str
    waves: tuple[tuple[Reservation, ...], ...]
    prefix: tuple[tuple[int, int], ...]


def _encode(call: Reservation) -> str:
    return json.dumps(call, separators=(",", ":"))


@lru_cache(maxsize=4, typed=True)
def _plan(connect: int, aa: int, balanced: bool = False, controls: bool = False) -> Plan:
    if type(connect) is not int or type(aa) is not int:
        raise ValueError("expected integer ceilings")
    digest = sha256()
    calls = schedule(connect, aa, balanced=balanced, controls=controls)
    waves: list[tuple[Reservation, ...]] = []
    prefix = [(0, 0)]
    for _, group in groupby(calls, key=lambda c: (c.phase, c.design, c.round, c.wave)):
        wave = tuple(group)
        a, b = prefix[-1]
        for call in wave:
            digest.update((_encode(call) + "\n").encode("ascii"))
            if call.phase == "connect":
                a += call.ceiling_microusd
            else:
                b += call.ceiling_microusd
        prefix.append((a, b))
        waves.append(wave)
    return Plan(digest.hexdigest(), tuple(waves), tuple(prefix))


def _tickets(nonce: str, wave: tuple[Reservation, ...]) -> tuple[Ticket, ...]:
    return tuple(Ticket(sha256((nonce + _encode(c)).encode("ascii")).hexdigest(), c) for c in wave)


@contextmanager
def _transaction(db: sqlite3.Connection) -> Generator[None, None, None]:
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


@contextmanager
def _open(path: Path) -> Generator[sqlite3.Connection, None, None]:
    """Reopen an existing rehearsal without implicitly creating a blank ledger."""
    if path.is_symlink() or not path.is_file():
        raise ValueError("expected a local ledger")
    uri = path.resolve().as_uri() + "?mode=rw"
    with closing(sqlite3.connect(uri, timeout=15, uri=True, isolation_level=None)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA synchronous=FULL")
        db.execute("PRAGMA trusted_schema=OFF")
        yield db


@contextmanager
def ledger(path: Path) -> Generator[sqlite3.Connection, None, None]:
    """Audit the recorded prefix before resuming on a new connection."""
    with _open(path) as db:
        status(db)
        yield db


def initialize(
    path: Path,
    *,
    connect: int = MAXIMUM["connect"],
    aa: int = MAXIMUM["aa"],
    balance: int = sum(LIMIT.values()),
    balanced: bool = False,
    controls: bool = False,
) -> None:
    plan = _plan(connect, aa, balanced, controls)
    required = connect * CALLS["connect"] + aa * CALLS["aa"]
    if type(balance) is not int or not required <= balance <= 2**63 - 1:
        raise ValueError("insufficient simulated balance")
    with path.open("xb"):
        pass
    with _open(path) as db:
        db.execute("PRAGMA journal_mode=WAL")
        with _transaction(db):
            if controls:
                db.execute("PRAGMA user_version=3")
            elif balanced:
                db.execute("PRAGMA user_version=2")
            db.execute("""CREATE TABLE pilot(
                id INTEGER PRIMARY KEY CHECK(id=1), nonce TEXT, schedule_sha256 TEXT,
                connect INTEGER, aa INTEGER, balance INTEGER, next_wave INTEGER DEFAULT 0,
                pending INTEGER DEFAULT 0, stop TEXT DEFAULT '', overage TEXT DEFAULT '0',
                reserved_connect INTEGER DEFAULT 0, reserved_aa INTEGER DEFAULT 0)""")
            db.execute("""CREATE TABLE calls(
                wave INTEGER, pos INTEGER, call_id TEXT UNIQUE, request TEXT,
                ceiling INTEGER, cost INTEGER, PRIMARY KEY(wave,pos))""")
            db.execute(
                """INSERT INTO pilot(id,nonce,schedule_sha256,connect,aa,balance)
                VALUES(1,?,?,?,?,?)""",
                (secrets.token_hex(32), plan.digest, connect, aa, balance),
            )


def _state(db: sqlite3.Connection) -> tuple[sqlite3.Row, Plan]:
    state = db.execute("SELECT * FROM pilot WHERE id=1").fetchone()
    if state is None:
        raise ValueError("missing pilot")
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version not in (0, 2, 3):
        raise ValueError("unsupported pilot ledger version")
    plan = _plan(state["connect"], state["aa"], version == 2, version == 3)
    count = state["next_wave"]
    if (
        state["schedule_sha256"] != plan.digest
        or state["pending"] not in (0, 1)
        or not state["pending"] <= count <= len(plan.waves)
    ):
        raise ValueError("invalid schedule or cursor")
    # Every wave must have been reserved in order at its full ceiling.
    connect, aa = plan.prefix[count]
    if (
        (connect, aa) != (state["reserved_connect"], state["reserved_aa"])
        or connect > LIMIT["connect"]
        or aa > LIMIT["aa"]
        or state["balance"] < CALLS["connect"] * state["connect"] + CALLS["aa"] * state["aa"]
    ):
        raise ValueError("budget or schedule differs from registration")
    return state, plan


def reserve(db: sqlite3.Connection, expected_wave: int) -> tuple[Ticket, ...]:
    """Commit all per-call reservations before returning any offline ticket."""
    with _transaction(db):
        s, plan = _state(db)
        seq = s["next_wave"]
        if (
            type(expected_wave) is not int
            or expected_wave != seq
            or s["pending"]
            or s["stop"]
            or seq == len(plan.waves)
        ):
            raise ValueError("wave is not eligible for reservation")
        tickets = _tickets(s["nonce"], plan.waves[seq])
        cost = sum(t.request.ceiling_microusd for t in tickets)
        connect = s["reserved_connect"]
        aa = s["reserved_aa"]
        if tickets[0].request.phase == "connect":
            connect += cost
        else:
            aa += cost
        if connect > LIMIT["connect"] or aa > LIMIT["aa"] or connect + aa > s["balance"]:
            raise ValueError("insufficient simulated allowance")
        db.executemany(
            "INSERT INTO calls(wave,pos,call_id,request,ceiling) VALUES(?,?,?,?,?)",
            [
                (seq, i, t.call_id, _encode(t.request), t.request.ceiling_microusd)
                for i, t in enumerate(tickets)
            ],
        )
        db.execute(
            """UPDATE pilot SET next_wave=next_wave+1,pending=1,
                   reserved_connect=?,reserved_aa=? WHERE id=1""",
            (connect, aa),
        )
    return tickets


def settle(db: sqlite3.Connection, receipts: Sequence[object]) -> None:
    """Close a complete wave once. All ambiguous waves retain full reservations."""
    reason = ""
    overage = 0
    with _transaction(db):
        s, plan = _state(db)
        seq = s["next_wave"] - 1
        if s["stop"] or (not s["pending"] and seq + 1 == len(plan.waves)):
            raise ValueError("ledger is closed")
        if not s["pending"]:
            reason = "unsolicited receipt"
        else:
            tickets = _tickets(s["nonce"], plan.waves[seq])
            expected = {t.call_id: t.request.ceiling_microusd for t in tickets}
            costs: dict[str, int] = {}
            for r in receipts:
                if (
                    not isinstance(r, Receipt)
                    or type(r.call_id) is not str
                    or r.call_id not in expected
                    or r.call_id in costs
                ):
                    reason = "duplicate or unknown receipt"
                    break
                if (
                    r.complete is not True
                    or type(r.cost_microusd) is not int
                    or not 0 <= r.cost_microusd <= 2**63 - 1
                ):
                    reason = "incomplete or unknown charge"
                    break
                costs[r.call_id] = r.cost_microusd
                if r.cost_microusd > expected[r.call_id]:
                    reason = "excessive charge"
                    overage += r.cost_microusd - expected[r.call_id]
            if not reason and costs.keys() != expected.keys():
                reason = "incomplete wave"
            if not reason:
                changed = db.executemany(
                    """UPDATE calls SET cost=? WHERE call_id=?
                    AND wave=? AND cost IS NULL""",
                    [(v, k, seq) for k, v in costs.items()],
                )
                if changed.rowcount != len(expected):
                    raise ValueError("invalid pending reservation")
                db.execute("UPDATE pilot SET pending=0 WHERE id=1")
        if reason:
            db.execute("UPDATE pilot SET stop=?,overage=? WHERE id=1", (reason, str(overage)))
    if reason:
        # The terminal state must be durable before reporting this failure.
        raise ValueError(reason)


def status(db: sqlite3.Connection) -> dict[str, object]:
    """Check the complete reserved prefix, including every settled charge."""
    with _transaction(db):
        s, plan = _state(db)
        count = s["next_wave"]
        rows = iter(db.execute("SELECT * FROM calls ORDER BY wave,pos"))
        simulated = held = total = 0
        for seq in range(count):
            for i, t in enumerate(_tickets(s["nonce"], plan.waves[seq])):
                row = next(rows, None)
                if row is None or tuple(row)[:5] != (
                    seq,
                    i,
                    t.call_id,
                    _encode(t.request),
                    t.request.ceiling_microusd,
                ):
                    raise ValueError("missing or altered reservation")
                cost = row["cost"]
                if s["pending"] and seq == count - 1 and cost is None:
                    held += row["ceiling"]
                elif (
                    (s["pending"] and seq == count - 1)
                    or type(cost) is not int
                    or not 0 <= cost <= row["ceiling"]
                ):
                    raise ValueError("invalid charge")
                else:
                    simulated += cost
                total += 1
        if next(rows, None) is not None:
            raise ValueError("unexpected calls")
        state = (
            "STOPPED"
            if s["stop"]
            else "PENDING"
            if s["pending"]
            else "COMPLETE"
            if count == len(plan.waves)
            else "READY"
        )
        return {
            "scope": "offline rehearsal only",
            "state": state,
            "reason": s["stop"],
            "schedule_sha256": plan.digest,
            "waves": len(plan.waves),
            "next_wave": count,
            "reserved_calls": total,
            "reserved_connect_microusd": s["reserved_connect"],
            "reserved_aa_microusd": s["reserved_aa"],
            "held_microusd": held,
            "simulated_charges_microusd": simulated,
            "reported_overage_microusd": int(s["overage"]),
            "spent_microusd": 0,
        }


def rehearse(path: Path, *, balanced: bool = False) -> dict[str, object]:
    initialize(path, balanced=balanced)
    with ledger(path) as db:
        for seq in range(len(_plan(MAXIMUM["connect"], MAXIMUM["aa"], balanced).waves)):
            tickets = reserve(db, seq)
            settle(db, [Receipt(t.call_id, t.request.ceiling_microusd) for t in tickets])
        return status(db)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["rehearse", "status"])
    parser.add_argument("ledger", type=Path)
    parser.add_argument("--v2", action="store_true", help="require the balanced pilot schedule")
    args = parser.parse_args(argv)
    try:
        if args.action == "rehearse":
            report = rehearse(args.ledger, balanced=args.v2)
        else:
            with ledger(args.ledger) as db:
                if args.v2 and db.execute("PRAGMA user_version").fetchone()[0] != 2:
                    raise ValueError("expected a v2 ledger")
                report = status(db)
    except (ValueError, OSError, sqlite3.Error):
        print("Offline reservation rehearsal failed. Preserve the ledger for review.")
        return 3
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0 if report["state"] == "COMPLETE" else 2


if __name__ == "__main__":
    raise SystemExit(main())
