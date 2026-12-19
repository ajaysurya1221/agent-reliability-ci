"""One analysis family, deterministic draws and a single preselected contender."""

from __future__ import annotations

from math import log, sqrt
from pathlib import Path

import pytest

from bench import next_eval as ev
from bench.next_eval_paths import stream
from bench.night_eval_stats import Row


def spec(
    stage: str = "primary",
    shape: str = "identical",
    *,
    n: int = 100,
    m: int = 2,
    source: str = "oa-tool",
    layout: str = "whole_round_bootstrap",
    target: int | None = 1,
    reps: int = 2000,
) -> Row:
    return dict(
        stage=stage,
        shape=shape,
        n=n,
        m=m,
        source=source,
        layout=layout,
        target=target,
        reps=reps,
        full_agentstats=False,
        study="stress" if layout in ev.stress.LAYOUTS else "core",
    )


def raw(row: Row) -> Row:
    def values(cost: int, decision: int) -> Row:
        hist = [0] * 42
        hist[cost] = row["reps"]
        counts = [0] * 3
        counts[decision + 1] = row["reps"]
        return dict(zip(ev.stats.ORDER, counts, strict=True), launch_hist=hist)

    reps = row["reps"]
    count = (reps + ev.BATCH - 1) // ev.BATCH
    return dict(
        **row,
        draw_sha256=ev.run.digest(row),
        methods=dict(K10=values(20, 0), night_best=values(19, 1)),
        scalar_checks=dict(K10=count, K10_full=0, night_best=count, night_best_replay=count),
        joint={"night_best": {"K10": [0] * 7 + [reps, 0]}},
    )


def test_modes_and_subsets_fail_closed(tmp_path: Path) -> None:
    assert ev.methods("development", ev.DEVELOPMENT) == (
        "K10",
        "night_best",
        "next_predict",
        "next_stop",
    )
    assert ev.methods("development", ("next_stop",)) == ("K10", "night_best", "next_stop")
    assert ev.methods("smoke", ("night_best",)) == ("K10", "night_best", *ev.REFERENCES)
    assert ev.methods("post_lock", ("next_best",)) == (
        "K10",
        "night_best",
        *ev.REFERENCES,
        "next_best",
    )
    for mode, chosen in (
        ("development", ("other",)),
        ("post_lock", ("next_predict",)),
        ("development", ("next_stop", "next_stop")),
        ("smoke", ("next_best",)),
        ("development", ()),
        ("post_lock", ("night_best", "next_best")),
    ):
        with pytest.raises(ValueError):
            ev.methods(mode, chosen)
    for stage, designs in (("core", ev.DESIGN_KEYS), ("all", ("100:3",))):
        with pytest.raises(ValueError, match="complete grids"):
            ev.grid("post_lock", (5000, 5000, 5000), stage, designs)
    with pytest.raises(ValueError, match="100"):
        ev.grid("smoke", (100, 100, 101), "all", ev.DESIGN_KEYS)
    with pytest.raises(ValueError, match="seed"):
        ev.evaluate({}, "0" * 64, tmp_path, 1)
    with pytest.raises(SystemExit):
        ev.main(["--register", "--seed", "af" * 32, "--out", str(tmp_path / "lock.json")])
    assert not list(tmp_path.iterdir())


def test_domains_change_by_layout_and_phase_not_worker_count() -> None:
    first = spec()
    seed = "cb" * 32
    values = {
        stream(first | dict(study=study, layout=layout), mode, seed)
        for mode in ("smoke", "post_lock", "development")
        for study in ("stress", "core")
        for layout in ("taskwise", "whole_round", "mixture50")
    }
    assert len(values) == 18
    fixed = stream(first, "development", seed)
    assert fixed == stream(first | dict(jobs=7), "development", seed)
    assert fixed != stream(first | dict(source="an-tool"), "development", seed)
    assert fixed != stream(first, "development", "cc" * 32)


@pytest.mark.parametrize(
    ("wins", "losses", "n"), [(0, 0, 200000), (7, 13, 50), (300, 100, 400), (800, 1100, 500000)]
)
def test_variance_bound_and_bernstein_inversion(wins: int, losses: int, n: int) -> None:
    delta = 2.4e-6
    lower, u = ev.pooled_bound(wins, losses, n, delta)
    assert (wins + losses) / n <= u <= 1
    tail = log(4 / delta)
    if u < 1:
        assert 2 * n * (u - (wins + losses) / n) ** 2 == pytest.approx(tail)
    if lower > -1:
        radius = (wins - losses) / n - lower
        assert n * radius**2 / (2 * u + 4 * radius / 3) == pytest.approx(tail)
    for bad in ((n, 1, n, delta), (1, 0, 0, delta), (-1, 0, n, delta), (0, 0, n, 0)):
        with pytest.raises(ValueError):
            ev.pooled_bound(*bad)


def test_one_family_counts_include_groups_and_two_cost_directions() -> None:
    plan: list[Row] = []
    common = ("identical", "swap_zero", "uniform_2m", "conc_det_2m")
    for n, m in ev.DESIGNS:
        for index in range(7 if n == 100 else 5):
            main = index < 2
            source = f"panel{index}"
            for shape in (
                *common,
                *(("swap50", "swap75", "swap90", "swap95", "mixed1", "mixed2") if main else ()),
            ):
                stage = (
                    "primary" if main and shape in common else "challenge" if main else "transfer"
                )
                plan.append(spec(stage, shape, n=n, m=m, source=source))
            for layout in ev.stress.LAYOUTS:
                for shape, q in ev.stress.QUARTERS.items():
                    plan.append(
                        spec(
                            "primary" if main else "transfer",
                            shape,
                            n=n,
                            m=m,
                            source=source,
                            layout=layout,
                            target=None if q == 4 else 1,
                        )
                    )
        for noise in range(10):
            for i in range(9):
                plan.append(
                    spec(
                        "synthetic",
                        f"loss{i}",
                        n=n,
                        m=m,
                        layout="independent",
                        source=f"noise{noise}",
                        target=None if i == 4 else 1,
                    )
                )
        plan.append(
            spec(
                "heterogeneous",
                "heterogeneous",
                n=n,
                m=m,
                layout="independent",
                source="persistent",
                target=None,
            )
        )
    power = [r for r in plan if r["target"] is not None]
    keys = {k for r in power for k in ev.groups(r)}
    assert len(plan) == 1084 and len(power) == 896
    assert len(keys) == 153 + 87 + 15
    assert {
        "challenge/intermittent",
        "challenge/design/200:2/intermittent",
        "primary/no_swap",
        "transfer/no_swap",
    } <= keys
    assert "primary/no_swap" not in ev.groups(spec(shape="swap_zero"))
    assert "challenge/intermittent" not in ev.groups(spec("challenge", "mixed1"))
    for row in plan:
        if row["study"] == "stress":
            assert all(k.startswith("stress/") and row["layout"] in k for k in ev.groups(row))
    for methods, candidates in ((4, 2), (7, 1)):
        allocation = ev.allocation(plan, methods, candidates)
        assert allocation["family_sizes"] == dict(
            power=(896 + 255) * candidates * (methods - 1),
            cost=2 * 1084 * methods,
            error=(896 + 188 * 2) * methods,
        )
        for key, count in allocation["family_sizes"].items():
            assert count * allocation["per_test"][key] == pytest.approx(ev.stats.ALPHA[key])


def test_reconstructed_aggregates_count_every_draw_and_audit() -> None:
    cells = [
        spec("challenge", "swap50", reps=2000),
        spec("challenge", "swap90", reps=3000),
        spec(shape="uniform_m", layout="taskwise", target=None),
    ]
    p: Row = dict(
        cells=cells,
        methods=["K10", "night_best"],
        candidates=["night_best"],
        scope="fixture",
        allocation=ev.allocation(cells, 2, 1),
    )
    rows = [raw(r) for r in cells]
    # Convert a second endpoint to ties, to distinguish weighting by draws
    # from weighting by cells. Only zero/full binomial limits are used here.
    rows[1]["methods"]["night_best"].update(PASS=0, INC=3000)
    rows[1]["joint"]["night_best"]["K10"] = [0] * 4 + [3000] + [0] * 4
    analysis = ev.analyze(rows, p)
    group = analysis["breakdown"]["challenge/intermittent"]
    assert group["cells"] == 2 and group["reps"] == 5000
    paired = group["paired"]["night_best"]["K10"]
    assert paired["delta"] == 0.4 and paired["wins"] == 2000 and paired["ties"] == 3000
    alpha = p["allocation"]["per_test"]["power"]
    limits = paired["lower_components"]
    assert limits["hoeffding"] == pytest.approx(0.4 - sqrt(2 * log(2 / alpha) / 5000))
    assert limits["pooled_bernstein"] == ev.pooled_bound(2000, 0, 5000, alpha)[0]
    assert paired["lower"] == max(limits.values())
    assert not analysis["rows"][2]["paired"]
    assert analysis["overview"]["night_best"]["wrong_upper_failures"] == 1
    assert analysis["scalar_checks"]["K10"] == 4
    with pytest.raises(ValueError, match="incomplete"):
        ev.analyze(rows[:2], p)
    with pytest.raises(ValueError, match="duplicate"):
        ev.analyze([rows[0], rows[0], rows[2]], p)
    with pytest.raises(ValueError, match="cell mismatch"):
        ev.analyze(rows[::-1], p)
    rows[1]["scalar_checks"]["K10"] = 1
    with pytest.raises(ValueError, match="audit"):
        ev.analyze(rows, p)


def test_reanalysis_rejects_changed_protocol_before_loading_a_candidate() -> None:
    protocol = dict(mode="smoke", candidates=["night_best"])
    pin = ev.run.digest(protocol)
    altered = dict(protocol=protocol | {"mode": "post_lock"}, registration=pin)
    with pytest.raises(ValueError, match="registration"):
        ev.verify_report(altered)


def test_discordant_reciprocal_matches_must_be_consistent() -> None:
    row = raw(spec(reps=3))
    for c in ("night_best", "next_stop"):
        row["methods"][c] = row["methods"]["night_best"] | dict(PASS=1, BLOCK=1, INC=1)
        row["joint"][c] = {"K10": [0, 1, 0] * 3}
    row["joint"]["night_best"]["next_stop"] = [1, 0, 0, 0, 1, 0, 0, 0, 1]
    row["joint"]["next_stop"]["night_best"] = [0, 0, 1, 0, 1, 0, 1, 0, 0]
    row["scalar_checks"].update(next_stop=1, next_stop_replay=1)
    p = dict(candidates=["next_stop", "night_best"], methods=["K10", "night_best", "next_stop"])
    with pytest.raises(ValueError, match="reciprocal"):
        ev.validate(row, p)
