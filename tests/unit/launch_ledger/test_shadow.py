"""Synthetic offline inputs only. The runner/manifest round trip uses POSIX facilities."""

import json
import os
import shlex
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from arci.change_manifest import ManifestCheck
from arci.hashing import hash_bytes
from bench import ledger_shadow


def _index(path: Path, entries: list[dict[str, object]]) -> list[str]:
    path.write_text(json.dumps({"schema": "arci-ledger-shadow/1", "campaigns": entries}))
    return [str(path), "--index-sha256", hash_bytes(path.read_bytes())]


def _entry(directory: Path, i: int) -> dict[str, object]:
    return dict(
        sequence=i,
        directory=directory.name,
        manifest_sha256=hash_bytes((directory / "manifest.json").read_bytes()),
    )


def _report(verdict: str, n: int, rounds: int, cluster: str | None = "none") -> SimpleNamespace:
    history = [SimpleNamespace(verdict="INCONCLUSIVE") for _ in range(rounds)]
    if n == 1 + 2 * rounds and history:
        history[-1].verdict = verdict
    return SimpleNamespace(
        verdict=verdict,
        pairs=rounds * 100,
        cluster=cluster,
        rounds=rounds,
        budget=SimpleNamespace(launches=n, caps={}, reasons=[]),
        history=history,
    )


def _roster(
    root: Path, monkeypatch: pytest.MonkeyPatch, *reports: SimpleNamespace
) -> list[dict[str, object]]:
    entries: list[dict[str, object]] = []
    for i in range(1, len(reports) + 1):
        directory = root / f"private-job-{i}"
        directory.mkdir()
        (directory / "manifest.json").write_text(str(i))
        entries.append(_entry(directory, i))

    def manifest(directory: Path, *, expected_sha256: str) -> ManifestCheck:
        raw = (directory / "manifest.json").read_bytes()
        if expected_sha256 != hash_bytes(raw):
            raise ValueError(f"Private information {directory!s}")
        stamp = f"2026-01-01T00:00:{int(raw):02}+00:00"
        source = json.dumps({"started_at": stamp}).encode()
        evidence = {"provenance.json": source}
        if reports[int(raw) - 1].cluster is not None:
            evidence["plan.json"] = json.dumps({"tasks": list(map(str, range(100)))}).encode()
        return ManifestCheck("", "", {}, {}, evidence)

    def report(directory: Path, *, redact_task_ids: bool) -> tuple[SimpleNamespace, tuple[()]]:
        assert redact_task_ids
        return reports[int((directory / "manifest.json").read_bytes()) - 1], ()

    monkeypatch.setattr(ledger_shadow, "verify_manifest", manifest)
    monkeypatch.setattr(ledger_shadow, "verified_report", report)
    return entries


def test_count_errors_and_replay_only_admitted_prefix(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    entries = _roster(
        tmp_path,
        monkeypatch,
        _report("ERROR", 1, 0, None),
        _report("ERROR", 2, 0),
        _report("ERROR", 20, 9),
        _report("PASS", 21, 10, "round"),
        _report("BLOCK", 41, 20),
        _report("ERROR", 5, 2),
        _report("INCONCLUSIVE", 3, 1),
        _report("PASS", 37, 18),
    )
    args = _index(tmp_path / "private-index.json", entries)
    assert ledger_shadow.main(args) == 4
    stdout, stderr = capsys.readouterr()
    assert not stderr and "private" not in stdout
    result = json.loads(stdout)
    assert result["opening"] == 0 and result["closing"] == 1
    assert result["max_window_excess"] == 17
    assert result["cold_start"]["1"]["balance"] == 0
    assert result["cold_start"]["5"]["balance"] == 1
    total = result["total"]
    assert total["source_errors"] == 4 and total["projected_errors"] == 3
    assert total["retained"] == 2 and total["decisive"] == 3 and total["lost"] == 1
    assert total["retention"] == 2 / 3 and total["truncated"] == 2
    assert total["reference_launches"] == 130 and total["ledger_launches"] == 107
    by = result["by"]
    assert by["size"]["100"]["campaigns"] == 7
    assert by["size"]["unknown"]["campaigns"] == 1
    assert by["cluster"]["round"]["retained"] == 1
    assert by["reference_verdict"]["BLOCK"]["retained"] == 0
    assert by["opening_balance"]["0"]["campaigns"] == 4
    assert by["stop"]["ledger_budget"]["lost"] == 1
    assert by["stop"]["cap"]["campaigns"] == 1


@pytest.mark.parametrize(
    "fault",
    [
        "index",
        "sequence",
        "duplicate",
        "reorder",
        "skipped",
        "digest",
        "missing",
        "launches",
        "censored",
        "history",
        "partial",
        "cancelled",
        "error-count",
        "cluster",
    ],
)
def test_bad_evidence_aborts_whole_study_without_disclosure(
    fault: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    last = _report("PASS", 5, 2)
    entries = _roster(tmp_path, monkeypatch, _report("BLOCK", 3, 1), last)
    tail = entries[-1]
    if fault == "sequence":
        tail["sequence"] = 3
    elif fault == "duplicate":
        tail["manifest_sha256"] = entries[0]["manifest_sha256"]
    elif fault == "reorder":
        entries.reverse()
        entries[0]["sequence"], entries[1]["sequence"] = 1, 2
    elif fault == "skipped":
        tail["error"] = True
    elif fault == "digest":
        tail["manifest_sha256"] = "0" * 64
    elif fault == "missing":
        tail["directory"] = "missing-private-directory"
    elif fault == "launches":
        last.budget.launches = 4
    elif fault == "censored":
        last.budget.caps = {"max_launches": "5"}
    elif fault == "history":
        last.history[0].verdict = "BLOCK"
    elif fault == "partial":
        last.history.pop()
    elif fault == "cancelled":
        last.verdict = "CANCELLED"
    elif fault == "error-count":
        last.verdict, last.budget.launches = "ERROR", 8
    elif fault == "cluster":
        last.cluster = "private-value"
    args = _index(tmp_path / "private-index.json", entries)
    if fault == "index":
        args[-1] = "0" * 64
    assert ledger_shadow.main(args) == 3
    stdout, stderr = capsys.readouterr()
    assert not stdout and stderr == "Invalid or incomplete shadow evidence.\n"


@pytest.mark.parametrize(
    ("total", "decisive", "lost", "miss"),
    [
        (1000, 100, 0, None),
        (1000, 100, 5, "retention_confidence"),
        (1000, 100, 1, "retention_confidence"),
        (1000, 131, 1, "retention_confidence"),
        (1000, 132, 1, None),
        (1000, 169, 2, None),
        (1000, 800, 3, "absolute_confidence"),
        (1000, 1000, 26, "absolute_loss"),
        (999, 100, 5, "coverage"),
        (1000, 99, 0, "decisive"),
        (1000, 100, 6, "retention"),
        (1000, 0, 0, "retention"),
    ],
)
def test_thresholds(
    total: int,
    decisive: int,
    lost: int,
    miss: str | None,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def row(n: int, verdict: str) -> SimpleNamespace:
        return SimpleNamespace(
            tasks=50,
            cluster="round",
            verdict=verdict,
            attempts=n,
            history=("INCONCLUSIVE",) * ((n - 3) // 2) + (verdict,),
        )

    # Every long campaign at the empty start loses its round-20 crossing.
    rows = (
        [row(41, "PASS")] * lost
        + [row(3, "BLOCK")] * (decisive - lost)
        + [row(3, "INCONCLUSIVE")] * (total - decisive)
    )

    def stream(*_: object) -> list[SimpleNamespace]:
        return rows

    monkeypatch.setattr(ledger_shadow, "_load", stream)
    assert ledger_shadow.main(["private", "--index-sha256", "test"]) == (0 if miss is None else 4)
    result = json.loads(capsys.readouterr().out)
    assert result["shadow_pass"] is (miss is None)
    if miss:
        assert not result["gates"][miss]
    assert result["total"]["lost"] == lost
    assert result["total"]["retention"] == ((decisive - lost) / decisive if decisive else None)
    assert result["cold_start"]["100"]["campaigns"] == 100


@pytest.mark.skipif(os.name != "posix", reason="released runner requires POSIX")
def test_real_verifier_and_unchanged_evidence(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from arci.cli import main

    cmd = shlex.join([sys.executable, "-m", "arci.examples.change_fixture"])
    root = tmp_path / "private"
    assert (
        main(
            [
                "check-change",
                "--baseline",
                cmd + " old {out}",
                "--candidate",
                cmd + " new {out}",
                "--format",
                "jsonl",
                "--out-dir",
                str(root),
                "--provenance",
            ]
        )
        == 1
    )
    capsys.readouterr()
    args = _index(tmp_path / "private-index.json", [_entry(root, 1)])
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    assert ledger_shadow.main(args) == 4
    result = json.loads(capsys.readouterr().out)
    assert result["total"]["ledger_launches"] == 3 and result["total"]["retained"] == 1
    assert before == {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    (root / "rule.yaml").write_text("private tamper")
    assert ledger_shadow.main(args) == 3
    assert "private" not in capsys.readouterr().err


@pytest.mark.parametrize("counts", [(1000, 100, 101), (1, 2, 1), (0, 0, -1), (1, 1, True)])
def test_retention_rejects_impossible_counts(counts: tuple[int, int, int]) -> None:
    with pytest.raises(ValueError, match="shadow counts"):
        ledger_shadow.retention_gates(*counts)


def test_retention_fixed_thresholds_match_product() -> None:
    from fractions import Fraction

    for total, decisive in ((0, 0), (1000, 100), (1000, 900), (2000, 900)):
        for lost in range(min(15, decisive + 1)):
            gates = ledger_shadow.retention_gates(total, decisive, decisive - lost)
            for key, h, r in (
                ("retention_confidence", decisive, Fraction(1, 20)),
                ("absolute_confidence", total, Fraction(1, 100)),
            ):
                product = (1 + Fraction(4, 5) * r) ** (h - lost) * (
                    1 + Fraction(4, 5) * (r - 1)
                ) ** lost
                assert gates[key] == (product >= 40)
