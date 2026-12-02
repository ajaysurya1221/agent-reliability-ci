"""Run the registered campaign, admission checks, and offline replay through their CLIs."""

import hashlib
import json
import os
import shlex
import subprocess
import sys
import zlib
from pathlib import Path

import pytest

from arci.change_budget import Budget, BudgetTracker
from arci.change_manifest import stage_evidence, write_manifest
from arci.change_report import build_report, markdown
from arci.change_rule import ChangeDecision
from arci.cli import main
from arci.importers.claude_plugin_eval import launch_cost
from arci.outcome_schema import OutcomeDecision
from tests.unit.change.test_change_claude_plugin_eval import COPY, prepare


def fixture(root: Path, *options: str, candidate: str = "old") -> int:
    cmd = shlex.join([sys.executable, "-m", "arci.examples.change_fixture"])
    return main(
        [
            "check-change",
            "--baseline",
            cmd + " old {out}",
            "--candidate",
            cmd + f" {candidate} {{out}}",
            "--format",
            "jsonl",
            "--out-dir",
            str(root),
            *options,
        ]
    )


@pytest.mark.parametrize(("version", "code", "rounds"), [("old", 0, 4), ("new", 1, 1)])
def test_provenance_alone_preserves_each_v1_decision(
    tmp_path: Path, version: str, code: int, rounds: int
) -> None:
    old, new = tmp_path / "v1", tmp_path / "v2"
    assert (
        fixture(old, candidate=version) == fixture(new, "--provenance", candidate=version) == code
    )
    for r in range(1, rounds + 1):
        path = f"round-{r:03d}/decision.json"
        v1 = OutcomeDecision.model_validate_json((old / path).read_bytes())
        v2 = ChangeDecision.model_validate_json((new / path).read_bytes())
        assert (
            v2.rule and v2.rule.cluster == "none" and v2.rule.floor is None and not v2.rule.critical
        )
        assert v1.validate_seal() and v2.validate_seal()
        assert (v1.verdict, v1.tasks, v1.round_digests) == (v2.verdict, v2.tasks, v2.round_digests)
        for a, b in zip(v1.history, v2.history, strict=True):
            assert (a.round, a.pass_wealth, a.block_wealth, a.verdict) == (
                b.round,
                b.main_pass.wealth,
                b.main_block.wealth,
                b.verdict,
            )
    assert len(list(new.glob("round-*"))) == rounds


@pytest.mark.parametrize(
    ("limit", "rounds", "reasons"),
    [
        (["--max-launches", "5"], 2, ["launches"]),
        (["--max-launches", "1"], 0, ["launches"]),
        (["--max-minutes", "0"], 0, ["minutes"]),
        (["--max-minutes", "1", "--max-launches", "3"], 1, ["launches", "minutes"]),
    ],
)
def test_round_admission(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    limit: list[str],
    rounds: int,
    reasons: list[str],
) -> None:
    root = tmp_path / "campaign"

    def clock() -> float:
        # Time advances as soon as one arm of round 1 finishes. The other must still run.
        return 60.0 if list(root.glob("round-001/*.exit")) else 0.0

    def tracker(budget: Budget) -> BudgetTracker:
        return BudgetTracker(budget, clock)

    monkeypatch.setattr("arci.change.BudgetTracker", tracker)
    assert fixture(root, *limit) == 2
    report = build_report(root)
    assert report.rounds == rounds and report.stop_reason.startswith("stopped by budget")
    assert (
        report.budget
        and report.budget.reasons == reasons
        and report.budget.launches == 1 + 2 * rounds
    )
    assert len(list(root.glob("*/*.exit"))) == 1 + 2 * rounds
    reason = "stopped by budget" if rounds else "stopped by budget before any evaluated round"
    assert json.loads((root / "manifest.json").read_bytes())["stop_reason"] == reason
    if rounds:
        assert fixture(tmp_path / "uncut", "--provenance") == 0
        path = f"round-{rounds:03d}/decision.json"
        prefix = ChangeDecision.model_validate_json((tmp_path / "uncut" / path).read_bytes())
        cut = ChangeDecision.model_validate_json((root / path).read_bytes())
        assert (cut.verdict, cut.history, cut.tasks) == (
            prefix.verdict,
            prefix.history,
            prefix.tasks,
        )


def test_crossing_at_launch_ceiling_stands(tmp_path: Path) -> None:
    root = tmp_path / "result"
    assert fixture(root, "--max-launches", "3", candidate="new") == 1
    report = build_report(root)
    assert report.stop_reason == "crossing" and report.budget and report.budget.launches == 3


@pytest.mark.parametrize("result", ["complete", "missing cost", "launch failure"])
def test_plugin_cost_per_admission(tmp_path: Path, result: str) -> None:
    prepare(tmp_path, 3, 1)
    path = tmp_path / "1-candidate.json"
    doc = json.loads(path.read_bytes())
    del doc["costUsd"]
    if result == "missing cost":
        del doc["cases"][0]["arms"]["with"][0]["costUsd"]
    path.write_text(json.dumps(doc))
    discovery = launch_cost((tmp_path / "0-baseline.json").read_bytes())
    assert discovery and discovery > 0
    exit_code = "7" if result == "launch failure" else "0"
    cmd = shlex.join([sys.executable, "-c", COPY, str(tmp_path), "{out}", exit_code])
    root = tmp_path / "campaign"
    code = main(
        [
            "check-change",
            "--format",
            "claude-plugin-eval",
            "--baseline",
            cmd,
            "--candidate",
            cmd,
            "--out-dir",
            str(root),
            "--max-cost-usd",
            str(3 * discovery),
            "--max-rounds",
            "69",
        ]
    )
    if result == "missing cost":
        assert code == 3 and "missing or invalid launch cost" in (root / "verdict.txt").read_text()
        assert not (root / "round-001/decision.json").exists()
        return
    if result == "launch failure":
        transcript = (root / "verdict.txt").read_text()
        assert code == 3 and "unexpected exit 7" in transcript
        summary = json.loads(
            next(
                s.removeprefix("Budget summary: ")
                for s in transcript.splitlines()
                if s.startswith("Budget summary: ")
            )
        )
        costs = [
            launch_cost(path.read_bytes())
            for arm in ("baseline", "candidate")
            for path in root.glob(f"*/{arm}.json")
        ]
        assert len(costs) == summary["launches"] and all(c is not None for c in costs)
        assert summary["cost_usd"] == str(sum(c for c in costs if c is not None))
        assert not (root / "round-001/decision.json").exists()
        return
    assert code == 2
    artifact = tmp_path / "artifact"
    stage_evidence(root, artifact, include_launch_output=False)
    report = build_report(artifact)
    amounts = [
        launch_cost((tmp_path / name).read_bytes())
        for name in ("0-baseline.json", "1-candidate.json", "1-baseline.json")
    ]
    costs = [c for c in amounts if c is not None]
    assert len(costs) == 3
    assert report.rounds == 1 and report.budget and report.budget.reasons == ["cost"]
    assert report.budget.cost_usd == str(sum(costs))
    assert report.budget.admission_estimates_usd == list(map(str, (2 * discovery, 2 * max(costs))))
    assert report.cost_fields == {"costUsd": 2, "runs[].costUsd": 1}


def test_unsupported_cost_refused_before_discovery(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert fixture(tmp_path / "refused", "--max-cost-usd", "1") == 3
    assert "results in this format do not report cost" in capsys.readouterr().out
    assert not (tmp_path / "refused").exists()


def test_provenance_precedes_discovery_and_git_precedes_files(tmp_path: Path) -> None:
    # A real empty committed repository, constructed without mutating any git checkout.
    git = tmp_path / ".git"
    (git / "refs/heads").mkdir(parents=True)
    (git / "HEAD").write_text("ref: refs/heads/main\n")

    def object_id(kind: str, content: bytes) -> str:
        raw = f"{kind} {len(content)}\0".encode() + content
        oid = hashlib.sha1(raw).hexdigest()
        path = git / "objects" / oid[:2] / oid[2:]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(zlib.compress(raw))
        return oid

    tree = object_id("tree", b"")
    author = "Fixture <fixture@example.invalid> 1 +0000"
    commit = object_id(
        "commit", f"tree {tree}\nauthor {author}\ncommitter {author}\n\nfixture\n".encode()
    )
    (git / "refs/heads/main").write_text(commit + "\n")
    child = (
        "from pathlib import Path; import sys; p=Path(sys.argv[1]); "
        "assert (p.parents[1]/'provenance.json').is_file(); "
        "p.write_text('task_id,outcome\\nt,pass\\n')"
    )
    cmd = shlex.join([sys.executable, "-c", child, "{out}", "secret-fixture"])
    ci = {
        key: "fixture"
        for key in ("GITHUB_REPOSITORY", "GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")
    }
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "arci",
            "check-change",
            "--baseline",
            cmd,
            "--candidate",
            cmd,
            "--format",
            "csv",
            "--max-launches",
            "1",
            "--out-dir",
            "campaign",
        ],
        cwd=tmp_path,
        capture_output=True,
        env=os.environ | ci | {"GITHUB_ACTIONS": "true"},
    )
    assert result.returncode == 2, result.stdout
    status = subprocess.check_output(
        ["git", "--no-optional-locks", "status", "--porcelain"], cwd=tmp_path, text=True
    )
    assert "?? campaign/" in status
    raw = (tmp_path / "campaign/provenance.json").read_bytes()
    data = json.loads(raw)
    assert set(data) == {
        "schema",
        "arci_version",
        "python_implementation",
        "python_version",
        "system",
        "release",
        "machine",
        "format",
        "template_sha256",
        "started_at",
        "ci",
        "git",
    }
    assert data["git"] == {"dirty": False, "commit": commit} and data["ci"] == ci
    digest = hashlib.sha256(cmd.encode()).hexdigest()
    assert data["template_sha256"] == {"baseline": digest, "candidate": digest}
    assert b"secret-fixture" not in raw and str(tmp_path).encode() not in raw


def test_round_floor_critical_report_and_error_flag(tmp_path: Path) -> None:
    root = tmp_path / "result"
    # One error inside tolerance, then tied old/new outcomes. No component crosses.
    script = (
        "import os,sys; from pathlib import Path; "
        "err=os.environ['ARCI_CHANGE_ROUND']=='2' and os.environ['ARCI_CHANGE_ARM']=='candidate'; "
        "Path(sys.argv[1]).write_text("
        "'task_id,outcome\\nprivate,'+('error' if err else 'pass')+'\\nx,fail\\n')"
    )
    cmd = shlex.join([sys.executable, "-c", script, "{out}"])
    assert (
        main(
            [
                "check-change",
                "--baseline",
                cmd,
                "--candidate",
                cmd,
                "--format",
                "csv",
                "--cluster",
                "round",
                "--floor",
                "1/2",
                "--critical",
                "private",
                "--max-launches",
                "7",
                "--out-dir",
                str(root),
            ]
        )
        == 2
    )
    artifact = tmp_path / "artifact"
    stage_evidence(root, artifact, include_launch_output=False)
    report = build_report(artifact, redact_task_ids=True)
    md = markdown(report)
    for expected in (
        "PASS threshold 40",
        "BLOCK threshold 120",
        "Floor PASS",
        "Floor BLOCK",
        "Critical BLOCK task-001",
        "A missing veto",
        "Rounds must be independent",
        "Round 2 had 1 errored pairs, more than three times the campaign median. "
        "If these errors reflect dependence across rounds, "
        "the campaign's error bound does not apply.",
    ):
        assert expected in md
    assert "private" not in md and report.critical_losses == {"task-001": 0}
    dest = tmp_path / "report.json"
    assert main(["change-report", str(artifact), "--json", str(dest), "--redact-task-ids"]) == 2
    assert json.loads(dest.read_bytes())["history"][0]["critical_block"] == {
        "task-001": {"wealth": "1.000", "crossed": False}
    }

    # Re-sign a different floor wealth and refresh the complete file inventory.
    # Digest verification now succeeds; only replay can reject this modification.
    path = artifact / "round-003/decision.json"
    stored = json.loads(path.read_bytes())
    stored["history"][-1]["floor_pass"]["wealth"] = "9.00000e+00"
    path.write_text(ChangeDecision.create(**stored).model_dump_json())
    (artifact / "manifest.json").unlink()
    transcript = artifact / "verdict.txt"
    payload, _ = transcript.read_bytes().rstrip(b"\n").rsplit(b"\n", 1)
    transcript.write_bytes(payload + b"\n")
    digest = write_manifest(
        artifact, verdict_line="VERDICT: INCONCLUSIVE (exit 2)", stop_reason="stopped by budget"
    )
    with transcript.open("a") as stream:
        print(digest, file=stream)
    with pytest.raises(ValueError, match="sealed decision differs from replay"):
        build_report(artifact)
