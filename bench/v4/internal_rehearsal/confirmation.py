"""An ephemeral two-key exercise. No real publication, beacon or scored result."""

from __future__ import annotations

import gzip
import json
import subprocess
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from bench import ledger_study as ledger
from bench.ledger_bounds import ENDPOINTS
from bench.night_eval_stats import Row
from bench.v4 import confirmation
from bench.v4.assurance97 import custody, gate
from bench.v4.coordinator import require
from bench.v4.pilot import locks
from bench.v4.reports.archive import COHORTS

DOMAIN = "arci-internal-rehearsal/unsigned-study-fixture/1"
ROLES = ("owner", "observer")


def keys(folder: Path) -> custody.Trust:
    for role in ROLES:
        subprocess.run(
            ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(folder / role)],
            capture_output=True,
            timeout=30,
            check=True,
        )
    return custody.Trust(folder / "owner.pub", folder / "observer.pub")


def sign(folder: Path, document: Path) -> None:
    for role in ROLES:
        subprocess.run(
            [
                "ssh-keygen",
                "-Y",
                "sign",
                "-n",
                custody.DOMAIN,
                "-f",
                str(folder / role),
                str(document),
            ],
            capture_output=True,
            timeout=30,
            check=True,
        )
        Path(str(document) + ".sig").rename(Path(str(document) + "." + role + ".sig"))


def attest(folder: Path, started: Path) -> None:
    """Only a synthetic interrupted task, never an operational incident."""
    require(custody.record(folder / "fixture.json")["domain"] == DOMAIN, "wrong context")
    log = started.with_suffix(".log")
    log.write_bytes(b"fixture only: power loss before completion\n")
    incident = started.with_suffix(".incident")
    gate.save(
        incident,
        dict(
            **custody.record(started),
            cause="infrastructure",
            log_sha256=sha256(log.read_bytes()).hexdigest(),
        ),
    )
    sign(folder, incident)


def matrix() -> Row:
    """Shape-complete fabricated endpoints. None are campaign observations."""
    data: Row = {}
    for name, width, _ in COHORTS:
        data[name] = dict(
            cells=[dict(hist=[0] * 42, upper=20.0) for _ in range(width)], max_excess=60, limits={}
        )
    for row in data["historical"]["cells"]:
        row["guard"] = dict(lower=-0.009)
    data["historical"]["limits"] = {name: dict(lower=0.01) for name in ENDPOINTS}
    for row in data["stress"]["cells"][:324]:
        row["error"] = [dict(allowed=0.025, upper=0.025) for _ in range(2)]
    for row in data["boundary"]["cells"]:
        row.update(
            error=[dict(allowed=0.025, upper=0.025) for _ in range(2)], intervals=dict(K10=[0] * 8)
        )
    data["boundary"]["enabled"] = [dict(**r) for r in data["boundary"]["cells"]]
    for name in ("stress", "low"):
        data[name]["limits"] = dict(
            vs_K10=dict(lower=0.001, upper=0.02),
            retention=dict(lower=0.0),
            vs_prior=dict(lower=0.01),
        )
    return data


def thresholds() -> int:
    data = matrix()
    require(all(confirmation.decisions(data).values()), "fixture positive path")
    examples = [
        ("peak", data["other"]["cells"][0], "upper", 20.001),
        ("directions", data["boundary"]["enabled"][0]["error"][0], "upper", 0.026),
        ("guards", data["historical"]["cells"][0]["guard"], "lower", -0.01),
        ("endpoints", next(iter(data["historical"]["limits"].values())), "lower", 0.0),
        ("window", data["outside"], "max_excess", 61),
        ("lead", data["stress"]["limits"]["vs_K10"], "lower", 0.0),
        ("retention", data["stress"]["limits"]["retention"], "lower", -0.01),
        ("low_retention", data["low"]["limits"]["retention"], "lower", -0.01),
        ("low_improvement", data["low"]["limits"]["vs_prior"], "lower", 0.0),
    ]
    for name, row, key, bad in examples:
        old = row[key]
        row[key] = bad
        require(not confirmation.decisions(data)[name], "missed threshold " + name)
        row[key] = old
    data["low"]["cells"][0]["hist"][2] = 1
    require(not confirmation.decisions(data)["cap"], "even launch count")
    data["low"]["cells"][0]["hist"][2] = 0
    for lower, upper, label in [
        (0.001, 0.02, "superiority"),
        (0.0, 0.009, "parity"),
        (-0.01, 0.009, "unresolved"),
        (-0.009, 0.01, "unresolved"),
    ]:
        data["low"]["limits"]["vs_K10"].update(lower=lower, upper=upper)
        require(
            gate.decision(lower, upper) == label
            and confirmation.decisions(data)["low_parity_or_lead"] == (label != "unresolved"),
            "incorrect parity boundary",
        )
    return len(examples) + 5


def rehearse(folder: Path) -> Row:
    require(
        not any(folder.iterdir()) and not folder.is_relative_to(custody.ROOT),
        "new external fixture folder required",
    )
    users = keys(folder)
    fixture = dict(
        domain=DOMAIN,
        keys=users.fingerprints(),
        qualified=False,
        live_authorized=False,
        eligible_for_ci=False,
    )
    gate.save(folder / "fixture.json", fixture)
    sign(folder, folder / "fixture.json")
    require(users.verify(folder / "fixture.json", both=True) == fixture, "fixture signature")
    proof = dict(domain=DOMAIN, fixture=ledger.digest(fixture))
    tapes = ledger.digest([DOMAIN, "artificial checkpoint"])
    collection = gate.begin_attempt(folder, users, "collect", proof)
    gate.save(collection, dict(proof=proof, tapes=tapes))
    target = folder / "fixture.gz"
    checks = thresholds()

    def emit(path: Path) -> int:
        ledger.write_new(
            path, gzip.compress(ledger.encode(dict(proof=proof, checks=checks)), mtime=0)
        )
        return 0

    def interrupted(path: Path) -> int:
        emit(path)
        raise InterruptedError("synthetic interruption")

    try:
        gate.verify_attempt(folder, users, proof, tapes, target, interrupted)
    except InterruptedError:
        attest(folder, folder / "verify-0001.start")
    else:
        raise AssertionError("interruption was not propagated")
    before = custody.read(target)
    require(
        gate.verify_attempt(folder, users, proof, tapes, target, emit) == 0
        and custody.read(target) == before,
        "recovery replaced original result",
    )
    gate.completed(folder, users, "verify", proof, tapes, status=0)

    def observe() -> Row:
        require(
            gzip.decompress(custody.read(target))
            == ledger.encode(dict(proof=proof, checks=thresholds())),
            "fixture changed",
        )
        return dict(**fixture, advance_to_independent_review=False)

    review = observe()
    require(
        gate.observe_attempt(folder, users, proof, tapes, observe) == 4, "unexpected advancement"
    )
    gate.completed(folder, users, "observe", proof, tapes, status=4, review=review)
    # Send the fixture only to the read-only production parser in a temporary tree.
    gate.save(folder / "confirmation" / "registration.json", fixture)
    try:
        locks.check(
            folder, policy_sha256=ledger.digest(fixture), report_sha256=ledger.digest(review)
        )
    except (KeyError, ValueError):
        pass
    else:
        raise AssertionError("fixture passed real admission")
    return dict(
        domain=DOMAIN,
        threshold_cases=checks,
        interrupted_verification_reconciled=True,
        production_admission_rejected=True,
        independent=False,
        eligible_for_ci=False,
        qualified=False,
        live_authorized=False,
    )


if __name__ == "__main__":
    with TemporaryDirectory() as temp:
        print(json.dumps(rehearse(Path(temp).resolve()), sort_keys=True))
