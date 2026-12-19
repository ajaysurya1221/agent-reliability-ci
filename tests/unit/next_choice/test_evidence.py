"""Check the stable-baseline evidence without importing the isolated validator."""

from __future__ import annotations

from typing import Any

import pytest

from bench import next_best
from bench.next_choice import METHODS, grade
from bench.next_summary import HERE, summary, unpack
from bench.night_eval import digest
from bench.night_oracle import DESIGNS
from bench.tuned.archive import read


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_choice_uses_only_design(n: int, m: int) -> None:
    manifest = read(next_best.SELECTION)
    assert digest(manifest) == next_best.LOCK
    assert manifest["eligible_for_ci"] is False
    key = f"{n}:{m}"
    pick = manifest["designs"][key]["pick"]
    assert pick in METHODS
    assert next_best.chosen(n, m) is next_best.FAMILIES[pick]
    assert next_best.policy(n, m).digest == manifest["policies"][pick][key]
    with pytest.raises(ValueError):
        next_best.chosen(n, True)


@pytest.mark.usefixtures("archived_float_sums")
def test_reconcile_both_studies_and_tie_breaks() -> None:
    manifest = read(next_best.SELECTION)
    dev = unpack(HERE / "next_development.json.gz")
    scored = unpack(HERE / "next_scored.json.gz")
    assert not scored["eligible_for_ci"] and not dev["eligible_for_ci"]
    for n, m in DESIGNS:
        rows = [r for r in dev["rows"] if (r["n"], r["m"]) == (n, m)]
        entries = [grade(name, rows) for name in METHODS]
        expected = sorted(entries, key=lambda result: result["rank"])
        chosen = manifest["designs"][f"{n}:{m}"]
        assert digest(expected) == digest(chosen["ranking"])
        assert chosen["pick"] == expected[0]["name"]
    compact = summary(dev, scored, manifest)
    assert digest(compact) == digest(read(HERE / "next_summary.json"))
    assert compact["costs"]["K10"]["max_mean"] == 20
    assert compact["costs"]["next_best"]["max_launches"] <= 41
    assert compact["independent_cells"] == 556
    assert compact["eligible_for_ci"] is False
    assert compact["cells"] == 1084
    assert (
        len(
            {
                dev["seed"],
                scored["seed"],
                read(HERE / "night_selection.json")["seed"],
                read(HERE / "night_summary.json")["seed"],
            }
        )
        == 4
    )
    altered: dict[str, Any] = dict(scored, seed=dev["seed"])
    altered["report_sha256"] = digest({k: v for k, v in altered.items() if k != "report_sha256"})
    with pytest.raises(ValueError, match="distinct"):
        summary(dev, altered, manifest)
