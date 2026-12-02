import json
import math
import random
from collections import Counter
from fractions import Fraction as F
from functools import cache
from pathlib import Path

import pytest
from cli_support import Campaign, invoke, status
from oracle import ALPHA, MARGIN, STAKES, factor, looks


def test_seeded_shared_shock_at_margin_boundary(tmp_path: Path) -> None:
    # Exactly two possible first-round datasets. Measure both through the CLI
    # once, then sample their verdicts instead of launching 20,000 processes.
    rng = random.Random(2526)
    observations = [rng.randrange(20) < 9 for _ in range(20_000)]
    # E[d] = 9/20 - 11/20 = -1/10. Both directional nulls hold.
    for cluster in ("none", "round"):
        verdicts: dict[bool, int] = {}
        for win, cell in ((True, "W"), (False, "L")):
            rows = [cell * 20]
            c = Campaign(tmp_path, rows, f"{cluster}-{cell}")
            expected = next(looks(rows, 79, cluster=cluster)).verdict
            # Read just the first complete look even when the campaign continues.
            status(c.run("--cluster", cluster), 0 if win else 1)
            result = c.replay(1)
            status(result, {"PASS": 0, "BLOCK": 1, "INCONCLUSIVE": 2}[expected])
            verdicts[win] = result.returncode
        for code in (0, 1):
            rate = F(sum(verdicts[v] == code for v in observations), len(observations))
            assert (rate <= ALPHA / 2) == (cluster == "round")


def wilson(p: float, n: int) -> tuple[float, float]:
    z = 1.959963984540054
    scale = 1 + z * z / n
    center = (p + z * z / (2 * n)) / scale
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / scale
    return max(0.0, center - half), min(1.0, center + half)


def test_shared_shock_sequential_false_crossings(tmp_path: Path) -> None:
    # For a common binary shock the two counts determine both exact wealths.
    # Cache comparisons, but still stop each sampled path at its first crossing.
    @cache
    def verdict(wins: int, losses: int) -> int:
        for component, code in (("main_block", 1), ("main_pass", 0)):
            mixture = (
                sum(
                    factor(component, F(1), q, MARGIN) ** wins
                    * factor(component, F(-1), q, MARGIN) ** losses
                    for q in STAKES
                )
                / 2
            )
            if mixture >= 2 / ALPHA:
                return code
        return 2

    rng = random.Random(35025)
    counts: Counter[int] = Counter()
    representatives: dict[int, list[str]] = {}
    for _ in range(20_000):
        shocks: list[str] = []
        wins = 0
        for r in range(1, 26):
            gain = rng.randrange(20) < 9
            wins += gain
            shocks.append("W" if gain else "L")
            code = verdict(wins, r - wins)
            if code != 2:
                break
        code = verdict(wins, len(shocks) - wins)
        counts[code] += 1
        representatives.setdefault(code, shocks)
    for code in (0, 1):
        assert 0 < counts[code] <= 20_000 * ALPHA / 2
        path = representatives[code]
        c = Campaign(tmp_path, [shock * 20 for shock in path], f"crossing-{code}")
        status(c.run("--cluster", "round"), code)
        c.completed(len(path))
        status(c.replay(len(path) - 1), 2)


def test_seeded_floor_boundary_projection(tmp_path: Path) -> None:
    # At baseline zero with floor 1/2, each main PASS multiplier dominates
    # the corresponding floor PASS multiplier. Thus a floor PASS crossing
    # before any BLOCK is observable as PASS, even though only verdicts print.
    args = [
        "plan",
        "change",
        "--tasks",
        "10",
        "--baseline-rate",
        "0",
        "--candidate-rate",
        ".5",
        "--floor",
        "1/2",
        "--max-rounds",
        "8",
        "--seed",
        "2515",
        "--simulations",
        "2000",
        "--format",
        "json",
    ]
    output = status(invoke(tmp_path, *args), 0)
    assert output == status(invoke(tmp_path, *args), 0)
    plan = json.loads(output)
    assert plan["rule"]["seed"] == 2515 and plan["rule"]["simulations"] == 2000
    assert "independent" in plan["assumptions"].lower()
    row = plan["scenarios"][0]["rows"][0]
    assert row["status"] == "estimated"
    rates = [F(row[name]) for name in ("PASS", "BLOCK", "INCONCLUSIVE")]
    assert sum(rates) == 1
    for label, p in zip(("PASS", "BLOCK", "INCONCLUSIVE"), rates, strict=True):
        assert (p * 2000).denominator == 1
        assert row["wilson_95"][label] == pytest.approx(wilson(float(p), 2000), abs=1e-6)
    assert rates[0] > 0 and row["wilson_95"]["PASS"][0] <= float(ALPHA / 2)


@pytest.mark.parametrize("target", [".8", ".1"])
def test_wilson_target(tmp_path: Path, target: str) -> None:
    result = invoke(
        tmp_path,
        "plan",
        "change",
        "--tasks",
        "10",
        "--baseline-rate",
        "0",
        "--candidate-rate",
        ".5",
        "--max-rounds",
        "8",
        "--floor",
        "1/2",
        "--simulations",
        "32",
        "--seed",
        "231",
        "--target-verdict",
        "PASS",
        "--target-probability",
        target,
        "--format",
        "json",
    )
    scenario = json.loads(status(result, 0))["scenarios"][0]
    low, high = scenario["rows"][0]["wilson_95"]["PASS"]
    inferred = (
        "met" if low >= float(target) else "not met" if high < float(target) else "undetermined"
    )
    assert scenario["target"]["status"] == inferred


def test_round_projection_exact_extrema_and_thresholds(tmp_path: Path) -> None:
    result = invoke(
        tmp_path,
        "plan",
        "change",
        "--tasks",
        "20",
        "--baseline-rate",
        "1",
        "--candidate-rate",
        "1",
        "--agreement",
        "1",
        "--cluster",
        "round",
        "--max-rounds",
        "79",
        "--floor",
        "1/2",
        "--simulations",
        "8",
        "--seed",
        "62",
        "--format",
        "json",
    )
    plan = json.loads(status(result, 0))
    row = plan["scenarios"][0]["rows"][0]
    assert (plan["rule"]["pass_threshold"], plan["rule"]["block_threshold"]) == (40, 80)
    assert F(row["PASS"]) == 1 and F(row["expected_launches"]) == 159
    assert row["floors"]["never_differs_pass_round"] == 79


def test_plan_refuses_simulation_pair_limit(tmp_path: Path) -> None:
    result = invoke(
        tmp_path,
        "plan",
        "change",
        "--tasks",
        "20",
        "--baseline-rate",
        ".9",
        "--candidate-rate",
        ".9",
        "--cluster",
        "round",
        "--max-rounds",
        "100",
        "--simulations",
        "100001",
    )
    status(result, 3)
