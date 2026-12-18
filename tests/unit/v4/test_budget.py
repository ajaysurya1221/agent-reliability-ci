"""Offline synthetic bookkeeping checks. No provider access or qualification evidence."""

from __future__ import annotations

import json
from itertools import product
from pathlib import Path

import pytest

from bench.v4 import budget


def _config(**changes: object) -> budget.Config:
    data: dict[str, object] = {
        "profile": "compact",
        "openai_available": 37_000_000,
        "prior_spend": 0,
        "input_per_million": 125_000,
        "output_per_million": 500_000,
        "fixed_fees": 0,
        "per_request_fee": 0,
        "tax_bps": 0,
        "evidence_sha256": "c" * 64,
    }
    return budget.Config.model_validate({**data, **changes})


@pytest.mark.parametrize(
    ("profile", "gen", "natural", "ceiling"),
    [("compact", 56, 76, 36_348_480), ("standard", 72, 96, 46_318_080)],
)
def test_reserve_uses_full_ledger_and_both_comparators(
    profile: str, gen: int, natural: int, ceiling: int
) -> None:
    config = _config(profile=profile)
    result = budget.quote(config)
    assert result["costs"] == {
        "local_controls": 0,
        "generated": 320_000 * gen,
        "natural_arci": 98_400 * natural,
        "natural_k10": 48_000 * natural,
        "natural_reference": 96_000 * natural,
        "preflight": 80 * natural,
    }
    assert result["reserved"] == ceiling
    assert result["passed"] is (profile == "compact")
    assert result["openai_shortfall"] == max(0, ceiling - 37_000_000)
    assert all(result[k] is False for k in ("qualified", "live_authorized", "dispatch_authorized"))
    assert budget.quote(config) == result


def test_fee_rounding_global_limit_and_reserved_balance() -> None:
    # Fractional micro-dollar upward on every request. Tax rounded up on the invoice.
    q = budget.quote(_config(input_per_million=125_001, per_request_fee=1, fixed_fees=1, tax_bps=1))
    subtotal = 36_348_480 + 2 * 562_480 + 1
    assert q["tax"] == 3_748 and q["reserved"] == subtotal + 3_748
    assert q["passed"] is False
    assert budget.quote(_config(openai_available=36_348_479))["openai_shortfall"] == 1
    assert budget.quote(_config(openai_available=36_348_480))["passed"] is True
    assert budget.quote(_config(prior_spend=50_000_000 - 36_348_480))["passed"] is True
    blocked = budget.quote(_config(openai_available=80_000_000, prior_spend=13_651_521))
    assert blocked["over_cap"] == 1 and blocked["openai_shortfall"] == 0
    assert blocked["passed"] is False
    assert budget.quote(_config(profile="standard", openai_available=50_000_000))["passed"]


@pytest.mark.parametrize(
    "changes",
    [
        {"profile": "cheaper"},
        {"anthropic_available": 10**9},
        {"daily_free_tokens": 10**9},
        {"tax_bps": -1},
        {"per_request_fee": False},
        {"input_per_million": 124_999},
        {"output_per_million": 499_999},
        {"prior_spend": 0.0},
        {"live_authorized": True},
    ],
)
def test_malformed_or_weakened_quote_is_invalid(changes: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        _config(**changes)


def _rows() -> list[dict[str, object]]:
    cases = product(
        ("aa", "exact", "severe"),
        ("tools", "extract", "repository", "planning"),
        (100, 200),
        (2, 3),
    )
    verdicts = {"aa": "PASS", "exact": "INCONCLUSIVE", "severe": "BLOCK"}
    return [
        dict(
            kind=kind,
            family=family,
            n=n,
            points=m,
            verdict=verdicts[kind],
            campaign_sha256=f"{i:064x}",
            receipt_sha256=f"{i + 48:064x}",
            missing_outcomes=0,
            infra_errors=0,
        )
        for i, (kind, family, n, m) in enumerate(cases)
    ]


def _audit(rows: list[dict[str, object]]) -> dict[str, object]:
    return budget.controls(
        budget.Panel.model_validate(dict(registration_sha256="f" * 64, rows=rows))
    )


@pytest.mark.parametrize("start,wrong", [(0, "BLOCK"), (16, "PASS"), (16, "BLOCK"), (32, "PASS")])
def test_at_most_two_wrong_per_class(start: int, wrong: str) -> None:
    rows = _rows()
    rows[start]["verdict"] = rows[start + 1]["verdict"] = wrong
    assert _audit(rows)["passed"]
    rows[start + 2]["verdict"] = wrong
    assert _audit(rows)["passed"] is False


def test_at_most_four_wrong_total() -> None:
    rows = _rows()
    rows[0]["verdict"] = rows[16]["verdict"] = "BLOCK"
    rows[17]["verdict"] = rows[32]["verdict"] = "PASS"
    assert _audit(rows)["passed"]
    rows[1]["verdict"] = "BLOCK"
    result = _audit(rows)
    assert result["wrong"] == {"aa": 2, "exact": 2, "severe": 1}
    assert result["passed"] is False


@pytest.mark.parametrize("start", [0, 32])
def test_usefulness_is_required_for_each_direction(start: int) -> None:
    rows = _rows()
    for row in rows[start : start + 8]:
        row["verdict"] = "INCONCLUSIVE"
    assert _audit(rows)["passed"]
    rows[start + 8]["verdict"] = "INCONCLUSIVE"
    assert _audit(rows)["passed"] is False


@pytest.mark.parametrize(
    "field,value", [("missing_outcomes", 1), ("infra_errors", 1), ("verdict", "ERROR")]
)
def test_incomplete_and_failed_campaigns_count_as_misses(field: str, value: object) -> None:
    rows = _rows()
    rows[20][field] = value
    assert _audit(rows)["passed"] is False


@pytest.mark.parametrize("field", ["campaign_sha256", "receipt_sha256", "points"])
def test_duplicate_or_incomplete_evidence(field: str) -> None:
    rows = _rows()
    rows[0][field] = rows[1][field]
    with pytest.raises(ValueError):
        _audit(rows)
    with pytest.raises(ValueError):
        _audit(rows[1:])


def test_json_cli_and_requote(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "private.json"
    path.write_text(_config().model_dump_json(), encoding="utf8")
    cmd = ["quote", str(path)]
    assert budget.main(cmd) == 0
    output = capsys.readouterr().out
    digest = json.loads(output)["sha256"]
    assert "c" * 64 not in output
    assert budget.main([*cmd, "--expect-sha256", digest]) == 0
    path.write_text(_config(evidence_sha256="a" * 64).model_dump_json(), encoding="utf8")
    assert budget.main([*cmd, "--expect-sha256", digest]) == 3
    path.write_text(_config(openai_available=0).model_dump_json(), encoding="utf8")
    assert budget.main(cmd) == 4
    path.write_text('{"profile":"secret","profile":"secret"}', encoding="utf8")
    assert budget.main(cmd) == 3 and "secret" not in capsys.readouterr().out

    data = dict(registration_sha256="f" * 64, rows=_rows())
    path.write_text(json.dumps(data), encoding="utf8")
    assert budget.main(["controls", str(path)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["passed"] and "f" * 64 not in str(result)
    assert all(result[k] is False for k in ("qualified", "live_authorized", "dispatch_authorized"))
