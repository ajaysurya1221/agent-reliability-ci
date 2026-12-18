"""Private synthetic provider only. No credential or live execution path."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from bench.v4 import budget, meter
from bench.v4.assurance97.operator import proxy as p


def money(**changes: int) -> budget.Config:
    config = budget.Config(
        profile="compact",
        openai_available=50_000_000,
        prior_spend=0,
        input_per_million=125000,
        output_per_million=500000,
        per_request_fee=0,
        fixed_fees=7,
        tax_bps=0,
        evidence_sha256="a" * 64,
    )
    return config.model_copy(update=changes)


def task(i: int = 1, **changes: object) -> p.Assignment:
    values: dict[str, object] = dict(
        stage="generated",
        campaign_sha256="a" * 64,
        launch=1,
        arm="baseline",
        family="tools",
        task_sha256=f"{i:064x}",
        input_tokens=10,
        max_output=30,
        sandbox_json='{"a":3,"b":4}',
        expected_json='{"a":2,"b":5}',
    )
    return p.Assignment.model_validate({**values, **changes})


class Stub:
    """The stub checks that a second SQLite reader sees the debit before every reply."""

    def __init__(self, path: Path, roster: list[p.Assignment], **costs: int):
        self.path = path
        self.config = money(**costs)
        self.roster = roster
        self.review = p.Review(
            registration_sha256="b" * 64,
            roster_sha256=p.commitment(roster),
            terms=p.Terms(
                provider="openai",
                model="gpt-6-luna",
                revision_sha256="c" * 64,
                quote_sha256=str(budget.quote(self.config)["sha256"]),
            ),
        )
        self.offer = self.review.terms
        self.events: list[p.Event] = []
        self.replies: list[p.Reply] = []
        self.changes: dict[int, dict[str, object]] = {}
        self.lose_ack = 0
        self.fault = ""
        self.calls = 0

    def terms(self) -> p.Terms:
        return self.offer

    def archive(self, event: p.Event) -> str:
        self.events.append(event)
        return "" if len(self.events) == self.lose_ack else p.digest(event)

    def respond(self, call: p.Call) -> p.Reply | None:
        self.calls += 1
        i = self.calls
        event = self.events[-1]
        assert isinstance(event, p.Admission)
        assert p.digest(event) == call.binding_sha256
        j = meter.Journal(self.path, self.config, self.review.terms.quote_sha256)
        assert sum(j.audit(event.checkpoint).values()) == i
        if self.fault == "timeout":
            raise TimeoutError
        if self.fault == "missing":
            return None
        response = p.Reply(
            terms=self.review.terms,
            binding_sha256=call.binding_sha256,
            request_sha256=f"{i:064x}",
            start_us=10 * i,
            end_us=10 * i + 5,
            input_tokens=call.input_tokens,
            output_tokens=8,
            paid=self.config.price((call.input_tokens, 8)),
            status="completed",
            answer='{"src":"a","dst":"b","units":1}',
        )
        response = response.model_copy(update=self.changes.get(i, {}))
        self.replies.append(response)
        return response

    def run(self) -> p.Head:
        return p.rehearse(self.path, self.config, self.review, self.roster, self, self.archive)

    def verify(self, expected: p.Head) -> p.Head:
        return p.reconcile(
            self.path,
            self.config,
            self.review,
            self.roster,
            iter(self.events),
            iter(self.replies),
            p.digest(expected),
        )


def test_reconstruct_stages_and_grade_one_real_sandbox_action(tmp_path: Path) -> None:
    runner = Stub(
        tmp_path / "journal",
        [
            task(1),
            task(
                2,
                family="repository",
                sandbox_json='{"config":"old","keep":"x"}',
                expected_json='{"config":"new","keep":"x"}',
            ),
            task(
                3,
                stage="natural_k10",
                family="planning",
                sandbox_json="{}",
                expected_json='{"minutes":9}',
            ),
            task(
                4,
                stage="natural_reference",
                family="extract",
                sandbox_json="{}",
                expected_json='{"cents":30}',
            ),
            task(5, stage="natural_arci"),
            task(6, stage="preflight"),
        ],
    )
    runner.changes = {
        2: {"answer": '{"path":"config","text":"new"}'},
        3: {"answer": '{"minutes":9}'},
        4: {"answer": '{"cents":30}'},
    }
    result = runner.run()
    assert result.passed == result.checkpoint.sequence == 6
    assert not (result.qualified or result.live_authorized or result.dispatch_authorized)
    assert result.paid == 6 * 6 and result.checkpoint.reserved == 7 + 2 * 56 + 4 * 76
    assert runner.verify(result) == result
    assert len(runner.events) == 14
    for event in runner.events:
        if isinstance(event, p.Admission):
            assert not event.checkpoint.dispatch_authorized


@pytest.mark.parametrize(
    "answer",
    [
        "not JSON",
        '["write","write"]',
        '{"a":2,"b":5}',
        '{"src":"a","dst":"b","units":true}',
        '{"src":"a","dst":"b","units":1,"units":1}',
        '{"src":"a","dst":"b","units":4}',
        '{"src":"a","dst":"b","units":1,"followup":{}}',
    ],
)
def test_multiple_or_malformed_actions_are_billed_failures(tmp_path: Path, answer: str) -> None:
    runner = Stub(tmp_path / "journal", [task(1), task(2), task(3)])
    runner.changes = {1: {"answer": answer}, 2: {"status": "refused"}, 3: {"status": "exhausted"}}
    result = runner.run()
    assert result.passed == 0 and result.checkpoint.reserved == 7 + 3 * 56
    assert runner.verify(result) == result


@pytest.mark.parametrize("slot,dispatched", [(1, 0), (2, 0), (3, 1), (4, 1), (5, 2), (6, 2)])
def test_no_retry_or_release_after_lost_ack(tmp_path: Path, slot: int, dispatched: int) -> None:
    runner = Stub(tmp_path / "journal", [task(1), task(2)])
    runner.lose_ack = slot
    with pytest.raises(ValueError, match="acknowledgement"):
        runner.run()
    assert runner.calls == dispatched
    with pytest.raises(ValueError, match="cannot create"):
        runner.run()
    assert runner.calls == dispatched


@pytest.mark.parametrize("fault", ["timeout", "missing"])
def test_interruption_keeps_the_entire_first_debit(tmp_path: Path, fault: str) -> None:
    runner = Stub(tmp_path / "journal", [task(1), task(2)])
    runner.fault = fault
    with pytest.raises((TimeoutError, ValueError)):
        runner.run()
    debit = runner.events[-1]
    assert isinstance(debit, p.Admission) and debit.checkpoint.reserved == 63
    assert runner.calls == 1 and not runner.replies
    with pytest.raises(ValueError):
        runner.run()
    assert runner.calls == 1


@pytest.mark.parametrize(
    "change",
    [
        {"paid": 0},
        {"input_tokens": 11},
        {"output_tokens": 31},
        {"request_sha256": f"{1:064x}"},
        {"binding_sha256": "f" * 64},
        {"start_us": 14},
        {"end_us": 20},
    ],
)
def test_bad_ack_fails_before_the_next_dispatch(tmp_path: Path, change: dict[str, object]) -> None:
    runner = Stub(tmp_path / "journal", [task(1), task(2), task(3)])
    runner.changes[2] = change
    with pytest.raises(ValueError, match="provider"):
        runner.run()
    assert runner.calls == 2 and isinstance(runner.events[-1], p.Admission)


@pytest.mark.parametrize(
    "change", [{"quote_sha256": "d" * 64}, {"model": "wrong"}, {"revision_sha256": "d" * 64}]
)
def test_offered_and_actual_provider_terms_both_bound(
    tmp_path: Path, change: dict[str, object]
) -> None:
    runner = Stub(tmp_path / "journal", [task()])
    runner.offer = runner.offer.model_copy(update=change)
    with pytest.raises(ValueError, match="revision"):
        runner.run()
    assert not runner.calls
    changed = Stub(tmp_path / "second", [task()])
    changed.changes[1] = {"terms": runner.offer}
    with pytest.raises(ValueError):
        changed.run()
    assert changed.calls == 1


def test_no_unapproved_plan_and_no_duplicate_retry_keys(tmp_path: Path) -> None:
    for rows in (
        [task(1), task(1, max_output=15)],
        [task(1, launch=2), task(1, launch=2, arm="candidate")],
        [task(1, input_tokens=257)],
        [task(1, stage="natural_k10", launch=21)],
        [task(1, arm="candidate")],
        [task(i, stage="preflight") for i in range(81)],
    ):
        runner = Stub(tmp_path / "journal", rows)
        with pytest.raises(ValueError):
            runner.run()
        assert not runner.path.exists() and not runner.calls
    changed = Stub(tmp_path / "journal", [task()])
    changed.roster[0] = task(2)
    with pytest.raises(ValueError, match="roster"):
        changed.run()
    for runner in (
        Stub(tmp_path / "journal", [task()], prior_spend=20_000_000),
        Stub(tmp_path / "journal", [task()], openai_available=1),
    ):
        with pytest.raises(ValueError, match="quote"):
            runner.run()
        assert not runner.path.exists() and not runner.calls


def test_independent_anchors_detect_substitution_omission_or_reordering(tmp_path: Path) -> None:
    runner = Stub(tmp_path / "journal", [task(1), task(2)])
    head = runner.run()
    entries = runner.events.copy()
    first = entries[2]
    assert isinstance(first, p.Entry)
    changed = first.model_copy(update={"snapshot_sha256": "b" * 64})
    for transcript in (
        entries[1:],
        entries[:-1],
        [*entries, head],
        [entries[0], *entries[2:]],
        [*entries[:2], changed, *entries[3:]],
    ):
        runner.events = transcript
        with pytest.raises(ValueError):
            runner.verify(head)
    runner.events = entries
    real = runner.replies.copy()
    for logs in (
        real[:1],
        real + real,
        real[::-1],
        [real[0], real[1].model_copy(update={"answer": "forged"})],
    ):
        runner.replies = logs
        with pytest.raises(ValueError):
            runner.verify(head)
    runner.replies = real
    with pytest.raises(ValueError):
        runner.verify(head.model_copy(update={"paid": 0}))
    assert runner.verify(head) == head
    with closing(sqlite3.connect(runner.path)) as db, db:
        db.execute("UPDATE debits SET inputs=1 WHERE sequence=1")
    with pytest.raises(ValueError, match="chain"):
        runner.verify(head)
