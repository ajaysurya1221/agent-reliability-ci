"""Banking77 and CLINC150 receipt validation and replay on offline fixtures only."""

from __future__ import annotations

import json
from dataclasses import replace
from hashlib import sha256
from importlib.util import find_spec
from pathlib import Path

import pytest

from bench import sparse_live_replay as live
from bench.tuned.archive import dump
from bench.tuned.worlds import Round

CLOCK = "2026-12-15T00:00:00.000+00:00"
TASKS = [f"item-{i}" for i in range(204)]


def put(path: Path, data: live.Row) -> None:
    path.write_bytes(dump(data) + b"\n")


def fixture(
    root: Path, monkeypatch: pytest.MonkeyPatch, design: live.Design = live.BANKING
) -> live.Row:
    collector = b"offline collector"
    (root / "collector.py").write_bytes(collector)
    protocol = dict(
        version=design.version,
        task_ids=TASKS,
        body_sha256=["body"] * 204,
        gold=[design.classes] * 204,
        request=dict(model="fixture"),
        source_sha256=sha256(collector).hexdigest(),
    )
    put(root / "protocol.json", protocol)
    fingerprint = sha256(dump(protocol)).hexdigest()
    monkeypatch.setitem(live.DESIGNS, design.version, replace(design, protocol=fingerprint))
    prior = 0
    for stage in ("pilot", "study"):
        pilot = stage == "pilot"
        folder = root / stage
        (folder / "receipts").mkdir(parents=True)
        plan = dict(
            stage=stage,
            protocol_sha256=fingerprint,
            prior_nanodollars=prior,
            target=4 if pilot else 8000,
            rounds=1 if pilot else 20,
            tasks=4 if pilot else 200,
            workers=1 if pilot else design.workers,
            rps=2,
            started_utc=CLOCK,
        )
        put(folder / "schedule.json", plan)
        rows: list[live.Row] = []
        for i in range(200, 204) if pilot else range(design.error_limit):
            arm = "pilot" if pilot else "baseline"
            r = 0 if pilot else 1
            row: live.Row = dict(
                round=r,
                arm=arm,
                index=i,
                item_id=TASKS[i],
                body_sha256="body",
                protocol_sha256=fingerprint,
                started_utc=CLOCK,
            )
            if pilot:
                row.update(
                    outcome="PASS",
                    prediction=design.classes,
                    passed=True,
                    finish="stop",
                    model="fixture",
                    input_tokens=600,
                    output_tokens=1,
                    charged_nanodollars=241600,
                    http_status=200,
                    completion_sha256=f"{i:064x}",
                )
            else:
                row.update(
                    outcome="ERROR",
                    passed=None,
                    charged_nanodollars=live.RESERVE,
                    error="transport",
                )
            put(folder / "receipts" / f"{r:02d}-{arm}-{i:03d}.json", row)
            rows.append(row)
        prior += sum(row["charged_nanodollars"] for row in rows)
        put(
            folder / "summary.json",
            dict(
                **plan,
                done=len(rows),
                errors=0 if pilot else design.error_limit,
                complete=pilot,
                stopped="" if pilot else "infrastructure",
                finished_utc=CLOCK,
                rows_sha256=sha256(dump(rows)).hexdigest(),
                input_tokens=2400 if pilot else 0,
                output_tokens=4 if pilot else 0,
                charged_nanodollars=prior,
                charged_usd=prior / 1e9,
            ),
        )
    return protocol


def test_no_early_read(tmp_path: Path) -> None:
    (tmp_path / "protocol.json").write_text("unread")
    with pytest.raises(ValueError, match="not finalized"):
        live.replay(tmp_path)


def test_failed_collection_is_diagnostics_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fixture(tmp_path, monkeypatch)
    report = live.replay(tmp_path)
    assert report["status"] == "diagnostics_only"
    assert report["complete_rounds"] == 0 and report["excluded_study_attempts"] == 2
    assert len(report["study"]["errors"]) == 2 and "summary" not in report
    assert report["charged_usd"] == (241600 * 4 + 2 * live.RESERVE) / 1e9
    assert TASKS[0].encode() not in dump(report)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("input_tokens", 610),
        ("prediction", 6),
        ("item_id", "other"),
        ("passed", False),
        ("model", "different"),
        ("completion_sha256", "0" * 64),
        ("http_status", 502),
    ],
)
def test_tampered_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, field: str, value: object
) -> None:
    fixture(tmp_path, monkeypatch)
    receipt = tmp_path / "pilot" / "receipts" / "00-pilot-200.json"
    put(receipt, json.loads(receipt.read_bytes()) | {field: value})
    with pytest.raises(ValueError):
        live.replay(tmp_path)


def test_credential_free_protocol_and_policy_checks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    protocol = fixture(tmp_path, monkeypatch)
    put(tmp_path / "protocol.json", protocol | {"gold": [9] * 204})
    with pytest.raises(ValueError, match="protocol"):
        live.replay(tmp_path)
    monkeypatch.setattr(live, "BENCH", tmp_path)
    put(tmp_path / "sparse_lock.json", {})
    with pytest.raises(ValueError, match="lock"):
        live.policies(TASKS)


def test_contiguous_prefix_and_censoring() -> None:
    rows: list[live.Row] = [
        dict(outcome="PASS", passed=True, completion_sha256=str(i)) for i in range(1200)
    ]
    assert len(live.prefix(rows[:-1])) == 2
    rows[401]["completion_sha256"] = "12"
    assert len(live.prefix(rows)) == 1
    rows[800]["outcome"] = "ERROR"
    rows[401]["completion_sha256"] = "401"
    prefix = live.prefix(rows)
    assert len(prefix) == 2
    rule = live.build_rule("fixture", TASKS[:100], 20, margin=".02", bellman=True)
    score = live.score(rule, live.planted(prefix, TASKS[:100], 0))
    assert score["stop"] == "censored" and score["launches"] == 5
    with pytest.raises(ValueError, match="complete rounds"):
        live.compare(prefix, TASKS)


def test_hash_ranked_flips_are_nested_and_round_specific() -> None:
    base = (Round("1" * 200, "1101" * 50),) * 20
    small = live.planted(base, TASKS[:100], 2)
    large = live.planted(base, TASKS[:100], 4)
    for r, (a, b) in enumerate(zip(small, large, strict=True), 1):
        eligible = [i for i in range(100) if i % 4 != 2]
        ranked = sorted(
            eligible, key=lambda i, r=r: sha256(f"sparse-live/1|{r}|item-{i}".encode()).hexdigest()
        )
        assert a.old == b.old == "1" * 100
        assert {i for i in eligible if a.new[i] == "0"} == set(ranked[:2])
        assert {i for i in eligible if b.new[i] == "0"} == set(ranked[:4])
    with pytest.raises(ValueError, match="insufficient"):
        live.planted(base, TASKS[:100], 76)


@pytest.mark.skipif(find_spec("agentstats") is None, reason="requires isolated validator")
def test_installed_gate_and_both_real_rules() -> None:
    rows = (Round("11110" * 40, "11110" * 40),) * 20
    report = live.compare(rows, TASKS)
    assert len(report["scenarios"]) == 12
    for row in report["scenarios"].values():
        assert row["observed_loss"] == row["flips_per_round"] / row["tasks"]
        assert row["agentstats"]["launches"] == 20
        for method in ("sparse", "bellman"):
            assert row[method]["launches"] == 1 + 2 * row[method]["rounds"] <= 41
    assert TASKS[0].encode() not in dump(report)


def test_clinc_ledger_and_budget(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fixture(tmp_path, monkeypatch, live.CLINC)
    report = live.replay(tmp_path)
    assert len(report["study"]["errors"]) == 12
    assert report["status"] == "diagnostics_only"
    assert report["charged_usd"] == (241600 * 4 + 12 * live.RESERVE) / 1e9
    path = tmp_path / "study" / "schedule.json"
    put(path, json.loads(path.read_bytes()) | {"workers": 27})
    with pytest.raises(ValueError, match="schedule"):
        live.replay(tmp_path)


def test_missing_labels_are_retained_only_for_clinc() -> None:
    rows: list[live.Row] = [
        dict(outcome="PASS", passed=True, completion_sha256=str(i)) for i in range(900)
    ]
    for idx in (0, 1, 200, 202):
        rows[idx] = dict(outcome="ERROR", passed=None)
    assert not live.prefix(rows)
    kept = live.prefix(rows, live.CLINC)
    assert len(kept) == 2
    assert kept[0].old[:3] == "??1" and kept[0].new[:3] == "?1?"
    thin = live.planted(kept, TASKS[:100], 4, live.CLINC)
    valid = [i for i in range(100) if i not in (0, 2)]
    valid.sort(key=lambda i: sha256(f"sparse-clinc/1|1|item-{i}".encode()).digest())
    assert {i for i, x in enumerate(thin[0].new) if x == "0"} == set(valid[:4])
    assert thin[0].new[0] == thin[0].new[2] == "?"
    stats = live.describe(kept, 400)
    assert stats["baseline_missing"] == stats["candidate_missing"] == 2
    assert stats["observed_pairs"] == 397 and stats["observed_loss"] == 0
    assert stats["full_loss_bounds"] == [-2 / 400, 2 / 400]
    rule = live.build_rule("fixture", TASKS[:100], 20, margin=".02", sparse=True)
    outcome = live.score(rule, thin)
    assert outcome["missing_arms"] == 4 and outcome["missing_pairs"] == 3


@pytest.mark.skipif(find_spec("agentstats") is None, reason="requires isolated validator")
def test_installed_clinc_gate_with_missing_labels() -> None:
    data = (Round("?1" + "1" * 198, "1?" + "1" * 198),) + (Round("1" * 200, "1" * 200),) * 9
    result = live.compare(data, TASKS, live.CLINC)
    for row in result["scenarios"].values():
        for method in live.METHODS:
            assert row[method]["missing_arms"] == 2
            assert row[method]["verdict"] in ("PASS", "BLOCK", "INCONCLUSIVE", "ERROR")
