"""Offline execution and audit of one frozen prospective screening decision.

Only a future, publicly committed drand round is admissible. Authenticate
the beacon independently before running. This module checks its binding.
"""

from __future__ import annotations

import argparse
import json
import re
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
from typing import Any

from bench import ledger_study, low_study
from bench.frontier import online, report, study, tables
from bench.night_eval_stats import Row

HERE = Path(__file__).parent
EVIDENCE = HERE / "evidence"
VERSION = "arci-frontier/1/selection"
SIZES = dict(
    mixed=800,
    single=64,
    outside=256,
    homogeneous=32,
    transfer=256,
    transition=384,
    transport=320,
    stress=160,
    historical=320,
)


def _hash(path: Path) -> str:
    if not path.is_file() or path.is_symlink():
        raise ValueError("invalid selection input")
    data = path.read_bytes()
    if path.suffix != ".bin":
        data = data.replace(b"\r\n", b"\n")
    return sha256(data).hexdigest()


def lock(number: int) -> Row:
    previous, _ = low_study.identity("confirmation")
    if type(number) is not int or number <= previous["protocol"]["round"]:
        raise ValueError("use a later round")
    if tables.arrays() != tables.generate():
        raise ValueError("pinned actions differ from regenerated actions")
    inputs = [
        *HERE.glob("*.py"),
        HERE / "actions.bin",
        HERE / "SELECTION.md",
        HERE / "validator-requirements.txt",
        *sorted(EVIDENCE.glob("f_*.json")),
        EVIDENCE / "cost_probe.json",
        EVIDENCE / "rivals.json",
    ]
    grid = {name: study.roster(name) for name in SIZES}
    p = dict(
        version=VERSION,
        round=number,
        parent=previous["registration"],
        inputs={f.relative_to(HERE).as_posix(): _hash(f) for f in inputs},
        sizes=SIZES,
        policy=online.CANDIDATE._asdict(),
        roster=ledger_study.digest(grid),
        runtime=previous["protocol"]["runtime"],
        eligible_for_ci=False,
        live_authorized=False,
        campaigns=sum(len(cells) * reps * SIZES[k] for k, (cells, reps, _) in grid.items()),
    )
    return dict(protocol=p, registration=ledger_study.digest(p))


def index(registered: Row, beacon: Row) -> int:
    number = registered["protocol"]["round"]
    if ledger_study.encode(registered) != ledger_study.encode(lock(number)):
        raise ValueError("changed registration")
    if (
        type(beacon["round"]) is not int
        or beacon["round"] != number
        or not re.fullmatch("[0-9a-f]{192}", beacon["signature"])
        or not re.fullmatch("[0-9a-f]{192}", beacon["previous_signature"])
        or sha256(bytes.fromhex(beacon["signature"])).hexdigest() != beacon["randomness"]
    ):
        raise ValueError("wrong round or beacon digest")
    return int(ledger_study.digest([VERSION, registered["registration"], beacon["randomness"]]), 16)


def assess(cases: Row) -> list[str]:
    if type(cases) is not dict or cases.keys() != SIZES.keys():
        raise ValueError("incomplete selection")
    hashes = set()
    stats = {}
    for name, streams in SIZES.items():
        item = cases[name]
        digest = item["tape_sha256"]
        if (
            item["streams"] != streams
            or not re.fullmatch("[0-9a-f]{64}", digest)
            or digest in hashes
            or item.keys() != {"streams", "banks", "tape_sha256", "panels"}
        ):
            raise ValueError("invalid tape metadata")
        hashes.add(digest)
        stats[name] = report.audit_section(name, {0: item})
    failures = report.point_failures(stats)
    for name, floor in (("transport", -1), ("homogeneous", -1), ("stress", -1), ("historical", -1)):
        contrast = stats[name]["scores"]["all"]["methods"]["pr95"]
        if contrast["paired_sum"] * 100 < floor * contrast["count"]:
            failures.append(f"{name}/all vs pr95 requires >= {floor} pp")
    return failures


def decision(reg: Row, token: int, studies: Row) -> Row:
    failures = assess(studies)
    return dict(
        stage=VERSION,
        registration=reg["registration"],
        seed=f"{token:064x}",
        studies=studies,
        failures=failures,
        selected=None if failures else "hybrid",
        qualified=False,
        live_authorized=False,
    )


def _unique(pairs: list[tuple[str, Any]]) -> Row:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate key")
    return result


def read(path: Path) -> Row:
    doc = json.loads(path.read_bytes(), object_pairs_hook=_unique)
    if not isinstance(doc, dict):
        raise ValueError("invalid envelope")
    return doc


def _save(path: Path, doc: Row) -> None:
    with path.open("xb") as stream:
        stream.write(ledger_study.encode(doc) + b"\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("lock", "run", "audit"))
    parser.add_argument("--round", type=int)
    parser.add_argument("--workers", type=int, default=5)
    parser.add_argument("--root", type=Path, default=EVIDENCE)
    args = parser.parse_args()
    registration = args.root / "selection_lock.json"
    output = args.root / "selection_result.json"
    try:
        if args.action == "lock":
            doc = lock(args.round)
            _save(registration, doc)
            print(doc["registration"], doc["protocol"]["campaigns"])
            return 0
        reg = read(registration)
        token = index(reg, read(args.root / "selection_beacon.json"))
        if args.action == "run":
            if output.exists():
                raise ValueError("selection result already exists")
            cases: Row = {}
            with ProcessPoolExecutor(args.workers) as pool:
                for name, count in SIZES.items():
                    cases[name] = study.experiment(pool, name, count, token)
                    print(name, cases[name]["tape_sha256"], flush=True)
            _save(output, decision(reg, token, cases))
        saved = read(output)
        if ledger_study.encode(saved) != ledger_study.encode(
            decision(reg, token, saved["studies"])
        ):
            raise ValueError("selection does not match evidence")
    except (ValueError, KeyError, OSError, TypeError, ArithmeticError) as exc:
        print("Invalid selection evidence", exc)
        return 3
    print("Selection only", saved["selected"], saved["failures"])
    return 4 if saved["failures"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
