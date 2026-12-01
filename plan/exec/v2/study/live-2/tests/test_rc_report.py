"""Offline manifest/replay integration when the RC Python package is on PYTHONPATH."""

import json
import os
import shlex
import sys
from pathlib import Path

import pytest
from conftest import answer, fixture_command, register_fixture, server
from live2_agent import main as agent
from recount import main as recount
from tasks import MANIFEST


def rc_launcher(tmp_path: Path, wheel: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    launcher = tmp_path / "uvx"
    launcher.write_text(
        "#!/bin/sh\n"
        '[ "$1" = --offline ] && [ "$2" = --python ] && [ "$3" = 3.14 ] && '
        '[ "$4" = --from ] && [ "$5" = "$LIVE2_RC_WHEEL" ] || exit 4\n'
        'if [ "$6" = python ]; then shift 8; '
        f'exec {shlex.quote(sys.executable)} -B "$@"; fi\n'
        '[ "$6" = arci ] && [ "$7" = change-report ] || exit 4\n'
        f'shift 6\nexec {shlex.quote(sys.executable)} -m arci "$@"\n'
    )
    launcher.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep + os.environ["PATH"])
    monkeypatch.setenv("LIVE2_ROOT", str(tmp_path))
    monkeypatch.setenv("LIVE2_RC_WHEEL", str(wheel))


@pytest.mark.parametrize("stop", ["block", "cancelled", "missing-budget", "after-pass"])
def test_verified_v2_campaign(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    stop: str,
) -> None:
    cancelled = stop != "block"
    floor = "1/5" if stop == "after-pass" else "4/5"
    rule_api = pytest.importorskip("arci.change_rule", reason="requires the local 3.5 RC sources")
    manifest = pytest.importorskip("arci.change_manifest")
    outcomes = pytest.importorskip("arci.outcomes")
    schedule = pytest.importorskip("arci.suite_schedule")
    tasks = json.loads(MANIFEST.read_bytes())["study"]
    root = tmp_path / "campaigns" / "fixture" / "campaign"
    receipts = root.parent / "receipts"
    for number, side in [(0, "baseline"), (1, "baseline"), (1, "candidate")]:
        folder = root / ("round-001" if number else "discovery")
        folder.mkdir(parents=True, exist_ok=True)
        monkeypatch.setenv("ARCI_CHANGE_ROUND", str(number))
        monkeypatch.setenv("ARCI_CHANGE_ARM", side)
        replies = [answer(f"{t['key']['order_id']} {t['key']['phone']}") for t in tasks]
        if (side == "candidate" and not cancelled) or (
            number and side == "baseline" and stop == "after-pass"
        ):
            replies = [answer("wrong")] * len(tasks)
        with server(replies) as (host, _):
            assert (
                agent(
                    [
                        "--arm",
                        "base",
                        "--model",
                        "fixture",
                        "--tasks",
                        "study",
                        "--out",
                        str(folder / f"{side}.snapshot.jsonl"),
                        "--receipts",
                        str(receipts),
                        "--host",
                        host,
                    ]
                )
                == 0
            )
        (folder / f"{side}.exit").write_text("0\n")

    base = outcomes.rule_from_inventory(
        [f"live1-{t['seed']}" for t in tasks],
        outcomes.outcome_rule_fields,
        margin="1/10",
        max_rounds=30,
    ).model_copy(update={"fixed_before_runs": True})
    rule = rule_api.extend_rule(base, "none", floor, [], None)
    digest = outcomes.rule_sha256(rule)
    # JSON is valid YAML and preserves the registered string-valued rationals.
    (root / "rule.yaml").write_text(json.dumps(rule_api.rule_fields(rule)))
    (root / "rule.sha256").write_text(digest + "\n")
    command = fixture_command("base", "study")
    plan = {
        "baseline": command,
        "candidate": command,
        "format": "jsonl",
        "margin": rule.margin,
        "max_rounds": rule.max_rounds,
        "budget": {},
        "timeout_seconds": 7200,
        "tasks": rule.tasks,
        "rule_sha256": digest,
        "arm_order": [schedule.arm_order(digest, 0, n) for n in range(1, rule.max_rounds + 1)],
    }
    if stop == "missing-budget":
        del plan["budget"]
    (root / "plan.json").write_text(json.dumps(plan))
    final = root / "round-001"
    decision = outcomes.decide_change(
        rule, [final / "baseline.snapshot.jsonl"], [final / "candidate.snapshot.jsonl"], fmt="jsonl"
    )
    assert decision.verdict == (
        "PASS" if stop == "after-pass" else "INCONCLUSIVE" if cancelled else "BLOCK"
    )
    (final / "decision.json").write_text(decision.model_dump_json())
    provenance = dict.fromkeys(
        ("arci_version", "system", "release", "machine", "python_implementation", "python_version"),
        "fixture",
    )
    (root / "provenance.json").write_text(json.dumps({"schema": "arci-provenance/1", **provenance}))
    budget = {
        "caps": {},
        "launches": 3,
        "elapsed_minutes": "0",
        "cost_usd": None,
        "admission_estimates_usd": [],
        "reasons": [],
    }
    verdict = "VERDICT: BLOCK (exit 1)"
    if cancelled:
        verdict = "ERROR: the campaign was cancelled, so there is no verdict."
        partial = root / "round-002"
        partial.mkdir()
        (partial / "baseline.exit").write_text("-2\n")
    (root / "verdict.txt").write_text(f"Budget summary: {json.dumps(budget)}\n{verdict}\n")
    # Only replace the offline package launcher. The child executes the real RC report CLI.
    wheel = tmp_path / "fixture.whl"
    wheel.touch()
    register_fixture(
        tmp_path,
        monkeypatch,
        kind="CONTROL",
        tasks="study",
        cap=30,
        options=[f"--floor={floor}"],
        wheel=wheel,
    )
    seal = manifest.write_manifest(
        root, verdict_line=verdict, stop_reason="cancelled" if cancelled else "crossing"
    )
    with (root / "verdict.txt").open("a") as stream:
        print(seal, file=stream)

    rc_launcher(tmp_path, wheel, monkeypatch)
    args = [str(root), str(receipts), "--label", "fixture"]
    if stop in ("missing-budget", "after-pass"):
        assert recount(args) == 1
        assert (
            "budget" if stop == "missing-budget" else "terminal decision"
        ) in capsys.readouterr().out
        return
    assert recount(args) == 0
    output = capsys.readouterr().out
    assert "discovery_audited=16 scored=32 delivery_errors=0" in output
    if cancelled:
        assert "verified_cancellation completed_rounds=1" in output
        # Reseal the manifest after substituting a different decision. Only replay
        # can catch a validly hashed inventory containing the wrong decision.
        fields = decision.model_dump(exclude={"record_sha256"})
        fields["reasons"] = ["synthetic altered reason"]
        wrong = type(decision).create(**fields)
        assert wrong.validate_seal()
        (final / "decision.json").write_text(wrong.model_dump_json())
        (root / "manifest.json").unlink()
        (root / "verdict.txt").write_text(verdict + "\n")
        seal = manifest.write_manifest(root, verdict_line=verdict, stop_reason="cancelled")
        with (root / "verdict.txt").open("a") as stream:
            print(seal, file=stream)
        assert recount(args) == 1
        assert "sealed decision differs from replay" in capsys.readouterr().out
        return
    assert "verified_verdict=BLOCK crossed=Main BLOCK, Floor BLOCK" in output
    with (root / "provenance.json").open("a") as stream:
        stream.write(" ")
    assert recount(args) == 1
    assert "did not verify" in capsys.readouterr().out


@pytest.mark.parametrize("invalid_snapshot", [False, True])
def test_verified_discovery_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    invalid_snapshot: bool,
) -> None:
    from arci.change_manifest import write_manifest

    root = tmp_path / "campaigns/fixture/campaign"
    discovery = root / "discovery"
    discovery.mkdir(parents=True)
    status, reason = ("0", "invalid result") if invalid_snapshot else ("2", "unexpected exit")
    if invalid_snapshot:
        (discovery / "baseline.snapshot.jsonl").write_text("not JSONL")
    (discovery / "baseline.exit").write_text(status + "\n")
    (discovery / "launch-failure.json").write_text(
        json.dumps(dict(round=0, arm="baseline", reason=reason, status=status, budget={}))
    )
    budget = dict(
        caps={},
        launches=1,
        elapsed_minutes="0",
        cost_usd=None,
        admission_estimates_usd=[],
        reasons=[],
    )
    verdict = "VERDICT: ERROR (exit 3)"
    (root / "verdict.txt").write_text(f"Budget summary: {json.dumps(budget)}\n{verdict}\n")
    provenance = dict.fromkeys(
        ("arci_version", "system", "release", "machine", "python_implementation", "python_version"),
        "fixture",
    )
    (root / "provenance.json").write_text(json.dumps({"schema": "arci-provenance/1", **provenance}))
    wheel = tmp_path / "fixture.whl"
    wheel.touch()
    register_fixture(
        tmp_path,
        monkeypatch,
        kind="CONTROL",
        tasks="study",
        cap=30,
        options=["--floor=4/5"],
        wheel=wheel,
    )
    rc_launcher(tmp_path, wheel, monkeypatch)
    seal = write_manifest(root, verdict_line=verdict, stop_reason="error")
    with (root / "verdict.txt").open("a") as stream:
        print(seal, file=stream)
    args = [str(root), str(root.parent / "receipts"), "--label", "fixture"]
    assert recount(args) == 0
    output = capsys.readouterr().out
    assert "verified_verdict=ERROR" in output and "scored=0 delivery_errors=0" in output
    (discovery / "baseline.exit").write_text("1\n")
    assert recount(args) == 1
