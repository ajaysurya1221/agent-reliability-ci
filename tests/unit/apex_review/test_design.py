"""Checks of the design audit: stored sections, the outside laws and the stored receipt."""

from __future__ import annotations

import json
from fractions import Fraction as F
from math import sqrt
from pathlib import Path
from typing import Any, cast

import pytest

from bench import apex_review_design as rd
from bench.edge_stop_features import NOISE, single
from bench.night_eval_stats import paired
from bench.slack_stop_model import LOOKS, Observation, features

RECEIPT = Path(rd.__file__).with_suffix(".json")
MISSED = "transfer/oa-tool-from201/100/2/identical/whole_round_bootstrap"


def silent(line: str) -> None:
    del line


def plain(x: object) -> bool:
    """Integers, strings, booleans, nulls and decimals of at most six places."""
    if isinstance(x, dict):
        items = cast("dict[object, object]", x).items()
        return all(isinstance(k, str) and plain(v) for k, v in items)
    if isinstance(x, list):
        return all(plain(v) for v in cast("list[object]", x))
    if isinstance(x, float):
        return round(x, 6) == x
    return x is None or isinstance(x, (int, str))


def close(a: object, b: object) -> bool:
    """Equal counts and text, and decimals equal up to their last stored place."""
    if isinstance(a, dict) and isinstance(b, dict):
        x, y = cast("dict[str, object]", a), cast("dict[str, object]", b)
        return x.keys() == y.keys() and all(close(x[k], y[k]) for k in x)
    if isinstance(a, list) and isinstance(b, list):
        u, v = cast("list[object]", a), cast("list[object]", b)
        return len(u) == len(v) and all(close(p, q) for p, q in zip(u, v, strict=True))
    if isinstance(a, float) or isinstance(b, float):
        if isinstance(a, bool) or isinstance(b, bool):
            return False
        return isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) <= 2e-4
    return type(a) is type(b) and a == b


@pytest.fixture(scope="module")
def stored() -> dict[str, Any]:
    return json.loads(RECEIPT.read_bytes())


@pytest.fixture(scope="module")
def packs() -> dict[str, Any]:
    return rd.packs_section(rd.QUICK, silent)


def test_lock_counts_every_stored_integer() -> None:
    out = rd.lock_section(rd.QUICK, silent)
    lock = json.loads(rd.LOCK.read_bytes())
    assert out["pass_rate_blocks"] == [2, 16, 21, 27, 36] and out["pass_rate_splits_strata"]
    assert out["swap_regime_blocks"] == [*range(13), 17] and out["swap_regime_splits_strata"]
    assert list(out["designs"]) == ["100:2", "100:3", "200:2", "200:3"]
    total = 0
    for key, row in out["designs"].items():
        profile = lock["profiles"][key]
        flat = [z for look in profile["cuts"] for z in look]
        assert row["cutoffs"] == len(flat) == 8 * 288
        assert row["corrections"] == len(profile["effects"]) == 3900
        assert row["corrections_nonzero"] == sum(map(bool, profile["effects"]))
        assert row["stake_integers"] == len(profile["rule"]) == 20
        assert row["integers"] == 6224 and row["integers_fitted"] == 6221
        assert 0 < row["corrections_nonzero_in_pass_rate_blocks"] <= 500
        total += row["corrections_nonzero"]
    assert out["integers"] == 4 * 6224 and out["corrections_nonzero"] == total


def test_probe_finds_what_a_feature_moves() -> None:
    # The stake distances pick the stratum and never enter a shared correction on their own.
    blocks, stratum = rd.responds("baseline_successes")
    assert stratum and len(blocks) == 5
    assert rd.responds("disagreements") == ([], False)
    blocks, stratum = rd.responds("baseline_variation")
    assert stratum and 27 in blocks and 0 in blocks
    base = [150, 160, 0, 3, 9, 40, 2, 90, 30, 1, 2, 5, 1, 1, 0, 20, 30, 78, 12]
    low, high = single(tuple(base), 5), single((*base[:17], 79, base[18]), 5)
    assert low.group != high.group and low.effects[2] != high.effects[2]


def test_source_statements_sit_where_the_receipt_says() -> None:
    out = rd.source_section(rd.QUICK, silent)
    assert sum(out["counts"].values()) == len(rd.EVIDENCE)
    for rows in out["statements"].values():
        for row in rows:
            assert rd.lines(row["file"])[row["line"] - 1].strip() == row["text"]
    assert out["counts"]["swap_size_in_policy"] == 7 and out["counts"]["k10_in_fitting"] == 11
    assert out["training_files_naming_k10"] == 1
    assert out["k10_lines_in_training_files"]["bench/slack_stop_calibrate.py"]
    with pytest.raises(ValueError, match="unknown or repeated"):
        rd.report(rd.QUICK, ("lock", "lock"))


def test_bound_arithmetic_matches_the_registered_statistics() -> None:
    for n, wins, losses, delta in ((20000, 1537, 1267, 7.9e-7), (300000, 18321, 22883, 1.26e-5)):
        ours = (wins - losses) / n - rd.half_width(rd.variance(n, wins, losses), n, delta)
        assert abs(ours - paired(wins, losses, n, delta, iid=True)["lower"]) < 1e-15
    assert rd.variance(10, 3, 1) == pytest.approx((10 * 4 - 4) / 90)
    assert rd.half_width(0.0, 20000, 0.015 / 18976) == pytest.approx(0.003602, abs=1e-6)
    few = rd.draws_to_separate(0.13, -0.0065, -0.0045, 1.645, 0.8)
    assert few == pytest.approx(0.13 * ((1.645 + 0.8416) / 0.002) ** 2, rel=1e-3)
    assert rd.draws_to_separate(0.13, -0.0065, -0.0045, 3.39, 0.8) > few
    assert rd.pct(F(-6, 1000)) == -0.6 and rd.label(dict(zip(rd.KEYS, "abcdef", strict=True)))


def test_packs_rebuild_every_historical_contrast(packs: dict[str, Any]) -> None:
    cells = packs["cells"]
    assert len(cells) == 144 and len({c["setting"] for c in cells}) == 144
    assert packs["draws"] == dict(development=20000, scored=300000)
    for c in cells:
        for part in (c["development"], c["scored"]):
            n, gap = part["draws"], 100 * (part["wins"] - part["losses"]) / part["draws"]
            assert part["gap"] == round(gap, 4) and part["lower"] <= part["gap"]
            assert part["se"] == pytest.approx(100 * sqrt(part["variance"] / n), abs=2e-4)
    agreement = packs["agreement"]
    assert agreement["stored_contrasts_reproduced"] == 288
    assert agreement["development_negative"] == 15 and agreement["scored_negative"] == 19
    assert agreement["shifts_beyond_two_se"] <= 0.1 * agreement["shifts_checked"]
    assert agreement["change_sd"] == pytest.approx(agreement["change_sd_from_standard_errors"], 0.1)
    pooled = packs["near_margin"]
    assert pooled["scored"]["all"] == dict(
        settings=432, draws=25_920_000, net_correct=901_347, gap=3.4774
    )
    assert pooled["scored"]["no_swap"]["gap"] == -2.9936
    assert pooled["development"]["all"]["gap"] == packs["selection"]["near_margin_gap"]
    assert 23 < pooled["share_of_swap_settings_at_which_the_lead_vanishes"] < 23.3


def test_packs_price_the_guard(packs: dict[str, Any]) -> None:
    guard = packs["guard"]
    missed = guard["missed"]
    assert missed["setting"] == MISSED
    row = next(c for c in packs["cells"] if c["setting"] == MISSED)
    assert (row["development"]["wins"], row["development"]["losses"]) == (1266, 1372)
    assert (row["scored"]["wins"], row["scored"]["losses"]) == (17770, 20496)
    assert row["scored"]["gap"] == missed["scored_gap"] == -0.9087
    assert missed["development_gap"] == -0.53 and missed["scored_lower"] < -1 < missed["scored_gap"]
    # The tolerance sat a fifth of a development standard error above the clearing estimate.
    assert missed["clearing_estimate"] == pytest.approx(-1 + missed["scored_half_width"], abs=2e-4)
    assert 0 < missed["tolerance_above_clearing_in_development_se"] < 0.25
    assert 0.3 < missed["predicted_miss"] < 0.36
    assert guard["at_selection"]["most_exposed"][0]["setting"] == MISSED
    assert guard["at_selection"]["settings_above_one_percent"] == 1
    curve = {row["true_gap"]: row for row in guard["operating_curve"]}
    assert curve[-0.6]["development_accepts"] == 0.5
    assert curve[-0.8]["development_accepts"] > 0.2 and curve[-0.8]["scored_clears"] < 0.02
    need = guard["development_draws_needed"]["missed_setting"]
    assert need["point_tolerance_draws"] > 1_000_000
    assert guard["clearing_estimates"]["above_tolerance"] == 16
    assert guard["clearing_estimates"]["above_limit"] == 0
    assert 150_000 < need["screen_one_setting_draws"] < need["screen_144_settings_draws"] < 700_000
    assert (
        guard["development_draws_needed"]["most_variable_setting"]["point_tolerance_draws"] is None
    )
    studies = guard["earlier_studies"]
    assert [s["method"] for s in studies][-2:] == ["combined", "slack"]
    assert all(s["gap"] < 0 and s["mean_launches"] > 18.5 for s in studies)
    assert studies[-1]["gap"] == missed["scored_gap"]


def test_packs_rerun_the_selector_and_the_lower_bound_rule(packs: dict[str, Any]) -> None:
    chosen = packs["selection"]
    assert chosen["maps"] == 256 and set(chosen["selected"].values()) == {"slack_stop"}
    assert chosen["guard_deficit"] == 0 and chosen["worst_setting"] == -0.55
    assert chosen["best_map_by_candidate_at_100_2"]["slack_stop"]["rank"] == 1
    others = chosen["candidates_on_failed_setting"][MISSED]
    assert others["slack_stop"]["gap"] == -0.53 and others["combined_policy"]["gap"] < 0
    rule = packs["lower_bound_rule"]
    assert rule["below_limit"] == dict(one_sided_95=3, bonferroni_144=6, registered_bound=22)
    assert next(r["setting"] for r in rule["one_sided_95"]) == MISSED
    assert sum(r["estimate_below_limit"] for r in rule["bonferroni_144"]) == 2
    for r in rule["bonferroni_144"]:
        assert r["development_lower"] <= rule["limit"]
        assert (r["draws_for_this_estimate"] is None) == r["estimate_below_limit"]
    assert rule["floor_of_registered_bound_with_no_variance"] == pytest.approx(-0.36, abs=1e-3)


def test_stored_receipt_agrees_with_a_fresh_run(stored: dict[str, Any]) -> None:
    assert stored["version"] == rd.VERSION and stored["quick"] is False
    assert stored["eligible_for_ci"] is False and stored["plan"] == rd.FULL._asdict()
    assert list(stored["sections"]) == sorted(rd.SECTIONS) and plain(stored)
    fresh = rd.report(rd.QUICK, rd.STORED)["sections"]
    for name in rd.STORED:
        assert close(json.loads(json.dumps(fresh[name])), stored["sections"][name]), name
    assert stored["sections"]["recorded"] == json.loads(json.dumps(rd.RECORDED))


def test_stored_receipt_holds_together(stored: dict[str, Any]) -> None:
    sections = stored["sections"]
    laws = sections["laws"]
    assert laws["scored_settings"] == laws["training_settings"] == laws["settings_in_both"] == 1084
    assert laws["scored_alternatives_in_training"] == laws["scored_alternatives"] == 432
    assert laws["law_parameter_differences"] == 0
    assert MISSED in laws["refit_settings_with_extra_draws"]
    assert sum(d["settings"] for d in laws["designs"].values()) == 1084
    panels = sections["panels"]
    assert len(panels["panels"]) == 12 and panels["distinct_bins"] == {"100": 4, "200": 5}
    for row in panels["panels"]:
        assert row["feature_value"] == int(row["pass_rate"])
        for layout in row["layouts"].values():
            assert all(sum(v) == panels["draws"] for v in layout["bin_counts"].values())
    outside = sections["outside"]
    assert outside["settings"] == len(outside["rows"]) == 4 * 2 * len(rd.LAWS)
    for r in outside["rows"]:
        assert sum(r["arci"].values()) == sum(r["k10"].values()) == r["draws"] == 20000
        target = 100 * r["m"] * (1 if r["loss"] == "margin" else 0.5) / 100
        assert abs(r["mean_loss"] - target) < 0.02
        assert 3 * r["draws"] <= r["launches"] <= 41 * r["draws"]
        assert r["in_family"] == (r["law"] in rd.FAMILY) == ("scored_pack" in r)
    for r in outside["rows"]:
        pack = r.get("scored_pack")
        if pack and "gap" in pack:
            assert abs(pack["fresh_minus_stored_in_se"]) < 4
    assert outside["in_family_settings_over_budget"] == 0
    assert len(outside["boundary_errors"]) == 2 * 4 * len(rd.LAWS)
    assert outside["largest_arci_share_of_limit"] < 1 < outside["largest_k10_error_rate"]


def test_main_writes_once(tmp_path: Path) -> None:
    out = tmp_path / "receipt.json"
    rd.main(["--quick", "--only", "lock,source", "--out", str(out)])
    doc = json.loads(out.read_bytes())
    assert doc["quick"] is True and list(doc["sections"]) == ["lock", "source"] and plain(doc)
    with pytest.raises(SystemExit, match="refusing"):
        rd.main(["--quick", "--only", "lock", "--out", str(out)])


def test_in_family_draws_are_the_benchmark_generator() -> None:
    np = pytest.importorskip("numpy")
    from bench import night_stress
    from bench.sparse_arrays import Design

    for (source, n, m), (law, loss) in zip(rd.OUTSIDE, rd.STRESS_SHAPE, strict=True):
        data = night_stress.panel(source, n)
        d = Design(source, n, m)
        rate = F(int(data.sum()), data.size)
        disagreement = F(int((data[:, 0] != data[:, 1]).sum()), data.size // 2)
        shape = rd.STRESS_SHAPE[law, loss]
        spec: dict[str, Any] = dict(night_stress.law(d, shape, rate, disagreement))
        spec |= dict(n=n, layout="taskwise")
        a, b = night_stress.draw(spec, data, rd.generator("test", source, shape), 40)
        x, y = rd.draw(data, m, law, loss, rd.generator("test", source, shape), 40)
        assert np.array_equal(a, x) and np.array_equal(b, y)
        assert F(*spec["thinning"]) == rd.thinning(data, m, loss)


def test_outside_laws_swap_what_they_say() -> None:
    np = pytest.importorskip("numpy")
    from bench import night_stress

    source, n, m = "an-tool", 100, 2
    data = night_stress.panel(source, n)
    flat = data.reshape(-1, n)
    up, down = np.flatnonzero(~flat.any(0)), np.flatnonzero(flat.all(0))
    k = 2 * m * n // 100
    reference = rd.draw(data, m, "plain", "half", rd.generator("test", "laws"), 300)[0]
    for law, pairs in (("half", k // 2), ("double", 2 * k), ("random", k), ("flip", k)):
        old, new = rd.draw(data, m, law, "half", rd.generator("test", "laws"), 300)
        assert np.array_equal(old, reference)
        loss = float(old.mean() - new.mean())
        assert abs(loss - m / 200) < 0.002
        gained = new[:, :, up]
        if law == "flip":
            # Each chosen task flips with probability 3/4 before thinning removes 1.2%.
            assert not gained[:, :, pairs:].any()
            assert abs(float(gained[:, :, :pairs].mean()) - 0.75 * (1 - 0.0118)) < 0.02
            assert abs(float(new[:, :, down[:pairs]].mean()) - 0.25 * (1 - 0.0118)) < 0.02
            continue
        chosen = gained.any(1)
        assert (chosen.sum(1) == pairs).all()
        assert ((~new[:, :, down].any(1)).sum(1) == pairs).all()
        fixed = bool((chosen == chosen[0]).all())
        assert fixed == (law != "random")
    with pytest.raises(ValueError, match="unknown law"):
        rd.draw(data, m, "triple", "half", rd.generator("test", "laws"), 2)
    with pytest.raises(ValueError, match="insufficient"):
        rd.draw(night_stress.panel("oa-tool", 100), 3, "double", "half", rd.generator("t"), 2)


def test_bins_are_the_bins_of_the_policy() -> None:
    np = pytest.importorskip("numpy")
    rng = rd.generator("test", "bins")
    n = 200
    a = rng.random((30, rd.HORIZON, n)) < rng.uniform(0.7, 0.9, (30, 1, 1))
    out = rd.bins(a, n)
    zero = np.zeros(30, np.int64)
    for i, t in enumerate(LOOKS):
        x = a[:, :t].sum(1, dtype=np.int64)
        # Only the baseline instability and the baseline successes are not zero.
        after: list[Any] = [zero, zero, (x * (t - x)).sum(1), *([zero] * 11), x.sum(1), zero]
        fields = features(n, t, (zero, zero), Observation(zero, zero, zero, zero), *after)
        assert len(fields) == rd.FEATURES
        for j in range(30):
            code = single(tuple(int(f[j]) for f in fields), t)
            assert out[i, 0, j] == code.effects[21] % 100 // 10
            assert out[i, 1, j] == code.group % (len(NOISE) + 1)


def test_quick_run_of_the_simulated_sections(stored: dict[str, Any]) -> None:
    pytest.importorskip("numpy")
    pytest.importorskip("agentstats")
    doc = rd.report(rd.QUICK, ("laws", "panels", "outside"))
    assert doc["quick"] is True and plain(json.loads(json.dumps(doc)))
    sections = doc["sections"]
    assert json.loads(json.dumps(sections["laws"])) == stored["sections"]["laws"]
    panels = sections["panels"]
    assert [(p["panel"], p["tasks"], p["bin"]) for p in panels["panels"]] == [
        (p["panel"], p["tasks"], p["bin"]) for p in stored["sections"]["panels"]["panels"]
    ]
    assert all(
        v["by_pass_rate_bin"]["16"] > v["chance"] for v in panels["naming_accuracy"].values()
    )
    outside = sections["outside"]
    assert outside["settings"] == rd.QUICK.designs * 2 * len(rd.LAWS)
    for r in outside["rows"]:
        assert sum(r["arci"].values()) == sum(r["k10"].values()) == rd.QUICK.outside
        assert r["swap_pairs"] <= 4 * r["m"] * r["n"] // 100


def test_one_stored_outside_setting_reproduces(stored: dict[str, Any]) -> None:
    pytest.importorskip("numpy")
    pytest.importorskip("agentstats")
    rows = stored["sections"]["outside"]["rows"]
    want = next(r for r in rows if (r["source"], r["n"], r["law"], r["loss"]) == REPLAY)
    again = rd.cell(want["source"], want["n"], want["m"], want["law"], want["loss"], want["draws"])
    assert close(json.loads(json.dumps(again)), want)
    assert rd.over_budget(dict(mean_launches=20.4, mean_launches_se=0.1))
    assert not rd.over_budget(dict(mean_launches=20.2, mean_launches_se=0.1))


REPLAY = ("an-tool", 100, "half", "half")
