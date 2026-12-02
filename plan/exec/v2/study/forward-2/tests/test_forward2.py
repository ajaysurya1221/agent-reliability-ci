"""Synthetic boundary cases and content-blind CLI reproducibility checks."""

from __future__ import annotations

import hashlib
import math
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import forward2 as f
import numpy as np


class DesignTests(unittest.TestCase):
    def test_constant_table_and_distinct_looks(self) -> None:
        schedules = {1: (1,), 2: (1, 2), 3: (1, 2, 3), 8: (2, 4, 6, 8), 13: (4, 7, 10, 13)}
        for size, looks in schedules.items():
            self.assertEqual(f.looks("F", size), (size,))
            self.assertEqual(f.cutoff("F", size), 1.959964)
            for design, constants in (
                ("P4", [1.959964, 2.178, 2.289, 2.361]),
                ("O4", [1.959964, 1.977, 2.004, 2.024]),
            ):
                self.assertEqual(f.looks(design, size), looks)
                self.assertEqual(f.cutoff(design, size), constants[len(looks) - 1])

    def test_strict_first_crossing_and_shape(self) -> None:
        z = np.array([[2.178, 2.5, -2.5], [-2.178, -3, 3]])
        np.testing.assert_array_equal(f.verdicts(z, "P4", 2), [0, 1, -1])
        np.testing.assert_array_equal(f.verdicts(z, "O4", 2), [-1, -1, 1])
        z = np.array([[1.959964, -1.959964]])
        np.testing.assert_array_equal(f.verdicts(z, "F", 1), [0, 0])

    def test_seed(self) -> None:
        actual = f.generator("audit", f.Truth(-100, 5, "split"), 19)
        digest = hashlib.sha256(b"forward-2|audit|mu=-100|s=5|split|19").digest()
        expected = np.random.PCG64(int.from_bytes(digest[:16], "big"))
        np.testing.assert_array_equal(actual.bit_generator.random_raw(4), expected.random_raw(4))

    def test_split_thresholds_and_tango(self) -> None:
        # mu=-.1, s=.5 gives .325 minus, .45 ties, .225 plus.
        low, high = f.Truth(-100, 50, "split").thresholds()
        np.testing.assert_array_equal(low, [65000] * 6 + [0] * 6)
        np.testing.assert_array_equal(high, [100000] * 6 + [55000] * 6)
        # With only ties, q-tilde=.1, so the score is sqrt(n)/3.
        zero = np.zeros((2, 1), dtype=np.int32)
        np.testing.assert_array_equal(f.tango(zero, zero)[:, 0], np.round(np.sqrt([12, 24]) / 3, 9))

    def test_first_joint_size_and_cap_fallback(self) -> None:
        counts = {t: np.zeros((3, 150), dtype=np.int64) for t in f.PLANNING}
        for t, array in counts.items():
            if t.s == 5:
                array[:, 0] = 8 if t.mu == 0 else 7
                array[:, 2] = 8
                array[:, 5] = 9
            elif t.s == 20:
                array[:, -1] = 8
        plans = f.choose_plans(counts, 10)
        self.assertEqual(len(plans), 9)
        for p in plans:
            self.assertEqual(
                (p.R, p.marked), {5: (3, False), 20: (150, False), 50: (150, True)}[p.guess]
            )


class AuditTests(unittest.TestCase):
    def test_exact_endpoints(self) -> None:
        for x in (0, 200000):
            d = f.direction(x, 200000)
            upper_at_zero = 1 - (0.05 / 180) ** (1 / 200000)
            expected = (0.0, upper_at_zero) if x == 0 else (1 - upper_at_zero, 1.0)
            self.assertAlmostEqual(d.lower, expected[0], places=14)
            self.assertAlmostEqual(d.upper, expected[1], places=14)

    def test_interior_bounds(self) -> None:
        # Independent 50-digit Decimal bisection, summing from P(0)=(1-p)**n
        # upwards with P(j)/P(j-1)=(n-j+1)*p/(j*(1-p)). Target CDF(4999)
        # is 3599/3600 for the lower endpoint; CDF(5000) is 1/3600 for the upper.
        d = f.direction(5000, 200000)
        self.assertAlmostEqual(d.lower, 0.023811889893748653, places=12)
        self.assertAlmostEqual(d.upper, 0.026227553414890469, places=12)

    def test_classification_includes_equality_only_for_keeping(self) -> None:
        safe = f.Direction(0, 0.02, 0.01, 0.025)
        overlap = f.Direction(0, 0.03, 0.025, 0.035)
        broken = f.Direction(0, 0.03, math.nextafter(0.025, 1.0), 0.035)
        base = f.Audit(safe, safe)
        self.assertEqual(f.classify([base]), "keeps_limit")
        for row in (f.Audit(safe, overlap), f.Audit(overlap, safe)):
            self.assertEqual(f.classify([base, row]), "unclear")
        for row in (f.Audit(broken, overlap), f.Audit(overlap, broken)):
            self.assertEqual(f.classify([base, row]), "breaks_limit")


class ReproducibilityTests(unittest.TestCase):
    def test_scaled_rerun_and_workers(self) -> None:
        script = Path(f.__file__).resolve()
        with tempfile.TemporaryDirectory() as tmp:
            baseline: list[bytes] = []
            for index, jobs in enumerate((1, 1, 2)):
                out = Path(tmp) / str(index)
                subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        str(script),
                        "--out",
                        str(out),
                        "--scale",
                        "0.02",
                        "--jobs",
                        str(jobs),
                    ],
                    check=True,
                    env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
                )
                digests = [
                    hashlib.sha256((out / name).read_bytes()).digest()
                    for name in ("results.json", "results.md")
                ]
                if index == 0:
                    baseline = digests
                else:
                    self.assertEqual(digests, baseline)
