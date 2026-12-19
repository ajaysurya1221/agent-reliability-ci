"""The Apex harness on tuning draws: same benchmark, pinned registrations, exact resumes.

Every draw here comes from the domain apex-tuning/3. Nothing measured is evidence.
"""

from __future__ import annotations

import shutil
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from importlib.util import find_spec
from pathlib import Path
from typing import Any

import pytest

from bench import apex_eval as ev
from bench import apex_eval_paths as paths
from bench import apex_oof as oof
from bench import apex_select as select
from bench import apex_summary as summary
from bench import next_eval, next_eval_paths, slack_eval
from bench import slack_eval_paths as prior
from bench.night_eval_stats import ORDER, Row
from bench.tuned.archive import dump, read


def ready() -> bool:
    if find_spec("agentstats") is None:
        return False
    try:
        return paths.stop().candidates(100, 2)[0] == paths.BASE
    except (OSError, ValueError, KeyError):
        return False


pytestmark = pytest.mark.skipif(
    not ready(), reason="requires the isolated validator and the candidate lock"
)
TRIAL = "smoke"


def fresh(name: str) -> str:
    return sha256(f"apex-tuning/3/harness-test/{name}".encode("ascii")).hexdigest()


def right(rows: list[Row], leg: str) -> int:
    return sum(r["methods"][leg][ORDER[r["target"] + 1]] for r in rows)


def cost(r: Row, leg: str) -> float:
    return sum(i * c for i, c in enumerate(r["methods"][leg]["launch_hist"])) / r["reps"]


def test_the_plan_is_the_previous_study_s_plan() -> None:
    theirs = next_eval.grid("post_lock", (300_000, 60_000, 60_000), "all", slack_eval.DESIGN_KEYS)
    scored = ev.plan(ev.COUNTS["scored"])
    assert scored == theirs and len(scored) == 1084
    assert Counter(r["reps"] for r in scored) == {300_000: 144, 60_000: 940}
    assert sum(r["reps"] for r in scored) == 99_600_000
    development = ev.plan(ev.COUNTS["development"])
    assert [r | dict(reps=0) for r in development] == [r | dict(reps=0) for r in theirs]
    assert {r["reps"] for r in development} == {20_000}
    assert sum(r["reps"] for r in development) == 21_680_000
    assert Counter(map(ev.kind, scored)) == dict(historical=144, synthetic=364, stress=576)
    # The weights: the same pooled groups and the previous scored study's allocation.
    assert ev.allocation() == slack_eval.allocation(theirs, 2)
    assert ev.allocation()["family_sizes"] == dict(power=1186, cost=4336, error=2544)
    groups = Counter(k for r in scored for k in slack_eval.extra_groups(r))
    assert len(groups) == 35 and groups["stress/all"] == 432 and groups["historical/all"] == 144
    assert groups["stress/no_swap"] == groups["stress/with_swap"] == 216
    part = ev.subset(scored, 1)
    assert len(part) == 60 and {(r["n"], r["m"]) for r in part} == set(next_eval.DESIGNS)
    assert {r["layout"] for r in part} == {r["layout"] for r in scored}


def test_k10_and_the_previous_policy_match_the_previous_cell_on_the_same_stream(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The previous study's seed format is not used. Its cell is pointed at the tuning
    # domain, so that both cells start from one generator state on a seed made here.
    monkeypatch.setattr(prior, "VERSION", "apex-tuning/3/smoke")
    seed = fresh("streams")
    module = paths.stop()
    legs = {f"{n}:{m}": list(module.candidates(n, m)) for n, m in next_eval.DESIGNS}
    last = {k: v[-1] for k, v in legs.items()}
    cells = ev.subset(ev.plan((40, 40, 40)), 1)[::5]
    cells.append(next(r for r in ev.plan((2100, 2100, 2100)) if r["layout"] == "taskwise"))
    assert {ev.kind(r) for r in cells} == {"historical", "synthetic", "stress"}
    for spec in cells:
        assert paths.stream(spec, TRIAL, seed, "development") == next_eval_paths.stream(
            spec, prior.VERSION + "/development", seed
        )
        old = prior.cell(spec, mode="development", seed=seed, candidates=(paths.BASE,), selected={})
        wide = paths.cell(spec, mode=TRIAL, phase="development", seed=seed, legs=legs)
        narrow = paths.cell(
            spec, mode=TRIAL, phase="development", seed=seed, selected=last, supplements=True
        )
        assert old["draw_sha256"] == wide["draw_sha256"] == narrow["draw_sha256"]
        for leg in (paths.K10, paths.BASE):
            assert old["methods"][leg] == wide["methods"][leg] == narrow["methods"][leg]
        table = old["joint"][paths.BASE][paths.K10]
        assert table == wide["joint"][paths.BASE][paths.K10]
        assert table == narrow["joint"][paths.BASE][paths.K10]
        assert list(wide["methods"]) == [paths.K10, *legs[f"{spec['n']}:{spec['m']}"]]
        assert narrow["methods"][paths.FINAL] == wide["methods"][last[f"{spec['n']}:{spec['m']}"]]
        assert (paths.UNIT in narrow["methods"]) == (spec["n"] == 200)
        assert set(narrow["coin"]) == set(ev.extra.COIN)
    spec = cells[0]
    here = paths.cell(spec, mode=TRIAL, phase="development", seed=seed, legs=legs)
    other = paths.cell(spec, mode="tuning", phase="development", seed=seed, legs=legs)
    again = paths.cell(spec, mode=TRIAL, phase="scored", seed=seed, legs=legs)
    assert len({other["draw_sha256"], again["draw_sha256"], here["draw_sha256"]}) == 3


@pytest.fixture(scope="module")
def study(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """One small pass through every phase, all on trial streams."""
    d = tmp_path_factory.mktemp("apex")
    size = ["--counts", "8", "8", "8", "--per", "1"]

    def go(action: str, phase: str, *more: str) -> None:
        assert ev.main([action, TRIAL, "--phase", phase, "--dir", str(d), *more]) == 0

    def run(phase: str) -> None:
        go(
            "run",
            phase,
            "--randomness",
            fresh(phase),
            "--jobs",
            "1",
            "--checkpoints",
            str(d / phase),
        )

    go(
        "register",
        "development",
        "--round",
        "0",
        *size,
        "--stage2-total",
        "20",
        "--deep-reps",
        "10",
    )
    run("development")
    go("register", "development2", "--round", "0")
    run("development2")
    assert select.main(["--trial", TRIAL, "--dir", str(d)]) == 0
    go("register", "scored", "--round", "0", *size)
    run("scored")
    go("register", "deep", "--round", "0")
    run("deep")
    return d


def test_a_registration_refuses_tampering_and_changed_inputs(
    study: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    doc = read(ev.located(study, TRIAL, "development", "registration"))
    p = ev.verify(doc)
    assert p["domain"] == "apex-tuning/3/smoke/development" and not p["evidence"]
    assert {"bench/apex_eval.py", "bench/APEX_PROTOCOL.md", "bench/slack_eval.py"} <= set(
        p["sources"]
    )
    assert set(paths.stop().INPUTS) <= set(p["sources"])
    # The summary decides the pass flags and the exit code, so every phase pins it, and
    # with it the out-of-family module it reads.
    assert "bench/apex_summary.py" in p["roots"]
    for ref in ("bench/apex_summary.py", "bench/apex_oof.py"):
        raw = (ev.run.ROOT / ref).read_bytes().replace(b"\r\n", b"\n")
        assert p["sources"][ref] == sha256(raw).hexdigest()
    assert p["choice_sha256"] if "choice" in p["arguments"] else "choice_sha256" not in p
    assert p["allocation"]["family_sizes"] == dict(power=1186, cost=4336, error=2544)
    bad = deepcopy(doc)
    bad["protocol"]["cells"][0]["reps"] += 1
    with pytest.raises(ValueError, match="digest does not verify"):
        ev.verify(bad)
    bad["registration"] = ev.digest(bad["protocol"])
    with pytest.raises(ValueError, match="changed registration or inputs"):
        ev.verify(bad)
    moved = deepcopy(doc)
    moved["protocol"]["arguments"]["round"] += 1
    moved["protocol"]["randomness"]["round"] += 1
    moved["registration"] = ev.digest(moved["protocol"])
    ev.verify(moved)
    assert ev.derive(moved["registration"], fresh("x")) != ev.derive(
        doc["registration"], fresh("x")
    )
    pins = ev.inputs()
    changed = pins | {"bench/apex_summary.py": "0" * 64}

    def stale(roots: object = None) -> dict[str, str]:
        return changed

    monkeypatch.setattr(ev, "inputs", stale)
    with pytest.raises(ValueError, match="changed registration or inputs"):
        ev.verify(doc)
    with pytest.raises(ValueError, match="changed registration or inputs"):
        ev.execute(doc, fresh("development"), study / "unused", 1, base=study)
    with pytest.raises(ValueError, match="worker differs"):
        ev.guard(p)
    assert not (study / "unused").exists()
    assert ev.main(["check", TRIAL, "--phase", "development", "--dir", str(study)]) == 3
    monkeypatch.undo()
    assert ev.main(["check", TRIAL, "--phase", "development", "--dir", str(study)]) == 0
    assert ev.main(["check", TRIAL, "--phase", "scored", "--dir", str(study)]) == 0


def test_a_resumed_run_gives_the_same_pack_without_drawing_again(
    study: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    doc = read(ev.located(study, TRIAL, "development", "registration"))
    first = ev.unpack(ev.located(study, TRIAL, "development", "pack"))
    assert first["seed"] == ev.derive(doc["registration"], fresh("development"))
    saved = sorted((study / "development").glob("cell-*.json"))
    assert len(saved) == len(doc["protocol"]["cells"]) == 60
    partial = tmp_path / "partial"
    partial.mkdir()
    for path in [study / "development" / "run.json", *saved[::3]]:
        shutil.copy(path, partial / path.name)
    drawn: list[str] = []
    cell = paths.cell

    def counted(spec: Row, **kwargs: Any) -> Row:
        drawn.append(ev.label(spec))
        return cell(spec, **kwargs)

    monkeypatch.setattr(paths, "cell", counted)
    again = ev.execute(doc, fresh("development"), partial, 1, base=study)
    assert again == first and len(drawn) == 40 and len(set(drawn)) == 40
    with pytest.raises(ValueError, match="different registration or seed"):
        ev.execute(doc, fresh("another"), partial, 1, base=study)
    broken = tmp_path / "broken"
    shutil.copytree(partial, broken)
    artifact = read(saved[0])
    artifact["row"]["methods"][paths.K10]["INC"] += 1
    (broken / saved[0].name).write_text(dump(artifact).decode("ascii"))
    with pytest.raises(ValueError, match="modified or mismatched checkpoint"):
        ev.execute(doc, fresh("development"), broken, 1, base=study)
    changed = deepcopy(first)
    changed["rows"][0]["methods"][paths.K10]["INC"] += 1
    with pytest.raises(ValueError, match="differs from its digest"):
        ev.check(changed)
    changed["pack_sha256"] = ev.digest({k: v for k, v in changed.items() if k != "pack_sha256"})
    with pytest.raises(ValueError, match="invalid verdict totals"):
        ev.check(changed)


def test_later_phases_follow_from_the_packs_before_them(study: Path, tmp_path: Path) -> None:
    first = ev.unpack(ev.located(study, TRIAL, "development", "pack"))
    plan = select.schedule(first)
    second = ev.unpack(ev.located(study, TRIAL, "development2", "pack"))
    assert second["protocol"]["arguments"]["schedule"] == plan and plan["settings"]
    assert all(s["spec"]["reps"] == 12 for s in plan["settings"])
    assert second["protocol"]["domain"] == "apex-tuning/3/smoke/development2"
    assert not {r["draw_sha256"] for r in first["rows"]} & {
        r["draw_sha256"] for r in second["rows"]
    }
    choice = read(ev.located(study, TRIAL, "scored", "choice"))
    assert choice == select.select(first, second) and choice["maps"] <= 12**4
    scored = ev.unpack(ev.located(study, TRIAL, "scored", "pack"))
    p = scored["protocol"]
    assert p["arguments"]["choice"] == choice and p["selected"] == choice["selected"]
    assert p["critical"] == choice["critical"] and set(p["critical"]) == set(ev.DESIGN_KEYS)
    assert p["choice_sha256"] == ev.digest(choice)
    assert p["deep_settings"] == [s["label"] for s in choice["deep"]]
    assert all(v > 0 for found in p["critical"].values() for v in found.values())
    far = ev.unpack(ev.located(study, TRIAL, "deep", "pack"))
    assert [r["reps"] for r in far["rows"]] == [10] * len(choice["deep"])
    # A registration made from other packs is refused where its own packs are missing.
    lone = tmp_path / "lone"
    lone.mkdir()
    shutil.copy(ev.located(study, TRIAL, "scored", "registration"), lone)
    alone = ["--phase", "scored", "--dir", str(lone), "--checkpoints", str(lone / "c")]
    assert ev.main(["run", TRIAL, *alone, "--randomness", fresh("s")]) == 3
    assert not (lone / "c").exists()
    with pytest.raises(ValueError, match="does not follow"):
        ev.chain(p | dict(arguments=p["arguments"] | dict(choice=choice | dict(maps=1))), study)


def test_the_summary_rebuilds_its_numbers_from_the_pack(study: Path) -> None:
    assert summary.main(["--trial", TRIAL, "--dir", str(study), "--spot-check"]) == 0
    assert summary.main(["--trial", TRIAL, "--dir", str(study), "--verify"]) == 0
    result = read(ev.located(study, TRIAL, "scored", "results"))
    rows = ev.unpack(ev.located(study, TRIAL, "scored", "pack"))["rows"]
    assert not result["evidence"] and not result["complete"]
    assert result["primary_simulation_pass"] is None and result["settings"] == 60
    alts = summary.alternatives(rows)
    quiet = summary.alternatives(rows, "no_swap")
    n = sum(r["reps"] for r in alts)
    mine = result["selected"]["alternatives"]
    assert mine["all"]["cells"] == len(alts) == 24 and mine["all"]["draws"] == n
    for leg, table in ((paths.FINAL, "selected"), (paths.BASE, "previous")):
        got = result[table]["alternatives"]
        assert got["all"]["arci"] == pytest.approx(right(alts, leg) / n)
        assert got["all"]["k10"] == pytest.approx(right(alts, paths.K10) / n)
        assert got["all"]["delta"] == pytest.approx((right(alts, leg) - right(alts, paths.K10)) / n)
        assert got["no_swap"]["delta"] == pytest.approx(
            (right(quiet, leg) - right(quiet, paths.K10)) / sum(r["reps"] for r in quiet)
        )
        assert got["all"]["lower"] <= got["all"]["delta"]
        assert result[table]["cost"]["peak_mean"] == pytest.approx(max(cost(r, leg) for r in rows))
    versus = result["selected_minus_previous"]["alternatives"]["all"]
    assert versus["delta"] == pytest.approx(
        mine["all"]["delta"] - result["previous"]["alternatives"]["all"]["delta"]
    )
    tasks = result["selected"]["tasks"]
    assert tasks["100"]["all"]["cells"] + tasks["200"]["all"]["cells"] == 24
    assert not tasks["100"]["all"]["registered"]
    curve = result["swap_share"]["selected"]["curve"]
    assert curve[0]["delta"] == pytest.approx(mine["no_swap"]["delta"])
    assert curve[10]["delta"] == pytest.approx(mine["with_swap"]["delta"])
    assert curve[5]["delta"] == pytest.approx(mine["all"]["delta"])
    extras = result["supplements"]
    credit = sum(r["coin"]["net_" + ORDER[r["target"] + 1]] for r in alts) / n
    coin = extras["coin"]["alternatives"]["all"]
    assert coin["credit"] == pytest.approx(credit) and coin["raw_credit"] >= coin["credit"]
    assert coin["minus_policy"]["delta"] == pytest.approx(credit - right(alts, paths.FINAL) / n)
    assert coin["minus_policy"]["delta"] >= -1e-12
    line = extras["error_matched_K10"]["lines"][ev.extra.CONTRACT]["no_swap"]["all"]
    assert line["selected"]["delta"] == pytest.approx(
        (right(quiet, paths.FINAL) - right(quiet, ev.extra.CONTRACT))
        / sum(r["reps"] for r in quiet)
    )
    assert ev.extra.ORDINARY in extras["error_matched_K10"]["lines"]
    assert extras["unit_capital_200"]["settings"] == sum(r["n"] == 200 for r in rows) == 30
    far = ev.unpack(ev.located(study, TRIAL, "deep", "pack"))
    assert len(extras["deep"]["settings"]) == len(far["rows"])
    assert extras["deep"]["pack"] == far["pack_sha256"]
    assert extras["deep_settings"] == [ev.label(r) for r in far["rows"]]
    # Boundary rates carry the bound of their own task count, per layout.
    for table in (extras["coin"]["boundary_maximum_rates"], result["selected"]["boundary_rates"]):
        layouts = table.get("layouts", table)
        assert set(layouts) == {"independent", "taskwise", "mixture50", "whole_round"}
        for layout, entry in layouts.items():
            assert set(entry) == {"100", "200"}
            assert entry["100"]["PASS"]["bound"] == entry["100"]["BLOCK"]["bound"] == 1 / 40
            assert (entry["200"]["PASS"]["bound"], entry["200"]["BLOCK"]["bound"]) == (
                1 / 72,
                1 / 50,
            )
            assert entry["100"]["bound_guaranteed"] == (layout in ("independent", "taskwise"))
    edges = [r for r in rows if r["target"] is None]
    listed = extras["coin"]["boundary_settings_above_bound"]
    assert len(listed) == sum(
        r["coin"]["net_" + side] / r["reps"] > summary.BOUNDS[r["n"]][side]
        for r in edges
        for side in ("PASS", "BLOCK")
    )
    assert set(extras["unit_capital_200"]["boundary_maximum_observed_rates"]["taskwise"]) == {"200"}
    stored = ev.located(study, TRIAL, "scored", "results")
    stored.write_text(stored.read_text().replace('"settings": 60', '"settings": 61'))
    assert summary.main(["--trial", TRIAL, "--dir", str(study), "--verify"]) == summary.EXIT_CHECK


def test_the_requirements_are_the_previous_summary_s() -> None:
    cells = ev.plan((2000, 2000, 2000))

    def made(spec: Row, verdict: int, launches: int = 15, k10: int = 0) -> Row:
        """The selected leg and K10 each decide one way on every campaign of a setting."""
        n = spec["reps"]

        def leg(v: int, spent: int) -> Row:
            hist = [0] * 42
            hist[spent] = n
            counts = [0, 0, 0]
            counts[v + 1] = n
            return dict(zip(ORDER, counts, strict=True), launch_hist=hist)

        def table(a: int, b: int) -> list[int]:
            out = [0] * 9
            out[3 * (a + 1) + b + 1] = n
            return out

        audits = {"K10": 1, "K10_full": int(spec["full_agentstats"]), "slack_stop": 1, "apex": 1}
        return dict(
            **spec,
            draw_sha256=ev.digest(spec),
            scalar_checks=audits,
            methods={"K10": leg(k10, 20), "slack_stop": leg(0, 15), "apex": leg(verdict, launches)},
            joint={
                "slack_stop": {"K10": table(0, k10)},
                "apex": {"K10": table(verdict, k10), "slack_stop": table(verdict, 0)},
            },
        )

    groups = sorted({k for r in cells for k in slack_eval.extra_groups(r)})
    protocol = dict(scope="test", cells=cells, allocation=ev.allocation(), extra_groups=groups)

    def flags(rows: list[Row]) -> tuple[Row, Row]:
        report = dict(protocol=protocol, registration="22" * 32, seed="33" * 32, rows=rows)
        analysed = ev.analyze(report, paths.FINAL)
        return summary.requirements(analysed, groups), summary.tables(report, analysed, paths.FINAL)

    good = [made(r, r["target"] or 0) for r in cells]
    found, table = flags(good)
    assert found["primary_simulation_pass"] and found["historical_simulation_pass"]
    assert found["checks"]["directional_checks"] == 648
    assert (
        table["alternatives"]["all"]["cells"] == 432 and table["alternatives"]["all"]["delta"] == 1
    )
    assert (
        table["alternatives"]["no_swap"]["cells"]
        == table["alternatives"]["with_swap"]["cells"]
        == 216
    )
    assert [table["tasks"][n]["no_swap"]["cells"] for n in ("100", "200")] == [126, 90]
    assert sum(v["all"]["cells"] for v in table["losses"].values()) == 432
    assert sum(v["cells"] for v in table["layouts"].values()) == 432
    assert len(table["endpoints"]) == 12 and len(table["historical_settings"]) == 144
    assert (summary.swap_share(table) or {})["break_even"] is None
    guard = next(i for i, r in enumerate(cells) if r["layout"] == "whole_round_bootstrap")
    # The selected leg loses one historical setting to K10 outright.
    lost = list(good)
    lost[guard] = made(cells[guard], 0, k10=cells[guard]["target"])
    found, _ = flags(lost)
    assert found["primary_simulation_pass"] and not found["historical_simulation_pass"]
    assert len(found["checks"]["historical_misses"]) == 1
    idle = [made(r, 0) if r["study"] == "stress" else good[i] for i, r in enumerate(cells)]
    found, _ = flags(idle)
    assert not found["primary_simulation_pass"] and found["historical_simulation_pass"]
    costly = list(good)
    costly[-1] = made(cells[-1], cells[-1]["target"] or 0, 41)
    found, table = flags(costly)
    assert not found["primary_simulation_pass"] and not found["historical_simulation_pass"]
    assert table["cost"]["upper_over_20"] == 1 and table["cost"]["peak_mean"] == 41
    assert summary.verdict(dict(primary_simulation_pass=True, historical_simulation_pass=True)) == 0
    assert summary.verdict(dict(primary_simulation_pass=None, historical_simulation_pass=None)) == 0
    for a, b in ((False, True), (True, False)):
        code = summary.verdict(dict(primary_simulation_pass=a, historical_simulation_pass=b))
        assert code == summary.EXIT_REQUIREMENT != summary.EXIT_CHECK


def test_the_suite_runs_only_from_a_registration_and_only_on_its_smoke_domain(study: Path) -> None:
    tail = ["--smoke", "--dir", str(study)]
    assert (
        oof.main(["run", *tail, "--randomness", fresh("oof"), "--checkpoints", str(study / "o")])
        == 3
    )
    assert not (study / "o").exists()
    assert oof.main(["register", *tail, "--trial", TRIAL, "--reps", "3", "--round", "0"]) == 0
    doc = read(study / "apex_oof_smoke_registration.json")
    assert doc["protocol"]["domain"] == oof.SMOKE == "apex-tuning/3/oof-smoke"
    assert not doc["protocol"]["evidence"] and len(doc["protocol"]["cells"]) == 236
    assert "bench/apex_oof.py" in doc["protocol"]["sources"]
    assert oof.main(["run", *tail, "--randomness", fresh("oof"), "--checkpoints", str(study / "o"),
                     "--jobs", "2"]) == 0  # fmt: skip
    assert oof.main(["check", *tail]) == 0 and oof.main(["report", *tail]) == 0
    report = read(study / "apex_oof_smoke_results.json")
    assert set(report["families"]) == set(oof.FAMILIES) and report["draws"] == 708
    assert sum(v["cells"] for v in report["families"].values()) == 236
    for entry in report["families"].values():
        assert set(entry["legs"]) == set(oof.LEGS)
        assert all(
            0 <= v["correct"] <= 1 and 3 <= v["mean_launches"] <= 41 for v in entry["legs"].values()
        )
    assert report["families"]["loss_curve"]["boundaries"] == 16
    assert "false_pass" in report["families"]["unbalanced"]["legs"][paths.K10]
    rows = ev.unpack(study / "apex_oof_smoke.json.gz")["rows"]
    lost = [r for r in rows if r["family"] == "missing"]
    assert len(lost) == 16 and all(r["scalar_checks"]["K10_unhealthy"] == 0 for r in lost)
    with pytest.raises(ValueError):
        oof.arguments(0, dict(selected={}, digests={}), smoke=False, reps=3)


def suite_pack(study: Path) -> Row:
    """The trial's out-of-family pack, made here when no earlier test made it."""
    tail = ["--smoke", "--dir", str(study)]
    if not (study / "apex_oof_smoke.json.gz").exists():
        assert oof.main(["register", *tail, "--trial", TRIAL, "--reps", "3", "--round", "0"]) == 0
        assert oof.main(["run", *tail, "--randomness", fresh("oof"), "--checkpoints",
                         str(study / "o"), "--jobs", "2"]) == 0  # fmt: skip
    return ev.unpack(study / "apex_oof_smoke.json.gz")


def test_the_summary_names_missing_supplements_and_refuses_them_for_the_study(
    study: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    suite = suite_pack(study)
    report = ev.unpack(ev.located(study, TRIAL, "scored", "pack"))
    far = ev.unpack(ev.located(study, TRIAL, "deep", "pack"))
    choice = report["protocol"]["arguments"]["choice"]
    assert suite["protocol"]["arguments"]["choice"]["sha256"] == ev.digest(choice)
    # A trial goes on and names what is missing. This choice lists no precision setting.
    assert choice["deep"] == [] and far["rows"] == []
    assert summary.summary(report)["supplements"]["missing"] == ["out_of_family"]
    whole = summary.summary(report, far, suite)["supplements"]
    assert whole["missing"] == [] and whole["out_of_family"]["pack"] == suite["pack_sha256"]
    assert whole["out_of_family"]["selected"] == choice["selected"]
    lone = tmp_path / "lone"
    lone.mkdir()
    for path in study.iterdir():
        if path.is_file() and "deep" not in path.name and "oof" not in path.name:
            shutil.copy(path, lone)
    results = ev.located(lone, TRIAL, "scored", "results")
    results.unlink(missing_ok=True)
    assert summary.main(["--trial", TRIAL, "--dir", str(lone)]) == 0
    stored = read(results)["supplements"]
    assert stored["missing"] == ["out_of_family"] and stored["deep_settings"] == []
    assert stored["deep"] is None and stored["out_of_family"] is None
    # A suite registered with another choice is refused.
    other = deepcopy(suite)
    other["protocol"]["arguments"]["choice"]["sha256"] = "0" * 64

    def brief(doc: Row) -> Row:
        return dict(pack=doc["pack_sha256"])

    with monkeypatch.context() as patch:
        patch.setattr(oof, "report", brief)
        assert summary.outside(report, report["protocol"], suite) == brief(suite)
        with pytest.raises(ValueError, match="out-of-family run belongs to another"):
            summary.outside(report, report["protocol"], other)
        with pytest.raises(ValueError, match="out-of-family run belongs to another"):
            summary.outside(report, report["protocol"], suite | dict(seed=report["seed"]))
    with pytest.raises(ValueError):
        summary.summary(report, far, other)
    check = ev.check

    def changed(evidence: bool, deep: bool) -> None:
        """Read the scored pack as the study's own, or as one whose choice lists a setting."""

        def patched(doc: Row) -> Row:
            p: Row = dict(check(doc), evidence=evidence)
            if deep and p["phase"] == "scored":
                wanted = p["arguments"]["choice"] | dict(deep=[dict(label="near/guard")])
                p = p | dict(arguments=p["arguments"] | dict(choice=wanted))
            return p

        monkeypatch.setattr(ev, "check", patched)

    changed(evidence=False, deep=True)
    named = summary.summary(report)["supplements"]
    assert named["missing"] == ["deep", "out_of_family"]
    assert named["deep_settings"] == ["near/guard"] and named["deep"] is None
    # The study itself: every registered supplement has to be there.
    changed(evidence=True, deep=True)
    with pytest.raises(ValueError, match="missing registered supplement: deep, out_of_family"):
        summary.summary(report)
    changed(evidence=True, deep=False)
    with pytest.raises(ValueError, match="missing registered supplement: out_of_family"):
        summary.summary(report)
    with pytest.raises(ValueError, match="missing registered supplement: out_of_family"):
        summary.summary(report, far)
    results.unlink()
    assert summary.main(["--trial", TRIAL, "--dir", str(lone)]) == summary.EXIT_CHECK
    assert not results.exists()
    # A trial suite does not stand in for the study's suite.
    with pytest.raises(ValueError, match="out-of-family run belongs to another"):
        summary.summary(report, far, suite)
    # With the explicit flag the check moves on, here to the size of the study.
    with pytest.raises(ValueError, match="wrong study"):
        summary.summary(report, allow_missing=True)
    assert summary.main(["--trial", TRIAL, "--dir", str(lone), "--allow-missing"]) == 3
    assert not results.exists()
