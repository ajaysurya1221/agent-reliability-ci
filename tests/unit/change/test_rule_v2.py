"""Record 0025, compatibility, exact factors, stopping order and statistical checks."""

from __future__ import annotations

import json
import shutil
from collections import Counter
from fractions import Fraction
from pathlib import Path
from random import Random

import pytest

from arci.change_rule import Cluster, Design, RoundState, scope_line
from arci.cli import main
from arci.per_task import warning_lines
from arci.schema import Verdict
from arci.stats import clopper_pearson_tail
from arci.suite_gate import RoundIncrement, walk_rounds
from arci.suite_stats import SuiteRule

F = Fraction


def with_scope_line(released: str) -> str:
    """The 3.0.0 text with the printed lines of records 0036 and 0038.

    The scope line follows its one VERDICT line. The per-task warning follows the absolute
    passes: the one task, a, was won in both rounds and lost in none.
    """
    verdict = "VERDICT: PASS (exit 0)\n"
    assert released.count(verdict) == 1
    passes = "Absolute passes: baseline 0, candidate 2.\n"
    assert released.count(passes) == 1
    warning = "".join(line + "\n" for line in warning_lines([("a", 0, 2)], 2))
    assert warning.startswith("Tasks that got worse on their own (checked across the 1 task,")
    return released.replace(verdict, verdict + scope_line(1) + "\n").replace(
        passes, passes + warning
    )


def test_no_options_print_origin_main_bytes_plus_the_scope_line(
    capsysbinary: pytest.CaptureFixture[bytes],
) -> None:
    fixture = json.loads(Path(__file__).with_name("test_rule_v2_origin_main.json").read_bytes())
    assert fixture["revision"] == "40b35bcfe6f4f6c008e36b00008b19f095ed359b"
    root = Path(fixture["argv"][-1])
    # Records 0036 and 0038: stdout and verdict.txt gain printed lines; every other file
    # keeps its bytes.
    files = dict(fixture["files"])
    files["verdict.txt"] = with_scope_line(files["verdict.txt"])
    # The original absolute path is itself sealed. Exclusively own the parent for this run.
    root.parent.mkdir(mode=0o700)
    try:
        assert main(fixture["argv"]) == 0
        assert capsysbinary.readouterr().out == with_scope_line(fixture["stdout"]).encode()
        assert {
            str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()
        } == {name: blob.encode() for name, blob in files.items()}
    finally:
        shutil.rmtree(root.parent)


@pytest.mark.parametrize("cluster", ["none", "round"])
@pytest.mark.parametrize(
    "margin,floor,dc", [("1/10", "4/5", "0"), ("9999998/9999999", "1/9999999", "8/9")]
)
def test_exact_factor_grid(cluster: Cluster, margin: str, floor: str, dc: str) -> None:
    d, f, t = map(F, (margin, floor, dc))
    design = Design(17, d, cluster, f, ("t",), t)
    w = design.width
    for grid, width, low, null, scale in zip(
        design.grids,
        (w, w, w, w, 1),
        (-w, -w, 0, 0, -1),
        (-d, -d, f, f, -t),
        (1 - d, -1 - d, f, f - 1, -1 - t),
        strict=True,
    ):
        assert grid
        for value in range(low, width + 1):
            for i, stake in enumerate((F(1, 4), F(1, 2))):
                factor = F(grid.intercepts[i] + grid.slopes[i] * value, grid.base)
                assert factor == 1 + stake * (F(value, width) - null) / scale
                assert factor >= 1 - stake


def test_pair_mode_matches_v1_at_every_look() -> None:
    n, cap, tol = 9, 60, 8
    design = Design(n, F(1, 10), "none")
    rule = SuiteRule(F(1, 20), design.margin, (F(1, 4), F(1, 2)), n, cap, tol)
    rng = Random(2503)
    seen: set[Verdict] = set()
    for scenario in ("wins", "losses", "errors", "mixed", "ties"):
        increments: list[RoundIncrement] = []
        for _ in range(cap):
            draws = Counter(
                rng.choices(
                    [-1, 0, 1, 2],
                    weights={
                        "wins": [0, 1, 5, 0],
                        "losses": [5, 1, 0, 0],
                        "errors": [2, 4, 2, 3],
                        "mixed": [4, 2, 3, 0],
                        "ties": [0, 1, 0, 0],
                    }[scenario],
                    k=n,
                )
            )
            increments.append(RoundIncrement(draws[-1], draws[0], draws[1], draws[2], 0))
        v2 = RoundState(design)
        for look, inc in zip(walk_rounds(rule, increments), increments, strict=False):
            result = v2.advance(inc.minus, inc.plus, inc.plus, inc.errored, {}, tol)
            assert result == look.verdict
            assert v2.p.snapshot().wealth == look.pass_wealth
            assert v2.b.snapshot().wealth == look.block_wealth
            seen.add(result)
    assert seen == set(Verdict)


@pytest.mark.parametrize("errors,expected", [(0, Verdict.BLOCK), (1, Verdict.ERROR)])
def test_critical_veto_priority_at_joint_crossing(errors: int, expected: Verdict) -> None:
    state = RoundState(Design(100, F(1, 10), "none", critical=("t",)))
    for _ in range(12):
        assert state.advance(10, 0, 0, 0, {"t": -1}, 0) == Verdict.INCONCLUSIVE
    assert not state.critical["t"].crossed
    process = state.critical["t"]
    assert F(process.a + process.b, 2 * process.den) == (F(5, 4) ** 12 + F(3, 2) ** 12) / 2
    assert state.advance(1, 99 - errors, 99 - errors, errors, {"t": -1}, 0) == expected
    assert state.p.crossed and state.critical["t"].crossed and not state.b.crossed


def test_cap_and_prior_pass_can_precede_veto() -> None:
    design = Design(20, F(1, 10), "none", critical=("t",))
    state = RoundState(design)
    for _ in range(12):
        assert state.advance(2, 0, 0, 0, {"t": -1}, 0) == Verdict.INCONCLUSIVE
    early = RoundState(design)
    assert early.advance(1, 19, 19, 0, {"t": -1}, 0) == Verdict.PASS
    tied = RoundState(design)
    for _ in range(100):
        tied.advance(0, 0, 0, 0, {"t": 0}, 0)
    assert not tied.critical["t"].crossed


@pytest.mark.parametrize(
    "n,expected,stop",
    [
        (16, Verdict.BLOCK, 13),
        (20, Verdict.BLOCK, 13),
        (21, Verdict.PASS, 11),
        (25, Verdict.PASS, 7),
        (40, Verdict.PASS, 3),
        (60, Verdict.PASS, 2),
    ],
)
def test_one_persistent_loss_among_ties(n: int, expected: Verdict, stop: int) -> None:
    state = RoundState(Design(n, F(1, 10), "none", critical=("t",)))
    for _ in range(stop - 1):
        assert state.advance(1, 0, n - 1, 0, {"t": -1}, 0) == Verdict.INCONCLUSIVE
    assert state.advance(1, 0, n - 1, 0, {"t": -1}, 0) == expected
    assert state.critical["t"].crossed == (expected == Verdict.BLOCK)
    assert not state.b.crossed
    recipe = Path(__file__).resolve().parents[3] / "docs/recipes/check-change.md"
    assert f"| {n} | {expected.value} | {stop} |" in recipe.read_text("utf-8")


def test_thirteen_rounds_alone_do_not_ensure_a_veto() -> None:
    state = RoundState(Design(16, F(1, 10), "none", critical=("t",)))
    assert state.advance(0, 0, 16, 0, {"t": 0}, 0) == Verdict.INCONCLUSIVE
    for _ in range(12):
        assert state.advance(1, 0, 15, 0, {"t": -1}, 0) == Verdict.INCONCLUSIVE
    assert not state.critical["t"].crossed


def test_pass_components_remember_distinct_rounds() -> None:
    state = RoundState(Design(100, F(1, 10), "none", F(1, 10)))
    assert state.advance(0, 0, 10, 0, {}, 0) == Verdict.INCONCLUSIVE
    assert state.fp and state.p.crossed and not state.fp.crossed
    assert state.advance(20, 0, 80, 0, {}, 0) == Verdict.PASS
    assert F(state.p.snapshot().wealth) < 40


def test_extrema_and_family_threshold_change_verdict() -> None:
    assert Design(20, F(1, 10), "round").floors(80)["never_differs_pass_round"] == 79
    assert Design(20, F(1, 10), "none").floors(4)["never_differs_pass_round"] == 4
    bare = RoundState(Design(14, F(1, 10), "none"))
    guarded = RoundState(Design(14, F(1, 10), "none", critical=("t",)))
    assert bare.advance(13, 0, 0, 0, {}, 0) == Verdict.BLOCK
    assert guarded.advance(13, 0, 0, 0, {"t": 0}, 0) == Verdict.INCONCLUSIVE
    result = Verdict.INCONCLUSIVE
    for _ in range(3):
        result = guarded.advance(0, 13, 13, 0, {"t": 0}, 0)
        if result is Verdict.PASS:
            break
    assert result is Verdict.PASS


def test_shared_round_shock_bench1_reading_rule() -> None:
    # At E[d] = -1/10 both directional nulls hold. Every task receives the same shock.
    total, n, cap = 3000, 20, 80
    for cluster in ("round", "none"):
        design = Design(n, F(1, 10), cluster)
        rng = Random(2504)
        counts: Counter[Verdict] = Counter()
        for _ in range(total):
            state = RoundState(design)
            v = Verdict.INCONCLUSIVE
            for _r in range(cap):
                win = rng.randrange(20) < 9
                v = state.advance(0 if win else n, n if win else 0, n if win else 0, 0, {}, 0)
                if v is not Verdict.INCONCLUSIVE:
                    break
            counts[v] += 1
        for verdict in (Verdict.PASS, Verdict.BLOCK):
            lower, upper = clopper_pearson_tail(counts[verdict], total, 0.025)
            if cluster == "round":
                assert upper <= 0.035
            else:
                assert lower > 0.025


@pytest.mark.parametrize("cluster", ["none", "round"])
def test_floor_boundary_bench1_reading_rule(cluster: Cluster) -> None:
    total, n, cap = 3000, 5, 80
    design = Design(n, F(1, 10), cluster, F(1, 2))
    rng = Random(2505)
    crossings = 0
    for _ in range(total):
        state = RoundState(design)
        for _r in range(cap):
            # Candidate rate equals f. Only round mode permits the shared shock.
            success = n * rng.randrange(2) if cluster == "round" else rng.getrandbits(n).bit_count()
            if state.advance(0, success, success, 0, {}, 0) is not Verdict.INCONCLUSIVE:
                break
        assert state.fp
        crossings += state.fp.crossed
    assert clopper_pearson_tail(crossings, total, 0.025)[1] <= 0.035
