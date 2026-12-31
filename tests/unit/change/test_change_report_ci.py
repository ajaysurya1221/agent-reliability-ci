import json
import os
import shlex
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

from arci.change_budget import Budget, BudgetTracker
from arci.change_manifest import stage_evidence, verify_manifest, write_manifest
from arci.change_provenance import build_provenance, write_provenance
from arci.change_report import build_report
from arci.cli import main
from arci.hashing import hash_bytes
from arci.outcome_schema import OutcomeDecision


def fixture_campaign(root: Path, candidate: str) -> int:
    cmd = shlex.join([sys.executable, "-m", "arci.examples.change_fixture"])
    return main(
        [
            "check-change",
            "--baseline",
            cmd + " old {out}",
            "--candidate",
            cmd + " " + candidate + " {out}",
            "--format",
            "jsonl",
            "--out-dir",
            str(root),
        ]
    )


@pytest.fixture(scope="module")
def same(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("same") / "result"
    assert fixture_campaign(root, "old") == 0
    return root


def seal(root: Path, verdict: str, code: int, reason: str) -> str:
    digest = write_manifest(
        root, verdict_line=f"VERDICT: {verdict} (exit {code})", stop_reason=reason
    )
    with (root / "verdict.txt").open("a") as stream:
        print(digest, file=stream)
    return digest


def test_fixture_verdicts_and_relocated_artifact(same: Path, tmp_path: Path) -> None:
    root = tmp_path / "worse"
    assert fixture_campaign(root, "new") == 1
    for source, verdict, code, rounds, passed in [
        (root, "BLOCK", 1, 1, 4),
        (same, "PASS", 0, 4, 72),
    ]:
        evidence = tmp_path / (verdict + "-artifact")
        stage_evidence(source, evidence, include_launch_output=False)
        assert not list(evidence.rglob("*.stdout"))
        assert not list(evidence.rglob("baseline.jsonl"))
        out = tmp_path / "out.json"
        md = tmp_path / "report.md"
        assert (
            main(["change-report", str(evidence), "--json", str(out), "--markdown", str(md)])
            == code
        )
        report = json.loads(out.read_bytes())
        assert report["schema"] == "arci-change-report/1"
        assert (report["verdict"], report["rounds"], report["pairs"]) == (
            verdict,
            rounds,
            rounds * 20,
        )
        assert (report["baseline_passes"], report["candidate_passes"]) == (rounds * 18, passed)
        assert f"## VERDICT: {verdict} (exit {code})" in md.read_text()
        assert "Launch output and file sizes are not covered" in md.read_text()
        assert "Provenance is unavailable" in md.read_text()


def test_manifest_integrity_missing_optional_and_portability(same: Path, tmp_path: Path) -> None:
    root = tmp_path / "input"
    shutil.copytree(same, root)
    provenance = build_provenance(
        templates=["secret"], fmt="jsonl", git=None, env={}, now=datetime.now(UTC)
    )
    write_provenance(root / "provenance.json", provenance)
    digest = seal(root, "PASS", 0, "crossing")
    assert hash_bytes((root / "manifest.json").read_bytes()) == digest
    assert verify_manifest(root, digest).stop_reason == "crossing"
    assert main(["change-report", str(root)]) == 0
    log = root / "discovery/baseline.stdout"
    log.write_text("changed")
    assert main(["change-report", str(root)]) == 3
    log.unlink()
    dest = tmp_path / "artifact"
    stage_evidence(root, dest, include_launch_output=False)
    assert main(["change-report", str(dest)]) == 0
    for file in (
        "provenance.json",
        "verdict.txt",
        "round-001/baseline.snapshot.jsonl",
        "plan.json",
        "manifest.json",
    ):
        path = dest / file
        original = path.read_bytes()
        path.write_bytes(original.replace(original[:1], b"!", 1))
        assert main(["change-report", str(dest)]) == 3
        path.unlink()
        assert main(["change-report", str(dest)]) == 3
        path.write_bytes(original)


@pytest.mark.parametrize(
    "name", ["../private.stdout", "/private/export", "round-001/../export", "a//b"]
)
def test_manifest_rejects_even_absent_optional_escape(
    same: Path, tmp_path: Path, name: str
) -> None:
    root = tmp_path / "campaign"
    shutil.copytree(same, root)
    digest = seal(root, "PASS", 0, "crossing")
    path = root / "manifest.json"
    manifest = json.loads(path.read_text())
    manifest["files"].append(dict(path=name, size=5, sha256="0" * 64, kind="launch-output"))
    path.write_text(json.dumps(manifest))
    new = hash_bytes(path.read_bytes())
    v = root / "verdict.txt"
    v.write_text(v.read_text().removesuffix(digest + "\n") + new + "\n")
    with pytest.raises(ValueError):
        verify_manifest(root, new)


@pytest.mark.parametrize(
    "fault", ["snapshot", "resealed-wealth", "predecessor", "finished", "cancel", "symlink"]
)
def test_replay_refuses_inconsistent_evidence(same: Path, tmp_path: Path, fault: str) -> None:
    root = tmp_path / "copy"
    shutil.copytree(same, root)
    if fault in ("resealed-wealth", "predecessor"):
        path = root / "round-003/decision.json"
        data = json.loads(path.read_text())
        if fault == "predecessor":
            data["previous_sha256"] = None
        else:
            data["history"][-1]["pass_wealth"] = "1.00000e+00"
        path.write_text(OutcomeDecision.create(**data).model_dump_json())
    elif fault == "snapshot":
        with (root / "round-001/candidate.snapshot.jsonl").open("a") as stream:
            print(file=stream)
    elif fault == "symlink":
        directory = root / "round-001"
        shutil.rmtree(directory)
        directory.symlink_to(same / "round-001", target_is_directory=True)
    else:
        transcript = root / "verdict.txt"
        text = transcript.read_text()
        transcript.write_text(
            text[:-10]
            if fault == "finished"
            else text + "ERROR: the campaign was cancelled, so there is no verdict.\n"
        )
    assert main(["change-report", str(root)]) == 3


def test_output_paths_protect_evidence(same: Path, tmp_path: Path) -> None:
    template = same / "plan.json"
    original = template.read_bytes()
    for p in (template, same / "report.md"):
        assert main(["change-report", str(same), "--markdown", str(p)]) == 3
    link = tmp_path / "link"
    link.symlink_to(template)
    assert main(["change-report", str(same), "--json", str(link)]) == 3
    link.unlink()
    os.link(template, link)
    assert main(["change-report", str(same), "--json", str(link)]) == 0
    assert template.read_bytes() == original


@pytest.mark.parametrize("option", ["--markdown", "--json"])
@pytest.mark.parametrize("kind", ["pipe", "folder"])
def test_a_special_destination_is_refused_and_stays(
    option: str, kind: str, same: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """As root, a report for /dev/null took the place of that device for the whole computer."""
    special = tmp_path / "special"
    if kind == "pipe":
        os.mkfifo(special)
    else:
        special.mkdir()
    before = special.lstat()
    assert main(["change-report", str(same), option, str(special)]) == 3
    seen = capsys.readouterr()
    assert not seen.out
    assert seen.err == f"change-report: {option} needs a normal file: {special}\n"
    assert special.lstat() == before


def test_the_null_device_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The empty campaign folder would stop a report too, so this is safe also as root."""
    assert main(["change-report", str(tmp_path), "--markdown", os.devnull]) == 3
    assert "--markdown needs a normal file" in capsys.readouterr().err


def test_a_link_to_the_output_is_refused_and_stays(
    same: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """/dev/stdout is such a link. The report would take its place, and nobody would see it."""
    reader, writer = os.pipe()
    link = tmp_path / "stdout"
    link.symlink_to(f"/dev/fd/{writer}")
    try:
        assert main(["change-report", str(same), "--markdown", str(link)]) == 3
    finally:
        os.close(reader)
        os.close(writer)
    assert "--markdown needs a normal file" in capsys.readouterr().err
    assert link.is_symlink()


def test_a_name_in_dev_is_refused_also_if_it_leads_to_a_file(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    """Here stdout is a file. The empty campaign folder would stop a report too, so this is safe."""
    assert Path("/dev/stdout").is_file()
    assert main(["change-report", str(tmp_path), "--json", "/dev/stdout"]) == 3
    assert "--json needs a normal file: /dev/stdout" in capfd.readouterr().err


def test_a_file_and_a_link_are_replaced(same: Path, tmp_path: Path) -> None:
    target = tmp_path / "target.md"
    target.write_text("old")
    link = tmp_path / "link.md"
    link.symlink_to(target)
    assert main(["change-report", str(same), "--markdown", str(link)]) == 0
    assert not link.is_symlink()
    assert "VERDICT: PASS" in link.read_text()
    assert target.read_text() == "old"
    assert main(["change-report", str(same), "--markdown", str(target)]) == 0
    assert target.read_text() == link.read_text()


def test_allowlist_and_redaction(tmp_path: Path) -> None:
    secret = "ghp_SECRETfixture /home/fixture/private"
    prog = tmp_path / "suite.py"
    prog.write_text(
        "import json,sys\nfrom pathlib import Path\n"
        "path,version,private=sys.argv[1:]\nprint(private)\n"
        "with Path(path).open('w') as f:\n"
        " for i in range(20):\n"
        "  task = '<img>|@case' if i == 0 else str(i)\n"
        "  outcome='fail' if version=='new' and i<2 else 'pass'\n"
        "  print(json.dumps(dict(task_id=task,outcome=outcome,prompt=private)),file=f)\n"
    )

    def template(version: str) -> str:
        return shlex.join([sys.executable, str(prog), "{out}", version, secret])

    root = tmp_path / "campaign"
    assert (
        main(
            [
                "check-change",
                "--baseline",
                template("old"),
                "--candidate",
                template("new"),
                "--format",
                "jsonl",
                "--max-rounds",
                "4",
                "--out-dir",
                str(root),
            ]
        )
        == 2
    )
    assert secret in (root / "round-001/candidate.stdout").read_text()
    assert secret in (root / "round-001/candidate.snapshot.jsonl").read_text()
    assert secret in (root / "plan.json").read_text()
    assert build_report(root).rounds == 4
    md, js = tmp_path / "report.md", tmp_path / "report.json"
    assert main(["change-report", str(root), "--markdown", str(md)]) == 2
    assert "<img>" not in md.read_text()
    assert "&#60;img&#62;" in md.read_text()
    assert (
        main(
            [
                "change-report",
                str(root),
                "--redact-task-ids",
                "--markdown",
                str(md),
                "--json",
                str(js),
            ]
        )
        == 2
    )
    for report in (md, js):
        assert all(
            value not in report.read_text()
            for value in ["ghp_SECRETfixture", "/home/fixture", str(root), "<img>"]
        )
    assert len(json.loads(js.read_text())["losses"]) == 2
    assert all(k.startswith("task-") for k in json.loads(js.read_text())["losses"])


@pytest.mark.parametrize("rounds", [0, 2])
def test_sealed_budget_stop_equals_replayed_prefix(same: Path, tmp_path: Path, rounds: int) -> None:
    root = tmp_path / "cut"
    shutil.copytree(same, root)
    for n in range(rounds + 1, 5):
        shutil.rmtree(root / f"round-{n:03d}")
    tracker = BudgetTracker(Budget(max_launches=1 + 2 * rounds), lambda: 0)
    tracker.start()
    tracker.record_launch(None)
    for _ in range(rounds):
        assert tracker.admit_round() == (True, ())
        tracker.record_launch(None)
        tracker.record_launch(None)
    assert tracker.admit_round() == (False, ("launches",))
    plan = root / "plan.json"
    plan.write_text(json.dumps(json.loads(plan.read_text()) | {"budget": tracker.plan_entry()}))
    (root / "verdict.txt").write_text(
        "VERDICT: INCONCLUSIVE (exit 2)\nBudget summary: " + json.dumps(tracker.summary()) + "\n"
    )
    seal(root, "INCONCLUSIVE", 2, "budget")
    report = build_report(root)
    assert (report.verdict, report.rounds, report.stop_reason)[:2] == ("INCONCLUSIVE", rounds)
    assert report.stop_reason.startswith("stopped by budget")
    if rounds:
        prefix = json.loads((root / f"round-{rounds:03d}" / "decision.json").read_text())
        assert (
            report.verdict == prefix["verdict"]
            and report.history[-1].pairs == prefix["history"][-1]["pairs"]
        )
    assert main(["change-report", str(root)]) == 2


def test_cost_stop_and_sources_survive_stripping_exports(tmp_path: Path) -> None:
    from arci.importers.claude_plugin_eval import launch_cost
    from tests.unit.change.test_change_claude_plugin_eval import campaign, prepare

    prepare(tmp_path, 3, 7)
    raw = tmp_path / "1-candidate.json"
    doc = json.loads(raw.read_text())
    doc.pop("costUsd")
    raw.write_text(json.dumps(doc))
    assert campaign(tmp_path) == 1
    root = tmp_path / "campaign"
    # Model the integration's first denied admission, using real export bytes and
    # the same decision the released CLI had already sealed at this prefix.
    for n in range(2, 8):
        shutil.rmtree(root / f"round-{n:03d}")
    discovery = launch_cost((root / "discovery/baseline.json").read_bytes())
    assert discovery is not None and discovery > 0
    tracker = BudgetTracker(Budget(max_cost_usd=3 * discovery), lambda: 0)
    tracker.start()
    tracker.record_launch(discovery)
    assert tracker.admit_round() == (True, ())
    for side in ("candidate", "baseline"):
        tracker.record_launch(launch_cost((root / f"round-001/{side}.json").read_bytes()))
    assert tracker.admit_round() == (False, ("cost",))
    plan = root / "plan.json"
    plan.write_text(json.dumps(json.loads(plan.read_text()) | {"budget": tracker.plan_entry()}))
    (root / "verdict.txt").write_text(
        "VERDICT: INCONCLUSIVE (exit 2)\nBudget summary: " + json.dumps(tracker.summary()) + "\n"
    )
    seal(root, "INCONCLUSIVE", 2, "budget")
    dest = tmp_path / "artifact"
    stage_evidence(root, dest, include_launch_output=False)
    report = build_report(dest)
    assert report.cost_fields == {"costUsd": 2, "runs[].costUsd": 1}
    assert report.budget and report.budget.cost_usd == tracker.summary()["cost_usd"]
    assert report.budget.admission_estimates_usd == tracker.summary()["admission_estimates_usd"]
    assert report.verdict == json.loads((dest / "round-001/decision.json").read_text())["verdict"]
