"""The registered selection rule, the seed rule and the frozen suite, without numerics."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import pytest

from bench import apex_eval as ev
from bench import apex_oof as oof
from bench import apex_select as select
from bench import apex_summary as summary
from bench.night_eval_stats import Row

DESIGNS = ((100, 2), (100, 3), (200, 2), (200, 3))
REPS = 100_000
OTHER = "shift(1,1)"
# In campaigns out of REPS: 100 campaigns are 0.1 points.
QUIET, SWAP, PANEL = "half_m", "swap_half_m", "identical"


def one(n: int, m: int, shape: str, legs: dict[str, tuple[int, int, int]], reps: int = REPS) -> Row:
    """A setting where PASS is correct. Each leg is (only it right, only K10 right, mean x 100)."""
    historical = shape == PANEL
    right = reps // 2
    row: Row = dict(
        stage="primary",
        source="oa-tool",
        n=n,
        m=m,
        shape=shape,
        layout="whole_round_bootstrap" if historical else "taskwise",
        study="core" if historical else "stress",
        target=1,
        reps=reps,
        full_agentstats=False,
    )
    flat = [0] * 42
    flat[20] = reps
    methods: Row = {"K10": dict(BLOCK=0, INC=reps - right, PASS=right, launch_hist=flat)}
    joint: Row = {}
    for name, (wins, losses, cost) in legs.items():
        both = right - losses
        table = [0] * 9
        table[8], table[7], table[5] = both, wins, losses
        table[4] = reps - both - wins - losses
        late = (cost - 1900) * reps // 200
        hist = [0] * 42
        hist[19], hist[21] = reps - late, late
        methods[name] = dict(BLOCK=0, INC=reps - both - wins, PASS=both + wins, launch_hist=hist)
        joint[name] = {"K10": table}
    return dict(**row, methods=methods, joint=joint)


Gaps = dict[tuple[int, int, str, str], tuple[int, int, int]]


def study(
    changes: Gaps,
    usual: dict[str, tuple[int, int, int]],
    total: int = REPS,
    basis: str = "estimate",
) -> Row:
    """Four designs, two candidates and three settings each. `changes` overrides one leg."""
    rows = []
    for n, m in DESIGNS:
        for shape in (QUIET, SWAP, PANEL):
            legs = {
                name: changes.get((n, m, shape, name), usual[shape])
                for name in ("slack_stop", OTHER)
            }
            rows.append(one(n, m, shape, legs))
    names = ["slack_stop", OTHER]
    keys = [f"{n}:{m}" for n, m in DESIGNS]
    cells = [{k: r[k] for k in r if k not in ("methods", "joint")} for r in rows]
    protocol = dict(
        phase="development",
        evidence=False,
        legs=dict.fromkeys(keys, names),
        stage2=dict(limit=-0.0045, band=0.006, total=total, basis=basis),
        deep=dict(below=-0.0015, reps=1000),
        allocation=dict(per_test=dict(power=0.015 / 1186)),
        candidates={k: dict(names=names, digests=dict.fromkeys(names, "aa" * 32)) for k in keys},
        cells=cells,
    )
    return dict(
        protocol=protocol, rows=rows, pack_sha256="11" * 32, registration="22" * 32, seed="33" * 32
    )


# No swap -2.0 points, with swap +10.0, historical +1.0, mean cost 19.00.
USUAL = {QUIET: (0, 2000, 1900), SWAP: (10000, 0, 1900), PANEL: (1000, 0, 1900)}
BASE = dict.fromkeys(ev.DESIGN_KEYS, "slack_stop")


def test_seed_is_the_hash_of_the_digest_followed_by_the_randomness() -> None:
    assert (
        ev.derive("ab" * 32, "cd" * 32)
        == "dcd7d37b4a82f5161c1ad6968b78c29b905c3af1fd251401ab26d45b6a9c9977"
    )
    assert ev.derive("ab" * 32, "cd" * 32) != ev.derive("ab" * 32, "cd" * 31 + "ce")
    for digest, randomness in (
        ("ab" * 31, "cd" * 32),
        ("AB" * 32, "cd" * 32),
        ("ab" * 32, "CD" * 32),
        ("ab" * 32, "cd" * 15),
        ("ab" * 32, "cd" * 16 + "c"),
        ("ab" * 32, ""),
    ):
        with pytest.raises(ValueError):
            ev.derive(digest, randomness)


def test_ties_go_to_the_previous_policy_and_every_map_is_ranked() -> None:
    choice = select.rank(study({}, USUAL))
    assert choice["selected"] == BASE and choice["maps"] == 16
    assert choice["passes_all"] and choice["first_failure"] is None
    assert choice["criteria"]["rank"] == choice["previous"]["rank"] == 1
    assert choice["criteria"]["peak"] == 19.0
    assert choice["criteria"]["stress"] == pytest.approx(0.04)
    assert choice["criteria"]["no_swap"] == pytest.approx(-0.02)
    assert choice["criteria"]["weakest_endpoint"] == pytest.approx(0.01)
    assert [r["rank"] for r in choice["ranking"]] == list(range(1, 17))
    assert not choice["complete"] and choice["deep"] == [] and choice["critical"] == {}


def test_the_gap_without_swaps_decides_among_maps_that_pass() -> None:
    choice = select.rank(study({(100, 2, QUIET, OTHER): (0, 1000, 1900)}, USUAL))
    assert choice["selected"] == BASE | {"100:2": OTHER}
    assert choice["criteria"]["no_swap"] == pytest.approx(-0.0175)
    assert choice["previous"]["rank"] == 9


def test_peak_cost_comes_first() -> None:
    better = (0, 1000, 1900)
    first = study(
        {
            (100, 2, QUIET, OTHER): better,
            (100, 2, SWAP, OTHER): (10000, 0, 1976),
            (100, 3, QUIET, OTHER): better,
            (100, 3, SWAP, OTHER): (10000, 0, 1974),
        },
        USUAL,
    )
    choice = select.rank(first)
    assert choice["selected"] == BASE | {"100:3": OTHER}
    assert choice["criteria"]["peak"] == pytest.approx(19.74)
    worst = choice["ranking"][-1]
    assert worst["first_failure"] == 1 and worst["violations"][0] == pytest.approx(0.01)
    # A candidate over the cost limit is out of contention for the second stage.
    assert select.schedule(first)["contention"]["100:2"] == ["slack_stop"]


def test_the_pooled_gap_is_a_property_of_the_map() -> None:
    usual = USUAL | {SWAP: (3400, 0, 1900)}
    first = study(
        {
            (100, 2, QUIET, OTHER): (0, 1000, 1900),
            (100, 2, SWAP, OTHER): (1000, 0, 1900),
            (100, 3, QUIET, OTHER): (0, 1500, 1900),
            (100, 3, SWAP, OTHER): (3000, 0, 1900),
        },
        usual,
    )
    choice = select.rank(first)
    # 100:2 alone would lower the pooled gap to 0.525 points, below the 0.60 required.
    assert choice["selected"] == BASE | {"100:3": OTHER}
    assert choice["criteria"]["stress"] == pytest.approx(0.007125)
    both = next(r for r in choice["ranking"] if r["selected"] == BASE | {"100:2": OTHER})
    assert both["first_failure"] == 2 and both["violations"][1] == pytest.approx(0.00075)


def test_every_historical_bound_has_to_clear_and_the_second_stage_can_clear_it() -> None:
    changes: Gaps = {
        (100, 2, QUIET, OTHER): (0, 1000, 1900),
        (100, 2, PANEL, OTHER): (0, 500, 1900),
        (200, 3, QUIET, OTHER): (0, 1000, 1900),
        (200, 3, PANEL, OTHER): (0, 2000, 1900),
    }
    closed = select.rank(study(changes, USUAL))
    assert closed["selected"] == BASE
    assert closed["second_stage"]["settings"] == []
    first = study(changes, USUAL, total=4 * REPS)
    plan = select.schedule(first)
    # -0.5 points is open, -2.0 points has failed for good, +1.0 is clear.
    assert [(s["label"], s["triggers"]) for s in plan["settings"]] == [
        ("primary/oa-tool/100/2/identical/whole_round_bootstrap", [OTHER])
    ]
    assert plan["settings"][0]["spec"]["reps"] == 3 * REPS and plan["draws"] == 3 * REPS
    with pytest.raises(ValueError, match="second stage is required"):
        select.rank(first)

    def second(wins: int, losses: int) -> Row:
        legs = {"slack_stop": (3000, 0, 1900), OTHER: (wins, losses, 1900)}
        return dict(
            protocol=dict(phase="development2", arguments=dict(schedule=plan)),
            rows=[one(100, 2, PANEL, legs, 3 * REPS)],
            pack_sha256="44" * 32,
            registration="55" * 32,
            seed="66" * 32,
        )

    good = select.rank(first, second(4500, 0))
    assert good["selected"] == BASE | {"100:2": OTHER}
    guard = next(g for g in good["guards"] if g["status"] == "second stage")
    assert guard["draws"] == 4 * REPS and guard["estimate"] == pytest.approx(0.01)
    assert guard["first_estimate"] == pytest.approx(-0.005) and guard["first_lower"] < -0.0045
    bad = select.rank(first, second(0, 1500))
    assert bad["selected"] == BASE
    other = bad["candidates"]["100:2"][OTHER]
    assert other["guard"] < -0.0045 and other["guard_setting"].startswith("primary/oa-tool/100/2")
    with pytest.raises(ValueError, match="does not follow"):
        stale = dict(phase="development2", arguments=dict(schedule={}))
        select.rank(first, second(0, 0) | dict(protocol=stale))
    # That setting is open under both readings of the band. A setting with a wide
    # first-stage bound is open by its estimate only, which the schedule records.
    assert plan["settings"][0]["bound_within_band"] == [OTHER]
    noisy: Gaps = {(100, 2, PANEL, OTHER): (20500, 21000, 1900)}
    wide = select.schedule(study(noisy, USUAL, total=4 * REPS))
    assert [s["bound_within_band"] for s in wide["settings"]] == [[]]
    literal = study(noisy, USUAL, total=4 * REPS, basis="bound")
    assert select.schedule(literal)["settings"] == []
    assert select.rank(literal)["candidates"]["100:2"][OTHER]["guard"] < -0.0105


def test_the_weakest_endpoint_is_pooled_over_the_designs() -> None:
    usual = USUAL | {PANEL: (200, 0, 1900)}
    choice = select.rank(
        study(
            {(100, 2, QUIET, OTHER): (0, 1000, 1900), (100, 2, PANEL, OTHER): (0, 100, 1900)}, usual
        )
    )
    assert choice["selected"] == BASE
    assert choice["criteria"]["weakest_endpoint"] == pytest.approx(0.002)
    assert choice["criteria"]["weakest_endpoint_name"] == "primary/endpoint/identical"
    beaten = next(r for r in choice["ranking"] if r["selected"] == BASE | {"100:2": OTHER})
    assert beaten["passes"] == [True, True, True, False]
    assert beaten["violations"][3] == pytest.approx(0.0015 - 0.00125)


def test_a_failing_map_is_ranked_by_its_first_violation() -> None:
    usual = USUAL | {SWAP: (2400, 0, 1900)}
    lifted = {(100, 2, SWAP, OTHER): (3000, 0, 1900)}
    choice = select.rank(study(lifted, usual))
    # Every map misses the pooled gap. The smallest shortfall wins.
    assert not choice["passes_all"] and choice["first_failure"] == select.CRITERIA[1]
    assert choice["selected"] == BASE | {"100:2": OTHER}
    assert choice["criteria"]["violations"][1] == pytest.approx(0.006 - 0.00275)
    assert choice["previous"]["violations"][1] == pytest.approx(0.004)
    # A map that meets the pooled gap and misses a later criterion ranks above them all.
    changes: Gaps = {(n, m, SWAP, OTHER): (3400, 0, 1900) for n, m in DESIGNS}
    changes[100, 2, PANEL, OTHER] = (0, 500, 1900)
    later = select.rank(study(changes, usual))
    assert set(later["selected"].values()) == {OTHER}
    assert later["first_failure"] == select.CRITERIA[2]
    assert later["criteria"]["passes"] == [True, True, False, True]
    assert later["ranking"][1]["first_failure"] == 2


def test_near_guard_settings_of_the_selected_map_go_to_the_precision_run() -> None:
    usual = USUAL | {PANEL: (0, 200, 1900)}
    choice = select.rank(study({(200, 2, PANEL, "slack_stop"): (0, 100, 1900)}, usual))
    assert [d["label"].split("/")[2:4] for d in choice["deep"]] == [
        ["100", "2"],
        ["100", "3"],
        ["200", "3"],
    ]
    assert all(d["spec"]["reps"] == 1000 and d["estimate"] == -0.002 for d in choice["deep"])


def test_the_suite_has_the_cells_the_protocol_lists() -> None:
    cells = oof.cells()
    assert len(cells) == 236 and all(c["reps"] == 20_000 for c in cells)
    assert Counter(c["family"] for c in cells)["concentrated"] == 20
    dropped = [c for c in cells if c["family"] == "concentrated" and (c["n"], c["m"]) == (100, 3)]
    assert [(c["quarters"], c["lose"]) for c in dropped] == [(8, 6), (8, 6)]
    swaps = {(c["n"], c["m"], c["swap"]) for c in cells if c["family"] == "swap_size"}
    assert swaps == {
        (100, 2, 2),
        (100, 2, 8),
        (100, 3, 3),
        (100, 3, 12),
        (200, 2, 4),
        (200, 2, 16),
        (200, 3, 6),
        (200, 3, 24),
    }
    assert Counter(c["target"] for c in cells if c["family"] == "unbalanced") == {None: 8, -1: 8}
    assert Counter(c["target"] for c in cells if c["family"] == "loss_curve") == {
        1: 64,
        None: 16,
        -1: 48,
    }
    for name, n, counts in (
        ("A", 100, (70, 15, 15)),
        ("B", 200, (160, 32, 8)),
        ("D", 100, (80, 20)),
    ):
        rates = oof.population(name, n)
        assert tuple(Counter(rates).values()) == counts and len(rates) == n
    assert oof.population("A", 200)[-1] == 2 / 3 and oof.population("D", 200)[0] == 0.9969
    with pytest.raises(ValueError):
        oof.stream(cells[0], "apex/1/scored", "ab" * 32)


def test_a_study_phase_cannot_change_its_counts_or_rules() -> None:
    with pytest.raises(ValueError):
        ev.arguments("development", "development", 7, counts=(20_000, 8_000, 8_000))
    with pytest.raises(ValueError):
        ev.arguments("development", "development", 7, per=1)
    with pytest.raises(ValueError):
        ev.arguments("development", "development", 7, stage2_total=100_000)
    with pytest.raises(ValueError):
        ev.arguments("development", "development", 7, deep_reps=10)
    args = ev.arguments("development", "development", 7)
    assert (
        args["counts"] == [20_000] * 3 and args["stage2"] == ev.STAGE2 and args["deep"] == ev.DEEP
    )
    assert dict(limit=-0.0045, band=0.006, total=700_000, basis="estimate") == ev.STAGE2
    assert dict(below=-0.0015, reps=3_000_000) == ev.DEEP
    with pytest.raises(ValueError):
        ev.arguments("scored", "scored", 7)
    with pytest.raises(ValueError):
        ev.arguments("development", "scored", 7)
    with pytest.raises(ValueError):
        ev.arguments("tuning", "development2", 7)
    trial = ev.arguments("tuning", "development", 0, counts=(40, 40, 40), per=1, stage2_total=0)
    assert trial["stage2"]["total"] == 0 and trial["per"] == 1


def test_domains_keep_trials_inside_the_tuning_domain() -> None:
    paths = ev.paths
    assert paths.domain("development") == "apex/1/development"
    assert paths.domain("deep") == "apex/1/deep"
    assert paths.domain("tuning", "scored") == "apex-tuning/3/tuning/scored"
    assert paths.domain("smoke", "development2") == "apex-tuning/3/smoke/development2"
    for mode, phase in (("tuning", None), ("scored", "development"), ("oof", None)):
        with pytest.raises(ValueError):
            paths.domain(mode, phase)
    assert ev.located(Path("x"), "scored", "development", "pack") == Path(
        "x/apex_development.json.gz"
    )
    assert ev.located(Path("x"), "deep", "deep", "choice") == Path("x/apex_choice.json")
    assert ev.located(Path("x"), "tuning", "scored", "registration") == Path(
        "x/apex_tuning_scored_registration.json"
    )


def test_cli_refuses_to_mix_registration_and_execution(tmp_path: Path) -> None:
    out = str(tmp_path)
    with pytest.raises(SystemExit):
        ev.main(
            ["register", "development", "--randomness", "ab" * 32, "--round", "1", "--dir", out]
        )
    with pytest.raises(SystemExit):
        ev.main(["run", "development", "--round", "1", "--dir", out])
    with pytest.raises(SystemExit):
        ev.main(["run", "tuning", "--randomness", "ab" * 32, "--dir", out])
    with pytest.raises(SystemExit):
        ev.main(["register", "development", "--dir", out])
    # Without a registration nothing runs.
    tail = ["--randomness", "ab" * 32, "--checkpoints", out + "/c", "--dir", out]
    assert ev.main(["run", "development", *tail]) == 3
    assert oof.main(["run", *tail]) == 3
    assert not list(tmp_path.iterdir())


def edge(n: int, layout: str, passes: int, blocks: int, shape: str = "loss4") -> Row:
    """An exact-margin setting with the given committed-coin credit, in campaigns of REPS."""
    coin: Row = dict.fromkeys(ev.extra.COIN, 0.0)
    coin.update(net_PASS=float(passes), raw_PASS=float(passes))
    coin.update(net_BLOCK=float(blocks), raw_BLOCK=float(blocks))
    flat = [0] * 42
    flat[20] = REPS
    leg = dict(BLOCK=blocks // 2, INC=REPS - passes // 2 - blocks // 2, PASS=passes // 2)
    return dict(
        stage="core",
        source="noise50",
        n=n,
        m=2,
        shape=shape,
        layout=layout,
        study="stress" if layout != "independent" else "core",
        target=None,
        reps=REPS,
        coin=coin,
        methods={"K10": dict(leg, launch_hist=flat), "apex": dict(leg, launch_hist=flat)},
    )


def test_boundary_rates_are_judged_against_the_bound_of_their_task_count() -> None:
    # 100 tasks: bound 1/40 for both. 200 tasks: 1/72 for PASS and 1/50 for BLOCK.
    rows = [
        edge(100, "whole_round", 1430, 1000),
        edge(200, "whole_round", 1340, 2060),
        edge(200, "whole_round", 1500, 900, "loss0"),
        edge(100, "taskwise", 2340, 2600),
        edge(200, "taskwise", 1200, 1520),
    ]
    found = summary.coin(dict(rows=rows))
    table = found["boundary_maximum_rates"]
    assert set(table) == {"whole_round", "taskwise"}
    assert set(table["whole_round"]) == set(table["taskwise"]) == {"100", "200"}
    small, large = table["whole_round"]["100"], table["whole_round"]["200"]
    assert small["cells"] == 1 and large["cells"] == 2 and not large["bound_guaranteed"]
    assert small["PASS"]["rate"] == pytest.approx(0.0143) and small["PASS"]["bound"] == 1 / 40
    assert small["PASS"]["ratio"] == pytest.approx(0.572)
    assert small["PASS"]["settings_above_bound"] == 0
    # The larger raw rate at 100 tasks does not hide the setting over 1/72 at 200 tasks.
    assert large["PASS"]["rate"] == pytest.approx(0.015) and large["PASS"]["bound"] == 1 / 72
    assert large["PASS"]["ratio"] == pytest.approx(1.08)
    assert large["PASS"]["setting"] == "core/noise50/200/2/loss0/whole_round"
    assert large["PASS"]["settings_above_bound"] == 1
    assert large["PASS"]["deterministic"] == pytest.approx(0.0075)
    assert large["BLOCK"]["rate"] == pytest.approx(0.0206) and large["BLOCK"]["bound"] == 1 / 50
    assert large["BLOCK"]["setting"] == "core/noise50/200/2/loss4/whole_round"
    assert table["taskwise"]["100"]["bound_guaranteed"]
    assert table["taskwise"]["200"]["BLOCK"]["ratio"] == pytest.approx(0.76)
    above = found["boundary_settings_above_bound"]
    assert [
        (v["tasks"], v["layout"], v["direction"], v["setting"].split("/")[4]) for v in above
    ] == [
        (100, "taskwise", "BLOCK", "loss4"),
        (200, "whole_round", "PASS", "loss0"),
        (200, "whole_round", "BLOCK", "loss4"),
    ]
    assert [v["bound_guaranteed"] for v in above] == [True, False, False]
    assert all(v["ratio"] > 1 and v["rate"] > v["bound"] for v in above)
    # The 1/40 sensitivity at 200 tasks has one bound for both directions.
    unit = summary.edges(rows, lambda r, side: r["coin"]["net_" + side] / REPS, summary.UNIT_BOUNDS)
    assert set(unit["layouts"]["whole_round"]) == {"200"} and unit["above_bound"] == []
    assert unit["layouts"]["whole_round"]["200"]["PASS"]["bound"] == 1 / 40


def test_a_missing_supplement_pack_is_named() -> None:
    wanted, empty = dict(deep=[dict(label="x")]), dict(deep=[])
    pack: Row = {}
    assert summary.absent(wanted, None, None) == ["deep", "out_of_family"]
    assert summary.absent(wanted, pack, None) == ["out_of_family"]
    assert summary.absent(wanted, None, pack) == ["deep"]
    assert summary.absent(empty, None, None) == ["out_of_family"]
    assert summary.absent(empty, None, pack) == summary.absent(wanted, pack, pack) == []
    assert summary.SUPPLEMENT_PACKS == ("deep", "out_of_family")


def test_the_summary_is_pinned_by_every_registration() -> None:
    assert "bench/apex_summary.py" in ev.ROOTS and "bench/APEX_PROTOCOL.md" in ev.ROOTS
    assert set(ev.ROOTS) < set(oof.ROOTS) and "bench/apex_oof.py" in oof.ROOTS
