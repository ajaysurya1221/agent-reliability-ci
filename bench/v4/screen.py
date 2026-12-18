"""Future registered screening, distinct from planning and from powered confirmation.

Read SCREEN.md first. A verifier must authenticate the registration event,
independent service captures, code, environment and operator separately.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

from bench import ledger_study as ledger
from bench.frontier import selection, study
from bench.night_eval_stats import Row
from bench.v4 import control, planning, rehearsal

HERE = Path(__file__).parent
DOMAIN = "arci-v4-screen/1"
BRANCH = "refs/heads/codex/v4-research"
ROUND0 = 1595431050
PREVIOUS_ROUND = 6736682
PREVIOUS_DIGEST = "13f0d885f64b814c33bacb5f88b1760cf10181e2a6dfe39edaef2f4d853b5d4f"
GOAL = 1_002_496
VERIFY = HERE.parent / "frontier/beacon/verify.cjs"
VERIFY_DIGEST = "fc1fd91b3b94c2e48a49728eb76b7193960c0363f1a6638f6e9d5bce6e3627e5"


def scheduled(number: int) -> int:
    if type(number) is not int or not PREVIOUS_ROUND < number < 2**32:
        raise ValueError("use a new default-chain round")
    return ROUND0 + 30 * (number - 1)


def future(number: int, now: int) -> None:
    if type(now) is not int or now >= scheduled(number):
        raise ValueError("late registration")


def make_lock(number: int) -> Row:
    scheduled(number)
    old = selection.lock(PREVIOUS_ROUND)
    if old["registration"] != PREVIOUS_DIGEST:
        raise ValueError("changed predecessor")
    operating = planning.record()
    if ledger.encode(selection.read(HERE / "planning.json")) != ledger.encode(operating):
        raise ValueError("rebuild and review development inventory")
    if not operating["rehearsal"]["projected_screen_subset"]:
        raise ValueError("inadequate point-check assurance")
    if control.packed() != control.fit(100) + control.fit(200):
        raise ValueError("candidate table mismatch")
    grid = {k: study.roster(k) for k in selection.SIZES}
    draws = sum(selection.SIZES[k] * len(c) * r for k, (c, r, _) in grid.items())
    if draws != GOAL:
        raise ValueError("screen roster changed")
    inputs = [*HERE.glob("*.py"), HERE / "block.bin", HERE / "SCREEN.md", HERE / "planning.json"]
    p = dict(
        domain=DOMAIN,
        stage="selection",
        round=number,
        parent=old["registration"],
        runtime=old["protocol"]["runtime"],
        inputs={x.name: rehearsal.hash_input(x) for x in inputs},
        campaign_law=ledger.digest(grid),
        sizes=selection.SIZES,
        campaigns=draws,
        candidate="bellman-5",
        settings=control.OPTIONS[rehearsal.POLICY]._asdict(),
        gate=rehearsal.GATE,
        operating_characteristics=operating["rehearsal"],
        qualified=False,
        live_authorized=False,
    )
    return dict(protocol=p, registration=ledger.digest(p))


def check_event(event: Row, number: int, commit: str) -> None:
    if (
        not re.fullmatch("[0-9a-f]{40}", commit)
        or commit == "0" * 40
        or event["ref"] != BRANCH
        or event["after"] != commit
        or event["activity_type"] != "push"
        or not re.fullmatch("[0-9a-f]{40}", event["before"])
        or event["before"] in ("0" * 40, commit)
        or type(event["id"]) is not int
        or event["id"] <= 0
        or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", event["timestamp"])
    ):
        raise ValueError("unbound publication event")
    instant = int(datetime.fromisoformat(event["timestamp"]).astimezone(UTC).timestamp())
    future(number, instant)


def unique(pairs: list[tuple[str, object]]) -> Row:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate field")
    return result


def parse_capture(raw: bytes, number: int) -> Row:
    scheduled(number)
    if not 1 <= len(raw) <= 4096:
        raise ValueError("invalid capture size")
    item: Row = json.loads(raw.decode("ascii"), object_pairs_hook=unique)
    if (
        type(item) is not dict
        or item.keys() != {"round", "previous_signature", "signature", "randomness"}
        or type(item["round"]) is not int
        or item["round"] != number
        or not all(
            re.fullmatch("[0-9a-f]{192}", item[k]) for k in ("signature", "previous_signature")
        )
        or item["randomness"] != sha256(bytes.fromhex(item["signature"])).hexdigest()
    ):
        raise ValueError("invalid capture")
    return item


def verify_captures(root: Path, number: int, validator: Path) -> tuple[str, str]:
    a, b = (root / f"{domain}.json" for domain in ("api.drand.sh", "api2.drand.sh"))
    if (
        not validator.is_dir()
        or rehearsal.hash_input(VERIFY) != VERIFY_DIGEST
        or a.samefile(b)
        or any(x.is_symlink() or not x.is_file() or x.stat().st_size > 4096 for x in (a, b))
    ):
        raise ValueError("invalid verifier or input paths")
    first, second = a.read_bytes(), b.read_bytes()
    if first != second:
        raise ValueError("mismatched captures")
    data = parse_capture(first, number)
    for raw in (first, second):
        run = subprocess.run(
            ["node", str(VERIFY), str(validator.resolve(strict=True)), str(number), "-"],
            input=raw,
            capture_output=True,
            check=False,
            timeout=30,
        )
        expected = f"{number} BLS verified, both altered messages rejected\n".encode("ascii")
        if run.returncode or run.stderr or run.stdout.replace(b"\r\n", b"\n") != expected:
            raise ValueError("beacon authentication failed")
    return data["randomness"], sha256(first).hexdigest()


def first_introduction(base: Path, event: Row, path: str) -> None:
    """One new lock in its own commit. Authenticate the remote history separately."""

    def git(*args: str) -> bytes:
        return subprocess.check_output(
            ["git", "--no-replace-objects", *args], cwd=base, timeout=30
        ).strip()

    before, after = event["before"], event["after"]
    if (
        git("rev-parse", "--is-shallow-repository") != b"false"
        or git("show", "-s", "--format=%P", after) != before.encode("ascii")
        or git("rev-list", "--full-history", "-1", before, "--", path)
        or git("diff-tree", "--no-commit-id", "--name-status", "-r", before, after)
        != ("A\t" + path).encode("ascii")
    ):
        raise ValueError("require first introduction in a standalone push")


def check_publication(root: Path, number: int, reg: Row, *, stage: str = "selection") -> str:
    if stage not in ("selection", "confirmation") or reg["protocol"]["stage"] != stage:
        raise ValueError("unexpected publication stage")
    prefix = "bench/v4/evidence" + ("/confirmation" if stage == "confirmation" else "")

    event = selection.read(root / "activity.json")
    commit = event["after"]
    check_event(event, number, commit)
    # Require both the registered bytes and the identical executing code
    # to exist at the published commit, regardless of the current checkout.
    base = HERE.parents[1]
    first_introduction(base, event, f"{prefix}/registration.json")
    for name in ["registration.json", *reg["protocol"]["inputs"]]:
        relative = (
            f"{prefix}/registration.json" if name == "registration.json" else f"bench/v4/{name}"
        )
        raw = subprocess.check_output(
            ["git", "--no-replace-objects", "show", f"{commit}:{relative}"], cwd=base, timeout=15
        )
        if name == "registration.json":
            if raw != ledger.encode(reg) + b"\n":
                raise ValueError("registration differs from published bytes")
        elif sha256(raw).hexdigest() != reg["protocol"]["inputs"][name]:
            raise ValueError("code differed at publication")
    return commit


def decision(reg: Row, commit: str, randomness: str, capture: str, cases: Row) -> Row:
    failures = selection.assess(cases)
    return dict(
        domain=DOMAIN,
        registration=reg["registration"],
        commit=commit,
        stage="selection",
        capture_sha256=capture,
        seed=ledger.digest([DOMAIN, reg["registration"], randomness]),
        studies=cases,
        failures=failures,
        selected=None if failures else "bellman-5",
        qualified=False,
        live_authorized=False,
    )


def fingerprint(root: Path) -> str:
    paths = [
        root / name
        for name in (
            "registration.json",
            "activity.json",
            "api.drand.sh.json",
            "api2.drand.sh.json",
        )
    ]
    return ledger.digest({p.name: sha256(p.read_bytes()).hexdigest() for p in paths})


def run_screen(
    root: Path, validator: Path, workers: int, audit: bool, *, expected_digest: str | None = None
) -> int:
    lock = root / "registration.json"
    result = root / "result.json"
    if any(x.is_symlink() for x in (root, lock, root / "activity.json", result)):
        raise ValueError("redirected evidence")
    pinned = fingerprint(root)
    reg = selection.read(lock)
    number = reg["protocol"]["round"]
    if ledger.encode(reg) != ledger.encode(make_lock(number)):
        raise ValueError("changed screen")
    commit = check_publication(root, number, reg)
    randomness, digest = verify_captures(root, number, validator)
    if audit:
        if not result.is_file():
            raise ValueError("missing screen receipt")
    elif result.exists():
        raise ValueError("result already present")
    # Never accept arithmetically consistent summaries as proof of the draws.
    # On every audit, regenerate *all* streams using only the authenticated seed.
    token = int(ledger.digest([DOMAIN, reg["registration"], randomness]), 16)
    cases: Row = {}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for name, count in selection.SIZES.items():
            cases[name] = rehearsal.experiment(pool, name, count, token)
            print(name, cases[name]["tape_sha256"], flush=True)
    expected = decision(reg, commit, randomness, digest, cases)
    if expected_digest is not None and ledger.digest(expected) != expected_digest:
        raise ValueError("unexpected witnessed selection")
    if pinned != fingerprint(root) or ledger.encode(make_lock(number)) != ledger.encode(reg):
        raise ValueError("changed inputs during replay")
    if not audit:
        ledger.write_new(result, ledger.encode(expected) + b"\n")
    saved = selection.read(result)
    if ledger.encode(expected) != ledger.encode(saved):
        raise ValueError("inconsistent screen decision")
    print("Screen only", saved["failures"], ledger.digest(saved))
    return 4 if expected["failures"] else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action", choices=("register", "run", "audit"))
    ap.add_argument("--root", type=Path, default=HERE / "evidence")
    ap.add_argument("--round", type=int)
    ap.add_argument("--validator", type=Path)
    ap.add_argument("--workers", type=int, choices=range(1, 13), default=4)
    args = ap.parse_args()
    try:
        if args.action == "register":
            future(args.round, int(time.time()))
            doc = make_lock(args.round)
            future(args.round, int(time.time()))
            ledger.write_new(args.root / "registration.json", ledger.encode(doc) + b"\n")
            print("Pending publication and verification", doc["registration"])
            return 0
        if args.validator is None:
            ap.error("external BLS installation required")
        return run_screen(args.root, args.validator, args.workers, args.action == "audit")
    except (
        ValueError,
        OSError,
        ArithmeticError,
        TypeError,
        LookupError,
        subprocess.SubprocessError,
    ) as exc:
        print("Invalid evidence", exc)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
