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
from statistics import NormalDist
from unittest.mock import patch

import forward3 as f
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
        digest = hashlib.sha256(b"forward-3|evaluate|mu=-110|s=5|split|0").digest()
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
            for design in ("P4", "O4", "B4"):
                self.assertEqual(f.looks(design, r), expected)

    def test_arci(self) -> None:
        zero = np.zeros((8, 1), dtype=np.int32)
        stops = {
            r: (v, n) for _, r, v, n in f.arci(zero, zero, np.ones(1), zero, {"A0": {5, 7, 8}})
        }
        for cap, verdict, r in ((5, f.INCONCLUSIVE, 5), (7, f.PASS, 7), (8, f.PASS, 7)):
            result, count = stops[cap]
            self.assertEqual((result.verdict[0], result.rounds[0], count), (verdict, r, 0))
        m, t, p = (np.array([v], dtype=np.int32) for v in (2, 105, 1))
        value = math.exp(float(f.log_evidence(f.PASS, m, t, p)[0]))
        self.assertGreaterEqual(value, 65.3443)
        self.assertLess(value, 65.3444)
        # Trigger the rare branch on both sides of the exact rational threshold.
        for bar, direction, crosses in (
            (40, f.PASS, True),
            (80, f.PASS, False),
            (40, f.BLOCK, False),
        ):
            crossed, near = f.crossing(np.array([math.log(bar)]), direction, m, t, p, bar)
            self.assertEqual((crossed[0], near[0]), (crosses, True))

    def test_a1_final(self) -> None:
        np.testing.assert_array_equal(
            f.a1_final(
                np.array([10.0, 10.0, 0.5, 5.0]),
                np.array([0.1, 0.1, 3.0, 5.0]),
                np.array([0.2, 0.3, 0.05, 0.125]),
            ),
            [f.PASS, f.INCONCLUSIVE, f.BLOCK, f.PASS],
        )

    def test_critical_counts_independent_fraction_tails(self) -> None:
        n = 120
        p = Fraction(9, 20)
        masses = [math.comb(n, k) * p**k * (1 - p) ** (n - k) for k in range(n + 1)]
        hi = min(
            k for k in range(n + 1) if 20 * k >= 9 * n + 20 and sum(masses[k:]) <= Fraction(1, 80)
        )
        lo = max(
            k
            for k in range(n + 1)
            if 20 * k <= 9 * n - 20 and sum(masses[: k + 1]) <= Fraction(1, 80)
        )
        self.assertEqual(f.critical_counts(n), (hi, lo))
        self.assertGreaterEqual(20 * hi, 9 * n + 20)
        self.assertLessEqual(20 * lo, 9 * n - 20)
        np.testing.assert_array_equal(
            f.a2_final(np.array([hi, hi - 1, lo + 1, lo]), n), [1, 0, 0, -1]
        )
        self.assertEqual(f.critical_counts(1), (None, None))

    def test_auxiliary_draws_and_cap_prefixes(self) -> None:
        truth = f.Truth(-110, 5, "split")
        # Deliberately vary the number of ties by both round and stream.
        m = np.arange(450, dtype=np.int32).reshape(150, 3) % 7
        p = (m + 1) % 5
        minus, plus = (np.cumsum(v, axis=0, dtype=np.int32) for v in (m, p))

        def rng(domain: str) -> np.random.Generator:
            digest = hashlib.sha256(
                f"forward-3|{domain}|audit|mu=-110|s=5|split|2".encode()
            ).digest()
            return np.random.Generator(np.random.PCG64(int.from_bytes(digest[:16], "big")))

        expected_u = rng("u").random(3)
        ties = np.ascontiguousarray((12 - m - p).T, dtype=np.int64)
        expected_yes = plus + rng("tie").binomial(ties, 0.5).cumsum(axis=1).T
        # Record the counts delivered to the terminal check with different requested caps.
        observed: list[f.Ints] = []

        def record(yes: f.Ints, n: int) -> f.Ints:
            observed.append(yes.copy())
            return np.zeros_like(yes)

        def no_crossing(direction: int, m: f.Ints, t: f.Ints, p: f.Ints) -> f.Floats:
            return np.zeros(len(m))

        rivals = [f.RivalPlan("F", 5, False, 1, 2.0, 2.0)]
        with (
            patch.object(f, "BLOCK_SIZE", 3),
            patch.object(f, "draw_counts", return_value=(minus, plus)) as draw,
            patch.object(f, "log_evidence", side_effect=no_crossing),
            patch.object(f, "a2_final", side_effect=record),
        ):
            u, yes = f.auxiliary_draws("audit", truth, 2, minus, plus)
            np.testing.assert_array_equal(u, expected_u)
            np.testing.assert_array_equal(yes, expected_yes)
            for cap in (7, 19):
                plans = [
                    f.ArciPlan("A2", 5, False, c, 80, *f.critical_counts(12 * c)) for c in {7, cap}
                ]
                list(f.block_stops(truth, "audit", 3, rivals, plans))
                draw.assert_called_with("audit", truth, 0, 150)
        self.assertEqual(len(observed), 3)
        np.testing.assert_array_equal(observed[0], observed[1])
        first_block = np.random.Generator(
            np.random.PCG64(
                int.from_bytes(
                    hashlib.sha256(b"forward-3|tie|audit|mu=-110|s=5|split|0").digest()[:16], "big"
                )
            )
        )
        expected = plus + first_block.binomial(ties, 0.5).cumsum(axis=1).T
        np.testing.assert_array_equal(observed[0], expected[6])
        np.testing.assert_array_equal(observed[2], expected[18])

    def test_terminal_checks_do_not_persist_or_override_a_bar_verdict(self) -> None:
        # On the first stream, both terminal decisions change at the later cap.
        # On the second, the regular bar decides in round one for every later cap.
        minus = np.array([[0, 12], [12, 24]], dtype=np.int32)
        plus = np.array([[8, 0], [8, 0]], dtype=np.int32)
        yes = np.array([[12, 0], [12, 0]], dtype=np.int32)
        caps = {d: {1, 2} for d in f.ARCI}

        # Use weak log evidence for the first stream, both directions crossing for the second.
        def evidence(d: int, m: f.Ints, t: f.Ints, p: f.Ints) -> f.Floats:
            return np.where(p == 0, 5.0, np.where((d == f.PASS) == (m == 0), 1.0, 0.0))

        with patch.object(f, "log_evidence", side_effect=evidence):
            snapshots = {(d, r): v for d, r, v, _ in f.arci(minus, plus, np.zeros(2), yes, caps)}
        for design, expected in (("A0", (0, 0)), ("A1", (1, -1)), ("A2", (1, 0))):
            for cap, outcome in enumerate(expected, 1):
                v = snapshots[design, cap]
                np.testing.assert_array_equal(v.verdict, [outcome, f.PASS])
                np.testing.assert_array_equal(v.rounds, [cap, 1])

    def test_counts_only_visited_near_threshold_looks(self) -> None:
        # Force both logs near 40; the exact all-plus stream crosses at the first look.
        # The all-tie stream stays active, so its second look is counted as well.
        zero = np.zeros((2, 2), dtype=np.int32)
        plus = np.array([[12, 0], [24, 0]], dtype=np.int32)

        def near_40(direction: int, m: f.Ints, t: f.Ints, p: f.Ints) -> f.Floats:
            return np.full(len(m), math.log(40))

        with patch.object(f, "log_evidence", side_effect=near_40):
            rows = {
                (d, r): (v, near)
                for d, r, v, near in f.arci(
                    zero, plus, np.ones(2), plus, {d: {1, 2} for d in f.ARCI}
                )
            }
        for d in ("A0", "A1"):
            self.assertEqual([rows[d, r][1] for r in (1, 2)], [2, 3])
            self.assertEqual(rows[d, 2][0].rounds[0], 1)
        self.assertEqual(rows["A2", 2][1], 0)

    def test_b4_uses_distinct_looks(self) -> None:
        self.assertEqual(round(f.blind_cutoff(150), 6), 2.497705)
        for size in (1, 2, 3, 4, 7, 150):
            self.assertEqual(f.blind_cutoff(size), NormalDist().inv_cdf(1 - 0.025 / min(size, 4)))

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
        counts = {t: f.PlanningCounts(np.zeros((7, 150), dtype=np.int64), {}) for t in f.PLANNING}
        for t, row in counts.items():
            row.right[:, 1] = 80 if t.mu == 0 else 79
            row.right[0, 2] = 80
            row.right[1, 149] = 80
            row.right[4:, 2 + t.s] = 80
            row.right[5, 4] = 80  # Nonmonotone terminal power can qualify at an isolated cap.
        cuts = np.arange(1200, dtype=float).reshape(4, 150, 2)
        rivals, variants = f.choose_plans(counts, 100, cuts)
        self.assertEqual(len({p.key for p in (*rivals, *variants)}), 21)
        self.assertEqual(len(set(f.pairings(rivals, variants))), 36)
        for plan in rivals:
            i = f.RIVALS.index(plan.design)
            self.assertEqual(
                (plan.R, plan.marked), ((3, False), (150, False), (150, True), (150, True))[i]
            )
            self.assertEqual((plan.c_plus, plan.c_minus), tuple(cuts[i, plan.R - 1]))
        for a in variants:
            self.assertEqual((a.cap, a.marked), (5 if a.design == "A1" else 3 + a.guess, False))
            if a.design == "A2":
                self.assertEqual((a.k_plus, a.k_minus), f.critical_counts(12 * a.cap))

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
            counts = f.planning_counts(truth, 6, np.zeros((4, 8, 2)))
        self.assertEqual(
            [args.args for args in draw.call_args_list],
            [("plan", truth, 0, 8), ("plan", truth, 1, 8)],
        )
        np.testing.assert_array_equal(counts.right[f.DESIGNS.index("A0")], [2, 2, 2, 2, 2, 2, 4, 4])

    def test_evaluate_pairs_by_guess_and_charges_own_cap(self) -> None:
        truth = f.Truth(0, 5, "same")
        zeros = np.zeros((8, 2), dtype=np.int32)
        rivals = [f.RivalPlan("F", guess, False, 6, 100.0, 100.0) for guess in (5, 20)]
        plans = [f.ArciPlan("A0", g, False, cap, 40, None, None) for g, cap in ((5, 3), (20, 8))]
        with (
            patch.object(f, "BLOCK_SIZE", 2),
            patch.object(f, "draw_counts", return_value=(zeros, zeros)) as draw,
        ):
            pairs = f.compare(truth, 2, rivals, plans).trials
        draw.assert_called_once_with("evaluate", truth, 0, 150)
        self.assertEqual(
            pairs["A0|s=5 vs F|s=5"].counts.arci, f.Counts(INCONCLUSIVE=2, sum_rounds=6)
        )
        self.assertEqual(pairs["A0|s=20 vs F|s=20"].counts.arci, f.Counts(PASS=2, sum_rounds=14))
        for pair in pairs.values():
            self.assertEqual(pair.counts.rival, f.Counts(INCONCLUSIVE=2, sum_rounds=12))

    def test_audit_counts_each_plan_once_per_block(self) -> None:
        rivals = [
            f.RivalPlan(design, guess, False, 2, 100.0, 100.0)
            for design in f.RIVALS
            for guess in f.GUESSES
        ]
        plans = [f.ArciPlan("A0", s, False, 8, 40, None, None) for s in f.GUESSES]
        # One all-minus stream and one all-tie stream per block.
        minus = np.zeros((8, 2), dtype=np.int32)
        minus[:, 0] = 12 * np.arange(1, 9)
        with (
            patch.object(f, "BLOCK_SIZE", 2),
            patch.object(f, "draw_counts", return_value=(minus, np.zeros_like(minus))),
        ):
            rows = f.audit_truth(f.BOUNDARY[0], 4, rivals, plans)
        self.assertEqual(set(rows), {p.key for p in (*rivals, *plans)})
        for p in rivals:
            self.assertEqual((rows[p.key].PASS.count, rows[p.key].BLOCK.count), (0, 0))
        for a in plans:
            self.assertEqual((rows[a.key].PASS.count, rows[a.key].BLOCK.count), (2, 2))

    def test_upper_bound(self) -> None:
        self.assertAlmostEqual(
            f.audit_upper(0, 200_000), 1 - (0.05 / 420) ** (1 / 200_000), places=15
        )
        self.assertEqual(f.audit_upper(15, 15), 1)
        for x in (1, 3, 9):
            p = f.audit_upper(x, 10)
            cdf = sum(math.comb(10, j) * p**j * (1 - p) ** (10 - j) for j in range(x + 1))
            # For n=10, changing p by one float step can change the CDF by up to 10 ulps of p.
            self.assertAlmostEqual(cdf, 0.05 / 420, delta=10 * math.ulp(p))
        expected = math.exp(math.log1p(-0.05 / 420) / 10)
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
        self.assertAlmostEqual(interval.variance, 1 / 12)
        self.assertAlmostEqual(
            interval.upper, 2 + NormalDist().inv_cdf(1 - 0.05 / 144) / math.sqrt(12)
        )
        self.assertAlmostEqual(interval.se, math.sqrt(Fraction(1, 12)))
        for x1, x2, lower, upper, expected in (
            (0, 5, -0.02, 0.4, "arci_wins"),
            (2, 0, -0.4, 0.02, "arci_loses"),
            (0, 5, -0.0201, 0.4, "trade_off"),
            (2, 0, -0.4, 0.0201, "trade_off"),
        ):
            self.assertEqual(
                f.decision(
                    f.Interval(0, 0, -10, x1, 0),
                    f.Interval(0, 0, -10, x2, 0),
                    f.Interval(0, 0, lower, upper, 0),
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

    def test_reading_rule(self) -> None:
        caps = {f"{d}|s={g}": cap for g in f.GUESSES for d, cap in (("A0", 100), ("A1", 85))}
        passes = {f"{d}|s={g}": d in ("F", "A1", "B4") for g in f.GUESSES for d in f.DESIGNS}
        outcomes = {
            f"{d}|s={g} vs F|s={g}": o
            for g in f.GUESSES
            for d, o in (("A0", "arci_loses"), ("A1", "trade_off"))
        }

        def read() -> f.Reading:
            return f.reading_rule("A1", caps, passes, outcomes)

        self.assertEqual(read(), f.Reading(True, True, True, 3, 3, 0, 3, False, "helps"))
        passes["A1|s=20"] = False
        self.assertEqual((read().cond1, read().outcome), (False, "unclear"))
        passes["A1|s=20"] = True
        caps["A1|s=5"] = 90
        self.assertEqual((read().cond2, read().outcome), (False, "unclear"))
        caps["A1|s=5"] = 91
        self.assertEqual(read().outcome, "does_not_help")
        caps["A1|s=5"] = 85
        passes["P4|s=20"] = True
        outcomes["A0|s=20 vs P4|s=20"] = "trade_off"
        outcomes["A1|s=20 vs P4|s=20"] = "arci_loses"
        self.assertEqual((read().losses_added, read().cond3, read().outcome), (1, False, "unclear"))
        for key in list(outcomes):
            if key.startswith("A1"):
                outcomes[key] = outcomes[key.replace("A1", "A0")]
        self.assertEqual((read().outcomes_changed, read().outcome), (0, "does_not_help"))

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
            trial.counts = f.PairCounts(f.Counts().including(a), f.Counts().including(v), 1)
            trial.add(a, v, truth)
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
