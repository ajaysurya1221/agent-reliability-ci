"""Rehearse historical ledger accounting with an isolated synthetic child.

    python -B -m bench.v4.internal_rehearsal.history

The persistent fixture handles one logical launch at a time. It models neither
the cost nor the isolation of real cold starts. The optional local inventory
check accepts separately pinned digests. Private inputs never enter the worker,
the synthetic transcript, the reporting schema or the public workflow.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections.abc import Callable, Generator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

from arci.change_rule import Design, RoundState
from arci.hashing import hash_bytes
from arci.launch_ledger import ALLOWANCE, advance, check_windows, limit
from arci.schema import Verdict
from bench.v4.internal_rehearsal.history_inputs import inventory

Stage = Literal["reference", "controls", "canary"]
Launch = Callable[[int], bytes]
LENGTHS: dict[Stage, int] = {"reference": 1000, "controls": 100, "canary": 1}
DESIGN = Design(100, Fraction(1, 50), "none")
BOOK = bytes(65 + (i * 7 + 3) % 26 for i in range(100))
DOMAIN = "arci-internal-history/1"


@contextmanager
def worker() -> Generator[Launch, None, None]:
    script = Path(__file__).with_name("history_agent.py")
    with subprocess.Popen(
        [sys.executable, "-IB", str(script)],
        env={k: os.environ[k] for k in ("SystemRoot",) if k in os.environ},
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    ) as proc:
        request, response = proc.stdin, proc.stdout
        assert request is not None and response is not None
        ordinal = 0

        def dispatch(revision: int) -> bytes:
            nonlocal ordinal
            ordinal += 1
            key = f"{ordinal} {revision}".encode()
            request.write(key + b"\n")
            request.flush()
            reply = response.readline(128)
            if not reply.startswith(key + b" ") or not reply.endswith(b"\n"):
                raise ValueError("missing or reordered fixture reply")
            return reply[len(key) + 1 : -1]

        try:
            yield dispatch
            request.close()
            if proc.wait(timeout=5) or response.read(1):
                raise ValueError("unclean worker completion")
        finally:
            if proc.poll() is None:
                proc.kill()


@dataclass(frozen=True)
class Observation:
    verdict: Verdict
    attempts: int


def campaign(stage: Stage, position: int, launch: Launch) -> Observation:
    """Stop at the first released v2 verdict. Never synthesize a terminal suffix."""
    control = stage == "controls"
    # The fixed synthetic permutation gives 100 distinct same-build comparisons.
    new = position * 37 % 1000 + 1 if control else position
    old = new if control else new - 1
    baseline = launch(old)
    state = RoundState(DESIGN)
    for pair in range(1, 21):
        a = launch(old)
        if a != baseline:
            raise ValueError("inconsistent repeated revision")
        if stage == "reference" and position == 18:
            # Failure is injected separately on a paid arm after discovery.
            if launch(-1) != b"!":
                raise ValueError("expected injected command error")
            return Observation(Verdict.ERROR, 3)
        b = launch(new)
        if control:
            if a != b:
                raise ValueError("control builds differ")
            good, bad = BOOK[:8] + a[8:], b"?" * 8 + a[8:]
            a, b = (good, bad) if position <= 50 else (bad, good)
        before = sum(x == y for x, y in zip(a, BOOK, strict=True))
        after = sum(x == y for x, y in zip(b, BOOK, strict=True))
        wins = sum(x != t and y == t for x, y, t in zip(a, b, BOOK, strict=True))
        verdict = state.advance(before - after + wins, wins, after, 0, {}, 0)
        if verdict != Verdict.INCONCLUSIVE:
            return Observation(verdict, 1 + 2 * pair)
    return Observation(Verdict.INCONCLUSIVE, 41)


def _start(stage: Stage, i: int) -> bytes:
    return f"{DOMAIN} {stage} {i}\n".encode()


def capture(path: Path, stage: Stage, launch: Launch) -> str:
    """A partial record is quarantined on restart. Never append or overwrite."""
    with path.open("xb") as journal:

        def dispatch(revision: int) -> bytes:
            result = launch(revision)
            journal.write(str(revision).encode() + b" " + result + b"\n")
            return result

        for i in range(1, LENGTHS[stage] + 1):
            journal.write(_start(stage, i))
            journal.flush()
            record = campaign(stage, i, dispatch)
            journal.write(record.verdict.value.encode() + b"\n")
    return hash_bytes(path.read_bytes())


def replay(
    path: Path, stage: Stage, expected: str, revisions: dict[int, bytes]
) -> list[Observation]:
    raw = path.read_bytes()
    if hash_bytes(raw) != expected or not raw.endswith(b"\n"):
        raise ValueError("unwitnessed synthetic index")
    lines = iter(raw.splitlines(keepends=True))

    def read(revision: int) -> bytes:
        command, _, body = next(lines, b"").partition(b" ")
        result = body[:-1]
        if command != str(revision).encode() or (
            revision >= 0
            and (len(result) != 100 or revisions.setdefault(revision, result) != result)
        ):
            raise ValueError("missing or changed synthetic launch")
        return result

    outcomes: list[Observation] = []
    for i in range(1, LENGTHS[stage] + 1):
        if next(lines, None) != _start(stage, i):
            raise ValueError("missing or reordered campaign")
        record = campaign(stage, i, read)
        if next(lines, None) != record.verdict.value.encode() + b"\n":
            raise ValueError("changed campaign decision or extra launches")
        outcomes.append(record)
    if next(lines, None) is not None:
        raise ValueError("extra campaign")
    return outcomes


def retention(campaigns: int, decisive: int, retained: int) -> dict[str, bool]:
    """Independent integer cross-check of the two released shadow tests."""
    if any(type(n) is not int for n in (campaigns, decisive, retained)) or not (
        0 <= retained <= decisive <= campaigns
    ):
        raise ValueError("inconsistent counts")
    lost = decisive - retained
    return dict(
        coverage=campaigns >= 1000,
        decisive=decisive >= 100,
        retention=decisive > 0 and 20 * lost <= decisive,
        absolute_loss=campaigns > 0 and 100 * lost <= campaigns,
        retention_confidence=26**retained * 6**lost >= 40 * 25**decisive,
        absolute_confidence=126 ** (campaigns - lost) * 26**lost >= 40 * 125**campaigns,
    )


def project(rows: Sequence[Observation]) -> dict[str, object]:
    balance = decisive = retained = truncated = errors = total = 0
    charges: list[int] = []
    for row in rows:
        # A shorter paid prefix has no crossing by construction. Never infer a suffix.
        used = min(limit(balance), row.attempts)
        verdict = Verdict.INCONCLUSIVE if used < row.attempts else row.verdict
        balance = advance(balance, used, earn=verdict != Verdict.ERROR)
        charges.append(used)
        total += used
        if total > len(charges) * ALLOWANCE:
            raise ValueError("prefix overspend")
        truncated += used < row.attempts
        errors += row.verdict == Verdict.ERROR
        if row.verdict in (Verdict.PASS, Verdict.BLOCK):
            decisive += 1
            retained += verdict == row.verdict
    return dict(
        campaigns=len(rows),
        source_errors=errors,
        reference_launches=sum(row.attempts for row in rows),
        ledger_launches=total,
        closing=balance,
        max_window_excess=check_windows(charges),
        decisive=decisive,
        retained=retained,
        lost=decisive - retained,
        truncated=truncated,
        gates=retention(len(rows), decisive, retained),
    )


def rehearse() -> dict[str, object]:
    with TemporaryDirectory() as folder, worker() as launch:
        versions: dict[int, bytes] = {}
        hashes: dict[Stage, str] = {}

        def run(stage: Stage) -> list[Observation]:
            path = Path(folder) / stage
            hashes[stage] = capture(path, stage, launch)
            return replay(path, stage, hashes[stage], versions)

        reference = project(run("reference"))
        controls = run("controls")
        if controls != [Observation(Verdict.BLOCK, 5)] * 50 + [Observation(Verdict.PASS, 3)] * 50:
            raise ValueError("planted effect mismatch")
        canary = project(run("canary"))
        if len(versions) != 1001 or canary["ledger_launches"] != 19:
            raise ValueError("incomplete history or nonempty canary opening")
        return dict(
            domain=DOMAIN,
            synthetic=True,
            qualified=False,
            live_authorized=False,
            eligible_for_ci=False,
            revisions=len(versions),
            reference=reference,
            controls=dict(
                regressions=50, improvements=50, launches=sum(r.attempts for r in controls)
            ),
            isolated_canary=canary,
            fixture_digests=hashes,
        )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--kit", type=Path)
    parser.add_argument("--mirror", type=Path)
    parser.add_argument("--source-sha256")
    parser.add_argument("--panel-sha256")
    args = parser.parse_args(argv)
    try:
        inputs = None
        if any(value is not None for value in vars(args).values()):
            if not all(vars(args).values()):
                raise ValueError("incomplete inventory request")
            inputs = inventory(args.kit, args.mirror, args.source_sha256, args.panel_sha256)
        report = rehearse()
        if inputs is not None:
            report["local_inventory"] = inputs
        print(json.dumps(report, sort_keys=True, allow_nan=False))
        return 0
    except (ValueError, TypeError, KeyError, OSError, subprocess.SubprocessError):
        print("Invalid internal history rehearsal.", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
