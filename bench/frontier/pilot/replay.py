"""Replay the frozen hybrid policy across an entire private pilot from genesis.

Companion to bench.frontier.shadow, never a launch, recovery or authorization path.
See README.md for the additional scheduler commitments required before discovery.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from arci.change_manifest import ManifestCheck, verify_manifest
from arci.hashing import hash_bytes, hash_record
from arci.importers import loads_json
from arci.launch_ledger import POLICY, check_windows
from arci.outcomes import read_outcome_rows
from arci.schema import Verdict
from arci.suite_schedule import arm_order
from bench import ledger_study
from bench.frontier import online, shadow
from bench.frontier.shadow_workload import Slot, roster
from bench.ledger_policy import CODES
from bench.sparse_arrays import Design

# Registration identifies this particular research policy, including its
# dependencies. Its existence says nothing about eligibility to run or ship.
REFERENCE = "13f0d885f64b814c33bacb5f88b1760cf10181e2a6dfe39edaef2f4d853b5d4f"


def _read(path: Path) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise ValueError("missing or redirected input")
    return path.read_bytes()


def check_reference() -> None:
    """Check the frozen implementation without invoking the numerical simulator."""
    here = Path(__file__).resolve().parent.parent
    pin = REFERENCE
    for base, path in (
        (here, here / "evidence" / "selection_lock.json"),
        (here.parent.parent, here.parent / "low_registration.json"),
    ):
        doc = loads_json(_read(path).decode())
        protocol = doc["protocol"]
        if doc["registration"] != pin or ledger_study.digest(protocol) != pin:
            raise ValueError("changed policy registration")
        if pin == REFERENCE:
            if ledger_study.encode(protocol["policy"]) != ledger_study.encode(
                online.CANDIDATE._asdict()
            ):
                raise ValueError("changed controller parameters")
            pin = protocol["parent"]
        for name, digest in protocol["inputs"].items():
            raw = _read(base / name)
            if not name.endswith(".bin"):
                raw = raw.replace(b"\r\n", b"\n")
            if hash_bytes(raw) != digest:
                raise ValueError("changed reference input")


@dataclass(frozen=True)
class State:
    """State immediately after 'completed' admissions, oldest observation first."""

    registration_sha256: str
    previous_receipt_sha256: str
    completed: int = 0
    credit: int = 0
    quiet: tuple[bool, ...] = ()
    stable: tuple[bool, ...] = ()

    def digest(self) -> str:
        return hash_record({"protocol": "frontier-history/1", **vars(self)})

    def route(self) -> online.Route:
        return online.route(
            self.quiet, stable=self.stable, required=online.CANDIDATE.stable_required
        )


def _observations(
    manifest: ManifestCheck, entry: shadow.Entry, tasks: list[str], order: list[list[str]]
) -> list[online.Row]:
    """Use exactly the verified discovery and paid pairs, preserving task identity."""
    rounds = (entry.receipt.attempts - 1) // 2
    expected = {f"round-{i:03d}/decision.json" for i in range(1, rounds + 1)}
    launches = ["baseline", *(arm for pair in order[:rounds] for arm in pair)]
    if launches != [d.arm for d in entry.dispatches]:
        raise ValueError("dispatches differ from registered order")
    rows: list[online.Row] = []
    for i in range(rounds + 1):
        directory = f"round-{i:03d}" if i else "discovery"
        values: dict[str, dict[str, int]] = {}
        for arm in ("baseline", "candidate"):
            if not i and arm == "candidate":
                continue
            name = f"{directory}/{arm}"
            path = name + ".snapshot.jsonl"
            expected.update((path, name + ".exit"))
            if manifest.evidence[name + ".exit"] not in (b"0\n", b"1\n"):
                raise ValueError("failed launch")
            parsed = read_outcome_rows(
                manifest.evidence[path].decode(),
                fmt="jsonl",
                path=path,
                arm=arm,
                position=i,
                tasks=frozenset(tasks),
            )
            if (
                parsed.rounds != (i,)
                or sorted(r.task_id for r in parsed.rows) != tasks
                or any(r.outcome == "error" for r in parsed.rows)
            ):
                raise ValueError("incomplete or errored launch")
            values[arm] = {r.task_id: int(r.outcome == "pass") for r in parsed.rows}
        if i:
            rows.append([(values["baseline"][t], values["candidate"][t]) for t in tasks])
    observed = {k for k in manifest.evidence if k.startswith(("round-", "discovery/"))}
    if observed != expected:
        raise ValueError("interrupted or extra round evidence")
    return rows


def _step(
    root: Path, config: shadow.Config, before: State, slot: Slot, entry: shadow.Entry
) -> State:
    r = entry.receipt
    seq = before.completed + 1
    shadow.check_receipt(
        entry, slot, config.stream, seq, before.previous_receipt_sha256, before.credit
    )
    route = before.route()
    manifest = verify_manifest(root / slot.campaign_id, expected_sha256=r.manifest_sha256)
    plan = loads_json(manifest.evidence["plan.json"].decode())
    tasks = sorted(t.identifier for t in slot.tasks())
    rule = manifest.evidence["rule.sha256"].decode().strip()
    order: list[list[str]] = [list(arm_order(rule, 0, i)) for i in range(1, 21)]
    if (
        manifest.verdict_line != f"VERDICT: {r.verdict} (exit {entry.exit_code})"
        or plan["rule"] != "low-disagreement"
        or plan["policy_sha256"] != REFERENCE
        or plan["opening_state_sha256"] != before.digest()
        or plan["previous_receipt_sha256"] != before.previous_receipt_sha256
        or plan["route"] != route
        or type(plan["opening_credit"]) is not int
        or plan["opening_credit"] != before.credit
        or type(plan["max_rounds"]) is not int
        or plan["max_rounds"] != 20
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
    design = Design(slot.family, slot.n, slot.points)
    # The original deadline is essential. Feeding the paid length as the cap
    # would change earlier bets and could turn a truncated trace into a decision.
    result = online.run(design, rows, (r.limit - 1) // 2, route)
    if result.launches != r.attempts or result.code != CODES[Verdict(r.verdict)]:
        raise ValueError("scalar stop or verdict mismatch")
    quiet = online.observable(design, rows[:2])
    stable = quiet and all(a == c for (a, _), (c, _) in zip(rows[0], rows[1], strict=True))
    return State(
        before.registration_sha256,
        r.sha256,
        seq,
        r.balance,
        (*before.quiet[-15:], quiet),
        (*before.stable[-55:], stable),
    )


def replay(
    config: shadow.Config,
    index_path: Path,
    *,
    registration_sha256: str,
    index_sha256: str,
    closing_state_sha256: str,
    shadow_checkpoint_sha256: str | None = None,
) -> tuple[State, ...]:
    """Return genesis and each closing state only after all evidence checks succeed."""
    check_reference()
    raw = _read(index_path)
    if hash_bytes(raw) != index_sha256:
        raise ValueError("archive digest mismatch")
    index = shadow.Archive.model_validate(loads_json(raw.decode()), strict=True)
    n = 64 if shadow_checkpoint_sha256 is None else 80
    if (
        config.policy_sha256 != REFERENCE
        or shadow.quote(config).registration_sha256 != registration_sha256
        or index.registration_sha256 != registration_sha256
        or len(index.entries) != n
        or (n == 80 and index.checkpoint(64) != shadow_checkpoint_sha256)
    ):
        raise ValueError("wrong pilot registration or checkpoint")
    genesis = hash_record(dict(stream=config.stream, policy=POLICY))
    states = [State(registration_sha256, genesis)]
    seen: set[str] = set()
    journals: set[str] = set()
    for slot, entry in zip(roster(config.seed)[:n], index.entries, strict=True):
        provider = config.providers[slot.family]
        shadow.check_metering(entry, slot.n, provider, config.prices[provider], journals)
        if entry.receipt.manifest_sha256 in seen:
            raise ValueError("repeated campaign")
        seen.add(entry.receipt.manifest_sha256)
        states.append(_step(index_path.parent, config, states[-1], slot, entry))
    check_windows(e.receipt.charged for e in index.entries)
    if (
        states[-1].previous_receipt_sha256 != index.head_sha256
        or states[-1].digest() != closing_state_sha256
    ):
        raise ValueError("closing state mismatch")
    return tuple(states)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("config", type=Path)
    parser.add_argument("index", type=Path)
    parser.add_argument("--registration-sha256", required=True)
    parser.add_argument("--index-sha256", required=True)
    parser.add_argument("--closing-state-sha256", required=True)
    parser.add_argument("--shadow-checkpoint-sha256")
    args = parser.parse_args(argv)
    try:
        config = shadow.Config.model_validate(loads_json(_read(args.config).decode()), strict=True)
        states = replay(
            config,
            args.index,
            registration_sha256=args.registration_sha256,
            index_sha256=args.index_sha256,
            closing_state_sha256=args.closing_state_sha256,
            shadow_checkpoint_sha256=args.shadow_checkpoint_sha256,
        )
    except Exception:
        # Even a parser exception can contain private commands, task IDs or paths.
        print("Invalid or incomplete private history.")
        return 3
    print(
        json.dumps(
            dict(
                campaigns=len(states) - 1,
                routes=Counter(s.route() for s in states[:-1]),
                closing_state_sha256=states[-1].digest(),
                dispatch_authorized=False,
                release_authorized=False,
            ),
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
