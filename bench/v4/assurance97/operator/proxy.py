"""Single-use offline operator rehearsal. No provider client or live mode.

The caller supplies a trusted in-process synthetic fixture and an independent
archive acknowledgement function. See README.md for the trust boundary.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Literal, Protocol

from pydantic import Field

from arci.hashing import hash_record
from arci.importers import loads_json
from arci.schema import Model, Sha256
from bench.frontier.shadow_workload import Family, Task
from bench.v4 import budget, meter

Stage = Literal["preflight", "generated", "natural_arci", "natural_k10", "natural_reference"]
DOMAIN = "arci-v4-synthetic-proxy/1"


class Assignment(Model, strict=True):
    """Private scheduler fixture. Only an opaque commitment reaches the stub."""

    stage: Stage
    campaign_sha256: Sha256
    launch: int = Field(ge=1, le=41)
    arm: Literal["baseline", "candidate"]
    family: Family
    task_sha256: Sha256
    sandbox_json: str
    expected_json: str
    input_tokens: int = Field(gt=0)
    max_output: int = Field(gt=0)

    def request(self, ordinal: int) -> meter.Request:
        if self.launch > {"natural_k10": 20, "natural_reference": 40}.get(self.stage, 41):
            raise ValueError("launch outside stage")
        if (
            self.stage in ("generated", "natural_arci")
            and self.launch == 1
            and self.arm != "baseline"
        ):
            raise ValueError("discovery arm mismatch")
        identity = dict(
            stage=self.stage,
            campaign=self.campaign_sha256,
            launch=self.launch,
            arm=self.arm,
            task=self.task_sha256,
        )
        return meter.Request(
            stage=self.stage,
            ordinal=ordinal,
            key_sha256=hash_record(identity),
            input_tokens=self.input_tokens,
            max_output=self.max_output,
        )


class Terms(Model, strict=True):
    provider: Literal["openai"]
    model: Literal["gpt-6-luna"]
    revision_sha256: Sha256
    quote_sha256: Sha256


class Review(Model, strict=True):
    registration_sha256: Sha256
    roster_sha256: Sha256
    terms: Terms


class Admission(Model, strict=True):
    previous_sha256: Sha256
    request: meter.Request
    checkpoint: meter.Checkpoint


class Call(Model, strict=True):
    """Synthetic opaque identifier, no prompt, answer, billing or scheduler credentials."""

    binding_sha256: Sha256
    input_tokens: int = Field(gt=0)
    max_output: int = Field(gt=0)


class Reply(Model, strict=True):
    """One independently recorded synthetic provider transaction."""

    terms: Terms
    binding_sha256: Sha256
    request_sha256: Sha256
    start_us: int = Field(gt=0)
    end_us: int = Field(gt=0)
    input_tokens: int = Field(gt=0)
    output_tokens: int = Field(ge=0)
    paid: int = Field(ge=0)
    status: Literal["completed", "refused", "exhausted"]
    answer: str


class Entry(Model, strict=True):
    admission: Admission
    reply_sha256: Sha256
    snapshot_sha256: Sha256
    passed: bool


class Head(Model, strict=True):
    review_sha256: Sha256
    checkpoint: meter.Checkpoint
    chain_sha256: Sha256
    paid: int = Field(ge=0)
    passed: int = Field(ge=0)
    qualified: Literal[False] = False
    live_authorized: Literal[False] = False
    dispatch_authorized: Literal[False] = False


class Fixture(Protocol):
    """Trusted local test stub. Neither method may access a network."""

    def terms(self) -> Terms: ...
    def respond(self, call: Call) -> Reply | None: ...


Event = Head | Admission | Entry
Archive = Callable[[Event], str]


def digest(item: Model) -> str:
    return hash_record(dict(domain=DOMAIN, kind=type(item).__name__, value=item.model_dump()))


def commitment(roster: Sequence[Assignment]) -> str:
    return hash_record(dict(domain=DOMAIN, roster=[digest(r) for r in roster]))


def _ack(archive: Archive, item: Event) -> str:
    expected = digest(item)
    if archive(item) != expected or digest(item) != expected:
        raise ValueError("lost or mismatched archive acknowledgement")
    return expected


def _fixture(item: Assignment) -> Task:
    sandbox, expected = loads_json(item.sandbox_json), loads_json(item.expected_json)
    if not isinstance(sandbox, dict) or not isinstance(expected, dict):
        raise ValueError("invalid trusted fixture")
    if item.family == "tools":
        if not sandbox or not all(type(x) is int and x >= 0 for x in sandbox.values()):
            raise ValueError("invalid inventory")
    elif item.family == "repository":
        if not sandbox or not all(type(x) is str for x in sandbox.values()):
            raise ValueError("invalid repository")
    elif sandbox:
        raise ValueError("unexpected sandbox")
    hash_record(expected)
    return Task(item.task_sha256, "", sandbox, expected)


def _grade(item: Assignment, reply: Reply) -> tuple[str, bool]:
    """Apply at most one bounded action. Agent text cannot attest a side effect."""
    task = _fixture(item)
    invalid = hash_record(dict(invalid=True))
    if reply.status != "completed":
        return invalid, False
    try:
        value = loads_json(reply.answer)
        if not isinstance(value, dict):
            return invalid, False
        state = task.sandbox.copy()
        if item.family == "tools":
            if set(value) != {"src", "dst", "units"}:
                return invalid, False
            src, dst, units = value["src"], value["dst"], value["units"]
            if (
                type(src) is not str
                or type(dst) is not str
                or src == dst
                or src not in state
                or dst not in state
                or type(units) is not int
                or units <= 0
            ):
                return invalid, False
            a, b = state[src], state[dst]
            if type(a) is not int or type(b) is not int or a < units:
                return invalid, False
            state[src], state[dst] = a - units, b + units
        elif item.family == "repository":
            if set(value) != {"path", "text"}:
                return invalid, False
            key, text = value["path"], value["text"]
            if type(key) is not str or key not in state or type(text) is not str:
                return invalid, False
            state[key] = text
        else:
            state = value
        snapshot = hash_record(dict(observed=state))
    except (ValueError, TypeError, RecursionError, ArithmeticError):
        return invalid, False
    return snapshot, task.grade(state)


def _check(
    path: Path, config: budget.Config, review: Review, roster: Sequence[Assignment]
) -> meter.Journal:
    """Validate the entire synthetic plan before opening the one-use journal."""
    verified = Review.model_validate(review.model_dump(), strict=True)
    journal = meter.Journal(path, config, verified.terms.quote_sha256)
    if not roster or commitment(roster) != verified.roster_sha256:
        raise ValueError("changed or empty roster")
    seen: set[str] = set()
    launch_arms: dict[tuple[str, str, int], str] = {}
    limits = budget.quote(config)["requests"]
    counts: Counter[str] = Counter()
    if not isinstance(limits, dict):
        raise ValueError("invalid quote")
    for item in roster:
        data = Assignment.model_validate(item.model_dump(), strict=True)
        _fixture(data)
        launch = (data.stage, data.campaign_sha256, data.launch)
        if launch_arms.setdefault(launch, data.arm) != data.arm:
            raise ValueError("conflicting arms for one launch")
        counts[data.stage] += 1
        request = data.request(counts[data.stage])
        if request.key_sha256 in seen or request.ordinal > limits[data.stage]:
            raise ValueError("duplicate identity or exhausted stage")
        seen.add(request.key_sha256)
        caps = budget.CAPS[config.profile][0 if data.stage == "generated" else 1]
        if request.input_tokens > caps[0] or request.max_output > caps[1]:
            raise ValueError("request exceeds quote")
    return journal


def _genesis(review: Review, checkpoint: meter.Checkpoint) -> Head:
    if checkpoint.sequence != 0:
        raise ValueError("expected original journal opening")
    anchor = digest(review)
    return Head(
        review_sha256=anchor,
        checkpoint=checkpoint,
        paid=0,
        passed=0,
        chain_sha256=hash_record(dict(review=anchor, genesis=checkpoint.sha256)),
    )


def _settle(
    config: budget.Config,
    review: Review,
    item: Assignment,
    head: Head,
    admission: Admission,
    reply: Reply,
    seen: set[str],
    last: int,
) -> tuple[Entry, Head]:
    request = admission.request
    reply = Reply.model_validate(reply.model_dump(), strict=True)
    if (
        reply.terms != review.terms
        or reply.binding_sha256 != digest(admission)
        or reply.request_sha256 in seen
        or not last <= reply.start_us < reply.end_us
        or reply.input_tokens != request.input_tokens
        or reply.output_tokens > request.max_output
        or reply.paid != config.price((reply.input_tokens, reply.output_tokens))
        or reply.paid > admission.checkpoint.reserved - head.checkpoint.reserved
    ):
        raise ValueError("provider identity, chronology, usage or price mismatch")
    seen.add(reply.request_sha256)
    snapshot, passed = _grade(item, reply)
    entry = Entry(
        admission=admission, reply_sha256=digest(reply), snapshot_sha256=snapshot, passed=passed
    )
    return entry, Head(
        review_sha256=head.review_sha256,
        checkpoint=admission.checkpoint,
        paid=head.paid + reply.paid,
        passed=head.passed + int(passed),
        chain_sha256=digest(entry),
    )


def rehearse(
    path: Path,
    config: budget.Config,
    review: Review,
    roster: Sequence[Assignment],
    fixture: Fixture,
    archive: Archive,
) -> Head:
    """One fresh synthetic batch. An interrupted journal can never re-enter this API."""
    roster = tuple(roster)
    journal = _check(path, config, review, roster)
    counts: Counter[str] = Counter()
    seen: set[str] = set()
    last = 0
    head = _genesis(review, journal.initialize())
    _ack(archive, head)
    for item in roster:
        if fixture.terms() != review.terms:
            raise ValueError("price or revision changed before reservation")
        counts[item.stage] += 1
        request = item.request(counts[item.stage])
        debit = journal.debit(head.checkpoint, request)
        admission = Admission(previous_sha256=head.chain_sha256, request=request, checkpoint=debit)
        binding = _ack(archive, admission)
        call = Call(
            binding_sha256=binding, input_tokens=request.input_tokens, max_output=request.max_output
        )
        reply = fixture.respond(call)
        if not isinstance(reply, Reply):
            raise ValueError("missing synthetic provider acknowledgement")
        entry, head = _settle(config, review, item, head, admission, reply, seen, last)
        _ack(archive, entry)
        last = reply.end_us
    journal.audit(head.checkpoint)
    _ack(archive, head)
    return head


def reconcile(
    path: Path,
    config: budget.Config,
    review: Review,
    roster: Sequence[Assignment],
    events: Iterable[Event],
    replies: Iterable[Reply],
    expected_head_sha256: str,
) -> Head:
    """Rebuild all debits and grades from independent, authenticated private archives."""
    roster = tuple(roster)
    journal = _check(path, config, review, roster)
    transcript = iter(events)
    opening = next(transcript, None)
    if not isinstance(opening, Head):
        raise ValueError("missing rehearsal opening")
    head = _genesis(review, opening.checkpoint)
    if digest(opening) != digest(head):
        raise ValueError("invalid rehearsal opening")
    counts: Counter[str] = Counter()
    seen: set[str] = set()
    last = 0
    for item, reply in zip(roster, replies, strict=True):
        counts[item.stage] += 1
        request = item.request(counts[item.stage])
        # Reconstruct each journal commitment independently of the logged admission.
        caps = budget.CAPS[config.profile][0 if item.stage == "generated" else 1]
        reserved = head.checkpoint.reserved + config.price(caps)
        checkpoint = meter.Checkpoint(
            sequence=head.checkpoint.sequence + 1,
            reserved=reserved,
            sha256=hash_record(
                dict(
                    previous=head.checkpoint.sha256, request=request.model_dump(), reserved=reserved
                )
            ),
        )
        admission = Admission(
            previous_sha256=head.chain_sha256, request=request, checkpoint=checkpoint
        )
        prior = next(transcript, None)
        if not isinstance(prior, Admission) or digest(prior) != digest(admission):
            raise ValueError("missing or changed reservation")
        expected, head = _settle(config, review, item, head, admission, reply, seen, last)
        observed = next(transcript, None)
        if not isinstance(observed, Entry) or digest(observed) != digest(expected):
            raise ValueError("archive entry mismatch")
        last = reply.end_us
    closing = next(transcript, None)
    if (
        not isinstance(closing, Head)
        or any(True for _ in transcript)
        or digest(head) != digest(closing)
        or digest(head) != expected_head_sha256
        or journal.audit(head.checkpoint) != dict(counts)
    ):
        raise ValueError("rehearsal checkpoint mismatch")
    return head
