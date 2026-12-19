"""The committed-baseline panel reports current and historical targets separately."""

from __future__ import annotations

from collections import Counter
from hashlib import sha256
from importlib.util import find_spec

import pytest

from bench.tuned.archive import dump, read
from bench.tuned.competitor import COMPARATOR, Gate
from bench.tuned.worlds import Round, Sample, World, reference
from bench.v8_committed import (
    LOCK,
    REPS,
    ROOT,
    SYNTHETIC,
    Totals,
    cases,
    costs,
    native,
    rules,
    verify_archive,
)

ARCHIVE = ROOT.parent / "runs/tuned-reference"
EXTERNAL = ROOT.parent / "runs/tuned-reference-as"
RESULTS = ROOT / "v8_committed_results.json"


def test_reference_and_transfer_inventory() -> None:
    panel = cases()
    assert len({c.world.name for c in panel}) == len(panel) == 28
    assert {c.world for c in panel if c.stage == "dev"} == {
        s for s in reference() if s.family in ("as-default", "drift")
    }
    assert Counter(c.stage for c in panel) == {"dev": 20, SYNTHETIC: 8}
    for case in panel:
        s = case.world
        if case.stage == SYNTHETIC:
            assert s.family == "drift" and case.template.family == "as-default"
            assert case.template.cap == 10 and case.template.margin == s.margin
            assert case.template.tasks == s.tasks and case.template.loss == s.loss
            assert s.loss in (0, 2 * s.margin)
        elif s.family == "drift":
            assert not rules(s)
        if s.family == "drift":
            current = s.fresh_profile()
            shift = float((sum(current) - sum(s.profile)) / s.tasks)
            assert shift == pytest.approx(0.08 if s.loss else -0.08)
            assert float((sum(current) - sum(s.candidate(current))) / s.tasks) == pytest.approx(
                float(s.loss)
            )


def test_launch_accounting_and_incorrect_horizon() -> None:
    for case in cases():
        s = case.template
        minimum = 5 if s.family == "drift" or 100 * s.margin == 2 else 3
        result = costs(case, {"fresh": ("PASS", s.cap), "committed": ("BLOCK", minimum)})
        assert result == {"fresh": ("PASS", 2 * s.cap), "committed": ("BLOCK", minimum)}
        with pytest.raises(ValueError, match="horizon"):
            costs(case, {"fresh": ("PASS", s.cap), "committed": ("BLOCK", 10)})


def test_native_preserves_labels_and_ignores_the_stored_baseline() -> None:
    case = next(c for c in cases() if c.stage == SYNTHETIC)
    s = case.world
    sample = World(s).draw(case.stage, 0, 20)
    prefix = World(s).draw(case.stage, 0, case.template.cap)
    assert sample.rounds[:10] == prefix.rounds and sample.committed == prefix.committed
    plans = rules(s)
    assert plans["v7"].name == "centered" and plans["v8"].name == "centered-v2"
    for rule in plans.values():
        assert native(rule, sample) == native(rule, Sample(sample.rounds, ()))
        with pytest.raises(ValueError, match="incomplete"):
            native(rule, prefix)
        loss = Round("1" * s.tasks, "0" * s.tasks)
        assert native(rule, Sample((loss,) * 20, sample.committed)) == ("BLOCK", 3)


def test_boundary_and_paired_accounting() -> None:
    totals = Totals()
    totals.add({"fresh": ("BLOCK", 20), "v8": ("INCONCLUSIVE", 11)}, None)
    totals.add({"fresh": ("PASS", 20), "v8": ("BLOCK", 15)}, None)
    boundary = totals.report(None)
    assert boundary["v8_paired"] == {}
    for method in boundary["methods"].values():
        assert method["correct_rate"] is None and method["wrong_block_rate"] == 0.5
    assert boundary["methods"]["fresh"]["wrong_pass_rate"] == 0.5
    assert boundary["methods"]["v8"]["mean_launches"] == 13
    with pytest.raises(ValueError, match="unlike"):
        totals.add({"fresh": ("BLOCK", 20)}, None)
    paired = Totals()
    paired.add({"fresh": ("PASS", 20), "v8": ("INCONCLUSIVE", 11)}, "PASS")
    paired.add({"fresh": ("INCONCLUSIVE", 20), "v8": ("PASS", 13)}, "PASS")
    paired.add({"fresh": ("ERROR", 20), "v8": ("PASS", 15)}, "PASS")
    assert paired.report("PASS")["v8_paired"]["fresh"] == {"wins": 2, "losses": 1}


@pytest.mark.skipif(find_spec("agentstats") is None, reason="isolated validator only")
def test_pinned_comparator_can_read_each_committed_template() -> None:
    gate = Gate()
    for n, m in ((20, 10), (100, 2), (100, 3)):
        case = next(c for c in cases() if c.world.tasks == n and c.world.margin * 100 == m)
        sample = World(case.world).draw(case.stage, 1, 20)
        answers = costs(case, gate.evaluate(case.template, sample))
        assert answers["committed"][1] == (3 if m == 3 else 5)


def test_checked_in_results_match_the_lock_and_draws() -> None:
    doc = read(RESULTS)
    assert doc["diagnostic_only"] and doc["comparator"] == COMPARATOR
    assert doc["stored_runs"] == 5 and doc["paths_per_cell"] == REPS
    assert doc["lock_sha256"] == sha256(dump(read(LOCK))).hexdigest()
    assert sum(c["full_gate_checks"] for c in doc["cells"]) == 3
    assert sum(g["paths"] for g in doc["groups"].values()) == 28 * REPS
    for case, row in zip(cases(), doc["cells"], strict=True):
        assert row["name"] == case.world.name and row["stage"] == case.stage
        assert row["group"] == case.group and row["target"] == case.target
        assert row["paths"] == REPS
        draws = sha256()
        world = World(case.world)
        for i in range(REPS):
            draws.update(dump(world.draw(case.stage, i, 20)))
        assert row["twenty_round_sha256"] == draws.hexdigest()
        assert set(row["methods"]) == {"fresh", "committed"} | set(rules(case.world))
        for method in row["methods"].values():
            assert sum(method["counts"].values()) == REPS
        for label, pair in row["v8_paired"].items():
            v8 = row["methods"]["v8"]["counts"][case.target]
            other = row["methods"][label]["counts"][case.target]
            assert pair["wins"] - pair["losses"] == v8 - other
    for label, group in doc["groups"].items():
        rows = [r for r in doc["cells"] if r["group"] == label]
        assert group["paths"] == len(rows) * REPS
        for name, method in group["methods"].items():
            for verdict, count in method["counts"].items():
                assert count == sum(r["methods"][name]["counts"][verdict] for r in rows)
            costs = sum(r["methods"][name]["mean_launches"] for r in rows)
            assert method["mean_launches"] == pytest.approx(costs / len(rows))


@pytest.mark.skipif(not (ARCHIVE.is_dir() and EXTERNAL.is_dir()), reason="optional dev archives")
def test_every_archived_draw_and_both_comparator_answers_match() -> None:
    rows = read(RESULTS)["cells"]
    verify_archive(rows, ARCHIVE, EXTERNAL)
    rows[0]["paired_prefix_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="mismatch"):
        verify_archive(rows, ARCHIVE, EXTERNAL)
