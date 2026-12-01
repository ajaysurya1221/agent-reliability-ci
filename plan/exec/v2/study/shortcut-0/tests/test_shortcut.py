"""Temporary synthetic records only. The sole copied input is the roster of paths."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "shortcut.py"
SPEC = importlib.util.spec_from_file_location("shortcut", SCRIPT)
assert SPEC and SPEC.loader
sc = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sc)
Row = dict[str, Any]
Outcomes = list[tuple[str, str]]


@pytest.fixture
def reader() -> ModuleType:
    return sc.load_reader()


def dump(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def change(root: Path, label: str, rounds: list[Outcomes], verdict: str) -> None:
    tasks = [f"t{i}" for i in range(len(rounds[0]))]
    template = f"agent --campaign={label}"
    dump(
        root / "plan.json",
        dict(
            tasks=tasks,
            baseline=template,
            candidate=template,
            format="claude-plugin-eval" if label == "Claude" else "jsonl",
        ),
    )
    # Poison discovery so scoring it fails; shuffle candidate snapshots independently.
    dump(root / "discovery/candidate.snapshot.jsonl", {"task_id": "discovery-only"})
    history: list[Row] = []
    for n, pairs in enumerate(rounds, 1):
        directory = root / f"round-{n:03d}"
        last = verdict if n == len(rounds) else "INCONCLUSIVE"
        history.append(
            dict(round=n, pass_crossed=last == "PASS", block_crossed=last == "BLOCK", verdict=last)
        )
        dump(
            directory / "decision.json",
            dict(
                schema_version="arci-outcomes/1",
                last_round_evaluated=n,
                history=history,
                verdict=last,
            ),
        )
        for i, arm in enumerate(("baseline", "candidate")):
            lines = [
                json.dumps(dict(task_id=t, outcome=p[i])) for t, p in zip(tasks, pairs, strict=True)
            ]
            if i:
                lines.reverse()
            (directory / f"{arm}.snapshot.jsonl").write_text("\n".join(lines), encoding="utf-8")
    (root / "verdict.txt").write_text(f"VERDICT: {verdict} (exit {sc.CODES[verdict]})\n")


def disposition(label: str, status: str = "counted") -> Row:
    return dict(label=label, disposition=status)


def test_exact_boundaries_errors_and_windows(reader: ModuleType) -> None:
    down, up, tie = reader.Pair(1, 0), reader.Pair(0, 1), reader.Pair(1, 1)
    errors = [reader.Pair(None, 1), reader.Pair(1, None), reader.Pair(None, None)] * 6
    tasks = tuple(f"t{i}" for i in reversed(range(18)))
    retained = [
        [down] + [tie] * 9,
        [up] + [tie] * 9,
        [down] + [tie] * 15,
        [],
        [up],
        [down, down] + [tie] * 10,
        [tie],
    ]
    rounds = {
        n: dict(zip(tasks, pairs + errors[: len(tasks) - len(pairs)], strict=True))
        for n, pairs in enumerate(retained, 1)
    }
    campaign = reader.Campaign(tasks, rounds)
    summary = sc.summarize(campaign, None)
    assert summary["task_set"] == dict(
        tasks=18, id=hashlib.sha256("\n".join(sorted(tasks)).encode()).hexdigest()[:12]
    )
    narrow = summary["windows"]["1"]
    assert [
        (
            v["start"],
            v["end"],
            v["retained"],
            v["excluded"],
            v["gap"],
            v["ten_point"],
            v["any_drop"],
        )
        for v in narrow["windows"]
    ] == [
        (1, 1, 10, 8, "-1/10", "drop", "observed drop"),
        (2, 2, 10, 8, "1/10", "rise", "no observed drop"),
        (3, 3, 16, 2, "-1/16", "within ten points", "observed drop"),
        (4, 4, 0, 18, None, None, None),
        (5, 5, 1, 17, "1/1", "rise", "no observed drop"),
        (6, 6, 12, 6, "-1/6", "drop", "observed drop"),
        (7, 7, 1, 17, "0/1", "within ten points", "no observed drop"),
    ]
    assert narrow["counts"] == dict(drop=2, rise=2, within=2, observed_drop=3, empty=1, eligible=6)
    assert narrow["trailing_rounds_dropped"] == 0
    assert summary["windows"]["3"] == dict(
        windows=[
            dict(
                start=1,
                end=3,
                retained=36,
                excluded=18,
                gap="-1/36",
                ten_point="within ten points",
                any_drop="observed drop",
            ),
            dict(
                start=4,
                end=6,
                retained=13,
                excluded=41,
                gap="-1/13",
                ten_point="within ten points",
                any_drop="observed drop",
            ),
        ],
        trailing_rounds_dropped=1,
        counts=dict(drop=0, rise=0, within=2, observed_drop=2, empty=0, eligible=2),
    )


def test_entire_empty_window_excluded_from_share(tmp_path: Path, reader: ModuleType) -> None:
    label = "G-PLANTED"
    change(tmp_path, label, [[("error", "error")]] * 3, "BLOCK")
    rows = [dict(label=label, path=".", format="check-change")]
    report = sc.count(reader, rows, [disposition(label)], tmp_path)
    wide = report["campaigns"][0]["windows"]["3"]
    assert wide["windows"] == [
        dict(start=1, end=3, retained=0, excluded=3, gap=None, ten_point=None, any_drop=None)
    ]
    assert wide["counts"] == dict(drop=0, rise=0, within=0, observed_drop=0, empty=1, eligible=0)
    for w in ("1", "3"):
        assert report["report_1_first_window"][w] == dict(windows=[], never_reached=[label])
        assert report["expectations"]["g_planted"][w] == []
        assert report["report_2_all_windows"][w]["by_campaign"][label] == dict(
            campaigns=1, eligible=0, drop=0, rise=0, within=0, observed_drop=0
        )


def test_registered_metadata() -> None:
    roster = json.loads((sc.ANALYSIS / "roster.json").read_bytes())
    assert set(sc.METADATA) == {r["label"] for r in roster}
    for row in roster:
        label = row["label"]
        if label == "G-PLANTED":
            expected = "built-in change"
        elif label in {"G-SUBTLE", "G-MIXED", "Claude", "G-MIXED-CRIT"}:
            expected = "other changes"
        else:
            expected = "identical configuration"
        study = (
            "Size-0"
            if label.startswith("size0-")
            else "Live-1"
            if label in {"G-CONTROL", "G-SUBTLE", "G-MIXED", "Claude"}
            else "Live-2"
        )
        assert sc.METADATA[label][:2] == (study, expected)
    for size_label, live_label in [
        ("size0-d1-g12-null", "G-CONTROL"),
        ("size0-d2-q4-clean", "Q4-NULL-01"),
        ("size0-d1-q9-null", "Q9-FLOOR"),
    ]:
        assert sc.METADATA[size_label][2] == sc.METADATA[live_label][2]
    assert len({model for _, _, model in sc.METADATA.values()}) == 5


def test_reader_hash_checked_before_execution(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "depcount.py").write_text("raise AssertionError('unexpected reader execution')")
    monkeypatch.setattr(sc, "ANALYSIS", tmp_path)
    with pytest.raises(ValueError, match=r"depcount\.py differs from the registered SHA-256"):
        sc.load_reader()


def run_cli(
    roster: Path, dispositions: Path, out: Path, *extra: str
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            "-B",
            str(SCRIPT),
            "--roster",
            str(roster),
            "--dispositions",
            str(dispositions),
            "--out",
            str(out),
            *extra,
        ],
        cwd=out.parent,
        capture_output=True,
        text=True,
        check=False,
    )


def test_only_cli_pooling_and_determinism(tmp_path: Path) -> None:
    roster = tmp_path / sc.ROSTER_PATH
    roster.parent.mkdir(parents=True)
    roster.write_bytes((sc.ANALYSIS / "roster.json").read_bytes())
    rows = json.loads(roster.read_bytes())
    locations = {r["label"]: tmp_path / r["path"] for r in rows}
    assert all(path.resolve().is_relative_to(tmp_path.resolve()) for path in locations.values())
    worse, better, same = [("pass", "fail")], [("fail", "pass")], [("pass", "pass")]
    configs = {
        "G-CONTROL": ([worse, same, better], "BLOCK"),
        "G-SUBTLE": ([worse * 2, same * 2], "PASS"),
        "G-MIXED": ([better, same, worse], "BLOCK"),
        "G-MIXED-CRIT": ([worse] * 3, "INCONCLUSIVE"),
        "Claude": ([same] * 3, "INCONCLUSIVE"),
        "G-PLANTED": ([worse, worse, same], "BLOCK"),
        "Q4-NULL-01": ([same], "PASS"),
    }
    for label, (rounds, verdict) in configs.items():
        change(locations[label], label, rounds, verdict)
    # Published formats can supply the final decision without a verdict transcript.
    (locations["G-MIXED"] / "verdict.txt").unlink()
    skipped = {"Q9-FLOOR": "void", "Q4-NULL-02": "unstarted"}
    selected = [r["label"] for r in rows if r["label"] in configs or r["label"] in skipped]
    dispositions, out = tmp_path / "statuses.json", tmp_path / "results.json"
    full = [disposition(r["label"], skipped.get(r["label"], "counted")) for r in rows]
    dump(dispositions, full)
    run = run_cli(roster, dispositions, out, "--only", *reversed(selected))
    assert run.returncode == 0, run.stderr
    original = out.read_bytes()
    report = json.loads(original)
    assert list(report) == [
        "campaigns",
        "report_1_first_window",
        "report_2_all_windows",
        "report_3_next_to_arci",
        "expectations",
        "excluded",
    ]
    assert [c["label"] for c in report["campaigns"]] == list(locations)
    for c in report["campaigns"]:
        assert list(c) == [
            "label",
            "study",
            "condition",
            "model",
            "task_set",
            "status",
            "disposition",
            "windows",
        ]
        if c["label"] not in configs:
            assert c["status"] == skipped.get(c["label"], "not in this run")
            assert c["task_set"] is None and c["disposition"] is None
            assert all(not width["windows"] for width in c["windows"].values())
    assert report["excluded"] == [
        dict(label=k, status=skipped[k]) for k in locations if k in skipped
    ]
    first = report["report_1_first_window"]
    assert first["1"]["never_reached"] == []
    assert first["3"]["never_reached"] == [k for k in locations if k in ("G-SUBTLE", "Q4-NULL-01")]
    assert next(r for r in first["3"]["windows"] if r["label"] == "G-CONTROL") == dict(
        label="G-CONTROL",
        condition="identical configuration",
        start=1,
        gap="0/1",
        ten_point="within ten points",
        any_drop="no observed drop",
    )
    narrow = report["report_2_all_windows"]["1"]
    assert set(narrow["by_campaign"]) == configs.keys()
    assert narrow["by_campaign"]["G-CONTROL"] == dict(
        campaigns=1, eligible=3, drop=1, rise=1, within=1, observed_drop=1
    )
    assert narrow["by_study"] == {
        "Live-1": dict(campaigns=4, eligible=11, drop=3, rise=2, within=6, observed_drop=3),
        "Live-2": dict(campaigns=3, eligible=7, drop=5, rise=0, within=2, observed_drop=5),
    }
    assert narrow["by_task_set"] == {
        hashlib.sha256(b"t0").hexdigest()[:12]: dict(
            campaigns=6, eligible=16, drop=7, rise=2, within=7, observed_drop=7
        ),
        hashlib.sha256(b"t0\nt1").hexdigest()[:12]: narrow["by_campaign"]["G-SUBTLE"],
    }
    assert narrow["by_condition"] == {
        "identical configuration": dict(
            campaigns=2, eligible=4, drop=1, rise=1, within=2, observed_drop=1
        ),
        "other changes": dict(campaigns=4, eligible=11, drop=5, rise=1, within=5, observed_drop=5),
        "built-in change": narrow["by_campaign"]["G-PLANTED"],
    }
    assert report["report_2_all_windows"]["3"]["by_condition"]["identical configuration"] == dict(
        campaigns=2, eligible=1, drop=0, rise=0, within=1, observed_drop=0
    )
    assert report["expectations"]["g_planted"] == {
        "1": [dict(start=3, gap="0/1", ten_point="within ten points")],
        "3": [],
    }
    assert run.stdout.count("### ") == 4
    assert sum(line.startswith("| ---") for line in run.stdout.splitlines()) == 4
    assert sc.POOL_NOTE in run.stdout
    assert "INCONCLUSIVE" in run.stdout
    for text in ("drop", "rise", "within ten points", "observed drop", "no observed drop"):
        assert text in run.stdout
    for banned in ("false call", "worse", "better", "same", "truth class"):
        assert banned not in run.stdout.lower()
    dump(dispositions, [d for d in full if d["label"] in selected])
    rerun = run_cli(roster, dispositions, out, "--only", *selected)
    assert (rerun.returncode, rerun.stdout, out.read_bytes()) == (0, run.stdout, original)
    bad = run_cli(roster, dispositions, out, "--only", "size0-d2-g12-null")
    assert bad.returncode == 2 and "unknown --only" in bad.stderr
    dump(dispositions, list(reversed(json.loads(dispositions.read_bytes()))))
    bad = run_cli(roster, dispositions, out, "--only", *selected)
    assert bad.returncode == 2 and "ordered roster" in bad.stderr
    dispositions.write_text('[{"label":"G-CONTROL","label":"G-CONTROL","disposition":"counted"}]')
    assert "duplicate field" in run_cli(roster, dispositions, out, "--only", "G-CONTROL").stderr
    roster.write_bytes(roster.read_bytes() + b" ")
    assert "registered SHA-256" in run_cli(roster, dispositions, out).stderr
    assert out.read_bytes() == original


def test_full_roster_cli_and_transcript_verdict(tmp_path: Path) -> None:
    roster = tmp_path / sc.ROSTER_PATH
    roster.parent.mkdir(parents=True)
    roster.write_bytes((sc.ANALYSIS / "roster.json").read_bytes())
    rows = json.loads(roster.read_bytes())
    label = "G-SUBTLE"
    root = tmp_path / next(r["path"] for r in rows if r["label"] == label)
    assert root.resolve().is_relative_to(tmp_path.resolve())
    change(root, label, [[("pass", "fail")]], "PASS")
    dump(root / "round-001/decision.json", dict(last_round_evaluated=1))
    statuses, out = tmp_path / "statuses.json", tmp_path / "results.json"
    dump(
        statuses,
        [disposition(r["label"], "counted" if r["label"] == label else "unstarted") for r in rows],
    )
    run = run_cli(roster, statuses, out)
    assert run.returncode == 0, run.stderr
    report = json.loads(out.read_bytes())
    assert [c["label"] for c in report["campaigns"]] == [r["label"] for r in rows]
    (counted,) = [c for c in report["campaigns"] if c["status"] != "unstarted"]
    assert counted["label"] == label
    assert counted["disposition"] == dict(verdict="PASS", rounds_used=1, deciding=["main"])
    assert report["expectations"]["g_planted"] == "not in this run"


@pytest.mark.parametrize(
    ("status", "line", "verdict"),
    [
        ("error-prefix", "VERDICT: ERROR (exit 3)", "ERROR"),
        ("interrupted-prefix", "ERROR: the campaign was cancelled, so there is no verdict.", None),
    ],
)
def test_prefix_conclusions(
    tmp_path: Path, reader: ModuleType, status: str, line: str, verdict: str | None
) -> None:
    label = "G-MIXED"
    change(tmp_path, label, [[("pass", "fail")]], "INCONCLUSIVE")
    dump(tmp_path / "round-002/candidate.snapshot.jsonl", {"unfinished": True})
    (tmp_path / "verdict.txt").write_text(line + "\n")
    rows = [dict(label=label, path=".", format="check-change")]
    report = sc.count(reader, rows, [disposition(label, status)], tmp_path)
    campaign = report["campaigns"][0]
    assert campaign["disposition"] == dict(verdict=verdict, rounds_used=1, deciding=[])
    assert campaign["status"] == status
    assert report["report_3_next_to_arci"]["1"] == [
        dict(
            condition="other changes",
            verdict=verdict or "none",
            deciding="none",
            campaigns=1,
            eligible=1,
            drop=1,
            rise=0,
            within=0,
            observed_drop=1,
        )
    ]


def test_refuses_mislabeled_store_and_conflicting_decision(
    tmp_path: Path, reader: ModuleType
) -> None:
    change(tmp_path, "G-CONTROL", [[("fail", "pass")]], "BLOCK")

    def read(label: str, status: str = "counted") -> None:
        sc.count(
            reader,
            [dict(label=label, path=".", format="check-change")],
            [disposition(label, status)],
            tmp_path,
        )

    with pytest.raises(ValueError, match="unknown campaign"):
        read("Q4-NULL-13", "void")
    with pytest.raises(ValueError, match="roster label"):
        read("G-MIXED")
    with pytest.raises(ValueError, match="contradicts unstarted"):
        read("G-CONTROL", "unstarted")
    (tmp_path / "verdict.txt").write_text("VERDICT: PASS (exit 0)\n")
    with pytest.raises(ValueError, match="last decision disagree"):
        read("G-CONTROL")


def test_size_zero_store_uses_final_state_and_recorded_verdict(
    tmp_path: Path, reader: ModuleType
) -> None:
    label = "size0-d1-g12-clean"
    experiment = f"{label}@{'a' * 64}"
    store = tmp_path / "store" / experiment
    dump(
        store / "manifest.json",
        dict(
            suite_id=label,
            experiment_id=experiment,
            max_rounds=1,
            tasks=[dict(task_id="t", task=dict(order_id="O"))],
            conditions=[dict(condition_id="clean")],
        ),
    )
    assignments, trials = [], []
    pair_id = "r000001:t:clean"
    for arm in ("candidate", "baseline"):
        identity = dict(trial_id=f"{pair_id}:{arm}", task_id="t", seed=7, arm=arm)
        assignments.append(dict(**identity, run=label, round=1, order_id="O"))
        trials.append(
            dict(
                **identity,
                condition_id="clean",
                pair_id=pair_id,
                experiment_id=experiment,
                outcome="FAIL",
                final_state={},
                contract=dict(success=arm == "baseline", grader_error=None),
            )
        )
    dump(tmp_path / "snapshot/prepared" / f"{label}.assignments.json", assignments)
    (store / "trials.jsonl").write_text("\n".join(json.dumps(t) for t in trials))
    dump(store / "decision.json", dict(history=[dict(round=1)], verdict="BLOCK"))
    rows = [dict(label=label, path=str(store.relative_to(tmp_path)), format="size-0")]
    report = sc.count(reader, rows, [disposition(label)], tmp_path)
    assert report["campaigns"][0]["disposition"] == dict(
        verdict="BLOCK", rounds_used=1, deciding=["main"]
    )
    assert report["report_2_all_windows"]["1"]["by_study"] == {
        "Size-0": dict(campaigns=1, eligible=1, drop=1, rise=0, within=0, observed_drop=1)
    }
    assert report["report_3_next_to_arci"]["false_regression_alarms"] == [label]


DOWN = [("pass", "fail")]
UP = [("fail", "pass")]
TIE = [("pass", "pass")]
EMPTY = [("error", "error")]


def rc_look(
    main: bool = False, floor: bool | None = None, critical: tuple[tuple[str, bool], ...] = ()
) -> Row:
    return dict(
        main_block=dict(crossed=main),
        floor_block=None if floor is None else dict(crossed=floor),
        floor_pass=None if floor is None else dict(crossed=not floor),
        critical_block=[dict(task_id=task, crossed=flag) for task, flag in critical],
    )


def test_component_attribution_and_identical_blocks(tmp_path: Path, reader: ModuleType) -> None:
    cases = [
        ("G-CONTROL", "BLOCK", rc_look(main=True), ["main"]),
        ("Q4-NULL-01", "BLOCK", rc_look(main=True, floor=False), ["main"]),
        ("Q9-FLOOR", "BLOCK", rc_look(floor=True), ["floor"]),
        ("G-MIXED-CRIT", "BLOCK", rc_look(critical=(("t0", True), ("t1", False))), ["critical:t0"]),
        (
            "G-MIXED",
            "BLOCK",
            rc_look(True, True, (("t2", True), ("t1", True))),
            ["main", "floor", "critical:t2", "critical:t1"],
        ),
        ("Q4-NULL-02", "PASS", rc_look(floor=False), ["main", "floor"]),
        ("G-SUBTLE", "PASS", rc_look(), ["main"]),
        ("Claude", "INCONCLUSIVE", rc_look(), []),
    ]
    roster: list[Row] = []
    for label, verdict, look, _ in cases:
        root = tmp_path / label
        change(root, label, [UP * 3, DOWN * 3, TIE * 3], verdict)
        dump(
            root / "round-003/decision.json",
            dict(
                schema_version="arci-change-decision/2",
                last_round_evaluated=3,
                verdict=verdict,
                history=[rc_look(), rc_look(), look],
            ),
        )
        roster.append(dict(label=label, path=label, format="check-change"))
    report = sc.count(reader, roster, [disposition(r["label"]) for r in roster], tmp_path)
    for campaign, (label, verdict, _, deciding) in zip(report["campaigns"], cases, strict=True):
        assert campaign["label"] == label
        assert campaign["disposition"] == dict(verdict=verdict, rounds_used=3, deciding=deciding)
    cross = report["report_3_next_to_arci"]
    assert cross["false_regression_alarms"] == ["G-CONTROL", "Q4-NULL-01"]
    assert cross["other_identical_blocks"] == ["Q9-FLOOR"]
    assert report["expectations"]["arci_q4_main_blocks"] == ["Q4-NULL-01"]
    assert cross["1"][0] == dict(
        condition="identical configuration",
        verdict="BLOCK",
        deciding="main",
        campaigns=2,
        eligible=6,
        drop=2,
        rise=2,
        within=2,
        observed_drop=2,
    )
    assert cross["3"][0] == dict(
        condition="identical configuration",
        verdict="BLOCK",
        deciding="main",
        campaigns=2,
        eligible=2,
        drop=0,
        rise=0,
        within=2,
        observed_drop=0,
    )
    assert len(cross["1"]) == len(cases) - 1
    assert {r["deciding"] for r in cross["1"]} == {
        "main",
        "floor",
        "critical:t0",
        "main+floor+critical:t2+critical:t1",
        "main+floor",
        "none",
    }


@pytest.mark.parametrize("key", ["main_block", "floor_block", "floor_pass", "critical_block"])
def test_rejects_incomplete_rc_decision(tmp_path: Path, reader: ModuleType, key: str) -> None:
    label = "G-CONTROL"
    change(tmp_path, label, [DOWN], "BLOCK")
    last = rc_look(main=True)
    del last[key]
    dump(
        tmp_path / "round-001/decision.json",
        dict(
            schema_version="arci-change-decision/2",
            last_round_evaluated=1,
            verdict="BLOCK",
            history=[last],
        ),
    )
    roster = [dict(label=label, format="check-change", path=".")]
    with pytest.raises(ValueError, match="component fields"):
        sc.count(reader, roster, [disposition(label)], tmp_path)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("main_block", {}),
        ("floor_block", dict(crossed="false")),
        ("critical_block", None),
        ("critical_block", [dict(task_id="t")]),
        ("critical_block", [dict(crossed=True)]),
    ],
)
def test_rc_component_fields_must_be_present_and_typed(field: str, value: object) -> None:
    look = rc_look()
    look[field] = value
    with pytest.raises(ValueError):
        sc.deciding_components(dict(history=[look]), "BLOCK")


def test_first_retained_window_and_planted_exceptions(tmp_path: Path, reader: ModuleType) -> None:
    label = "G-PLANTED"
    change(tmp_path, label, [EMPTY, EMPTY, EMPTY, UP, UP, DOWN, TIE], "BLOCK")
    report = sc.count(
        reader, [dict(label=label, format="check-change", path=".")], [disposition(label)], tmp_path
    )
    first = report["report_1_first_window"]
    for width, gap in (("1", "1/1"), ("3", "1/3")):
        assert first[width] == dict(
            windows=[
                dict(
                    label=label,
                    condition="built-in change",
                    start=4,
                    gap=gap,
                    ten_point="rise",
                    any_drop="no observed drop",
                )
            ],
            never_reached=[],
        )
    assert report["expectations"]["g_planted"] == {
        "1": [
            dict(start=4, gap="1/1", ten_point="rise"),
            dict(start=5, gap="1/1", ten_point="rise"),
            dict(start=7, gap="0/1", ten_point="within ten points"),
        ],
        "3": [dict(start=4, gap="1/3", ten_point="rise")],
    }


@pytest.mark.parametrize("verdict", ["INCONCLUSIVE", "ERROR", None])
def test_no_deciding_component_without_a_final_look(verdict: str | None) -> None:
    assert (
        sc.deciding_components(dict(schema_version="arci-change-decision/2", history=[]), verdict)
        == []
    )


def test_e4_assessability_and_window_availability_are_separate(
    tmp_path: Path, reader: ModuleType
) -> None:
    roster: list[Row] = []
    for n in range(1, 9):
        label = f"Q4-NULL-{n:02}"
        change(tmp_path / label, label, [TIE], "PASS")
        roster.append(dict(label=label, path=label, format="check-change"))
    report = sc.count(reader, roster, [disposition(r["label"]) for r in roster], tmp_path)
    q4 = report["expectations"]["q4_null"]
    assert q4["assessable"] and q4["eligible_campaigns"] == 8
    assert q4["3"] == dict(
        range=["15/100", "40/100"],
        drop_or_rise=0,
        eligible=0,
        share=None,
        percent=None,
        result="miss",
    )
    assert "undefined (no eligible windows)" in sc.markdown(report)


@pytest.mark.parametrize(
    ("finals", "all_tied", "one", "three", "result"),
    [
        (8, False, ("5/9", "55.56%", 15, 27), ("1/3", "33.33%", 3, 9), "inside range"),
        (8, True, ("0/1", "0.00%", 0, 27), ("0/1", "0.00%", 0, 9), "miss"),
        (
            7,
            False,
            ("5/8", "62.50%", 15, 24),
            ("3/8", "37.50%", 3, 8),
            "not scored (E4 not assessable)",
        ),
    ],
)
def test_q4_expectations_on_included_windows(
    tmp_path: Path,
    reader: ModuleType,
    finals: int,
    all_tied: bool,
    one: tuple[str, str, int, int],
    three: tuple[str, str, int, int],
    result: str,
) -> None:
    roster: list[Row] = []
    dispositions: list[Row] = []
    selected: list[str] = []
    for n in range(1, 13):
        label = f"Q4-NULL-{n:02}"
        roster.append(dict(label=label, format="check-change", path=label))
        if n < 12:
            selected.append(label)
        status = "unstarted"
        if n <= finals or n == 9:
            status = "counted"
            rounds = [TIE] * 3
            if not all_tied:
                if n in (1, 9):
                    rounds = [UP] * 3
                elif n == 2:
                    rounds = [DOWN] * 3
                elif 3 <= n <= 5:
                    rounds = [DOWN, UP, TIE]
            root = tmp_path / label
            change(root, label, rounds, "INCONCLUSIVE")
            if n == 6:
                status = "error-prefix"
                (root / "verdict.txt").write_text("VERDICT: ERROR (exit 3)\n")
            if n == 9:
                status = "interrupted-prefix"
                (root / "verdict.txt").write_text(
                    "ERROR: the campaign was cancelled, so there is no verdict.\n"
                )
        elif n == 10:
            status = "void"
        dispositions.append(disposition(label, status))
    report = sc.count(reader, roster, dispositions, tmp_path, selected)
    q4 = report["expectations"]["q4_null"]
    assert q4["eligible_campaigns"] == finals
    assert q4["assessable"] is (finals >= 8)
    for width, limits, values in (
        ("1", ["35/100", "65/100"], one),
        ("3", ["15/100", "40/100"], three),
    ):
        share, percent, directional, eligible = values
        assert q4[width] == dict(
            range=limits,
            drop_or_rise=directional,
            eligible=eligible,
            share=share,
            percent=percent,
            result=result,
        )


@pytest.mark.parametrize(
    ("upper", "narrow", "wide"),
    [
        (False, ("7/20", "35.00%"), ("3/20", "15.00%")),
        (True, ("13/20", "65.00%"), ("2/5", "40.00%")),
    ],
)
def test_q4_pooled_ranges_include_endpoints(
    tmp_path: Path,
    reader: ModuleType,
    upper: bool,
    narrow: tuple[str, str],
    wide: tuple[str, str],
) -> None:
    # Twenty three-round windows, split across campaigns of unequal lengths.
    if upper:
        blocks = [[UP, UP, TIE]] * 7 + [[UP, UP, UP]] + [[UP, DOWN, TIE]] * 11 + [[TIE] * 3]
    else:
        blocks = [[UP, TIE, TIE]] * 3 + [[UP, DOWN, TIE]] * 9 + [[TIE] * 3] * 8
    roster: list[Row] = []
    for i in range(8):
        label = f"Q4-NULL-{i + 1:02}"
        rounds = [r for block in blocks[i::8] for r in block]
        change(tmp_path / label, label, rounds, "PASS")
        roster.append(dict(label=label, format="check-change", path=label))
    report = sc.count(reader, roster, [disposition(r["label"]) for r in roster], tmp_path)
    q4 = report["expectations"]["q4_null"]
    for width, (share, percent) in (("1", narrow), ("3", wide)):
        assert (q4[width]["share"], q4[width]["percent"], q4[width]["result"]) == (
            share,
            percent,
            "inside range",
        )
