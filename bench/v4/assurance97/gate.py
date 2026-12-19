"""Offline custody gate around the unchanged Bellman coordinator. No live authority."""

from __future__ import annotations

import argparse
import gzip
import json
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from tempfile import TemporaryDirectory

from bench import ledger_study as ledger
from bench.night_eval_stats import Row
from bench.v4 import confirmation, coordinator, screen
from bench.v4.assurance97 import breakdown, custody, exact, terminal
from bench.v4.pilot import locks
from bench.v4.reports import archive

require = coordinator.require
DOMAIN = custody.DOMAIN
EVIDENCE = coordinator.EVIDENCE.resolve()
FOLDER = EVIDENCE / "confirmation"
LOCK = FOLDER / "registration.json"
RESULT = FOLDER / "result.json.gz"
TABLES = "eb59579b54debcf9381e6b360c8915f333f7d74095838456ddb87f3f31eccafb"


def save(file: Path, row: Row) -> None:
    ledger.write_new(file, ledger.encode(row) + b"\n")


def decision(lower: float, upper: float) -> str:
    if not -1 <= lower <= upper <= 1:
        raise ValueError("invalid pooled interval")
    if lower > 0:
        return "superiority"
    if lower > -0.01 and upper < 0.01:
        return "parity"
    return "unresolved"


def mandate(trust: custody.Trust, lock: Row, commit: str, environment: Row, image: str) -> Row:
    protocol = lock["protocol"]
    require(
        protocol["round"] > archive.PARENT_ROUND
        and protocol["screen_result"] == archive.SCREEN_RESULT
        and lock["registration"] == ledger.digest(protocol),
        "invalid successor",
    )
    return dict(
        domain=DOMAIN + "/mandate",
        observer_bundle=custody.bundle(),
        trust=trust.fingerprints(),
        registration=lock["registration"],
        round=protocol["round"],
        source=commit,
        screen=archive.SCREEN_RESULT,
        preflight=environment,
        image_sha256=archive.hex64(image),
        tables=TABLES,
        route="bellman-5",
        pass_200="1/72",
        block_200="1/50",
        discovery="paid",
        cap=41,
        capacity=60,
        initial=0,
        scope="pooled-dedicated-only",
        expected_loss="0.75x",
        advance="all-registered-gates-and-exact-audit-parity-or-superiority",
        rows_per_shard=8,
        checks=2_562_048,
        descriptive_tails=114,
        on_interruption="signed-infrastructure-only-same-lock-and-seed",
        on_miss="retain-incumbent",
        qualified=False,
        live_authorized=False,
    )


def check_outputs(proof: Row, replay: Row, observed: Row, detail: Row) -> Row:
    """Tie both independent computations to the exact report and launch chronology."""
    registration = proof["registration"]
    common = dict(registration=registration, seed=proof["seed"], tape_sha256=replay["tapes"])
    require(
        replay["seed"] == proof["seed"]
        and replay["policy"] == confirmation.POLICY
        and replay["campaigns"] == confirmation.TOTAL
        and replay["domain"] == confirmation.DOMAIN
        and proof["screen_result"] == archive.SCREEN_RESULT
        and all(replay[k] is False for k in ("qualified", "eligible_for_ci", "live_authorized")),
        "invalid confirmation scope",
    )
    for record in (observed, detail):
        require(all(record[k] == v for k, v in common.items()), "mismatched observer scope")
    require(
        observed["domain"] == exact.DOMAIN
        and observed["block_sha256"] == terminal.BLOCK_SHA256
        and coordinator.hexadecimal(observed["rows_sha256"])
        and observed["shards"] == 13344
        and observed["rows"] == 106752
        and observed["comparisons"] == 2_562_048,
        "incomplete exactness audit",
    )
    require(
        detail["domain"] == breakdown.DOMAIN
        and detail["orders_sha256"] == replay["orders"]
        and detail["round"] == observed["round"]
        and detail["gating"] is False
        and detail["streams"] == 60000
        and detail["per_stream"] == 432
        and detail["tails"] == 114
        and len(detail["groups"]) == 45
        and len(detail["boundary"]) == 16,
        "incomplete breakdown or changed chronology",
    )
    flags = confirmation.audit(replay["results"])
    passed = bool(flags) and all(flags.values())
    require(
        replay["simulation_pass"] is passed
        and ledger.encode(flags) == ledger.encode(replay["checks"]),
        "inconsistent coordinator result",
    )
    low = replay["results"]["low"]
    gap = low["limits"]["vs_K10"]
    label = decision(gap["lower"], gap["upper"])
    require(
        label == low["classification"] and (not passed or label != "unresolved"), "invalid claim"
    )
    return dict(
        domain=DOMAIN + "/review",
        **common,
        round=observed["round"],
        report=ledger.digest(dict(proof=proof, replay=replay)),
        exact=ledger.digest(observed),
        breakdown=ledger.digest(detail),
        pooled_dedicated=label,
        advance_to_independent_review=passed,
        qualified=False,
        live_authorized=False,
        eligible_for_ci=False,
    )


def _commit() -> str:
    require(
        not custody.git("status", "--porcelain", "--untracked-files=all").strip(),
        "commit and review code before preparing the proposal",
    )
    return custody.git("rev-parse", "HEAD").decode().strip()


def _witness(trust: custody.Trust, folder: Path, agreed: Row, lock: Row) -> None:
    witness = trust.verify(folder / "witness.json", both=False)
    event = custody.record(FOLDER / "activity.json")
    screen.check_publication(FOLDER, agreed["round"], lock, stage="confirmation")
    require(
        event["before"] == agreed["source"]
        and witness
        == dict(
            domain=DOMAIN + "/publication",
            mandate=ledger.digest(agreed),
            activity=ledger.digest(event),
            lock=agreed["registration"],
            round=agreed["round"],
            timestamp_proof_sha256=archive.hex64(witness["timestamp_proof_sha256"]),
        ),
        "missing independent pre-beacon time proof or wrong parent",
    )
    require(
        custody.sha256(custody.read(folder / "timestamp.proof")).hexdigest()
        == witness["timestamp_proof_sha256"],
        "wrong independent timestamp proof",
    )


def _verify_incident(started: Path, trust: custody.Trust, record: Row) -> None:
    incident = trust.verify(started.with_suffix(".incident"), both=True)
    log_digest = custody.sha256(custody.read(started.with_suffix(".log"))).hexdigest()
    expected = dict(**record, cause="infrastructure", log_sha256=log_digest)
    require(ledger.encode(incident) == ledger.encode(expected), "unwitnessed interruption")


def completed(
    folder: Path,
    trust: custody.Trust,
    operation: str,
    proof: Row,
    tapes: str,
    *,
    status: int | None = None,
    review: Row | None = None,
) -> None:
    """Recheck the complete signed recovery history whenever consuming a checkpoint."""
    starts = sorted(folder.glob(f"{operation}-*.start"), key=lambda p: (len(p.name), p.name))
    done = list(folder.glob(f"{operation}-*.done"))
    require(0 < len(starts) <= 10000 and len(done) == 1, "missing or repeated completion")
    expected: Row = dict(proof=proof, tapes=archive.hex64(tapes))
    if status is not None:
        expected["status"] = status
    if review is not None:
        expected["review_sha256"] = ledger.digest(review)
    require(
        not list(folder.glob(f"{operation}-*.invalid"))
        and not list(folder.glob(f"{operation}-*.veto")),
        "quarantined or vetoed operation",
    )
    require(
        done[0] == starts[-1].with_suffix(".done")
        and ledger.encode(custody.record(done[0])) == ledger.encode(expected),
        "wrong checkpoint or exit",
    )
    key = ledger.digest(proof)
    for i, started in enumerate(starts, 1):
        record = dict(domain=DOMAIN + "/attempt", operation=operation, number=i, proof=key)
        require(
            started.name == f"{operation}-{i:04d}.start"
            and ledger.encode(custody.record(started)) == ledger.encode(record),
            "missing or altered attempt",
        )
        if i < len(starts):
            _verify_incident(started, trust, record)


def begin_attempt(folder: Path, trust: custody.Trust, action: str, proof: Row) -> Path:
    """Consume exactly one signed incident report for each interrupted attempt."""
    key = ledger.digest(proof)
    starts = list(folder.glob(f"{action}-*.start"))
    require(
        not any(list(folder.glob(f"{action}-*.{suffix}")) for suffix in ("done", "invalid", "veto"))
        and len(starts) < 10000,
        "completed or quarantined operation",
    )
    for index in range(1, len(starts) + 2):
        name = f"{action}-{index:04d}"
        base = folder / name
        record = dict(domain=DOMAIN + "/attempt", operation=action, number=index, proof=key)
        started = base.with_suffix(".start")
        if index == len(starts) + 1:
            require(not started.is_symlink(), "invalid attempt")
            save(started, record)
            return base.with_suffix(".done")
        require(
            ledger.encode(custody.record(started)) == ledger.encode(record)
            and not base.with_suffix(".done").exists(),
            "new proof or completed attempt",
        )
        _verify_incident(started, trust, record)
    raise ValueError("attempt counter exhausted")


def verify_attempt(
    folder: Path,
    trust: custody.Trust,
    proof: Row,
    tapes: str,
    target: Path,
    finish: Callable[[Path], int],
) -> int:
    """A lost completion receipt never licenses overwriting a published result."""
    completed(folder, trust, "collect", proof, tapes)
    require(not target.is_symlink(), "redirected result")
    stranded = target.exists()
    if stranded:
        require(bool(list(folder.glob("verify-*.start"))), "untracked result")
    # Every previous attempt needs a dual-signed infrastructure incident and log.
    done = begin_attempt(folder, trust, "verify", proof)
    try:
        if stranded:
            original = custody.read(target)
            with TemporaryDirectory(dir=folder) as temp:
                replay = Path(temp) / target.name
                status = finish(replay)
                require(
                    original == custody.read(target)
                    and gzip.decompress(original) == gzip.decompress(custody.read(replay)),
                    "stranded result differs from full regeneration",
                )
        else:
            status = finish(target)
        require(type(status) is int and status in (0, 4), "invalid verification status")
    except (ValueError, ArithmeticError, LookupError, TypeError, gzip.BadGzipFile, EOFError):
        save(done.with_suffix(".invalid"), dict(proof=proof, tapes=tapes, status=3))
        raise
    save(done, dict(proof=proof, tapes=tapes, status=status))
    return status


def observe_attempt(
    folder: Path, trust: custody.Trust, proof: Row, tapes: str, observe: Callable[[], Row]
) -> int:
    """Keep a permanent attempt even when the observer dies before reporting."""
    done = begin_attempt(folder, trust, "observe", proof)
    try:
        review = observe()
        status = 0 if review["advance_to_independent_review"] is True else 4
    except terminal.ExactnessVeto as exc:
        save(done.with_suffix(".veto"), dict(proof=proof, tapes=tapes, status=4, reason=str(exc)))
        raise
    except (ValueError, ArithmeticError, LookupError, TypeError, gzip.BadGzipFile, EOFError):
        save(done.with_suffix(".invalid"), dict(proof=proof, tapes=tapes, status=3))
        raise
    save(done, dict(proof=proof, tapes=tapes, status=status, review_sha256=ledger.digest(review)))
    return status


def _run(args: argparse.Namespace) -> int:
    if args.action == "preflight":
        print(ledger.encode(custody.preflight()).decode())
        return 0
    trust = custody.Trust(args.owner_key, args.observer_key)
    folder: Path = args.custody
    archive.absolute(folder)
    require(
        folder.is_dir() and not folder.is_relative_to(custody.ROOT.resolve()),
        "external custody required",
    )
    path = folder / "mandate.json"
    if args.action in ("prepare", "register"):
        require(not FOLDER.exists() and not FOLDER.is_symlink(), "prior registration exists")
        approved: Row = {}
        if args.action == "register":
            approved = trust.verify(path, both=True)
            number = approved["round"]
        else:
            number = args.round
        screen.future(number, int(time.time()))
        source = _commit()
        env = custody.preflight()
        lock = coordinator.lock(EVIDENCE, args.validator, archive.SCREEN_RESULT, number)
        proposal = mandate(trust, lock, source, env, args.image_sha256)
        require(source == _commit(), "source changed")
        screen.future(number, int(time.time()))
        if args.action == "prepare":
            save(path, proposal)
            print("Awaiting independent signatures", ledger.digest(proposal))
        else:
            require(ledger.encode(approved) == ledger.encode(proposal), "changed mandate")
            screen.future(number, int(time.time()))
            save(LOCK, lock)
            print("Requires separate witnessed publication", lock["registration"])
        return 0
    lock = custody.record(LOCK)
    approved = trust.verify(path, both=True)
    env = custody.preflight()
    require(
        ledger.encode(approved)
        == ledger.encode(mandate(trust, lock, approved["source"], env, args.image_sha256)),
        "wrong observer code, numerical image or signed mandate",
    )
    _witness(trust, folder, approved, lock)
    reg = lock["registration"]
    number = approved["round"]
    if args.action == "admit":
        randomness, capture = screen.verify_captures(FOLDER, number, args.validator)
        seed = archive.reviewed_seed(LOCK, reg, number, randomness)
        report = trust.verify(folder / "review.json", both=True)
        require(
            report["registration"] == reg
            and report["round"] == number
            and report["advance_to_independent_review"] is True,
            "simulation miss",
        )
        locks.check(EVIDENCE, policy_sha256=reg, report_sha256=report["report"])
        result = json.loads(gzip.decompress(custody.read(RESULT)))
        event = custody.record(FOLDER / "activity.json")
        require(
            result["proof"]["seed"] == seed
            and result["proof"]["capture_sha256"] == capture
            and result["proof"]["commit"] == event["after"],
            "mismatched confirmation proof",
        )
        completed(folder, trust, "collect", result["proof"], result["replay"]["tapes"])
        completed(folder, trust, "verify", result["proof"], result["replay"]["tapes"], status=0)
        completed(
            folder,
            trust,
            "observe",
            result["proof"],
            result["replay"]["tapes"],
            status=0,
            review=report,
        )
        expected = check_outputs(
            result["proof"],
            result["replay"],
            custody.record(folder / "exact.json"),
            custody.record(folder / "breakdown.json"),
        )
        require(ledger.encode(expected) == ledger.encode(report), "unbound observer review")
        print(ledger.encode(expected).decode())
        return 0
    proof = coordinator.identity(EVIDENCE, args.validator, archive.SCREEN_RESULT, reg)
    require(proof["registration"] == reg, "wrong confirmation")
    if args.action in ("collect", "verify"):
        coordinator.location(args.tapes, proof["seed"], args.workers)
        if args.action == "collect":
            require(not RESULT.exists() and not RESULT.is_symlink(), "prior result")
            done = begin_attempt(folder, trust, args.action, proof)
            digest = coordinator.store(args.tapes, proof["seed"], args.workers)
            require(
                coordinator.identity(EVIDENCE, args.validator, archive.SCREEN_RESULT, reg) == proof,
                "changed registration during collection",
            )
            save(done, dict(proof=proof, tapes=digest))
            print("Independent snapshot digest required", digest)
            return 0

        def recheck() -> None:
            require(
                coordinator.identity(EVIDENCE, args.validator, archive.SCREEN_RESULT, reg) == proof,
                "changed verification evidence",
            )

        return verify_attempt(
            folder,
            trust,
            proof,
            args.tape_sha256,
            RESULT,
            lambda path: coordinator.finish(args.tapes, proof, args.tape_sha256, path, recheck),
        )
    return observe_attempt(
        folder,
        trust,
        proof,
        archive.hex64(args.tape_sha256),
        lambda: _observe(args, folder, trust, proof, approved, reg, number),
    )


def _observe(
    args: argparse.Namespace,
    folder: Path,
    trust: custody.Trust,
    proof: Row,
    approved: Row,
    reg: str,
    number: int,
) -> Row:
    # The observer owns a different immutable snapshot, with its own digest.
    randomness, _ = screen.verify_captures(FOLDER, number, args.validator)
    require(archive.reviewed_seed(LOCK, reg, number, randomness) == proof["seed"], "seed mismatch")
    require(archive.tape_digest(args.tapes, proof["seed"]) == args.tape_sha256, "unwitnessed tapes")
    result = confirmation.replay(args.tapes, proof["seed"], args.tape_sha256)
    require(
        gzip.decompress(custody.read(RESULT))
        == ledger.encode(dict(proof=proof, replay=result)) + b"\n",
        "observer regeneration differs",
    )
    completed(folder, trust, "collect", proof, args.tape_sha256)
    completed(
        folder,
        trust,
        "verify",
        proof,
        args.tape_sha256,
        status=0 if result["simulation_pass"] else 4,
    )
    observed = exact.audit(
        snapshot=args.tapes,
        lock=LOCK,
        registration=reg,
        number=number,
        randomness=randomness,
        tape_sha256=args.tape_sha256,
        workers=args.workers,
    )
    detail = breakdown.audit(
        snapshot=args.tapes,
        lock=LOCK,
        registration=reg,
        number=number,
        randomness=randomness,
        tape_sha256=args.tape_sha256,
    )
    require(
        observed["round"] == number and custody.bundle() == approved["observer_bundle"],
        "observer drift",
    )
    review = check_outputs(proof, result, observed, detail)
    for name, data in (("exact", observed), ("breakdown", detail), ("review", review)):
        output = folder / (name + ".json")
        if output.exists():
            require(
                ledger.encode(custody.record(output)) == ledger.encode(data),
                "changed observer receipt",
            )
        else:
            save(output, data)
    print(ledger.encode(review).decode())
    return review


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "action",
        choices=("preflight", "prepare", "register", "collect", "verify", "observe", "admit"),
    )
    for name in ("owner-key", "observer-key", "custody", "validator", "tapes"):
        parser.add_argument("--" + name, type=Path)
    parser.add_argument("--round", type=int)
    parser.add_argument("--image-sha256")
    parser.add_argument("--tape-sha256")
    parser.add_argument("--workers", type=int, default=4, choices=range(1, 13))
    args = parser.parse_args(argv)
    if args.action != "preflight" and not all(
        (args.owner_key, args.observer_key, args.custody, args.validator, args.image_sha256)
    ):
        parser.error(
            "supply both trusted public keys, custody directory, validator and image digest"
        )
    if args.action == "prepare" and args.round is None:
        parser.error("prepare requires a fresh round")
    if args.action in ("collect", "verify", "observe") and args.tapes is None:
        parser.error("missing tapes")
    if args.action in ("observe", "verify") and args.tape_sha256 is None:
        parser.error("missing external archive digest")
    try:
        return _run(args)
    except terminal.ExactnessVeto as exc:
        print("Veto. Preserve the evidence.", exc, file=sys.stderr)
        return 4
    except (
        ArithmeticError,
        EOFError,
        OSError,
        ValueError,
        TypeError,
        LookupError,
        RuntimeError,
        ImportError,
        subprocess.SubprocessError,
    ) as exc:
        print("Invalid evidence. Quarantine before recovery.", exc, file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
