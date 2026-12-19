"""Independent integrity checks for the recorded, descriptive Terminal-Bench replay."""

from __future__ import annotations

import csv
import json
from collections import Counter
from fractions import Fraction
from pathlib import Path
from statistics import median, pvariance, variance
from typing import Any

import pytest

from research.audit import recount
from research.audit.__main__ import describe, forge, structure, summarize_tests
from research.audit.permutations import adjust, diagnostics
from research.audit.records import HERE, load
from research.audit.replay import (
    Counts,
    Decision,
    aa_summary,
    eligibility,
    pair_summary,
    replay,
)


def report() -> dict[str, Any]:
    data: dict[str, Any] = json.loads((HERE / "results.json").read_bytes())
    return data


def test_second_recount_all_pairs_both_ways_and_aa() -> None:
    recount.main()


def test_bad_archive(tmp_path: Path) -> None:
    source = tmp_path / "wrong.gz"
    source.write_bytes(b"malformed")
    with pytest.raises(ValueError, match="SHA-256"):
        load(source)


def test_heatmap_summary_and_authority() -> None:
    doc = report()
    tasks, subs, source = load()
    assert source == doc["source"] and tasks == doc["tasks"]
    assert (
        source["raw_trials"] == sum(source["incomplete"].values()) + source["later_trials"] + 32040
    )
    assert source["exactly_five"] == 70 and source["multiple_jobs"] == 26
    assert source["selected_cost"]["reported"] == 4646
    assert not any(doc[key] for key in ("qualified", "eligible_for_ci", "live_authorized"))
    draws = json.loads((HERE / "draws.json").read_bytes())
    assert diagnostics(subs[0]) == draws[subs[0].id]
    tests = adjust(draws)
    records = [describe(s, tests[s.id]) for s in subs]
    assert doc["submissions"] == records
    assert doc["structure"] == structure(records)
    assert doc["aa"] == aa_summary(records)
    assert doc["tests"] == summarize_tests(records)
    assert doc["forge"] == forge(tasks, subs)
    assert doc["forge"]["differ"]["p"] == float(Fraction(3882795008, 56950811883))
    assert doc["forge"]["l1"]["p"] == float(Fraction(1343661472, 871859979116847))
    assert [doc["tests"][f]["holm"] for f in ("round", "graded", "lag", "timeout")] == [6, 3, 5, 0]


def test_integer_bands_ties_and_intervals() -> None:
    doc = report()
    with (HERE / "pairs.csv").open(encoding="utf8", newline="") as stream:
        pairs: list[dict[str, Any]] = list(csv.DictReader(stream))
    for row in pairs:
        for name in ("adjacent", "gap_passes", "fixed_z", "task_z"):
            row[name] = int(row[name])
        for name in ("planning_trials", "gap_points", "missing_low_points"):
            row[name] = float(row[name]) if row[name] else None
        for k in list(row):
            if k.endswith("_round"):
                row[k] = int(row[k])
                assert 1 <= row[k] <= 5
        for label in ("missing", "fixed", "task"):
            assert (
                float(row[label + "_low_points"])
                <= row["gap_points"]
                <= float(row[label + "_high_points"])
            )
    assert pair_summary(pairs) == doc["pairs"]
    assert Counter(row["gap_passes"] == 0 for row in pairs) == {False: 2539, True: 17}
    assert [b["n"] for b in doc["pairs"]["bands"]] == [180, 258, 415, 1703]
    assert doc["pairs"]["planning"]["positive_adjacent"] == 56
    assert doc["pairs"]["adjacent_ties"] == 15


def test_registration_and_error_precedence() -> None:
    assert eligibility("2pt", 5, False)["eligible"]
    assert not eligibility("2pt", 2, False)["eligible"]
    assert not eligibility("0.1pt", 5, False)["eligible"]
    assert not eligibility("10pt", 5, True)["eligible"]
    # With a two-round cap, the third errored pair overrides a crossing in that round.
    crossing = Counts(86, 0, 0, 3)
    tied = Counts(0, 89, 0, 0)
    assert replay([crossing, tied], "10pt") == {
        "default_tolerance": Decision("ERROR", 1),
        "adversarial": Decision("BLOCK", 1),
    }
    assert replay([tied, crossing], "10pt")["default_tolerance"] == Decision("PASS", 1)
    assert replay([Counts(87, 0, 0, 2), tied], "10pt")["default_tolerance"] == Decision("BLOCK", 1)


def test_planning_uses_both_variances_and_handles_ties() -> None:
    doc = report()
    counts = {s["id"]: s["n_pass"] for s in doc["submissions"]}
    plugin: list[float] = []
    sample: list[float] = []
    ties = 0
    with (HERE / "pairs.csv").open(encoding="utf8", newline="") as stream:
        for row in csv.DictReader(stream):
            if row["adjacent"] != "1":
                continue
            a, b = counts[row["baseline_id"]], counts[row["candidate_id"]]
            gap = (sum(a) - sum(b)) / 5
            if gap == 0:
                assert row["planning_trials"] == ""
                ties += 1
                continue
            # Compute population and sample variances on actual binary vectors.
            trials = [[1] * k + [0] * (5 - k) for k in a + b]
            factor = (1.96 + 0.84) ** 2 / gap**2
            plugin.append(factor * sum(pvariance(v) for v in trials))
            sample.append(factor * sum(variance(v) for v in trials))
            assert float(row["planning_trials"]) == pytest.approx(plugin[-1])
    assert (len(plugin), ties) == (56, 15)
    planning = doc["pairs"]["planning"]
    for values, suffix in ((plugin, ""), (sample, "_sample_variance")):
        assert planning["median_positive" + suffix] == pytest.approx(median(values))
        assert planning["median_with_ties" + suffix] == pytest.approx(
            median(values + [float("inf")] * ties)
        )
