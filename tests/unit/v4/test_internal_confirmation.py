"""Non-scoring custody, corruption and exact veto boundaries."""

import gzip
import shutil
from pathlib import Path
from typing import NoReturn

import pytest

from bench import ledger_study as ledger
from bench.v4 import confirmation
from bench.v4.assurance97 import custody, gate, terminal
from bench.v4.internal_rehearsal import capacity
from bench.v4.internal_rehearsal import confirmation as fixture

PROOF = dict(domain=fixture.DOMAIN, seed=ledger.digest(fixture.DOMAIN))
TAPES = ledger.digest(PROOF)


def test_fixture_gates() -> None:
    assert fixture.thresholds() == 14


def test_disjoint_salts_and_archive(tmp_path: Path) -> None:
    jobs = capacity.layout(tmp_path)
    assert len(jobs) == 6
    original = next(confirmation.jobs(tmp_path, TAPES))
    with pytest.raises(ValueError, match="non-fixture"):
        capacity.generate(original)
    assert not list(tmp_path.iterdir())


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    if not shutil.which("ssh-keygen"):
        pytest.skip("needs OpenSSH")
    return tmp_path.resolve()


def test_rehearsal_denies_admission(folder: Path) -> None:
    result = fixture.rehearse(folder)
    assert result["production_admission_rejected"] is True
    assert result["interrupted_verification_reconciled"] is True
    assert not any(result[k] for k in ("live_authorized", "qualified", "eligible_for_ci"))
    with pytest.raises(ValueError, match="new external"):
        fixture.rehearse(folder)


def test_reject_unsigned_then_changed_stranded_result(folder: Path) -> None:
    trust = fixture.keys(folder)
    gate.save(folder / "fixture.json", dict(domain=fixture.DOMAIN))
    target = folder / "result.gz"
    collect = gate.begin_attempt(folder, trust, "collect", PROOF)
    gate.save(collect, dict(proof=PROOF, tapes=TAPES))
    original = gzip.compress(b"unchanged")
    target.write_bytes(original)

    def different(path: Path) -> int:
        path.write_bytes(gzip.compress(b"different"))
        return 0

    with pytest.raises(ValueError, match="untracked"):
        gate.verify_attempt(folder, trust, PROOF, TAPES, target, different)
    receipt = gate.begin_attempt(folder, trust, "verify", PROOF)
    with pytest.raises(OSError):
        gate.verify_attempt(folder, trust, PROOF, TAPES, target, different)
    fixture.attest(folder, receipt.with_suffix(".start"))
    with pytest.raises(ValueError, match="differs"):
        gate.verify_attempt(folder, trust, PROOF, TAPES, target, different)
    assert target.read_bytes() == original
    assert (folder / "verify-0002.invalid").is_file()
    with pytest.raises(ValueError, match="quarantined"):
        gate.verify_attempt(folder, trust, PROOF, TAPES, target, different)


@pytest.mark.parametrize(
    "error,marker,status",
    [
        (ArithmeticError("byte mismatch"), "invalid", 3),
        (terminal.ExactnessVeto("scalar disagreement"), "veto", 4),
    ],
)
def test_observer_stops(folder: Path, error: ArithmeticError, marker: str, status: int) -> None:
    trust = fixture.keys(folder)

    def observe() -> NoReturn:
        raise error

    with pytest.raises(type(error)):
        gate.observe_attempt(folder, trust, PROOF, TAPES, observe)
    assert custody.record(folder / ("observe-0001." + marker))["status"] == status
    with pytest.raises(ValueError, match="quarantined"):
        gate.begin_attempt(folder, trust, "observe", PROOF)


def test_observer_infrastructure_and_changed_receipt(folder: Path) -> None:
    trust = fixture.keys(folder)
    gate.save(folder / "fixture.json", dict(domain=fixture.DOMAIN))
    gate.begin_attempt(folder, trust, "observe", PROOF)
    fixture.attest(folder, folder / "observe-0001.start")
    review = dict(domain=fixture.DOMAIN, advance_to_independent_review=False)
    assert gate.observe_attempt(folder, trust, PROOF, TAPES, lambda: review) == 4
    gate.completed(folder, trust, "observe", PROOF, TAPES, status=4, review=review)
    with pytest.raises(ValueError, match="checkpoint"):
        gate.completed(folder, trust, "observe", PROOF, TAPES, status=4, review={})
    (folder / "observe-0001.log").unlink()
    with pytest.raises(OSError):
        gate.completed(folder, trust, "observe", PROOF, TAPES, status=4, review=review)
