"""Read-only live pilot cost forecast and independent settlement audit. See SHADOW.md."""

from __future__ import annotations

import argparse
import json
import os
from collections import Counter
from collections.abc import Sequence
from datetime import datetime
from fractions import Fraction
from pathlib import Path
from typing import Literal

from pydantic import Field

from arci.change_manifest import verify_manifest
from arci.change_report import verified_report
from arci.hashing import hash_bytes, hash_record
from arci.importers import loads_json
from arci.launch_ledger import POLICY, advance, check_windows, limit
from arci.schema import EXIT_CODES, Model, Sha256, Verdict
from bench.frontier.shadow_workload import FAMILIES, Family, Slot, roster

Provider = Literal["openai", "anthropic", "typesafe"]


class Price(Model):
    """Integer micro-US dollars. Set limits to include reasoning and tool costs."""

    balance: int = Field(ge=0)
    input_per_million: int = Field(gt=0)
    output_per_million: int = Field(gt=0)
    per_request_fees: int = Field(ge=0)
    max_input: int = Field(gt=0)
    max_output: int = Field(gt=0)
    max_requests_per_task: int = Field(gt=0)

    def per_request(self) -> int:
        gross = self.max_input * self.input_per_million + self.max_output * self.output_per_million
        return (gross + 999_999) // 1_000_000 + self.per_request_fees


class Config(Model):
    seed: Sha256
    stream: Sha256
    policy_sha256: Sha256
    runner_sha256: Sha256
    baseline_sha256: Sha256
    candidate_sha256: Sha256
    control_sha256: Sha256
    providers: dict[Family, Provider]
    prices: dict[Provider, Price]


def max_task_runs(weights: Sequence[int]) -> int:
    """Worst-case bill for one provider over all possible ledger histories."""
    states = {0: 0}
    for weight in weights:
        following: dict[int, int] = {}
        for bank, spent in states.items():
            for charge in range(limit(bank) + 1):
                # Include interruptions (no savings) and clean completions.
                earned = charge >= 3 and charge % 2 == 1
                for earn in (False, True) if earned else (False,):
                    new = advance(bank, charge, earn=earn)
                    following[new] = max(following.get(new, 0), spent + weight * charge)
        states = following
    return max(states.values())


class Forecast(Model):
    registration_sha256: Sha256
    reserved: dict[Provider, int]
    shortfall: dict[Provider, int]


def quote(config: Config) -> Forecast:
    """Commit to fixtures, implementations, prices, caps, order and stream."""
    if (
        set(config.providers) != set(FAMILIES)
        or set(config.providers.values()) != set(config.prices)
        or config.candidate_sha256 in (config.baseline_sha256, config.control_sha256)
    ):
        raise ValueError("incomplete pilot configuration")
    jobs = roster(config.seed)
    reserve: dict[Provider, int] = {}
    for provider, price in config.prices.items():
        tasks = max_task_runs([s.n if config.providers[s.family] == provider else 0 for s in jobs])
        reserve[provider] = tasks * price.max_requests_per_task * price.per_request()
    return Forecast(
        registration_sha256=hash_record(
            dict(
                protocol="frontier-shadow/1",
                config=config.model_dump(),
                jobs=[s.commitment() for s in jobs],
                reserved=reserve,
            )
        ),
        reserved=reserve,
        shortfall={p: max(0, r - config.prices[p].balance) for p, r in reserve.items()},
    )


class Review(Model):
    """External pre-study attestation. A digest cannot authenticate the reviewer."""

    registration_sha256: Sha256
    offline_qualification_sha256: Sha256
    ledger_shadow_sha256: Sha256
    runner_rehearsal_sha256: Sha256
    independent_review: Literal["PASS"]


class Receipt(Model):
    """Exact #94 settled receipt fields, including the original digest."""

    stream: Sha256
    policy: Literal["arci-launch-ledger/1"]
    sequence: int
    campaign_sha256: Sha256
    opening: int
    limit: int
    attempts: int
    verdict: Literal["PASS", "BLOCK", "INCONCLUSIVE"]
    manifest_sha256: Sha256
    charged: int
    balance: int
    previous_sha256: Sha256
    sha256: Sha256


class Dispatch(Model):
    """One scheduler-observed launch, with metering from the provider proxy."""

    arm: Literal["baseline", "candidate"]
    provider: Provider
    requests: int = Field(gt=0)
    input_tokens: int = Field(gt=0)
    output_tokens: int = Field(ge=0)
    paid: int = Field(ge=0)
    journal_sha256: Sha256


class Entry(Model):
    receipt: Receipt
    exit_code: int
    dispatches: list[Dispatch]


class Archive(Model):
    """The independent scheduler's complete ordered private index."""

    registration_sha256: Sha256
    review_sha256: Sha256
    head_sha256: Sha256
    entries: list[Entry]

    def checkpoint(self, size: int) -> str:
        """Bind the complete prefix, including metering outside the ledger chain."""
        return hash_record(
            dict(
                registration_sha256=self.registration_sha256,
                review_sha256=self.review_sha256,
                head_sha256=self.entries[size - 1].receipt.sha256,
                entries=[e.model_dump() for e in self.entries[:size]],
            )
        )


def check_receipt(
    entry: Entry, slot: Slot, stream: str, sequence: int, head: str, bank: int
) -> None:
    r = entry.receipt
    if (
        r.sequence != sequence
        or r.stream != stream
        or r.policy != POLICY
        or r.previous_sha256 != head
        or r.opening != bank
        or r.limit != limit(bank)
        or r.campaign_sha256 != hash_record(dict(campaign_id=slot.campaign_id))
        or r.charged != r.attempts
        or r.attempts != len(entry.dispatches)
        or r.balance != advance(bank, r.attempts, earn=True)
        or r.sha256 != hash_record(r.model_dump(exclude={"sha256"}))
        or entry.exit_code != EXIT_CODES[Verdict(r.verdict)]
    ):
        raise ValueError("receipt diverged from ledger or scheduler")


def check_metering(
    entry: Entry, n: int, provider: Provider, price: Price, journals: set[str]
) -> int:
    spent = 0
    for d in entry.dispatches:
        if (
            d.provider != provider
            or d.journal_sha256 in journals
            or not n <= d.requests <= n * price.max_requests_per_task
            or d.input_tokens > d.requests * price.max_input
            or d.output_tokens > d.requests * price.max_output
            or d.paid > d.requests * price.per_request()
        ):
            raise ValueError("duplicate journal or out-of-plan provider usage")
        journals.add(d.journal_sha256)
        spent += d.paid
    return spent


def replay_campaign(root: Path, slot: Slot, config: Config, entry: Entry) -> datetime:
    r = entry.receipt
    directory = root / slot.campaign_id
    manifest = verify_manifest(directory, expected_sha256=r.manifest_sha256)
    plan = loads_json(manifest.evidence["plan.json"].decode())
    provenance = loads_json(manifest.evidence["provenance.json"].decode())
    when = datetime.fromisoformat(provenance["started_at"])
    report, _ = verified_report(directory, redact_task_ids=True)
    rounds = (r.attempts - 1) // 2
    commands = (
        config.baseline_sha256,
        config.control_sha256 if slot.control else config.candidate_sha256,
    )
    arms = ["baseline", *(a for pair in plan["arm_order"][:rounds] for a in pair)]
    if (
        when.utcoffset() is None
        or hash_bytes((directory / "manifest.json").read_bytes()) != r.manifest_sha256
        or manifest.verdict_line != f"VERDICT: {r.verdict} (exit {entry.exit_code})"
        or plan["rule"] != "low-disagreement"
        or plan["policy_sha256"] != config.policy_sha256
        or type(plan["opening_credit"]) is not int
        or plan["opening_credit"] != r.opening
        or tuple(hash_bytes(plan[k].encode()) for k in ("baseline", "candidate")) != commands
        or sorted(plan["tasks"]) != sorted(t.identifier for t in slot.tasks())
        or [d.arm for d in entry.dispatches] != arms
        or getattr(report, "rule", None) != plan["rule"]
        or getattr(report, "policy_sha256", None) != config.policy_sha256
        or report.cluster != "none"
        or report.margin is None
        or Fraction(report.margin) != Fraction(slot.points, 100)
        or report.cap != 20
        or report.verdict != r.verdict
        or report.exit_code != entry.exit_code
        or report.pairs != slot.n * rounds
        or report.rounds != rounds
        or len(report.history) != rounds
        or any(row.verdict != "INCONCLUSIVE" for row in report.history[:-1])
        or report.history[-1].verdict != r.verdict
        or report.budget is None
        or report.budget.launches != r.attempts
        or report.budget.caps != {"max_launches": str(r.limit)}
    ):
        raise ValueError("campaign replay differs from registration or receipt")
    return when


def _pinned(path: Path, digest: str) -> object:
    if path.is_symlink() or not path.is_file():
        raise ValueError("missing trusted input")
    raw = path.read_bytes()
    if hash_bytes(raw) != digest:
        raise ValueError("archive digest mismatch")
    return loads_json(raw.decode())


def audit(
    config: Config,
    review_path: Path,
    review_sha256: str,
    index_path: Path,
    index_sha256: str,
    *,
    shadow_checkpoint_sha256: str | None = None,
) -> dict[str, object]:
    """Recheck the complete prefix at both checkpoints. Never authorize dispatch."""
    review = Review.model_validate(_pinned(review_path, review_sha256), strict=True)
    index = Archive.model_validate(_pinned(index_path, index_sha256), strict=True)
    forecast = quote(config)
    count = 80 if shadow_checkpoint_sha256 is not None else 64
    if (
        any(forecast.shortfall.values())
        or review.registration_sha256 != forecast.registration_sha256
        or index.registration_sha256 != forecast.registration_sha256
        or index.review_sha256 != review_sha256
        or len(index.entries) != count
        or (count == 80 and index.checkpoint(64) != shadow_checkpoint_sha256)
    ):
        raise ValueError("unfunded, unqualified or incomplete pilot")
    if os.name != "posix":
        raise ValueError("campaign verification requires a trusted POSIX host")
    head = hash_record(dict(stream=config.stream, policy=POLICY))
    balance = 0
    seen: set[str] = set()
    journals: set[str] = set()
    paid: Counter[Provider] = Counter()
    charges: list[int] = []
    last = None
    counts: Counter[str] = Counter()
    controls: Counter[str] = Counter()
    for i, (slot, entry) in enumerate(
        zip(roster(config.seed)[:count], index.entries, strict=True), 1
    ):
        r = entry.receipt
        check_receipt(entry, slot, config.stream, i, head, balance)
        provider = config.providers[slot.family]
        paid[provider] += check_metering(entry, slot.n, provider, config.prices[provider], journals)
        start = replay_campaign(index_path.parent, slot, config, entry)
        if (
            (last is not None and start <= last)
            or r.manifest_sha256 in seen
            or paid[provider] > forecast.reserved[provider]
        ):
            raise ValueError("changed, repeated, overspent or reordered campaign")
        last = start
        seen.add(r.manifest_sha256)
        head, balance = r.sha256, r.balance
        charges.append(r.charged)
        counts[r.verdict] += 1
        if slot.control:
            controls[r.verdict] += 1
    if head != index.head_sha256:
        raise ValueError("archived head differs from ledger")
    return dict(
        campaigns=count,
        launches=sum(charges),
        max_excess=check_windows(charges),
        paid=paid,
        verdicts=counts,
        control_verdicts=controls,
        head_sha256=head,
        checkpoint_sha256=index.checkpoint(count),
        release_authorized=False,
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("config", type=Path)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("quote")
    verify = actions.add_parser("audit", allow_abbrev=False)
    verify.add_argument("review", type=Path)
    verify.add_argument("index", type=Path)
    verify.add_argument("--review-sha256", required=True)
    verify.add_argument("--index-sha256", required=True)
    verify.add_argument("--shadow-checkpoint-sha256")
    args = parser.parse_args(argv)
    try:
        config = Config.model_validate(
            loads_json(args.config.read_text(encoding="utf8")), strict=True
        )
        if args.action == "quote":
            forecast = quote(config)
            print(
                json.dumps(dict(**forecast.model_dump(), dispatch_authorized=False), sort_keys=True)
            )
            return 4 if any(forecast.shortfall.values()) else 0
        result = audit(
            config,
            args.review,
            args.review_sha256,
            args.index,
            args.index_sha256,
            shadow_checkpoint_sha256=args.shadow_checkpoint_sha256,
        )
        print(json.dumps(result, sort_keys=True))
        return 0
    except (
        OSError,
        ValueError,
        TypeError,
        LookupError,
        AttributeError,
        ArithmeticError,
        RecursionError,
    ):
        print("Invalid or unqualified pilot evidence.")
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
