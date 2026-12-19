"""The redacted research record cannot authorize live activity or imply outside review."""

from __future__ import annotations

import json

import pytest

from research.audit.integrity import CONTROLS, make_record, parse_record, validate_record

PLAN = "a" * 64
LOG = "b" * 64
OK = dict.fromkeys(CONTROLS, "verified")


def example() -> dict[str, object]:
    return make_record(plan_sha256=PLAN, log_sha256=LOG, controls=OK, signal="detected")


def test_record_is_deterministic_and_does_not_keep_mutable_inputs() -> None:
    states = dict(reversed(OK.items()))
    record = make_record(plan_sha256=PLAN, log_sha256=LOG, controls=states, signal="detected")
    states["grading"] = "deviation"
    assert record == example()
    assert (
        record["record_sha256"]
        == "454ad9c1cccb877617c8065b9268cf7daac6d01937add9a4009597c062448eb4"
    )
    assert record["schema"] == "arci.audit.integrity/v1" and record["scope"] == "synthetic"
    assert record["structural_status"] == "verified"
    assert record["qualified"] is False and record["live_authorized"] is False
    for key in ("signature", "authorship", "external_verification"):
        assert record[key] == "unavailable"
    for signal in ("not_detected", "detected", "unavailable"):
        item = make_record(plan_sha256=PLAN, log_sha256=LOG, controls=OK, signal=signal)
        for raw in (json.dumps(item), json.dumps(item, sort_keys=True, indent=2).encode()):
            assert parse_record(raw, plan_sha256=PLAN, log_sha256=LOG) == item


def test_suppress_signal_under_deviation_or_missing_control() -> None:
    for field in CONTROLS:
        for state in ("deviation", "unavailable"):
            controls = {**OK, field: state}
            for signal in ("detected", "not_detected"):
                with pytest.raises(ValueError):
                    make_record(plan_sha256=PLAN, log_sha256=LOG, controls=controls, signal=signal)
            item = make_record(
                plan_sha256=PLAN, log_sha256=LOG, controls=controls, signal="unavailable"
            )
            assert item["structural_status"] == state
    controls = {**OK, "timing": "unavailable", "order": "deviation"}
    item = make_record(plan_sha256=PLAN, log_sha256=LOG, controls=controls, signal="unavailable")
    assert item["structural_status"] == "deviation"


def test_reject_wrong_pins_edits_extras_and_free_text() -> None:
    for a, b in (
        (PLAN, PLAN),
        (LOG, LOG),
        (PLAN.upper(), LOG),
        (PLAN, LOG + "\n"),
        ("z" * 64, LOG),
    ):
        with pytest.raises(ValueError):
            validate_record(example(), plan_sha256=a, log_sha256=b)
    for field in example():
        changed = example()
        del changed[field]
        with pytest.raises(ValueError):
            validate_record(changed, plan_sha256=PLAN, log_sha256=LOG)
    for update in (
        {"signal": "not_detected"},
        {"signal": "private note"},
        {"controls": {**OK, "memo": "note"}},
        {"unknown": "yes"},
        {"live_authorized": 0},
        {"qualified": 0.0},
        {"signature": "available"},
        {"controls": {**OK, "timing": "unknown"}},
        {"controls": {"order": "verified"}},
        {"record_sha256": LOG},
        {"scope": "live"},
        {"structural_status": "unavailable"},
    ):
        with pytest.raises(ValueError):
            validate_record({**example(), **update}, plan_sha256=PLAN, log_sha256=LOG)


def test_strict_nested_json() -> None:
    raw = json.dumps(example())
    for malformed in (
        b"\xff",
        "null",
        "[]",
        raw + "{}",
        raw.replace("{", '{"qualified": false,', 1),
        raw.replace('"grading":', '"grading": "verified", "grading":'),
    ):
        with pytest.raises(ValueError):
            parse_record(malformed, plan_sha256=PLAN, log_sha256=LOG)
