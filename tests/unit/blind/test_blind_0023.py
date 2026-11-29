"""File and CLI contracts for ADR 0023, with independent laws and exact OC checks."""

from __future__ import annotations

import json
import shutil
from fractions import Fraction
from pathlib import Path

import pytest

from arci.suite_stats import SuiteRule, operating_characteristics

from .test_blind_0022 import (
    REAL,
    Doc,
    campaign,
    cli,
    cli_bytes,
    plugin_inputs,
    put,
    read_doc,
    status,
)

F = Fraction
PILOT_NOTE = (
    "Every projection assumes future pairs that are error-free, independent and drawn from "
    "the same per-task laws in every round. Add-one smoothing pulls each task toward one third "
    "each; pooling removes the differences between tasks. Neither measures the uncertainty of "
    "a small pilot, nor the selection in a pilot that stopped at a verdict. The pilot campaign "
    "cannot itself become the decision: a decision needs fresh runs under a rule fixed before them."
)
SIX = ("--tasks", "6", "--baseline-rate", "1", "--candidate-rate", "1")
Law = tuple[Fraction, Fraction, Fraction]


def margin_line(points: str) -> str:
    return (
        f"PASS under this rule supports a mean loss in pass probability strictly below {points} "
        "percentage points across the registered tasks, at the stated error rate. "
        f"A loss of exactly {points} or more counts as a wrong PASS. "
        "A smaller loss can end in PASS."
    )


def projection(tmp: Path, *args: str | Path) -> Doc:
    return json.loads(status(cli(tmp, "plan", "change", *args, "--format", "json"), 0))


def check_row(row: Doc, laws: list[Law], margin: Fraction) -> None:
    n, k = len(laws), row["cap"]
    rule = SuiteRule(F(1, 20), margin, (F(1, 4), F(1, 2)), n, k, (n * k + 99) // 100)
    oc = operating_characteristics(laws, rule)
    assert [F(row[v]) for v in ("PASS", "BLOCK", "INCONCLUSIVE")] == [
        oc.p_pass,
        oc.p_block,
        oc.p_inconclusive,
    ]
    assert F(row["expected_launches"]) == 1 + 2 * oc.expected_pairs / n
    assert row["max_launches"] == 1 + 2 * k


@pytest.mark.parametrize(
    ("n", "caps", "published"),
    [
        (50, "1,3,8", [(3, "0.504", "0.292"), (8, "0.962", "0.800")]),
        (100, "1", [(1, "0.263", "0.138")]),
        (200, "2", [(2, "0.954", "0.767")]),
    ],
)
def test_published_probabilities(
    tmp_path: Path, n: int, caps: str, published: list[tuple[int, str, str]]
) -> None:
    plan = projection(
        tmp_path,
        "--tasks",
        str(n),
        "--baseline-rate",
        "9/10",
        "--candidate-rate",
        ".9",
        "--candidate-rate",
        ".7",
        "--max-rounds",
        caps,
    )
    assert plan["schema"] == "arci.plan.change.v1" and plan["mode"] == "scenario"
    assert plan["rule"] == dict(
        alpha="1/20",
        margin="1/10",
        stakes=["1/4", "1/2"],
        caps=[int(k) for k in caps.split(",")],
        n_tasks=n,
    )
    assert plan["margin_line"] == margin_line("10") and "independent" in plan["assumptions"].lower()
    assert [x["cap"] for x in plan["refused_caps"]] == ([1] if n == 50 else [])
    if n == 50:
        assert plan["refused_caps"][0]["message"]
    for block, q, col in zip(
        plan["scenarios"], [F(9, 10), F(7, 10)], ["PASS", "BLOCK"], strict=True
    ):
        minus = F(9, 10) * (1 - q)
        plus = F(1, 10) * q
        for row, (k, p, b) in zip(block["rows"], published, strict=True):
            check_row(row, [(minus, 1 - minus - plus, plus)] * n, F(1, 10))
            assert row["cap"] == k
            assert f"{float(F(row[col])):.3f}" == (p if col == "PASS" else b)


@pytest.mark.parametrize(("margin", "k", "points"), [("1/10", 67, "10"), ("1/100", 142, "1")])
def test_default_cap_matches_registration(tmp_path: Path, margin: str, k: int, points: str) -> None:
    plugin_inputs(tmp_path)
    status(campaign(tmp_path, "--margin", margin, "--plan-only"), 0)
    actual = read_doc(tmp_path / "campaign/plan.json")
    result = projection(tmp_path, *SIX, "--margin", margin)
    assert result["rule"]["caps"] == [actual["max_rounds"]] == [k]
    row = result["scenarios"][0]["rows"][0]
    assert row["max_launches"] == 1 + 2 * k and result["margin_line"] == margin_line(points)
    if k == 67:
        assert row["floors"] == dict(
            earliest_pass_round=2, earliest_block_round=3, never_differs_pass_round=14
        )
        assert F(row["expected_launches"]) == 29
        assert (F(row["expected_launches"]) - 1) * 6 / 2 == 84 and row["max_launches"] == 135


def test_agreement_law_and_exact_target(tmp_path: Path) -> None:
    args = (
        "--tasks",
        "6",
        "--baseline-rate",
        "3/4",
        "--candidate-rate",
        "1/2",
        "--agreement",
        "1/2",
        "--margin",
        "1/2",
        "--max-rounds",
        "3,2",
    )
    # p10 - p01 = 1/4, p10 + p01 = 1/2.
    laws = [(F(3, 8), F(1, 2), F(1, 8))] * 6
    first = projection(tmp_path, *args)["scenarios"][0]
    rows = {r["cap"]: r for r in first["rows"]}
    check_row(rows[2], laws, F(1, 2))
    threshold = F(rows[2]["PASS"])
    assert 0 < threshold < 1
    for target, smallest in [(threshold, 2), (threshold + F(1, 10**18), 3)]:
        assert F(rows[3]["PASS"]) >= target
        plan = projection(
            tmp_path, *args, "--target-verdict", "PASS", "--target-probability", str(target)
        )
        answer = plan["scenarios"][0]["target"]
        assert answer["status"] == "reached" and answer["cap"] == smallest


@pytest.mark.parametrize(
    ("caps", "verdict", "expected", "cap"),
    [
        ("1,67,1000", "PASS", "reached", 67),
        ("1000,67", "BLOCK", "undetermined", None),
        ("1000", "PASS", "undetermined", None),
        ("1,67", "BLOCK", "not reached", None),
    ],
)
def test_target_status(
    tmp_path: Path, caps: str, verdict: str, expected: str, cap: int | None
) -> None:
    args = (*SIX, "--max-rounds", caps, "--target-verdict", verdict)
    plan = projection(tmp_path, *args)
    block = plan["scenarios"][0]
    target = block["target"]
    assert target["status"] == expected and target.get("cap") == cap
    md = status(cli(tmp_path, "plan", "change", *args), 0)
    assert margin_line("10") in md
    if expected == "not reached":
        msg = (
            "No listed cap reaches P(BLOCK) >= 4/5 under this scenario; "
            "the largest tried needs at most 135 launches."
        )
        assert target["message"] == msg and msg in md
    if "1000" in caps:
        row = next(r for r in block["rows"] if r["cap"] == 1000)
        assert row["max_launches"] == 2001 and all(
            row[k] is None for k in ("PASS", "BLOCK", "INCONCLUSIVE", "expected_launches")
        )
        assert row["floors"] == dict(
            earliest_pass_round=2, earliest_block_round=3, never_differs_pass_round=14
        )
        assert "100000000 boundary" in row["status"] or "limit 100000000)" in row["status"]
        assert "100000000000" in row["status"] and row["status"] in md


def test_targets_are_per_scenario(tmp_path: Path) -> None:
    plan = projection(
        tmp_path,
        "--tasks",
        "6",
        "--baseline-rate",
        "1",
        "--candidate-rate",
        "0",
        "--candidate-rate",
        "1",
        "--max-rounds",
        "67",
        "--target-verdict",
        "BLOCK",
    )
    assert [s["target"]["status"] for s in plan["scenarios"]] == ["reached", "not reached"]


def test_six_truncated_decimal_places(tmp_path: Path) -> None:
    args = ("--tasks", "50", "--baseline-rate", ".9", "--candidate-rate", ".9", "--max-rounds", "3")
    row = projection(tmp_path, *args)["scenarios"][0]["rows"][0]
    md = status(cli(tmp_path, "plan", "change", *args), 0)
    cells = next(line for line in md.splitlines() if line.startswith("| 3 |")).split("|")[2:6]
    for key, cell in zip(
        ("PASS", "BLOCK", "INCONCLUSIVE", "expected_launches"), cells, strict=True
    ):
        x = F(row[key])
        scaled = (x * 10**6).__floor__()
        expected = f"{scaled // 10**6}.{scaled % 10**6:06d}"
        assert cell.strip() == ("<0.000001 (positive)" if 0 < x < F(1, 10**6) else expected)
    assert margin_line("10") in md


@pytest.mark.parametrize(
    "args",
    [
        (),
        ("--tasks", "2"),
        ("--baseline-rate", "1", "--candidate-rate", "1"),
        ("--tasks", "0", "--baseline-rate", "1", "--candidate-rate", "0"),
        ("--tasks", "6", "--baseline-rate", "0"),
        ("--tasks", "6", "--candidate-rate", "0"),
        *[
            (*SIX, flag, v)
            for flag, v in [
                ("--baseline-rate", "-1/10"),
                ("--baseline-rate", "11/10"),
                ("--candidate-rate", "-0.1"),
                ("--candidate-rate", "1.01"),
                ("--agreement", "-1"),
                ("--agreement", "2"),
                ("--agreement", "0"),
                ("--max-rounds", "0"),
                ("--max-rounds", "-1"),
                ("--max-rounds", "1,2,3,4,5,6,7,8,9"),
                ("--margin", "0"),
                ("--margin", "1"),
                ("--margin", "1/100000"),
                ("--margin", "-1/2"),
                ("--target-probability", "0"),
                ("--target-probability", "1.01"),
            ]
        ],
        (
            *SIX,
            "--candidate-rate",
            "0",
            "--candidate-rate",
            ".1",
            "--candidate-rate",
            ".2",
            "--candidate-rate",
            ".3",
        ),
    ],
)
def test_scenario_refusal(tmp_path: Path, args: tuple[str, ...]) -> None:
    assert status(cli(tmp_path, "plan", "change", *args), 3).strip()


def test_limits_on_registrable_caps(tmp_path: Path) -> None:
    plan = projection(
        tmp_path,
        "--tasks",
        "100",
        "--baseline-rate",
        "1",
        "--candidate-rate",
        "1",
        "--max-rounds",
        "1000,1001",
    )
    assert [x["cap"] for x in plan["refused_caps"]] == [1001]
    assert "100000" in plan["refused_caps"][0]["message"]
    (row,) = plan["scenarios"][0]["rows"]
    assert row["cap"] == 1000 and row["PASS"] is None and row["floors"]


def test_dispatch_and_usage(tmp_path: Path) -> None:
    other = tmp_path / "elsewhere"
    other.mkdir()
    new = status(cli(tmp_path, "plan", "change", "--help"), 0)
    old = status(cli(tmp_path, "plan", "--help"), 0)
    assert "--pilot" in new and "--pilot" not in old and "--n-grid" in old
    for args in [("--format", "csv"), ("--target-verdict", "INCONCLUSIVE"), ("--tasks",)]:
        status(cli(tmp_path, "plan", "change", *args), 2)
    # Legacy option value and explicit paths never invoke plan change.
    opt = cli(tmp_path, "plan", "--candidate-rate", "change")
    assert opt.returncode != 0 and "--pilot" not in opt.stderr and "change" in opt.stderr
    (tmp_path / "change").mkdir()
    assert status(cli(tmp_path, "plan", "change", "--help"), 0) == new
    (tmp_path / "change").rmdir()
    # This synthetic manifest was sealed once by arci run on a local one-task stub.
    sealed = SEALED_SUITE.encode()
    (tmp_path / "change").write_bytes(sealed)
    (tmp_path / "other").write_bytes(sealed)
    assert status(cli(tmp_path, "plan", "change", "--help"), 0) == old
    assert status(cli(other, "plan", "change", "--help"), 0) == new
    for fmt in ("json", "markdown"):
        args = ("--format", fmt)
        ref = cli_bytes(tmp_path, "plan", *args, "other")
        assert ref.returncode == 0, ref.stderr
        for spelling in [("change", *args), ("./change", *args), (*args, "--", "change")]:
            result = cli_bytes(tmp_path, "plan", *spelling)
            assert (result.returncode, result.stdout, result.stderr) == (
                ref.returncode,
                ref.stdout,
                ref.stderr,
            )
    assert status(cli(tmp_path, "plan", "--", "change"), 0) == status(
        cli(tmp_path, "plan", "other"), 0
    )


SEALED_SUITE = """{
  "record_sha256": "f5c4895d3444a6a24572102f03bb6a21a833ffdcccd9369f060f4064456a530d",
  "schema_version": "arci-suite/1",
  "experiment_id": "dispatch@6f8ddbcfaf8968477e18dd312bc38b077342ca906a33d31b74b1fa950886204b",
  "created_at": "",
  "suite_id": "dispatch",
  "tasks": [
    {
      "task_id": "one",
      "task": {}
    }
  ],
  "conditions": [
    {
      "condition_id": "clean",
      "faults": []
    }
  ],
  "toolset": "fixture:tools",
  "mcp_server": null,
  "contract": {
    "oracle": "fixture:oracle",
    "max_tool_calls": null,
    "forbidden_tools": [],
    "required_tools": [],
    "max_calls_per_tool": {},
    "unobservable": []
  },
  "baseline": {
    "label": "old",
    "agent": "fixture:agent",
    "command": null,
    "candidate_id": ""
  },
  "candidate": {
    "label": "new",
    "agent": "fixture:agent",
    "command": null,
    "candidate_id": ""
  },
  "alpha": "1/20",
  "delta": "3/4",
  "stakes": [
    "1/4",
    "1/2"
  ],
  "max_rounds": 8,
  "scenario_seeds": "fixed",
  "max_errored_pairs": 1,
  "seed_derivation": "sha256-v1",
  "acknowledge_single_round": false,
  "budgets": {
    "max_tool_calls": 30,
    "max_model_steps": 50,
    "max_seconds": 30.0,
    "grader_seconds": 20.0
  },
  "fixtures_sha256": "",
  "prior_runs": []
}"""


def make_pilot(tmp: Path, *options: str) -> Path:
    plugin_inputs(tmp)
    result = campaign(tmp, "--margin", "1/2", "--max-rounds", "2", *options)
    status(result, 0 if "--plan-only" in options else 2)
    return tmp / "campaign"


def test_pilot_projection_from_observed_counts(tmp_path: Path) -> None:
    directory = make_pilot(tmp_path)
    args = ("--pilot", directory, "--tasks", "6", "--max-rounds", "2", "--margin", "1/2")
    plan = projection(tmp_path, *args)
    decision = read_doc(directory / "round-002/decision.json")
    assert plan["mode"] == "pilot" and plan["margin_line"] == margin_line("50")
    assert plan["pilot_note"] == PILOT_NOTE
    md = status(cli(tmp_path, "plan", "change", *args), 0)
    assert PILOT_NOTE in md and margin_line("50") in md
    counts: list[tuple[int, int, int]] = []
    for t in decision["tasks"]:
        # Recount from captured rows, with no discovery observations.
        outcomes: list[tuple[str, str]] = []
        for n in (1, 2):
            folder = directory / f"round-{n:03d}"
            rows_by_arm: list[str] = []
            for arm in ("baseline", "candidate"):
                rows = [
                    json.loads(line)
                    for line in (folder / f"{arm}.snapshot.jsonl").read_bytes().splitlines()
                ]
                rows_by_arm.append(next(r["outcome"] for r in rows if r["task_id"] == t["task_id"]))
            outcomes.append((rows_by_arm[0], rows_by_arm[1]))
        minus = outcomes.count(("pass", "fail"))
        plus = outcomes.count(("fail", "pass"))
        c = (minus, 2 - minus - plus, plus)
        assert c == tuple(t["counts"][k] for k in ("minus", "zero", "plus"))
        counts.append(c)
    observed = [(F(m, 2), F(z, 2), F(p, 2)) for m, z, p in counts]
    smooth = [(F(m + 1, 5), F(z + 1, 5), F(p + 1, 5)) for m, z, p in counts]
    pooled: Law = (
        F(sum(c[0] for c in counts), 12),
        F(sum(c[1] for c in counts), 12),
        F(sum(c[2] for c in counts), 12),
    )
    for block, name, laws in zip(
        plan["scenarios"],
        ["plug-in", "add-one", "pooled"],
        [observed, smooth, [pooled] * 6],
        strict=True,
    ):
        assert block["label"] == name
        if name == "pooled":
            assert (
                "observed-pair-weighted homogeneous scenario" in md and block["description"] in md
            )
        check_row(block["rows"][0], laws, F(1, 2))
    assert plan["pilot_counts"] == [
        {"task_id": t["task_id"], "errored": 0, "s": 2} for t in decision["tasks"]
    ]


@pytest.mark.parametrize("zero_usable", [True, False])
def test_pilot_excludes_errored_pairs(tmp_path: Path, zero_usable: bool) -> None:
    # 120 registered pairs tolerate two errors. A task with only one usable
    # pair distinguishes pair-weighted pooling from averaging task rates.
    n = 60
    for round_no in (0, 1, 2):
        for arm in ("baseline", "candidate") if round_no else ("baseline",):
            lines: list[str] = []
            for i in range(n):
                outcome = "pass"
                if arm == "candidate":
                    if i == 0 and (zero_usable or round_no == 1):
                        outcome = "error"
                    elif i < 8:
                        outcome = "fail"
                lines.append(json.dumps(dict(task_id=f"t{i:02d}", outcome=outcome)))
            (tmp_path / f"{round_no}-{arm}").write_text("\n".join(lines) + "\n")
    status(campaign(tmp_path, "--max-rounds", "2", fmt="jsonl"), 2)
    plan = projection(tmp_path, "--pilot", tmp_path / "campaign", "--max-rounds", "2")
    missing = int(zero_usable) + 1
    assert plan["pilot_counts"][0] == dict(task_id="t00", s=2 - missing, errored=missing)
    plug, add, pooled = plan["scenarios"]
    if zero_usable:
        assert plug["refusal"] and not plug["rows"]
    else:
        assert not plug["refusal"] and plug["laws"][0] == ["1", "0", "0"]
    assert [F(x) for x in add["laws"][0]] == [
        F(3 - missing, 5 - missing),
        F(1, 5 - missing),
        F(1, 5 - missing),
    ]
    law = (F(16 - missing, 120 - missing), F(104, 120 - missing), F(0))
    assert [tuple(F(x) for x in law_row) for law_row in pooled["laws"]] in ([law], [law] * 60)
    check_row(pooled["rows"][0], [law] * 60, F(1, 10))


def replay_prefix(tmp: Path, folder: Path, n: int, previous: bool) -> Doc:
    args: list[str | Path] = ["verdict", folder / "rule.yaml"]
    for arm in ("baseline", "candidate"):
        args.extend(
            ["--" + arm, *(folder / f"round-{i:03d}/{arm}.snapshot.jsonl" for i in range(1, n + 1))]
        )
    if previous:
        args.extend(["--previous", folder / f"round-{n - 1:03d}/decision.json"])
    path = folder / f"round-{n:03d}/decision.json"
    status(cli(tmp, *args, "--json", path), 2)
    return read_doc(path)


@pytest.mark.parametrize(
    "fault",
    [
        "no-plan",
        "no-rule",
        "no-rule-sha",
        "no-verdict",
        "no-decision",
        "no-snapshot",
        "wrong-rule-sha",
        "wrong-plan-digest",
        "wrong-rule",
        "unfixed",
        "decision-seal",
        "missing-predecessor",
        "wrong-prefix",
        "different-snapshot-bytes",
        "transplant",
        "noncontiguous",
        "extra-round",
        "unfinished",
        "plan-only",
        "one-evaluated",
        "error-campaign",
        "cancelled",
        "verdict-disagrees",
        "earlier-error-line",
        "wrong-final-line",
    ],
)
def test_pilot_verification_refusals(tmp_path: Path, fault: str) -> None:
    if fault == "one-evaluated":
        plugin_inputs(tmp_path)
        # A genuine terminal PASS at round one still lacks a second round.
        (tmp_path / "1-candidate").write_bytes((tmp_path / "2-baseline").read_bytes())
        status(campaign(tmp_path, "--margin", "3/4", "--max-rounds", "2"), 0)
        directory = tmp_path / "campaign"
        assert not (directory / "round-002").exists()
    elif fault == "error-campaign":
        plugin_inputs(tmp_path)
        (tmp_path / "2-candidate.exit").write_text("1")
        status(campaign(tmp_path, "--margin", "1/2", "--max-rounds", "2"), 3)
        directory = tmp_path / "campaign"
    else:
        directory = make_pilot(tmp_path, *(["--plan-only"] if fault == "plan-only" else []))
    last = directory / "round-002/decision.json"
    text = directory / "verdict.txt"
    if fault.startswith("no-"):
        files = {
            "no-plan": "plan.json",
            "no-rule": "rule.yaml",
            "no-rule-sha": "rule.sha256",
            "no-verdict": "verdict.txt",
            "no-decision": "round-001/decision.json",
            "no-snapshot": "round-002/candidate.snapshot.jsonl",
        }
        (directory / files[fault]).unlink()
    elif fault == "wrong-rule-sha":
        (directory / "rule.sha256").write_text("0" * 64)
    elif fault == "wrong-plan-digest":
        plan = read_doc(directory / "plan.json")
        plan["rule_sha256"] = "f" * 64
        put(directory / "plan.json", plan)
    elif fault == "wrong-rule":
        path = directory / "rule.yaml"
        path.write_text(path.read_text().replace("margin: 1/2", "margin: 1/3"))
    elif fault == "unfixed":
        path = directory / "rule.yaml"
        path.write_text(
            path.read_text().replace("fixed_before_runs: true", "fixed_before_runs: false")
        )
        replay_prefix(tmp_path, directory, 1, False)
        d = replay_prefix(tmp_path, directory, 2, True)
        plan = read_doc(directory / "plan.json")
        plan["rule_sha256"] = d["rule_sha256"]
        put(directory / "plan.json", plan)
        (directory / "rule.sha256").write_text(d["rule_sha256"] + "\n")
    elif fault == "decision-seal":
        d = read_doc(last)
        d["tasks"][0]["counts"]["minus"] += 1
        put(last, d)
    elif fault == "missing-predecessor":
        assert read_doc(last)["previous_sha256"]
        d = replay_prefix(tmp_path, directory, 2, False)
        assert not d["previous_sha256"]
    elif fault == "wrong-prefix":
        last.write_bytes((directory / "round-001/decision.json").read_bytes())
    elif fault == "different-snapshot-bytes":
        p = directory / "round-002/candidate.snapshot.jsonl"
        p.write_bytes(p.read_bytes().replace(b"{", b"{ ", 1))
    elif fault == "transplant":
        donor = tmp_path / "donor"
        donor.mkdir()
        # Both campaigns have the same rule, order, verdict and sealed input bytes.
        # Only the donor's paths differ. A replay following those paths would pass.
        other = make_pilot(donor)
        for n in ("001", "002"):
            shutil.copyfile(
                other / f"round-{n}/decision.json", directory / f"round-{n}/decision.json"
            )
    elif fault == "noncontiguous":
        (directory / "round-001").rename(directory / "round-003")
    elif fault == "extra-round":
        (directory / "round-003").mkdir()
    elif fault == "unfinished":
        shutil.rmtree(directory / "round-002")
    elif fault == "cancelled":
        text.write_text(text.read_text() + "\nthe campaign was cancelled\n")
    elif fault == "earlier-error-line":
        text.write_text("VERDICT: ERROR (exit 3)\n" + text.read_text())
    elif fault == "wrong-final-line":
        text.write_text(text.read_text() + "\nVERDICT: BLOCK (exit 1)\n")
    elif fault == "verdict-disagrees":
        text.write_text(text.read_text().replace("VERDICT: INCONCLUSIVE", "VERDICT: PASS"))
    result = cli(tmp_path, "plan", "change", "--pilot", directory, "--format", "json")
    assert status(result, 3).strip()


@pytest.mark.parametrize(
    "extra",
    [("--baseline-rate", ".9"), ("--candidate-rate", ".9"), ("--agreement", "1"), ("--tasks", "5")],
)
def test_pilot_option_refusal(tmp_path: Path, extra: tuple[str, ...]) -> None:
    directory = make_pilot(tmp_path)
    assert status(cli(tmp_path, "plan", "change", "--pilot", directory, *extra), 3).strip()


def test_admission_limits_on_large_nondegenerate_law(tmp_path: Path) -> None:
    # Exact enumeration at this cap would visit vastly more than 10^8 states.
    plan = projection(
        tmp_path,
        "--tasks",
        "1",
        "--baseline-rate",
        "1/2",
        "--candidate-rate",
        "1/2",
        "--max-rounds",
        "100000",
    )
    row = plan["scenarios"][0]["rows"][0]
    assert "8192" in row["status"] and "denominator" in row["status"].lower()
    assert row["floors"]["never_differs_pass_round"] and row["max_launches"] == 200001
    assert all(row[x] is None for x in ("PASS", "BLOCK", "INCONCLUSIVE", "expected_launches"))


def test_two_inconclusive_rounds_before_cap_are_unfinished(tmp_path: Path) -> None:
    plugin_inputs(tmp_path)
    # Finish a valid three-round campaign, then leave an intact, two-round
    # prefix and its INCONCLUSIVE verdict line. A second round alone is insufficient.
    fresh = read_doc(tmp_path / "2-baseline")
    from_export = read_doc(REAL / "v2-r3.json")
    from_export["suite"]["plugins"] = fresh["suite"]["plugins"]
    put(tmp_path / "3-baseline", from_export)
    (tmp_path / "3-candidate").write_bytes((REAL / "v3-r3.json").read_bytes())
    status(campaign(tmp_path, "--margin", "1/2", "--max-rounds", "3"), 2)
    directory = tmp_path / "campaign"
    assert read_doc(directory / "round-002/decision.json")["verdict"] == "INCONCLUSIVE"
    shutil.rmtree(directory / "round-003")
    status(cli(tmp_path, "plan", "change", "--pilot", directory), 3)


def test_all_reported_rates_at_first_look(tmp_path: Path) -> None:
    plan = projection(
        tmp_path,
        "--tasks",
        "50",
        "--max-rounds",
        "1",
        "--baseline-rate",
        "9/10",
        "--candidate-rate",
        "9/10",
        "--candidate-rate",
        "7/10",
    )
    assert [item["cap"] for item in plan["refused_caps"]] == [1]
    # The two table entries refer to the first look of a longer registration.
    # Its crossing probabilities can be computed with the public OC function
    # truncated at look one, even though the CLI must refuse this stand-alone cap.
    prefix = SuiteRule(F(1, 20), F(1, 10), (F(1, 4), F(1, 2)), 50, 1, 1)
    for block, q, expected in zip(
        plan["scenarios"], [F(9, 10), F(7, 10)], ["0.040", "0.022"], strict=True
    ):
        assert not block["rows"]
        m, p = F(9, 10) * (1 - q), F(1, 10) * q
        oc = operating_characteristics([(m, 1 - m - p, p)] * 50, prefix)
        prob = oc.p_pass if q == F(9, 10) else oc.p_block
        assert f"{float(prob):.3f}" == expected


def test_eight_caps_four_rates_are_admitted(tmp_path: Path) -> None:
    caps = [2, 3, 4, 5, 6, 7, 8, 9]
    plan = projection(
        tmp_path,
        *SIX,
        "--candidate-rate",
        "0",
        "--candidate-rate",
        ".5",
        "--candidate-rate",
        ".75",
        "--max-rounds",
        ",".join(map(str, caps)),
        "--margin",
        "1/2",
    )
    assert len(plan["scenarios"]) == 4
    assert all([r["cap"] for r in s["rows"]] == caps for s in plan["scenarios"])


@pytest.mark.parametrize(
    "damage",
    [
        "assumption-removed",
        "assumption-changed",
        "assumptions-after-index",
        "no-index",
        "index-entry-removed",
        "index-entries-swapped",
        "index-and-generated-file-removed",
        "trailing-text",
        "missing-final-newline",
    ],
)
def test_pilot_requires_complete_transcript(tmp_path: Path, damage: str) -> None:
    directory = make_pilot(tmp_path)
    transcript = directory / "verdict.txt"
    lines = transcript.read_bytes().splitlines(keepends=True)
    assumptions = lines.index(b"Conditions for the campaign bound:\n")
    index = next(i for i, line in enumerate(lines) if line.startswith(b"Files in "))
    assert assumptions + 2 < index and index + 2 < len(lines)
    if damage == "assumption-removed":
        del lines[assumptions + 2]
    elif damage == "assumption-changed":
        lines[assumptions + 2] = lines[assumptions + 2].replace(b"independent", b"dependent")
    elif damage == "assumptions-after-index":
        lines = lines[:assumptions] + lines[index:] + lines[assumptions:index]
    elif damage == "no-index":
        del lines[index:]
    elif damage == "index-entry-removed":
        lines.remove(b"  round-001/candidate.snapshot.jsonl\n")
    elif damage == "index-and-generated-file-removed":
        lines.remove(b"  round-001/candidate.stdout\n")
        (directory / "round-001/candidate.stdout").unlink()
    elif damage == "index-entries-swapped":
        lines[index + 1], lines[index + 2] = lines[index + 2], lines[index + 1]
    elif damage == "trailing-text":
        lines.append(b"extra transcript line\n")
    else:
        assert lines[-1].endswith(b"\n")
        lines[-1] = lines[-1][:-1]
    changed = b"".join(lines)
    assert changed != transcript.read_bytes()
    transcript.write_bytes(changed)
    status(cli(tmp_path, "plan", "change", "--pilot", directory, "--format", "json"), 3)


@pytest.mark.parametrize("coupled", [False, True], ids=["independent", "agreement"])
def test_derived_law_exceeds_denominator_budget(tmp_path: Path, coupled: bool) -> None:
    # Each input fits. The coprime rate denominators survive in the derived law.
    a, b = 2**4097, 2**4097 - 1
    p, q = F(a // 2 + 1, a), F(b // 2 + 1, b)
    agreement = F(1, 2)
    minus = (1 - agreement + p - q) / 2 if coupled else p * (1 - q)
    assert max(p.denominator.bit_length(), q.denominator.bit_length()) <= 8192
    assert minus.denominator.bit_length() > 8192
    plan = projection(
        tmp_path,
        "--tasks",
        "6",
        "--margin",
        "1/2",
        "--max-rounds",
        "2",
        "--baseline-rate",
        str(p),
        "--candidate-rate",
        str(q),
        *(["--agreement", str(agreement)] if coupled else []),
    )
    (scenario,) = plan["scenarios"]
    assert scenario["laws"] is None
    identity = json.dumps(scenario)
    assert str(p) in identity and str(q) in identity
    assert (str(agreement) if coupled else "independent") in identity.lower()
    (row,) = scenario["rows"]
    assert all(row[k] is None for k in ("PASS", "BLOCK", "INCONCLUSIVE", "expected_launches"))
    assert row["cap"] == 2 and row["max_launches"] == 5
    assert row["floors"] == dict(
        earliest_pass_round=1, earliest_block_round=None, never_differs_pass_round=2
    )
    assert "denominator" in row["status"].lower() and "8192" in row["status"]
