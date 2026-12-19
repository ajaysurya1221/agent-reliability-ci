"""Independent confirmation is separate from both scored historical comparisons."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Any

import pytest

from bench import next_qualification as study
from bench.centered_confirmation import Anchor, Panel, Study
from bench.next_eval_paths import FINAL
from bench.night_eval_stats import HIST_SIZE
from bench.tuned.archive import dump


def key(index: int) -> str:
    return sha256(str(index).encode()).hexdigest()


def manifest() -> Study:
    return Study(
        custodian=key(-1),
        exclusions=(key(-5), key(-6)),
        panels=tuple(
            Panel(
                agent=key(i),
                labels=key(i + 1),
                tasks=tuple(key(j) for j in range(i + 2, i + 202)),
                rounds=tuple(key(j) for j in range(i + 202, i + 234)),
            )
            for i in (0, 300, 600)
        ),
    )


def test_anchor_and_custody() -> None:
    form = manifest()
    inv = dump({"reviewer": key(-3), "exclusions": form.exclusions})
    pin = sha256(inv).hexdigest()
    study.review(form, inv, pin, {key(-6)})
    with pytest.raises(ValueError, match="inventory"):
        study.review(form, inv, key(-10), set())
    with pytest.raises(ValueError, match="inventory"):
        study.review(form, inv, pin, {key(-8)})
    now = datetime(2026, 12, 1, tzinfo=UTC)
    anchor = Anchor(
        registration=key(-7),
        registered_at=now - timedelta(days=2),
        seed_published=now - timedelta(days=1),
        seed=key(-8),
        timestamp_receipt=key(-9),
    )
    study.check_time(anchor, key(-7), now)
    for bad in (
        {"seed": key(-7)},
        {"timestamp_receipt": key(-8)},
        {"seed_published": now + timedelta(seconds=1)},
    ):
        with pytest.raises(ValueError, match="publication"):
            study.check_time(anchor.model_copy(update=bad), key(-7), now)


def dummy(spec: dict[str, Any], idx: int) -> dict[str, Any]:
    n = spec["reps"]
    steps = n // study.next_eval.BATCH
    counts = {}
    for method in study.METHODS:
        costs = [0] * HIST_SIZE
        costs[20 if method == "K10" else 4 if method.startswith("Tango") else 3] = n
        counts[method] = dict(PASS=0, INC=n, BLOCK=0, launch_hist=costs)
    return dict(
        **spec,
        methods=counts,
        draw_sha256=key(idx),
        scalar_checks={
            **dict.fromkeys(study.METHODS, steps),
            FINAL + "_replay": steps,
            "K10_full": 1,
        },
        joint={FINAL: {k: [0] * 4 + [n] + [0] * 4 for k in study.METHODS if k != FINAL}},
    )


def test_reconcile_every_workload_without_compensating_for_any_failure() -> None:
    plan = study.specs()
    assert len(plan) == 484 and len(study.METHODS) == 6
    protocol = dict(cells=plan, methods=study.METHODS, candidates=[FINAL])
    rows = [dummy(s, i) for i, s in enumerate(plan)]
    result = study.summarize(rows, protocol)
    # Everyone inconclusive passes the noninferiority margin but cannot win.
    assert result["statistics_clear"]
    assert not result["pooled_endpoint_lead"]["K10"] and not result["eligible_for_ci"]
    with pytest.raises(ValueError, match="repeated"):
        study.summarize([rows[0], *rows[:-1]], protocol)
    with pytest.raises(ValueError, match="order"):
        study.summarize(list(reversed(rows)), protocol)
    bad = rows[0]["methods"][FINAL]["launch_hist"]
    bad[20], bad[3] = bad[3], 0
    with pytest.raises(ValueError, match="histogram"):
        study.summarize(rows, protocol)
    bad[41], bad[20] = bad[20], 0
    result = study.summarize(rows, protocol)
    assert not result["statistics_clear"] and result["failed_cells"] == [0]
    rows[0]["methods"][FINAL]["PASS"] = 1
    with pytest.raises(ValueError, match="totals"):
        study.summarize(rows, protocol)
