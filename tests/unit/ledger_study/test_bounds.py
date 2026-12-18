"""Fabricated aggregate evidence. No scored tapes, draws or summaries are used."""

from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Any

import pytest

from bench import ledger_bounds as bounds
from bench import ledger_results as reference
from bench import ledger_study, night_eval_stats
from bench.night_eval_stats import Row


def _fabricate(failure: str = "lead") -> Row:
    """Scale two identical toy streams using the original reporting code as a reference."""
    np: Any = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    summaries: Row = {}
    for name, cells in ledger_study.roster(False).items():
        n = ledger_study.COUNTS[name]
        # Make stress tie with K10, or force cuts throughout the low cohort.
        tie = name == "stress" and failure == "lead"
        demand = 41 if name == "low" and failure == "low_retention" else 19
        rows = []
        for c in cells:
            v = 1 + (c["target"] or 0)
            rows.append([demand, v, 19, v, v if tie else 1])
        sample = np.array([rows, rows], dtype=np.uint8)
        item = reference.summarize(name, cells, sample, "fabricated")
        item["streams"] = n
        for arms in item["groups"].values():
            for arm in arms.values():
                for key in ("correct", "wrong", "errors", "draws", "cut", "launches"):
                    arm[key] *= n // 2
        for k, r in item["limits"].items():
            r["streams"] = n
            if k.startswith("cold_"):
                r["count"] *= n // 2
                continue
            r["sum"] *= n // 2
            r["squares"] *= n // 2
            width = r["per_stream"] * (1 if k == "retention" else 2)
            radius = night_eval_stats.bernstein(r["sum"], r["squares"], n, width, reference.POWER)
            r["lower"] = (r["sum"] / n - radius) / r["per_stream"]
        for row in item["cells"]:
            for k in ("hist", "counts"):
                row[k] = [x * (n // 2) for x in row[k]]
            if "upper" in row:
                row["upper"] = night_eval_stats.costs(row["hist"], "ledger", reference.COST)[
                    "upper"
                ]
            for error in row.get("error", ()):
                error["upper"] = night_eval_stats.cp_upper(0, n, reference.DIRECTION)
            if "guard" in row:
                row["guard"] = night_eval_stats.paired(n, 0, n, reference.POWER, iid=True)
        if name == "outside":
            item["persistent"] = {
                c["key"]: dict(mean=19.0, cuts=0, correct=n if c["target"] else None) for c in cells
            }
        summaries[name] = item
    flags = reference.checks(summaries)
    assert [k for k, v in flags.items() if not v] == ([failure] if failure else [])
    return dict(
        registration=bounds.REGISTRATION,
        seed=bounds.SEED,
        tapes="ab" * 32,
        results=summaries,
        trial=False,
        simulation_pass=not failure,
        eligible_for_ci=False,
        live_authorized=False,
        checks=flags,
    )


def test_full_geometry_including_an_honest_miss(tmp_path: Path) -> None:
    report = _fabricate()
    raw = json.dumps(report).encode("ascii")
    path = tmp_path / "private.json"
    path.write_bytes(raw)
    assert bounds.main([str(path)]) == 0
    path = path.with_suffix(".json.gz")
    path.write_bytes(gzip.compress(raw))
    assert bounds.main([str(path)]) == 0
    report["checks"]["lead"] = True
    path.write_bytes(gzip.compress(json.dumps(report).encode("ascii")))
    assert bounds.main([str(path)]) == 3
    path.write_bytes(b"\x1f\x8b")
    assert bounds.main([str(path)]) == 3


@pytest.mark.parametrize("failure", ["", "low_retention"])
def test_passing_and_heavily_censored_summaries(failure: str) -> None:
    report = _fabricate(failure)
    assert bounds.audit(report) == report["checks"]


def test_tampering_with_masses_bounds_or_identity_is_rejected() -> None:
    report = _fabricate()
    stress = report["results"]["stress"]
    guards = report["results"]["historical"]
    fixed = next(r for r in stress["cells"] if "error" in r)
    cases: list[tuple[Any, Any, Any]] = [
        (report, "seed", "ff" * 32),
        (report, "registration", "ff" * 32),
        (report, "simulation_pass", 0),
        (report, "eligible_for_ci", True),
        (stress, "streams", 300_000),
        (stress["cells"][0], "upper", 20.0),
        (stress["cells"][0]["hist"], 19, False),
        (stress["cells"][1]["counts"], 1, 1),
        (fixed["error"][0], "allowed", 0.5),
        (fixed["error"][0], "upper", 0.01),
        (guards["cells"][0]["guard"], "lower", 0.99),
        (guards["limits"][bounds.ENDPOINTS[0]], "squares", 1),
        (stress["limits"]["retention"], "lower", 0.01),
        (stress["groups"]["all"]["ledger"], "correct", 0),
    ]
    for obj, key, value in cases:
        saved = obj[key]
        obj[key] = value
        with pytest.raises(ValueError):
            bounds.audit(report)
        obj[key] = saved


def test_independent_formulas_on_nondegenerate_and_extreme_counts() -> None:
    pytest.importorskip("scipy")
    n = 60_000
    hist = [0] * 42
    hist[3], hist[15], hist[41] = 3, 45_000, 14_997
    expected = night_eval_stats.costs(hist, "ledger", reference.COST)["upper"]
    assert abs(bounds.cost_upper(hist, n) - expected) < 1e-12
    for k in (0, 1, 500, n // 2, n - 1, n):
        tail = night_eval_stats.cp_upper(k, n, reference.DIRECTION)
        assert abs(bounds.binomial(k, n, reference.DIRECTION) - tail) < 1e-12
    expected = night_eval_stats.bernstein(-121, 7329, n, 2, reference.POWER)
    assert abs(bounds.penalty(-121, 7329, n, 2, reference.POWER) - expected) < 1e-12
