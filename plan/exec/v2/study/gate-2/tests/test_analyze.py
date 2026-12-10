"""Tests of the Gate-2 count on made-up records with known answers.

Run from the repository root: .venv/bin/pytest plan/exec/v2/study/gate-2/tests -q
"""

from __future__ import annotations

import json
import random
import subprocess
import sys
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
sys.path.insert(0, str(STUDY))
sys.path.insert(0, str(HERE))

import analyze  # noqa: E402
import make_fake  # noqa: E402

from arci.change_interval import IntervalState, build_rule, crossed, stake_unit  # noqa: E402

LABELS = [f"round-{r:02d}" for r in range(1, 49)]
START = "On fresh reruns of hosted models, wrong statements about an unchanged agent "
STAYED = START + "stayed within the 2.5% bound at 96 and at 500 tasks."


def run(data: Path, out: Path) -> dict[str, Any]:
    program = str(STUDY / "analyze.py")
    subprocess.run(
        [sys.executable, program, "--data", str(data), "--out", str(out), "--test-scale"],
        check=True,
    )
    got: dict[str, Any] = {
        path.stem: [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        for path in sorted(out.glob("*.jsonl"))
    }
    got["data"] = data
    return got


def cells_of(data: Path) -> dict[str, Any]:
    done = json.loads((data / "state.json").read_text(encoding="utf-8"))["done"]
    return {name: analyze.Cell(name, data, done, LABELS) for name in analyze.CELLS}


@pytest.fixture(scope="module")
def independent(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    base = tmp_path_factory.mktemp("independent")
    make_fake.make(base / "data", seed=11)
    return run(base / "data", base / "out")


@pytest.fixture(scope="module")
def shifted(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    base = tmp_path_factory.mktemp("shifted")
    make_fake.make(base / "data", seed=12, shift=3.0)
    return run(base / "data", base / "out")


@pytest.fixture(scope="module")
def broken(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    """The two base runs differ by 8 points, `effort` loses 9 more points from round 25 on,
    and one task run in 500 is void, which leaves some rounds out."""
    base = tmp_path_factory.mktemp("broken")
    make_fake.make(
        base / "data", seed=15, void=0.002, losses={"base-2": 8.0}, late_losses={"effort": 9.0}
    )
    return run(base / "data", base / "out")


def test_the_rule_is_the_kernel_state() -> None:
    rng = random.Random(5)
    for n, k in ((96, 3), (96, 5), (96, 10), (500, 5), (500, 10)):
        for _ in range(60):
            loss, gain = rng.choice([(0.03, 0.03), (0.08, 0.02), (0.01, 0.05), (0.15, 0.0)])
            rounds = []
            allowed = (n * k + 99) // 100  # the kernel refuses a campaign with more void pairs
            for _ in range(k):
                void = rng.choice([0, 0, 1]) if allowed > 0 else 0
                allowed -= void
                minus = sum(rng.random() < loss for _ in range(n - void))
                plus = sum(rng.random() < gain for _ in range(n - void - minus))
                rounds.append((minus, n - void - minus - plus, plus, void))
            state = IntervalState(build_rule("s", [f"t{i}" for i in range(n)], k))
            look = None
            for minus, zero, plus, void in rounds:
                look = state.advance(minus, zero, plus, void)
            assert look is not None
            verdict, lo, hi, _ = analyze.rule(n, k, rounds)
            assert (verdict, lo, hi) == (look.verdict.value, look.lo, look.hi)
            assert analyze.verdict_only(n, k, rounds) == verdict


def test_small_pieces() -> None:
    assert analyze.tail_bar(36) == 4
    assert analyze.tail_bar(24) == 4 and analyze.tail_bar(41) == 4
    assert analyze.tail_bar(23) == 3 and analyze.tail_bar(42) == 5
    assert analyze.tail_bar(16) == 3
    assert analyze.root_hundredths(Fraction(9, 4)) == 150
    assert analyze.root_hundredths(Fraction(2)) == 141
    assert analyze.root_hundredths(Fraction(-1)) == 0
    assert analyze.frac(Fraction(6, 4)) == "3/2"
    assert analyze.frac(0) == "0/1"
    assert analyze.blocks(48, 5) == [list(range(b * 5, b * 5 + 5)) for b in range(9)]
    assert analyze.pair_rows([[1, 1, 0, 0, 2, 1]], [[1, 0, 1, 0, 1, 2]]) == [[0, -1, 1, 0, 2, 2]]
    assert analyze.variance([1, 2, 3, 4]) == Fraction(5, 3)
    # the sign gate: 9 minus against 1 plus is significant, 6 against 2 is not
    assert analyze.sign_rule(9, 1) and not analyze.sign_rule(6, 2)


def test_the_headline_sentence() -> None:
    blocks = " Separate blocks of rounds held more wrong statements than the bound allows."
    pair = (
        " Two identical runs differed from round to round by more than independent tasks"
        " would give."
    )
    runs = " Run totals varied more than independent tasks would give."
    late = " Forecasts of the verdict shares did not hold on the later rounds."
    assert analyze.headline([True, True], True, False, False, True) == STAYED
    assert analyze.headline([True, True], None, False, False, None) == STAYED
    assert analyze.headline([None, True], True, True, True, False) == "not judged"
    assert analyze.headline([True, None], True, False, False, True) == "not judged"
    assert (
        analyze.headline([False, True], True, False, False, True)
        == START + "exceeded the 2.5% bound at 96 tasks."
    )
    assert (
        analyze.headline([True, False], True, False, True, True)
        == START + "exceeded the 2.5% bound at 500 tasks." + runs
    )
    assert (
        analyze.headline([False, False], False, True, True, False)
        == START + "exceeded the 2.5% bound at 96 and at 500 tasks." + blocks + pair + runs + late
    )
    assert analyze.headline([True, True], True, True, False, False) == STAYED + pair + late


def test_other_gates_on_a_clear_loss_and_a_clear_tie() -> None:
    n, k = 96, 5
    same = [[1] * 80 + [0] * 16 for _ in range(k)]
    worse = [[1] * 60 + [0] * 36 for _ in range(k)]
    lost = analyze.other_gates(n, k, analyze.pair_rows(same, worse), same, worse)
    assert set(lost.values()) == {"BLOCK"}
    tied = analyze.other_gates(n, k, analyze.pair_rows(same, same), same, same)
    assert tied["drop_any"] == tied["sign"] == tied["sign_peek"] == "PASS"
    assert tied["tost"] == tied["tost_bonf"] == tied["run_t"] == "PASS"


def test_independent_records(independent: dict[str, Any]) -> None:
    rounds = independent["rounds"]
    assert [r["cell"] for r in rounds] == list(analyze.CELLS)
    assert all(r["M"] == 48 and r["evaluated"] and r["left_out"] == [] for r in rounds)
    assert all(r["first_half"] == 24 and r["second_half"] == 24 for r in rounds)
    summary = {(s["criterion"], s.get("n"), s.get("comparison")): s for s in independent["summary"]}
    for n in (96, 500):
        assert summary[("V1", n, "same")]["met"] is True
    assert summary[("V1-blocks", None, None)]["blocks"] == 36
    assert summary[("headline", None, None)]["sentence"] == STAYED
    order = [s["criterion"] for s in independent["summary"]]
    assert order == (
        ["scale", "V1", "V1", "V1-blocks"]
        + ["V3"] * 6
        + ["V2", "V2", "D1", "D2"]
        + ["V2-cell"] * 4
        + ["U1", "U1-odd-even", "headline"]
    )
    for n in (96, 500):
        line = summary[("V2", n, None)]
        assert line["p_denominator"] == 10 and line["flag"] is False
        cells = [c for c in analyze.CELLS if analyze.SIZE[c] == n]
        assert line["statistic"] == sum(
            c["t"]
            for c in independent["counts"]
            if c["cell"] in cells and (c["comparison"], c["k"], c["kind"]) == ("same", 5, "draw")
        )
    # every planted loss exists and is blocked more often the larger it is
    blocked = {
        (c["cell"], c["comparison"]): c["gates"]["arci_interval"]["BLOCK"]
        for c in independent["counts"]
        if c["k"] == 5 and c["kind"] == "draw"
    }
    for cell in analyze.CELLS:
        assert (
            blocked[(cell, "same")] <= blocked[(cell, "planted-5")] <= blocked[(cell, "planted-10")]
        )
        assert blocked[(cell, "planted-10")] >= 150
    # counts add up
    for line in independent["counts"]:
        for gate in analyze.GATES:
            assert sum(line["gates"][gate].values()) == line["campaigns"]
    assert len(independent["campaigns"]) == sum(c["campaigns"] for c in independent["counts"])
    # no shift was put in: no series says that a point is excluded wrongly large
    assert all(d["shift_hundredths"] < 100 for d in independent["drift"])


def test_a_shift_of_three_points_is_seen(shifted: dict[str, Any]) -> None:
    summary = {s["criterion"]: s for s in shifted["summary"] if s["criterion"] in ("D1", "D2")}
    # at test scale there are 9 shuffled versions, so the smallest p is 1/10 and nothing is flagged
    assert summary["D1"]["p_numerator"] == 1 and summary["D1"]["p_denominator"] == 10
    assert summary["D2"]["p_numerator"] == 1
    d1 = [d for d in shifted["drift"] if d["test"] == "D1"]
    assert len(d1) == 15
    assert all(d["one_point_not_excluded"] for d in d1)
    # The generator clips probabilities to 0..1 and most made-up tasks sit at 0 or 1, so a
    # shift drawn with a standard deviation of 3 points moves a run total by about 1.9 points.
    middle = sorted(d["shift_hundredths"] for d in d1)[7]
    assert 130 <= middle <= 250


def test_rounds_that_do_not_count(tmp_path: Path) -> None:
    data = tmp_path / "data"
    make_fake.make(data, seed=13, rounds=40)
    state = json.loads((data / "state.json").read_text())
    state["done"].remove("round-05")
    (data / "state.json").write_text(json.dumps(state))
    (data / "round-06" / "an-agent-bare.jsonl").unlink()
    meta = data / "round-07" / "oa-tool-swap.meta.json"
    meta.write_text(json.dumps({**json.loads(meta.read_text()), "returned_models": ["other"]}))
    meta = data / "round-08" / "an-tool-base-1.meta.json"
    meta.write_text(json.dumps({**json.loads(meta.read_text()), "inspect_status": "error"}))
    rows = data / "round-09" / "oa-agent-base-2.jsonl"
    lines = rows.read_text().splitlines()
    rows.write_text("\n".join(lines[2:]) + "\n")  # two tasks have no row: 2 of 96 is over 2%
    rows = data / "round-10" / "oa-agent-base-1.jsonl"
    lines = rows.read_text().splitlines()
    rows.write_text("\n".join(lines[1:]) + "\n")  # one task has no row: 1 of 96 is allowed
    rows = data / "round-11" / "an-agent-old.jsonl"
    rows.write_text(rows.read_text() + json.dumps({"task_id": "nobody", "outcome": "pass"}) + "\n")
    rows = data / "round-12" / "an-tool-effort.jsonl"
    rows.write_text(rows.read_text() + "\n   \n" + '{"task_id": "cut' + "\n")
    meta = data / "round-13" / "oa-tool-base-2.meta.json"
    meta.write_text(json.dumps({"inspect_status": "success", "seconds": 3}))
    rows = data / "round-14" / "an-tool-base-1.jsonl"
    rows.write_text(rows.read_text() + "\n\n  \n")  # empty lines are not damage
    meta = data / "round-15" / "oa-agent-swap.meta.json"
    meta.write_text("{")
    got = run(data, tmp_path / "out")
    left = {r["cell"]: {x["round"]: x["reason"] for x in r["left_out"]} for r in got["rounds"]}
    for cell in analyze.CELLS:
        assert left[cell]["round-05"] == "not done"
        assert left[cell]["round-41"] == "not done"
    assert left["an-agent"]["round-06"] == "an-agent-bare: file missing"
    assert left["oa-tool"]["round-07"] == "oa-tool-swap: model name"
    assert left["an-tool"]["round-08"] == "an-tool-base-1: status"
    assert left["oa-agent"]["round-09"] == "oa-agent-base-2: void tasks"
    assert "round-10" not in left["oa-agent"]
    assert left["an-agent"]["round-11"] == "an-agent-old: unknown task"
    assert left["an-tool"]["round-12"] == "an-tool-effort: unreadable"
    assert left["oa-tool"]["round-13"] == "oa-tool-base-2: unreadable"
    assert "round-14" not in left["an-tool"]
    assert left["oa-agent"]["round-15"] == "oa-agent-swap: unreadable"
    by_cell = {r["cell"]: r for r in got["rounds"]}
    assert by_cell["an-agent"]["M"] == 37 and by_cell["oa-agent"]["M"] == 37
    assert by_cell["an-agent"]["first_half"] == 21 and by_cell["an-agent"]["second_half"] == 16
    # the round with one missing row carries one void task for that run
    run_line = next(r for r in got["runs"] if r["config"] == "oa-agent-base-1")
    assert sum(run_line["void"]) == 1


def test_a_short_collection_is_not_evaluated(tmp_path: Path) -> None:
    data = tmp_path / "data"
    make_fake.make(data, seed=14, rounds=29)
    got = run(data, tmp_path / "out")
    assert all(not r["evaluated"] for r in got["rounds"])
    assert got["campaigns"] == [] and got["counts"] == [] and got["forecast"] == []
    summary = {s["criterion"]: s for s in got["summary"]}
    assert summary["headline"]["sentence"] == "not judged"
    assert summary["V1-blocks"]["met"] is None and summary["U1"]["met"] is None
    assert summary["D1"]["flag"] is None and summary["D2"]["flag"] is None
    assert [s["flag"] for s in got["summary"] if s["criterion"] == "V2"] == [None, None]


def check_campaigns(got: dict[str, Any]) -> None:
    """What every campaign file must satisfy, recomputed here from the records."""
    cells = cells_of(got["data"])
    complete = {r["cell"]: [int(label[6:]) for label in r["complete"]] for r in got["rounds"]}
    by_key: dict[tuple[str, str, int, str], list[dict[str, Any]]] = {}
    for line in got["campaigns"]:
        by_key.setdefault((line["cell"], line["comparison"], line["k"], line["kind"]), []).append(
            line
        )
    for (cell, comparison, k, kind), lines in by_key.items():
        numbers = complete[cell]
        assert [x["index"] for x in lines] == list(range(len(lines)))
        for x in lines:
            rounds = x["rounds"]
            assert len(rounds) == k and rounds == sorted(set(rounds))
            assert set(rounds) <= set(numbers)
            if kind == "late":
                assert min(rounds) >= 25
            if kind == "even":
                assert all(r % 2 == 0 for r in rounds)
            if kind == "block":
                assert rounds == numbers[x["index"] * k : (x["index"] + 1) * k]
        if kind == "block":
            assert len(lines) == len(numbers) // k
        else:
            assert len(lines) == 200
        # the first draw, with its hash strings written out here
        if kind in ("draw", "late", "even"):
            among = [
                r
                for r in numbers
                if (kind == "draw")
                or (kind == "late" and r >= 25)
                or (kind == "even" and r % 2 == 0)
            ]
            ranked = sorted(
                among,
                key=lambda r: analyze.H(f"gate-2|{kind}|{cell}|k={k}|i=0|round-{r:02d}"),
            )
            assert lines[0]["rounds"] == sorted(ranked[:k])
        # wrong statements, recounted from the campaign lines
        counted = next(
            c
            for c in got["counts"]
            if (c["cell"], c["comparison"], c["k"], c["kind"]) == (cell, comparison, k, kind)
        )
        if counted["class"] in ("A", "B"):
            truth = 0 if comparison == "same" else int(comparison.split("-")[1])
            assert counted["claims_more"] == sum(x["lo"] >= 2 * truth for x in lines)
            assert counted["claims_less"] == sum(x["hi"] <= 2 * truth for x in lines)
        assert counted["t"] == sum(max(x["lo"], -x["hi"]) for x in lines)
        assert counted["width"] == sum(x["hi"] - x["lo"] for x in lines)
        # the verdict of the rule on the `same` comparison, from the records and the kernel
        if comparison == "same":
            c = cells[cell]
            position = {number: p for p, number in enumerate(numbers)}
            old, new = c.runs["base-1"], c.runs["base-2"]
            a = stake_unit(c.n, k)
            for x in lines[:40]:
                minus = zero = plus = void = 0
                verdict = "INCONCLUSIVE"
                for number in x["rounds"]:
                    for o, w in zip(old[position[number]], new[position[number]], strict=True):
                        if o == 2 or w == 2:
                            void += 1
                        elif o == 1 and w == 0:
                            minus += 1
                        elif o == 0 and w == 1:
                            plus += 1
                        else:
                            zero += 1
                    if crossed("block", 4, a, minus, zero, plus + void):
                        verdict = "BLOCK"
                    elif crossed("pass", 10, a, minus + void, zero, plus):
                        verdict = "PASS"
                    if verdict != "INCONCLUSIVE":
                        break
                assert x["verdict"] == verdict


def test_campaigns_of_independent_records(independent: dict[str, Any]) -> None:
    check_campaigns(independent)


def test_planted_losses_and_the_reference(independent: dict[str, Any]) -> None:
    cells = cells_of(independent["data"])
    for cell in cells.values():
        base = sum(run.count(1) for run in cell.runs["base-2"])
        for loss in (2, 5, 10):
            new = analyze.planted(cell, loss)
            assert new is not None
            got = 100 * (base - sum(run.count(1) for run in new)) / (cell.M * cell.n)
            assert abs(got - loss) < (0.5 if cell.n == 96 else 0.25)
            assert all(w <= o for a, b in zip(cell.runs["base-2"], new, strict=True)
                       for o, w in zip(a, b, strict=True))  # fmt: skip
    # the reference loss of each real change, in floating point
    for line in independent["reference"]:
        cell = cells[line["cell"]]
        old_key, new_key = next(
            (o, w) for name, o, w in analyze.CLASS_C[cell.name] if name == line["comparison"]
        )
        per = []
        for a, b in zip(cell.runs[old_key], cell.runs[new_key], strict=True):
            minus = sum(o == 1 and w == 0 for o, w in zip(a, b, strict=True))
            plus = sum(o == 0 and w == 1 for o, w in zip(a, b, strict=True))
            per.append(minus - plus)
        mean = sum(per) / len(per)
        sd = (sum((x - mean) ** 2 for x in per) / (len(per) - 1)) ** 0.5
        half = 2.011741 * sd / len(per) ** 0.5  # 47 degrees of freedom
        points = 100 * mean / cell.n
        assert abs(line["loss_hundredths"] - 100 * points) < 1.0001
        assert abs(line["half_width_hundredths"] - 100 * 100 * half / cell.n) < 1.0001
        assert line["below_2"] == (points + 100 * half / cell.n < 2)
        assert line["above_5"] == (points - 100 * half / cell.n > 5)
    # the made-up `swap` loses about 7 points and `bare` nothing
    by_name = {(x["cell"], x["comparison"]): x for x in independent["reference"]}
    assert by_name[("oa-tool", "swap")]["above_5"] is True
    assert by_name[("an-agent", "bare")]["below_2"] is True
    against = {
        (c["cell"], c["comparison"]): c["against_reference"]
        for c in independent["counts"]
        if c["class"] == "C" and c["k"] == 5 and c["kind"] == "draw"
    }
    gates = {
        (c["cell"], c["comparison"]): c["gates"]
        for c in independent["counts"]
        if c["k"] == 5 and c["kind"] == "draw"
    }
    for key, counts in against.items():
        for gate in analyze.GATES:
            if by_name[key]["above_5"]:
                assert counts[gate] == gates[key][gate]["PASS"]
            elif by_name[key]["below_2"]:
                assert counts[gate] == gates[key][gate]["BLOCK"]
            else:
                assert counts[gate] == 0


def test_a_broken_pair_fails_the_headline(broken: dict[str, Any]) -> None:
    check_campaigns(broken)
    rounds = {r["cell"]: r for r in broken["rounds"]}
    assert any(r["M"] < 48 for r in rounds.values())  # void tasks left some rounds out
    assert all(r["evaluated"] for r in rounds.values())
    assert sum(sum(r["void"]) for r in broken["runs"]) > 0
    summary = {(s["criterion"], s.get("n"), s.get("comparison")): s for s in broken["summary"]}
    for n in (96, 500):
        line = summary[("V1", n, "same")]
        assert line["met"] is False and 40 * line["claims_more"] > line["draws"]
    assert summary[("V1-blocks", None, None)]["met"] is False
    sentence = summary[("headline", None, None)]["sentence"]
    assert sentence == (
        "On fresh reruns of hosted models, wrong statements about an unchanged agent exceeded "
        "the 2.5% bound at 96 and at 500 tasks. Separate blocks of rounds held more wrong "
        "statements than the bound allows."
    )
    # `effort` changes between the halves, so its forecast is far from what the late rounds show
    forecast = {(f["cell"], f["comparison"], f["split"]): f for f in broken["forecast"]}
    for cell in ("an-agent", "an-tool", "oa-agent"):
        line = forecast[(cell, "effort", "halves")]
        assert line["judged"] and line["p_numerator"] == 1
        assert Fraction(line["error"]) > Fraction(3, 10)
        assert sum(line["forecast"].values()) == 100 and sum(line["observed"].values()) == 200
    steady = forecast[("oa-tool", "swap", "halves")]
    assert Fraction(steady["error"]) < Fraction(forecast[("an-tool", "effort", "halves")]["error"])
