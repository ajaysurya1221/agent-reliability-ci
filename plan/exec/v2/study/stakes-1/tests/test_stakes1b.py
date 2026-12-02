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
from unittest.mock import Mock, patch

import stakes1b as study

A = (Fraction(1, 4), Fraction(1, 2))
G = (*A, Fraction(3, 4))


def mixture(stakes: tuple[Fraction, ...], counts: tuple[int, int, int], sign: int) -> Fraction:
    """Direct rational products of the specified factors at margin 1/10."""
    losses, ties, wins = counts
    total = Fraction(0)
    for q in stakes:
        if sign == 1:
            minus, zero, plus = 1 - q, 1 + q / 9, 1 + 11 * q / 9
        else:
            minus, zero, plus = 1 + 9 * q / 11, 1 - q / 11, 1 - q
        total += minus**losses * zero**ties * plus**wins
    return total / len(stakes)


class SwitchTests(unittest.TestCase):
    def setUp(self) -> None:
        self.stream = study.Stream(study.directions(Fraction(1, 10)))

    def assert_wealth(self, passed: Fraction, blocked: Fraction) -> None:
        self.assertAlmostEqual(self.stream.passing.log_s, math.log(passed), places=12)
        self.assertAlmostEqual(self.stream.blocking.log_s, math.log(blocked), places=12)

    def test_all_ties_follow_g_and_first_pass_at_five(self) -> None:
        for r in range(1, 9):
            look = self.stream.step(0, 12, 0)
            self.assertIsNone(self.stream.switch_round)
            self.assertEqual(look.outcome(4), look.outcome(2))
            self.assertEqual(look.outcome(4), "PASS" if r >= 5 else "INCONCLUSIVE")
            self.assert_wealth(mixture(G, (0, 12 * r, 0), 1), mixture(G, (0, 12 * r, 0), -1))

    def test_round_one_loss_carries_g_into_one_suffix_mixture(self) -> None:
        self.stream.step(1, 11, 0)
        self.stream.step(0, 10, 2)
        self.stream.step(3, 8, 1)
        self.assertEqual(self.stream.switch_round, 1)
        self.assert_wealth(
            mixture(G, (1, 11, 0), 1) * mixture(A, (3, 18, 3), 1),
            mixture(G, (1, 11, 0), -1) * mixture(A, (3, 18, 3), -1),
        )

    def test_trigger_round_still_uses_g(self) -> None:
        self.stream.step(0, 12, 0)
        self.stream.step(0, 12, 0)
        self.stream.step(0, 10, 2)
        self.assertEqual(self.stream.switch_round, 3)
        self.assert_wealth(mixture(G, (0, 34, 2), 1), mixture(G, (0, 34, 2), -1))
        self.stream.step(2, 10, 0)
        self.assert_wealth(
            mixture(G, (0, 34, 2), 1) * mixture(A, (2, 10, 0), 1),
            mixture(G, (0, 34, 2), -1) * mixture(A, (2, 10, 0), -1),
        )

    def test_error_is_loss_for_pass_win_for_block(self) -> None:
        self.stream.step(0, 11, 0, 1)
        self.stream.step(0, 12, 0)
        self.assertEqual(self.stream.switch_round, 1)
        self.assert_wealth(
            mixture(G, (1, 11, 0), 1) * mixture(A, (0, 12, 0), 1),
            mixture(G, (0, 11, 1), -1) * mixture(A, (0, 12, 0), -1),
        )

    def test_near_threshold_uses_exact_for_fixed_and_float_for_s(self) -> None:
        counts = (0, 84, 0)
        for bit, stakes in ((1, A), (2, G)):
            exact = mixture(stakes, counts, 1)
            self.assertGreater(exact, 40)
            with patch.object(study, "LOG_THRESHOLD", math.log(exact) + 5e-10):
                stream = study.Stream(study.directions(Fraction(1, 10)))
                look = stream.step(*counts)
            self.assertEqual(look.near & bit, bit)
            self.assertEqual(look.outcome(bit), "PASS")
            if stakes == G:
                self.assertEqual(look.near & 4, 4)
                self.assertEqual(look.outcome(4), "INCONCLUSIVE")

    def test_switch_summary_ends_at_s_stop(self) -> None:
        # The two paths have one win each, in round 2 and round 6 respectively.
        # On the second path S has already passed on ties at round 5.
        draws = []
        for first_win in (2, 6):
            path = [0] * (12 * 30)
            path[12 * (first_win - 1)] = 999
            draws.append(Mock(randrange=Mock(side_effect=path)))
        with (
            patch.dict(study.SCENARIOS, {"fixture": ((0, 1),) * 12}),
            patch.object(study.random, "Random", side_effect=draws),
            patch("sys.stderr"),
        ):
            result = study.simulate("fixture", 2)
        self.assertEqual(result.mean_switch_round, 2)
        self.assertEqual(result.never_switch_share, 0.5)

    def test_simultaneous_crossing_stops_once_and_other_rules_reach_cap(self) -> None:
        stops = study.Stops(30)
        near = [0, 0, 0]
        stops.record(study.Look(4, 4, 4), 3, near)
        stops.record(study.Look(4, 0, 4), 4, near)
        self.assertEqual(stops.outcomes, ["INCONCLUSIVE", "INCONCLUSIVE", "ERROR"])
        self.assertEqual(stops.rounds, [30, 30, 3])
        self.assertEqual(near, [0, 0, 1])


class CommandTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.campaigns = self.root / "campaigns.json"
        # One error in round 1 followed only by ties. A first passes at 8.
        rows = [
            dict(
                minus=0,
                zero=r * 12 - 1,
                plus=0,
                errored=1,
                arci="PASS" if r >= 8 else "INCONCLUSIVE",
            )
            for r in range(1, 10)
        ]
        self.campaigns.write_text(
            json.dumps(
                {"campaigns": [dict(label="one error", tasks=12, margin="1/10", rounds=rows)]}
            )
        )

    def run_cli(self, out: Path, jobs: int, rounds: int) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                "-B",
                study.__file__,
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
                "--expect-rounds",
                str(rounds),
            ],
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
            capture_output=True,
            text=True,
            check=False,
        )

    def test_replay_error_triggers_switch(self) -> None:
        (campaign,) = study.replay(self.campaigns).campaigns
        self.assertEqual(campaign.first_round, {"A": 8, "G": 7, "S": 8})
        self.assertEqual(campaign.verdicts, dict.fromkeys(("A", "G", "S"), "PASS"))

    def test_expect_rounds_checks_complete_replay(self) -> None:
        out = self.root / "out"
        proc = self.run_cli(out, 1, 8)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("9 rounds, expected 8", proc.stderr)
        self.assertFalse(out.exists())

    def test_identical_output_bytes_across_reruns_and_jobs(self) -> None:
        digests = []
        for i, jobs in enumerate((1, 1, 2)):
            out = self.root / str(i)
            proc = self.run_cli(out, jobs, 9)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            digests.append(
                [
                    hashlib.sha256((out / filename).read_bytes()).digest()
                    for filename in ("results.json", "results.md")
                ]
            )
        self.assertEqual(digests[0], digests[1])
        self.assertEqual(digests[0], digests[2])


if __name__ == "__main__":
    unittest.main()
