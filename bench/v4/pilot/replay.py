"""Replay an independently archived Bellman-5 generated shadow from an empty bank.

No dispatcher, continuation, qualification or release capability. See README.md.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from fractions import Fraction
from pathlib import Path

from arci.change_manifest import ManifestCheck, verify_manifest
from arci.hashing import hash_bytes, hash_record
from arci.importers import loads_json
from arci.launch_ledger import POLICY, check_windows
from arci.schema import Model, Sha256, Verdict
from arci.suite_schedule import arm_order
from bench.frontier import online, shadow

# Reuse the digest-pinned pilot parser. The old module has no public parser API.
from bench.frontier.pilot.replay import _observations  # pyright: ignore[reportPrivateUsage]
from bench.frontier.shadow_workload import Slot, roster
from bench.ledger_policy import CODES
from bench.sparse_arrays import Design
from bench.v4 import budget, control, coordinator, scalar
from bench.v4.pilot import locks


class Pins(Model, strict=True):
    """External scheduler commitments. The final replay needs both earlier pins."""

    registration_sha256: Sha256
    quote_sha256: Sha256
    review_sha256: Sha256
    index_sha256: Sha256
    closing_state_sha256: Sha256
    shadow_checkpoint_sha256: Sha256 | None = None
    shadow_state_sha256: Sha256 | None = None


@dataclass(frozen=True)
class State:
    registration_sha256: str
    previous_receipt_sha256: str
    completed: int = 0
    credit: int = 0
    quiet: tuple[bool, ...] = ()
    stable: tuple[bool, ...] = ()

    def digest(self) -> str:
        return hash_record({"protocol": "arci-v4-bellman-5-history/1", **vars(self)})

    def route(self) -> online.Route:
        return online.route(self.quiet, stable=self.stable, required=5)


def _funds(config: shadow.Config, funds: budget.Config, pins: Pins) -> int:
    quote = budget.quote(funds)
    forecast = shadow.quote(config)
    inputs, outputs = budget.CAPS[funds.profile][0]
    expected = shadow.Price(
        balance=funds.openai_available,
        input_per_million=funds.input_per_million,
        output_per_million=funds.output_per_million,
        per_request_fees=funds.per_request_fee,
        max_input=inputs,
        max_output=outputs,
        max_requests_per_task=1,
    )
    if (
        quote["passed"] is not True
        or quote["sha256"] != pins.quote_sha256
        or config.prices != {"openai": expected}
        or any(forecast.shortfall.values())
        or forecast.registration_sha256 != pins.registration_sha256
    ):
        raise ValueError("unfunded or changed generated pilot")
    return forecast.reserved["openai"]


def _decisions(manifest: ManifestCheck, entry: shadow.Entry) -> None:
    """Basic prefix consistency. Production verified_report must also check full seals."""
    receipt = entry.receipt
    rounds = (receipt.attempts - 1) // 2
    for t in range(1, rounds + 1):
        record = loads_json(manifest.evidence[f"round-{t:03d}/decision.json"].decode())
        if (
            type(record["last_round_evaluated"]) is not int
            or record["last_round_evaluated"] != t
            or record["verdict"] != (receipt.verdict if t == rounds else "INCONCLUSIVE")
            or type(record["exit_code"]) is not int
            or record["exit_code"] != (entry.exit_code if t == rounds else 2)
        ):
            raise ValueError("inconsistent round decision")
    reasons = {"crossing"}
    if receipt.verdict == "INCONCLUSIVE":
        reasons = {"futility", "conflict", "monitor"}
        if receipt.attempts == receipt.limit:
            reasons.update({"cap"} if rounds == 20 else {"budget", "stopped by budget"})
    if manifest.stop_reason not in reasons:
        raise ValueError("unrecognized or inconsistent stop reason")


def _step(
    root: Path,
    config: shadow.Config,
    pins: Pins,
    before: State,
    slot: Slot,
    entry: shadow.Entry,
) -> tuple[State, datetime]:
    r = entry.receipt
    seq = before.completed + 1
    shadow.check_receipt(
        entry, slot, config.stream, seq, before.previous_receipt_sha256, before.credit
    )
    path = before.route()
    manifest = verify_manifest(root / slot.campaign_id, expected_sha256=r.manifest_sha256)
    plan = loads_json(manifest.evidence["plan.json"].decode())
    provenance = loads_json(manifest.evidence["provenance.json"].decode())
    started = datetime.fromisoformat(provenance["started_at"])
    tasks = sorted(t.identifier for t in slot.tasks())
    rule = manifest.evidence["rule.sha256"].decode().strip()
    if not coordinator.hexadecimal(rule):
        raise ValueError("invalid rule digest")
    order: list[list[str]] = [list(arm_order(rule, 0, i)) for i in range(1, 21)]
    if (
        started.utcoffset() is None
        or manifest.verdict_line != f"VERDICT: {r.verdict} (exit {entry.exit_code})"
        or plan["rule"] != "low-disagreement"
        or plan["policy_sha256"] != config.policy_sha256
        or plan["quote_sha256"] != pins.quote_sha256
        or plan["opening_state_sha256"] != before.digest()
        or plan["previous_receipt_sha256"] != before.previous_receipt_sha256
        or plan["route"] != path
        or type(plan["opening_credit"]) is not int
        or plan["opening_credit"] != before.credit
        or type(plan["max_rounds"]) is not int
        or plan["max_rounds"] != 20
        or plan["budget"] != {"max_launches": str(r.limit)}
        or plan["format"] != "jsonl"
        or plan["cluster"] != "none"
        or type(plan["margin"]) is not str
        or Fraction(plan["margin"]) != Fraction(slot.points, 100)
        or plan["rule_sha256"] != rule
        or plan["arm_order"] != order
        or plan["tasks"] != tasks
        or hash_bytes(plan["baseline"].encode()) != config.baseline_sha256
        or hash_bytes(plan["candidate"].encode())
        != (config.control_sha256 if slot.control else config.candidate_sha256)
    ):
        raise ValueError("wrong opening state, route or plan")
    rows = _observations(manifest, entry, tasks, order)
    _decisions(manifest, entry)
    design = Design(slot.family, slot.n, slot.points)
    # The actual paid length may be shorter than the original decision horizon.
    # Substituting it for the horizon would change bets and hide truncated traces.
    result = scalar.run(design, rows, (r.limit - 1) // 2, path, control.OPTIONS["bellman"])
    if (
        result.launches != r.attempts
        or result.code != CODES[Verdict(r.verdict)]
        or result.settle(before.credit) != r.balance
    ):
        raise ValueError("Bellman-5 stop, verdict or settlement mismatch")
    bit = online.observable(design, rows[:2])
    stable = bit and all(a == c for (a, _), (c, _) in zip(rows[0], rows[1], strict=True))
    return State(
        before.registration_sha256,
        r.sha256,
        seq,
        r.balance,
        (*before.quiet[-15:], bit),
        (*before.stable[-55:], stable),
    ), started


def replay(
    config: shadow.Config,
    funds: budget.Config,
    review_path: Path,
    index_path: Path,
    pins: Pins,
    *,
    evidence: Path = coordinator.EVIDENCE,
) -> tuple[State, ...]:
    """Return genesis and verified closing states only on complete success."""
    pins = Pins.model_validate(pins.model_dump(), strict=True)
    config = shadow.Config.model_validate(config.model_dump(), strict=True)
    funds = budget.Config.model_validate(funds.model_dump(), strict=True)
    review = shadow.Review.model_validate(
        loads_json(locks.read(review_path, pins.review_sha256).decode()), strict=True
    )
    index = shadow.Archive.model_validate(
        loads_json(locks.read(index_path, pins.index_sha256).decode()), strict=True
    )
    n = 64 if pins.shadow_checkpoint_sha256 is None else 80
    if (
        index.registration_sha256 != pins.registration_sha256
        or review.registration_sha256 != pins.registration_sha256
        or index.review_sha256 != pins.review_sha256
        or len(index.entries) != n
        or (pins.shadow_state_sha256 is None) != (n == 64)
        or (n == 80 and index.checkpoint(64) != pins.shadow_checkpoint_sha256)
    ):
        raise ValueError("wrong review, pilot registration or checkpoint")
    reserve = _funds(config, funds, pins)
    locks.check(
        evidence,
        policy_sha256=config.policy_sha256,
        report_sha256=review.offline_qualification_sha256,
    )
    genesis = hash_record(dict(stream=config.stream, policy=POLICY))
    states = [State(pins.registration_sha256, genesis)]
    seen: set[str] = set()
    journals: set[str] = set()
    paid = 0
    last = None
    for slot, entry in zip(roster(config.seed)[:n], index.entries, strict=True):
        paid += shadow.check_metering(entry, slot.n, "openai", config.prices["openai"], journals)
        if paid > reserve or entry.receipt.manifest_sha256 in seen:
            raise ValueError("overspent or repeated campaign")
        seen.add(entry.receipt.manifest_sha256)
        state, when = _step(index_path.parent, config, pins, states[-1], slot, entry)
        if last is not None and when <= last:
            raise ValueError("reordered campaigns")
        if n == 80 and state.completed == 64 and state.digest() != pins.shadow_state_sha256:
            raise ValueError("changed shadow state")
        states.append(state)
        last = when
    check_windows(e.receipt.charged for e in index.entries)
    if (
        states[-1].previous_receipt_sha256 != index.head_sha256
        or states[-1].digest() != pins.closing_state_sha256
    ):
        raise ValueError("closing state mismatch")
    return tuple(states)


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for name in ("config", "funds", "review", "index"):
        p.add_argument(name, type=Path)
    p.add_argument("--evidence", type=Path, default=coordinator.EVIDENCE)
    for field in Pins.model_fields:
        p.add_argument(
            "--" + field.replace("_", "-"), required=Pins.model_fields[field].is_required()
        )
    args = p.parse_args(argv)
    try:
        config = shadow.Config.model_validate(
            loads_json(locks.read(args.config).decode()), strict=True
        )
        funds = budget.Config.model_validate(
            loads_json(locks.read(args.funds).decode()), strict=True
        )
        pins = Pins.model_validate({name: getattr(args, name) for name in Pins.model_fields})
        states = replay(config, funds, args.review, args.index, pins, evidence=args.evidence)
    except Exception:
        # Parser and validator exceptions may contain private identifiers and commands.
        print("Invalid or incomplete private Bellman-5 history.")
        return 3
    print(
        json.dumps(
            dict(
                campaigns=len(states) - 1,
                routes=Counter(s.route() for s in states[:-1]),
                closing_state_sha256=states[-1].digest(),
                qualified=False,
                dispatch_authorized=False,
                live_authorized=False,
                release_authorized=False,
            ),
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
