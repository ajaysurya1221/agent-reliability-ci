"""Aggregate-only validation of historical changes without the optional validator."""

import json
from typing import Any

import pytest

from arci.change_tuned import build_rule
from bench.real_changes import (
    CHANGE_DIGEST,
    CHANGES,
    OUTPUT,
    arci_replay,
    candidate,
    describe,
    paired,
    replay,
    verify_candidates,
)
from bench.tuned.competitor import Gate
from bench.tuned.worlds import Round, Sample, Scenario
from bench.tuned_history import LABELS, History


def test_align_candidate_and_keep_errored_rows() -> None:
    a = b'{"task_id":"a","outcome":"pass"}\n'
    b = b'{"task_id":"b","outcome":"error"}\n'
    assert candidate(b + a, ["a", "b"]) == "1?"
    for invalid in (b, a + a, a + b.replace(b"error", b"other"), a + b.replace(b'"b"', b'"c"')):
        with pytest.raises(ValueError):
            candidate(invalid, ["a", "b"])
    with pytest.raises(ValueError, match="digest"):
        verify_candidates({"a": a})


def test_use_first_baseline_and_verify_each_round() -> None:
    blobs: dict[str, bytes] = {}
    baseline = History(["a"], [Round("1", "0")] * len(LABELS))
    for label in LABELS:
        meta = dict(
            config="an-agent-bare",
            round=label,
            task="agent_suite",
            returncode=0,
            timed_out=False,
            inspect_status="success",
            errors=1,
            void_tasks=1,
            rows=1,
            expected_tasks=1,
            dataset_samples=1,
            returned_models=["example"],
        )
        prefix = f"data/{label}/an-agent-bare"
        blobs[prefix + ".meta.json"] = json.dumps(meta).encode()
        blobs[prefix + ".jsonl"] = b'{"task_id":"a","outcome":"error"}\n'
    h = paired(baseline, blobs, "an-agent-bare", "test/example")
    assert h.rounds == [Round("1", "?")] * 32
    blobs["data/round-01/an-agent-bare.jsonl"] = b'{"task_id":"a","outcome":"fail"}\n'
    with pytest.raises(ValueError, match="metadata"):
        paired(baseline, blobs, "an-agent-bare", "test/example")


def test_recurrence_needs_the_same_direction_in_both_halves() -> None:
    # Third task loses eight times in each half. The fourth loses 16 times
    # in the first half only, and the fifth switches direction.
    rows = [
        Round("1011" + str(int(i < 16)), "01" + str(int(i % 16 >= 8)) + str(int(i >= 16)) * 2)
        for i in range(32)
    ]
    summary = describe(rows)
    assert summary["always_loss_tasks"] == summary["always_gain_tasks"] == 1
    assert summary["repeated_loss_tasks"] == 2 and summary["repeated_gain_tasks"] == 1
    assert summary["observed_loss_points"] == 20
    assert summary["loss_points_bounds"] == [20, 20]


def test_missing_labels_bound_the_loss_by_observed_baseline() -> None:
    summary = describe([Round("11", "?0"), Round("00", "?0")])
    assert summary["candidate_errors"] == 2
    assert summary["observed_loss_points"] == 50
    assert summary["loss_points_bounds"] == [0, 50]
    assert describe([Round("1", "?"), Round("1", "?")])["observed_loss_points"] is None
    with pytest.raises(ValueError):
        describe([Round("?", "1")] * 32)


class OneLook(Gate):
    """No optional package needed for this chronology check."""

    def __init__(self) -> None:
        self.calls = 0

    def evaluate(
        self, s: Scenario, sample: Sample, *, full: bool = False, followups: bool = False
    ) -> dict[str, tuple[str, int]]:
        self.calls += 1
        assert full and not followups and s.cap == 10
        assert sample.rounds == (Round("1" * 100, "0" * 100),) * 10
        assert not sample.committed
        return {"fresh": ("BLOCK", 10)}


def test_no_padding_and_one_fixed_look_against_registered_replays() -> None:
    gate = OneLook()
    loss, gain = Round("1" * 100, "0" * 100), Round("0" * 100, "1" * 100)
    source = History([str(i) for i in range(100)], [loss] * 10 + [gain] * 22)
    with pytest.raises(ValueError, match="unsupported"):
        replay(source.subset(96), 2, gate)
    result: dict[str, Any] = replay(source, 2, gate)
    assert gate.calls == 1 and result["K10"]["launches"] == 20
    assert result["first_10"]["observed_loss_points"] == 100
    assert result["first_20"]["observed_loss_points"] == 0
    for method in ("centered", "sparse"):
        assert result[method]["launches"] == 3 and result[method]["verdict"] == "BLOCK"
        rows = [Round("1" * 100, "?" * 11 + "1" * 89)] * 20
        assert arci_replay(rows, 2, centered=method == "centered")["verdict"] == "ERROR"


def test_receipt_contains_only_aggregate_evidence() -> None:
    text = OUTPUT.read_text()
    receipt = json.loads(text)
    for key in ("task_id", "returned_models", "command", "input_tokens", "messages"):
        assert f'"{key}"' not in text
    assert receipt["source"]["change_manifest_sha256"] == CHANGE_DIGEST
    assert receipt["source"]["change_blobs"] == 448 and receipt["source"]["rounds"] == LABELS
    assert tuple(receipt["changes"]) == CHANGES
    for name, cell in receipt["changes"].items():
        all_pairs = cell["all"]
        assert all_pairs["rounds"] == 32 and all_pairs["candidate_errors"] == int(
            name == "oa-agent-effort"
        )
        assert (
            sum(all_pairs[k] for k in ("losses", "gains", "ties", "candidate_errors"))
            == all_pairs["pairs"]
        )
        if "-agent-" in name:
            assert all_pairs["tasks"] == 96 and cell["replays"] == []
            continue
        assert all_pairs["tasks"] == 500
        assert [(r["tasks"], r["margin_points"]) for r in cell["replays"]] == [
            (100, 2),
            (100, 3),
            (200, 2),
            (200, 3),
        ]
        for row in cell["replays"]:
            for key in ("centered", "sparse"):
                assert row[key]["launches"] == 1 + 2 * row[key]["rounds"] <= 41
                registered = build_rule(
                    "history",
                    list(map(str, range(row["tasks"]))),
                    20,
                    margin=f".0{row['margin_points']}",
                    centered=key == "centered",
                    sparse=key == "sparse",
                )
                assert row[key]["stake"] == registered.stake
            assert row["K10"]["launches"] == 20 and row["K10"]["rounds"] == 10
