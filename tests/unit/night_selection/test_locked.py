"""The final choice is a function of design alone. No vote across methods."""

from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Any

import pytest

from bench import night_best
from bench.night_eval import digest
from bench.night_oracle import DESIGNS
from bench.night_select import validate
from bench.tuned.archive import read

BASE = night_best.SELECTION.parent


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_static_choice(n: int, m: int) -> None:
    manifest = read(night_best.SELECTION)
    assert digest(manifest) == night_best.LOCK
    key = f"{n}:{m}"
    module = manifest["designs"][key]["pick"]
    assert module == manifest["designs"][key]["ranking"][0]["name"]
    st = night_best.state(n, m)
    assert st.policy.digest == night_best.policy(n, m).digest == manifest["policies"][module][key]
    assert st.wealth_ratios() == (((1, 1), (1, 1)) if n == 100 else ((5, 9), (4, 5)))


def test_no_new_small_design_or_changed_receipt(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    for design in ((20, 2), (50, 3), (100, 5)):
        with pytest.raises(ValueError):
            night_best.state(*design)
    path = tmp_path / "other.json"
    manifest = read(night_best.SELECTION)
    manifest["designs"]["100:2"]["pick"] = "v21"
    path.write_text(json.dumps(manifest))
    night_best.chosen.cache_clear()
    monkeypatch.setattr(night_best, "SELECTION", path)
    with pytest.raises(ValueError, match="unexpected selection"):
        night_best.state(100, 2)


def read_report(name: str) -> dict[str, Any]:
    report = json.loads(gzip.decompress((BASE / (name + ".json.gz")).read_bytes()))
    validate(report)
    return report


@pytest.mark.parametrize("stage", ["night_dev", "night_scored"])
def test_distinct_registered_campaigns(stage: str) -> None:
    core = read_report(stage)
    stress = read_report(stage + "_stress")
    assert core["registration"] == stress["protocol"]["main"]["registration"]
    assert core["seed"] == stress["seed"]
    assert len(core["rows"]) == 508 and len(stress["rows"]) == 576
    selection = read(night_best.SELECTION)
    if stage == "night_dev":
        assert selection["seed"] == core["seed"]
        assert selection["main_report"] == core["report_sha256"]
        assert selection["stress_report"] == stress["report_sha256"]
    else:
        recorded = read(BASE / "night_summary.json")
        assert recorded["selection"] == night_best.LOCK
        assert recorded["seed"] == core["seed"] != selection["seed"]
        assert recorded["main"]["report"] == core["report_sha256"]
        assert recorded["stress"]["report"] == stress["report_sha256"]
        assert not recorded["eligible_for_ci"]
        assert not core["protocol"]["smoke"] and stress["protocol"]["mode"] == "post_lock"
        assert all(
            r["metrics"]["night_best"]["maximum"] <= 41 for r in core["rows"] + stress["rows"]
        )
