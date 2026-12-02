"""Hand-computable fixtures and a content-blind reproducibility check."""

from __future__ import annotations

import hashlib
import math
import os
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

import forward1 as f
import numpy as np


class ArithmeticTests(unittest.TestCase):
    def test_thresholds(self) -> None:
        low, high = f.Truth(-100, 0, "split").thresholds()
        np.testing.assert_array_equal(low, [20_000] * 6 + [0] * 6)
        np.testing.assert_array_equal(high, [100_000] * 12)
        low, high = f.Truth(0, 100, "same").thresholds()
        np.testing.assert_array_equal(low, [50_000] * 12)
        np.testing.assert_array_equal(high, low)

    def test_all_truths(self) -> None:
        self.assertEqual(len({t.key for t in f.TRUTHS}), 70)
        for t in f.TRUTHS:
            low, high = t.thresholds()
            self.assertTrue(np.issubdtype(low.dtype, np.integer))
            self.assertTrue(np.issubdtype(high.dtype, np.integer))
            self.assertTrue(np.all((low >= 0) & (low <= high) & (high <= 100_000)))
            # Independently split integer masses at the midpoint of the ordered CDF.
            abs_mu = abs(100 * t.mu)
            untied = abs_mu + (100_000 - abs_mu) * t.s // 100
            m, p = (untied - 100 * t.mu) // 2, (untied + 100 * t.mu) // 2
            for task in range(12):
                if t.layout == "same":
                    self.assertEqual((low[task], high[task]), (m, 100_000 - p))
                else:
                    offset = 50_000 * (task // 6)
                    self.assertEqual(low[task], 2 * max(0, min(50_000, m - offset)))
                    self.assertEqual(high[task], 2 * max(0, min(50_000, 100_000 - p - offset)))

    def test_seed(self) -> None:
        rng = f.generator("evaluate", f.Truth(-110, 5, "split"), 0)
        digest = hashlib.sha256(b"forward-1|evaluate|mu=-110|s=5|split|0").digest()
        expected = np.random.Generator(np.random.PCG64(int.from_bytes(digest[:16], "big")))
        np.testing.assert_array_equal(
            rng.bit_generator.random_raw(3), expected.bit_generator.random_raw(3)
        )

    def test_tango(self) -> None:
        m, t, p = np.array([[0, 15], [36, 9], [0, 0]], dtype=np.int32)
        z = f.tango(m, t, p)
        self.assertEqual(z[0], 2)
        self.assertLess(z[1], 0)

    def test_cumulative_draws_and_threshold_equality(self) -> None:
        # At this truth the lower six tasks are all minus and the upper six all plus.
        truth = f.Truth(0, 100, "split")
        draws = np.zeros((2, 3, 12), dtype=np.int32)
        draws[0, 1] = 99_999
        with (
            patch.object(f, "BLOCK_SIZE", 2),
            patch.object(f, "MAX_R", 3),
            patch.object(f, "generator") as make_rng,
        ):
            make_rng.return_value.integers.return_value = draws
            m, p = f.draw_counts("plan", truth, 1, 2)
            make_rng.assert_called_once_with("plan", truth, 1)
            make_rng.return_value.integers.assert_called_once_with(
                0, 100_000, size=(2, 3, 12), dtype=np.int32
            )
            np.testing.assert_array_equal(m, [[6, 6], [12, 12]])
            np.testing.assert_array_equal(p, m)
            # Include exact equality to each interior cutoff in different streams.
            draws[:] = 20_000
            draws[1, 0] = 19_999
            draws[0, 1] = 80_000
            draws[1, 1] = 79_999
            m, p = f.draw_counts("evaluate", f.Truth(0, 40, "same"), 0, 2)
            np.testing.assert_array_equal(m, [[0, 12], [0, 12]])
            np.testing.assert_array_equal(p, [[0, 0], [12, 0]])

    def test_registered_block_shape_even_at_a_short_cap(self) -> None:
        with patch.object(f, "generator") as make_rng:
            draws = make_rng.return_value.integers
            draws.return_value = np.zeros((1, 1, 12), dtype=np.int32)
            f.draw_counts("plan", f.PLANNING[0], 0, 1)
            draws.assert_called_once_with(0, 100_000, size=(10_000, 150, 12), dtype=np.int32)

    def test_looks(self) -> None:
        for r, expected in ((1, (1,)), (3, (1, 2, 3)), (8, (2, 4, 6, 8)), (10, (3, 5, 8, 10))):
            self.assertEqual(f.looks("F", r), (r,))
            for design in ("P4", "O4"):
                self.assertEqual(f.looks(design, r), expected)

    def test_arci(self) -> None:
        zero = np.zeros((8, 1), dtype=np.int32)
        stops = f.arci(zero, zero, {5, 7, 8})
        for cap, verdict, r in ((5, f.INCONCLUSIVE, 5), (7, f.PASS, 7), (8, f.PASS, 7)):
            result, near = stops[cap]
            self.assertEqual((result.verdict[0], result.rounds[0], near), (verdict, r, 0))
        m, t, p = (np.array([v], dtype=np.int32) for v in (2, 105, 1))
        value = math.exp(float(f.log_evidence(f.PASS, m, t, p)[0]))
        self.assertGreaterEqual(value, 65.3443)
        self.assertLess(value, 65.3444)
        # Trigger the rare branch on both sides of the exact rational threshold.
        with patch.object(f, "log_evidence", return_value=np.array([f.LOG_THRESHOLD])):
            for direction, crosses in ((f.PASS, True), (f.BLOCK, False)):
                crossed, near = f.crossing(direction, m, t, p)
                self.assertEqual((crossed[0], near[0]), (crosses, True))

    def test_strict_boundary_and_first_verdict(self) -> None:
        z = np.array([[2.0, -3, 3], [3.0, 4, -4], [0, 0, 0], [0, 0, 0]])
        stops = f.rival(z, "P4", 4, (2, 2))
        np.testing.assert_array_equal(stops.verdict, [f.PASS, f.BLOCK, f.PASS])
        np.testing.assert_array_equal(stops.rounds, [2, 1, 1])
        z[:, 0] = [4.0, 0, 0, -2.0]  # equality at both the first and the last O4 look
        stops = f.rival(z, "O4", 4, (2, 2))
        self.assertEqual((stops.verdict[0], stops.rounds[0]), (f.INCONCLUSIVE, 4))

    def test_calibration_order_statistic(self) -> None:
        # A tiny two-block trajectory table. Compare streaming top-k with a full sort.
        sample = np.array(
            [[2, 1, 0, -1], [0, 2, -1, -2], [1, 3, -3, 0], [0, -3, 1, 3]], dtype=float
        )
        fake = np.zeros_like(sample, dtype=np.int32)
        with (
            patch.object(f, "BLOCK_SIZE", 4),
            patch.object(f, "MAX_R", 4),
            patch.object(f, "rank_index", return_value=2),
            patch.object(f, "draw_counts", return_value=(fake, fake)),
            patch.object(f, "scores", side_effect=[sample, -sample]),
        ):
            cutoffs = f.calibrate(f.Truth(-100, 0, "same"), 8)
        both = np.concatenate((sample, -sample), axis=1)
        for i, design in enumerate(("F", "P4", "O4")):
            rows = both[3:4] if design == "F" else both
            if design == "O4":
                rows = rows / (1 / np.sqrt(np.arange(1, 5) / 4))[:, None]
            for side, sign in enumerate((1, -1)):
                self.assertEqual(
                    cutoffs[i, 3, side], sorted((sign * rows).max(axis=0), reverse=True)[2]
                )

    def test_planning(self) -> None:
        fixture = np.zeros((4, 150), dtype=np.int64)
        counts = {t: fixture.copy() for t in f.PLANNING}
        for t, right in counts.items():
            right[:, 1] = 80 if t.mu == 0 else 79
            right[0, 2] = 80
            right[1, 149] = 80
        cuts = np.arange(900, dtype=float).reshape(3, 150, 2)
        rivals, _ = f.choose_plans(counts, 100, cuts)
        for plan in rivals:
            i = f.DESIGNS.index(plan.design)
            self.assertEqual((plan.R, plan.marked), ((3, False), (150, False), (150, True))[i])
            self.assertEqual((plan.c_plus, plan.c_minus), tuple(cuts[i, plan.R - 1]))

    def test_arci_cap_needs_both_planning_truths(self) -> None:
        # Out of five streams, four must give the right first verdict by this cap.
        counts = {t: np.zeros((4, 4), dtype=np.int64) for t in f.PLANNING}
        for t, table in counts.items():
            if t.mu == 0:
                table[-1] = [1, 4, 4, 4]
            else:
                table[-1] = {5: [1, 3, 4, 5], 20: [2, 2, 3, 4], 50: [0, 1, 2, 3]}[t.s]
        with patch.object(f, "MAX_R", 4):
            _, plans = f.choose_plans(counts, 5, np.zeros((3, 4, 2)))
        self.assertEqual(
            {p.key: (p.cap, p.marked) for p in plans.values()},
            {"ARCI|s=5": (3, False), "ARCI|s=20": (4, False), "ARCI|s=50": (4, True)},
        )

    def test_shared_planning_streams_and_first_verdict_counts(self) -> None:
        # One all-plus, one all-minus, and one all-tie stream per block.
        truth = f.Truth(0, 5, "same")
        cum = np.arange(1, 9, dtype=np.int32) * 12
        zero = np.zeros_like(cum)
        minus = np.column_stack((zero, cum, zero))
        plus = np.column_stack((cum, zero, zero))
        with (
            patch.object(f, "MAX_R", 8),
            patch.object(f, "BLOCK_SIZE", 3),
            patch.object(f, "draw_counts", return_value=(minus, plus)) as draw,
        ):
            counts = f.planning_counts(truth, 6, np.zeros((3, 8, 2)))
        self.assertEqual(
            [args.args for args in draw.call_args_list],
            [("plan", truth, 0, 8), ("plan", truth, 1, 8)],
        )
        np.testing.assert_array_equal(counts[-1], [2, 2, 2, 2, 2, 2, 4, 4])

    def test_evaluate_pairs_by_guess_and_charges_own_cap(self) -> None:
        truth = f.Truth(0, 5, "same")
        zeros = np.zeros((8, 2), dtype=np.int32)
        rivals = [f.RivalPlan("F", guess, False, 6, 100.0, 100.0) for guess in (5, 20)]
        plans = {5: f.ArciPlan("ARCI", 5, False, 3), 20: f.ArciPlan("ARCI", 20, False, 8)}
        with (
            patch.object(f, "BLOCK_SIZE", 2),
            patch.object(f, "draw_counts", return_value=(zeros, zeros)) as draw,
        ):
            pairs = f.compare(truth, 2, rivals, plans)
        draw.assert_called_once_with("evaluate", truth, 0, 8)
        self.assertEqual(pairs["F|s=5"].counts.arci, f.Counts(INCONCLUSIVE=2, sum_rounds=6))
        self.assertEqual(pairs["F|s=20"].counts.arci, f.Counts(PASS=2, sum_rounds=14))
        for pair in pairs.values():
            self.assertEqual(pair.counts.rival, f.Counts(INCONCLUSIVE=2, sum_rounds=12))

    def test_audit_counts_each_plan_once_per_block(self) -> None:
        rivals = [
            f.RivalPlan(design, guess, False, 2, 100.0, 100.0)
            for design in f.DESIGNS
            for guess in f.GUESSES
        ]
        plans = {s: f.ArciPlan("ARCI", s, False, 8) for s in f.GUESSES}
        # One all-minus stream and one all-tie stream per block.
        minus = np.zeros((8, 2), dtype=np.int32)
        minus[:, 0] = 12 * np.arange(1, 9)
        with (
            patch.object(f, "BLOCK_SIZE", 2),
            patch.object(f, "draw_counts", return_value=(minus, np.zeros_like(minus))),
        ):
            rows = f.audit_truth(f.BOUNDARY[0], 4, rivals, plans)
        self.assertEqual(set(rows), {p.key for p in (*rivals, *plans.values())})
        for p in rivals:
            self.assertEqual((rows[p.key].PASS.count, rows[p.key].BLOCK.count), (0, 0))
        for a in plans.values():
            self.assertEqual((rows[a.key].PASS.count, rows[a.key].BLOCK.count), (2, 2))

    def test_upper_bound(self) -> None:
        self.assertAlmostEqual(
            f.audit_upper(0, 200_000), 1 - (0.05 / 240) ** (1 / 200_000), places=15
        )
        self.assertEqual(f.audit_upper(15, 15), 1)
        for x in (1, 3, 9):
            p = f.audit_upper(x, 10)
            cdf = sum(math.comb(10, j) * p**j * (1 - p) ** (10 - j) for j in range(x + 1))
            # For n=10, changing p by one float step can change the CDF by up to 10 ulps of p.
            self.assertAlmostEqual(cdf, 0.05 / 240, delta=10 * math.ulp(p))
        expected = math.exp(math.log1p(-0.05 / 240) / 10)
        self.assertAlmostEqual(f.audit_upper(9, 10), expected, delta=math.ulp(expected))

    def test_variance_and_decision(self) -> None:
        # Two truths, three streams each, X in tenths. A constant second truth
        # contributes no variance even though its mean differs from the first.
        samples = [np.array(row, dtype=np.int32) for row in ([0, 10, 20], [30, 30, 30])]
        moments = [f.Moment(), f.Moment()]
        for m, row in zip(moments, samples, strict=True):
            m.add(row[:1])
            m.add(row[1:])
        interval = f.interval(moments, 3, 10)
        self.assertEqual(interval.estimate, 2)
        self.assertAlmostEqual(interval.se, math.sqrt(Fraction(1, 12)))
        for x1, x2, lower, upper, expected in (
            (0, 5, -0.02, 0.4, "arci_wins"),
            (2, 0, -0.4, 0.02, "arci_loses"),
            (0, 5, -0.0201, 0.4, "trade_off"),
            (2, 0, -0.4, 0.0201, "trade_off"),
        ):
            self.assertEqual(
                f.decision(
                    f.Interval(0, 0, -10, x1),
                    f.Interval(0, 0, -10, x2),
                    f.Interval(0, 0, lower, upper),
                ),
                expected,
            )
        for entries, outcome in (
            ([], "trade_off"),
            (["arci_wins"], "arci_wins"),
            (["trade_off", "arci_wins"], "trade_off"),
            (["trade_off", "arci_loses"], "arci_loses"),
        ):
            self.assertEqual(f.overall(entries), outcome)

    def test_scale(self) -> None:
        self.assertEqual(f.phase_sizes(1.0), f.REGISTERED)
        self.assertEqual(set(f.phase_sizes(0.02).values()), {10_000})
        self.assertEqual((f.rank_index(10_000), f.rank_index(100_000)), (230, 2300))

    def test_subgroup_means_and_right_denominators(self) -> None:
        rows: dict[f.Truth, f.Trial] = {}
        for truth in f.TRUTHS:
            boundary = truth.mu == -100
            a = f.Stops(
                np.array([f.PASS, f.BLOCK], dtype=np.int32),
                np.array([1, 3] if boundary else [2, 4], dtype=np.int32),
            )
            v = f.Stops(np.full(2, truth.right, dtype=np.int32), np.full(2, 4, dtype=np.int32))
            trial = f.Trial()
            trial.add(a, v, 1, truth)
            rows[truth] = trial
        head = f.summarize(rows, 2)
        self.assertEqual(head.overall.arci.mean_rounds, (10 * 2 + 60 * 3) / 70)
        self.assertEqual(head.by_mu["-100"].arci, f.Means(2, None))
        self.assertEqual(head.by_mu["0"].rival, f.Means(4, 1))
        self.assertEqual(head.by_s["5"], head.overall)
        self.assertEqual(head.by_layout["split"], head.overall)
        self.assertEqual(head.overall.arci.right_verdict_rate, 0.5)
        self.assertEqual(head.G.estimate, -0.5)
        self.assertEqual(head.truths["mu=-100|s=0|split"].near_threshold_looks, 1)


class ReproducibilityTests(unittest.TestCase):
    def test_repeated_runs_and_worker_counts(self) -> None:
        script = Path(f.__file__).resolve()
        with tempfile.TemporaryDirectory() as tmp:
            hashes: list[tuple[str, ...]] = []
            for index, jobs in enumerate((1, 2, 2)):
                out = Path(tmp) / str(index)
                run = subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        str(script),
                        "--scale",
                        "0.02",
                        "--jobs",
                        str(jobs),
                        "--out",
                        str(out),
                    ],
                    env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
                    capture_output=True,
                    text=True,
                    check=True,
                )
                self.assertEqual(run.stdout, "")
                self.assertCountEqual(
                    run.stderr.splitlines(),
                    [
                        f"{phase} {t.key}"
                        for phase, truths in (
                            ("calibrate", f.BOUNDARY),
                            ("plan", f.PLANNING),
                            ("audit", f.BOUNDARY),
                            ("evaluate", f.TRUTHS),
                        )
                        for t in truths
                    ],
                )
                self.assertEqual(
                    sorted(p.name for p in out.iterdir()), ["results.json", "results.md"]
                )
                hashes.append(
                    tuple(
                        hashlib.sha256((out / name).read_bytes()).hexdigest()
                        for name in ("results.json", "results.md")
                    )
                )
            self.assertEqual(hashes[0], hashes[1])
            self.assertEqual(hashes[1], hashes[2])


if __name__ == "__main__":
    unittest.main()
