"""Offline confirmation coordinator. No credentials, network or release actions.

Before use require the independent operator's attestations in CONFIRMATION.md.
All printed digests use SHA-256. A digest alone cannot authenticate its witness.
"""

from __future__ import annotations

import argparse
import gzip
import re
import subprocess
import time
from collections.abc import Callable
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from datetime import datetime
from itertools import islice
from pathlib import Path

from bench import ledger_study as ledger
from bench import low_study
from bench.frontier import selection
from bench.night_eval_stats import Row
from bench.v4 import confirmation as verify
from bench.v4 import rehearsal, screen

DOMAIN = "arci-v4-powered-confirmation/1"
EVIDENCE = screen.HERE / "evidence"


def require(ok: bool, reason: str) -> None:
    if not ok:
        raise ValueError(reason)


def hexadecimal(s: str) -> bool:
    return type(s) is str and re.fullmatch("[a-f0-9]{64}", s) is not None


def successor(parent: Row, decision: Row, expected: str, number: int) -> None:
    require(hexadecimal(expected) and ledger.digest(decision) == expected, "unwitnessed selection")
    require(
        decision["selected"] == verify.POLICY
        and decision["failures"] == []
        and decision["domain"] == screen.DOMAIN
        and decision["stage"] == "selection"
        and decision["registration"] == parent["registration"]
        and decision["qualified"] is False
        and decision["live_authorized"] is False,
        "selection did not advance Bellman",
    )
    if screen.scheduled(number) <= screen.scheduled(parent["protocol"]["round"]):
        raise ValueError("confirmation requires a later round")


def lock(root: Path, validator: Path, expected: str, number: int) -> Row:
    require(
        screen.run_screen(root, validator, 4, True, expected_digest=expected) == 0,
        "failed predecessor",
    )
    parent = selection.read(root / "registration.json")
    result = selection.read(root / "result.json")
    successor(parent, result, expected, number)
    verify.roster()
    inputs = {
        **parent["protocol"]["inputs"],
        "CONFIRMATION.md": rehearsal.hash_input(screen.HERE / "CONFIRMATION.md"),
    }
    protocol = dict(
        domain=DOMAIN,
        stage="confirmation",
        round=number,
        parent=parent["registration"],
        screen_result=expected,
        inputs=inputs,
        runtime=parent["protocol"]["runtime"],
        policy=verify.POLICY,
        gate=verify.GATE,
        roster=verify.ROSTER,
        counts=low_study.COUNTS,
        shard=low_study.SHARD,
        block=ledger.BLOCK,
        campaigns=verify.TOTAL,
        tape_domain=verify.DOMAIN,
        qualified=False,
        live_authorized=False,
    )
    return dict(protocol=protocol, registration=ledger.digest(protocol))


def identity(root: Path, validator: Path, expected: str, registration: str) -> Row:
    folder = root / "confirmation"
    names = [folder / "registration.json", folder / "activity.json"]
    require(
        not folder.is_symlink() and all(not x.is_symlink() for x in names), "redirected evidence"
    )
    reg = selection.read(names[0])
    require(
        hexadecimal(registration) and reg["registration"] == registration, "wrong independent lock"
    )
    number = reg["protocol"]["round"]
    require(
        ledger.encode(reg) == ledger.encode(lock(root, validator, expected, number)),
        "registration drift",
    )
    commit = screen.check_publication(folder, number, reg, stage="confirmation")
    event = selection.read(folder / "activity.json")
    predecessor = selection.read(root / "activity.json")
    first = selection.read(root / "registration.json")["protocol"]["round"]
    published = int(datetime.fromisoformat(event["timestamp"]).timestamp())
    require(published > screen.scheduled(first), "confirmation published before selection")
    # Require the prior result on the branch BEFORE the confirmation registration.
    for start, end in ((predecessor["after"], event["before"]), (event["before"], commit)):
        subprocess.run(
            ["git", "--no-replace-objects", "merge-base", "--is-ancestor", start, end],
            cwd=screen.HERE.parents[1],
            check=True,
            timeout=20,
        )
    previous = event["before"]

    data = subprocess.check_output(
        ["git", "--no-replace-objects", "show", f"{previous}:bench/v4/evidence/result.json"],
        cwd=screen.HERE.parents[1],
        timeout=20,
    )
    require(
        data == ledger.encode(selection.read(root / "result.json")) + b"\n",
        "unpublished selection result",
    )
    randomness, digest = screen.verify_captures(folder, number, validator)
    seed = ledger.digest([DOMAIN, registration, randomness])
    require(seed != selection.read(root / "result.json")["seed"], "reused seed")
    return dict(
        domain=DOMAIN,
        registration=registration,
        commit=commit,
        seed=seed,
        capture_sha256=digest,
        screen_result=expected,
    )


def materialize(task: tuple[low_study.Job, str]) -> int:
    """Resume only the exact bytes of this job. Never overwrite a suspect shard."""
    job, seed = task
    require(
        hexadecimal(seed)
        and job.seed == ledger.digest([verify.DOMAIN, seed, job.section, job.index, job.offset]),
        "wrong seed or shard",
    )
    path = job.path
    require(
        path.is_absolute() and not path.is_symlink() and not path.parent.is_symlink(),
        "redirected shard",
    )
    if path.exists():
        verify.read_checkpoint(job)
        return 0
    body = verify.checkpoint(job, seed=seed)
    ledger.write_new(path, body)
    return 1


def location(root: Path, seed: str, workers: int) -> None:
    require(
        root.resolve() == root and not root.is_symlink() and 1 <= workers <= 12,
        "invalid tape root or workers",
    )
    require(hexadecimal(seed) and root != Path(root.anchor), "invalid seed or root")
    require(not root.is_relative_to(screen.HERE.parents[1]), "keep tapes outside the checkout")


def store(root: Path, seed: str, workers: int) -> str:
    location(root, seed, workers)
    root.mkdir(parents=True, exist_ok=True)
    require(
        all(
            p.name in low_study.COUNTS and not p.is_symlink() and p.is_dir() for p in root.iterdir()
        ),
        "unexpected tape root entry",
    )
    expected = {job.path: job for job in verify.jobs(root, seed)}
    require(len(expected) * low_study.SHARD == verify.TOTAL, "incomplete schedule")
    # Validate every existing shard before doing additional simulation work.
    for folder in root.iterdir():
        for path in folder.iterdir():
            require(path in expected, "unexpected shard")
            verify.read_checkpoint(expected[path])
    work = ((job, seed) for job in expected.values())
    added = total = 0
    with ProcessPoolExecutor(max_workers=workers) as pool:
        pending = {pool.submit(materialize, task) for task in islice(work, 2 * workers)}
        try:
            while pending:
                finished, pending = wait(pending, return_when=FIRST_COMPLETED)
                for future in finished:
                    added += future.result()
                    total += 1
                    if total % 100 == 0:
                        print("completed shards", total, "new", added, flush=True)
                pending.update(
                    pool.submit(materialize, task) for task in islice(work, len(finished))
                )
        finally:
            for outstanding in pending:
                outstanding.cancel()
    require(total * low_study.SHARD == verify.TOTAL, "missing jobs")
    return verify.storage_digest(root, seed)


def finish(root: Path, proof: Row, digest: str, target: Path, check: Callable[[], None]) -> int:
    require(
        hexadecimal(digest) and not target.exists() and not target.is_symlink(),
        "invalid witness or target",
    )
    location(root, proof["seed"], 1)
    replay = verify.replay(root, proof["seed"], digest)
    require(
        replay["domain"] == verify.DOMAIN
        and replay["seed"] == proof["seed"]
        and replay["policy"] == verify.POLICY
        and replay["campaigns"] == verify.TOTAL
        and replay["tapes"] == digest
        and replay["qualified"] is False
        and replay["live_authorized"] is False
        and replay["eligible_for_ci"] is False,
        "wrong verification scope",
    )
    flags = verify.audit(replay["results"])
    require(
        replay["checks"] == flags and replay["simulation_pass"] is all(flags.values()),
        "invalid gate summary",
    )
    # Digest the canonical plaintext. gzip framing can differ between Python versions.
    check()
    report = dict(proof=proof, replay=replay)
    ledger.write_new(target, gzip.compress(ledger.encode(report) + b"\n", mtime=0))
    print("Simulation only", ledger.digest(report), flags)
    return 0 if all(flags.values()) else 4


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("register", "collect", "verify"))
    p.add_argument("--evidence", type=Path, default=EVIDENCE)
    p.add_argument("--validator", type=Path, required=True)
    p.add_argument("--selection-digest", required=True)
    p.add_argument("--round", type=int)
    p.add_argument("--registration")
    p.add_argument("--workers", type=int, default=4, choices=range(1, 13))
    p.add_argument("--tapes", type=Path)
    p.add_argument("--tape-digest")
    args = p.parse_args()
    folder = args.evidence / "confirmation"
    try:
        require(not folder.is_symlink(), "redirected root")
        if args.action == "register":
            screen.future(args.round, int(time.time()))
            registration = lock(args.evidence, args.validator, args.selection_digest, args.round)
            screen.future(args.round, int(time.time()))
            ledger.write_new(folder / "registration.json", ledger.encode(registration) + b"\n")
            print("Awaiting independent publication and review", registration["registration"])
            return 0
        if args.registration is None or args.tapes is None:
            p.error("require --registration and --tapes")
        if args.action == "verify" and args.tape_digest is None:
            p.error("require independently witnessed --tape-digest")
        require(not (folder / "result.json.gz").exists(), "completed study")

        def fingerprint() -> str:
            return ledger.digest(
                [
                    screen.fingerprint(folder),
                    screen.fingerprint(args.evidence),
                    rehearsal.hash_input(args.evidence / "result.json"),
                ]
            )

        pin = fingerprint()

        def recheck() -> None:
            require(pin == fingerprint(), "changed evidence during collection")
            reg = selection.read(folder / "registration.json")
            for name, digest in reg["protocol"]["inputs"].items():
                require(rehearsal.hash_input(screen.HERE / name) == digest, "source drift")

        proof = identity(args.evidence, args.validator, args.selection_digest, args.registration)
        recheck()
        if args.action == "collect":
            collected = store(args.tapes, proof["seed"], args.workers)
            recheck()
            print("For independent archive", collected)
            return 0
        return finish(args.tapes, proof, args.tape_digest, folder / "result.json.gz", recheck)
    except (
        OSError,
        ArithmeticError,
        ValueError,
        TypeError,
        LookupError,
        subprocess.SubprocessError,
    ) as exc:
        print("Invalid confirmation", exc)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
