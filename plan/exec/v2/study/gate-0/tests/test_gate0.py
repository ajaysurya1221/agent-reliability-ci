"""Development tests for gate0.py. Every input here is made by hand or by a seeded
generator; none of it comes from the registered data.

    .venv/bin/python -m pytest plan/exec/v2/study/gate-0/tests -q
"""

from __future__ import annotations

import itertools
import json
import math
import random
import statistics
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gate0
from gate0 import BLOCK, GRID, OPEN, PASS, SHIPPED, WIDE, Data, Params

from arci.change_rule import FactorGrid, Wealth

REPO = Path(__file__).resolve().parents[6]
SMALL = Params(
    budgets=(1, 2, 5),
    splits=6,
    subsets=2,
    subset_size=50,
    shuffles=1,
    spread_shuffles=7,
    losses=(2, 5),
)


def wealth(
    stakes: tuple[int, ...], side: str, j: int, minus: int, zero: int, plus: int
) -> Fraction:
    """The definition, written with fractions: mean over stakes of the product of factors."""
    m = Fraction(j, GRID)
    total = Fraction(0)
    for e in stakes:
        q = Fraction(1, 1 << e)
        if side == "block":
            factors = [1 - q * (d + m) / (1 + m) for d in (-1, 0, 1)]
        else:
            factors = [1 + q * (d + m) / (1 - m) for d in (-1, 0, 1)]
        assert all(f > 0 for f in factors)
        total += factors[0] ** minus * factors[1] ** zero * factors[2] ** plus
    return total / len(stakes)


def synthetic(seed: int, tasks: int = 500, setups: int = 3) -> Data:
    """Independent Bernoulli outcomes with hand-made per-task pass rates."""
    rng = random.Random(seed)
    names = tuple(f"task-{i:03d}" for i in range(tasks))
    rates = [rng.choice([0, 0, 0, 1, 1, 0.1, 0.3, 0.5, 0.7, 0.9]) for _ in names]
    runs = {
        f"setup-{s}": tuple(
            sum((rng.random() < rate) << i for i, rate in enumerate(rates))
            for _ in range(gate0.RUNS)
        )
        for s in range(setups)
    }
    return Data(names, runs)


def test_integer_wealth_matches_the_definition_and_the_kernel() -> None:
    rng = random.Random(1)
    for _ in range(300):
        j = rng.randrange(-GRID + 1, GRID)
        counts = (rng.randrange(0, 40), rng.randrange(0, 200), rng.randrange(0, 40))
        for side in ("block", "pass"):
            for stakes in (SHIPPED, WIDE):
                expected = wealth(stakes, side, j, *counts) >= gate0.BAR
                assert gate0.crossed(stakes, side, j, *counts) == expected
            assert gate0.crossed_shipped(side, j, *counts) == gate0.crossed(
                SHIPPED, side, j, *counts
            )


def test_shipped_grid_is_the_shipped_main_rule_at_ten_points() -> None:
    d = Fraction(1, 10)
    assert gate0.shipped_grid("pass", 20) == FactorGrid.build(1, -d, 1 - d, 40)
    assert gate0.shipped_grid("block", 20) == FactorGrid.build(1, -d, -(1 + d), 40)


def test_wealth_is_monotone_in_the_margin() -> None:
    rng = random.Random(2)
    for _ in range(40):
        counts = (rng.randrange(0, 30), rng.randrange(0, 100), rng.randrange(0, 30))
        for stakes in (SHIPPED, WIDE):
            block = [wealth(stakes, "block", j, *counts) for j in range(-GRID + 1, GRID)]
            passed = [wealth(stakes, "pass", j, *counts) for j in range(-GRID + 1, GRID)]
            assert all(a >= b for a, b in itertools.pairwise(block))
            assert all(a <= b for a, b in itertools.pairwise(passed))


def test_endpoints_equal_a_full_scan() -> None:
    rng = random.Random(3)
    cases = [(0, 0, 0), (0, 50, 0), (50, 0, 0), (0, 0, 50), (2500, 0, 0), (0, 0, 2500)]
    cases += [
        (rng.randrange(0, 60), rng.randrange(0, 400), rng.randrange(0, 60)) for _ in range(60)
    ]
    for counts in cases:
        for stakes in (SHIPPED, WIDE):
            grid = range(-GRID + 1, GRID)
            block = [j for j in grid if gate0.crossed(stakes, "block", j, *counts)]
            passed = [j for j in grid if gate0.crossed(stakes, "pass", j, *counts)]
            expected = (max(block, default=-GRID), min(passed, default=GRID))
            assert gate0.endpoints(stakes, *counts) == expected


def test_fisher_matches_the_hypergeometric_sum() -> None:
    rng = random.Random(4)
    for _ in range(400):
        trials = rng.randrange(1, 60)
        base, cand = rng.randrange(0, trials + 1), rng.randrange(0, trials + 1)
        passes = base + cand
        tail = sum(
            Fraction(
                math.comb(passes, x) * math.comb(2 * trials - passes, trials - x),
                math.comb(2 * trials, trials),
            )
            for x in range(max(0, passes - trials), cand + 1)
        )
        assert gate0.fisher_block(base, cand, trials) == (cand < base and tail < Fraction(1, 40))
    assert gate0.fisher_block(1500, 1300, 2500)
    assert not gate0.fisher_block(1500, 1450, 2500)


def test_sign_test_matches_the_binomial_sum() -> None:
    for minus in range(0, 30):
        for plus in range(0, 30):
            pairs = minus + plus
            tail = Fraction(sum(math.comb(pairs, x) for x in range(minus, pairs + 1)), 2**pairs)
            assert gate0.sign_block(minus, plus) == (minus > plus and tail < Fraction(1, 40))
    assert gate0.sign_block(6, 0) and not gate0.sign_block(5, 0)


def test_wilson_matches_the_shipped_interval() -> None:
    from arci.stats import wilson

    for successes, trials in ((0, 50), (17, 50), (50, 50), (1234, 2500)):
        ours, shipped = gate0.wilson(successes, trials), wilson(successes, trials)
        assert ours == pytest.approx(shipped, abs=1e-12)
    assert gate0.wilson_block(300, 200, 500) and not gate0.wilson_block(300, 290, 500)


def test_tost_matches_a_direct_paired_t_test() -> None:
    rng = random.Random(5)
    n, rounds = 50, 3
    t = math.sqrt(gate0.T_SQUARED[n])
    seen = set()
    for shift in (0.0, 0.05, 0.1, 0.3):
        for _ in range(60):
            old = [[rng.random() < 0.6 for _ in range(n)] for _ in range(rounds)]
            new = [[rng.random() < 0.6 - shift for _ in range(n)] for _ in range(rounds)]
            diffs = [sum(new[r][i] - old[r][i] for r in range(rounds)) / rounds for i in range(n)]
            loss = -statistics.fmean(diffs)
            se = statistics.stdev(diffs) / math.sqrt(n)
            if min(abs(loss - 0.02 - t * se), abs(0.05 - loss - t * se)) < 1e-9:
                continue
            expected = BLOCK if loss - 0.02 > t * se else PASS if 0.05 - loss > t * se else OPEN
            minus = sum(old[r][i] and not new[r][i] for r in range(rounds) for i in range(n))
            plus = sum(new[r][i] and not old[r][i] for r in range(rounds) for i in range(n))
            squares = sum(round(d * rounds) ** 2 for d in diffs)
            assert gate0.tost(minus, plus, squares, n, rounds, gate0.T_SQUARED[n]) == expected
            seen.add(expected)
    assert seen == {BLOCK, PASS, OPEN}


def test_t_constants() -> None:
    # Student t, 97.5th percentile, 49 and 499 degrees of freedom, to six decimals.
    assert gate0.T_SQUARED[50] == Fraction("2.009575") ** 2
    assert gate0.T_SQUARED[500] == Fraction("1.964729") ** 2


def test_splits_are_fixed_disjoint_and_complete() -> None:
    params = Params()
    assert len(gate0.splits_same("x", 1, params)) == 90
    assert len(gate0.splits_change("x", "y", 1, params)) == 100
    for k in (2, 3, 5):
        found = gate0.splits_same("x", k, params)
        assert found == gate0.splits_same("x", k, params) and len(found) == 200
        assert found != gate0.splits_same("y", k, params)
        for old, new in found:
            assert len(old) == len(new) == k and len(set(old) | set(new)) == 2 * k
        for old, new in gate0.splits_change("x", "y", k, params):
            assert len(set(old)) == len(set(new)) == k
    order = gate0.by_hash(range(10), "gate-0|A|x|k=2|i=0|run=")
    assert gate0.splits_same("x", 2, params)[0] == (tuple(order[:2]), tuple(order[2:4]))
    first = gate0.digest("gate-0|A|x|k=2|i=0|run=0")
    assert first == __import__("hashlib").sha256(b"gate-0|A|x|k=2|i=0|run=0").hexdigest()


def test_task_sets_and_shuffle() -> None:
    data = synthetic(6)
    sets = gate0.task_sets(data, SMALL)
    assert [name for name, _, _ in sets] == ["all", "s0", "s1"]
    assert sets[0][1] == (1 << 500) - 1
    for _name, mask, members in sets[1:]:
        assert len(members) == 50 and mask.bit_count() == 50
    assert sets[1][2] != sets[2][2]
    mixed = gate0.shuffled(data, "setup-0", 0)
    real = data.runs["setup-0"]
    for i in range(500):
        assert sum(r >> i & 1 for r in mixed) == sum(r >> i & 1 for r in real)
    assert mixed != real and mixed != gate0.shuffled(data, "setup-0", 1)


def test_flip_limit_gives_the_planted_loss() -> None:
    assert gate0.flip_limit(5, 500, 499) is None  # pass rate just under 10%
    limit = gate0.flip_limit(5, 500, 2500)  # pass rate 50%: flip one pass in ten
    assert limit is not None
    assert Fraction(limit + 1, 1 << 64) == pytest.approx(Fraction(1, 10), abs=1e-15)
    data = synthetic(7)
    draws = [d for i in range(40) for d in gate0.flip_draws(data, "setup-0", 5, i, 3)]
    share = sum(d <= limit for d in draws) / len(draws)
    assert abs(share - 0.1) < 0.01


def test_one_factor_pairs() -> None:
    pairs = gate0.one_factor_pairs(gate0.SETUPS)
    assert len(pairs) == 48 and len({frozenset(p) for p in pairs}) == 24
    kinds = [
        [x != y for x, y in zip(gate0.SETUPS[a], gate0.SETUPS[b], strict=True)].index(True)
        for a, b in pairs
    ]
    assert [kinds.count(i) for i in range(3)] == [12, 24, 12]  # scaffold, model, temperature


def test_sequential_gates_match_an_independent_kernel_replay() -> None:
    """Rebuild the two-margin verdicts with incremental kernel wealth, round by round."""
    data = synthetic(8)
    rng = random.Random(9)
    tau, delta = Fraction(1, 50), Fraction(1, 20)
    outcomes = set()
    for trial in range(120):
        n = 500 if trial % 3 == 0 else 50
        mask = (1 << n) - 1
        runs = list(data.runs["setup-0"])
        rng.shuffle(runs)
        old, new = runs[:5], runs[5:]
        drop = rng.choice([0, 0, 0.05, 0.1, 0.3])
        new = [run & ~sum((rng.random() < drop) << i for i in range(n)) for run in new]
        if trial % 7 == 0:
            old, new = new, old
        verdict, interval, drop = gate0.evaluate(old, new, mask, n)
        assert drop == sum(
            (b & mask).bit_count() - (c & mask).bit_count() for b, c in zip(old, new, strict=True)
        )
        block = Wealth(FactorGrid.build(1, -tau, -(1 + tau), 40))
        passing = Wealth(FactorGrid.build(1, -delta, 1 - delta, 40))
        expected = OPEN
        for b, c in zip(old, new, strict=True):
            b, c = b & mask, c & mask
            minus, plus = (b & ~c).bit_count(), (c & ~b).bit_count()
            counts = ((-1, minus), (0, n - minus - plus), (1, plus))
            block.advance(counts)
            passing.advance(counts)
            if expected == OPEN:
                expected = BLOCK if block.crossed else PASS if passing.crossed else OPEN
        assert verdict["arci_2_5"] == expected
        lo, hi = interval["shipped"]
        assert (lo >= gate0.TAU_J) == block.crossed and (hi <= gate0.DELTA_J) == passing.crossed
        assert lo < hi
        wide_lo, wide_hi = interval["wide"]
        assert -GRID <= wide_lo < wide_hi <= GRID
        outcomes.add(expected)
    assert outcomes == {BLOCK, PASS, OPEN}


def test_shipped_gate_reproduces_arci_verdict_on_the_bundled_example(tmp_path: Path) -> None:
    folder = REPO / "examples" / "terminal_bench"
    files = sorted(folder.glob("*.jsonl"), reverse=True)  # baseline first, then candidate
    assert len(files) == 2
    rows = [[json.loads(line) for line in f.read_text().splitlines()] for f in files]
    tasks = sorted({row["task_id"] for row in rows[0]})
    index = {task: i for i, task in enumerate(tasks)}
    sides = []
    for side in rows:
        assert all(row["outcome"] in ("pass", "fail") for row in side)
        sides.append(
            [
                sum(
                    1 << index[row["task_id"]]
                    for row in side
                    if row["round"] == r and row["outcome"] == "pass"
                )
                for r in range(1, 6)
            ]
        )
    gate0.T_SQUARED.setdefault(89, Fraction("1.987290") ** 2)
    target = tmp_path / "decision.json"
    command = [sys.executable, "-m", "arci", "verdict", str(folder / "rule.yaml")]
    command += ["--baseline", str(files[0]), "--candidate", str(files[1]), "--json", str(target)]
    done = subprocess.run(command, capture_output=True, text=True, check=False)
    decision = json.loads(target.read_text())
    assert (done.returncode, decision["verdict"], decision["stopped_at_round"]) == (0, "PASS", 2)
    for rounds, expected in ((1, OPEN), (2, PASS), (5, PASS)):
        gate0.T_BONF.setdefault((89, rounds), Fraction(8))
        verdict, _, _ = gate0.evaluate(sides[0][:rounds], sides[1][:rounds], (1 << 89) - 1, 89)
        assert verdict["arci_shipped"] == expected


def test_identical_and_ruined_candidates() -> None:
    data = synthetic(10)
    runs = data.runs["setup-0"]
    mask = (1 << 500) - 1
    same, interval, drop = gate0.evaluate(runs[:5], runs[:5], mask, 500)
    assert drop == 0 and same["tost_bonf"] == same["run_t"] == PASS
    for gate in ("drop_any", "drop_2pt", "drop_5pt", "wilson", "fisher", "sign", "sign_peek"):
        assert same[gate] == PASS
    assert same["tost"] == same["arci_2_5"] == same["arci_shipped"] == PASS
    assert interval["shipped"][0] < 0 < interval["shipped"][1]
    ruined, interval, drop = gate0.evaluate(runs[:5], [0] * 5, mask, 500)
    assert drop == sum(run.bit_count() for run in runs[:5])
    assert all(code == BLOCK for code in ruined.values())
    assert interval["shipped"][0] >= gate0.SHIPPED_J


def test_whole_count_is_reproducible_and_consistent() -> None:
    data = synthetic(11)
    setups = {
        "setup-0": ("a", "m", "default"),
        "setup-1": ("a", "m", "temp0"),
        "setup-2": ("b", "m", "temp0"),
    }
    counts, runs, shuffles, reports = gate0.count(data, SMALL, setups, workers=1)
    assert (counts, runs, shuffles, reports) == gate0.count(data, SMALL, setups, workers=2)
    assert reports == ""  # hand-made data carries no report files
    for row in map(json.loads, shuffles.splitlines()):
        totals = [run.bit_count() for run in data.runs[row["setup"]]]
        assert row["spread"] == round(90 * statistics.variance(totals))
        mixed = gate0.shuffled(data, row["setup"], 3)
        assert row["shuffled_spread"][3] == gate0.spread([run.bit_count() for run in mixed])
        assert len(row["shuffled_spread"]) == 7
    rows = [json.loads(line) for line in counts.splitlines()]
    assert counts == gate0.lines(rows)
    by_class = {c: [row for row in rows if row["class"] == c] for c in "ABC"}
    assert len(by_class["A"]) == 3 * 2 * 3 * 3  # setups, versions, task sets, budgets
    assert len(by_class["B"]) == 3 * 2 * 3 * 3  # setups, losses, task sets, budgets
    assert len(by_class["C"]) == 4 * 3 * 3  # ordered pairs, task sets, budgets
    for row in rows:
        expected = {("A", 1): 90, ("B", 1): 90, ("C", 1): 100}.get((row["class"], row["k"]), 6)
        assert row["splits"] == expected
        assert all(sum(v) == row["splits"] for v in row["gates"].values())
        for stats in row["interval"].values():
            assert sum(count for _, count in stats["width"]) == row["splits"]
            assert stats["hi_sum"] - stats["lo_sum"] == sum(w * c for w, c in stats["width"])
        two_way = ("drop_any", "drop_2pt", "drop_5pt", "wilson", "fisher", "sign", "sign_peek")
        assert all(row["gates"][gate][OPEN] == 0 for gate in two_way)
        assert row["gates"]["sign_peek"][BLOCK] >= row["gates"]["sign"][BLOCK]
        assert row["gates"]["tost_peek"][BLOCK] >= row["gates"]["tost_bonf"][BLOCK]
        assert row["gates"]["run_t"][OPEN] == row["splits"] or row["k"] > 1
        if row["class"] == "A":
            assert abs(row["drop_sum"]) < row["splits"] * row["n"] * row["k"]
        assert row["gates"]["drop_any"][BLOCK] >= row["gates"]["drop_2pt"][BLOCK]
        assert row["gates"]["drop_2pt"][BLOCK] >= row["gates"]["drop_5pt"][BLOCK]
    run_table = [json.loads(line) for line in runs.splitlines()]
    assert len(run_table) == 3 * 3
    for row in run_table:
        assert sum(row["task_passes"]) == row["n"]
        assert sum(row["run_totals"]) == sum(s * c for s, c in enumerate(row["task_passes"]))


def test_planted_loss_is_the_registered_size_on_average() -> None:
    """Mean planted loss over many splits is the stated number of points."""
    data = synthetic(12)
    runs = data.runs["setup-0"]
    mask = (1 << 500) - 1
    limit = gate0.flip_limit(5, 500, gate0.passes(runs, mask))
    assert limit is not None
    lost = trials = 0
    for i, (_old, new) in enumerate(gate0.splits_same("setup-0", 5, Params())):
        for run in new:
            draw = gate0.flip_draws(data, "setup-0", 5, i, run)
            lost += sum(1 for t in range(500) if draw[t] <= limit and runs[run] >> t & 1)
            trials += 500
    assert abs(lost / trials - 0.05) < 0.002


def test_run_t_matches_a_direct_pooled_t_test() -> None:
    rng = random.Random(13)
    n = 500
    seen = set()
    assert gate0.run_t([240], [200], n) == OPEN
    for k in (2, 3, 5):
        t = math.sqrt(gate0.T_RUN[k])
        for shift in (0, 10, 25, 60):
            for _ in range(60):
                old = [rng.randrange(215, 236) for _ in range(k)]
                new = [rng.randrange(215, 236) - shift for _ in range(k)]
                loss = (statistics.fmean(old) - statistics.fmean(new)) / n
                pooled = (statistics.variance(old) + statistics.variance(new)) / 2 / n**2
                se = math.sqrt(pooled * 2 / k)
                if min(abs(loss - 0.02 - t * se), abs(0.05 - loss - t * se)) < 1e-9:
                    continue
                expected = BLOCK if loss - 0.02 > t * se else PASS if 0.05 - loss > t * se else OPEN
                assert gate0.run_t(old, new, n) == expected
                seen.add(expected)
    assert seen == {BLOCK, PASS, OPEN}
    assert gate0.run_t([230, 230], [230, 230], n) == PASS  # no spread at all: decided by sign
    assert gate0.run_t([230, 230], [200, 200], n) == BLOCK


def test_bonferroni_constants() -> None:
    # (1 - 0.025/k) percentiles of Student t, to six decimals; one look is the plain test.
    for n in (50, 500):
        assert gate0.T_BONF[(n, 1)] == gate0.T_SQUARED[n]
        values = [gate0.T_BONF[(n, k)] for k in (1, 2, 3, 5)]
        assert values == sorted(values) and len(set(values)) == 4
    assert gate0.T_BONF[(500, 5)] == Fraction("2.585718") ** 2
    assert gate0.T_RUN[5] == Fraction("2.306004") ** 2


def test_load_reads_the_registered_layout(tmp_path: Path) -> None:
    import synthetic

    assert synthetic.main(["synthetic.py", str(tmp_path)]) == 0
    manifest = tmp_path / "MANIFEST.sha256"
    data = gate0.load(tmp_path, manifest)
    assert len(data.tasks) == 500 and sorted(data.runs) == sorted(gate0.SETUPS)
    assert data.tasks == tuple(sorted(data.tasks))
    for setup, runs in data.runs.items():
        assert len(runs) == 10
        for run, ids in zip(runs, data.reports[setup], strict=True):
            assert ids["resolved_ids"] == run.bit_count()
            assert sum(ids.values()) == 500
    report = json.loads((tmp_path / "r2e-gym-Qwen_Qwen3-32B" / "run-3.json").read_text())
    index = {task: i for i, task in enumerate(data.tasks)}
    expected = sum(1 << index[task] for task in report["resolved_ids"])
    assert data.runs["r2e-gym-Qwen_Qwen3-32B"][3] == expected
    victim = tmp_path / "r2e-gym-Qwen_Qwen3-32B" / "run-3.json"
    victim.write_text(victim.read_text() + " ")
    with pytest.raises(SystemExit, match="hash mismatch"):
        gate0.load(tmp_path, manifest)


def test_skipped_planted_loss_has_no_row() -> None:
    names = tuple(f"task-{i:03d}" for i in range(500))
    weak = tuple(sum(1 << i for i in range(40) if (i + r) % 2) for r in range(10))  # 4% passes
    data = Data(names, {"weak": weak})
    params = Params(budgets=(1,), splits=2, subsets=0, losses=(2, 5, 10))
    assert gate0.flip_limit(2, 500, gate0.passes(weak, (1 << 500) - 1)) is not None
    rows = gate0.rows_planted(data, params, "weak")
    assert [(row["loss"], row["set"], row["splits"]) for row in rows] == [(2, "all", 90)]
    assert rows[0]["drop_sum"] > 0
