"""Offline replay of preregistered Centered comparisons under explicit dependence contracts."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from typing import Literal, Protocol, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from arci.centered import Pair
from arci.importers import loads_json
from arci.schema import Verdict
from bench.tuned.archive import dump

STAKES = (Fraction(1), Fraction(1, 2), Fraction(1, 4), Fraction(1, 8))
ROOT = Path(__file__).resolve().parents[1]


class ReplayState(Protocol):
    round: int
    verdict: Verdict
    held: bool

    def step_pairs(self, pairs: Sequence[Pair]) -> Verdict: ...


def factors(loss: Fraction, margin: Fraction, direction: int) -> tuple[Fraction, ...]:
    """Positive direction tests for PASS, negative for BLOCK. Loss is old minus new."""
    if not -1 <= loss <= 1 or not 0 < margin < 1 or direction not in (-1, 1):
        raise ValueError("invalid round law")
    gain = direction * (margin - loss) / (1 - direction * margin)
    return tuple(1 + stake * gain for stake in STAKES)


def update(
    wealth: tuple[Fraction, ...], loss: Fraction, margin: Fraction, sign: int
) -> tuple[Fraction, ...]:
    return tuple(w * f for w, f in zip(wealth, factors(loss, margin, sign), strict=True))


@lru_cache
def tie_rounds(points: int) -> int:
    """When can the registered mixture first PASS on complete ties?"""
    if points not in (2, 3):
        raise ValueError("expected two or three margin points")
    wealth = (Fraction(1),) * len(STAKES)
    for t in range(1, 1001):
        wealth = update(wealth, Fraction(0), Fraction(points, 100), 1)
        if sum(wealth) >= 40 * len(STAKES):
            return t
    raise ArithmeticError("unsupported tie horizon")


@dataclass(frozen=True)
class RoundState:
    """One observation per entire round, with no multiplication across tasks."""

    tasks: int
    points: int
    horizon: int
    round: int = 0
    passing: tuple[Fraction, ...] = (Fraction(1),) * len(STAKES)
    blocking: tuple[Fraction, ...] = (Fraction(1),) * len(STAKES)
    verdict: Verdict = Verdict.INCONCLUSIVE
    missing: int = 0

    def next_round(self, pairs: Sequence[Pair]) -> RoundState:
        if self.verdict != Verdict.INCONCLUSIVE or self.round >= self.horizon:
            raise ValueError("campaign already stopped")
        if self.tasks <= 0 or len(pairs) != self.tasks or self.points not in (2, 3):
            raise ValueError("wrong design or incomplete round")
        high = low = 0
        missing = self.missing
        for old, new in pairs:
            for v in (old, new):
                if v is not None and (type(v) is not int or v not in (0, 1)):
                    raise ValueError("expected binary labels or null")
                missing += v is None
            high += (1 if old is None else old) - (new or 0)
            low += (old or 0) - (1 if new is None else new)
        margin = Fraction(self.points, 100)
        p = update(self.passing, Fraction(high, self.tasks), margin, 1)
        b = update(self.blocking, Fraction(low, self.tasks), margin, -1)
        threshold = 40 * len(STAKES)
        answer = Verdict.INCONCLUSIVE
        if sum(b) >= threshold:
            answer = Verdict.ERROR if sum(p) >= threshold else Verdict.BLOCK
        elif 20 * missing > 2 * self.tasks * (self.round + 1):
            answer = Verdict.ERROR
        elif sum(p) >= threshold:
            answer = Verdict.PASS
        return RoundState(
            self.tasks, self.points, self.horizon, self.round + 1, p, b, answer, missing
        )


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    @classmethod
    def read_json(cls, data: bytes) -> Self:
        """Reject duplicate JSON keys before validating tuples and binary labels."""
        loads_json(data.decode("utf-8"))
        return cls.model_validate_json(data)


class Registration(Strict):
    dependence: Literal["round", "independent"]
    conditional_null_contract: bool
    fixed_before_runs: bool
    tasks: tuple[str, ...] = Field(min_length=1)
    points: int
    horizon: int = Field(ge=1, le=1000)

    @model_validator(mode="after")
    def check(self) -> Registration:
        if not self.conditional_null_contract or not self.fixed_before_runs:
            raise ValueError("abstain without the preregistered conditional mean contract")
        if (
            self.points not in (2, 3)
            or len(set(self.tasks)) != len(self.tasks)
            or not all(self.tasks)
        ):
            raise ValueError("invalid registration")
        if self.dependence == "independent" and (
            len(self.tasks) not in (100, 200) or self.horizon != 20
        ):
            raise ValueError("independent design requires 100 or 200 tasks and 20 rounds")
        return self

    def plan(self) -> dict[str, object]:
        required = tie_rounds(self.points) if self.dependence == "round" else None
        files = ["bench/centered_round.py"]
        identity = "centered-round/1"
        limit = self.horizon
        table = None
        if required is None:
            from bench.v21 import VERSION, policy

            identity = VERSION
            registered = policy(len(self.tasks), self.points)
            limit, table = registered.limit, registered.digest
            files.extend(
                [
                    "bench/v21.py",
                    *(
                        "src/arci/" + f + ".py"
                        for f in (
                            "change_tuned",
                            "centered",
                            "centered_v2",
                            "_v8_tables",
                            "sparse",
                            "bellman",
                        )
                    ),
                ]
            )
        sources = {
            f: sha256((ROOT / f).read_bytes().replace(b"\r\n", b"\n")).hexdigest() for f in files
        }
        return dict(
            policy=identity,
            table_sha256=table,
            effective_limit=limit,
            research_only=True,
            eligible_for_ci=False,
            tie_rounds=required,
            feasible=required is None or required <= self.horizon,
            max_launches=2 * limit + 1,
            registration_sha256=sha256(dump([self.model_dump(), sources, table])).hexdigest(),
        )


class Observation(Strict):
    round: int
    tasks: tuple[str, ...]
    pairs: tuple[Pair, ...]


def replay(reg: Registration, digest: str, data: bytes) -> dict[str, object]:
    plan = reg.plan()
    if digest != plan["registration_sha256"] or not plan["feasible"]:
        raise ValueError("registration mismatch or insufficient horizon for all-tie PASS")
    rows = [Observation.read_json(line) for line in data.splitlines()]
    if not 1 <= len(rows) <= reg.horizon:
        raise ValueError("empty or oversized campaign")
    n = len(reg.tasks)
    for i, row in enumerate(rows, 1):
        if row.round != i or row.tasks != reg.tasks or len(row.pairs) != n:
            raise ValueError("round identity or task order mismatch")
        if any(v not in (0, 1, None) for pair in row.pairs for v in pair):
            raise ValueError("invalid binary labels")
    clustered = RoundState(n, reg.points, reg.horizon)
    independent: ReplayState | None = None
    if reg.dependence == "independent":
        from bench.v21 import state

        independent = state(n, reg.points)
    missing = [0, 0]
    verdict = Verdict.INCONCLUSIVE
    held = False
    for row in rows:
        if held or verdict != Verdict.INCONCLUSIVE:
            raise ValueError("additional rounds after stop")
        for j in (0, 1):
            missing[j] += sum(pair[j] is None for pair in row.pairs)
        if independent is None:
            clustered = clustered.next_round(row.pairs)
            verdict = clustered.verdict
        else:
            verdict = independent.step_pairs(row.pairs)
            held = independent.held
    error = verdict == Verdict.ERROR or any(missing)
    stop = "crossing" if verdict in (Verdict.BLOCK, Verdict.PASS) else "prefix"
    if verdict == Verdict.ERROR:
        stop = "error"
    elif verdict == Verdict.INCONCLUSIVE:
        if len(rows) == plan["effective_limit"]:
            stop = "horizon"
        elif held:
            stop = "policy stop"
    result = dict(
        **plan,
        input_sha256=sha256(data).hexdigest(),
        statistical_verdict=verdict.value,
        process_exit=3 if error else 2,
        stop_reason=stop,
        launches=1 + 2 * len(rows),
        baseline_missing=missing[0],
        candidate_missing=missing[1],
        operational_failure=error,
    )
    return {**result, "sha256": sha256(dump(result)).hexdigest()}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("registration", type=Path)
    parser.add_argument("--registered-sha256")
    parser.add_argument("--observations", type=Path)
    args = parser.parse_args()
    try:
        reg = Registration.read_json(args.registration.read_bytes())
        if args.observations is None and args.registered_sha256 is None:
            plan = reg.plan()
            print(json.dumps(plan, sort_keys=True))
            return 0 if plan["feasible"] else 3
        if not args.registered_sha256 or args.observations is None:
            raise ValueError("both pinned registration and ordered JSONL observations required")
        if (
            args.registered_sha256 != reg.plan()["registration_sha256"]
            or not reg.plan()["feasible"]
        ):
            raise ValueError("registration mismatch or insufficient horizon")
        result = replay(reg, args.registered_sha256, args.observations.read_bytes())
        print(json.dumps(result, sort_keys=True))
        return 3 if result["process_exit"] == 3 else 2
    except (ValueError, OSError, RecursionError) as exc:
        print(f"Research replay refused. {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
