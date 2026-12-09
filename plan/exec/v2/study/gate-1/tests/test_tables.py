"""Tests for gate-1 tables.py on hand-made count rows. No registered data is read."""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path
from typing import Any

import pytest

GATE_1 = Path(__file__).resolve().parents[1]
REGISTRATION = GATE_1.parent / "PREREGISTRATION-gate-1.md"

# Loaded by path, so that gate-0's module of the same name cannot be picked up instead.
_spec = importlib.util.spec_from_file_location("gate1_tables", GATE_1 / "tables.py")
assert _spec is not None and _spec.loader is not None
tables = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tables)

SETS = tables.STAKE_SETS
STAKES = {"shipped": [16, 32], "wide": [4, 8, 16, 32]} | {
    name: [7] for name in ("scaled_1", "scaled_2", "scaled_3")
}


def row(
    n: int,
    *,
    part: str = "K",
    setup: str = "a",
    loss: int = 0,
    k: int = 5,
    task_set: str | None = None,
    splits: int = 200,
    more: dict[str, int] | int = 0,
    less: dict[str, int] | int = 0,
    block: dict[str, int] | int = 0,
) -> dict[str, Any]:
    """One count row. A plain number applies to every stake set; a dict names the sets."""

    def of(value: dict[str, int] | int, name: str) -> int:
        return value.get(name, 0) if isinstance(value, dict) else value

    gates = {name: [of(block, name), 0, splits - of(block, name)] for name in SETS}
    if part == "K":
        gates |= {name: [0, 0, splits] for name in tables.CLASSICAL}
    return {
        "part": part,
        "setup": setup,
        "loss": loss,
        "set": task_set or ("all" if part == "T" or n == 500 else "s0"),
        "n": n,
        "k": k,
        "splits": splits,
        "stakes": STAKES,
        "gates": gates,
        "interval": {
            name: {
                "claims_more": of(more, name),
                "claims_less": of(less, name),
                "lo_sum": 0,
                "hi_sum": 0,
            }
            for name in SETS
        },
    }


def full(**change: dict[str, Any]) -> list[dict[str, Any]]:
    """Part K at k=5: class A and the three losses at both sizes, one setup, nothing wrong.

    `change` maps "n500_loss5" and the like to keyword arguments for that row.
    """
    return [
        row(n, loss=loss, **change.get(f"n{n}_loss{loss}", {}))
        for n in (500, 50)
        for loss in (0, 2, 5, 10)
    ]


def scaled(counts: list[dict[str, Any]]) -> dict[str, Any]:
    return tables.criteria(counts)["scaled_1"]


# --- the constants and the small rules ------------------------------------------------------


def test_registered_bars() -> None:
    assert tables.ERROR_BOUND == (25, 1000)
    assert tables.G3_BAR == (75, 100)
    assert tables.G4_SLACK == (3, 100)
    assert tables.READING_HIGH == (6, 100)
    assert tables.READING_LOW == tables.ERROR_BOUND


def test_within_includes_the_bound_itself() -> None:
    assert tables.within(5, 200) is True  # exactly 2.5%
    assert tables.within(60, 2400) is True
    assert tables.within(61, 2400) is False
    assert tables.within(6, 200) is False
    assert tables.within(0, 0) is None


def test_every_rule() -> None:
    assert tables.every([True, True]) is True
    assert tables.every([True, None]) is None
    assert tables.every([None, False, True]) is False
    assert tables.every([False, None]) is False
    assert tables.every([]) is True


# --- G1 and G2 ------------------------------------------------------------------------------


def test_g1_on_the_line_is_met_and_one_more_is_not() -> None:
    on = scaled(full(n500_loss0={"more": 5, "less": 5}, n50_loss0={"more": 5, "less": 5}))
    assert on["G1"] == {
        "n500|claims_more": [5, 200],
        "n500|claims_less": [5, 200],
        "n50|claims_more": [5, 200],
        "n50|claims_less": [5, 200],
    }
    assert on["G1_met"] is True and on["G1_over"] == []
    over = scaled(full(n500_loss0={"more": 5, "less": 5}, n50_loss0={"more": 5, "less": 6}))
    assert over["G1_met"] is False and over["G1_over"] == ["n50|claims_less"]
    assert over["G2_met"] is True


def test_g1_pools_setups_and_subsets_and_ignores_other_budgets() -> None:
    counts = full()
    counts += [row(50, setup="b", task_set=f"s{i}", more=1) for i in range(10)]
    counts += [row(500, setup="b", less=11), row(500, k=3, more=200), row(500, part="T", more=9)]
    g1 = scaled(counts)["G1"]
    assert g1["n50|claims_more"] == [10, 2200]
    assert g1["n500|claims_less"] == [11, 400]
    assert g1["n500|claims_more"] == [0, 400]
    assert scaled(counts)["G1_met"] is False  # 11 of 400 is over 2.5%


def test_g1_is_judged_per_stake_set() -> None:
    found = tables.criteria(full(n500_loss0={"more": {"scaled_1": 6, "wide": 5}}))
    assert found["scaled_1"]["G1_met"] is False
    assert found["wide"]["G1_met"] is True and found["shipped"]["G1_met"] is True


def test_g2_has_twelve_numbers_and_its_boundary() -> None:
    on = scaled(full(n50_loss10={"less": 5}, n500_loss2={"more": 5}))
    assert len(on["G2"]) == 12
    assert on["G2"]["n50|loss10|claims_less"] == [5, 200]
    assert on["G2_met"] is True and on["G2_over"] == []
    over = scaled(full(n50_loss10={"less": 6}, n500_loss2={"more": 5}))
    assert over["G2_met"] is False and over["G2_over"] == ["n50|loss10|claims_less"]
    assert over["G1_met"] is True


def test_missing_numbers_give_none_unless_one_fails() -> None:
    counts = [r for r in full() if not (r["n"] == 50 and r["loss"] in (0, 10))]
    found = scaled(counts)
    assert found["G1"]["n50|claims_more"] == [0, 0]
    assert found["G1_met"] is None and found["G2_met"] is None
    assert found["G4"] == {"own": [0, 0], "shipped": [0, 0]} and found["G4_met"] is None
    counts = [r for r in full(n500_loss0={"more": 6}) if not (r["n"] == 50 and r["loss"] == 0)]
    assert scaled(counts)["G1_met"] is False
    assert scaled([])["G3_met"] is None


# --- G3 -------------------------------------------------------------------------------------


def test_g3_boundary() -> None:
    assert tables.reaches(1800, 2400) is True  # the registration's own example
    assert tables.reaches(1799, 2400) is False
    assert tables.reaches(0, 0) is None
    on = scaled(full(n500_loss5={"block": {"scaled_1": 150, "shipped": 149}}))
    assert on["G3"] == [150, 200] and on["G3_met"] is True
    assert tables.criteria(full(n500_loss5={"block": {"scaled_1": 150, "shipped": 149}}))[
        "shipped"
    ]["G3_met"] is False
    assert scaled(full(n500_loss5={"block": 149}))["G3_met"] is False


def test_g3_counts_only_five_point_losses_on_500_tasks() -> None:
    change = {"block": 200}
    found = scaled(full(n500_loss10=change, n500_loss2=change, n50_loss5=change))
    assert found["G3"] == [0, 200] and found["G3_met"] is False


# --- G4 -------------------------------------------------------------------------------------


def test_g4_boundary_with_equal_comparisons() -> None:
    on = scaled(full(n50_loss10={"block": {"scaled_1": 94, "shipped": 100}}))
    assert on["G4"] == {"own": [94, 200], "shipped": [100, 200]}
    assert on["G4_met"] is True  # 47% against 50%: exactly 3 points under
    under = scaled(full(n50_loss10={"block": {"scaled_1": 93, "shipped": 100}}))
    assert under["G4_met"] is False
    assert scaled(full(n50_loss10={"block": {"scaled_1": 200, "shipped": 0}}))["G4_met"] is True


def test_g4_is_exact_where_floats_would_round() -> None:
    assert tables.no_harm(47, 100, 150, 300) is True  # 47% against 50%
    assert tables.no_harm(469, 1000, 150, 300) is False
    assert tables.no_harm(1, 3, 109, 300) is True  # 1/3 against 109/300 - 9/300
    assert tables.no_harm(1, 3, 110, 300) is False
    assert tables.no_harm(0, 0, 1, 2) is None and tables.no_harm(1, 2, 0, 0) is None


def test_g4_shipped_against_itself_and_only_ten_point_losses_on_50_tasks() -> None:
    found = tables.criteria(full(n50_loss10={"block": 120}, n500_loss10={"block": 7}))
    assert found["shipped"]["G4"] == {"own": [120, 200], "shipped": [120, 200]}
    assert all(found[name]["G4_met"] is True for name in SETS)


# --- per setup, headline, part T ------------------------------------------------------------


def test_by_setup_counts_setups_over_the_bound() -> None:
    counts = [
        row(500, setup="a", more=5, less=6),
        row(500, setup="b", more=6),
        row(500, setup="c"),
        row(50, setup="a", more=6, task_set="s0"),
        row(50, setup="a", more=4, task_set="s1"),
        row(500, setup="a", loss=5, block=150),
        row(500, setup="b", loss=5, block=10),
        row(500, setup="b", loss=0, k=3, more=200),
    ]
    found = tables.by_setup(counts)
    assert found["stakes"] == "scaled_1"
    assert found["per_setup"]["a"] == {
        "n500|claims_more": [5, 200],
        "n500|claims_less": [6, 200],
        "n50|claims_more": [10, 400],  # exactly 2.5% over the two subsets
        "n50|claims_less": [0, 400],
        "G3": [150, 200],
    }
    assert found["per_setup"]["b"]["G3"] == [10, 200]
    assert found["per_setup"]["c"]["G3"] == [0, 0]
    assert found["setups_over_limit"] == {
        "n500|claims_more": 1,
        "n500|claims_less": 1,
        "n50|claims_more": 0,
        "n50|claims_less": 0,
    }
    assert found["setups_over_limit_any"] == 2


def tau(setup: str, k: int, loss: int = 0, **counts: Any) -> dict[str, Any]:
    return row(50, part="T", setup=setup, k=k, loss=loss, **counts)


def test_part_t_takes_each_setup_at_its_largest_budget() -> None:
    counts = [
        tau("four", 1, more=99, splits=12),
        tau("four", 2, more={"scaled_1": 3, "shipped": 1}, less=2),
        tau("four", 2, loss=5, less={"scaled_1": 7}),
        tau("eight", 2, more=150),
        tau("eight", 4, more={"scaled_1": 1}, less={"scaled_1": 9, "shipped": 4}),
        row(50, setup="four", more=77),  # part K is not part T
    ]
    found = tables.part_t(counts)
    assert found["largest_budget"] == {"eight": 4, "four": 2}
    assert found["per_setup"]["four"]["scaled_1"]["class_A"] == {
        "claims_more": 3,
        "claims_less": 2,
        "comparisons": 200,
    }
    assert found["per_setup"]["four"]["shipped"]["class_A"]["claims_more"] == 1
    assert found["per_setup"]["four"]["scaled_1"]["loss5"] == {
        "claims_more": 0,
        "claims_less": 7,
        "comparisons": 200,
    }
    assert found["per_setup"]["eight"]["scaled_1"]["loss5"]["comparisons"] == 0
    assert found["pooled"]["scaled_1"]["class_A"] == {
        "claims_more": 4,
        "claims_less": 11,
        "comparisons": 400,
    }
    assert found["pooled"]["shipped"]["class_A"] == {
        "claims_more": 1,
        "claims_less": 6,
        "comparisons": 400,
    }
    assert set(found["pooled"]["scaled_1"]) == {"class_A", "loss2", "loss5", "loss10"}
    assert found["pooled_class_A_larger_share"] == [11, 400]
    assert found["reading"] == tables.READING_BETWEEN


def test_reading_thresholds() -> None:
    assert tables.reading(0, 800) == tables.READING_AT_MOST_LOW
    assert tables.reading(20, 800) == tables.READING_AT_MOST_LOW  # exactly 2.5%
    assert tables.reading(21, 800) == tables.READING_BETWEEN
    assert tables.reading(48, 800) == tables.READING_BETWEEN  # exactly 6%
    assert tables.reading(49, 800) == tables.READING_OVER_HIGH
    assert tables.reading(3, 50) == tables.READING_BETWEEN  # 6% where 0.06 * 50 is not exact
    assert tables.reading(0, 0) is None


def test_reading_uses_the_larger_side_of_scaled_1_only() -> None:
    def one(**counts: Any) -> str:
        return tables.part_t([tau("s", 2, splits=800, **counts)])["reading"]

    assert one(more=49, less=0) == tables.READING_OVER_HIGH
    assert one(more={"scaled_1": 0}, less={"scaled_1": 49}) == tables.READING_OVER_HIGH
    assert one(more={"scaled_1": 20, "shipped": 700}, less=0) == tables.READING_AT_MOST_LOW
    # The two sides are not added: 20 and 20 are each 2.5%.
    assert one(more=20, less=20) == tables.READING_AT_MOST_LOW


def test_reading_sentences_are_the_registered_wording() -> None:
    text = " ".join(REGISTRATION.read_text(encoding="utf-8").split())
    found = re.search(
        r"a pooled class A share of `scaled_1` \*\*over 6%\*\* is reported as (.+?); "
        r"a share between 2\.5% and 6% as (.+?); "
        r"a share at or under 2\.5% as (.+?)\. ",
        text,
    )
    assert found is not None
    assert found.groups() == (
        tables.READING_OVER_HIGH,
        tables.READING_BETWEEN,
        tables.READING_AT_MOST_LOW,
    )


def test_headline_numbers() -> None:
    counts = full(
        n500_loss0={"more": {"scaled_1": 3, "shipped": 1}, "less": {"scaled_1": 4}},
        n500_loss5={"block": {"scaled_1": 160, "shipped": 120}},
        n50_loss0={"more": 9},
    )
    counts += [
        row(500, k=3, more=50, less=50),
        tau("four", 2, more={"scaled_1": 2}, less={"scaled_1": 5}),
        tau("four", 2, loss=5, more=30),
        tau("eight", 4, more={"scaled_1": 1}),
    ]
    assert tables.summarize(counts)["headline"] == {
        "X": 3,
        "Y": 4,
        "comparisons": 200,
        "Z": 160,
        "Z_comparisons": 200,
        "X_prime": 3,
        "Y_prime": 5,
        "comparisons_prime": 400,
    }


# --- skipped rows, stakes, files ------------------------------------------------------------


def test_skipped_planted_combinations() -> None:
    counts = [row(500, setup="a", k=k, loss=loss) for k in (1, 5) for loss in (0, 2, 5, 10)]
    counts += [row(50, setup="b", k=k, task_set="s3") for k in (1, 5)]
    counts += [row(50, setup="b", k=k, task_set="s3", loss=2) for k in (1, 5)]
    counts += [row(50, setup="b", k=1, task_set="s3", loss=5)]
    counts += [tau("t", 2), tau("t", 2, loss=2), tau("t", 2, loss=5)]
    assert tables.skipped(counts, "K") == [["b", "s3", 5, [5]], ["b", "s3", 10, [1, 5]]]
    assert tables.skipped(counts, "T") == [["t", "all", 10, [2]]]
    summary = tables.summarize(counts)
    assert summary["skipped_planted"] == tables.skipped(counts, "K")
    assert summary["skipped_planted_T"] == [["t", "all", 10, [2]]]


def test_stakes_used_per_cell_and_disagreement() -> None:
    other = row(50, k=2)
    other["stakes"] = STAKES | {"scaled_1": [32]}
    found = tables.stakes_used([row(500), row(500, loss=5), other])
    assert list(found) == [(50, 2), (500, 5)]
    assert found[(50, 2)]["scaled_1"] == [32] and found[(500, 5)]["scaled_1"] == [7]
    clash = row(500, loss=2)
    clash["stakes"] = STAKES | {"scaled_1": [8]}
    with pytest.raises(ValueError, match="disagree"):
        tables.stakes_used([row(500), clash])


def write(path: Path, rows: list[dict[str, Any]]) -> None:
    lines = sorted(json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n" for r in rows)
    path.write_text("".join(lines), encoding="utf-8")


def test_main_writes_both_files(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    counts = full(
        n500_loss0={"more": 5},
        n500_loss5={"block": {"scaled_1": 150, "shipped": 100}},
        n50_loss10={"block": {"scaled_1": 94, "shipped": 100}},
    )
    counts += [row(500, k=1, loss=loss, splits=90, block=9) for loss in (0, 2, 5, 10)]
    counts += [tau("gpt-4o-airline", k, loss) for k in (1, 2) for loss in (0, 2, 5)]
    write(tmp_path / "counts.jsonl", counts)
    write(tmp_path / "runs.jsonl", [{"setup": "gpt-4o-airline", "n": 50, "run_totals": [1, 2]}])
    assert tables.main(["tables.py", str(tmp_path)]) == 0
    shown = json.loads(capsys.readouterr().out)
    assert shown["reading"] == tables.READING_AT_MOST_LOW

    raw = (tmp_path / "summary.json").read_text(encoding="utf-8")
    summary = json.loads(raw)
    assert raw == json.dumps(summary, indent=1, sort_keys=True) + "\n"
    assert set(summary["criteria"]) == set(SETS)
    main = summary["criteria"]["scaled_1"]
    assert [main[f"G{i}_met"] for i in (1, 2, 3, 4)] == [True, True, True, True]
    assert summary["criteria"]["shipped"]["G3_met"] is False
    assert summary["stakes"]["n500|k5"]["shipped"] == [16, 32]
    assert summary["part_T"]["largest_budget"] == {"gpt-4o-airline": 2}
    assert summary["skipped_planted_T"] == [["gpt-4o-airline", "all", 10, [1, 2]]]

    text = (tmp_path / "tables.md").read_text(encoding="utf-8")
    headings = [line for line in text.splitlines() if line.startswith("## ")]
    assert headings == [
        "## Criteria",
        "## Part K: gates",
        "## Part K: wrong interval statements, 5 runs per side",
        "## Part K: per setup, 5 runs per side",
        "## Part T: tau-bench reruns",
        "## The stakes each rule used",
    ]
    assert "### 500 tasks, 1 run per side" in text
    assert "### 50 tasks, 5 runs per side" in text
    assert "### gpt-4o-airline: 50 tasks, 2 runs per side" in text
    assert "Passes of each run: 1, 2." in text
    assert "| scaled_1 | 5 of 200 (2.50%) | met |" in text
    assert "150 of 200 (75.00%) | met | 94 of 200 (47.00%) | 100 of 200 (50.00%) | met |" in text
    # 500 tasks, one run per side: every gate row, B / P / U to two decimals.
    assert text.count("10.00% / 0.00% / 90.00% | 10.00% / 0.00% / 90.00%") == len(SETS)
    assert "| Two-margin paired test, one look | 0.00% / 0.00% / 100.00% |" in text
    assert "| 500 | 5 | 16, 32 | 4, 8, 16, 32 | 7 | 7 | 7 |" in text
    assert f"Registered reading: {tables.READING_AT_MOST_LOW}." in text


def test_main_needs_one_argument(capsys: pytest.CaptureFixture[str]) -> None:
    assert tables.main(["tables.py"]) == 2
    assert "OUT_DIR" in capsys.readouterr().out


def test_tables_reads_only_the_two_count_files(tmp_path: Path) -> None:
    write(tmp_path / "counts.jsonl", full())
    write(tmp_path / "runs.jsonl", [])
    assert tables.main(["tables.py", str(tmp_path)]) == 0
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "counts.jsonl",
        "runs.jsonl",
        "summary.json",
        "tables.md",
    ]
