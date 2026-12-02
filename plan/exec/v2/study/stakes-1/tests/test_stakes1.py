import hashlib
import json
import math
import os
import subprocess
import sys
import unittest
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import stakes1 as s


class EvidenceTests(unittest.TestCase):
    def test_default_anchors(self):
        for tasks, margin, expected in (
            (12, s.MARGIN, 7),
            (16, s.MARGIN, 5),
            (16, Fraction(1, 20), 11),
            (6, s.MARGIN, 14),
            (1, s.MARGIN, 79),
        ):
            with self.subTest(tasks=tasks, margin=margin):
                self.assertEqual(s.arithmetic(tasks, margin, "All ties").rounds["A"], expected)
        for counts, passed, blocked in (
            ((2, 105, 1), 65.3443, 0.0524319),
            ((15, 9, 0), 0.00857513, 63.0221),
        ):
            for sign, expected in ((1, passed), (-1, blocked)):
                exact = float(s.exact_evidence("A", counts, s.MARGIN, sign))
                self.assertAlmostEqual(exact, expected, delta=expected * 0.000002)
                fixed = s.Direction(s.MARGIN, sign).fixed(counts)
                self.assertAlmostEqual(math.exp(fixed.log_a), exact)
                self.assertEqual(bool(fixed.crossed & 1), expected >= 40)

    def test_stakes_and_weights(self):
        self.assertEqual(s.learned_milli(s.ZERO, 1, s.MARGIN, 1), 136)
        self.assertEqual(s.learned_milli((0, 12, 0), 1, s.MARGIN, 1), 692)
        self.assertEqual(s.learned_milli((0, 12, 0), 2, s.MARGIN, 1), 526)
        self.assertEqual(s.learned_milli((0, 12, 0), 1, s.MARGIN, -1), 0)
        self.assertEqual(s.learned_milli((0, 0, 12), 1, s.MARGIN, 1), 900)
        for weights in s.WEIGHTS:
            self.assertEqual(len(weights), 200)
            self.assertAlmostEqual(sum(weights), 1)

    def test_exact_half_step_rounds_up_in_both_directions(self):
        # 12*(-9) + 9*1 + 9*11 = 0. Weighting those three counts by their
        # factors at q=1/2000 makes the derivative exactly zero there.
        for sign, d in ((1, 9), (-1, 11)):
            m, z, p = (
                mass * (2000 * d + sign * a) - 1
                for mass, a in zip((12, 9, 9), (-9, 1, 11), strict=True)
            )
            self.assertEqual(s.learned_milli((m, z, p), 2, s.MARGIN, sign), 1)
            self.assertEqual(s.learned_milli((m + sign, z, p), 2, s.MARGIN, sign), 0)

    def test_mixture_evidence_on_one_hand_made_round(self):
        counts = (1, 8, 3)
        for sign in (1, -1):

            def component(q: float, direction: int = sign) -> float:
                if direction == 1:
                    return (1 - q) * (1 + q / 9) ** 8 * (1 + 11 * q / 9) ** 3
                return (1 + 9 * q / 11) * (1 - q / 11) ** 8 * (1 - q) ** 3

            grid = [(i + 0.5) / 200 for i in range(200)]
            for name in ("M1", "M2", "H"):
                if name == "H":
                    # L1 starts at .136 for PASS and zero for BLOCK.
                    expected = (
                        (component(0.25) + component(0.5)) / 2
                        + component(0.136 if sign == 1 else 0)
                    ) / 2
                else:
                    density = [1 / math.sqrt((q if name == "M1" else 1) * (1 - q)) for q in grid]
                    expected = sum(
                        w * component(q) for w, q in zip(density, grid, strict=True)
                    ) / sum(density)
                for offset in (-1e-10, 1e-10):
                    with patch.object(s, "LOG_THRESHOLD", math.log(expected) + offset):
                        crossed, near = s.Wealth(s.Direction(s.MARGIN, sign)).step(*counts)
                        bit = 1 << s.RULES.index(name)
                        self.assertTrue(near & bit)
                        self.assertEqual(bool(crossed & bit), offset < 0)

    def test_current_round_does_not_choose_its_stake(self):
        model = s.directions(s.MARGIN)
        for current in ((0, 12, 0), (12, 0, 0), (0, 0, 12)):
            stream = s.Stream(model)
            stream.step(0, 12, 0)
            for direction, sign in ((stream.passing, 1), (stream.blocking, -1)):
                prev_l1, prev_l2 = direction.l1, direction.l2
                direction.step(*current)
                for actual, previous, pseudo in (
                    (direction.l1, prev_l1, 1),
                    (direction.l2, prev_l2, 2),
                ):
                    q = s.learned_milli((0, 12, 0), pseudo, s.MARGIN, sign) / 1000
                    self.assertAlmostEqual(
                        actual - previous, math.sumprod(current, s.log_factors(q, s.MARGIN, sign))
                    )

    def test_errors_adjust_both_directional_histories(self):
        stream = s.Stream(s.directions(s.MARGIN))
        stream.step(1, 8, 1, 2)
        for wealth, sign, expected in (
            (stream.passing, 1, (3, 8, 1)),
            (stream.blocking, -1, (1, 8, 3)),
        ):
            self.assertEqual(wealth.previous, expected)
            self.assertEqual(
                wealth.direction.fixed(expected).log_a,
                s.Direction(s.MARGIN, sign).fixed(expected).log_a,
            )
            for pseudo, actual in ((1, wealth.l1), (2, wealth.l2)):
                q = s.learned_milli(s.ZERO, pseudo, s.MARGIN, sign) / 1000
                self.assertAlmostEqual(
                    actual, math.sumprod(expected, s.log_factors(q, s.MARGIN, sign))
                )
            old = wealth.l1
            wealth.step(0, 12, 0)
            q = s.learned_milli(expected, 1, s.MARGIN, sign) / 1000
            self.assertAlmostEqual(wealth.l1 - old, 12 * s.log_factors(q, s.MARGIN, sign)[1])

    def test_near_threshold_calls_exact_decision(self):
        counts = (2, 105, 1)
        log_a = math.log(float(s.exact_evidence("A", counts, s.MARGIN, 1)))
        with patch.object(s, "LOG_THRESHOLD", log_a + 5e-10):
            fixed = s.Direction(s.MARGIN, 1).fixed(counts)
            self.assertEqual(fixed.near & 1, 1)
            self.assertEqual(fixed.crossed & 1, 1)

    def test_simultaneous_crossing_is_terminal(self):
        stops = s.Stops(30)
        near = [0] * 9
        stops.record(s.Look(1, 1, 1), 3, near)
        stops.record(s.Look(1, 0, 1), 4, near)
        self.assertEqual((stops.outcomes[0], stops.rounds[0], near[0]), ("ERROR", 3, 1))
        self.assertEqual((stops.outcomes[1], stops.rounds[1]), ("INCONCLUSIVE", 30))


class ReadingTests(unittest.TestCase):
    def test_all_three_criteria(self):
        scenarios = {}
        ties = dict.fromkeys(s.RULES, 5)
        ties["M1"] = 6
        for label in s.SCENARIOS:
            rules = {}
            for name in s.RULES:
                counts = dict.fromkeys(s.OUTCOMES, 0)
                if label in s.BOUNDARY:
                    counts.update(PASS=5, BLOCK=5)
                    if name == "G" and label == "HN2":
                        counts["BLOCK"] = 6
                else:
                    counts[s.right_answer(label)] = 160 if name == "A" else 156
                    if name == "I" and label == "HK":
                        counts["BLOCK"] = 155
                counts["ERROR"] = int(name == "M2" and label == "K2")
                counts["INCONCLUSIVE"] = 200 - sum(counts.values())
                diff = s.Difference(-1, (-2, 0 if name == "J" and label == "H1" else -0.1))
                rates = {k: s.Rate(x, x / 200, (0, 1)) for k, x in counts.items()}
                rules[name] = s.RuleResult(rates, 1000, 5, 5, diff, 0)
            scenarios[label] = s.Scenario(200, rules)
        reading = s.reading_rule(ties, scenarios)
        self.assertTrue(reading["H"].clears)
        self.assertFalse(reading["G"].safe)
        self.assertEqual(reading["G"].max_wrong_block, ("HN2", 0.03))
        self.assertFalse(reading["I"].not_weaker)
        self.assertEqual(reading["I"].worst_right_gap, ("HK", -0.025))
        self.assertFalse(reading["J"].sooner_on_ties)
        self.assertFalse(reading["M1"].sooner_on_ties)
        self.assertFalse(reading["M2"].safe)
        report = s.reading_table(reading)
        for k, value in reading.items():
            line = next(line for line in report.splitlines() if line.startswith(f"| {k} |"))
            self.assertIn(f"| {str(value.safe).lower()} (", line)
            self.assertTrue(line.endswith(f"| {str(value.clears).lower()} |"))
        self.assertIn("HN2 3.0000%", report)


class CommandTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.campaigns = self.root / "campaigns.json"

    def fixture(self, bad: bool):
        rows = [
            {
                "minus": 0,
                "plus": 0,
                "zero": 12 * r,
                "errored": 0,
                "arci": "INCONCLUSIVE" if r < 7 else "PASS",
            }
            for r in range(1, 9)
        ]
        if bad:
            rows[-1]["arci"] = "INCONCLUSIVE"
        self.campaigns.write_text(
            json.dumps(
                {"campaigns": [{"label": "ties", "tasks": 12, "margin": "1/10", "rounds": rows}]}
            )
        )

    def command(self, jobs: int, out: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                "-B",
                s.__file__,
                "--out",
                str(out),
                "--streams",
                "2",
                "--null-streams",
                "3",
                "--jobs",
                str(jobs),
                "--campaigns",
                str(self.campaigns),
            ],
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
            capture_output=True,
            text=True,
            check=False,
        )

    def test_replay_first_verdict_and_totals(self):
        self.fixture(bad=False)
        result = s.replay(self.campaigns)
        (campaign,) = result.campaigns
        self.assertEqual(campaign.rounds, 8)
        self.assertEqual(campaign.first_round["A"], 7)
        self.assertEqual(campaign.verdicts["A"], "PASS")
        self.assertEqual(result.totals["A"], s.Total(7, 1, []))

    def test_replay_mismatch_after_first_decision_exits(self):
        self.fixture(bad=True)
        out = self.root / "bad"
        process = self.command(1, out)
        self.assertNotEqual(process.returncode, 0)
        self.assertIn("ties round 8: rule A differs", process.stderr)
        self.assertFalse(out.exists())

    def test_identical_bytes(self):
        self.fixture(bad=False)
        digests = []
        for i, jobs in enumerate((1, 1, 2)):
            out = self.root / str(i)
            proc = self.command(jobs, out)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertCountEqual(
                proc.stderr.splitlines(),
                [f"{k}: {3 if k in s.BOUNDARY else 2} streams" for k in s.SCENARIOS],
            )
            digests.append(
                tuple(
                    hashlib.sha256((out / filename).read_bytes()).digest()
                    for filename in ("results.json", "results.md")
                )
            )
        self.assertEqual(digests[0], digests[1])
        self.assertEqual(digests[0], digests[2])


if __name__ == "__main__":
    unittest.main()
