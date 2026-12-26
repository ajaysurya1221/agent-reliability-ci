"""Round admission for check-change. Discovery counts as one launch."""

import time
from collections.abc import Callable
from dataclasses import dataclass
from fractions import Fraction

from arci.low_history import Opening


@dataclass(frozen=True)
class Budget:
    max_launches: int | None = None
    max_minutes: Fraction | None = None
    max_cost_usd: Fraction | None = None

    def __post_init__(self) -> None:
        if self.max_launches is not None and self.max_launches < 1:
            raise ValueError("max-launches must allow discovery")
        for value in (self.max_minutes, self.max_cost_usd):
            if value is not None and value < 0:
                raise ValueError("budget must be nonnegative")

    def validate_format(self, fmt: str) -> None:
        if self.max_cost_usd is not None and fmt != "claude-plugin-eval":
            raise ValueError("results in this format do not report cost")


class BudgetTracker:
    def __init__(
        self,
        budget: Budget,
        clock: Callable[[], float] = time.monotonic,
        *,
        before_launch: Callable[[], None] | None = None,
        largest: Fraction | None = None,
        begun: float | None = None,
    ):
        # Record 0046: a continued campaign estimates from the launches of its earlier parts too,
        # and its time runs from the start of the command, before those parts are verified.
        self.opening: Opening | None = None
        self.budget = budget
        self._before_launch = before_launch
        self._clock = clock
        self._start = None if begun is None else Fraction(str(begun))
        self._launches = 0
        self._spent = Fraction(0)
        self._priced = 0
        self._largest = largest or Fraction(0)
        self._estimates: list[str] = []
        self._reasons: tuple[str, ...] = ()

    def start(self) -> None:
        if self._start is not None:
            raise ValueError("discovery has already started")
        self._start = Fraction(str(self._clock()))

    def _elapsed(self) -> Fraction:
        if self._start is None:
            raise ValueError("discovery has not started")
        return (Fraction(str(self._clock())) - self._start) / 60

    @property
    def started(self) -> bool:
        return self._start is not None

    @property
    def launches(self) -> int:
        """Count attempts without sampling the clock, including failure before discovery."""
        return self._launches

    @property
    def largest(self) -> Fraction:
        """The most expensive launch so far, those of earlier parts included."""
        return self._largest

    @property
    def reasons(self) -> tuple[str, ...]:
        return self._reasons

    def begin_launch(self) -> None:
        # The durable attempt precedes dispatch, even if process creation fails.
        if self._before_launch is not None:
            self._before_launch()
        self._launches += 1

    def record_launch(self, cost: Fraction | None) -> None:
        self.begin_launch()
        self.record_cost(cost)

    def record_cost(self, cost: Fraction | None) -> None:
        if cost is None or cost < 0:
            if self.budget.max_cost_usd is not None:
                raise ValueError("missing or invalid launch cost")
        else:
            self._priced += 1
            self._spent += cost
            self._largest = max(self._largest, cost)

    def admit_round(self) -> tuple[bool, tuple[str, ...]]:
        reasons: list[str] = []
        budget = self.budget
        if budget.max_launches is not None and self._launches + 2 > budget.max_launches:
            reasons.append("launches")
        if budget.max_minutes is not None and self._elapsed() >= budget.max_minutes:
            reasons.append("minutes")
        if budget.max_cost_usd is not None:
            if self._priced != self._launches:
                raise ValueError("missing or invalid launch cost")
            estimate = 2 * self._largest
            self._estimates.append(str(estimate))
            if self._spent + estimate > budget.max_cost_usd:
                reasons.append("cost")
        self._reasons = tuple(reasons)
        return not reasons, self._reasons

    def plan_entry(self) -> dict[str, str]:
        return {key: str(value) for key, value in vars(self.budget).items() if value is not None}

    def summary(self) -> dict[str, object]:
        return {
            "caps": self.plan_entry(),
            "launches": self._launches,
            "elapsed_minutes": str(self._elapsed()),
            "cost_usd": None if self._priced != self._launches else str(self._spent),
            "admission_estimates_usd": list(self._estimates),
            "reasons": list(self._reasons),
        }
