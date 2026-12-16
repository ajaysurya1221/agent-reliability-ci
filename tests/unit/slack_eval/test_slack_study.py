"""Exercise deterministic selection, multiplicity and raw paired accounting offline."""

from __future__ import annotations

from collections import Counter
from importlib.util import find_spec
from pathlib import Path

import pytest

from bench import slack_eval as ev
from bench import slack_eval_paths as paths
from bench.night_eval_stats import Row


def spec(shape: str = "half_m", reps: int = 20, target: int | None = 1) -> Row:
    return dict(
        shape=shape,
        study="stress",
        stage="primary",
        n=100,
        m=2,
        source="oa-tool",
        layout="taskwise",
        full_agentstats=False,
        reps=reps,
        target=target,
    )


def raw(s: Row, verdict: int) -> Row:
    def counts(k: int, launches: int) -> Row:
        hist = [0] * 42
        hist[launches] = s["reps"]
        v = [0, 0, 0]
        v[k + 1] = s["reps"]
        return dict(zip(ev.stats.ORDER, v, strict=True), launch_hist=hist)

    joint = [0] * 9
    joint[3 * verdict + 4] = s["reps"]
    return dict(
        **s,
        draw_sha256=ev.digest(s),
        methods={"K10": counts(0, 20), paths.BASE: counts(verdict, 19)},
        joint={paths.BASE: {"K10": joint}},
        scalar_checks={"K10": 1, "K10_full": 0, paths.BASE: 1},
    )


def test_complete_grid_and_multiplicity_without_numerical_extras() -> None:
    plan = [r | {"study": "core"} for r in ev.next_eval.core.cells(20, 30)]
    for r in plan.copy():
        if r["shape"] != "identical":
            continue
        for shape, q in paths.night_stress.QUARTERS.items():
            for layout in paths.night_stress.LAYOUTS:
                target = None if q == 4 else -1 if q > 4 else 1
                plan.append(
                    r | dict(study="stress", layout=layout, shape=shape, target=target, reps=40)
                )
    pools = Counter(k for s in plan for k in ev.extra_groups(s))
    assert len(plan) == 1084 and len(pools) == 35
    assert pools["historical/all"] == 144
    assert pools["stress/all"] == 432
    assert pools["stress/with_swap"] == pools["stress/no_swap"] == 216
    assert pools["stress/closest"] == 288
    assert pools["stress/closest/no_swap"] == pools["stress/closest/with_swap"] == 144
    assert pools["stress/effect/near_below"] == pools["stress/layout/taskwise"] == 144
    assert pools["stress/shape/swap_near_above"] == 72
    for d in ev.DESIGN_KEYS:
        prefix = "stress/design/" + d
        assert pools[prefix] == pools[prefix + "/with_swap"] + pools[prefix + "/no_swap"]
    assert ev.allocation(plan, 2)["family_sizes"] == dict(power=1186, cost=4336, error=2544)
    assert ev.allocation(plan, 5)["family_sizes"] == dict(power=1186 * 16, cost=10840, error=6360)


def test_raw_counts_pool_all_draws_and_exclude_boundaries() -> None:
    plan = [spec(), spec("swap_near_above", 60, -1), spec("uniform_m", 80, None)]
    protocol = dict(
        methods=["K10", paths.BASE],
        candidates=[paths.BASE],
        scope="test",
        cells=plan,
        allocation=ev.allocation(plan, 2),
        extra_groups=sorted({k for r in plan for k in ev.extra_groups(r)}),
    )
    doc = dict(protocol=protocol, registration=ev.digest(protocol))
    rows = [raw(plan[0], 1), raw(plan[1], 0), raw(plan[2], 0)]
    report = ev.build_report(doc, "12" * 32, rows)
    pooled = report["breakdown"]["stress/all"]
    assert report["draws"] == 160 and pooled["reps"] == 80
    assert pooled["paired"][paths.BASE]["K10"]["delta"] == 0.25
    assert pooled["metrics"][paths.BASE]["mean"] == 19
    assert report["breakdown"]["stress/no_swap"]["reps"] == 20
    assert report["breakdown"]["stress/with_swap"]["reps"] == 60
    with pytest.raises(ValueError, match="incomplete"):
        ev.build_report(doc, "12" * 32, rows[:-1])
    rows[1]["joint"][paths.BASE]["K10"][4] -= 1
    with pytest.raises(ValueError, match="unmatched"):
        ev.build_report(doc, "12" * 32, rows)


def test_method_allowlist_and_complete_design_selection() -> None:
    assert ev.contenders(paths.NEW, "development", None) == (paths.BASE, *paths.NEW)
    choice = dict(
        seed="10" * 32,
        registration="20" * 32,
        report="30" * 32,
        selected=dict.fromkeys(ev.DESIGN_KEYS, paths.BASE),
    )
    assert ev.contenders(paths.NEW, "scored", choice) == (paths.FINAL,)
    for names, mode, val in (
        ((paths.BASE,), "development", None),
        ((paths.NEW[0],) * 2, "development", None),
        ((), "scored", None),
        ((), "smoke", choice),
        ((), "scored", choice | dict(selected={"100:2": paths.BASE})),
        ((), "scored", choice | dict(selected=dict.fromkeys(ev.DESIGN_KEYS, paths.NEW[0]))),
    ):
        with pytest.raises(ValueError):
            ev.contenders(names, mode, val)
    with pytest.raises(ValueError, match="unknown"):
        paths.model("bench.slack_predict")


def test_cli_separates_registration_execution_and_verification(tmp_path: Path) -> None:
    out = str(tmp_path / "lock.json")
    with pytest.raises(SystemExit):
        ev.main(["--register", "--seed", "12" * 32, "--out", out])
    with pytest.raises(SystemExit):
        ev.main(["--check", out, "--counts", "20", "20", "20"])
    with pytest.raises(SystemExit):
        ev.main(["--register", "--out", out])
    assert not list(tmp_path.iterdir())


@pytest.mark.skipif(find_spec("agentstats") is None, reason="requires isolated validator")
def test_baseline_dispatch_matches_on_identical_draws_and_seed_domains_differ() -> None:
    s = spec("loss1", 12) | dict(
        stage="synthetic", layout="independent", study="core", source="noise10"
    )
    seed = "a1" * 32
    selected = {"100:2": paths.BASE}
    base = paths.cell(s, mode="smoke", seed=seed, candidates=(paths.BASE,), selected={})
    fixed = paths.cell(s, mode="smoke", seed=seed, candidates=(paths.FINAL,), selected=selected)
    assert base["draw_sha256"] == fixed["draw_sha256"]
    assert base["methods"][paths.BASE] == fixed["methods"][paths.FINAL]
    assert base["joint"][paths.BASE] == fixed["joint"][paths.FINAL]
    fresh = paths.cell(s, mode="scored", seed=seed, candidates=(paths.FINAL,), selected=selected)
    assert fresh["draw_sha256"] != base["draw_sha256"]
    pins = ev.inputs((), "smoke")
    assert {
        "bench/slack_eval_paths.py",
        "bench/night_stake_lock.json",
        "src/arci/importers/__init__.py",
        "bench/next_selection.json",
        "bench/edge_predict_lock.json",
    } <= pins.keys()
    assert all(not f.startswith("bench/slack_") or f.startswith("bench/slack_eval") for f in pins)
