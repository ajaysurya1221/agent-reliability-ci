"""Small offline tests. The installed competitor is exercised by a separate worker."""

from __future__ import annotations

import gzip
from argparse import Namespace
from fractions import Fraction as F
from pathlib import Path

import pytest

from bench.tuned.__main__ import jobs_for
from bench.tuned.analysis import Tally, calibration, confirm, report, select_caps
from bench.tuned.archive import Job, digest, dump, load_jobs, records, run, write
from bench.tuned.competitor import COMPARATOR
from bench.tuned.policies import evaluate, policy
from bench.tuned.worlds import Counts, Round, Sample, Scenario, World, counts, primary, reference


def test_grid_and_truth() -> None:
    old = reference()
    assert len(old) == len({row.name for row in old}) == 97
    assert sum(row.replicates for row in old) == 704000
    assert sum(row.loss == row.margin for row in old) == 23
    assert sum(row.replicates for row in primary()) == 560000
    for row in old + primary():
        profile = row.fresh_profile()
        candidate = row.candidate(profile)
        assert all(0 <= p <= 1 for p in candidate)
        multiplier = F(23, 25) if row.family == "shock" else 1
        assert multiplier * (sum(profile) - sum(candidate)) / row.tasks == row.loss


def test_reproducible_draws_and_identified_missing_pairs() -> None:
    for s in reference():
        world = World(s)
        sample = world.draw("dev", 0, 4)
        assert sample.rounds == world.draw("dev", 0, 8).rounds[:4]
        assert sample != world.draw("confirm", 0, 4)
        assert sample != world.draw("dev", 1, 4)
        assert bool(sample.committed) == (s.family in {"as-default", "drift"})
        assert all(len(row.old) == len(row.new) == s.tasks for row in sample.rounds)
    assert counts(Round("101?0??", "01?0?1?")) == Counts(1, 1, 2, 2, 1)


def test_local_costs_and_procedures() -> None:
    s = Scenario("core", 20, F(1, 10), F(0))
    tied = Sample((Round("1" * 20, "1" * 20),) * 79, ())
    methods = {
        "v1": 20,
        "v3": 20,
        "A": 20,
        "B": 20,
        "C": 20,
        "round-old": 79,
        "round": 79,
        "round-adaptive": 79,
    }
    results = evaluate(s, tied, methods)
    assert results["v1"] == ("PASS", 4)
    assert results["round-old"] == ("PASS", 79)
    assert results["round"][1] < 79
    assert all(verdict == "PASS" for verdict, _ in results.values())
    error = Sample((Round("1" * 20, "?" * 20),) * 20, ())
    for method in ("A", "B", "C"):
        assert evaluate(s, error, {method: 20})[method] == ("ERROR", 1)
    with pytest.raises(ValueError, match="shorter"):
        evaluate(s, error, {"A": 21})


def test_guardrail_uses_crossings_visible_at_the_matched_budget() -> None:
    tally = Tally()
    tally.add("PASS", 3)
    tally.add("PASS", 5)
    tally.add("INCONCLUSIVE", 7)
    assert tally.matched("PASS", 9) == F(1, 3)
    assert tally.matched("PASS", 11) == F(1, 2)
    assert tally.matched("PASS", 15) == F(2, 3)
    assert tally.matched("BLOCK", 15) == 0


def test_two_margin_interval_errors_have_distinct_boundaries() -> None:
    result = Tally()
    result.add("PASS", 3)
    result.add("BLOCK", 5)
    margin = Scenario("core", 20, F(1, 10), F(1, 10))
    block = Scenario("interval-boundary", 20, F(1, 10), F(19, 200))
    assert result.summary(margin, "A@20")["wrong_block"] == 0.5
    assert result.summary(margin, "v3@20")["wrong_block"] is None
    assert result.summary(block, "v3@20")["wrong_pass"] is None
    assert result.summary(block, "v3@20")["wrong_block"] == 0.5


def _fixture(source: Path, out: Path, *, tamper: bool = False) -> None:
    out.mkdir()
    jobs = load_jobs(source)
    checks: dict[str, str] = {}
    for j in jobs:
        path = out / (j.name + ".jsonl.gz")
        with gzip.open(path, "wb") as rows:
            for idx, key, _, _ in records(source, j):
                if tamper and idx == 1:
                    key = "0" * 64
                rows.write(dump([idx, key, {"fresh": ("INCONCLUSIVE", j.scenario.cap)}]) + b"\n")
        checks[j.name] = digest(path)
    write(
        out / "manifest.json",
        dict(
            comparator=COMPARATOR,
            source_sha256=digest(source / "manifest.json"),
            followups=False,
            checksums=checks,
        ),
    )


def test_pairing_and_tamper_refusals(tmp_path: Path) -> None:
    source = tmp_path / "dev"
    local = Job("dev", primary()[0].name, 3, {"A@10": 10})
    run([local], source, 1)
    other = tmp_path / "fixture"
    _fixture(source, other)
    result = report(source, other)
    assert result["primary"]["status"] == "descriptive"
    cell = result["scenarios"][local.name]
    assert cell["fresh"]["mean_launches"] == 20
    assert cell["A@10"]["paired_wins"] == cell["A@10"]["verdicts"]["PASS"]
    assert 3 <= cell["A@10"]["mean_launches"] <= 21
    replay = tmp_path / "replay"
    run([local], replay, 1)
    assert digest(source / "manifest.json") == digest(replay / "manifest.json")
    second = tmp_path / "alternative"
    run([Job("dev", local.name, 3, {"B@10": 10})], second, 1)
    with pytest.raises(ValueError, match="draw manifest"):
        report(second, other)
    assert report(second, other, source)["primary"]["status"] == "descriptive"
    with pytest.raises(ValueError, match="complete"):
        select_caps(source, "A")
    bad = tmp_path / "bad"
    _fixture(source, bad, tamper=True)
    with pytest.raises(ValueError, match="different draw"):
        report(source, bad)
    (source / (local.name + ".jsonl.gz")).write_bytes(b"")
    with pytest.raises(ValueError, match="checksum"):
        report(source, other)


def test_lock_binds_inputs_and_caps(tmp_path: Path) -> None:
    source = tmp_path / "dev"
    with pytest.raises(ValueError, match="all ties"):
        policy("C", 100, F(1, 50), 8)
    jobs = [Job("dev", s.name, 1, {"C@9": 9}) for s in primary()]
    run(jobs, source, 1)
    lock = select_caps(source, "C")
    assert lock["caps"] == ["100:2:9", "100:3:9", "200:2:9", "200:3:9"]
    args = Namespace(
        stage="confirm",
        grid="primary",
        dev=source,
        policies=None,
        family=None,
        caps=None,
        cap=[],
        reps=None,
    )
    confirmation = jobs_for(args, dump(lock))
    assert sum(j.reps for j in confirmation) == 560000
    assert all(j.methods == {"C@9": 9} for j in confirmation)
    with pytest.raises(ValueError, match="development sweep"):
        jobs_for(args, dump(dict(lock, dev_sha256="0" * 64)))
    with pytest.raises(ValueError, match="development sweep"):
        jobs_for(args, dump(dict(lock, caps=["100:2:10"])))
    out = tmp_path / "locked"
    run([Job("confirm", jobs[0].name, 1, {"C@9": 9})], out, 1, dump(lock))
    assert len(load_jobs(out)) == 1
    (out / "lock.json").write_bytes(dump(lock) + b"\n")
    with pytest.raises(ValueError, match="lock mismatch"):
        load_jobs(out)


def test_boundary_upper_limits_are_separate_from_gain() -> None:
    jobs = [Job("confirm", s.name, s.replicates, {"A@10": 10}) for s in primary()]
    rows = {j.name: {"A@10": {"verdicts": {"PASS": 2000, "BLOCK": 2000}}} for j in jobs}
    assert calibration(jobs, rows)["status"] == "met"
    rows[jobs[1].name]["A@10"]["verdicts"]["PASS"] = 2450
    assert calibration(jobs, rows)["status"] == "review"


def test_confirmation_refuses_short_runs_and_a_worse_cell() -> None:
    jobs = [Job("confirm", s.name, s.replicates, {"A@10": 10}) for s in primary()]
    rows = {
        j.name: {"A@10": dict(paired_wins=2000, paired_losses=0, mean_launches=19)} for j in jobs
    }
    assert confirm(jobs, rows)["status"] == "met"
    assert confirm(jobs[:-1], rows)["status"] == "descriptive"
    rows[jobs[0].name]["A@10"]["paired_losses"] = 2700
    assert confirm(jobs, rows)["status"] == "missed"
    rows[jobs[0].name]["A@10"].update(paired_losses=0, mean_launches=21)
    assert confirm(jobs, rows)["status"] == "missed"
