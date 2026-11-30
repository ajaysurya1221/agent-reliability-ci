"""Bench-1 contract checks. No test executes registered campaign counts."""

import hashlib
import json
import math
import subprocess
import sys
import time
from fractions import Fraction
from pathlib import Path
from random import Random

import pytest

# The console-script pytest entry point omits the checkout root for unpackaged tests.
with pytest.MonkeyPatch.context() as imports:
    imports.syspath_prepend(str(Path(__file__).resolve().parents[3]))
    from bench import compare_gates as sim
    from bench import count_bench as count


def test_exact_finite_horizon_truth_and_clipping() -> None:
    # Forward probabilities for the number of forced future incident rounds.
    free, one, two = Fraction(1), Fraction(), Fraction()
    active = Fraction()
    for _ in range(100):
        starts = free / 20
        active += one + two + starts
        free, one, two = free - starts + one, two, starts
    weights = (1, Fraction(19, 20), Fraction(39, 40), 1, 1, 1 - active / 200)
    for regime, weight in zip(sim.REGIMES, weights, strict=True):
        for pct in sim.TARGETS:
            target = Fraction(pct, 100)
            design = sim.setting(Random(34), regime, target)
            assert design.theta == target == weight * design.delta0
            assert len(design.new) == len(design.old) == 20
            assert min(design.new) >= 0 and max(design.new) <= 1
            assert all(
                b == float(Fraction(a) + design.delta0)
                for a, b in zip(design.old, design.new, strict=True)
            )

    class ClipOnce(Random):
        calls = 0

        def betavariate(self, alpha: float, beta: float) -> float:
            assert (alpha, beta) == (9, 1)
            self.calls += 1
            return 0.0 if self.calls == 1 else 0.5

    rng = ClipOnce(41)
    design = sim.setting(rng, "R2b", Fraction(-1, 5))
    assert rng.calls == 40 and design.redraws == 1
    assert design.old == [0.5] * 20


def test_one_arm_incident_holds_for_three_rounds() -> None:
    class AlwaysStart(Random):
        def random(self) -> float:
            return 0.0

    design = sim.Setting([1.0] * 20, [1.0] * 20, Fraction(), Fraction(), 0)
    rng = AlwaysStart(0)
    # Uniform zero starts every eligible incident. Force alternating arms at starts.
    from unittest.mock import patch

    with patch.object(rng, "choice", side_effect=["new", "old"] * 50) as arm:
        rows = sim.draw_rounds(rng, design, "R4")
    assert arm.call_count == 34
    assert rows == ([sim.Round(0, 20, 0)] * 3 + [sim.Round(20, 0, 0)] * 3) * 16 + [
        sim.Round(0, 20, 0)
    ] * 3 + [sim.Round(20, 0, 0)]
    assert sim.draw_rounds(rng, design, "R2a") == [sim.Round(0, 0, 0)] * 100


@pytest.mark.parametrize("rho", [0.25, 0.6])
def test_gaussian_rounds_use_one_shared_and_forty_private_normals(rho: float) -> None:
    from statistics import NormalDist

    design = sim.Setting([0.8] * 20, [0.7] * 20, Fraction(-1, 10), Fraction(-1, 10), 0)
    reference = Random(8)
    expected: list[sim.Round] = []
    for _ in range(100):
        common = reference.gauss(0, 1)
        pairs = []
        for _ in range(20):
            pair = [
                math.sqrt(rho) * common + math.sqrt(1 - rho) * reference.gauss(0, 1)
                < NormalDist().inv_cdf(p)
                for p in (0.8, 0.7)
            ]
            pairs.append(pair)
        expected.append(
            sim.Round(
                pairs.count([False, True]), pairs.count([True, False]), pairs.count([True, True])
            )
        )
    assert sim.draw_rounds(Random(8), design, f"R3-{rho}") == expected


@pytest.mark.parametrize(
    ("k", "n", "label"),
    [
        (0, 100, "indeterminate"),
        (0, 200, "controlled"),
        (60, 1000, "violated"),
        (300, 10000, "controlled"),
        (100, 100, "violated"),
    ],
)
def test_cp_readings(k: int, n: int, label: str) -> None:
    rate = sim.error_rate(k, n)
    assert rate["reading"] == label
    assert (rate["low"], rate["high"]) == pytest.approx(count.cp(k, n), abs=1e-12)
    if k == 0:
        assert rate["high"] == pytest.approx(1 - 0.025 ** (1 / n))
    if k == 300:
        assert rate["low"] > 0.025 and rate["high"] <= 0.035


def test_tango_and_discordant_pair_rules() -> None:
    # With no discordance, inversion gives +/- z^2/(n+z^2).
    bound = 1.959963984540054**2 / (20 + 1.959963984540054**2)
    assert sim.tango_interval(0, 0, 20) == pytest.approx((-bound, bound))
    assert sim.tango(0, 0, 20) == sim.INC
    assert sim.tango(0, 0, 2000) == "PASS"
    assert sim.tango(0, 1800, 2000) == "BLOCK"
    assert sim.tango(200, 400, 2000) == sim.INC
    assert sim.tango(0, 0, 0) == sim.INC
    assert sim.mcnemar(6, 0) == "better"
    assert sim.mcnemar(0, 6) == "worse"
    assert sim.mcnemar(0, 5) == sim.mcnemar(0, 0) == "no difference shown"


def test_bootstrap_keeps_whole_rounds_and_exact_percentile_ties() -> None:
    for losses, expected in ((1, "PASS"), (2, sim.INC), (3, "BLOCK")):
        interval = sim.bootstrap_interval([sim.Round(0, losses, 10)] * 100, Random(9))
        assert interval == (Fraction(-losses, 20),) * 2
        assert sim.classify(*interval) == expected
    # A resample of these two polarised rounds has mean -1, 0 or +1.
    assert sim.bootstrap_interval([sim.Round(20, 0, 0), sim.Round(0, 20, 0)], Random(1)) == (-1, 1)


def test_obrien_fleming_looks_and_zero_sample_variance() -> None:
    for r, expected in zip(
        (20, 40, 60, 80, 100),
        (4.561578675, 3.225523214, 2.633628676, 2.280789337, 2.040),
        strict=True,
    ):
        assert sim.obf_boundary(r) == pytest.approx(expected, abs=1e-7)
    for losses, label in ((1, "PASS"), (2, sim.INC), (3, "BLOCK")):
        stop = 100 if label == sim.INC else 20
        assert sim.obf([sim.Round(0, losses, 0)] * 100) == sim.decision(label, stop)
    # At the first look there is real between-round variance, despite all
    # 20 tasks in each round agreeing. At the second look the mean clears.
    polar = [sim.Round(20, 0, 0), sim.Round(0, 20, 0)] * 10
    assert sim.obf(polar + [sim.Round(20, 0, 0)] * 80) == sim.decision("PASS", 40)


@pytest.mark.parametrize(
    ("above", "label"), [(99, "BLOCK"), (100, sim.INC), (3900, sim.INC), (3901, "PASS")]
)
def test_bayesian_uses_4000_paired_draws_and_strict_cutoffs(above: int, label: str) -> None:
    class Draws(Random):
        calls = 0

        def betavariate(self, alpha: float, beta: float) -> float:
            i, arm = divmod(self.calls, 2)
            self.calls += 1
            if arm == 0:
                assert (alpha, beta) == (12, 10)
                return 0.8 if i < above else 0.2
            assert (alpha, beta) == (10, 12)
            return 0.5

    draws = Draws(2)
    assert sim.bayesian([sim.Round(4, 2, 7)], draws) == sim.decision(label, 1)
    assert draws.calls == 8000


def test_arci_complete_rounds_including_equality() -> None:
    sim.check_equality()
    ties = [sim.Round(0, 0, 20)] * 100
    for cluster, r in ((False, 4), (True, 79)):
        assert sim.arci(ties, cluster) == sim.exact_arci(ties, cluster) == sim.decision("PASS", r)
        for row in (sim.Round(0, 20, 0), sim.Round(20, 0, 0), sim.Round(2, 4, 14)):
            stream = [row] * 30
            assert sim.arci(stream, cluster) == sim.exact_arci(stream, cluster)


def test_quick_cli_exact_references_and_independent_recount(tmp_path: Path) -> None:
    start = time.monotonic()
    run = subprocess.run(
        [
            sys.executable,
            "-m",
            "bench.compare_gates",
            "--quick",
            "--check-exact",
            "--out",
            str(tmp_path),
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    assert time.monotonic() - start < 60
    assert "Estimated full wall time" in run.stdout
    print(run.stdout, end="")
    path = tmp_path / "results.json"
    data = json.loads(path.read_bytes())
    cells: list[count.Cell] = data["cells"]
    assert len(cells) == 30 and sum(len(c["records"]) for c in cells) == 1400
    for c in cells:
        assert c["exact_campaigns"] == (200 if c["regime"] == "R1" else 0)
        seed = hashlib.sha256(f"20261130|{c['name']}".encode("ascii")).digest()
        assert c["seed"] == str(int.from_bytes(seed, "big"))
    result = subprocess.run(
        [sys.executable, "-m", "bench.count_bench", str(path)],
        check=True,
        capture_output=True,
        text=True,
    )
    assert "Independent recount matches" in result.stdout
    diffs = [
        r["methods"]["arci_round"]["launches"] - r["methods"]["arci_default"]["launches"]
        for r in cells[0]["records"]
    ]
    avg = sum(diffs) / 100
    radius = 1.959963984540054 * math.sqrt(sum((x - avg) ** 2 for x in diffs) / (99 * 100))
    assert data["tables"]["expectations"]["E4"] == pytest.approx([avg, avg - radius, avg + radius])

    # A two-regime Holm step-down: seven wrong verdicts alone miss the first cutoff,
    # but clear the second cutoff after the other regime rejects at its first step.
    tables: count.Tables = data["tables"]
    for regime, wrong in (("R2a", 8), ("R2b", 7)):
        for target, v, k in ((0, "BLOCK", 0), (-10, "PASS", wrong)):
            row = tables["cells"][sim.cell_name(regime, target)]["arci_default"]
            row["wrong"][v] = sim.error_rate(k, 100)
    evaluated = sim.expectations(cells, tables["cells"])
    assert evaluated["holm"]["R2a"]["p_holm"] == pytest.approx(4 * 0.00370216960731)
    assert evaluated["holm"]["R2b"]["p_holm"] == pytest.approx(2 * 0.01297760875855)
    assert all(h["violated"] for h in evaluated["holm"].values())
    # Recount must not simply reprint a supplied summary.
    cells[0]["records"][0]["methods"]["arci_round"]["launches"] += 2
    with pytest.raises(ValueError, match="invalid decision"):
        count.recount(cells, True)
