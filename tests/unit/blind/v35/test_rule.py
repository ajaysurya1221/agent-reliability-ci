import json
import re
from fractions import Fraction as F
from pathlib import Path

import pytest
import yaml
from cli_support import Campaign, invoke, status
from oracle import ALPHA, Look, displayed_wealth, factor, looks

CODES = {"PASS": 0, "BLOCK": 1, "INCONCLUSIVE": 2, "ERROR": 3}


def compare_history(c: Campaign, expected: list[Look]) -> None:
    decision = json.loads((c.path / f"round-{len(expected):03}/decision.json").read_text())
    assert decision["schema_version"] == "arci-change-decision/2"
    assert decision["last_round_evaluated"] == len(expected)
    for row, look in zip(decision["history"], expected, strict=True):
        assert row["verdict"] == look.verdict
        components = {
            k: row[k] for k in ("main_pass", "main_block", "floor_pass", "floor_block") if row[k]
        }
        components.update({item["task_id"]: item for item in row["critical_block"]})
        assert components.keys() == look.wealth.keys()
        for key, item in components.items():
            exact = look.wealth[key]
            # History truncates to six significant digits (STATISTICS_CHANGE).
            shown = F(item["wealth"])
            assert shown == displayed_wealth(exact), (row["round"], key, shown, exact)
            assert item["crossed"] == (key in look.crossed)


@pytest.mark.parametrize(
    ("component", "low", "high"),
    [
        ("main_pass", -1, 1),
        ("main_block", -1, 1),
        ("critical", -1, 1),
        ("floor_pass", 0, 1),
        ("floor_block", 0, 1),
    ],
)
def test_exact_nonnegative_factors(component: str, low: int, high: int) -> None:
    # Affine in the observation: the endpoints bound the entire round-mean grid.
    for margin in (F(1, 999), F(1, 10), F(998, 999)):
        for q in (F(1, 4), F(1, 2)):
            assert min(factor(component, F(v), q, margin) for v in range(low, high + 1)) == 1 - q


@pytest.mark.parametrize(("cluster", "first_round"), [("none", 4), ("round", 79)])
def test_all_ties(tmp_path: Path, cluster: str, first_round: int) -> None:
    def mixture(units: int) -> F:
        return (F(37, 36) ** units + F(19, 18) ** units) / 2

    assert mixture(78) < 2 / ALPHA <= mixture(79)
    cap = 20 if cluster == "none" else 79
    rows = ["T" * 20]
    history = list(looks(rows, cap, cluster=cluster))
    assert len(history) == first_round and history[-1].verdict == "PASS"
    c = Campaign(tmp_path, rows)
    output = status(c.run("--cluster", cluster), 0)
    for cell, verdict in (("W", "PASS"), ("L", "BLOCK")):
        extreme = list(looks([cell * 20], cap, cluster=cluster))
        assert extreme[-1].verdict == verdict
        assert re.search(rf"earliest {verdict}[^\n]*round {len(extreme)}\b", output, re.I)
    assert re.search(rf"all ties[^\n]*round {first_round}\b", output, re.I)
    assert yaml.safe_load((c.path / "rule.yaml").read_text())["max_rounds"] == cap
    c.completed(first_round)
    compare_history(c, history)
    status(c.replay(first_round - 1), 2)
    assert f"round {first_round}" in status(c.replay(first_round), 0)


@pytest.mark.parametrize(
    ("scenario", "rows", "cap", "cluster", "floor", "critical", "cm", "last", "verdict"),
    [
        ("critical", ["LTTTT"], 80, "none", None, (0,), "0", 13, "BLOCK"),
        ("cap-before-veto", ["L" + "T" * 9], 12, "none", None, (0,), "0", 12, "INCONCLUSIVE"),
        ("main-only", ["T" + "L" * 13, "T" + "W" * 13], 6, "none", None, (), "0", 1, "BLOCK"),
        ("larger-family", ["T" + "L" * 13, "T" + "W" * 13], 6, "none", None, (0,), "0", 4, "PASS"),
        ("tie-no-veto", ["T" + "W" * 19], 20, "none", None, (0,), "0", 1, "PASS"),
        ("floor-only", ["F" * 20], 20, "none", "4/5", (), "0", 1, "BLOCK"),
        ("floor-and-main-block", ["L" * 20], 20, "none", "4/5", (), "0", 1, "BLOCK"),
        (
            "remember-floor-crossing",
            ["T" * 20, "W" * 5 + "F" * 15],
            20,
            "none",
            "1/2",
            (),
            "0",
            2,
            "PASS",
        ),
        (
            "different-round-means",
            ["ETMLWW", "LTTWWF", "W" * 6],
            79,
            "round",
            "1/3",
            (0, 2),
            "1/4",
            None,
            "PASS",
        ),
        ("pair-error-scores", ["ETMLWW", "W" * 6], 60, "none", "1/3", (0, 2), "1/4", None, "PASS"),
        (
            "block-before-pass",
            ["L" + "T" * 19] * 12 + ["L" + "W" * 7 + "T" * 12],
            13,
            "none",
            None,
            (0,),
            "0",
            13,
            "BLOCK",
        ),
        (
            "error-before-both",
            ["L" + "T" * 19] * 12 + ["L" + "W" * 7 + "E" * 4 + "T" * 8],
            13,
            "none",
            None,
            (0,),
            "0",
            13,
            "ERROR",
        ),
    ],
)
def test_components(
    tmp_path: Path,
    scenario: str,
    rows: list[str],
    cap: int,
    cluster: str,
    floor: str | None,
    critical: tuple[int, ...],
    cm: str,
    last: int | None,
    verdict: str,
) -> None:
    history = list(
        looks(
            rows,
            cap,
            cluster=cluster,
            floor=F(floor) if floor else None,
            critical=critical,
            critical_margin=F(cm),
        )
    )
    if last is not None:
        assert len(history) == last
    assert history[-1].verdict == verdict
    c = Campaign(tmp_path, rows)
    flags = ["--cluster", cluster, "--max-rounds", str(cap)]
    if floor:
        flags.extend(["--floor", floor])
    for i in reversed(critical):
        flags.extend(["--critical", c.ids[i]])
    if critical:
        flags.extend(["--critical-margin", cm])
    result = c.run(*flags)
    output = status(result, CODES[verdict])
    c.completed(len(history))
    if scenario in {"block-before-pass", "error-before-both"}:
        assert {"main_pass", c.ids[0]} <= history[-1].crossed
    if verdict == "ERROR":
        assert "error" in (output + result.stderr).lower()
        return
    compare_history(c, history)
    rule = yaml.safe_load((c.path / "rule.yaml").read_text())
    assert rule["schema_version"] == "arci-change/2" and rule["fixed_before_runs"] is True
    assert rule["critical"] == [c.ids[i] for i in critical]
    m = 1 + bool(floor) + len(critical)
    assert re.search(rf"block threshold\s+{int(2 * m / ALPHA)}\b", output, re.I)
    replayed = status(c.replay(len(history)), CODES[verdict])
    assert f"round {len(history)} of {cap}" in replayed
    if scenario == "critical":
        assert history[-2].wealth[c.ids[0]] < 80 <= history[-1].wealth[c.ids[0]]
        assert c.ids[0] in replayed and "13 losses" in replayed
    if scenario.startswith("floor-"):
        reasons = json.loads((c.path / "round-001/decision.json").read_text())["reasons"]
        assert any("floor" in s.lower() for s in reasons)
        assert any("margin" in s.lower() for s in reasons) == (scenario == "floor-and-main-block")
    if scenario == "remember-floor-crossing":
        assert history[0].crossed == {"floor_pass"}
        assert history[1].wealth["floor_pass"] < 40


@pytest.mark.parametrize(
    "options",
    [
        ["--floor", "0"],
        ["--floor", "1"],
        ["--floor", "-1/10"],
        ["--floor", "11/10"],
        ["--critical-margin", "0"],
        ["--critical", "case-000", "--critical-margin", "1"],
        ["--critical", "case-000", "--critical-margin", "-1/10"],
        [word for i in range(33) for word in ("--critical", f"case-{i:03}")],
        ["--critical", "undiscovered"],
    ],
)
def test_refusals(tmp_path: Path, options: list[str]) -> None:
    c = Campaign(tmp_path, ["T" * 33])
    status(c.run(*options), 3)
    if options[-1] == "undiscovered":
        c.completed(0)
    elif c.config.with_suffix(".calls").exists():
        assert all(number == 0 for _, number, _ in c.calls())


@pytest.mark.parametrize(
    "options", [("--provenance",), ("--cluster", "none")], ids=["provenance", "cluster-none"]
)
def test_v1_v2_same_each_look(tmp_path: Path, options: tuple[str, ...]) -> None:
    rows = ["WLLTT" * 4, "FTWTT" * 4, "T" * 20]
    old = Campaign(tmp_path, rows, "old")
    new = Campaign(tmp_path, rows, "new")
    status(old.run(), 0)
    status(new.run(*options), 0)
    decisions = sorted(old.path.glob("round-*/decision.json"))
    new.completed(len(decisions))
    for r, path in enumerate(decisions, 1):
        a = json.loads(path.read_text())["history"][-1]
        b = json.loads((new.path / path.relative_to(old.path)).read_text())["history"][-1]
        assert a["verdict"] == b["verdict"]
        for side in ("pass", "block"):
            assert a[side + "_crossed"] == b["main_" + side]["crossed"]
            assert F(a[side + "_wealth"]) == F(b["main_" + side]["wealth"])
        assert new.replay(r).returncode == old.replay(r).returncode == CODES[a["verdict"]]


def test_no_new_option_repeats_identical_bytes_at_same_path(tmp_path: Path) -> None:
    c = Campaign(tmp_path, ["L" * 20])

    def snapshot() -> dict[Path, bytes]:
        return {p.relative_to(c.path): p.read_bytes() for p in c.path.rglob("*") if p.is_file()}

    first = status(c.run(), 1)
    files = snapshot()
    assert Path("manifest.json") not in files and Path("provenance.json") not in files
    c.path.rename(tmp_path / "first-run")
    assert status(c.run(), 1) == first
    assert snapshot() == files


def test_replay_rejects_unknown_rule_field_and_changed_predecessor(tmp_path: Path) -> None:
    c = Campaign(tmp_path, ["T" * 20])
    status(c.run("--cluster", "none"), 0)
    predecessor = c.path / "round-001/decision.json"
    status(c.replay(2, "--previous", predecessor), 2)
    doc = json.loads(predecessor.read_text())
    doc["history"][0]["main_pass"]["crossed"] = True
    predecessor.write_text(json.dumps(doc))
    status(c.replay(2, "--previous", predecessor), 3)
    rule = c.path / "rule.yaml"
    rule.write_text(rule.read_text() + "unknown_blind_field: true\n")
    status(c.replay(1), 3)


def test_plan_refuses_critical(tmp_path: Path) -> None:
    result = invoke(
        tmp_path,
        "plan",
        "change",
        "--tasks",
        "20",
        "--baseline-rate",
        ".9",
        "--candidate-rate",
        ".9",
        "--max-rounds",
        "20",
        "--critical",
        "case-000",
    )
    status(result, 3)
    assert "critical tasks are not projected" in (result.stdout + result.stderr).lower()


def test_plan_refuses_v2_pilot(tmp_path: Path) -> None:
    c = Campaign(tmp_path, ["W" * 5])
    status(c.run("--cluster", "none"), 0)
    result = invoke(tmp_path, "plan", "change", "--pilot", c.path)
    status(result, 3)
    assert (
        "pilot projection is not available for rule v2" in (result.stdout + result.stderr).lower()
    )
