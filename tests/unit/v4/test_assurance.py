"""Development projections, immutable scope and malformed evidence."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path

import pytest

from bench import ledger_study
from bench.frontier.selection import read
from bench.night_eval_stats import Row
from bench.v4 import archived, assurance, rehearsal

DEV = Path(__file__).resolve().parents[3] / "bench/v4/dev"


def primary() -> list[Row]:
    return [read(DEV / f"{k}-78002.json") for k in assurance.PRIMARY]


def test_recompute_forecasts() -> None:
    observed = assurance.assess(primary())
    archived = read(DEV / "assurance-78002.json")
    assert (
        observed["selected"] is None
        and not observed["qualified"]
        and not observed["live_authorized"]
    )
    assert len(archived["forecasts"]) == 15
    for name, v in observed["forecasts"].items():
        ref = archived["forecasts"][name]
        assert v["mean_primary_percent"] == ref["mean_primary_percent"]
        assert v["approximate_union_floor"] == pytest.approx(
            ref["approximate_union_floor"], abs=1e-12, rel=0
        )
        for k, row in v["checks"].items():
            assert row == pytest.approx(ref["checks"][k], abs=1e-12, rel=0)
    assert not observed["forecasts"]["reference-5"]["partial_screen_only"]
    assert observed["forecasts"]["bellman-5"]["partial_screen_only"]


def test_reject_duplicated_missing_and_promoted_panels() -> None:
    docs = primary()
    for malformed in [docs[:-1], [*docs, docs[-1]], [docs[2], docs[2], docs[0]]]:
        with pytest.raises(ValueError):
            assurance.assess(malformed)
    dup = deepcopy(docs)
    dup[1]["panels"][7] = dup[1]["panels"][0]
    with pytest.raises(ValueError):
        assurance.assess(dup)
    for field, value in [
        ("qualified", True),
        ("live_authorized", True),
        ("index", 0),
        ("stage", "qualification"),
        ("domain", "holdout"),
    ]:
        with pytest.raises(ValueError):
            assurance.assess([{**docs[0], field: value}, *docs[1:]])


@pytest.mark.parametrize(
    "field", ["launches", "maximum", "prefix", "window", "n", "paired", "correct"]
)
def test_reject_changed_launch_and_paired_counts(field: str) -> None:
    docs = primary()
    arm = docs[0]["panels"][0]["bellman-5"]
    group = arm["groups"]["q3"]
    if field == "paired":
        group["paired"]["pr95"][1] = 0
    elif field == "correct":
        group[field] += 1
    else:
        arm[field] = 10**10
    with pytest.raises(ValueError):
        assurance.assess(docs)


def test_development_lock() -> None:
    lock = read(DEV / "rehearsal-plan.json")
    assert (
        ledger_study.digest(lock)
        == "c98fe62ae83c4cd8387097630ff7156d00b7add6c9cbaba486b63cc17f25ba12"
    )
    assert lock == rehearsal.plan()
    assert lock["campaigns"] == 910336
    assert lock["excluded"] == ["transport"] and "transport" not in lock["sizes"]
    assert not lock["qualified"] and not lock["live_authorized"]
    with pytest.raises(ValueError):
        rehearsal.assess({})


def test_development_receipt_and_corruption() -> None:
    doc = read(DEV / "rehearsal-result.json")
    assert (
        ledger_study.digest(doc)
        == "17a27710cc54ae3d8cb1ea60b85224cc0a74acfbd55398c2ee068325053e109a"
    )
    assert doc["selected"] is None and not doc["failures"]
    studies = doc["studies"]
    assert rehearsal.assess(studies) == doc
    row = studies["mixed"]["panels"][0]["accounts"]["hybrid"]
    row["window"] = 61
    with pytest.raises(ValueError, match="envelope"):
        rehearsal.assess(studies)
    row["window"] = 60
    studies["historical"]["tape_sha256"] = studies["mixed"]["tape_sha256"]
    with pytest.raises(ValueError, match="scope"):
        rehearsal.assess(studies)


def test_only_documented_whitespace_can_change(tmp_path: Path) -> None:
    raw = (DEV.parent / "scalar.py").read_bytes()
    target = tmp_path / "scalar.py"
    target.write_bytes(raw)
    archived.check_scalar(target, archived.RECORDED)
    for changed in (raw + b" ", raw.replace(b"len(row) != 2", b"len(row) != 3")):
        target.write_bytes(changed)
        with pytest.raises(ValueError, match="changed scalar"):
            archived.check_scalar(target, archived.RECORDED)
