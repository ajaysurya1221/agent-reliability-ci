"""Checks of the independent re-simulation: its generator, its K10 copy and the receipt."""

from __future__ import annotations

import subprocess
from fractions import Fraction as F
from importlib import import_module
from math import sqrt
from pathlib import Path
from typing import Any, cast

import pytest

from bench import apex_review_resim as rr
from bench.sparse_arrays import Design
from bench.tuned.archive import read

RECEIPT = Path(rr.__file__).with_suffix(".json")
Z0 = 1.959964


def plain(x: object) -> bool:
    """Integers, strings, booleans and decimals of at most six places."""
    if isinstance(x, dict):
        items = cast("dict[object, object]", x).items()
        return all(isinstance(k, str) and plain(v) for k, v in items)
    if isinstance(x, list):
        return all(plain(v) for v in cast("list[object]", x))
    if isinstance(x, float):
        return round(x, 6) == x
    return isinstance(x, (int, str))


def always(_: float) -> bool:
    return True


def above(z: float) -> bool:
    return z > 1.2345


@pytest.fixture(scope="module")
def history() -> Any:
    """The pinned panels need NumPy and the Git objects of the study branch."""
    pytest.importorskip("numpy")
    try:
        return rr.pairs("oa-tool", 100)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        pytest.skip(f"historical panels unavailable: {exc}")


@pytest.fixture(scope="module")
def quick(history: Any) -> dict[str, Any]:
    pytest.importorskip("scipy")
    pytest.importorskip("agentstats")
    assert history.shape == (32, 2, 100)
    return rr.report(rr.QUICK)


def toy(np: Any) -> Any:
    """Four rounds of fifty tasks: thirty always pass, ten never pass and ten move together."""
    data = np.zeros((4, 2, 50), dtype=bool)
    data[:, :, :30] = True
    data[::2, 0, 40:] = True
    data[1::2, 1, 40:45] = True
    data[1::2, 0, 45:] = True
    return data


def test_generator_keeps_each_pair_and_shares_rounds_only_when_asked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    np: Any = pytest.importorskip("numpy")
    # One historical pair in which both tasks pass in the first arm and fail in the second.
    data = np.array([[[1, 1], [0, 0]]], dtype=bool)

    def fake(source: str, n: int) -> Any:
        assert (source, n) == ("toy", 2)
        return data

    monkeypatch.setattr(rr, "pairs", fake)
    shared = rr.Cell("x", "toy", 2, 2, "identical", "whole_round_bootstrap")
    old, new = rr.generate(shared, rr.stream("test", 1), 2000)
    assert old.shape == (2000, 20, 2) and (old != new).all()
    assert (old[:, :, 0] == old[:, :, 1]).all() and abs(old.mean() - 0.5) < 0.01
    apart = rr.Cell("x", "toy", 2, 2, "half_m", "taskwise")
    assert rr.law(apart) == rr.Law(0, F(1, 50), 1)
    old, new = rr.generate(apart, rr.stream("test", 2), 2000)
    assert not (old & new).any() and abs(old.mean() - 0.5) < 0.01
    assert abs((old[:, :, 0] == old[:, :, 1]).mean() - 0.5) < 0.01
    # A candidate pass survives the thinning with probability 49/50.
    assert abs(new[~old].mean() - 0.98) < 0.004
    again, _ = rr.generate(apart, rr.stream("test", 2), 2000)
    other, _ = rr.generate(apart, rr.stream("test", 3), 2000)
    assert (again == old).all() and (other != old).any()
    short, _ = rr.generate(apart, rr.stream("test", 2), 5, rounds=10)
    assert short.shape == (5, 10, 2)
    assert data.tolist() == [[[True, True], [False, False]]]
    with pytest.raises(ValueError, match="layout"):
        rr.law(rr.Cell("x", "toy", 2, 2, "half_m", "mixture50"))
    with pytest.raises(ValueError, match="layout"):
        rr.law(rr.Cell("x", "toy", 2, 2, "identical", "taskwise"))


@pytest.mark.parametrize("layout", ["taskwise", "whole_round"])
def test_swaps_and_thinning_follow_the_description(
    monkeypatch: pytest.MonkeyPatch, layout: str
) -> None:
    np: Any = pytest.importorskip("numpy")
    data = toy(np)

    def fake(source: str, n: int) -> Any:
        del source, n
        return data

    monkeypatch.setattr(rr, "pairs", fake)
    c = rr.Cell("x", "toy", 50, 2, "swap_near_below", layout)
    spec = rr.law(c)
    assert spec == rr.Law(2, F(3, 140), 1)
    laws = rr.task_laws(c)
    assert all(sum(x) == 1 and min(x) >= 0 for x in laws)
    assert rr.mean_loss(c) == F(3, 200)
    assert rr.mean_loss(c._replace(shape="swap_near_above")) == F(1, 40)
    assert rr.mean_loss(c._replace(shape="uniform_m")) == F(1, 50)
    # The first two stable passes always fail and the first two stable failures pass.
    assert laws[0] == laws[1] == (1, 0, 0, 0) and laws[2] == (spec.thin, 0, 1 - spec.thin, 0)
    assert laws[30] == laws[31] == (0, 1 - spec.thin, 0, spec.thin) and laws[32] == (0, 0, 0, 1)
    old, new = rr.generate(c, rr.stream("test", layout), 3000)
    assert old[:, :, :2].all() and not new[:, :, :2].any()
    assert not old[:, :, 30:40].any() and not new[:, :, 32:40].any()
    seen = np.stack(
        [(old & ~new).mean((0, 1)), (new & ~old).mean((0, 1)), (old & new).mean((0, 1))]
    )
    exact = np.array([[float(x[k]) for x in laws] for k in range(3)])
    assert abs(seen - exact).max() < 0.012
    loss = (old.mean(2) - new.mean(2)).mean(1)
    assert abs(loss.mean() - 0.015) < 5 * loss.std() / sqrt(len(loss))
    # Whole rounds move the varying tasks together and leave every marginal law alone.
    spread = float(old[:, :, 40:].sum(2).var())
    independent = sum(float(p * (1 - p)) for p in (x[0] + x[2] for x in laws[40:]))
    assert independent == 2.5
    assert spread > 4 * independent if layout == "whole_round" else spread < 1.1 * independent
    with pytest.raises(ValueError, match="stable"):
        rr.stable(data, 11)


def test_laws_agree_with_the_registration_and_the_exact_task_laws(history: Any) -> None:
    from bench import margin_information as mi

    assert rr.specification() == dict(stress_cells=576, compared=384, same_law=384, exact_loss=384)
    assert [k for _, k in rr.panels(200)] == [
        "oa-tool",
        "an-tool",
        "clinc",
        "oa-tool-from201",
        "an-tool-from201",
    ]
    assert len(rr.panels(100)) == 7 and rr.panels(100)[2] == ("transfer", "clinc")
    c = rr.Cell("primary", "oa-tool", 100, 2, "near_below", "taskwise")
    thin = rr.law(c).thin
    assert thin == F(48, 2521) and rr.law(rr.MISS) == rr.Law(0, F(0), 1)
    for i, mine in enumerate(rr.task_laws(c)):
        differ = int((history[:, 0, i] != history[:, 1, i]).sum())
        both = int((history[:, 0, i] & history[:, 1, i]).sum())
        assert mine == mi.task_law(len(history), differ, both, thin)


def test_both_bootstraps_draw_the_same_oriented_rounds_uniformly(history: Any) -> None:
    from bench.centered_worlds import panel_array

    assert history.any()
    for n in (100, 200):
        for _, source in rr.panels(n):
            study = panel_array(rr.sources()[source].subset(n))
            assert (rr.pairs(source, n) == study).all()
    # Every bootstrap round is one historical round in one of its two orientations, and
    # the 64 oriented rounds are equally likely under this generator and the study's.
    data = rr.pairs(rr.MISS.source, rr.MISS.n)
    weight: dict[tuple[bytes, bytes], int] = {}
    for pair in data:
        for turn in (0, 1):
            key = (pair[turn].tobytes(), pair[1 - turn].tobytes())
            weight[key] = weight.get(key, 0) + 1
    assert sum(weight.values()) == 64
    for draw in (rr.generate, rr.registered):
        old, new = draw(rr.MISS, rr.stream("test", "miss"), 1600)
        assert old.shape == (1600, 20, 100) and old.dtype == bool
        seen = dict.fromkeys(weight, 0)
        for a, b in zip(old.reshape(-1, 100), new.reshape(-1, 100), strict=True):
            seen[(a.tobytes(), b.tobytes())] += 1
        # Chi-square on at most 63 degrees of freedom: 140 is beyond one in a million.
        assert sum((seen[k] - 500 * w) ** 2 / (500 * w) for k, w in weight.items()) < 140
        # Consecutive rounds of a campaign are unrelated: the same round twice one time in 64.
        same = (old[:, 1:] == old[:, :-1]).all(2) & (new[:, 1:] == new[:, :-1]).all(2)
        repeat = sum(w * w for w in weight.values()) / 64**2
        assert abs(same.mean() - repeat) < 5 * sqrt(repeat / same.size)


def arms(np: Any, kind: str, n: int, size: int) -> tuple[Any, Any]:
    rng = rr.stream("test", "arms", kind, n)
    shape = (size, 10, n)
    if kind == "clean":
        old = rng.random(shape) < 0.8
        new = old ^ (rng.random(shape) < 0.06)
        new &= rng.random(shape) > rng.uniform(0, 0.05, (size, 1, 1))
    elif kind == "shared":
        old = rng.random(shape) < 0.8 + rng.normal(0, 0.06, (size, 10, 1))
        new = rng.random(shape) < 0.78 + rng.normal(0, 0.06, (size, 10, 1))
    elif kind == "rare":
        old = rng.random(shape) < 0.001
        new = rng.random(shape) < 0.001
    else:
        count = rng.integers(n // 2, n, (size, 1, 1))
        old = np.broadcast_to(np.arange(n) < count, shape).copy()
        new = np.broadcast_to(np.arange(n) < count - rng.integers(0, 5, (size, 1, 1)), shape).copy()
        new[::2, :, -1] = rng.random((len(new[::2]), 10)) < 0.5
    return old, new


@pytest.mark.parametrize("kind", ["clean", "shared", "rare", "fixed"])
def test_copy_of_k10_decides_as_the_installed_gate(kind: str) -> None:
    np: Any = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    pytest.importorskip("agentstats")
    d = Design("test", 100, 2)
    old, new = arms(np, kind, 100, 14)
    p = rr.parts(d, old, new)
    methods: set[str] = set()
    for levels in (None, (2.1, 2.1), (2.2, 2.05)):
        mine = rr.decide(d, old, new, p, levels)
        z = levels or (rr.constants()[0], rr.constants()[0])
        for i in range(len(old)):
            call = rr.at_levels(old[i], new[i], d.margin, z)
            methods.add(call.method)
            assert mine.verdict[i] == call.verdict
            if not p.constant[i]:
                assert mine.exact[i] == call.verdict
    leg = rr.night_k10.score(d, old, new, rr.gate()).verdict
    assert (rr.decide(d, old, new, p).verdict == leg).all()
    expected = dict(clean="fixed_cases", shared="welch", rare="newcombe", fixed="welch")[kind]
    assert any(expected in m for m in methods)
    assert p.special.all() == (kind == "rare")
    assert p.constant.all() == (kind == "fixed") and (
        kind in ("fixed", "rare") or not p.constant.any()
    )
    with pytest.raises(ValueError, match="ten runs"):
        rr.parts(d, old[:, :9], new[:, :9])


def test_parts_are_the_quantities_of_the_package() -> None:
    np: Any = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    pytest.importorskip("agentstats")
    comparisons: Any = import_module("agentstats.comparisons")
    d = Design("test", 100, 3)
    old, new = (
        np.concatenate(x)
        for x in zip(arms(np, "shared", 100, 6), arms(np, "clean", 100, 6), strict=True)
    )
    p = rr.parts(d, old, new)
    up, down = rr.scores(d, p)
    for i in range(len(old)):
        counts = [{str(j): (10, int(s)) for j, s in enumerate(x[i].sum(0))} for x in (old, new)]
        rates = [[float(v) for v in x[i].mean(1)] for x in (old, new)]
        fixed = comparisons.fixed_cases(counts[0], counts[1])
        welch = comparisons.welch(rates[0], rates[1])
        shock = any(
            comparisons.overdispersion(r, c)["p_value"] < 0.05
            for r, c in zip(rates, counts, strict=True)
        )
        assert abs(fixed.se * 1000 - p.fixed[i]) < 1e-9 and abs(welch.se * 1000 - p.welch[i]) < 1e-9
        assert abs(welch.df - p.df[i]) < 1e-9 and shock == p.shock[i]
        assert abs((fixed.estimate + 0.03) * 1000 - p.distance[i]) < 1e-9
        one = rr.Parts(*(x[i : i + 1] for x in p))
        # A campaign passes exactly for critical values up to its score.
        for z in (1.2, 1.96, 2.4):
            mine = rr.decide(d, old[i : i + 1], new[i : i + 1], one, (z, z))
            assert (mine.exact[0] == 1) == (up[i] >= z) and (mine.exact[0] == -1) == (down[i] > z)
    assert p.shock.any() and not p.shock.all()


def test_rounding_decides_the_pretest_of_constant_arms() -> None:
    np: Any = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    pytest.importorskip("agentstats")
    intervals: Any = import_module("agentstats.intervals")
    for n in (100, 200):
        for passes in range(n + 1):
            assert rr.rounding(passes, n) == (intervals.sd([passes / n] * 10) > 0)
    assert rr.rounding(83, 100) and not rr.rounding(80, 100) and not rr.rounding(78, 100)
    d = Design("test", 100, 2)
    seen: dict[int, tuple[int, str, int]] = {}
    for passes in (80, 83):
        old = np.zeros((1, 10, 100), dtype=bool)
        new = np.zeros((1, 10, 100), dtype=bool)
        old[:, :, :passes] = True
        new[:, :, : passes - 2] = True
        call = rr.installed(old[0], new[0], d.margin)
        mine = rr.decide(d, old, new, rr.parts(d, old, new))
        assert mine.verdict[0] == call.verdict and mine.exact[0] == 0
        seen[passes] = (call.verdict, call.method, mine.shocks)
    # Two certain losses out of 100 at a margin of two points: the same evidence, two answers.
    assert seen == {80: (0, "fixed_cases", 0), 83: (1, "welch", 1)}


def test_statistics_of_the_comparison() -> None:
    assert rr.moments([0, 0, 2, 2]) == (4, 2.5, 0.25)
    joint = [0, 0, 0, 0, 6, 1, 0, 2, 1]
    assert rr.marginals(joint) == dict(
        slack=dict(BLOCK=0, INC=7, PASS=3), K10=dict(BLOCK=0, INC=8, PASS=2)
    )
    assert rr.paired(joint, 1) == (2, 1) and rr.paired([1, 2, 3, 4, 5, 6, 7, 8, 9], -1) == (5, 11)
    delta, variance = rr.gap(joint, 1)
    assert abs(delta - 0.1) < 1e-12 and abs(variance - (0.3 - 0.01) / 10) < 1e-12
    row = rr.proportions(300, 1000, 500, 2000)
    assert row["mine"] == 0.3 and row["scored"] == 0.25 and not row["flag"]
    pooled = 800 / 3000
    assert abs(row["z"] - 0.05 / sqrt(pooled * (1 - pooled) * 1.5e-3)) < 1e-3
    assert rr.proportions(400, 1000, 500, 2000)["flag"]
    assert rr.proportions(0, 1000, 0, 2000)["z"] == 0
    assert rr.contrast(1.0, 0.25, 0.0, 0.0) == dict(
        mine=1.0, scored=0.0, difference=1.0, se=0.5, z=2.0, flag=False
    )
    assert rr.smallest(1.5, always) == 1.5 and rr.smallest(1.0, above) == 1.235
    assert rr.digest(
        [dict(cell="a", checks=dict(x=dict(z=1.0, flag=False), y=dict(z=-4.0, flag=True)))]
    ) == dict(
        comparisons=2,
        flagged=["a:y"],
        largest=dict(cell="a", metric="y", z=-4.0),
        mean_square_z=8.5,
    )
    run = dict(joint=joint, launches=[0] * 41 + [10], target=1)
    both = rr.pooled([run, run])
    assert both["campaigns"] == 20 and both["joint"][4] == 12 and both["launches"][41] == 20
    assert rr.outline(both) == rr.marginals(both["joint"]) | dict(
        campaigns=20, joint=both["joint"], mean_launches=41.0, gap=0.1, gap_se=0.120416
    )
    scored = rr.as_scored(run)
    assert rr.as_run(scored, 1) == run | dict(campaigns=10)


def test_rare_counts_use_the_exact_conditional_test() -> None:
    pytest.importorskip("scipy")
    stats: Any = import_module("scipy.stats")
    assert rr.proportions(5, 1000, 10, 2000)["z"] == 0
    row = rr.proportions(12, 1000, 3, 2000)
    p = float(stats.binomtest(12, 15, 1 / 3).pvalue)
    assert abs(row["z"] - float(stats.norm.isf(p / 2))) < 1e-3 and row["flag"] == (row["z"] > 3.5)
    # Rare failures are treated like rare events.
    assert rr.proportions(988, 1000, 1997, 2000)["z"] == -row["z"]
    np: Any = pytest.importorskip("numpy")
    assert rr.needed(np.array([3.0, 1.0, 2.0, 5.0, 4.0]), 1) == 4.0
    assert rr.needed(np.array([3.0, 1.0, 2.0, 5.0, 4.0]), 0) == 5.0
    assert rr.confidence(rr.constants()[0]) is None
    run = dict(joint=[0, 0, 0, 0, 6, 1, 0, 2, 1], launches=[0] * 41 + [10], target=1)
    both, scored = rr.pooled([run, run]), rr.as_scored(run)
    checks = rr.compare(both, scored)
    assert set(checks) == {
        "slack_PASS",
        "slack_BLOCK",
        "K10_PASS",
        "K10_BLOCK",
        "slack_mean_launches",
        "gap",
    }
    assert all(v["difference"] == 0 and not v["flag"] for v in checks.values())
    assert set(rr.compare(both, scored, policy=False)) == {"K10_PASS", "K10_BLOCK"}
    assert abs(cast("float", rr.confidence(2.1)) - 0.964271) < 1e-6


def check_curve(curve: dict[str, Any]) -> None:
    alt = curve["alternatives"]
    plain_half, swap_half = alt["no_swap"], alt["swap"]
    assert alt["cells"] == 432 and len(alt["curve"]) == 11
    for i, row in enumerate(alt["curve"]):
        share = i / 10
        assert row["share"] == share
        for key in ("gap", "slack", "k10"):
            mixed = share * swap_half[key] + (1 - share) * plain_half[key]
            assert abs(row[key] - mixed) < 2e-6
        assert abs(row["gap"] - (row["slack"] - row["k10"])) < 3e-6
    # The published headline: 24.09% against 20.61%, and -2.99 points without swaps.
    middle = alt["curve"][5]
    assert round(100 * middle["slack"], 2) == 24.09 and round(100 * middle["k10"], 2) == 20.61
    assert round(100 * plain_half["gap"], 2) == -2.99 and round(100 * middle["gap"], 2) == 3.48
    spread = swap_half["gap"] - plain_half["gap"]
    assert abs(alt["break_even"] + plain_half["gap"] / spread) < 2e-5
    assert 0.2 < alt["break_even"] < 0.3 and 0 < alt["break_even_se"] < 0.002
    assert set(curve["by_design"]) == {"100:2", "100:3", "200:2", "200:3"}
    assert sum(v["cells"] for v in curve["by_design"].values()) == 432
    assert [v["cells"] for v in curve["by_layout"].values()] == [144, 144, 144]
    for row in curve["taskwise_margin"].values():
        assert max(row["slack"].values()) < 0.025 < row["K10"]["PASS"]


def test_curve_needs_only_the_scored_pack() -> None:
    curve = rr.curve_section(rr.QUICK, rr.quiet)
    check_curve(curve)
    assert curve["pack"] == rr.pack()["report_sha256"] and plain(curve)
    assert len(rr.scored_rows()) == 1084 and rr.MISS.label in rr.scored_rows()


def check_sections(doc: dict[str, Any], plan: rr.Plan) -> None:
    sections = doc["sections"]
    assert set(sections) == set(rr.SECTIONS) and plain(doc)
    resim = sections["resim"]
    assert resim["copy_mismatches"] == 0 and resim["specification"]["same_law"] == 384
    assert resim["campaigns"] == sum(r["campaigns"] for r in resim["cells"])
    flags: list[str] = []
    for row in resim["cells"]:
        assert (
            sum(row["joint"]) == sum(row["launches"]) == sum(row["k10_exact"]) == row["campaigns"]
        )
        assert len(row["launches"]) == 42 and not any(row["launches"][0::2])
        flags += [f"{row['cell']}:{k}" for k, v in row["checks"].items() if v["flag"]]
        assert ("gap" in row["checks"]) == (row["target"] != 0)
        assert all(v["flag"] == (abs(v["z"]) > 3.5) for v in row["checks"].values())
    assert flags == resim["flagged"]
    assert [r["cell"] for r in resim["rechecks"]] == list(
        dict.fromkeys(f.split(":")[0] for f in flags)
    )
    for row in resim["rechecks"]:
        assert row["second"]["campaigns"] == 2 * (
            row["mine"]["campaigns"] - row["second"]["campaigns"]
        )
        assert row["stands"] == any(v["flag"] for v in row["checks"].values())
    boot = sections["bootstrap"]
    assert boot["cell"] == rr.MISS.label and boot["campaigns"] == 16 * plan.historical
    assert boot["mine"]["campaigns"] == boot["registered"]["campaigns"] == 8 * plan.historical
    assert boot["copy_mismatches"] == 0
    assert boot["differs"] == any(v["flag"] for v in boot["checks"].values())
    assert boot["pooled"]["joint"] == [
        a + b for a, b in zip(boot["mine"]["joint"], boot["registered"]["joint"], strict=True)
    ]
    assert boot["scored"]["campaigns"] == 300_000 and boot["scored"]["gap"] == -0.009087
    k10 = sections["k10"]
    assert k10["leg_mismatches"] == k10["copy_mismatches"] == 0
    for row in k10["designs"].values():
        random, constant = row["random"], row["constant"]
        for key in ("bridge_mismatches", "level_mismatches", "band_mismatches"):
            assert random[key] == 0
        assert random["band_checks"] > 0 and random["level_checks"] == 2 * random["campaigns"]
        assert sum(random["methods"].values()) == random["campaigns"]
        assert constant["method_mismatches"] == 0 and 0 < constant["shocks"] < constant["campaigns"]
        for line in constant["rows"]:
            # Rounding gives a certain verdict from an interval of no width.
            assert line["shock"]["INC"] == 0
            assert sum(line["none"].values()) == line["none"][line["exact"]]
    matched = sections["matched"]
    assert matched["alternatives"]["copy_mismatches"] == 0
    assert matched["boundaries"]["copy_mismatches"] == 0
    for key, row in matched["designs"].items():
        edge, alt = row["boundary"], row["alternatives"]
        critical, worst = edge["critical"], edge["worst"]
        assert abs(edge["package"] - Z0) < 1e-6
        assert critical["matched"]["PASS"] == critical["matched"]["BLOCK"] >= edge["package"]
        assert max(critical["sides"].values()) <= critical["matched"]["PASS"] + 0.0015
        assert max(worst["matched"].values()) <= 0.025 and max(worst["sides"].values()) <= 0.025
        names = ["matched", "sides"]
        if key.startswith("200"):
            names += ["levels", "levels_matched"]
            assert critical["levels"] == dict(PASS=2.200411, BLOCK=2.053749)
            assert worst["levels_matched"]["PASS"] <= 1 / 72 + 5e-7
            assert worst["levels_matched"]["BLOCK"] <= 0.02
            assert critical["levels_matched"]["PASS"] >= critical["levels"]["PASS"]
        assert set(critical) == set(names)
        for cell in edge["cells"]:
            assert all(sum(v.values()) == plan.boundary for v in cell["counts"].values())
        summary = alt["summary"]
        assert summary["cells"] == len(alt["cells"]) == 3 * len(edge["cells"])
        for name in ("K10", *names):
            gap = summary["correct"]["slack"] - summary["correct"][name]
            assert abs(summary["gaps"][name]["gap"] - gap) < 3e-6
        for cell in alt["cells"]:
            assert cell["campaigns"] == plan.alternative == sum(cell["joint"])
            assert all(sum(v) == plan.alternative for v in cell["variants"].values())
            if critical["matched"]["PASS"] == edge["package"]:
                assert cell["variants"]["matched"] == cell["joint"]
    pooled = matched["pooled"]
    assert set(pooled) == {"all", "100", "200"}
    assert "levels" in pooled["200"]["gaps"] and "levels" not in pooled["all"]["gaps"]
    check_curve(sections["curve"])


def test_quick_run_is_coherent(quick: dict[str, Any]) -> None:
    assert quick["quick"] is True and quick["eligible_for_ci"] is False
    assert quick["scored"] == rr.pack()["report_sha256"] and quick["domain"] == rr.DOMAIN
    check_sections(quick, rr.QUICK)
    assert len(quick["sections"]["resim"]["cells"]) == 4
    assert quick["sections"]["resim"]["cells"][-1]["cell"] == rr.MISS.label


def test_a_flagged_cell_is_rechecked(history: Any) -> None:
    pytest.importorskip("scipy")
    pytest.importorskip("agentstats")
    assert history.dtype == bool
    plan = rr.QUICK._replace(batch=60)
    first = rr.simulate(rr.MISS, 60, 60, "test/first")
    first["checks"] = dict(slack_mean_launches=dict(flag=True, z=4.0))
    row = rr.recheck(rr.MISS, 60, plan, first)
    assert row["cell"] == rr.MISS.label and row["flagged"] == ["slack_mean_launches"]
    assert row["second"]["campaigns"] == row["registered"]["campaigns"] == 120
    assert row["mine"]["campaigns"] == 180 and row["fresh"]["campaigns"] == 300
    assert row["study"]["campaigns"] == 300_120 and row["stands"] is False
    assert set(row["checks"]) == set(row["second"]["checks"]) and plain(row)
    # A stress cell has no second generator to ask.
    cell = rr.Cell("primary", "oa-tool", 100, 2, "near_below", "taskwise")
    first = rr.simulate(cell, 60, 60, "test/first") | dict(checks={})
    row = rr.recheck(cell, 60, plan, first)
    assert "registered" not in row and row["study"]["campaigns"] == 60_000


def test_receipts_join_and_the_cli_refuses_to_overwrite(tmp_path: Path) -> None:
    out = tmp_path / "receipt.json"
    rr.main(["--quick", "--only", "curve", "--out", str(out)])
    doc = read(out)
    assert list(doc["sections"]) == ["curve"] and "quick_integers_sha256" not in doc
    with pytest.raises(SystemExit, match="overwrite"):
        rr.main(["--quick", "--only", "curve", "--out", str(out)])
    with pytest.raises(ValueError, match="section"):
        rr.report(rr.QUICK, ["curve", "curve"])
    with pytest.raises(ValueError, match="section"):
        rr.report(rr.QUICK, ["other"])
    other = doc | dict(sections=dict(resim=dict(campaigns=1)))
    joined = rr.join([doc, other])
    assert list(joined["sections"]) == ["resim", "curve"]
    assert rr.SECTIONS == ("resim", "bootstrap", "k10", "matched", "curve")
    with pytest.raises(ValueError, match="twice"):
        rr.join([doc, doc])
    with pytest.raises(ValueError, match="different"):
        rr.join([doc, other | dict(quick=False)])
    assert rr.integers(dict(a=[1, 2.5, True, "x", dict(b=3)])) == [("/a/0", 1), ("/a/4/b", 3)]
    assert list(rr.sizes(5, 2)) == [2, 2, 1]


def read_plan(plan: rr.Plan) -> dict[str, Any]:
    return {k: [list(x) for x in v] if k == "designs" else v for k, v in plan._asdict().items()}


def test_stored_receipt_is_coherent() -> None:
    stored = read(RECEIPT)
    assert stored["version"] == rr.VERSION and stored["domain"] == rr.DOMAIN
    assert stored["quick"] is False and stored["eligible_for_ci"] is False
    assert stored["scored"] == rr.pack()["report_sha256"]
    assert stored["plan"] == read_plan(rr.FULL)
    check_sections(stored, rr.FULL)
    resim = stored["sections"]["resim"]
    cells = [r["cell"] for r in resim["cells"]]
    assert len(cells) == len(set(cells)) == 27 and resim["campaigns"] == 1_600_000
    assert cells[-1] == rr.MISS.label and resim["cells"][-1]["campaigns"] == 300_000
    assert sum("/taskwise" in c for c in cells) == 24 and sum("uniform_m" in c for c in cells) == 4
    assert not any(r["stands"] for r in resim["rechecks"])
    assert stored["sections"]["bootstrap"]["differs"] is False
    k10 = stored["sections"]["k10"]
    assert sum(r["random"]["campaigns"] for r in k10["designs"].values()) >= 2000
    assert all(r["random"]["full"] == 1 for r in k10["designs"].values())
    assert [len(v) for v in k10["rounding_pass_counts"].values()] == [18, 34]
    matched = stored["sections"]["matched"]
    assert [len(r["boundary"]["cells"]) for r in matched["designs"].values()] == [7, 7, 5, 5]
    assert matched["pooled"]["all"]["cells"] == 72
    assert stored["sections"]["curve"] == rr.curve_section(rr.FULL, rr.quiet)


def test_stored_receipt_matches_this_code(quick: dict[str, Any]) -> None:
    assert rr.fingerprint(quick) == read(RECEIPT)["quick_integers_sha256"]
