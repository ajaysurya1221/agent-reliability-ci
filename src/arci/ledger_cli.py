"""Opt-in launch accounting on a single trusted, persistent check-change runner."""

from __future__ import annotations

import json
import os
import sys
import tempfile
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from arci import launch_store
from arci.change import CANCELLATION_LINE, campaign_directory, silence_broken_pipe
from arci.change_budget import Budget, BudgetTracker
from arci.change_manifest import verify_manifest
from arci.change_report import verified_report
from arci.convert import stream_text


def manage(
    operation: str, ledger: Path, campaign_id: str | None, registration: Path | None = None
) -> int:
    """Print the ledger's allowlisted metadata, never a path or user-supplied ID."""
    if (operation == "enroll-low") != (registration is not None):
        raise ValueError("--registration is required only for enroll-low")
    if registration is not None:
        from arci.low_history import Enrollment

        if campaign_id is not None:
            raise ValueError("enrollment has no campaign id")
        try:
            pins = Enrollment.decode(registration.read_bytes())
        except OSError:
            raise ValueError("unreadable shadow registration") from None
        result = launch_store.enroll(ledger, pins)
    elif operation in ("recover", "receipt"):
        if campaign_id is None:
            raise ValueError(f"{operation} requires --campaign-id")
        lookup = launch_store.receipt if operation == "receipt" else launch_store.recover
        result = lookup(ledger, campaign_id)
    else:
        if campaign_id is not None:
            raise ValueError("--campaign-id is only valid for receipt and recover")
        actions = {
            "init": launch_store.init,
            "status": launch_store.status,
            "verify": launch_store.verify,
        }
        result = actions[operation](ledger)
    print(json.dumps(result, sort_keys=True))
    return 0


def _verify(
    stage: Path,
    digest: str,
    code: int,
    ticket: launch_store.Ticket,
) -> tuple[str, str]:
    """Bind the original writer's digest and observed attempts to the replayed verdict."""
    manifest = verify_manifest(stage, expected_sha256=digest)
    if code > 3:
        verdict = "CANCELLED"
        expected = CANCELLATION_LINE
    elif code == 3:
        # A rejected registration may have no complete rule to replay. Never earn
        # credit here, even if all the attempted launches have been accounted for.
        verdict = "ERROR"
        expected = "VERDICT: ERROR (exit 3)"
    else:
        report, _ = verified_report(stage)
        if (
            report.exit_code != code
            or report.budget is None
            or report.budget.launches != ticket.attempts
            or report.budget.caps.get("max_launches") != str(ticket.limit)
        ):
            raise ValueError("ledger admission or launch count differs from campaign evidence")
        verdict = report.verdict
        expected = f"VERDICT: {verdict} (exit {code})"
    # A cancellation or I/O failure can interrupt rendering *after* a decision
    # was written. Never publish a transcript with a superseded verdict.
    transcript = manifest.evidence["verdict.txt"].decode()
    lines = transcript.splitlines()
    verdicts = [line for line in lines if line.startswith("VERDICT:")]
    if (
        manifest.verdict_line != expected
        or verdicts != ([] if code > 3 else [expected])
        or lines.count(CANCELLATION_LINE) != int(code > 3)
    ):
        raise ValueError("campaign verdict differs from the ledger settlement")
    return verdict, transcript


def _check_output(ledger: Path, out_dir: str | None) -> None:
    """Reject output directories that could occupy a SQLite filename."""
    reserved = launch_store.storage_paths(ledger)
    parent = os.path.realpath(reserved[0].parent).casefold()
    names = {p.name.casefold() for p in reserved}
    root = Path(out_dir).absolute() if out_dir is not None else Path.cwd() / "arci-changes"
    # mkdir(parents=True) can create an intermediate sidecar even if a later
    # '..' steps out of it. Check each component, including parent aliases.
    for part in (root, *root.parents):
        if part.name.casefold() in names and os.path.realpath(part.parent).casefold() == parent:
            raise ValueError("campaign output conflicts with a ledger or SQLite sidecar")


def run_with_ledger(
    ledger: Path,
    campaign_id: str,
    budget: Budget,
    out_dir: str | None,
    execute: Callable[[Path, BudgetTracker, Path], tuple[int, str | None]],
    *,
    low: bool = False,
) -> int:
    """Run in an unpublished sibling and release verified evidence only after settlement.

    On a hard crash or verification failure the private directory is retained for
    inspection. The requested destination never contains an uncommitted verdict.
    """
    _check_output(ledger, out_dir)
    with launch_store.reservation(ledger, campaign_id, budget.max_launches, low=low) as ticket:
        try:
            destination = campaign_directory(out_dir)
            reserved = destination.lstat()
            stage = Path(tempfile.mkdtemp(dir=destination.parent, prefix=".arci-pending-"))
            original = stage.lstat()
        except (OSError, ValueError):
            # No dispatch was possible. Keep any previously earned credit.
            ticket.settle("ERROR")
            raise
        tracker = BudgetTracker(
            replace(budget, max_launches=ticket.limit), before_launch=ticket.attempt
        )
        tracker.opening = ticket.opening
        code, digest = execute(stage, tracker, destination)
        if tracker.launches != ticket.attempts:
            raise ValueError("ledger attempt count differs from launch tracker")
        if digest is None:
            # There is no final seal to publish. The tracker still accounts for
            # every attempted launch before calling the worker.
            if code < 3:
                raise ValueError("missing ledger campaign manifest")
            receipt = ticket.settle("CANCELLED" if code > 3 else "ERROR")
            transcript = None
        else:
            if not os.path.samestat(original, stage.lstat()):
                raise ValueError("ledger campaign staging directory replaced")
            verdict, transcript = _verify(stage, digest, code, ticket)
            if not os.path.samestat(reserved, destination.lstat()) or any(destination.iterdir()):
                raise ValueError("ledger campaign destination changed during execution")
            vote = None
            if ticket.opening is not None and code <= 3:
                from arci.low_campaign import verified_vote

                vote = verified_vote(
                    verify_manifest(stage, expected_sha256=digest),
                    ticket.opening,
                    ticket.attempts,
                    code,
                )
            receipt = (
                ticket.settle(verdict, digest, vote=vote)
                if ticket.opening
                else ticket.settle(verdict, digest)
            )
            # A same-filesystem rename on the supported POSIX runner. If publication
            # fails, the ID remains spent and the verified receipt is still durable.
            stage.replace(destination)
    try:
        print("Launch ledger receipt: " + json.dumps(receipt, sort_keys=True))
        if transcript is None:
            print("ERROR: no completed ledger campaign evidence.", file=sys.stderr)
            return code
        print(stream_text(transcript, sys.stdout), end="")
        print(digest, flush=True)
    except BrokenPipeError:
        silence_broken_pipe()
        return 3
    return code
