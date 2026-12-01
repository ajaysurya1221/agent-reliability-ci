"""All fixtures are generated locally. No study record is a test input."""

import itertools
import json
import random
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path
from statistics import correlation, variance
from typing import Any

import pytest

ANALYSIS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ANALYSIS))
import depcount as dc  # noqa: E402

Row = dict[str, Any]


def dump(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def jsonl(path: Path, rows: list[Row]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def matrix(rows: list[tuple[int, ...]]) -> dc.Campaign:
    tasks = tuple(f"t{i}" for i in range(len(rows[0])))
    return dc.Campaign(
        tasks,
        {
            n: {t: dc.Pair(int(d == -1), int(d == 1)) for t, d in zip(tasks, row, strict=True)}
            for n, row in enumerate(rows, 1)
        },
    )


def test_independent_binary_arm_outcomes() -> None:
    rows = [(b - a, d - c) for a, b, c, d in itertools.product((0, 1), repeat=4)]
    est = dc.estimate(matrix(rows), None, random.Random(dc.SEED))
    assert est.r == 1 and est.flagged is False


def test_shared_shock_and_strict_thresholds() -> None:
    est = dc.estimate(matrix([(v,) * 4 for v in (-1, 1) * 5]), None, random.Random(dc.SEED))
    assert est.r == 4 and est.flagged and est.q975 is not None and est.q975 < est.r
    assert est.lag_one == -1
    # With only two rounds the upper quantile can equal the observed R > 2.
    tied = dc.estimate(matrix([(-1,) * 3, (1,) * 3]), None, random.Random(dc.SEED))
    assert tied.r == tied.q975 == 3 and tied.flagged is False
    two = dc.estimate(matrix([(v, v) for v in (-1, 1) * 4]), None, random.Random(dc.SEED))
    assert two.r == 2 and two.q975 is not None and two.q975 < 2 and two.flagged is False


@pytest.mark.parametrize("rows", [[(0, 0)] * 5, [(1, -1)]])
def test_undefined_ratio(rows: list[tuple[int, ...]]) -> None:
    est = dc.estimate(matrix(rows), None, random.Random(dc.SEED))
    assert est.n == len(rows) and est.k == 2
    assert est.r is est.q975 is est.p is est.flagged is est.lag_one is None


def test_error_treatments_and_counts() -> None:
    c = matrix([(0, 1, -1), (1, 0, 1), (-1, -1, 1), (0, 1, 1)])
    c.rounds[2]["t0"] = dc.Pair(None, 1, "old")
    c.rounds[2]["t2"] = dc.Pair(0, None, "old")
    c.rounds[4]["t1"] = dc.Pair(None, None, "new")
    report = dc.count_campaign(c, random.Random(dc.SEED))
    errors = report["errors"]
    assert errors["by_side"] == {"old_only": 1, "new_only": 1, "both": 1}
    assert (
        errors["by_first"]["old"] == errors["by_round"][2] == dict(old_only=1, new_only=1, both=0)
    )
    assert (
        errors["by_first"]["new"] == errors["by_round"][4] == dict(old_only=0, new_only=0, both=1)
    )
    assert all(value == 0 for value in errors["by_round"][1].values())
    for treatment, fill in (("complete_cases", None), ("minus_one", -1), ("plus_one", 1)):
        rows = [[0, 1, -1], [-1, -1, 1]]
        if fill is not None:
            rows.extend([[fill, 0, fill], [0, fill, 1]])
        r = variance([sum(row) for row in rows]) / sum(
            variance(col) for col in zip(*rows, strict=True)
        )
        result = report["treatments"][treatment]
        assert result["n"] == len(rows) and result["k"] == 3
        assert result["r"] == pytest.approx(r, abs=0.00000051)
    assert report["treatments"]["complete_cases"]["lag_pairs"] == 0
    empty = dc.Campaign(("a",), {1: {"a": dc.Pair(None, None)}})
    complete = dc.estimate(empty, None, random.Random(dc.SEED))
    assert (complete.n, complete.k, complete.r) == (0, 1, None)


def test_original_round_adjacency_and_pearson() -> None:
    totals = {1: 3, 2: 1, 3: -1, 5: 0, 6: 3, 8: -3}
    n, rho = dc.lag_one(totals)
    assert n == 3 and rho == pytest.approx(correlation([3, 1, 0], [1, -1, 3]))
    assert dc.lag_one({1: 1, 2: 0, 4: -1, 5: 2}) == (2, None)
    assert dc.lag_one({1: 0, 2: 0, 3: 0, 4: 1}) == (3, None)
    assert dc.lag_one({1: 1, 2: 0, 3: 0, 4: 0}) == (3, None)


def change(
    root: Path,
    rows: list[tuple[int, ...]],
    schema: str = "arci-outcomes/1",
    claude: bool = False,
) -> None:
    c = matrix(rows)
    dump(root / "plan.json", dict(tasks=c.tasks, arm_order=[["candidate", "baseline"]] * len(rows)))
    (root / "discovery").mkdir()
    (root / "discovery" / "baseline.snapshot.jsonl").write_text("never read")
    for n, pairs in c.rounds.items():
        directory = root / f"round-{n:03d}"
        dump(directory / "decision.json", dict(schema_version=schema, last_round_evaluated=n))
        for arm in ("baseline", "candidate"):
            records: list[Row] = []
            for task, pair in pairs.items():
                value = pair.old if arm == "baseline" else pair.new
                row = dict(task_id=task, outcome="pass" if value else "fail")
                if claude:
                    row.update(reader="claude-plugin-eval", source_sha256="a" * 64)
                records.append(row)
            jsonl(
                directory / f"{arm}.snapshot.jsonl",
                records if arm == "baseline" else list(reversed(records)),
            )


def label_change(root: Path, label: str) -> None:
    plan = json.loads((root / "plan.json").read_bytes())
    if label == "Claude":
        plan.update(
            format="claude-plugin-eval",
            baseline="claude plugin eval old",
            candidate="claude plugin eval new",
        )
    else:
        for arm in dc.SIDES:
            plan[arm] = f"python agent.py --campaign={label}"
        dump(
            root.parent / "command.json",
            [
                "check-change",
                "--baseline",
                plan["baseline"],
                "--candidate",
                plan["candidate"],
                "--out-dir",
                f"/stage/campaigns/{label}/campaign",
            ],
        )
    dump(root / "plan.json", plan)


@pytest.mark.parametrize(
    ("schema", "claude"),
    [
        ("arci-outcomes/1", False),
        ("arci-outcomes/1", True),
        ("arci-change-decision/2", False),
    ],
)
def test_check_change_readers(tmp_path: Path, schema: str, claude: bool) -> None:
    change(tmp_path, [(1, -1), (0, 1)], schema, claude)
    jsonl(tmp_path / "round-003" / "candidate.snapshot.jsonl", [dict(garbage=True)])
    # One missing old task and one explicit new error.
    jsonl(tmp_path / "round-002" / "baseline.snapshot.jsonl", [dict(task_id="t0", outcome="fail")])
    jsonl(
        tmp_path / "round-002" / "candidate.snapshot.jsonl",
        [dict(task_id="t0", outcome="error"), dict(task_id="t1", outcome="pass")],
    )
    (tmp_path / "verdict.txt").write_text(
        "ERROR: the campaign was cancelled, so there is no verdict.\n"
    )
    c = dc.read_check_change(tmp_path, "interrupted-prefix")
    assert list(c.rounds) == [1, 2]
    assert c.rounds[1]["t0"] == dc.Pair(0, 1, "new")
    assert c.rounds[1]["t1"] == dc.Pair(1, 0, "new")
    assert c.rounds[2]["t0"].error == "new_only"
    assert c.rounds[2]["t1"].error == "old_only"


def test_missing_and_conflicting_launch_records(tmp_path: Path) -> None:
    change(tmp_path, [(1, -1)])
    dump(tmp_path / "plan.json", dict(tasks=["t1", "t0"]))
    assert dc.read_check_change(tmp_path).rounds[1]["t0"].first == "not recorded"
    (tmp_path / "verdict.txt").write_text(
        "Launch record (discovery excluded from scoring):\n"
        "  round-001/candidate: exit 0\n  round-001/baseline: exit 0\n"
    )
    assert dc.read_check_change(tmp_path).rounds[1]["t0"].first == "new"
    dump(tmp_path / "plan.json", dict(tasks=["t0", "t1"], arm_order=[["baseline", "candidate"]]))
    with pytest.raises(ValueError, match="disagree"):
        dc.read_check_change(tmp_path)


def size_claim(root: Path) -> tuple[Path, list[Row]]:
    run = "synthetic"
    experiment = run + "@" + "0" * 64
    store = root / "store" / experiment
    tasks = ["z", "a"]
    manifest = dict(
        experiment_id=experiment,
        suite_id=run,
        max_rounds=3,
        tasks=[dict(task_id=t, task=dict(order_id=t.upper())) for t in tasks],
        conditions=[dict(condition_id="clean")],
    )
    dump(store / "manifest.json", manifest)
    assignments: list[Row] = []
    trials: list[Row] = []
    for n, task, arm in itertools.product(range(1, 4), tasks, ("baseline", "candidate")):
        seed = n * 10 + tasks.index(task)
        pair_id = f"r{n:06d}:{task}:clean"
        identity = dict(task_id=task, arm=arm, seed=seed, trial_id=f"{pair_id}:{arm}")
        assignments.append(dict(**identity, run=run, round=n, order_id=task.upper()))
        if n < 3:
            success = task == "a" and arm == "candidate"
            outcome = "ERROR" if (n, task, arm) == (2, "z", "candidate") else "FAIL"
            trials.append(
                dict(
                    **identity,
                    pair_id=pair_id,
                    experiment_id=experiment,
                    condition_id="clean",
                    outcome=outcome,
                    final_state={} if success else None,
                    contract=dict(success=success, grader_error=None),
                    agent_claimed_success=not success,
                )
            )
    dump(root / "snapshot" / "prepared" / f"{run}.assignments.json", list(reversed(assignments)))
    jsonl(store / "trials.jsonl", list(reversed(trials)))
    dump(store / "decision.json", dict(history=[dict(round=1), dict(round=2)]))
    return store, trials


def test_size_zero_assignments_final_state_and_pair_order(tmp_path: Path) -> None:
    store, trials = size_claim(tmp_path)
    c = dc.read_size_zero(tmp_path)
    assert dc.read_size_zero(store) == c
    assert c.tasks == ("a", "z") and list(c.rounds) == [1, 2]
    assert c.rounds[1] == {"a": dc.Pair(0, 1, "old"), "z": dc.Pair(0, 0, "old")}
    assert c.rounds[2] == {"a": dc.Pair(0, 1, "new"), "z": dc.Pair(0, None, "old")}
    jsonl(store / "trials.jsonl", trials[:-1])
    with pytest.raises(ValueError, match="incomplete round"):
        dc.read_size_zero(store)
    (store / "decision.json").unlink()
    with pytest.raises(ValueError, match="incomplete round"):
        dc.read_size_zero(store)
    dump(tmp_path / "execution.json", dict(exit_code=-2))
    assert list(dc.read_size_zero(store, "interrupted-prefix").rounds) == [1]
    with pytest.raises(ValueError, match="execution"):
        dc.read_size_zero(store, "error-prefix")


@pytest.mark.parametrize("defect", ["duplicate", "unknown", "seed", "missing assignments"])
def test_size_zero_rejects_bad_join(tmp_path: Path, defect: str) -> None:
    store, trials = size_claim(tmp_path)
    if defect == "missing assignments":
        next((tmp_path / "snapshot" / "prepared").glob("*.json")).unlink()
        with pytest.raises(FileNotFoundError, match=r"assignments\.json"):
            dc.read_size_zero(store)
        return
    if defect == "duplicate":
        trials.append(trials[0])
    elif defect == "unknown":
        trials[0]["trial_id"] = "foreign"
    else:
        trials[0]["seed"] += 1
    jsonl(store / "trials.jsonl", trials)
    with pytest.raises(ValueError, match=r"duplicate trial|unmatched trial"):
        dc.read_size_zero(store)


def test_cli_uses_one_stream_across_campaigns_and_treatments(tmp_path: Path) -> None:
    # An undefined constant campaign still consumes its registered shuffles.
    roster = json.loads((ANALYSIS / "roster.json").read_bytes())
    flat, _, _, first, second = roster[:5]
    change(tmp_path / flat["path"], [(0, 0)] * 4)
    rows = [(-1, 1), (0, -1), (1, 0), (1, 1)]
    for row in (first, second):
        change(tmp_path / row["path"], rows)
    for row in (flat, first, second):
        label_change(tmp_path / row["path"], row["label"])
    # The published Live-1 local stores record the label in the plan alone.
    (tmp_path / flat["path"]).parent.joinpath("command.json").unlink()
    out = tmp_path / "results.json"
    dispositions = [dict(label=r["label"], disposition="unstarted") for r in roster]
    for n in (0, 3, 4):
        dispositions[n]["disposition"] = "counted"
    for entry, status, line, index in (
        (
            first,
            "interrupted-prefix",
            "ERROR: the campaign was cancelled, so there is no verdict.",
            3,
        ),
        (second, "error-prefix", "VERDICT: ERROR (exit 3)", 4),
    ):
        folder = tmp_path / entry["path"]
        (folder / "verdict.txt").write_text(line + "\n")
        (folder / "round-005").mkdir()
        dispositions[index]["disposition"] = status
    dispositions[1]["disposition"] = "void"
    dump(tmp_path / "dispositions.json", dispositions)
    args = [
        sys.executable,
        str(ANALYSIS / "depcount.py"),
        "--out",
        str(out),
        "--roster",
        str(ANALYSIS / "roster.json"),
        "--dispositions",
        str(tmp_path / "dispositions.json"),
    ]

    def invoke() -> str:
        return subprocess.run(args, cwd=tmp_path, check=True, capture_output=True, text=True).stdout

    changed = tmp_path / "roster.json"
    dump(changed, list(reversed(roster)))
    other = list(args)
    other[other.index("--roster") + 1] = str(changed)
    refused = subprocess.run(other, cwd=tmp_path, capture_output=True, text=True)
    assert refused.returncode == 2 and "registered SHA-256" in refused.stderr
    assert not out.exists()
    stdout = invoke()
    raw = out.read_bytes()
    assert invoke() == stdout and out.read_bytes() == raw
    result = json.loads(raw)
    assert result["campaigns_examined"] == 3
    assert [c["label"] for c in result["campaigns"]] == [r["label"] for r in roster]
    assert (
        "undefined" in stdout
        and f"| {result['campaigns'][4]['treatments']['plus_one']['r']:.6f} |" in stdout
    )

    rng = random.Random(20261201)
    for _ in range(3 * 10_000 * 2):
        rng.shuffle([0] * 4)
    columns = list(zip(*rows, strict=True))
    denominator = sum(variance([Fraction(x) for x in col]) for col in columns)
    ratios: dict[int, Fraction] = {}
    # Enumerate possible sums of squared row totals with a separate variance oracle.
    for second in itertools.permutations(columns[1]):
        totals = [a + b for a, b in zip(columns[0], second, strict=True)]
        ratios[sum(x * x for x in totals)] = variance(list(map(Fraction, totals))) / denominator
    observed = ratios[sum(sum(row) ** 2 for row in rows)]
    for campaign in result["campaigns"][3:5]:
        for name in ("complete_cases", "minus_one", "plus_one"):
            reference: list[Fraction] = []
            for _ in range(10_000):
                a, b = map(list, columns)
                rng.shuffle(a)
                rng.shuffle(b)
                reference.append(ratios[sum((x + y) ** 2 for x, y in zip(a, b, strict=True))])
            tail = sum(value >= observed for value in reference)
            est = campaign["treatments"][name]
            assert est["at_least_observed"] == tail
            assert est["p"] == round((tail + 1) / 10_001, 6)
            assert est["q975"] == round(float(sorted(reference)[9749]), 6)
            assert est["r"] == round(float(observed), 6)


def test_error_campaign_keeps_evaluated_round_and_skips_full_undecided_tail(tmp_path: Path) -> None:
    change(tmp_path, [(1, 0), (0, -1)])
    (tmp_path / "round-002" / "decision.json").unlink()
    (tmp_path / "verdict.txt").write_text("VERDICT: ERROR (exit 3)\n")
    assert list(dc.read_check_change(tmp_path, "error-prefix").rounds) == [1]


def test_early_stop_before_any_evaluated_round(tmp_path: Path) -> None:
    dump(tmp_path / "plan.json", dict(tasks=["t0", "t1"]))
    campaign = dc.read_check_change(tmp_path)
    report = dc.count_campaign(campaign, random.Random(dc.SEED))
    assert not report["pairs"]
    for est in report["treatments"].values():
        assert (est["n"], est["k"], est["r"], est["flagged"]) == (0, 2, None, None)


@pytest.mark.parametrize(
    "defect", ["missing", "extra", "duplicate", "reordered", "unknown", "alias"]
)
def test_dispositions_and_store_identity(tmp_path: Path, defect: str) -> None:
    roster = [dict(label=t, format="check-change", path=t) for t in ("A", "B")]
    dispositions = [dict(label=t, disposition="void") for t in ("A", "B")]
    if defect == "missing":
        dispositions.pop()
    elif defect == "extra":
        dispositions.append(dict(label="C", disposition="void"))
    elif defect == "duplicate":
        dispositions[1]["label"] = "A"
    elif defect == "reordered":
        dispositions.reverse()
    elif defect == "unknown":
        dispositions[0]["disposition"] = "other"
    else:
        (tmp_path / "A").mkdir()
        (tmp_path / "B").symlink_to(tmp_path / "A", target_is_directory=True)
    with pytest.raises(ValueError):
        dc.count(roster, dispositions, tmp_path)


@pytest.mark.parametrize("status", ["counted", "interrupted-prefix", "error-prefix"])
def test_tail_requires_corresponding_record(tmp_path: Path, status: str) -> None:
    change(tmp_path, [(1, 0), (0, -1)])
    (tmp_path / "round-002/decision.json").unlink()
    (tmp_path / "verdict.txt").write_text("VERDICT: PASS (exit 0)\n")
    with pytest.raises(ValueError):
        dc.read_check_change(tmp_path, status)


def test_registered_order() -> None:
    roster = json.loads((ANALYSIS / "roster.json").read_bytes())
    labels = ["G-CONTROL", "G-SUBTLE", "G-MIXED", "Claude", "G-PLANTED", "Q9-FLOOR", "G-MIXED-CRIT"]
    labels.extend(f"Q4-NULL-{n:02d}" for n in range(1, 13))
    labels.extend(
        f"size0-d{day}-{model}-{arm}"
        for day in (1, 2)
        for model in ("g12", "q2", "q4", "q9")
        if day == 1 or model != "g12"
        for arm in ("clean", "null")
    )
    assert [row["label"] for row in roster] == labels
    assert len({row["path"] for row in roster}) == 33
    assert [r["format"] for r in roster] == ["check-change"] * 19 + ["size-0"] * 14


@pytest.mark.parametrize("source", ["both", "command", "plan", "candidate", "out-dir"])
def test_copied_campaign_label(tmp_path: Path, source: str) -> None:
    root = tmp_path / "Q4-NULL-02/campaign"
    change(root, [(1, -1)])
    label_change(root, "Q4-NULL-02")
    command = root.parent / "command.json"
    if source in ("both", "plan", "candidate"):
        plan = json.loads((root / "plan.json").read_bytes())
        for arm in ["candidate"] if source == "candidate" else dc.SIDES:
            plan[arm] = "python agent.py --campaign=Q4-NULL-01"
        dump(root / "plan.json", plan)
    if source in ("both", "command", "out-dir"):
        argv = json.loads(command.read_bytes())
        for i in [-1] if source == "out-dir" else [2, 4]:
            argv[i] = argv[i].replace("Q4-NULL-02", "Q4-NULL-01")
        dump(command, argv)
    roster = [dict(label="Q4-NULL-02", format="check-change", path="Q4-NULL-02/campaign")]
    with pytest.raises(ValueError, match="label"):
        dc.count(roster, [dict(label="Q4-NULL-02", disposition="counted")], tmp_path)


@pytest.mark.parametrize("index", ["files", "launch", "manifest"])
def test_deleted_indexed_round(tmp_path: Path, index: str) -> None:
    change(tmp_path, [(1, -1), (0, 1)])
    shutil.rmtree(tmp_path / "round-002")
    text = "VERDICT: PASS (exit 0)\n"
    if index == "manifest":
        dump(
            tmp_path / "manifest.json",
            dict(files=[dict(path=f"round-{n:03d}/decision.json") for n in [1, 2]]),
        )
    elif index == "files":
        text += (
            "Files in /stage/campaign:\n  round-001/decision.json\n"
            "  round-002/decision.json\n  verdict.txt\n"
        )
    else:
        text += (
            "Launch record (discovery excluded from scoring):\n"
            "  round-002/baseline: success (exit 0)\n"
        )
    (tmp_path / "verdict.txt").write_text(text)
    with pytest.raises(ValueError, match="round"):
        dc.read_check_change(tmp_path)


@pytest.mark.parametrize(
    "evidence",
    [
        "campaign/plan.json",
        "campaign/round-001/decision.json",
        "command.json",
        "receipts/receipt.json",
        "environment.json",
        "wrapper.stdout",
    ],
)
def test_unstarted_with_evidence(tmp_path: Path, evidence: str) -> None:
    dump(tmp_path / "run" / evidence, {})
    roster = [dict(label="run", format="check-change", path="run/campaign")]
    with pytest.raises(ValueError, match="unstarted"):
        dc.count(roster, [dict(label="run", disposition="unstarted")], tmp_path)


def test_count_preplan_label_from_command(tmp_path: Path) -> None:
    label = "Q4-NULL-01"
    path = "run/campaign"
    root = tmp_path / path
    change(root, [(1, -1)])
    label_change(root, label)
    shutil.rmtree(root / "round-001")
    (root / "plan.json").unlink()
    (root / "verdict.txt").write_text("VERDICT: ERROR (exit 3)\n")
    roster = [dict(label=label, format="check-change", path=path)]
    report = dc.count(roster, [dict(label=label, disposition="error-prefix")], tmp_path)
    assert report["campaigns"][0]["pairs"] == []
    wrong = "Q4-NULL-02"
    roster[0]["label"] = wrong
    with pytest.raises(ValueError, match="label"):
        dc.count(roster, [dict(label=wrong, disposition="error-prefix")], tmp_path)


def test_size_zero_unstarted_with_execution(tmp_path: Path) -> None:
    dump(tmp_path / "claim/execution.json", dict(exit_code=3))
    roster = [dict(label="run", format="size-0", path="claim/store/run")]
    with pytest.raises(ValueError, match="unstarted"):
        dc.count(roster, [dict(label="run", disposition="unstarted")], tmp_path)


def test_unindexed_tail_with_launch_output(tmp_path: Path) -> None:
    change(tmp_path, [(1, -1)])
    (tmp_path / "verdict.txt").write_text(
        "ERROR: the campaign was cancelled, so there is no verdict.\n"
        "Files in /stage/campaign:\n  round-001/decision.json\n  verdict.txt\n"
    )
    tail = tmp_path / "round-002"
    tail.mkdir()
    assert list(dc.read_check_change(tmp_path, "interrupted-prefix").rounds) == [1]
    (tail / "baseline.exit").write_text("-2\n")
    with pytest.raises(ValueError, match="indexed round"):
        dc.read_check_change(tmp_path, "interrupted-prefix")
