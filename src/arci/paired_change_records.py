"""Sealed evidence for the randomized paired experiment. Replay uses no subprocesses."""

from __future__ import annotations

import secrets
from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import Literal

from pydantic import Field, StrictInt, model_validator

from arci.change_tuned import TunedLook, TunedRule, TunedState, build_rule
from arci.hashing import hash_record
from arci.schema import Model, Sealed, Sha256, Verdict

NANO = 1_000_000  # Nanoseconds per millisecond in the historical clock format.
HORIZON = 20
Arm = Literal["baseline", "candidate"]
Status = Literal["pass", "fail", "error", "timeout"]
PairedRule = Literal["sparse", "bellman", "centered", "centered-v2"]
SCOPE = (
    "Experimental only. PASS rejects loss at or above the margin in every reached "
    "environment. BLOCK rejects loss at or below it in every reached environment. "
    "Neither estimates clean, average or future loss. Requires independent fair "
    "assignments, no interference and conditionally independent task differences."
)


class Design(Model):
    """A task rank is its zero-based position in the fixed, sorted inventory."""

    schema_version: Literal["arci-paired-design/1", "arci-paired-design/2"] = "arci-paired-design/1"
    tasks: StrictInt
    inventory_sha256: Sha256
    baseline_sha256: Sha256
    candidate_sha256: Sha256
    # An eight-place decimal can have denominator 100,000,000 after reduction.
    baseline_reference: str = Field(pattern=r"^[1-9][0-9]{0,7}/[1-9][0-9]{0,8}$")
    rule: PairedRule
    margin_points: StrictInt
    max_launches: StrictInt = Field(ge=3, le=41)
    pairs_per_wave: StrictInt = Field(ge=1, le=32)
    window_ms: StrictInt = Field(ge=1, le=3_600_000)
    timeout_ms: StrictInt = Field(ge=1)
    max_skew_ms: StrictInt = Field(ge=1)

    @model_validator(mode="after")
    def _check(self) -> Design:
        if self.journaled != (self.rule in ("centered", "centered-v2")):
            raise ValueError("rule differs from the paired evidence version")
        ref = Fraction(self.baseline_reference)
        if ref > 1 or self.baseline_reference != f"{ref.numerator}/{ref.denominator}":
            raise ValueError("invalid baseline reference")
        if self.tasks not in (100, 200) or self.margin_points not in (2, 3):
            raise ValueError("unsupported paired design")
        if self.timeout_ms + self.max_skew_ms >= self.window_ms:
            raise ValueError("wave needs preparation time in addition to timeout and skew")
        return self

    @property
    def journaled(self) -> bool:
        return self.schema_version == "arci-paired-design/2"

    def policy(self) -> TunedRule:
        tasks = [f"rank-{i:03}" for i in range(self.tasks)]
        if self.rule == "centered-v2":
            return build_rule(
                "paired", tasks, HORIZON, margin=f"{self.margin_points}/100", centered_v2=True
            )
        return build_rule(
            "paired",
            tasks,
            HORIZON,
            margin=f"{self.margin_points}/100",
            sparse=self.rule == "sparse",
            bellman=self.rule == "bellman",
            centered=self.rule == "centered",
        )

    @property
    def preparation_ns(self) -> int:
        return (self.window_ms - self.timeout_ms - self.max_skew_ms) * NANO

    def target(self, first_ns: int, task: int) -> int:
        return first_ns + (task // self.pairs_per_wave) * self.window_ms * NANO

    def command_hash(self, arm: Arm) -> str:
        return self.baseline_sha256 if arm == "baseline" else self.candidate_sha256


class Assignments(Model):
    """One private OS bit per position. The nonce blinds the commitment."""

    nonce: Sha256
    bits: str = Field(pattern=r"^[01]{2000,4000}$")

    @classmethod
    def draw(cls, design: Design) -> Assignments:
        raw = secrets.token_bytes(design.tasks * HORIZON // 8)
        return cls(nonce=secrets.token_hex(32), bits="".join(f"{x:08b}" for x in raw))

    def commit(self, design: Design) -> str:
        if len(self.bits) != design.tasks * HORIZON:
            raise ValueError("assignment length differs from schedule")
        return hash_record({"design": design.model_dump(), "assignments": self.model_dump()})

    def arm(self, design: Design, number: int, task: int, slot: int) -> Arm:
        bit = self.bits[(number - 1) * design.tasks + task]
        return "candidate" if int(bit) == slot else "baseline"


class Registration(Sealed):
    schema_version: Literal["arci-paired-registration/1", "arci-paired-registration/2"] = (
        "arci-paired-registration/1"
    )
    design: Design
    policy_sha256: Sha256
    commitment: Sha256


class Attempt(Model):
    task: StrictInt
    slot: StrictInt
    worker: StrictInt
    arm: Arm
    command_sha256: Sha256
    started_ns: StrictInt
    ended_ns: StrictInt
    status: Status


class Round(Sealed):
    schema_version: Literal["arci-paired-round/1", "arci-paired-round/2"] = "arci-paired-round/1"
    number: StrictInt
    previous_sha256: Sha256
    first_target_ns: StrictInt = Field(gt=0)
    attempts: tuple[Attempt, ...] = Field(min_length=200, max_length=400)


class Decision(Sealed):
    schema_version: Literal["arci-paired-decision/1", "arci-paired-decision/2"] = (
        "arci-paired-decision/1"
    )
    scope: str
    registration_sha256: Sha256
    final_round_sha256: Sha256
    reveal: Assignments
    history: tuple[TunedLook, ...] = Field(min_length=1, max_length=HORIZON)
    collapse_rounds: tuple[StrictInt, ...]
    conditional_result: Verdict
    stop_reason: str
    launch_equivalents: StrictInt
    task_runs: StrictInt
    exit_code: StrictInt


class OperationalStatus(Sealed):
    """Separate operational veto. Never change or replace a statistical grade."""

    schema_version: Literal["arci-paired-health/1"] = "arci-paired-health/1"
    decision_sha256: Sha256
    baseline_timeouts: StrictInt
    candidate_timeouts: StrictInt
    baseline_errors: StrictInt
    candidate_errors: StrictInt
    clear: bool


def operational_status(decision: Decision, rounds: Sequence[Round]) -> OperationalStatus:
    """Summarize attempts after verification of the complete journal and decision."""
    if (
        not decision.validate_seal()
        or len(rounds) != len(decision.history)
        or rounds[-1].record_sha256 != decision.final_round_sha256
        or sum(len(row.attempts) for row in rounds) != decision.task_runs
    ):
        raise ValueError("inconsistent operational history")
    missing: Counter[tuple[Arm, Status]] = Counter()
    for row, look in zip(rounds, decision.history, strict=True):
        if not row.validate_seal() or row.number != look.round:
            raise ValueError("invalid operational round")
        missing.update(
            (item.arm, item.status) for item in row.attempts if item.status in ("timeout", "error")
        )
        if missing.total() != look.errored_arms:
            raise ValueError("incorrect operational counts")
    return OperationalStatus.create(
        decision_sha256=decision.record_sha256,
        baseline_timeouts=missing["baseline", "timeout"],
        candidate_timeouts=missing["candidate", "timeout"],
        baseline_errors=missing["baseline", "error"],
        candidate_errors=missing["candidate", "error"],
        clear=not missing
        and not decision.collapse_rounds
        and decision.conditional_result != Verdict.ERROR,
    )


def _validate(design: Design, tape: Assignments, record: Round, previous_end_ns: int) -> None:
    if len(record.attempts) != 2 * design.tasks:
        raise ValueError("incomplete paired round")
    if record.first_target_ns < previous_end_ns + design.preparation_ns:
        raise ValueError("overlapping rounds")
    for i, attempt in enumerate(record.attempts):
        task, slot = divmod(i, 2)
        arm = tape.arm(design, record.number, task, slot)
        if (
            attempt.task != task
            or attempt.slot != slot
            or attempt.worker != i % (2 * design.pairs_per_wave)
            or attempt.arm != arm
            or attempt.command_sha256 != design.command_hash(arm)
        ):
            raise ValueError("slot, assignment or command differs from registration")
        target = design.target(record.first_target_ns, task)
        if not 0 <= attempt.started_ns - target <= design.max_skew_ms * NANO:
            raise ValueError("slot outside the registered launch window")
        deadline = target + (design.max_skew_ms + design.timeout_ms) * NANO
        if not attempt.started_ns <= attempt.ended_ns < target + design.window_ms * NANO:
            raise ValueError("invalid slot observation time")
        if (attempt.ended_ns >= deadline) != (attempt.status == "timeout"):
            raise ValueError("timeout marker disagrees with the registered deadline")


def _score(state: TunedState, record: Round) -> tuple[TunedLook, int]:
    """Incomplete pairs keep the observed arm's constraint in both directions."""
    pairs: list[tuple[int | None, int | None]] = []
    label: dict[Status, int | None] = {"pass": 1, "fail": 0, "error": None, "timeout": None}
    successes = losses = gains = ties = lower = upper = both = 0
    for i in range(0, len(record.attempts), 2):
        old, new = record.attempts[i : i + 2]
        if old.arm == "candidate":
            old, new = new, old
        successes += old.status == "pass"
        if state.rule.centered:
            pairs.append((label[old.status], label[new.status]))
            continue
        a = old.status in ("error", "timeout")
        b = new.status in ("error", "timeout")
        if a and b:
            both += 1
        elif a or b:
            if old.status == "pass" or new.status == "fail":
                lower += 1
            else:
                upper += 1
        elif old.status == new.status:
            ties += 1
        elif old.status == "pass":
            losses += 1
        else:
            gains += 1
    if state.rule.centered:
        return state.advance_pairs(pairs), successes
    look = state.advance(
        losses,
        ties,
        gains,
        known_losses=lower,
        known_gains=upper,
        missing_both=both,
        baseline_successes=successes,
    )
    return look, successes


class Evidence:
    """The same complete-round state machine for execution and offline verification."""

    def __init__(self, registration: Registration, tape: Assignments) -> None:
        self.design = registration.design
        policy = self.design.policy()
        if (
            not registration.validate_seal()
            or self.design.journaled
            != (registration.schema_version == "arci-paired-registration/2")
            or registration.policy_sha256 != policy.digest()
            or registration.commitment != tape.commit(self.design)
        ):
            raise ValueError("invalid registration, policy or assignment reveal")
        policy.check_plan()
        self._state = TunedState(policy)
        self._floor = self.design.tasks * (
            Fraction(self.design.baseline_reference) - Fraction(1, 4)
        )
        self._tape = tape
        self._root = self.previous = registration.record_sha256
        self._end_ns = 0
        self._history: list[TunedLook] = []
        self._collapse: list[int] = []
        self.stop_reason = ""

    def add(self, record: Round, *, verified_journal: str | None = None) -> None:
        if (
            self.stop_reason
            or self.design.journaled != (record.schema_version == "arci-paired-round/2")
            or self.design.journaled != (verified_journal is not None)
            or not record.validate_seal()
            or record.previous_sha256
            != (self.previous if verified_journal is None else verified_journal)
            or record.number != len(self._history) + 1
        ):
            raise ValueError("invalid round seal, chain or stopping point")
        _validate(self.design, self._tape, record, self._end_ns)
        look, passes = _score(self._state, record)
        self._history.append(look)
        self.previous = record.record_sha256
        self._end_ns = max(a.ended_ns for a in record.attempts)
        if passes < self._floor:
            self._collapse.append(record.number)
        if look.verdict == Verdict.ERROR:
            self.stop_reason = "error"
        elif look.verdict == Verdict.PASS and self._collapse:
            self.stop_reason = "baseline-collapse"
        elif look.verdict != Verdict.INCONCLUSIVE:
            self.stop_reason = "crossing"
        elif look.held:
            self.stop_reason = "monitor" if look.pass_crossed else "futility"
        elif record.number == HORIZON:
            self.stop_reason = "cap"
        elif 1 + 2 * (record.number + 1) > self.design.max_launches:
            self.stop_reason = "budget"

    def decision(self) -> Decision:
        if not self.stop_reason:
            raise ValueError("incomplete experiment")
        result = self._history[-1].verdict
        if self.stop_reason == "baseline-collapse":
            result = Verdict.INCONCLUSIVE
        return Decision.create(
            schema_version="arci-paired-decision/2"
            if self.design.journaled
            else "arci-paired-decision/1",
            scope=SCOPE,
            registration_sha256=self._root,
            final_round_sha256=self.previous,
            reveal=self._tape,
            history=tuple(self._history),
            collapse_rounds=tuple(self._collapse),
            conditional_result=result,
            stop_reason=self.stop_reason,
            launch_equivalents=1 + 2 * len(self._history),
            task_runs=2 * self.design.tasks * len(self._history),
            exit_code=3 if result == Verdict.ERROR else 2,
        )
