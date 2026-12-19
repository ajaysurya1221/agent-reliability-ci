"""Synthetic inputs only. These checks cannot generate a confirmation receipt."""

from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from unittest.mock import Mock

import pytest

from bench.frontier import control as frontier
from bench.low_study import Job
from bench.sparse_arrays import Design
from bench.v4 import confirmation, control, draw
from bench.v4.assurance97 import exact, terminal
from bench.v4.reports import archive
from tests.unit.v4.test_archive_witness import RANDOM, ROUND, synthetic_lock

SEED = archive.digest(exact.DOMAIN + "/non-scoring-smoke/1")


def job(section: str, index: int, count: int) -> Job:
    spec = confirmation.roster()[section][index]
    return Job(
        section,
        index,
        0,
        count,
        archive.digest([SEED, section, index, 0]),
        spec,
        Path(),
        ("bellman-5",),
    )


def raw_shard(j: Job) -> bytes:
    pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    pytest.importorskip("agentstats")
    data = draw.generate((j.spec, int(j.seed, 16), j.count, control.OPTIONS["bellman"]))
    salt = bytes.fromhex(j.seed)
    return salt + sha256(salt + data.tobytes()).digest() + data.tobytes()


def test_distinct_indices_match_canonical_hash() -> None:
    j = job("low", 5, 10_000)
    ranked = sorted(
        (archive.digest([exact.DOMAIN, SEED, "low", 5, 0, i]), i) for i in range(10_000)
    )
    selected = exact.indices(SEED, j)
    assert selected == tuple(sorted(i for _, i in ranked[:8]))
    assert selected == (495, 723, 3710, 4319, 4618, 5741, 5977, 9359)
    for other in (replace(j, index=6), replace(j, offset=10_000), replace(j, section="stress")):
        assert selected != exact.indices(SEED, other)
    assert selected != exact.indices("a" * 64, j)
    with pytest.raises(ValueError, match="short sample"):
        exact.indices(SEED, replace(j, count=7))


def test_true_size_regeneration_and_evidence_hash() -> None:
    j = job("low", 5, 10_000)
    raw = raw_shard(j)
    sample = exact.from_tape(SEED, j, raw)
    receipt, checked = exact.inspect(sample)
    assert checked == 8 * 2 * 12
    witness = sha256(bytes.fromhex(j.seed))
    for i, record in sample.records:
        assert record == raw[64 + 70 * i : 64 + 70 * (i + 1)]
        witness.update(i.to_bytes(4, "big") + record)
    assert receipt == witness.digest()
    with pytest.raises(ValueError, match="bad row sample"):
        exact.inspect(exact.Sample(j, sample.records[:1] * 8))
    with pytest.raises(ValueError, match="incomplete"):
        exact.inspect(exact.Sample(j, (*sample.records[:-1], (10_000, bytes(70)))))


@pytest.mark.parametrize(
    ("section", "index"),
    [
        ("stress", 0),
        ("historical", 0),
        ("other", 0),
        ("outside", 42),
        ("boundary", 0),
        ("boundary", 15),
    ],
)
def test_other_generators_including_missing(section: str, index: int) -> None:
    j = job(section, index, 9)
    if section == "outside":
        assert j.spec["family"] == "missing"
    assert exact.inspect(exact.from_tape(SEED, j, raw_shard(j)))[1] == 192


def test_rehashed_row_tampering_is_detected() -> None:
    j = job("low", 5, 9)
    raw = raw_shard(j)
    first = 64 + 70 * min(exact.indices(SEED, j))
    for col, match in (
        (0, "Apex"),
        (1, "Apex"),
        (21, "direct cap 9"),
        (32, "direct cap 20"),
        (33, "local cap 9"),
        (44, "local cap 20"),
        (69, "history"),
    ):
        corrupt = bytearray(raw)
        corrupt[first + col] ^= 1
        with pytest.raises(ValueError, match="checksum"):
            exact.from_tape(SEED, j, bytes(corrupt))
        corrupt[32:64] = sha256(raw[:32] + corrupt[64:]).digest()
        with pytest.raises(ArithmeticError, match=match):
            exact.inspect(exact.from_tape(SEED, j, bytes(corrupt)))
    for altered in (raw[:-1], raw + b"x", bytes(32) + raw[32:]):
        with pytest.raises(ValueError, match="identity"):
            exact.from_tape(SEED, j, altered)


def test_simultaneous_missing_and_block_gives_prior_error() -> None:
    d = Design("oof-D", 100, 2)
    rows = [[(1, 0)] * 80 + [(None, None)] * 20] * 20
    record = bytearray(70)
    record[:2] = bytes([3, 0])  # Legacy BLOCK.
    record[21:45] = bytes([5 + 3] * 24)  # Both new paths give ERROR.
    record[69] = 2
    assert exact.check_row(d, rows, bytes(record), "conflict") == 24
    record[69] = 0
    with pytest.raises(ArithmeticError, match="missingness"):
        exact.check_row(d, rows, bytes(record), "conflict")


def test_dispatch_uses_final_actions_instead_of_ordinary_stakes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    np = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    monkeypatch.setattr(control, "fit", Mock(side_effect=AssertionError("must not refit")))
    assert terminal.check() == 30_816
    loss, dp = np.array([55]), np.array([20])
    a, b, v = control.decide(200, 2, 19, loss, loss, dp, dp, terminal.VARIANT, 20)
    assert (a[0], b[0], v[0]) == (23, 24, 4038)
    assert control.choose(200, 2, 19, 55, 55, 20, 20, terminal.VARIANT, 20) == (-29, -44, 4038)
    monkeypatch.setattr(frontier, "final_table", Mock(return_value=np.zeros((2, 321))))
    with pytest.raises(ArithmeticError, match="terminal dispatch"):
        terminal.check()


def test_changed_block_cached_or_not(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    terminal.check_policy()
    fake = tmp_path / "forged"
    fake.write_bytes(bytes(len(control.packed())))
    monkeypatch.setattr(control, "BLOCK", fake)
    with pytest.raises(ValueError, match="packed"):
        terminal.check_policy()


def test_cli_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    lock = tmp_path.resolve() / "synthetic.json"
    reg = synthetic_lock(lock)
    args = [
        "--snapshot",
        str(tmp_path.resolve()),
        "--lock",
        str(lock),
        "--registration",
        reg,
        "--round",
        str(ROUND),
        "--randomness",
        RANDOM,
        "--tape-sha256",
        "d" * 64,
    ]
    assert exact.main(args) == 3
    assert "inventory" in capsys.readouterr().err
    assert exact.main([*args, "--workers", "0"]) == 3
    assert "worker count" in capsys.readouterr().err
    monkeypatch.setattr(exact, "audit", Mock(side_effect=ArithmeticError("divergent")))
    assert exact.main(args) == 4
    result = capsys.readouterr()
    assert "divergent" in result.err and not result.out
