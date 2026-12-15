"""Cheap receipt audit. NumPy path checks run only in the validator environment."""

import json
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path

import pytest

from bench import paired_incident as study
from bench.sparse_arrays import DESIGNS

RECEIPT = Path(study.__file__).with_name("paired_incident_results.json")


def test_complete_label_reproduction() -> None:
    report = json.loads(RECEIPT.read_bytes())
    designs: dict[str, study.Cells] = report["designs"]
    assert study.research_digest(designs) == report["reference_subset_sha256"] == study.EXPECTED
    assert report["version"] == study.VERSION
    assert report["history_sha256"] == study.DIGEST
    assert set(designs) == {d.name for d in DESIGNS}
    counts = study.scenarios()
    assert sum(counts.values()) == 212_000
    excess = 0
    for name, cells in designs.items():
        assert cells.keys() == counts.keys()
        for method in ("sparse", "agentstats"):
            assert report["audits"][name][method] >= len(counts)
        for key, methods in cells.items():
            assert set(methods) == {"sparse", "veto", "agentstats"}
            n = counts[key]
            for row in methods.values():
                assert row["n"] == n
                assert row["PASS"] >= 0 and row["BLOCK"] >= 0
                assert row["PASS"] + row["BLOCK"] <= n
            assert methods["agentstats"]["launch_sum"] == 20 * n
            bare, guarded = methods["sparse"], methods["veto"]
            assert guarded["PASS"] <= bare["PASS"]
            assert guarded["BLOCK"] == bare["BLOCK"]
            assert guarded["launch_sum"] == bare["launch_sum"]
            if key.startswith(("B1_", "B2_", "B3_")) and key.endswith(("unchanged", "loss_2m")):
                excess += bare["launch_sum"] > 20 * n
    assert excess == 12


@pytest.mark.skipif(find_spec("numpy") is None, reason="requires isolated validator environment")
def test_collapse_observes_the_stopped_prefix_and_strict_threshold() -> None:
    np = import_module("numpy")
    # 75% historical reference. Equality at 50/100 is fine, 49/100 is a veto.
    old = np.zeros((4, 3, 100), bool)
    old[:, :, :50] = True
    old[0, 1, 49] = False
    old[1:, 0, 49] = False
    guarded = study.veto(old, np.array([1, 1, -1, 0]), np.array([3, 7, 5, 3]), 64 * 75)
    assert guarded.tolist() == [1, 0, -1, 0]


@pytest.mark.skipif(find_spec("numpy") is None, reason="requires isolated validator environment")
def test_arm_and_task_coins_share_different_exposures() -> None:
    np = import_module("numpy")
    design = DESIGNS[0]
    rng = np.random.Generator(np.random.PCG64(study.seed(design)))
    u = study.draws(rng, design.tasks, size=1)
    for value in u.values():
        value.fill(0.0)
    u["S"][:, :, ::2] = 1.0
    table = np.ones((64, design.tasks), bool)

    def generate(name: str):
        return study.labels(name + "|unchanged", u, table, table.mean(0), float(design.margin))

    a, b = generate("A2_cur_randblock")
    assert a.all() and not b.any()
    a, b = generate("B3_rnd_slot2_coin")
    assert (a ^ b).all() and a.sum() == b.sum()
    a, b = generate("B4_rnd_window_outage")
    assert not a.any() and not b.any()
