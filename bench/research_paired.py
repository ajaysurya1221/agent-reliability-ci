"""Experimental paired execution and integrity-only offline verification."""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path
from typing import NoReturn, TypeVar

from pydantic import TypeAdapter

from arci.change_tuned import parse_margin
from arci.hashing import canonical_json, hash_record
from arci.paired_change_journal import Intent, Journal, Receipt, replay, wave_name
from arci.paired_change_launch import Commands, launch_round, parse_command, require_posix
from arci.paired_change_records import (
    HORIZON,
    SCOPE,
    Assignments,
    Decision,
    Design,
    Evidence,
    OperationalStatus,
    PairedRule,
    Registration,
    Round,
    operational_status,
)
from arci.schema import Sealed

MAX_BYTES = 1_048_576
Record = TypeVar("Record", bound=Sealed)


def _read(path: Path) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise ValueError("expected regular file")
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("file too large")
    return data


def _encode(record: Sealed) -> bytes:
    return canonical_json(record.model_dump(mode="json")) + b"\n"


def _load(path: Path, cls: type[Record]) -> Record:
    raw = _read(path)
    record = cls.model_validate_json(raw, strict=True)
    if raw != _encode(record) or not record.validate_seal():
        raise ValueError("invalid record encoding or seal")
    return record


def _publish(path: Path, record: Sealed) -> None:
    temp = path.with_suffix(".pending")
    with temp.open("xb") as stream:
        stream.write(_encode(record))
        stream.flush()
        os.fsync(stream.fileno())
    # Never overwrite an existing record, including a dangling link.
    os.link(temp, path)
    temp.unlink()
    if os.name == "posix":
        descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)


def _round_name(number: int) -> str:
    return f"round-{number:02}.json"


def verify(directory: Path, expected_registration: str | None = None) -> Decision:
    return verify_with_health(directory, expected_registration)[0]


def verify_with_health(
    directory: Path, expected_registration: str | None = None
) -> tuple[Decision, OperationalStatus]:
    """Validate the whole inventory, regenerate the policy, replay to the first stop."""
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("expected campaign directory")
    registration = _load(directory / "registration.json", Registration)
    if expected_registration is not None and registration.record_sha256 != expected_registration:
        raise ValueError("unexpected registration")
    saved = _load(directory / "decision.json", Decision)
    names = [_round_name(i + 1) for i in range(len(saved.history))]
    design = registration.design
    expected = {"registration.json", "decision.json", *names}
    if design.journaled:
        for number in range(1, len(names) + 1):
            for first in range(0, design.tasks, design.pairs_per_wave):
                expected.add(wave_name(number, first, "intent"))
                expected.add(wave_name(number, first, "receipt"))
    if {p.name for p in directory.iterdir()} != expected:
        raise ValueError("unexpected, missing or extra evidence")
    evidence = Evidence(registration, saved.reveal)
    last_end = 0
    rounds: list[Round] = []
    for name in names:
        record = _load(directory / name, Round)
        rounds.append(record)
        link = None
        if design.journaled:
            link, last_end = replay(
                design,
                record,
                evidence.previous,
                last_end,
                lambda p: _load(directory / p, Intent),
                lambda p: _load(directory / p, Receipt),
            )
        evidence.add(record, verified_journal=link)
    actual = evidence.decision()
    if actual != saved:
        raise ValueError("decision differs from replay")
    return actual, operational_status(actual, rounds)


def _inventory(path: Path) -> tuple[str, ...]:
    tasks = TypeAdapter(tuple[str, ...]).validate_json(_read(path), strict=True)
    if (
        len(tasks) not in (100, 200)
        or len(set(tasks)) != len(tasks)
        or not all(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", t) for t in tasks)
    ):
        raise ValueError("expected 100 or 200 unique task identifiers")
    return tuple(sorted(tasks))


def register(
    commands: Commands,
    *,
    rule: PairedRule,
    margin: str,
    baseline_reference: str,
    max_launches: int,
    pairs_per_wave: int,
    window_ms: int,
    timeout_ms: int,
    max_skew_ms: int,
) -> tuple[Registration, Assignments]:
    if not re.fullmatch(r"(?:\d{1,8}/[1-9]\d{0,7}|(?:0|1)?\.\d{1,8}|1)", baseline_reference):
        raise ValueError("expected a baseline pass rate")
    reference = Fraction(baseline_reference)
    points = Fraction(parse_margin(margin)) * 100
    if points not in (2, 3):
        raise ValueError("expected .02 or .03")
    design = Design(
        schema_version="arci-paired-design/2"
        if rule in ("centered", "centered-v2")
        else "arci-paired-design/1",
        tasks=len(commands.tasks),
        inventory_sha256=hash_record({"tasks": commands.tasks}),
        baseline_sha256=hash_record({"argv": commands.baseline}),
        candidate_sha256=hash_record({"argv": commands.candidate}),
        baseline_reference=f"{reference.numerator}/{reference.denominator}",
        rule=rule,
        margin_points=int(points),
        max_launches=max_launches,
        pairs_per_wave=pairs_per_wave,
        window_ms=window_ms,
        timeout_ms=timeout_ms,
        max_skew_ms=max_skew_ms,
    )
    tape = Assignments.draw(design)
    registration = Registration.create(
        schema_version="arci-paired-registration/2"
        if design.journaled
        else "arci-paired-registration/1",
        design=design,
        policy_sha256=design.policy().digest(),
        commitment=tape.commit(design),
    )
    return registration, tape


def run(args: argparse.Namespace) -> Decision:
    return _run_checked(args)[0]


def _run_checked(args: argparse.Namespace) -> tuple[Decision, OperationalStatus]:
    require_posix()
    directory = Path(args.out_dir)
    commands = Commands(
        tasks=_inventory(Path(args.tasks)),
        baseline=parse_command(args.baseline),
        candidate=parse_command(args.candidate),
    )
    registration, tape = register(
        commands,
        rule=args.rule,
        margin=args.margin,
        baseline_reference=args.baseline_reference,
        max_launches=args.max_launches,
        pairs_per_wave=args.pairs_per_wave,
        window_ms=args.window_ms,
        timeout_ms=args.timeout_ms,
        max_skew_ms=args.max_skew_ms,
    )
    evidence = Evidence(registration, tape)
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    _publish(directory / "registration.json", registration)
    print(f"Experimental paired registration {registration.record_sha256}", flush=True)
    last_end = 0
    for number in range(1, HORIZON + 1):
        design = registration.design
        if design.journaled:
            journal = Journal(
                design,
                number,
                evidence.previous,
                last_end,
                lambda name, item: _publish(directory / name, item),
            )
            try:
                record = launch_round(
                    design, tape, commands, number, evidence.previous, journal=journal
                )
                if journal.first != design.tasks or journal.pending is not None:
                    raise ValueError("incomplete paired journal")
                last_end = journal.last_end
                evidence.add(record, verified_journal=journal.previous)
                _publish(directory / _round_name(number), record)
            except BaseException:
                journal.abort()
                raise
        else:
            record = launch_round(design, tape, commands, number, evidence.previous)
            evidence.add(record)
            _publish(directory / _round_name(number), record)
        if evidence.stop_reason:
            break
    _publish(directory / "decision.json", evidence.decision())
    return verify_with_health(directory, registration.record_sha256)


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        # argparse's ordinary diagnostic can echo arbitrary command arguments.
        raise ValueError("invalid paired-change arguments")


def _parser() -> _Parser:
    parser = _Parser(prog="python -m bench.research_paired", description=SCOPE)
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("verify", allow_abbrev=False, help="replay sealed evidence offline")
    check.add_argument("directory", type=Path)
    check.add_argument(
        "--expected-registration", help="independently recorded registration SHA-256"
    )
    start = sub.add_parser("run", allow_abbrev=False, help="run a POSIX research experiment")
    start.add_argument("--tasks", required=True, help="JSON array of 100 or 200 unique task IDs")
    start.add_argument("--baseline", required=True, help="command including a {task} argument")
    start.add_argument("--candidate", required=True, help="command including a {task} argument")
    start.add_argument("--out-dir", required=True, help="new directory")
    start.add_argument(
        "--rule",
        choices=["sparse", "bellman", "centered", "centered-v2"],
        default="sparse",
        help="Centered rules require the v2 evaluator timestamps and wave journal",
    )
    start.add_argument("--margin", required=True, help=".02 or .03")
    start.add_argument(
        "--baseline-reference", required=True, help="pre-evaluation baseline pass rate"
    )
    start.add_argument("--max-launches", type=int, default=41, help="allowance including discovery")
    start.add_argument("--pairs-per-wave", type=int, default=8)
    start.add_argument("--window-ms", type=int, default=4000, help="spacing between fixed waves")
    start.add_argument("--timeout-ms", type=int, default=2000, help="after start window closes")
    start.add_argument("--max-skew-ms", type=int, default=100, help="width of the start window")
    return parser


def main(argv: list[str]) -> int:
    """An experimental PASS or BLOCK can never turn a CI gate green."""
    try:
        args = _parser().parse_args(argv)
        if args.command == "run" and os.name != "posix":
            print(
                "ERROR. Launch requires POSIX. Offline verification is portable.", file=sys.stderr
            )
            return 3
        result, health = (
            _run_checked(args)
            if args.command == "run"
            else verify_with_health(args.directory, args.expected_registration)
        )
        print(SCOPE)
        print("Replay verifies internal consistency only. Execution requires external attestation.")
        print(
            f"Operational clearance {health.clear}. Baseline timeouts {health.baseline_timeouts}, "
            f"errors {health.baseline_errors}. Candidate timeouts {health.candidate_timeouts}, "
            f"errors {health.candidate_errors}."
        )
        print(
            f"Conditional result {result.conditional_result.value} ({result.stop_reason}), "
            f"{result.launch_equivalents} launch equivalents, {result.task_runs} task runs. "
            "CI remains non-green."
        )
        return result.exit_code
    except SystemExit as exc:
        return 0 if exc.code == 0 else 3
    except (
        KeyboardInterrupt,
        OSError,
        ValueError,
        RuntimeError,
        OverflowError,
        subprocess.SubprocessError,
    ):
        print(
            "ERROR. Invalid paired experiment, arguments or evidence. See --help.", file=sys.stderr
        )
        return 3


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
