"""Run with unittest in the isolated agentstats 0.14.0 environment."""

from fractions import Fraction
from importlib import import_module
from importlib.util import find_spec
from typing import Any
from unittest import TestCase, skipUnless

from bench.tuned.competitor import Gate
from bench.tuned.fast_validator import evaluate
from bench.tuned.worlds import Round, Sample, Scenario


@skipUnless(find_spec("agentstats"), "external agentstats validator only")
class TestFixedGate(TestCase):
    def setUp(self) -> None:
        self.np: Any = import_module("numpy")
        self.gate = Gate()

    def compare(self, old: Any, new: Any, margin: Fraction) -> None:
        np = self.np
        scenario = Scenario("primary", old.shape[-1], margin, Fraction(0))
        expected: list[int] = []
        for a, b in zip(old, new, strict=True):
            pairs = tuple(
                Round("".join(str(int(x)) for x in left), "".join(str(int(x)) for x in right))
                for left, right in zip(a, b, strict=True)
            )
            result, rounds = self.gate.evaluate(scenario, Sample(pairs, ()))["fresh"]
            self.assertEqual(rounds, 10)
            expected.append({"PASS": 1, "BLOCK": -1, "INCONCLUSIVE": 0}[result])
        decisions = evaluate(old, new, margin)
        self.assertEqual(decisions.dtype, np.int8)
        self.assertEqual(decisions.tolist(), expected)
        self.assertEqual(evaluate(old, new, float(margin)).tolist(), expected)

    def test_random_fixed_case_and_welch_draws(self) -> None:
        rng = self.np.random.default_rng(141073)
        for n in (100, 200):
            a = rng.uniform(size=(60, 10, n)) < 0.64
            b = rng.uniform(size=a.shape) < rng.uniform(0.52, 0.73, size=(len(a), 1, 1))
            # Run-wide disturbances in just A, just B and both. Different
            # disturbances give unequal variance and non-integer Welch df.
            a[:20, 5, :] = False
            b[10:30, 4:6, :] = False
            for margin in (Fraction(1, 50), Fraction(3, 100)):
                self.compare(a, b, margin)

    def test_newcombe_constants_and_noisy_runs(self) -> None:
        np = self.np
        for n in (100, 200):
            a = np.ones((12, 10, n), dtype=np.uint8)
            b = a.copy()
            # Zero, nine and ten rare observations and their complements.
            for i, count in enumerate((0, 9, 10)):
                b[i, :count, 0] = 0
                a[3 + i] = 1 - a[i]
                b[3 + i] = 1 - b[i]
            b[6] = 0
            a[7] = 0
            a[8, :, : n // 2] = b[8, :, : n // 2] = 0
            a[9, 5:] = 0
            b[10:, :5] = 0
            a[11, :5] = 0
            for margin in (Fraction(1, 50), Fraction(3, 100)):
                self.compare(a, b, margin)

    def test_domain_restrictions(self) -> None:
        np = self.np
        base = np.ones((3, 10, 100), dtype=np.int8)
        for candidate in (
            base[:, :9],
            base[:, :, :50],
            base.astype(float),
            -base,
            2 * base,
        ):
            with self.assertRaises(ValueError):
                evaluate(base, candidate, 0.02)
            with self.assertRaises(ValueError):
                evaluate(candidate, candidate, 0.02)
        with self.assertRaises(ValueError):
            evaluate(base, base, 0.05)
        self.assertEqual(evaluate(base[:0], base[:0], 0.03).size, 0)
