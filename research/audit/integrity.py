"""Redacted synthetic rehearsal record. Its checksum cannot authenticate a producer."""

from __future__ import annotations

import hashlib
import json
import re

CONTROLS: tuple[str, ...] = (
    "inventory",
    "order",
    "versions",
    "isolation",
    "timing",
    "retries",
    "grading",
)
STATES = ("verified", "deviation", "unavailable")
SIGNALS = ("detected", "not_detected", "unavailable")


def _controls(value: object) -> dict[str, str]:
    if type(value) is not dict or set(value) != set(CONTROLS):
        raise ValueError("Expected exactly seven structural controls")
    result: dict[str, str] = {}
    for key in CONTROLS:
        status = value[key]
        if type(status) is not str or status not in STATES:
            raise ValueError("Invalid structural control status")
        result[key] = status
    return result


def make_record(
    *, plan_sha256: str, log_sha256: str, controls: dict[str, str], signal: str
) -> dict[str, object]:
    """Bind independent input digests to a closed set of synthetic statuses."""
    for digest in (plan_sha256, log_sha256):
        if type(digest) is not str or not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError("Expected lowercase SHA-256")
    checked = _controls(controls)
    if type(signal) is not str or signal not in SIGNALS:
        raise ValueError("Invalid statistical signal")
    status = "verified"
    if "deviation" in checked.values():
        status = "deviation"
    elif "unavailable" in checked.values():
        status = "unavailable"
    if status != "verified" and signal != "unavailable":
        raise ValueError("A statistical signal requires all controls verified")
    data: dict[str, object] = {
        "schema": "arci.audit.integrity/v1",
        "scope": "synthetic",
        "plan_sha256": plan_sha256,
        "log_sha256": log_sha256,
        "controls": checked,
        "structural_status": status,
        "signal": signal,
        "external_verification": "unavailable",
        "authorship": "unavailable",
        "signature": "unavailable",
        "live_authorized": False,
        "qualified": False,
    }
    payload = json.dumps(data, sort_keys=True, separators=(",", ":")).encode("utf8")
    data["record_sha256"] = hashlib.sha256(payload).hexdigest()
    return data


def validate_record(record: object, *, plan_sha256: str, log_sha256: str) -> dict[str, object]:
    """Rebuild against externally supplied plan and log hashes, never self-declared pins."""
    if type(record) is not dict or type(signal := record.get("signal")) is not str:
        raise ValueError("Invalid synthetic record")
    expected = make_record(
        plan_sha256=plan_sha256,
        log_sha256=log_sha256,
        controls=_controls(record.get("controls")),
        signal=signal,
    )
    # Dict equality alone would admit 0 in place of False.
    if (
        record != expected
        or record["qualified"] is not False
        or record["live_authorized"] is not False
    ):
        raise ValueError("Synthetic record or digest mismatch")
    return expected


def _unique(items: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("Duplicate field")
    return result


def parse_record(raw: str | bytes, *, plan_sha256: str, log_sha256: str) -> dict[str, object]:
    """Decode UTF-8 JSON. Reject duplicate names at any nesting depth."""
    try:
        data = json.loads(
            raw.decode("utf8") if isinstance(raw, bytes) else raw, object_pairs_hook=_unique
        )
    except (ValueError, TypeError, RecursionError):
        raise ValueError("Invalid or duplicate JSON fields") from None
    return validate_record(data, plan_sha256=plan_sha256, log_sha256=log_sha256)
