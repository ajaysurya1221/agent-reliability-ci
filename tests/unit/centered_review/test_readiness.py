"""No synthetic rehearsal can open a release. Canary incidents are sticky."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path

import pytest

from bench.centered_readiness import STAGES, Campaign, audit, monitor, prefix, review_ledger
from bench.tuned.archive import read
from bench.v8_release import ROOT

REGISTRATION = sha256(b"test").hexdigest()


def campaign(t: int) -> Campaign:
    return Campaign(
        id=sha256(str(t).encode()).hexdigest(),
        registration=REGISTRATION,
        stage=STAGES[max(0, t // 100 - 4)],
        n=(100, 200)[t % 2],
        points=(2, 3)[(t // 2) % 2],
        launches=19,
        adjudication=("regression", "unchanged", "mixed")[t % 3],
        loss_side=("above", "below", "boundary")[t % 3],
        verdict=("BLOCK", "PASS", "INCONCLUSIVE")[t % 3],
        previous_ledger=None,
        approval_receipt=None,
        independently_reviewed=True,
        integrity_failure=False,
        incident=False,
        contract_breach=False,
        drift=False,
    )


def reviewed() -> list[Campaign]:
    records = [campaign(t) for t in range(900)]
    for offset in range(500, 900, 100):
        approval = sha256(str(-offset).encode()).hexdigest()
        values = dict(previous_ledger=prefix(records[:offset]), approval_receipt=approval)
        for i in range(offset, offset + 100):
            records[i] = records[i].model_copy(update=values)
    return records


def test_promotion_cannot_skip_a_stage_or_hide_a_bad_record() -> None:
    records = reviewed()
    assert monitor(records[:499], REGISTRATION)["action"] == "hold"
    for end in (500, 600, 700, 800, 900):
        assert monitor(records[:end], REGISTRATION)["action"] == "independent review"
    assert monitor(records[1:501], REGISTRATION)["action"] == "suspend"
    assert monitor(records[:550], REGISTRATION)["action"] == "hold"
    with pytest.raises(ValueError):
        monitor([records[0], records[0]], REGISTRATION)
    with pytest.raises(ValueError):
        monitor(records, "stale")
    for flag in ("integrity_failure", "incident", "contract_breach", "drift"):
        stale = [records[0].model_copy(update={flag: True}), *records[1:]]
        assert monitor(stale, REGISTRATION)["action"] == "suspend"
    excess = [r.model_copy(update={"launches": 21}) if r.points == 3 else r for r in records]
    assert monitor(excess, REGISTRATION)["action"] == "suspend"


def test_review_chain_and_predeclared_cost_checks_cannot_be_bypassed() -> None:
    records = reviewed()
    for update in (
        dict(previous_ledger=None),
        dict(approval_receipt=None),
        dict(approval_receipt=records[500].approval_receipt),
    ):
        stale = records[:600] + [r.model_copy(update=update) for r in records[600:700]]
        assert monitor(stale, REGISTRATION)["action"] == "suspend"
    long = [r.model_copy(update={"launches": 21}) for r in records[:100]]
    combined = long + [r.model_copy(update={"launches": 9}) for r in records[100:500]]
    assert monitor(combined, REGISTRATION)["record"] == long[-1].id
    assert monitor(long[:1], REGISTRATION)["action"] == "hold"


def test_monitor_distinguishes_the_two_nulls_and_stops_on_errors() -> None:
    records = [campaign(t).model_copy(update={"verdict": "PASS"}) for t in range(12)]
    metrics = monitor(records, REGISTRATION)["metrics"]
    assert isinstance(metrics, dict)
    assert len(metrics["shadow"]) == 4
    for entry in metrics["shadow"].values():
        assert entry["false_pass"] == entry["pass_null"] == 2
        assert entry["false_block"] == 0 and entry["block_null"] == 2
    records[-1] = records[-1].model_copy(update={"verdict": "ERROR"})
    assert monitor(records, REGISTRATION)["action"] == "suspend"


@pytest.mark.usefixtures("archived_float_sums")
def test_research_cannot_promote_itself() -> None:
    report = audit()
    assert not report["live_authorized"] and not report["eligible_for_ci"]
    assert report["decision"] == "research only" and report["pending"]
    assert report == read(ROOT / "centered_readiness.json")


def test_ledger_requires_an_external_digest(tmp_path: Path) -> None:
    path = tmp_path / "private.jsonl"
    raw = campaign(0).model_dump_json().encode() + b"\n"
    path.write_bytes(raw)
    pin = sha256(raw).hexdigest()
    assert review_ledger(path, pin, REGISTRATION)["action"] == "hold"
    path.write_bytes(raw + campaign(1).model_dump_json().encode())
    with pytest.raises(ValueError, match="ledger"):
        review_ledger(path, pin, REGISTRATION)
