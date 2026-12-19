"""Independent study verification uses private fixtures only."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from bench import ledger_crosscheck as audit
from bench import ledger_draw, ledger_results, ledger_study


def test_all_available_precision_draws_and_baseline_disagreement() -> None:
    assert audit.historical_precision() == [166, 382, 406]
    assert audit.disagreement() == pytest.approx({"A": 1 / 15, "B": 0.02, "D": 0.004944624})


def test_exhaustive_windows_include_interior_and_cold_start() -> None:
    audit.windows([3] * 4 + [41] * 2 + [37, 21], 60)
    # Every prefix is below 20K, yet this interior block spends 60 + 3 excess.
    with pytest.raises(ArithmeticError, match="window"):
        audit.windows([3] * 4 + [41] * 3 + [3] * 5, 60)
    with pytest.raises(ArithmeticError, match="empty-start"):
        audit.windows([21, 3], 60)


def test_causality_error_credit_and_exact_at_cap() -> None:
    # An early error earns nothing. A late error remains unseen. Spending 21
    # on an exact error must debit the one saved launch again.
    cases = [[3, 3], [23, 3], [21, 3], [21, 0], [21, 0], [19, 2]]
    rows = [[*c, 5, 1, 1] for c in cases]
    order = list(range(len(rows)))
    assert audit.scalar(rows, order) == ([3, 1, 3, 1, 0, 2], [3, 19, 21, 19, 21, 19])
    rows[1][1] = 2  # An unseen success is censored exactly like an unseen error.
    assert audit.scalar(rows, order) == ([3, 1, 3, 1, 0, 2], [3, 19, 21, 19, 21, 19])
    assert audit.scalar(rows[:3], order[:3], legacy=True) == ([3, 1, 1], [3, 19, 19])
    with pytest.raises(ValueError, match="permutation"):
        audit.scalar(rows, [1] * len(rows))
    rows[0][2] = 4
    with pytest.raises(ValueError, match="natural cost"):
        audit.scalar(rows, order)


def test_random_orders_and_tampered_projector(monkeypatch: pytest.MonkeyPatch) -> None:
    np: Any = pytest.importorskip("numpy")
    rng = np.random.default_rng(87322319)
    rows = rng.integers(0, 4, size=(5, 200, 5), dtype=np.uint8)
    for i in (0, 2):
        rows[:, :, i] = rng.choice(np.arange(3, 42, 2), size=(5, 200))
    order = rng.permuted(np.tile(np.arange(200), (5, 1)), axis=1)
    verdict, cost = audit.check_streams(rows, order)
    assert len(verdict) == len(cost) == 5
    with pytest.raises(ValueError, match="plain"):
        audit.check_streams(np.ma.array(rows, mask=False), order)
    with pytest.raises(ValueError, match="plain"):
        audit.check_streams(rows, np.ma.array(order, mask=False))
    real = ledger_results.project

    def wrong(*args: Any) -> tuple[Any, Any]:
        v, c = real(*args)
        c[0, 1] = 0
        return v, c

    monkeypatch.setattr(ledger_results, "project", wrong)
    with pytest.raises(ArithmeticError, match="scalar projection"):
        audit.check_streams(rows, order)


def test_verify_explicit_masks_and_reject_tampered_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    np: Any = pytest.importorskip("numpy")
    pytest.importorskip("agentstats")
    pytest.importorskip("scipy")
    cell = next(r for r in ledger_study.roster(True)["outside"] if r["family"] == "missing")
    cells = [cell]

    def roster(trial: bool) -> dict[str, list[dict[str, Any]]]:
        assert trial
        return {"outside": cells}

    monkeypatch.setattr(ledger_study, "roster", roster)
    seed = sha256(b"crosscheck-fixture").hexdigest()
    protocol = dict(trial=True, counts={"outside": 4}, domain="test-only")
    doc = dict(registration="fixture", protocol=protocol)
    (job,) = ledger_study.jobs(doc, seed, tmp_path)
    job.path.parent.mkdir()
    raw = ledger_draw.generate(cell, job.seed, job.count)
    salt = bytes.fromhex(job.seed)
    digest = sha256(salt + raw).digest()
    job.path.write_bytes(salt + digest + raw)
    rows = np.frombuffer(raw, dtype=np.uint8).reshape(4, 1, 5)
    summary = ledger_results.summarize("outside", cells, rows, seed)
    report = dict(
        registration="fixture", seed=seed, tapes=digest.hex(), results={"outside": summary}
    )
    path = tmp_path / "results.json"
    path.write_bytes(ledger_study.encode(report))
    assert audit.audit_samples(doc, seed, tmp_path)["outside"]["streams"] == 4
    report["tapes"] = ""
    path.write_text(json.dumps(report), encoding="utf-8")
    with pytest.raises(ValueError, match="digest mismatch"):
        audit.audit_samples(doc, seed, tmp_path)
    changed = bytes([raw[0] ^ 2]) + raw[1:]
    job.path.write_bytes(salt + digest + changed)
    with pytest.raises(ValueError, match="shard seal"):
        audit.audit_samples(doc, seed, tmp_path)
    job.path.write_bytes(salt + sha256(salt + changed).digest() + changed)
    with pytest.raises(ArithmeticError, match="masked Apex"):
        audit.audit_samples(doc, seed, tmp_path)
