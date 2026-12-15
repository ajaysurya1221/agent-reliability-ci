"""Offline registration, budget reservations and label exchange for the live study.

This module never sends a request. One SQLite ledger per provider must be shared
by all its collectors. A successful reservation commits the whole round first.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections.abc import Generator, Sequence
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, ValidationError

from arci.importers import loads_json

# All amounts are integer millionths of a dollar. No transfer between providers.
BALANCES = {"openai": 39_640_000, "anthropic": 142_420_000, "typesafe": 95_310_000}
CAPS = {"openai": 32_000_000, "anthropic": 114_000_000, "typesafe": 76_000_000}
GATE_IDS = "d0892397085d06257f090c81a644f0bc8912d7b7500d282af572323d46fd4ab7"
ARMS = ("baseline", "control", "candidate")
SCENARIOS = (
    "control",
    "change",
    "loss-2",
    "loss-3",
    "loss-4",
    "loss-6",
    "incident-old",
    "incident-new",
)
Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Positive = Annotated[StrictInt, Field(gt=0)]
NonNegative = Annotated[StrictInt, Field(ge=0, le=10**12)]


def encode(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def fingerprint(value: object) -> str:
    return sha256(encode(value)).hexdigest()


def instant(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Window(Record):
    start: str
    end: str
    rounds: Positive


class Plan(Record):
    provider: Literal["openai", "anthropic", "typesafe"]
    authorized: StrictBool
    eligible: StrictBool
    pricing_verified: StrictBool
    approval_sha256: Digest
    protocol_sha256: Digest
    available_microusd: Positive
    max_request_microusd: Positive
    max_round_fees_microusd: NonNegative
    requests_per_arm: Positive
    windows: list[Window] = Field(min_length=3)

    @property
    def limit(self) -> int:
        return min(self.available_microusd, CAPS[self.provider])

    def bound(self, tasks: int) -> int:
        requests = tasks * len(ARMS) * self.requests_per_arm
        return self.max_request_microusd * requests + self.max_round_fees_microusd

    def validate_plan(self, now: datetime) -> None:
        if not (self.authorized and self.eligible and self.pricing_verified):
            raise ValueError("authorization, eligibility and pricing must be verified externally")
        if sum(w.rounds for w in self.windows) > 500:
            raise ValueError("more than 100000 pairs per comparison")
        last = now
        for w in self.windows:
            if not last <= instant(w.start) < instant(w.end):
                raise ValueError("windows must be future, ordered and nonoverlapping")
            last = instant(w.end)
        if self.available_microusd > BALANCES[self.provider]:
            raise ValueError("available amount exceeds the stated balance")
        datasets = 2 if self.provider == "typesafe" else 1
        if self.bound(5) * datasets > self.limit // 20:
            raise ValueError("pilot exceeds 5% of provider limit")
        if self.bound(200) > self.limit:
            raise ValueError("one complete evaluation round exceeds provider limit")


class Label(Record):
    task_id: str
    arm: Literal["baseline", "control", "candidate"]
    outcome: Literal["pass", "fail", "error"]
    requests: NonNegative
    cost_microusd: NonNegative | None
    evidence_sha256: Digest


class Receipt(Record):
    reservation: Digest
    complete: StrictBool
    charges_final: StrictBool
    round_fees_microusd: NonNegative | None
    labels: list[Label] = Field(max_length=1_200)


def inventory(plan: Plan, source: Path | None) -> dict[str, list[str]]:
    """The first five ranked IDs are pilot-only. The next 200 form nested panels."""
    if plan.provider == "typesafe":
        if source is not None:
            raise ValueError("TypeSafe uses the intent suites only")
        datasets = {
            name: [f"{name}-test-{i:04d}" for i in range(size)]
            for name, size in (("clinc150", 4500), ("banking77", 3080))
        }
    else:
        if source is None:
            raise ValueError("provide the Gate-2 tool_suite_ids.txt with --ids")
        raw = source.read_bytes().replace(b"\r\n", b"\n")
        if sha256(raw).hexdigest() != GATE_IDS:
            raise ValueError("expected the pinned Gate-2 task list")
        datasets = {"gate2": raw.decode().splitlines()}
    return {
        name: sorted(ids, key=lambda t: fingerprint(["tuned-live/1", t]))[:205]
        for name, ids in datasets.items()
    }


@contextmanager
def ledger(path: Path) -> Generator[sqlite3.Connection, None, None]:
    """Serialize the balance check and the write, even across local processes."""
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=rw", uri=True)) as db:
        db.row_factory = sqlite3.Row
        with db:
            db.execute("BEGIN IMMEDIATE")
            yield db


def initialize(path: Path, plan: Plan, source: Path | None, now: datetime) -> str:
    plan.validate_plan(now)
    manifest = dict(
        version="tuned-live/1",
        plan=plan.model_dump(),
        tasks=inventory(plan, source),
        limit=plan.limit,
        pilot_limit=plan.limit // 20,
        arms=ARMS,
        scenarios=SCENARIOS,
    )
    digest = fingerprint(manifest)
    path.touch(exist_ok=False)
    with ledger(path) as db:
        db.execute("CREATE TABLE registration(body BLOB, digest TEXT)")
        db.execute("INSERT INTO registration VALUES (?, ?)", (encode(manifest), digest))
        db.execute("CREATE TABLE frozen(body BLOB, digest TEXT)")
        db.execute(
            "CREATE TABLE rounds (id TEXT PRIMARY KEY, suite TEXT, number INTEGER, "
            "reserved INTEGER, charged INTEGER, state TEXT, receipt BLOB, "
            "receipt_hash TEXT, reserved_at TEXT, UNIQUE(suite, number))"
        )
    return digest


def verified(db: sqlite3.Connection, *, frozen: bool = False) -> dict[str, Any]:
    sql = "SELECT * FROM frozen" if frozen else "SELECT * FROM registration"
    row = db.execute(sql).fetchone()
    if row is None or sha256(row["body"]).hexdigest() != row["digest"]:
        raise ValueError("missing or changed registration")
    return dict(json.loads(row["body"]))


def status(db: sqlite3.Connection) -> dict[str, Any]:
    registration = verified(db)
    spent, reserved = db.execute(
        "SELECT coalesce(sum(charged),0), coalesce(sum(CASE WHEN state='pending' "
        "THEN reserved ELSE 0 END),0) FROM rounds"
    ).fetchone()
    failed = bool(db.execute("SELECT 1 FROM rounds WHERE state='failed'").fetchone())
    return dict(
        registration=registration,
        charged=spent,
        in_flight=reserved,
        failed=failed,
        pending=[
            dict(row)
            for row in db.execute(
                "SELECT id,suite,number,reserved_at,reserved FROM rounds WHERE state='pending'"
            )
        ],
        available=registration["limit"] - spent - reserved,
        frozen=bool(db.execute("SELECT 1 FROM frozen").fetchone()),
    )


def freeze(db: sqlite3.Connection, digest: str, now: datetime) -> dict[str, Any]:
    """Bind the validator's report and disjoint pilot receipts before evaluation."""
    state = status(db)
    reg = state["registration"]
    if state["frozen"] or state["failed"] or state["in_flight"]:
        raise ValueError("already frozen, failed, or outstanding reservations")
    if now >= instant(reg["plan"]["windows"][0]["start"]):
        raise ValueError("freeze before the first evaluation window")
    if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise ValueError("validation requires a SHA-256 digest")
    pilot = dict(db.execute("SELECT suite,receipt_hash FROM rounds WHERE state='complete'"))
    if set(pilot) != set(reg["tasks"]):
        raise ValueError("each suite needs its disjoint pilot")
    body = dict(registration=reg, pilots=pilot, validation_sha256=digest, frozen=now.isoformat())
    db.execute("INSERT INTO frozen VALUES (?, ?)", (encode(body), fingerprint(body)))
    return body


def window(plan: Plan, number: int) -> Window:
    for w in plan.windows:
        number -= w.rounds
        if number <= 0:
            return w
    raise ValueError("round exceeds the registered cap")


def reserve(db: sqlite3.Connection, suite: str, number: int, now: datetime) -> dict[str, Any]:
    state = status(db)
    reg = state["registration"]
    plan = Plan.model_validate(reg["plan"])
    if suite not in reg["tasks"] or number < 0:
        raise ValueError("unregistered suite or negative round")
    if state["failed"]:
        raise ValueError("failed round retained, study stopped")
    if number:
        frozen = verified(db, frozen=True)
        if reg != frozen["registration"]:
            raise ValueError("registration differs from frozen manifest")
        w = window(plan, number)
        if not instant(w.start) <= now < instant(w.end):
            raise ValueError("outside the registered time window")
        prior = db.execute(
            "SELECT count(*) FROM rounds WHERE suite=? AND state='complete'", (suite,)
        ).fetchone()[0]
        if prior != number:
            raise ValueError("reserve only the next whole round")
        tasks = reg["tasks"][suite][5:]
        manifest_id = fingerprint(frozen)
    else:
        if state["frozen"] or now >= instant(plan.windows[0].start):
            raise ValueError("pilot must precede registration of evaluated rounds")
        tasks = reg["tasks"][suite][:5]
        manifest_id = fingerprint(reg)
    bound = plan.bound(len(tasks))
    limit = plan.limit if number else plan.limit // 20
    if state["charged"] + state["in_flight"] + bound > limit:
        raise ValueError("insufficient unreserved budget for a whole round")
    key = fingerprint([manifest_id, suite, number])
    db.execute(
        "INSERT INTO rounds VALUES (?,?,?,?,NULL,'pending',NULL,NULL,?)",
        (key, suite, number, bound, now.isoformat()),
    )
    return dict(
        reservation=key,
        manifest_sha256=manifest_id,
        suite=suite,
        number=number,
        tasks=tasks,
        arms=sorted(ARMS, key=lambda arm: fingerprint([key, arm])),
        reserved_microusd=bound,
        requests_per_arm=plan.requests_per_arm,
        max_request_microusd=plan.max_request_microusd,
        max_round_fees_microusd=plan.max_round_fees_microusd,
    )


def ingest(db: sqlite3.Connection, receipt: Receipt) -> dict[str, Any]:
    row = db.execute(
        "SELECT * FROM rounds WHERE id=? AND state='pending'", (receipt.reservation,)
    ).fetchone()
    if row is None:
        raise ValueError("reservation missing or already settled")
    reg = verified(db)
    plan = Plan.model_validate(reg["plan"])
    ids = reg["tasks"][row["suite"]]
    tasks = ids[5:] if row["number"] else ids[:5]
    expected = {(t, arm) for t in tasks for arm in ARMS}
    found = {(r.task_id, r.arm) for r in receipt.labels}
    complete = (
        receipt.complete
        and receipt.charges_final
        and receipt.round_fees_microusd is not None
        and receipt.round_fees_microusd <= plan.max_round_fees_microusd
        and expected == found
        and len(expected) == len(receipt.labels)
        and all(
            r.cost_microusd is not None
            and r.requests <= plan.requests_per_arm
            and r.cost_microusd <= plan.max_request_microusd * r.requests
            and (r.requests > 0 or r.outcome == "error")
            for r in receipt.labels
        )
    )
    amount = sum(r.cost_microusd or 0 for r in receipt.labels) + (receipt.round_fees_microusd or 0)
    if not complete:
        # No release of an incomplete reservation, even when some receipts exist.
        amount = max(amount, row["reserved"])
    raw = encode(receipt.model_dump())
    result = "complete" if complete else "failed"
    digest = sha256(raw).hexdigest()
    db.execute(
        "UPDATE rounds SET charged=?, state=?, receipt=?, receipt_hash=? WHERE id=?",
        (amount, result, raw, digest, receipt.reservation),
    )
    return dict(state=result, receipt_sha256=digest, charged_microusd=amount)


def panel(
    receipt: Receipt, ids: list[str], scenario: str, *, incident: bool
) -> tuple[dict[str, str], dict[str, str]]:
    """Offline perturbations are paired with the same unmodified baseline."""
    labels = {(r.task_id, r.arm): r.outcome for r in receipt.labels}
    old = {t: labels[t, "baseline"] for t in ids}
    new = {t: labels[t, "candidate" if scenario == "change" else "control"] for t in ids}
    for start in range(0, len(ids), 100):
        block = ids[start : start + 100]
        ranked = sorted(block, key=lambda t: fingerprint([receipt.reservation, t]))
        if scenario.startswith("loss-"):
            count = int(scenario.split("-")[1])
            successes = [t for t in ranked if new[t] == "pass"]
            if len(successes) < count:
                raise ValueError("too few control successes for the registered loss")
            for task in successes[:count]:
                new[task] = "fail"
        elif incident and scenario.startswith("incident-"):
            target = old if scenario == "incident-old" else new
            for task in ranked[:20]:
                target[task] = "error"
    return old, new


def export(
    db: sqlite3.Connection, suite: str, tasks: int, scenario: str, out: Path
) -> dict[str, Any]:
    """Export complete contiguous observations only. Keep all other rounds in the index."""
    manifest = verified(db, frozen=True)
    registration = verified(db)
    plan = Plan.model_validate(registration["plan"])
    if manifest["registration"] != registration or suite not in registration["tasks"]:
        raise ValueError("suite or registration outside frozen manifest")
    if tasks not in (100, 200) or scenario not in SCENARIOS:
        raise ValueError("unsupported comparison")
    ids = registration["tasks"][suite][5 : 5 + tasks]
    cap = sum(w.rounds for w in plan.windows)
    rows = db.execute("SELECT * FROM rounds WHERE suite=? ORDER BY number", (suite,))
    arms = (bytearray(), bytearray())
    records: list[dict[str, Any]] = []
    rounds = 0
    for row in rows:
        number = row["number"]
        digest = row["receipt_hash"]
        if row["receipt"] is not None and sha256(row["receipt"]).hexdigest() != digest:
            raise ValueError("receipt hash mismatch")
        records.append(
            dict(
                number=number,
                reservation=row["id"],
                state=row["state"],
                receipt_sha256=digest,
                reserved_at=row["reserved_at"],
                reserved=row["reserved"],
                charged=row["charged"],
            )
        )
        if not number:
            if digest != manifest["pilots"][suite]:
                raise ValueError("pilot differs from frozen receipt")
            continue
        if row["state"] != "complete":
            continue
        expected = fingerprint([fingerprint(manifest), suite, number])
        receipt = Receipt.model_validate_json(row["receipt"])
        if row["id"] != expected or receipt.reservation != expected or number != rounds + 1:
            raise ValueError("noncontiguous or unregistered round")
        labels = panel(receipt, ids, scenario, incident=number == 1 + plan.windows[0].rounds)
        for stream, observed in zip(arms, labels, strict=True):
            for task, outcome in observed.items():
                stream.extend(encode(dict(task_id=task, round=number, outcome=outcome)) + b"\n")
        rounds += 1
    index = dict(
        manifest=manifest,
        manifest_sha256=fingerprint(manifest),
        suite=suite,
        tasks=tasks,
        scenario=scenario,
        rounds=rounds,
        planned=cap,
        complete=rounds == cap,
        records=records,
        baseline_sha256=sha256(arms[0]).hexdigest(),
        candidate_sha256=sha256(arms[1]).hexdigest(),
    )
    out.mkdir()
    (out / "baseline.jsonl").write_bytes(arms[0])
    (out / "candidate.jsonl").write_bytes(arms[1])
    (out / "manifest.json").write_bytes(encode(index) + b"\n")
    return dict(rounds=rounds, planned=cap, complete=rounds == cap, index_sha256=fingerprint(index))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("init", "status", "reserve", "ingest", "freeze", "export"):
        sub = commands.add_parser(command)
        sub.add_argument("ledger", type=Path)
        if command == "init":
            sub.add_argument("--plan", type=Path, required=True)
            sub.add_argument("--ids", type=Path)
        if command == "freeze":
            sub.add_argument("--validation-sha256", required=True)
        if command in ("reserve", "export"):
            sub.add_argument("--suite", choices=("gate2", "banking77", "clinc150"), required=True)
        if command == "reserve":
            sub.add_argument("--round", type=int, required=True, help="0 = disjoint pilot")
        if command == "ingest":
            sub.add_argument("--receipt", type=Path, required=True)
        if command == "export":
            sub.add_argument("--tasks", type=int, choices=(100, 200), required=True)
            sub.add_argument("--scenario", choices=SCENARIOS, required=True)
            sub.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result: dict[str, Any]
        if args.command == "init":
            plan = Plan.model_validate(loads_json(args.plan.read_text(encoding="utf-8")))
            result = dict(
                registration_sha256=initialize(args.ledger, plan, args.ids, datetime.now(UTC))
            )
        else:
            with ledger(args.ledger) as db:
                if args.command == "status":
                    result = status(db)
                elif args.command == "reserve":
                    result = reserve(db, args.suite, args.round, datetime.now(UTC))
                elif args.command == "freeze":
                    frozen = freeze(db, args.validation_sha256, datetime.now(UTC))
                    result = dict(manifest_sha256=fingerprint(frozen))
                elif args.command == "ingest":
                    receipt = Receipt.model_validate(
                        loads_json(args.receipt.read_text(encoding="utf-8"))
                    )
                    result = ingest(db, receipt)
                else:
                    result = export(db, args.suite, args.tasks, args.scenario, args.out)
    except ValidationError as exc:
        print(f"Invalid plan or receipt ({exc.error_count()} field errors)", file=sys.stderr)
        return 2
    except (ValueError, OSError, sqlite3.Error) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    # A reservation becomes visible to the operator only after a successful commit.
    print(encode(result).decode())
    return 3 if result.get("state") == "failed" else 0


if __name__ == "__main__":
    raise SystemExit(main())
