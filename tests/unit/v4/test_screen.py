"""Offline only. Synthetic timestamps, beacon bytes and fake verification processes."""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

import pytest

from bench import ledger_study as ledger
from bench.frontier import selection
from bench.frontier.beacon import publication
from bench.v4 import draw, planning, rehearsal, screen

NUMBER = publication.ROUND + 1
COMMIT = "a" * 40


def test_scope_and_unknown_holdout() -> None:
    a = planning.record()
    subset = a["rehearsal"]
    assert len(subset["checks"]) == 17
    assert subset["projected_screen_subset"] and subset["lowest"] == subset["guard"] == 0.953373
    assert subset["transport"] == "unmeasured generator holdout"
    assert a["unresolved_error_bounds"] == 52 and a["unresolved_historical_guards"] == 11
    assert not a["qualified"] and not a["live_authorized"] and a["selected"] is None
    assert a["excluded_prior_rounds"][-1] == publication.ROUND
    assert screen.PREVIOUS_ROUND == publication.ROUND
    assert screen.PREVIOUS_DIGEST == publication.REGISTRATION_DIGEST
    checks = a["pooled_retention"]["observed"]
    assert checks["low"]["retention"] and not checks["stress"]["retention"]
    assert not checks["low"]["raw_parity_or_lead"]
    assert not any("transport" in k for k in a["consumed"])
    raw = selection.read(planning.DEV / "rehearsal-result.json")
    raw["selected"] = "bellman-5"
    with pytest.raises(ValueError, match="changed"):
        planning.forecast(raw)


def test_no_reuse_and_no_late_registration() -> None:
    for n in (False, 0, publication.ROUND, 2**32):
        with pytest.raises(ValueError):
            screen.scheduled(n)
    epoch = screen.scheduled(NUMBER)
    screen.future(NUMBER, epoch - 1)
    for t in (epoch, epoch + 1, True):
        with pytest.raises(ValueError):
            screen.future(NUMBER, t)


def test_publication_must_bind_commit_branch_and_time() -> None:
    def timestamp(offset: int) -> str:
        return datetime.fromtimestamp(screen.scheduled(NUMBER) + offset, UTC).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )

    event = dict(
        ref=screen.BRANCH,
        after=COMMIT,
        before="b" * 40,
        activity_type="push",
        id=100,
        timestamp=timestamp(-1),
    )
    screen.check_event(event, NUMBER, COMMIT)
    for key, value in [
        ("timestamp", timestamp(0)),
        ("timestamp", timestamp(1)),
        ("activity_type", "force_push"),
        ("id", True),
        ("before", "0" * 40),
        ("after", "e" * 40),
        ("ref", "refs/heads/main"),
    ]:
        with pytest.raises(ValueError):
            screen.check_event({**event, key: value}, NUMBER, COMMIT)


def sample() -> bytes:
    signature = "ab" * 96
    return ledger.encode(
        dict(
            round=NUMBER,
            previous_signature="33" * 96,
            signature=signature,
            randomness=sha256(bytes.fromhex(signature)).hexdigest(),
        )
    )


def test_duplicate_keys_and_malformed_beacon() -> None:
    raw = sample()
    assert screen.parse_capture(raw, NUMBER)["round"] == NUMBER
    for bad in (
        raw + b" " * 4097,
        raw.replace(b"ab", b"Ac", 1),
        b'{"round":2,' + raw[1:],
        raw.replace(b'{"', b'{"x":0,"'),
    ):
        with pytest.raises(ValueError):
            screen.parse_capture(bad, NUMBER)


def test_capture_equality_and_both_signature_checks(tmp_path: Path) -> None:
    a, b = (tmp_path / f"{host}.json" for host in ("api.drand.sh", "api2.drand.sh"))
    a.write_bytes(sample())
    b.write_bytes(sample() + b"\n")
    with pytest.raises(ValueError, match="mismatched"):
        screen.verify_captures(tmp_path, NUMBER, tmp_path)
    b.write_bytes(sample())
    good = f"{NUMBER} BLS verified, both altered messages rejected\n".encode()
    with patch("subprocess.run", return_value=CompletedProcess([], 0, good, b"")) as run:
        assert screen.verify_captures(tmp_path, NUMBER, tmp_path)[1] == sha256(sample()).hexdigest()
        assert run.call_count == 2
        assert all(k.kwargs["input"] == sample() for k in run.call_args_list)
    with (
        patch(
            "subprocess.run",
            side_effect=[
                CompletedProcess([], 0, good, b""),
                CompletedProcess([], 1, b"", b"invalid"),
            ],
        ),
        pytest.raises(ValueError, match="authentication"),
    ):
        screen.verify_captures(tmp_path, NUMBER, tmp_path)


def test_prospective_requires_transport_and_cannot_qualify() -> None:
    doc = selection.read(planning.DEV / "rehearsal-result.json")
    with pytest.raises(ValueError, match="incomplete"):
        screen.decision({"registration": "d" * 64}, COMMIT, "2" * 64, "4" * 64, doc["studies"])
    for failures in ([], ["miss"]):
        with patch("bench.frontier.selection.assess", return_value=failures):
            result = screen.decision({"registration": "d" * 64}, COMMIT, "2" * 64, "4" * 64, {})
            assert (result["selected"] == "bellman-5") == (not failures)
            assert not result["qualified"] and not result["live_authorized"]


def test_audit_regenerates_all_draws_and_rejects_transplants(tmp_path: Path) -> None:
    registration = dict(protocol=dict(round=NUMBER), registration="1" * 64)
    root = tmp_path.resolve()
    (root / "registration.json").write_bytes(ledger.encode(registration))
    for name in ("activity.json", "api.drand.sh.json", "api2.drand.sh.json"):
        (root / name).write_bytes(b"fixture")
    cases = {k: {"tape_sha256": ledger.digest(k)} for k in selection.SIZES}
    with (
        patch("bench.v4.screen.make_lock", return_value=registration),
        patch("bench.v4.screen.check_publication", return_value=COMMIT),
        patch("bench.v4.screen.verify_captures", return_value=("2" * 64, "3" * 64)),
        patch("bench.v4.screen.ProcessPoolExecutor"),
        patch("bench.frontier.selection.assess", return_value=[]),
        patch("bench.v4.rehearsal.experiment", side_effect=list(cases.values()) * 3) as draws,
    ):
        assert screen.run_screen(root, root, 1, False) == 0
        assert screen.run_screen(root, root, 1, True) == 0
        result = root / "result.json"
        fake = selection.read(result)
        fake["studies"]["mixed"]["tape_sha256"] = "e" * 64
        result.write_bytes(ledger.encode(fake))
        with pytest.raises(ValueError, match="inconsistent screen"):
            screen.run_screen(root, root, 1, True)
        assert draws.call_count == 3 * len(selection.SIZES)


def test_reject_worker_batch_loss_broadcast_and_conversion() -> None:
    np = pytest.importorskip("numpy")
    for batches in (
        [],
        [np.zeros((0, draw.WIDTH), np.uint8)],
        [np.zeros((1, 1), np.uint8)],
        [np.zeros((1, draw.WIDTH), np.float64)],
    ):
        with (
            ProcessPoolExecutor(1) as pool,
            patch.object(pool, "map", return_value=iter(batches)),
            pytest.raises(ValueError),
        ):
            rehearsal.experiment(pool, "historical", 1, 78004)


def test_first_registration_is_only_change_in_standalone_push(tmp_path: Path) -> None:
    path = "bench/v4/evidence/registration.json"
    before = "b" * 40
    event = dict(before=before, after=COMMIT)
    outputs = [b"false", before.encode(), b"", b"A\t" + path.encode()]
    with patch("subprocess.check_output", side_effect=outputs):
        screen.first_introduction(tmp_path, event, path)
    for i, wrong in enumerate([b"true", COMMIT.encode(), b"f" * 40, outputs[3] + b"\nM\tother"]):
        bad = outputs.copy()
        bad[i] = wrong
        with (
            patch("subprocess.check_output", side_effect=bad),
            pytest.raises(ValueError, match="first introduction"),
        ):
            screen.first_introduction(tmp_path, event, path)
