"""Non-scoring tests. Synthetic keys never sign a registration or real evidence."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from bench import apex_eval
from bench import ledger_study as ledger
from bench.night_eval_stats import Row
from bench.v4 import confirmation
from bench.v4.assurance97 import breakdown, custody, exact, gate, terminal
from bench.v4.reports import archive


@pytest.mark.parametrize(
    ("lower", "upper", "label"),
    [
        (0.001, 0.02, "superiority"),
        (0.0, 0.009, "parity"),
        (-0.009, 0.009, "parity"),
        (-0.01, 0.002, "unresolved"),
        (-0.001, 0.01, "unresolved"),
        (-0.2, -0.1, "unresolved"),
    ],
)
def test_only_pooled_claim(lower: float, upper: float, label: str) -> None:
    assert gate.decision(lower, upper) == label


def test_bad_bounds_and_noncanonical(tmp_path: Path) -> None:
    for low, high in [(0.1, 0.01), (0.1, float("nan")), (-1.01, 1)]:
        with pytest.raises(ValueError):
            gate.decision(low, high)
    f = (tmp_path / "packet").resolve()
    f.write_bytes(b'{"a":5,"a":5}\n')
    with pytest.raises(ValueError, match="noncanonical"):
        custody.record(f)
    assert gate.TABLES and len(custody.bundle()) == 64


def test_preflight_requires_measured_validator(monkeypatch: pytest.MonkeyPatch) -> None:
    registered = dict(agentstats_sources="a" * 64, pydantic="2.14.4")
    installed = registered.copy()

    def runtime() -> Row:
        return dict(**installed, zlib="unlocked build")

    monkeypatch.setattr(apex_eval, "runtime", runtime)
    assert custody.validator_runtime(registered) == registered
    installed["agentstats_sources"] = "b" * 64
    with pytest.raises(ValueError, match="validator runtime"):
        custody.validator_runtime(registered)


@pytest.fixture
def users(tmp_path: Path) -> custody.Trust:
    if not shutil.which("ssh-keygen"):
        pytest.skip("offline signature test needs OpenSSH")
    for role in ("owner", "observer"):
        subprocess.run(
            ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(tmp_path / role)],
            check=True,
            capture_output=True,
            timeout=30,
        )
    return custody.Trust((tmp_path / "owner.pub").resolve(), (tmp_path / "observer.pub").resolve())


def sign(folder: Path, name: str, role: str) -> None:
    target = folder / name
    subprocess.run(
        ["ssh-keygen", "-Y", "sign", "-n", custody.DOMAIN, "-f", str(folder / role), str(target)],
        check=True,
        capture_output=True,
        timeout=30,
    )
    target.with_name(name + ".sig").rename(target.with_name(name + "." + role + ".sig"))


def test_two_distinct_signatures(tmp_path: Path, users: custody.Trust) -> None:
    folder = tmp_path.resolve()
    key = folder / "observer.pub"
    with pytest.raises(ValueError, match="same signer"):
        custody.Trust(key, key)
    path = folder / "sample"
    gate.save(path, {"rehearsal": True})
    sign(folder, "sample", "observer")
    assert users.verify(path, both=False) == {"rehearsal": True}
    with pytest.raises(OSError):
        users.verify(path, both=True)
    sign(folder, "sample", "owner")
    assert users.verify(path, both=True) == {"rehearsal": True}
    path.write_bytes(b'{"rehearsal":false}\n')
    with pytest.raises(ValueError, match="signature"):
        users.verify(path, both=True)


def test_same_seed_recovery_only(tmp_path: Path, users: custody.Trust) -> None:
    folder = tmp_path.resolve()
    proof = dict(seed="f" * 64)
    attempt = gate.begin_attempt(folder, users, "collect", proof)
    name = "collect-0001"
    with pytest.raises(OSError):
        gate.begin_attempt(folder, users, "collect", proof)
    with pytest.raises(ValueError):
        gate.begin_attempt(folder, users, "collect", dict(seed="d" * 64))
    incident = custody.record(folder / (name + ".start"))
    log = folder / (name + ".log")
    log.write_bytes(b"synthetic power outage")
    incident.update(cause="infrastructure", log_sha256=custody.sha256(log.read_bytes()).hexdigest())
    gate.save(folder / (name + ".incident"), incident)
    for who in ("owner", "observer"):
        sign(folder, name + ".incident", who)
    next_done = gate.begin_attempt(folder, users, "collect", proof)
    assert next_done != attempt
    digest = "b" * 64
    gate.save(next_done, dict(proof=proof, tapes=digest))
    with pytest.raises(ValueError):
        gate.begin_attempt(folder, users, "collect", proof)
    gate.completed(folder, users, "collect", proof, digest)
    log.write_bytes(b"altered log")
    with pytest.raises(ValueError, match="unwitnessed interruption"):
        gate.completed(folder, users, "collect", proof, digest)
    log.write_bytes(b"synthetic power outage")
    (folder / (name + ".incident.owner.sig")).unlink()
    with pytest.raises(FileNotFoundError):
        gate.completed(folder, users, "collect", proof, digest)


def synthetic() -> tuple[Row, Row, Row, Row]:
    base = dict(
        registration="c" * 64, seed="a" * 64, tape_sha256="d" * 64, round=archive.PARENT_ROUND + 200
    )
    proof = dict(
        registration=base["registration"], seed=base["seed"], screen_result=archive.SCREEN_RESULT
    )
    replay = dict(
        domain=confirmation.DOMAIN,
        policy=confirmation.POLICY,
        campaigns=confirmation.TOTAL,
        seed=base["seed"],
        tapes=base["tape_sha256"],
        orders="1" * 64,
        qualified=False,
        live_authorized=False,
        eligible_for_ci=False,
        simulation_pass=True,
        checks=dict(gate=True),
        results=dict(
            low=dict(limits=dict(vs_K10=dict(lower=0.0, upper=0.009)), classification="parity")
        ),
    )
    observed = dict(
        **base,
        domain=exact.DOMAIN,
        block_sha256=terminal.BLOCK_SHA256,
        rows_sha256="e" * 64,
        shards=13344,
        rows=106752,
        comparisons=2562048,
    )
    detail = dict(
        **base,
        domain=breakdown.DOMAIN,
        orders_sha256=replay["orders"],
        gating=False,
        streams=60000,
        per_stream=432,
        tails=114,
        groups=[None] * 45,
        boundary=[None] * 16,
    )
    return proof, replay, observed, detail


def test_checks_do_not_qualify(monkeypatch: pytest.MonkeyPatch) -> None:
    proof, replay, observed, detail = synthetic()

    def checks(_: Row) -> dict[str, bool]:
        return {"gate": True}

    monkeypatch.setattr(confirmation, "audit", checks)
    review = gate.check_outputs(proof, replay, observed, detail)
    assert review["pooled_dedicated"] == "parity" and review["advance_to_independent_review"]
    assert not any(review[k] for k in ("live_authorized", "qualified", "eligible_for_ci"))
    assert review["exact"] == ledger.digest(observed)
    for row, key, bad in [
        (replay, "qualified", True),
        (observed, "comparisons", 2562047),
        (observed, "seed", "1" * 64),
        (detail, "tape_sha256", "f" * 64),
        (detail, "orders_sha256", "0" * 64),
        (detail, "groups", []),
        (replay, "simulation_pass", False),
    ]:
        old = row[key]
        row[key] = bad
        with pytest.raises(ValueError):
            gate.check_outputs(proof, replay, observed, detail)
        row[key] = old


def test_miss_requires_retention(monkeypatch: pytest.MonkeyPatch) -> None:
    proof, replay, observed, detail = synthetic()

    def miss(_: Row) -> dict[str, bool]:
        return {"gate": False}

    monkeypatch.setattr(confirmation, "audit", miss)
    replay.update(simulation_pass=False, checks=miss({}))
    review = gate.check_outputs(proof, replay, observed, detail)
    assert not review["advance_to_independent_review"]
    assert not review["qualified"] and not review["live_authorized"]


def test_no_coordinator_bypass(tmp_path: Path, users: custody.Trust) -> None:
    root = tmp_path.resolve()
    proof = dict(seed="d" * 64)
    digest = "b" * 64
    with pytest.raises(ValueError):
        gate.completed(root, users, "verify", proof, digest, status=0)
    done = gate.begin_attempt(root, users, "verify", proof)
    gate.save(done, dict(proof=proof, tapes=digest, status=4))
    gate.completed(root, users, "verify", proof, digest, status=4)
    with pytest.raises(ValueError):
        gate.completed(root, users, "verify", proof, digest, status=0)
    with pytest.raises(ValueError):
        gate.completed(root, users, "verify", proof, "a" * 64, status=4)
