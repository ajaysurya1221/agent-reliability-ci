"""Disposable 64 + 16 synthetic stream through #99 commands and #98 scalar replay.

Run from the research checkout on POSIX. The wheel interpreter runs with -I
against its own installation. No approval, candidate score or live enrollment
is produced. The fixed one-token dispatch counts are test data only.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from arci.hashing import canonical_json, hash_bytes, hash_record
from arci.launch_ledger import POLICY, check_windows, limit
from bench.frontier import shadow
from bench.frontier.shadow_workload import FAMILIES, Slot, roster
from bench.v4 import budget
from bench.v4.internal_rehearsal import generated_wheel as worker
from bench.v4.pilot import locks, replay

# Use the reviewed single-campaign verifier. Full admission requires real evidence.
from bench.v4.pilot.replay import _step  # pyright: ignore[reportPrivateUsage]

DOMAIN = worker.DOMAIN
FLAGS = dict(
    qualified=False,
    live_authorized=False,
    eligible_for_ci=False,
    dispatch_authorized=False,
    release_authorized=False,
)


def _write(path: Path, data: object) -> str:
    raw = canonical_json(data)
    with path.open("xb") as f:
        f.write(raw)
    return hash_bytes(raw)


def configuration(stream: str, python: Path, root: Path) -> shadow.Config:
    baseline, candidate, control = worker.templates(python, root)
    return shadow.Config(
        seed=worker.SEED,
        stream=stream,
        policy_sha256=hash_record(dict(domain=DOMAIN, synthetic_policy="gate-5")),
        runner_sha256=hash_bytes(worker.AGENT.read_bytes()),
        baseline_sha256=hash_bytes(baseline.encode()),
        candidate_sha256=hash_bytes(candidate.encode()),
        control_sha256=hash_bytes(control.encode()),
        providers=dict.fromkeys(FAMILIES, "openai"),
        prices={
            "openai": shadow.Price(
                balance=40_000_000,
                input_per_million=125_000,
                output_per_million=500_000,
                per_request_fees=0,
                max_input=256,
                max_output=48,
                max_requests_per_task=1,
            )
        },
    )


def funds() -> budget.Config:
    return budget.Config(
        profile="compact",
        openai_available=40_000_000,
        prior_spend=0,
        input_per_million=125_000,
        output_per_million=500_000,
        per_request_fee=0,
        fixed_fees=0,
        tax_bps=0,
        evidence_sha256=hash_record(dict(domain=DOMAIN, simulated=True)),
    )


def opening(slot: Slot, before: replay.State, enrollment: dict[str, str]) -> dict[str, object]:
    """Independently derive the complete pre-discovery admission from the preceding receipt."""
    previous = before.previous_receipt_sha256
    return dict(
        admission=dict(
            enrollment=enrollment,
            completed=before.completed,
            opening_credit=before.credit,
            previous_receipt_sha256=previous,
            campaign_sha256=hash_record(dict(campaign_id=slot.campaign_id)),
            quiet=before.quiet,
            stable=before.stable,
        ),
        deadline=(limit(before.credit) - 1) // 2,
        route=before.route(),
        opening_state_sha256=before.digest(),
        previous_receipt_sha256=previous,
        opening_credit=before.credit,
        quote_sha256=enrollment["quote_sha256"],
        policy_sha256=enrollment["policy_sha256"],
    )


def check_opening(plan: dict[str, Any], expected: dict[str, object]) -> None:
    if canonical_json({k: plan.get(k) for k in expected}) != canonical_json(expected):
        raise ValueError("sealed admission differs from pre-discovery opening")


def job(slot: Slot, sequence: int, expected: dict[str, object]) -> bytes:
    """The synthetic agent gets prompts and its local grader receives only answer hashes."""
    faults = 0
    if sequence > 10 and not slot.control:
        if sequence % 3 == 0:
            faults = slot.n // 4
        elif sequence % 7 == 0:
            faults = slot.n * slot.points // 100
    tasks = [
        (t.identifier, t.prompt, t.sandbox, hash_record(t.expected))
        for t in sorted(slot.tasks(), key=lambda task: task.identifier)
    ]
    return canonical_json(
        dict(
            domain=DOMAIN,
            sequence=sequence,
            tasks=tasks,
            opening=hash_record(expected),
            faults=faults,
        )
    )


def dispatches(
    root: Path, slot: Slot, sequence: int, attempts: int, source: bytes
) -> list[shadow.Dispatch]:
    """Bind real child process events to discovery and every observed paid arm."""
    records = (root / f"calls-{sequence}.jsonl").read_bytes().splitlines()
    if not 3 <= len(records) == attempts <= 41:
        raise ValueError("incomplete launch journal")
    data = json.loads(source)
    out: list[shadow.Dispatch] = []
    for i, record in enumerate(records):
        number = (i + 1) // 2
        folder = "discovery" if not number else f"round-{number:03d}"
        event = json.loads(record)
        arm = event[1]
        if arm not in ("baseline", "candidate") or (not number and arm != "baseline"):
            raise ValueError("invalid launch journal arm")
        snapshot = (root / slot.campaign_id / folder / f"{arm}.snapshot.jsonl").read_bytes()
        if canonical_json(event) != canonical_json(
            [hash_bytes(source), arm, number, hash_bytes(snapshot)]
        ):
            raise ValueError("dispatch does not match launch journal")
        # Independent truth table for the deterministic fixtures.
        failures = 0 if arm == "baseline" else data["faults"]
        rows = b"".join(
            canonical_json(dict(task_id=t[0], outcome="fail" if j < failures else "pass")) + b"\n"
            for j, t in enumerate(data["tasks"])
        )
        if rows != snapshot:
            raise ValueError("incorrect synthetic response or grade")
        out.append(
            shadow.Dispatch(
                arm=arm,
                provider="openai",
                requests=slot.n,
                input_tokens=slot.n,
                output_tokens=0,
                paid=0,
                journal_sha256=hash_bytes(record),
            )
        )
    return out


@dataclass(frozen=True)
class Checkpoint:
    archive: str
    state: str


def check_prefix(index: shadow.Archive, before: Checkpoint | None) -> None:
    n = 80 if before else 64
    if len(index.entries) != n or (before and index.checkpoint(64) != before.archive):
        raise ValueError("incomplete or changed 64-campaign prefix")


def _read(proc: subprocess.Popen[str]) -> dict[str, Any]:
    if proc.stdout is None or not (raw := proc.stdout.readline()):
        raise ValueError("wheel worker stopped before checkpoint")
    return json.loads(raw)


def _send(proc: subprocess.Popen[str], text: str) -> None:
    if proc.stdin is None:
        raise ValueError("missing wheel channel")
    print(text, file=proc.stdin, flush=True)


def audit(
    root: Path,
    config: shadow.Config,
    enrollment: dict[str, str],
    index: shadow.Archive,
    pins: replay.Pins,
    before: Checkpoint | None,
) -> Checkpoint:
    check_prefix(index, before)
    n = len(index.entries)
    review = root / "internal.json"
    archive = root / f"index{n}.json"
    # The actual admission gate must reject the internal marker and absent study.
    try:
        replay.replay(config, funds(), review, archive, pins, evidence=root)
    except ValueError:
        pass
    else:
        raise ValueError("research pilot accepted an internal marker")
    try:
        locks.check(root, policy_sha256=config.policy_sha256, report_sha256=pins.review_sha256)
    except ValueError:
        pass
    else:
        raise ValueError("nonexistent confirmation was accepted")
    if (
        index.registration_sha256 != pins.registration_sha256
        or index.review_sha256 != pins.review_sha256
        or hash_bytes(archive.read_bytes()) != pins.index_sha256
        or archive.read_bytes() != canonical_json(index.model_dump())
    ):
        raise ValueError("checkpoint archive changed")
    state = replay.State(
        index.registration_sha256, hash_record(dict(stream=config.stream, policy=POLICY))
    )
    last = None
    for i, (slot, entry) in enumerate(zip(roster(config.seed)[:n], index.entries, strict=True), 1):
        expected = opening(slot, state, enrollment)
        if (root / f"opening-{i}.json").read_bytes() != canonical_json(expected):
            raise ValueError("previously registered opening changed")
        check_opening(json.loads((root / slot.campaign_id / "plan.json").read_bytes()), expected)
        calls = dispatches(root, slot, i, entry.receipt.attempts, job(slot, i, expected))
        if entry.dispatches != calls:
            raise ValueError("changed dispatches")
        state, when = _step(root, config, pins, state, slot, entry)
        if last is not None and when <= last:
            raise ValueError("nonchronological history")
        last = when
        if before and i == 64 and state.digest() != before.state:
            raise ValueError("changed closing state at 64")
    if (
        state.previous_receipt_sha256 != index.head_sha256
        or state.digest() != pins.closing_state_sha256
    ):
        raise ValueError("unverified closing state")
    return Checkpoint(index.checkpoint(n), state.digest())


def _exercise(root: Path, python: Path, proc: subprocess.Popen[str]) -> dict[str, object]:
    stream = str(_read(proc)["stream"])
    config = configuration(stream, python, root)
    quote = budget.quote(funds())
    forecast = shadow.quote(config)
    if quote["passed"] is not True or any(forecast.shortfall.values()):
        raise ValueError("invalid synthetic budget")
    registration = forecast.registration_sha256
    _write(root / "config.json", config.model_dump())
    enrollment = dict(
        protocol="arci-low-shadow/1",
        stream=stream,
        registration_sha256=registration,
        policy_sha256=config.policy_sha256,
        quote_sha256=str(quote["sha256"]),
        tables_sha256=worker.TABLES,
    )
    _write(root / "pins.json", enrollment)
    marker = _write(root / "internal.json", dict(domain=DOMAIN, **FLAGS))
    _send(proc, "init")
    state = replay.State(registration, hash_record(dict(stream=stream, policy=POLICY)))
    entries: list[shadow.Entry] = []
    routes: Counter[str] = Counter()
    first = None
    checkpoints: list[int] = []
    for i, slot in enumerate(roster(config.seed), 1):
        routes[state.route()] += 1
        expected = opening(slot, state, enrollment)
        _write(root / f"opening-{i}.json", expected)
        source = job(slot, i, expected)
        (root / "current.json").write_bytes(source)
        _send(proc, f"run {i}")
        result = _read(proc)
        receipt = shadow.Receipt.model_validate(result["receipt"], strict=True)
        check_opening(json.loads((root / slot.campaign_id / "plan.json").read_bytes()), expected)
        events = dispatches(root, slot, i, receipt.attempts, source)
        entry = shadow.Entry(receipt=receipt, exit_code=result["exit_code"], dispatches=events)
        entries.append(entry)
        pins = replay.Pins(
            registration_sha256=registration,
            quote_sha256=enrollment["quote_sha256"],
            review_sha256=marker,
            index_sha256=hash_record(entry.model_dump()),
            closing_state_sha256=state.digest(),
        )
        state, _ = _step(root, config, pins, state, slot, entry)
        if i not in (64, 80):
            continue
        index = shadow.Archive(
            registration_sha256=registration,
            review_sha256=marker,
            head_sha256=state.previous_receipt_sha256,
            entries=list(entries),
        )
        digest = _write(root / f"index{i}.json", index.model_dump())
        pins = pins.model_copy(
            update=dict(
                index_sha256=digest,
                closing_state_sha256=state.digest(),
                shadow_checkpoint_sha256=first.archive if first else None,
                shadow_state_sha256=first.state if first else None,
            )
        )
        _send(proc, digest)
        response = _read(proc)
        checkpoint = audit(root, config, enrollment, index, pins, first)
        closing = response["ledger"]
        if (
            response["checkpoint"] != checkpoint.archive
            or closing["halted"] is not False
            or closing["count"] != i
            or closing["balance"] != state.credit
            or closing["head_sha256"] != state.previous_receipt_sha256
            or closing["history_sha256"]
            != hash_record(
                dict(quiet=state.quiet, stable=state.stable, head=state.previous_receipt_sha256)
            )
        ):
            raise ValueError("ledger differs from scalar replay")
        if i == 64:
            first = checkpoint
        checkpoints.append(i)
    if checkpoints != [64, 80] or set(routes) != {"local", "prior", "direct"}:
        raise ValueError("insufficient generated rehearsal coverage")
    charges = [entry.receipt.charged for entry in entries]
    return dict(
        domain=DOMAIN,
        checkpoints=checkpoints,
        launches=sum(charges),
        campaigns=len(entries),
        max_excess=check_windows(charges),
        routes=dict(routes),
        provider_calls=0,
        paid=0,
        **FLAGS,
    )


def run(python: Path, wheel: Path | None = None) -> dict[str, object]:
    if os.name != "posix" or not python.is_absolute():
        raise ValueError("absolute POSIX wheel interpreter required")
    cmd = [str(python), "-IB", str(Path(worker.__file__).resolve())]
    if wheel is not None:
        cmd.append(str(wheel.resolve(strict=True)))
    with tempfile.TemporaryDirectory(prefix="arci-internal-") as folder:
        root = Path(folder).resolve()
        with subprocess.Popen(
            cmd,
            cwd=root,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf8",
            env={"PATH": os.defpath},
        ) as proc:
            try:
                report = _exercise(root, python, proc)
                if proc.wait(timeout=30) != 0:
                    raise ValueError("wheel worker failed")
                return report
            finally:
                if proc.poll() is None:
                    proc.kill()


def main() -> None:
    p = argparse.ArgumentParser(allow_abbrev=False, description=__doc__)
    p.add_argument("--wheel-python", type=Path, required=True)
    p.add_argument("--wheel", type=Path)
    args = p.parse_args()
    print(canonical_json(run(args.wheel_python, args.wheel)).decode())


if __name__ == "__main__":
    main()
