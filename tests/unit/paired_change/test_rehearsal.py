"""An inspector can recompute every public, synthetic A/A fixture total."""

import json
from pathlib import Path

import pytest

from bench.paired_rehearsal import classify, run


def test_offline_aa_receipt() -> None:
    archive = Path(__file__).parents[3] / "bench" / "paired_rehearsal_results.json"
    receipt = run()
    assert receipt == json.loads(archive.read_bytes())
    assert receipt["task_runs"] == receipt["raw_correct"] == 32_804
    assert receipt["spent_microusd"] == receipt["missing"] == 0
    assert len(receipt["rounds"]) == 41
    clean = receipt["rounds"][0]
    assert clean["baseline_minus_candidate_pp"] == {"blocked": 0, "paired": 0}
    assert receipt["mean_absolute_imbalance_change_pp"] < 0
    with pytest.raises(ValueError, match="unexpected"):
        classify("not a valid fixture")
