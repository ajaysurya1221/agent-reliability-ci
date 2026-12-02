"""Record 0025 through registration, the official replay command and its predecessor checks."""

from __future__ import annotations

import json
import shlex
import sys
from pathlib import Path

import pytest
import yaml

from arci.change import campaign_format_v2
from arci.change_rule import ChangeDecision, ChangeRule, digest
from arci.cli import main
from arci.outcomes import load_registered_rule


def campaign(root: Path, *options: str, n: int = 1, outcome: str = "win") -> int:
    script = (
        "import sys,os\nfrom pathlib import Path\n"
        "name,n,mode=sys.argv[1:]\n"
        "b=os.environ['ARCI_CHANGE_ARM']=='baseline'\n"
        "def label(i):\n"
        " if mode=='win': return 'fail' if b else 'pass'\n"
        " if mode=='error' and not b and i==0: return 'error'\n"
        " return 'fail'\n"
        "rows = ''.join(f't{i},{label(i)}\\n' for i in range(int(n)))\n"
        "Path(name).write_text('task_id,outcome\\n'+rows)"
    )
    command = shlex.join([sys.executable, "-c", script, "{out}", str(n), outcome])
    return main(
        [
            "check-change",
            "--format",
            "csv",
            "--baseline",
            command,
            "--candidate",
            command,
            "--out-dir",
            str(root),
            *options,
        ]
    )


def replay(root: Path, dest: Path, k: int, *options: str) -> int:
    return main(
        [
            "verdict",
            str(root / "rule.yaml"),
            "--baseline",
            *(str(root / f"round-{i:03d}/baseline.snapshot.csv") for i in range(1, k + 1)),
            "--candidate",
            *(str(root / f"round-{i:03d}/candidate.snapshot.csv") for i in range(1, k + 1)),
            "--json",
            str(dest),
            *options,
        ]
    )


def test_registration_replay_and_predecessor(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert (
        campaign(
            root,
            "--cluster",
            "round",
            "--margin",
            "9/10",
            "--floor",
            "0.1",
            "--critical",
            "t1",
            "--critical",
            "t0",
            "--max-rounds",
            "7",
            n=2,
        )
        == 0
    )
    rule = load_registered_rule(root / "rule.yaml")
    assert isinstance(rule, ChangeRule)
    assert rule.fixed_before_runs and rule.critical == ("t0", "t1")
    assert rule.floor == "1/10"
    assert (root / "rule.sha256").read_text().strip() == digest(rule)
    assert json.loads((root / "plan.json").read_text())["rule_sha256"] == digest(rule)
    report = (root / "verdict.txt").read_text()
    for s in (
        "BLOCK threshold 160",
        "Critical BLOCK t0 (0 losses)",
        "Critical BLOCK t1 (0 losses)",
        "Rounds must be independent",
        "missing veto is not evidence",
    ):
        assert s in report
    decisions = sorted(root.glob("round-*/decision.json"))
    assert len(decisions) >= 2
    for i, path in enumerate(decisions):
        dest = tmp_path / f"replay-{i}.json"
        previous = ["--previous", str(decisions[i - 1])] if i else []
        code = replay(root, dest, i + 1, *previous)
        sealed = ChangeDecision.model_validate_json(path.read_bytes())
        assert sealed.validate_seal() and sealed.exit_code == code
        assert sealed.last_round_evaluated == i + 1
        assert dest.read_bytes() == path.read_bytes()

    prev = json.loads(decisions[0].read_bytes())
    prev["history"][0]["floor_pass"]["crossed"] = True
    tampered = tmp_path / "prior.json"
    tampered.write_text(json.dumps(prev))
    assert replay(root, tmp_path / "bad-seal.json", 2, "--previous", str(tampered)) == 3
    # A new seal over fabricated history still disagrees with the local prefix.
    tampered.write_text(ChangeDecision.create(**prev).model_dump_json())
    assert replay(root, tmp_path / "bad-history.json", 2, "--previous", str(tampered)) == 3
    (root / "round-001/candidate.snapshot.csv").write_text("task_id,outcome\nt0,fail\nt1,pass\n")
    assert replay(root, tmp_path / "bad-prefix.json", 2, "--previous", str(decisions[0])) == 3


@pytest.mark.parametrize(
    "opts,discovered",
    [
        (["--critical", "unknown"], True),
        (["--floor", "1"], False),
        (["--floor", "0"], False),
        (["--floor", "-1/2"], False),
        (["--critical-margin", "0"], False),
        ([v for i in range(33) for v in ("--critical", f"t{i}")], False),
    ],
)
def test_refusals_before_evaluated_launch(
    tmp_path: Path, opts: list[str], discovered: bool
) -> None:
    root = tmp_path / "campaign"
    assert campaign(root, *opts) == 3
    if discovered:
        assert (root / "discovery/baseline.snapshot.csv").is_file()
        assert "unknown critical task" in (root / "verdict.txt").read_text()
    assert not list(root.glob("round-*"))


def test_floor_only_block_names_the_claim(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert campaign(root, "--floor", "0.8", "--max-rounds", "5", n=20, outcome="tie") == 1
    report = (root / "verdict.txt").read_text()
    assert "The new version's pass rate is below the floor 4/5" in report
    assert "Mean loss exceeds" not in report and "is worse than the old" not in report


def test_unknown_fields_and_unregistered_rules_refused(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert campaign(root, "--cluster", "none", "--margin", "9/10", "--max-rounds", "4") == 0
    path = root / "rule.yaml"
    raw = yaml.safe_load(path.read_text())
    for extra in ({"extras": 1}, {"fixed_before_runs": False}, {"critical_margin": "1/10"}):
        path.write_text(yaml.safe_dump({**raw, **extra}))
        assert replay(root, tmp_path / (next(iter(extra)) + ".json"), 1) == 3


def test_erred_round_message_and_worst_case_missing_pair(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    assert (
        campaign(
            root,
            "--cluster",
            "round",
            "--floor",
            "1/2",
            "--critical",
            "t0",
            "--max-rounds",
            "100",
            "--plan-only",
            n=2,
        )
        == 0
    )
    for i in range(1, 4):
        rd = root / f"round-{i:03d}"
        rd.mkdir()
        (rd / "baseline.snapshot.csv").write_text("task_id,outcome\nt0,pass\nt1,fail\n")
        (rd / "candidate.snapshot.csv").write_text(
            "task_id,outcome\n" + ("t0,pass\n" if i < 3 else "") + "t1,fail\n"
        )
    dest, md = tmp_path / "sealed.json", tmp_path / "out.md"
    assert replay(root, dest, 3, "--markdown", str(md)) == 2
    report = md.read_text()
    assert (
        "Round 3 had 1 errored pairs, more than three times the campaign median. "
        "If these errors reflect dependence across rounds, the campaign's error bound "
        "does not apply."
    ) in report
    result = ChangeDecision.model_validate_json(dest.read_text())
    assert result.tasks[0].counts.errored == 1
    last = result.history[-1]
    assert last.floor_pass and last.floor_pass.wealth == "6.25000e-01"
    assert last.floor_block and last.floor_block.wealth == "1.00000e+00"
    assert last.critical_block[0].wealth == "6.25000e-01"


def test_explicit_none_selects_the_same_v2_path_needed_by_the_integration_lane() -> None:
    assert not campaign_format_v2()
    assert campaign_format_v2(cluster="none")
    assert campaign_format_v2(floor="1/2") and campaign_format_v2(critical=["t"])
