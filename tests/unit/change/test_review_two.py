"""End-to-end regressions from the second 3.5 review."""

import json
import os
import shlex
import signal
import subprocess
import sys
from pathlib import Path

import pytest

from arci import change_report
from arci.change_manifest import ManifestCheck, stage_evidence, verify_manifest
from arci.change_rule import from_mapping, markdown_label
from arci.cli import main
from arci.outcomes import decide_change
from tests.unit.blind.v35.cli_support import PYTHON, Campaign, status
from tests.unit.change.test_change_report_ci import seal


def reseal(root: Path) -> None:
    manifest = root / "manifest.json"
    record = json.loads(manifest.read_bytes())
    manifest.unlink()
    transcript = root / "verdict.txt"
    transcript.write_bytes(transcript.read_bytes().rsplit(b"\n", 2)[0] + b"\n")
    verdict, code = record["verdict_line"].split()[1::2]
    seal(root, verdict, int(code[:-1]), record["stop_reason"])


@pytest.mark.parametrize("replace_replay_inputs", [False, True], ids=["provenance", "full-prefix"])
def test_render_verified_buffers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, replace_replay_inputs: bool
) -> None:
    c = Campaign(tmp_path, ["W" * 4])
    status(c.run("--provenance", "--margin", "1/2"), 0)
    assert (c.path / "round-002/decision.json").is_file()
    path = c.path / "provenance.json"
    original = json.loads(path.read_bytes())

    def swap(root: Path, expected_sha256: str | None = None) -> ManifestCheck:
        checked = verify_manifest(root, expected_sha256)
        path.write_text(json.dumps(original | {"arci_version": "9.9.9"}))
        if replace_replay_inputs:
            for name in ("rule.yaml", "rule.sha256", "plan.json", "verdict.txt"):
                (root / name).unlink()
            for pattern in ("round-*/decision.json", "round-*/*.snapshot.*"):
                for source in root.glob(pattern):
                    source.unlink()
        return checked

    monkeypatch.setattr(change_report, "verify_manifest", swap)
    assert change_report.build_report(c.path).provenance["arci_version"] == original["arci_version"]


@pytest.mark.parametrize("fault", ["launches", "estimate"])
def test_impossible_budget_history(tmp_path: Path, fault: str) -> None:
    c = Campaign(tmp_path, ["W" * 4])
    if fault == "launches":
        status(c.run("--max-launches", "5", "--margin", "1/2"), 0)
        key, old, new = "max_launches", "5", "1"
    else:
        suite = Path(__file__).resolve().parents[1] / "blind/v35/cost_suite.py"
        c.templates = [shlex.join([str(PYTHON), "-S", str(suite), "{out}", "top"])] * 2
        status(c.run("--max-cost-usd", "2", fmt="claude-plugin-eval"), 2)
        key, old, new = "max_cost_usd", "2", "3"
    for name in ("verdict.txt", "plan.json"):
        path = c.path / name
        path.write_text(
            path.read_text()
            .replace(f'"{key}": "{old}"', f'"{key}": "{new}"')
            .replace('"admission_estimates_usd": ["2"]', '"admission_estimates_usd": ["3"]')
        )
    reseal(c.path)
    artifact = tmp_path / "artifact"
    stage_evidence(c.path, artifact, include_launch_output=False)
    with pytest.raises(ValueError):
        change_report.build_report(artifact)


@pytest.mark.parametrize("default", [False, True])
def test_round_mode_registration(default: bool, tmp_path: Path) -> None:
    fields: dict[str, object] = dict(
        schema_version="arci-change/2",
        suite_id="spread",
        tasks=["a", "b"],
        fixed_before_runs=True,
        cluster="round",
        critical=[],
        floor=None,
        critical_margin="0",
    )
    if default:
        fields.update(tasks=[str(i) for i in range(20)])
        rule = from_mapping(fields)
        assert (rule.max_rounds, rule.max_errored_pairs) == (79, 16)
        assert rule == from_mapping(fields | {"max_rounds": 79})
    else:
        fields.update(margin="9/10", max_rounds=3, max_errored_pairs=3)
        rule = from_mapping(fields)
        baseline, candidate = (tmp_path / name for name in ("old.csv", "new.csv"))
        for path, a, b in [(baseline, "fail", "error"), (candidate, "pass", "pass")]:
            path.write_text(
                "round,task_id,outcome\n" + "".join(f"{r},a,{a}\n{r},b,{b}\n" for r in (1, 2, 3))
            )
        result = decide_change(rule, [baseline], [candidate])
        assert (result.verdict, result.stopped_at_round) == ("PASS", 3)
        assert float(result.history[-1].main_pass.wealth) == pytest.approx(100.3515625, rel=1e-5)


def test_optional_round_file(tmp_path: Path) -> None:
    c = Campaign(tmp_path, ["W" * 20])
    status(c.run("--provenance"), 0)
    (c.path / "round-summary.txt").write_text("extra log")
    reseal(c.path)
    assert change_report.build_report(c.path).verdict == "PASS"


@pytest.mark.parametrize(
    ("failed_round", "launches", "spent"), [(0, 1, "1"), (1, 2, "3"), (2, 4, "7")]
)
def test_report_failed_launch_and_spend(
    tmp_path: Path, failed_round: int, launches: int, spent: str
) -> None:
    c = Campaign(tmp_path, ["T"])
    suite = Path(__file__).resolve().parents[1] / "blind/v35/cost_suite.py"
    driver = tmp_path / "priced.py"
    driver.write_text(
        "import os, runpy, sys\n"
        "runpy.run_path(sys.argv.pop(1), run_name='__main__')\n"
        f"sys.exit(17 if os.environ['ARCI_CHANGE_ROUND']=='{failed_round}' else 0)\n"
    )
    c.templates = [shlex.join([str(PYTHON), "-S", str(driver), str(suite), "{out}", "top"])] * 2
    status(c.run("--max-cost-usd", "20", fmt="claude-plugin-eval"), 3)
    artifact = tmp_path / "artifact"
    stage_evidence(c.path, artifact, include_launch_output=False)
    report = change_report.build_report(artifact)
    assert (report.verdict, report.rounds) == ("ERROR", max(0, failed_round - 1))
    assert report.budget and (report.budget.launches, report.budget.cost_usd) == (launches, spent)
    assert "17" in report.explanation
    if failed_round:
        assert f"Round {failed_round}" in report.explanation
        arm = json.loads((artifact / "plan.json").read_bytes())["arm_order"][failed_round - 1][0]
    else:
        assert "discovery" in report.explanation.lower()
        arm = "baseline"
    assert arm in report.explanation
    assert report.explanation in change_report.markdown(report)
    folder = f"round-{failed_round:03d}" if failed_round else "discovery"
    # A matching inventory alone cannot justify a failure that contradicts the exit record.
    (artifact / folder / (arm + ".exit")).write_text("0\n")
    reseal(artifact)
    with pytest.raises(ValueError):
        change_report.build_report(artifact)


@pytest.mark.parametrize("point", ["provenance", "display", "restore"])
def test_v2_signal_lifetime(tmp_path: Path, point: str) -> None:
    script = """
import signal, sys
from arci import change, change_report
from arci.cli import main
point, root = sys.argv[1:]
original = signal.signal
handlers = {s:signal.getsignal(s) for s in (signal.SIGTERM,signal.SIGINT)}
def interrupt(*args, **kwargs):
    signal.raise_signal(signal.SIGINT)
def swap(sig, handler):
    if sig == signal.SIGTERM and handler == handlers[sig] and signal.getsignal(sig) != handler:
        signal.raise_signal(sig)
    return original(sig,handler)
if point == 'provenance': change.capture_git = interrupt
if point == 'display': change_report.verify_campaign = interrupt
if point == 'restore': signal.signal = swap
code = main(['check-change','--example','--max-launches','1','--out-dir',root])
assert all(signal.getsignal(s) == h for s,h in handlers.items())
sys.exit(code)
"""
    root = tmp_path / "campaign"
    result = subprocess.run(
        [sys.executable, "-c", script, point, str(root)], capture_output=True, timeout=30
    )
    assert result.returncode == 128 + (signal.SIGTERM if point == "restore" else signal.SIGINT), (
        result.stderr
    )
    assert b"Traceback" not in result.stderr
    if point != "provenance":
        assert change_report.build_report(root).verdict == "INCONCLUSIVE"


def test_report_closed_stdout(tmp_path: Path) -> None:
    c = Campaign(tmp_path, ["TT"])
    status(c.run("--max-launches", "1"), 2)
    read_fd, write_fd = os.pipe()
    os.close(read_fd)
    with os.fdopen(write_fd, "wb") as dest:
        proc = subprocess.run(
            [sys.executable, "-m", "arci", "change-report", str(c.path)],
            stdout=dest,
            stderr=subprocess.PIPE,
        )
    assert proc.returncode == 3 and b"BrokenPipeError" not in proc.stderr


@pytest.mark.parametrize("existing", [False, True])
def test_alias_destinations(tmp_path: Path, existing: bool) -> None:
    c = Campaign(tmp_path, ["TT"])
    status(c.run("--max-launches", "1"), 2)
    first, second = tmp_path / "summary", tmp_path / "SUMMARY"
    if not c.config.with_name(c.config.name.upper()).exists():
        if not existing:
            pytest.skip("absent aliases require case-insensitive volume")
        first.touch()
        os.link(first, second)
    elif existing:
        first.touch()
    assert (
        main(["change-report", str(c.path), "--markdown", str(first), "--json", str(second)]) == 3
    )
    assert first.read_bytes() == b"" if existing else not first.exists()


def test_dash_list_label(tmp_path: Path) -> None:
    assert markdown_label("- checkout") == "&#45; checkout"
    campaign = Campaign(tmp_path, ["LW"], ids=["- checkout", "-checkout"])
    status(campaign.run("--critical=-checkout", "--critical=- checkout"), 1)
    assert "- &#45; checkout (" in status(campaign.report(), 1)
