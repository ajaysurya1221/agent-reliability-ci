"""Arithmetic and failure handling of the development summary reader."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

import pytest

from bench.frontier import report, study
from bench.night_eval_stats import Row


def fake(name: str, index: int = 0, streams: int = 2) -> Row:
    """One mock chronology per bank. The first bank wins on just one stream."""
    np = pytest.importorskip("numpy")
    grid, reps, banks = study.roster(name)
    width = len(grid) // banks
    panels = []
    for j in range(banks):
        cells = grid[width * j : width * (j + 1)] * reps
        arm = np.ones((streams, len(cells)), dtype=np.uint8)
        order = np.broadcast_to(np.arange(len(cells)), arm.shape)
        arms = {k: (arm * (20 if k == "K10" else 5), arm.copy()) for k in study.METHODS}
        if j == 0:
            arms["hybrid"][1][0, :] = [1 + (c.get("target") or 0) for c in cells]
        with patch.object(study, "replay", return_value=(arms, arm * 0, arm * 0)):
            panels.append(study.block(name, cells, None, order))
    return dict(
        streams=streams,
        banks=banks,
        tape_sha256=sha256(f"{index}/{name}".encode()).hexdigest(),
        panels=panels,
    )


def doc(*sections: str, index: int = 0, streams: int = 2) -> Row:
    return dict(
        stage="development",
        qualified=False,
        index=index,
        policy=study.online.CANDIDATE._asdict(),
        studies={k: fake(k, index, streams) for k in sections},
    )


def save(tmp: Path, data: Row, name: str = "study.json") -> Path:
    path = tmp / name
    path.write_text(json.dumps(data), encoding="ascii")
    return path


def test_equal_weight_and_stream_level_errors(tmp_path: Path) -> None:
    saved = save(tmp_path, doc(*study.SECTIONS))
    review = report.summarize([saved])
    assert review["stage"] == "development only" and review["qualified"] is False
    assert not review["missing"] and not review["failures"]
    results = review["sections"]
    for section, banks in (("single", 8), ("homogeneous", 24)):
        row = results[section]
        assert row["independent_streams"] == 2 * banks
        all_scores = row["scores"]["all"]["methods"]
        assert all_scores["hybrid"]["pct"] == round(50 / banks, 6)
        assert all_scores["pr95"]["paired_se_pp"] == round(50 / banks, 6)
        assert all_scores["K10"]["gap_pp"] == round(50 / banks, 6)
        assert row["scores"]["q3"]["independent_streams"] == 16
        assert row["scores"]["B200m2q5"]["methods"]["hybrid"]["correct"] == 0
    assert results["outside"]["campaigns"] == 472
    assert results["outside"]["scores"]["all"]["methods"]["hybrid"]["count"] == 48
    assert results["boundary"]["scores"] == {}


@pytest.mark.parametrize("bad", ("policy", "duplicate", "tape", "index"))
def test_no_incompatible_pools(tmp_path: Path, bad: str) -> None:
    a = doc("mixed")
    b = doc("mixed", index=2)
    if bad == "policy":
        b["policy"]["price"] += 1
    elif bad == "duplicate":
        b["index"] = a["index"]
    elif bad == "tape":
        b["studies"]["mixed"]["tape_sha256"] = a["studies"]["mixed"]["tape_sha256"]
    else:
        b["index"] = True
    with pytest.raises(ValueError):
        report.summarize([save(tmp_path, a), save(tmp_path, b, "b.json")])


def test_point_thresholds_use_unrounded_counts(tmp_path: Path) -> None:
    info = report.summarize([save(tmp_path, doc(*report.REQUIRED))])["sections"]
    q3 = info["mixed"]["scores"]["q3"]["methods"]["pr95"]
    q5 = info["mixed"]["scores"]["B200m2q5"]["methods"]["apex"]
    q3.update(count=100, paired_sum=1)
    q5.update(count=100, paired_sum=-1)
    assert report.point_failures(info) == []
    q3.update(count=100_000_001, paired_sum=1_000_000)
    q5.update(count=99, paired_sum=-1)
    info["single"]["scores"]["all"]["methods"]["released"]["paired_sum"] = 0
    info["transition"]["scores"]["all"]["methods"]["pr95"]["paired_sum"] = -2
    assert report.point_failures(info) == [
        "single/all vs released requires > 0 pp",
        "mixed/q3 vs pr95 requires >= 1 pp",
        "mixed/B200m2q5 vs apex requires >= -1 pp",
        "transition/all vs pr95 requires >= -1 pp",
    ]


def test_invalid_evidence_and_no_release(tmp_path: Path) -> None:
    raw = doc("single")
    block = raw["studies"]["single"]
    one = block["panels"][0]
    cases = [
        (raw, "qualified", True),
        (raw, "stage", "confirmation"),
        (block, "banks", 1),
        (block, "streams", 1),
        (block, "panels", list(reversed(block["panels"]))),
        (one["positions"][0], "exposures", 0),
        (one["positions"][0]["counts"], "K10", [5760, 1, 0, 0]),
        (one["scores"]["all"]["pr95"], "paired_squares", 0),
        (one["scores"]["q3"]["pr95"], "pct", True),
        (one["accounts"]["pr95"], "window", 61),
    ]
    for obj, key, bad in cases:
        with patch.dict(obj, {key: bad}), pytest.raises(ValueError):
            report.summarize([save(tmp_path, raw)])
    path = save(tmp_path, raw)
    path.write_text('{"stage":"development","stage":"development"}', encoding="ascii")
    with pytest.raises(ValueError, match="duplicate JSON"):
        report.summarize([path])


def test_multiple_indices_and_incomplete_cli(tmp_path: Path) -> None:
    a = save(tmp_path, doc("mixed", streams=2))
    b = save(tmp_path, doc("mixed", index=2, streams=4), "b.json")
    result = report.summarize([a, b])
    assert result == report.summarize([b, a])
    assert result["sections"]["mixed"]["scores"]["q3"]["methods"]["pr95"]["gap_pp"] == 33.333333
    destination = tmp_path / "new.json"
    with patch("sys.argv", ["report", str(a), str(b), "--output", str(destination)]):
        assert report.main() == 4
        assert json.loads(destination.read_bytes()) == result
        assert report.main() == 3
