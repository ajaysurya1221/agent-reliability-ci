"""Receipt and stream integrity for the exploratory paired incident benchmark."""

from hashlib import sha256
from importlib import import_module
from importlib.util import find_spec

import pytest

from bench import paired_incident as original
from bench import v8_compare as v8
from bench import v8_incidents as study
from bench.sparse_arrays import DESIGNS
from bench.tuned.archive import dump, read
from bench.tuned_history import COMMIT, DIGEST


def test_lock_audits_and_complete_grid() -> None:
    report = read(study.ROOT / "v8_incidents_results.json")
    archive = study.reference_archive()
    assert report["version"] == study.VERSION
    assert report["history_commit"] == COMMIT and report["history_sha256"] == DIGEST
    assert report["reference_archive_sha256"] == sha256(dump(archive)).hexdigest()
    assert report["reference_subset_sha256"] == original.EXPECTED
    assert report["v7_lock_sha256"] == study.v7.REGISTRATION
    assert report["v8_lock_sha256"] == v8.identity(study.LOCK)
    assert report["spent_microusd"] == 0 and report["simulated_paths"] == 1_696_000
    assert report["scoring_batch"] == study.BATCH and report["original_batch"] == original.BATCH
    assert study.summarize(report["designs"], archive) == report["pooled"]
    scenarios = original.scenarios()
    assert len(scenarios) == 32 and sum(scenarios.values()) == 212_000
    checks = sum(scenarios.values()) // study.BATCH
    for d in DESIGNS:
        trace = report["audits"][d.name]
        assert trace["v7"] >= checks and trace["v8"] >= checks
        assert trace["agentstats"] == len(scenarios)
    for key, methods in report["pooled"].items():
        assert all(row["n"] == 8 * scenarios[key] for row in methods.values())
        assert methods["agentstats"]["mean_launches"] == 20


@pytest.mark.parametrize("fault", ["omit", "K10", "veto", "mean", "counts"])
def test_receipt_checks_refuse_corruption(fault: str) -> None:
    designs = read(study.ROOT / "v8_incidents_results.json")["designs"]
    first = designs[DESIGNS[0].name]
    cell = first["clean|unchanged"]
    if fault == "omit":
        del first["B1_rnd_window|boundary"]
    elif fault == "K10":
        cell["agentstats"]["PASS"] -= 1
    elif fault == "veto":
        cell["v8_veto"]["BLOCK"] += 1
        study.finish(cell["v8_veto"])
    elif fault == "mean":
        cell["v8"]["mean_launches"] = 0
    else:
        cell["v7"]["above20"] = 4001
    with pytest.raises(ValueError):
        study.summarize(designs, study.reference_archive())


@pytest.mark.skipif(find_spec("numpy") is None, reason="requires isolated validator environment")
def test_grouped_random_stream_matches_original() -> None:
    np = import_module("numpy")
    d = DESIGNS[0]
    rng = np.random.Generator(np.random.PCG64(original.seed(d)))
    groups = study.batches(d)
    for number in (0, 1):
        start, data = next(groups)
        assert start == number * study.BATCH
        for first in range(0, study.BATCH, original.BATCH):
            expected = original.draws(rng, d.tasks)
            for name, array in expected.items():
                assert np.array_equal(array, data[name][first : first + original.BATCH])
