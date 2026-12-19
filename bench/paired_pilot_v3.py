"""Offline v3 collector protocol, authenticated wave rehearsal and fault replay.

The CLI uses public fixtures, never a provider or live credentials. An HMAC
requires separately controlled broker and verifier keys for a private study.
A shared secret alone cannot prove independent collection or isolation.
"""

from __future__ import annotations

import argparse
import hmac
import json
import math
import sqlite3
from collections import Counter, defaultdict
from collections.abc import Sequence
from contextlib import suppress
from hashlib import sha256
from itertools import groupby
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory

from pydantic import BaseModel, ConfigDict, Field, model_validator

from arci.hashing import canonical_json, hash_record
from bench import paired_pilot as pilot
from bench import paired_pilot_audit as timing
from bench import paired_reservations as book
from bench.paired_rehearsal import classify

WAVES = 6904
CONTROL_WAVES = 400
ARMS = ("baseline", "candidate")
SHOCKS = ("raw", "slot", "wave", "candidate", "baseline")


class Registration(BaseModel):
    """Pin the reviewed protocol, not just the price and clock."""

    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)
    schedule_sha256: pilot.Hex
    protocol_sha256: pilot.Hex
    assignment_commitment: pilot.Hex
    mask_commitment: pilot.Hex
    clock: timing.Clock
    preparation_ms: int = Field(gt=0)

    @model_validator(mode="after")
    def commitments(self) -> Registration:
        if (
            "0" * 64
            in (
                self.schedule_sha256,
                self.protocol_sha256,
                self.assignment_commitment,
                self.mask_commitment,
            )
            or self.assignment_commitment == self.mask_commitment
        ):
            raise ValueError("missing or repeated commitments")
        return self

    def digest(self) -> str:
        return hash_record(self.model_dump())

    def target(self, reserved_ns: int, ended_ns: int) -> int:
        if type(reserved_ns) is not int or reserved_ns <= ended_ns:
            raise ValueError("invalid reservation time")
        return max(
            reserved_ns + self.preparation_ms * timing.NS,
            ended_ns + self.clock.washout_ms * timing.NS,
        )


class Message(BaseModel):
    """Authenticated contents from one isolated collector, in physical order."""

    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)
    previous: pilot.Hex
    wave: timing.Wave
    grades: tuple[bool, ...] = Field(min_length=1, max_length=8)

    def tag(self, key: bytes) -> str:
        if len(key) < 32:
            raise ValueError("short collector key")
        return hmac.digest(key, canonical_json(self.model_dump()), "sha256").hex()

    def verify(self, key: bytes, tag: object, previous: str, index: int) -> None:
        if (
            not isinstance(tag, str)
            or not tag.isascii()
            or not hmac.compare_digest(self.tag(key), tag)
            or self.previous != previous
            or self.wave.index != index
            or len(self.wave.stamps) != len(self.grades)
            or (index < pilot.CONNECT and not all(self.grades))
        ):
            raise ValueError("invalid authentication, order, or grades")


class Collector:
    """One continuous run. Persist a signed wave before settling its budget."""

    def __init__(self, db: sqlite3.Connection, registration: Registration, key: bytes) -> None:
        if len(key) < 32 or registration.assignment_commitment == registration.mask_commitment:
            raise ValueError("invalid key material or repeated commitments")
        self.audit = timing.Audit(
            db, registration.clock, digest=registration.schedule_sha256, controls=True
        )
        self.registration = registration
        self.previous = registration.digest()
        self.key = key
        self.target_ns = 0
        self.reserved_ns = 0
        db.execute("CREATE TABLE signed_waves(seq INTEGER PRIMARY KEY, payload TEXT, tag TEXT)")

    def reserve(self, now_ns: int) -> tuple[book.Ticket, ...]:
        target = self.registration.target(now_ns, self.audit.ended_ns)
        tickets = self.audit.reserve()
        self.reserved_ns = now_ns
        self.target_ns = target
        return tickets

    def accept_json(self, payload: bytes | str, tag: str) -> None:
        """Parse original collector bytes before any normalization can discard keys."""
        try:
            message = pilot.read_strict(Message, payload)
        except ValueError:
            with suppress(ValueError):
                book.settle(self.audit.db, [])
            raise
        self.accept(message, tag)

    def accept(self, message: Message, tag: str) -> None:
        db = self.audit.db
        wave = message.wave
        try:
            message.verify(self.key, tag, self.previous, self.audit.index)
            if (
                not self.audit.held
                or (wave.reserved_ns, wave.target_ns) != (self.reserved_ns, self.target_ns)
                or len(message.grades) != len(self.audit.held)
            ):
                raise ValueError("invalid barrier or grade coverage")
        except ValueError:
            # Missing or unverifiable broker receipts permanently retain holds.
            with suppress(ValueError):
                book.settle(db, [])
            raise
        db.execute(
            "INSERT INTO signed_waves VALUES(?,?,?)",
            (self.audit.index, message.model_dump_json(), tag),
        )
        self.audit.settle(wave)
        self.previous = tag


def replay_wave(
    reg: Registration,
    key: bytes,
    *,
    index: int,
    previous: str,
    ended_ns: int,
    seen: set[str],
    payload: str,
    tag: str,
    charges: Sequence[tuple[str, int]],
) -> Message:
    """Check even a correctly signed message against the committed operations."""
    msg = pilot.read_strict(Message, payload)
    msg.verify(key, tag, previous, index)
    wave = msg.wave
    if wave.target_ns != reg.target(wave.reserved_ns, ended_ns):
        raise ValueError("altered preparation or washout target")
    if len(charges) != len(wave.stamps) or any(
        not stamp.complete or stamp.cost_microusd != cost
        for stamp, (_, cost) in zip(wave.stamps, charges, strict=True)
    ):
        raise ValueError("incomplete or altered settlement")
    timing.check_wave(wave, reg.clock, index, ended_ns, tuple(k for k, _ in charges), seen)
    return msg


def replay(
    db: sqlite3.Connection, reg: Registration, key: bytes, *, expected_final: str
) -> tuple[bool, ...]:
    """Verify the independent anchor, raw grades, ticket IDs and billing linkage."""
    state = book.status(db)
    if (
        state["state"] != "COMPLETE"
        or state["schedule_sha256"] != reg.schedule_sha256
        or state["waves"] != WAVES
        or db.execute("PRAGMA user_version").fetchone()[0] != 3
    ):
        raise ValueError("incomplete control ledger")
    previous = reg.digest()
    grades: list[bool] = []
    records = db.execute("SELECT seq, payload, tag FROM signed_waves ORDER BY seq")
    # book.status verified the schedule, ticket order and exact per-call ceilings.
    calls = db.execute("SELECT wave,call_id,cost FROM calls ORDER BY wave,pos")
    charges = groupby(calls, key=lambda x: x[0])
    seen: set[str] = set()
    ended = 0
    for expected, record, (wave, items) in zip(range(WAVES), records, charges, strict=True):
        index, payload, tag = record
        if expected != index or wave != index:
            raise ValueError("unexpected wave sequence")
        msg = replay_wave(
            reg,
            key,
            index=index,
            previous=previous,
            ended_ns=ended,
            seen=seen,
            payload=payload,
            tag=tag,
            charges=[(x[1], x[2]) for x in items],
        )
        ended = max(s.completed_ns for s in msg.wave.stamps)
        previous = tag
        grades.extend(msg.grades)
    if (
        len(grades) != state["reserved_calls"]
        or not expected_final.isascii()
        or not hmac.compare_digest(previous, expected_final)
    ):
        raise ValueError("invalid trace anchor")
    return tuple(grades)


def coin(seed: bytes, purpose: str) -> int:
    return int.from_bytes(hmac.digest(seed, purpose.encode("ascii"), "sha256"), "big")


def adverse_upper(events: int, trials: int) -> float:
    """One-sided KL-Chernoff upper limit with Bonferroni over both arms.

    Independent bounded indicator variables may have unequal probabilities.
    Each matched block contributes one event if ANY task worsens. This bounds
    the mean fraction worsened and hence also bounds the adverse net effect.
    """
    if not 0 <= events <= trials or trials <= 0:
        raise ValueError("invalid control counts")
    if events == trials:
        return 1.0
    p = events / trials
    lo, hi = p, 1.0
    for _ in range(52):
        q = (lo + hi) / 2
        if q >= 1:
            break
        divergence = (1 - p) * math.log((1 - p) / (1 - q))
        if p:
            divergence += p * math.log(p / q)
        if trials * divergence > math.log(40):
            hi = q
        else:
            lo = q
    return hi


def clean_probe(grades: dict[tuple[str, str], dict[str, bool]]) -> dict[str, object]:
    """Compare both clean layouts on the same tasks before examining shock masks."""
    tasks = {task for task, _ in grades}
    if (
        len(tasks) != pilot.TASKS
        or len(grades) != 2 * pilot.TASKS
        or any(
            (task, arm) not in grades or set(grades[task, arm]) != {"blocked", "paired"}
            for task in tasks
            for arm in ARMS
        )
    ):
        raise ValueError("incomplete clean probe")
    designs = {}
    misses = 0
    for design in ("blocked", "paired"):
        passed = {arm: sum(grades[t, arm][design] for t in tasks) for arm in ARMS}
        misses += 2 * pilot.TASKS - sum(passed.values())
        designs[design] = dict(
            passes=passed,
            pass_rate_pp={arm: 100 * n / pilot.TASKS for arm, n in passed.items()},
            baseline_minus_candidate_pp=100
            * (passed["baseline"] - passed["candidate"])
            / pilot.TASKS,
            discordant_tasks=sum(
                grades[t, "baseline"][design] != grades[t, "candidate"][design] for t in tasks
            ),
        )
    contrasts = {}
    for arm in ARMS:
        rows = [grades[t, arm] for t in tasks]
        losses = sum(r["blocked"] and not r["paired"] for r in rows)
        gains = sum(r["paired"] and not r["blocked"] for r in rows)
        contrasts[arm] = dict(
            blocked_only_pass=losses,
            paired_only_pass=gains,
            blocked_minus_paired_pp=100 * (losses - gains) / pilot.TASKS,
        )
    return dict(
        tasks_per_arm=pilot.TASKS,
        calls=len(grades) * 2,
        misses=misses,
        designs=designs,
        matched_layouts=contrasts,
        review_required=True,
        status="investigate" if misses else "independent review",
    )


def analyze(
    grades: Sequence[bool],
    reg: Registration,
    assignment: bytes,
    mask: bytes,
    *,
    connect: int,
    aa: int,
) -> dict[str, object]:
    """Replay precommitted faults on the same raw observations. Never re-query."""
    if (
        min(len(assignment), len(mask)) < 32
        or assignment == mask
        or sha256(assignment).hexdigest() != reg.assignment_commitment
        or sha256(mask).hexdigest() != reg.mask_commitment
        or reg.schedule_sha256 != pilot.schedule_digest(connect, aa, True, controls=True)
    ):
        raise ValueError("commitments do not match")
    counts: Counter[tuple[str, str, int]] = Counter()
    controls: dict[tuple[int, str, str], dict[str, bool]] = defaultdict(dict)
    clean: dict[tuple[str, str], dict[str, bool]] = defaultdict(dict)
    for call, raw in zip(pilot.schedule(connect, aa, controls=True), grades, strict=True):
        if type(raw) is not bool:
            raise ValueError("missing raw grade")
        if call.private_coin_index is None:
            if not raw:
                raise ValueError("connectivity grade failed")
            continue
        bit = coin(assignment, f"slot/{call.private_coin_index}") & 1
        arm = "candidate" if call.slot == bit else "baseline"
        if call.phase == "clean":
            clean[call.task, arm][call.design] = raw
        elif call.phase == "control":
            controls[call.round, call.task, arm][call.design] = raw
        elif call.phase == "shock":
            # Domain separation makes independent per-pass and shared masks.
            # A single shock affects all targeted lanes in a physical wave.
            wave = f"{call.round}/{call.design}/{call.wave}"
            shared = coin(mask, f"shared/{wave}") * 5 < 2 * (1 << 256)
            individual = coin(mask, f"individual/{wave}/{call.task}") * 5 < 2 * (1 << 256)
            for scenario, drop in zip(
                SHOCKS,
                (
                    False,
                    call.exposed and individual,
                    call.exposed and shared,
                    arm == "candidate" and shared,
                    arm == "baseline" and shared,
                ),
                strict=True,
            ):
                if raw and not drop:
                    counts[scenario, call.design, call.round] += 1 if arm == "baseline" else -1
    harmed: dict[str, set[tuple[int, int]]] = defaultdict(set)
    change: Counter[str] = Counter()
    if len(controls) != 2 * pilot.TASKS * 8:
        raise ValueError("incomplete matched controls")
    for (number, task, arm), row in controls.items():
        rank = int(task.rsplit("-", 1)[1]) - pilot.CONNECT
        change[arm] += int(row["solo"]) - int(row["corun"])
        if row["solo"] and not row["corun"]:
            harmed[arm].add((number, rank // 4))
    upper = {arm: 100 * adverse_upper(len(harmed[arm]), CONTROL_WAVES) for arm in ARMS}
    exposures = [i for i in range(1, pilot.ROUNDS + 1) if i % 5]
    series = {
        name: {
            design: [100 * counts[name, design, r] / pilot.TASKS for r in exposures]
            for design in ("blocked", "paired")
        }
        for name in SHOCKS
    }
    within = max(upper.values()) < 1
    probe = clean_probe(clean)
    return {
        "clean_probe": probe,
        "operational_status": "suspend" if not within else "hold",
        "live_eligible": False,
        "loss_pp_by_shock_round": series,
        "shock_rounds": exposures,
        "mean_signed_loss_pp": {
            name: {d: mean(row) for d, row in designs.items()} for name, designs in series.items()
        },
        "mean_absolute_loss_pp": {
            name: {d: mean(map(abs, row)) for d, row in designs.items()}
            for name, designs in series.items()
        },
        "matched_control_waves": CONTROL_WAVES,
        "adverse_control_waves": {arm: len(harmed[arm]) for arm in ARMS},
        "solo_minus_corun_pp": {arm: 100 * change[arm] / (pilot.TASKS * 8) for arm in ARMS},
        "simultaneous_adverse_upper_pp_if_independent_waves": upper,
        "within_control_limit_if_independent_waves": within,
    }


def fixture(reg: Registration, collector: Collector, key: bytes) -> dict[str, object]:
    """Public labels and clock values. No service timing evidence."""
    labels = {}
    for i in range(pilot.TASKS + pilot.CONNECT):
        task, prompt, answer = pilot.public_item(i, controls=True)
        labels[task] = classify(prompt) == answer
    for _ in range(WAVES):
        tickets = collector.reserve(collector.audit.ended_ns + 1)
        target = collector.target_ns
        wave = timing.Wave(
            index=collector.audit.index,
            reserved_ns=collector.reserved_ns,
            target_ns=target,
            released_ns=target,
            stamps=tuple(
                timing.Stamp(
                    call_id=t.call_id,
                    request_sha256=sha256(
                        f"v3/{collector.audit.index}/{lane}".encode()
                    ).hexdigest(),
                    attempts=1,
                    evaluator_ns=target + lane,
                    dispatch_ns=target + lane + 1,
                    completed_ns=target + timing.NS,
                    cost_microusd=t.request.ceiling_microusd,
                    complete=True,
                )
                for lane, t in enumerate(tickets)
            ),
        )
        message = Message(
            previous=collector.previous,
            wave=wave,
            grades=tuple(labels[t.request.task] for t in tickets),
        )
        collector.accept_json(message.model_dump_json(), message.tag(key))
    grades = replay(collector.audit.db, reg, key, expected_final=collector.previous)
    return {
        **book.status(collector.audit.db),
        "scope": "Public synthetic A/A fixture only. No live eligibility or release decision.",
        "raw_correct": sum(grades),
        **analyze(
            grades,
            reg,
            FIXTURE_ASSIGNMENT,
            FIXTURE_MASK,
            connect=pilot.MAXIMUM["connect"],
            aa=pilot.MAXIMUM["aa"],
        ),
    }


FIXTURE_ASSIGNMENT = sha256(b"public fixture slot assignment").digest()
FIXTURE_MASK = sha256(b"public fixture exposure mask").digest()
FIXTURE_KEY = sha256(b"public fixture broker MAC").digest()
FIXTURE = Registration(
    schedule_sha256=pilot.schedule_digest(
        pilot.MAXIMUM["connect"], pilot.MAXIMUM["aa"], True, controls=True
    ),
    protocol_sha256=sha256(b"paired pilot v3 fixture").hexdigest(),
    assignment_commitment=sha256(FIXTURE_ASSIGNMENT).hexdigest(),
    mask_commitment=sha256(FIXTURE_MASK).hexdigest(),
    clock=timing.Clock(washout_ms=1000, max_skew_ms=100, timeout_ms=2000),
    preparation_ms=100,
)


def run(path: Path) -> dict[str, object]:
    book.initialize(path, controls=True)
    with book.ledger(path) as db:
        return fixture(FIXTURE, Collector(db, FIXTURE, FIXTURE_KEY), FIXTURE_KEY)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", type=Path, help="new SQLite file to retain the public fixture")
    parser.add_argument("--out", type=Path, help="fresh result path, otherwise print JSON")
    args = parser.parse_args()
    try:
        with TemporaryDirectory() as tmp:
            result = run(args.ledger or Path(tmp) / "fixture.sqlite")
        encoded = json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n"
        if args.out:
            with args.out.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(encoded)
        else:
            print(encoded, end="")
    except (ValueError, OSError, sqlite3.Error):
        parser.exit(3, "Offline fixture failed. Preserve any retained ledger for review.\n")
