"""Offline trial reserve and external control checks. Never dispatch or authorize calls.

    python -m bench.v4.budget quote PRIVATE.json [--expect-sha256 DIGEST]
    python -m bench.v4.budget controls PRIVATE.json [--expect-sha256 DIGEST]

Private quote input (illustrative balance and evidence digest, no credentials):
    {"profile":"compact","openai_available":0,"prior_spend":0,
     "input_per_million":125000,"output_per_million":500000,
     "per_request_fee":0,"fixed_fees":0,"tax_bps":0,
     "evidence_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}

All money uses integer micro-US dollars. Independently pin a fresh balance, rates,
runner, token counts including overhead and all fees in evidence_sha256. Requote
before admission and after any change. Pass the reviewed output digest back as
--expect-sha256 to reject changed inputs. A digest alone cannot attest freshness.

Private controls input has registration_sha256 and a rows array covering each
kind x family x task count x margin once. For each row provide kind (aa, exact,
severe), family (tools, extract, repository, planning), n (100 or 200), points
(2 or 3), campaign_sha256, receipt_sha256, verdict, missing_outcomes and
infra_errors (integer counts). Supply independently verified ordered receipts.
This arithmetic check cannot verify provenance, task truth or the launch audit.

Exit 3 means invalid evidence, 4 a missed gate and 0 a passed offline check only.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from collections.abc import Sequence
from itertools import product
from pathlib import Path
from typing import Annotated, Literal, get_args

from pydantic import Field

from arci.hashing import hash_record
from arci.importers import loads_json
from arci.launch_ledger import ALLOWANCE, HORIZON
from arci.schema import Model, Sha256
from bench.frontier.shadow_workload import FAMILIES, Family

LIMIT = 50_000_000
PREFLIGHT = 80
Nonnegative = Annotated[int, Field(ge=0)]
Kind = Literal["aa", "exact", "severe"]
KINDS: tuple[Kind, ...] = get_args(Kind)
CELLS = tuple(product(FAMILIES, (100, 200), (2, 3)))
CAPS = {"compact": ((256, 48), (352, 64)), "standard": ((320, 64), (448, 80))}


class Config(Model, strict=True):
    """OpenAI GPT-6 Luna standard rates with cache writes as the input floor.

    Only confirmed available OpenAI funds earmarked for this study count.
    No future free tokens, cached-input discount or cross-provider credit.
    prior_spend covers all earlier trial spending across providers.
    """

    profile: Literal["compact", "standard"]
    openai_available: Nonnegative
    prior_spend: Nonnegative
    input_per_million: int = Field(ge=125_000)
    output_per_million: int = Field(ge=500_000)
    per_request_fee: Nonnegative
    fixed_fees: Nonnegative
    tax_bps: Nonnegative
    evidence_sha256: Sha256

    def price(self, caps: tuple[int, int]) -> int:
        """One fresh request per task, rounded up, no retries or hosted tools."""
        inputs, outputs = caps
        gross = inputs * self.input_per_million + outputs * self.output_per_million
        return (gross + 999_999) // 1_000_000 + self.per_request_fee


class Control(Model, strict=True):
    kind: Kind
    family: Family
    n: Literal[100, 200]
    points: Literal[2, 3]
    campaign_sha256: Sha256
    receipt_sha256: Sha256
    verdict: Literal["PASS", "BLOCK", "INCONCLUSIVE", "ERROR"]
    missing_outcomes: Nonnegative
    infra_errors: Nonnegative


class Panel(Model, strict=True):
    registration_sha256: Sha256
    rows: list[Control] = Field(min_length=48, max_length=48)


def _result(data: Model, report: dict[str, object]) -> dict[str, object]:
    digest = hash_record(dict(inputs=data.model_dump(), report=report))
    return dict(
        **report,
        sha256=digest,
        qualified=False,
        dispatch_authorized=False,
        live_authorized=False,
    )


def quote(config: Config) -> dict[str, object]:
    """Upper bound from an empty generated ledger and worst external deadlines.

    The 64+16 stream spends at most 1,600 launches since it starts empty.
    The 16 natural jobs may borrow prior savings across the 48 local controls,
    so reserve 41 dispatches each plus separate K10 and reference requests.
    """
    generated, natural = CAPS[config.profile]
    tasks = sum(n for _, n, _ in CELLS)
    requests = {
        "local_controls": 0,
        "generated": (64 + 16) * ALLOWANCE * 200,
        "natural_arci": tasks * HORIZON,
        "natural_k10": tasks * 20,
        "natural_reference": tasks * 40,
        "preflight": PREFLIGHT,
    }
    costs = {
        name: count * config.price(generated if name == "generated" else natural)
        for name, count in requests.items()
    }
    subtotal = sum(costs.values()) + config.fixed_fees
    tax = (subtotal * config.tax_bps + 9_999) // 10_000
    total = subtotal + tax
    shortfall = max(0, total - config.openai_available)
    over_cap = max(0, config.prior_spend + total - LIMIT)
    return _result(
        config,
        dict(
            protocol="arci-v4-quote/1",
            provider="openai",
            model="gpt-6-luna",
            unit="micro_usd",
            profile=config.profile,
            generated_caps=generated,
            natural_caps=natural,
            requests=requests,
            costs=costs,
            fixed_fees=config.fixed_fees,
            tax=tax,
            reserved=total,
            openai_shortfall=shortfall,
            over_cap=over_cap,
            passed=(shortfall == 0 and over_cap == 0),
        ),
    )


def controls(panel: Panel) -> dict[str, object]:
    """Audit every controlled comparison. Either decision at the margin is wrong."""
    expected = {(kind, *cell) for kind in KINDS for cell in CELLS}
    rows = panel.rows
    if (
        {(r.kind, r.family, r.n, r.points) for r in rows} != expected
        or len({r.campaign_sha256 for r in rows}) != len(expected)
        or len({r.receipt_sha256 for r in rows}) != len(expected)
    ):
        raise ValueError("incomplete control panel or duplicate evidence")
    counts = Counter((r.kind, r.verdict) for r in rows)
    wrong = {
        "aa": counts["aa", "BLOCK"],
        "exact": counts["exact", "PASS"] + counts["exact", "BLOCK"],
        "severe": counts["severe", "PASS"],
    }
    missing = sum(r.missing_outcomes for r in rows)
    faults = sum(r.infra_errors for r in rows)
    verdicts = ("PASS", "BLOCK", "INCONCLUSIVE", "ERROR")
    passed = (
        missing == faults == 0
        and all(counts[k, "ERROR"] == 0 for k in KINDS)
        and max(wrong.values()) < 3
        and sum(wrong.values()) < 5
        and counts["aa", "PASS"] >= 8
        and counts["severe", "BLOCK"] >= 8
    )
    return _result(
        panel,
        dict(
            protocol="arci-v4-controls/1",
            outcomes={k: {v: counts[k, v] for v in verdicts} for k in KINDS},
            wrong=wrong,
            missing_outcomes=missing,
            infra_errors=faults,
            passed=passed,
        ),
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        allow_abbrev=False,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("action", choices=("quote", "controls"))
    parser.add_argument("private", type=Path)
    parser.add_argument("--expect-sha256")
    args = parser.parse_args(argv)
    try:
        data = loads_json(args.private.read_text(encoding="utf8"))
        result = (
            quote(Config.model_validate(data, strict=True))
            if args.action == "quote"
            else controls(Panel.model_validate(data, strict=True))
        )
        if args.expect_sha256 is not None and result["sha256"] != args.expect_sha256:
            raise ValueError("changed evidence")
        print(json.dumps(result, allow_nan=False, sort_keys=True))
        return 0 if result["passed"] else 4
    except (OSError, ValueError, TypeError, ArithmeticError, RecursionError):
        # Pydantic errors can expose raw private evidence.
        print('{"error":"invalid or changed evidence","live_authorized":false}')
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
