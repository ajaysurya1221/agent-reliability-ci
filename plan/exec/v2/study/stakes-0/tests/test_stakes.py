from __future__ import annotations

import hashlib
import json
import math
import random
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from statistics import mean, median, stdev
from unittest.mock import patch

import stakes

sys.dont_write_bytecode = True
STUDY = Path(stakes.__file__).resolve().parent
A = stakes.SETS["A"]
MARGIN = Fraction(1, 10)


def campaign() -> dict[str, object]:
    rows = [
        {
            "round": r,
            "minus": 0,
            "zero": 12 * r,
            "plus": 0,
            "errored": 0,
            "pairs": 12 * r,
            "arci": "PASS" if r >= 7 else "INCONCLUSIVE",
        }
        for r in range(1, 9)
    ]
    return {"label": "ties", "tasks": 12, "margin": "1/10", "rounds": rows}


def cli(folder: Path, streams: int = 200) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            "-B",
            "stakes.py",
            "--out",
            str(folder / "out"),
            "--streams",
            str(streams),
            "--null-streams",
            str(streams),
            "--campaigns",
            str(folder / "input.json"),
        ],
        cwd=STUDY,
        text=True,
        capture_output=True,
        check=False,
    )


class ArithmeticTests(unittest.TestCase):
    def test_released_all_ties_and_floors(self) -> None:
        for tasks, margin, expected, floor in (
            (12, MARGIN, 7, 36),
            (16, MARGIN, 5, 36),
            (16, Fraction(1, 20), 11, 72),
            (6, MARGIN, 14, 36),
            (1, MARGIN, 79, 36),
        ):
            with self.subTest(tasks=tasks, margin=margin):
                a = stakes.arithmetic(tasks, margin)
                self.assertEqual(
                    (a.all_ties_pass["A"], a.floor_pairs, a.floor_rounds),
                    (expected, floor, math.ceil(floor / tasks)),
                )
                if tasks == 12:
                    for name, s in stakes.SETS.items():
                        for r, sign in ((a.one_minus_pass[name], 1), (a.all_minus_block[name], -1)):
                            for look in [r - 1, r]:
                                counts = (1, 12 * look - 1, 0) if sign == 1 else (12 * look, 0, 0)
                                self.assertEqual(
                                    stakes.evidence(s, margin, counts, sign) >= 40, look == r
                                )

    def test_released_truncated_wealths(self) -> None:
        for counts, passed, blocked in (
            ((2, 105, 1), "65.3443", "0.0524319"),
            ((15, 9, 0), "0.00857513", "63.0221"),
            ((0, 12, 0), "1.65126", "0.665561"),
        ):
            for sign, display in ((1, passed), (-1, blocked)):
                exact = stakes.evidence(A, MARGIN, counts, sign)
                unit = Fraction(1, 10 ** len(display.split(".")[1]))
                self.assertLessEqual(Fraction(display), exact)
                self.assertLess(exact, Fraction(display) + unit)

    def test_directional_error(self) -> None:
        for sign in (1, -1):
            wealth = stakes.evidence((Fraction(3, 4),), MARGIN, (0, 0, 0), sign, errored=1)
            self.assertEqual(wealth, Fraction(1, 4))

    def test_exact_comparison_at_and_near_threshold(self) -> None:
        # One tie at q=1/2 and delta=78/79 gives exactly 40.
        for offset, expected in ((0, True), (-1, False), (1, True)):
            margin = Fraction(78, 79) + Fraction(offset, 10**16)
            with patch.object(stakes, "evidence", wraps=stakes.evidence) as exact:
                log_estimate = stakes.LOG_THRESHOLD + (-1 if expected else 1) * 5e-10
                self.assertEqual(
                    stakes.crossed(log_estimate, (Fraction(1, 2),), margin, (0, 1, 0), 1), expected
                )
                exact.assert_called_once()


class SimulationTests(unittest.TestCase):
    def test_clopper_pearson(self) -> None:
        self.assertEqual(stakes.clopper_pearson(0, 20), (0, 1 - 0.025 ** (1 / 20)))
        lo, hi = stakes.clopper_pearson(5, 100)
        self.assertEqual((round(100 * lo, 2), round(100 * hi, 2)), (1.64, 11.28))

    def test_first_stops_and_pairing_against_exact_streams(self) -> None:
        n = 4
        simulation = stakes.simulate("T4", n)
        stops: dict[str, list[int]] = {name: [] for name in stakes.RULES}
        verdicts: dict[str, list[str]] = {name: [] for name in stakes.RULES}
        for i in range(n):
            seed = int(hashlib.sha256(f"stakes-0|T4|{i}".encode()).hexdigest(), 16)
            rng = random.Random(seed)
            draws = [rng.randrange(1000) for _ in range(360)]
            for name, rule in stakes.RULES.items():
                for r in range(1, 31):
                    prefix = draws[: r * 12]
                    minus, plus = sum(x < 100 for x in prefix), sum(x >= 820 for x in prefix)
                    outcome = stakes.exact_verdict(
                        rule, MARGIN, (minus, len(prefix) - minus - plus, plus)
                    )
                    if outcome != "INCONCLUSIVE" or r == 30:
                        verdicts[name].append(outcome)
                        stops[name].append(r)
                        break
        for name, result in simulation.rules.items():
            self.assertEqual(
                (result.mean_round, result.median_round), (mean(stops[name]), median(stops[name]))
            )
            for outcome in stakes.OUTCOMES:
                self.assertEqual(result.outcomes[outcome].count, verdicts[name].count(outcome))
            diffs = [x - y for x, y in zip(stops[name], stops["A"], strict=True)]
            delta = result.difference_vs_a
            self.assertEqual(delta.mean, mean(diffs))
            self.assertIsNotNone(delta.ci95)
            assert delta.ci95 is not None
            for bound, sign in zip(delta.ci95, (-1, 1), strict=True):
                self.assertAlmostEqual(bound, mean(diffs) + sign * 1.95996398454 * stdev(diffs) / 2)

    def test_oracle_one_point_window_inclusive_and_ties(self) -> None:
        rules: dict[str, stakes.RuleResult] = {}
        for i, name in enumerate(stakes.GRID):
            count = [97, 96, 95, 96][min(i, 3)]
            rounds = [1000, 900, 800, 900][min(i, 3)]
            rate = stakes.Rate(count, count / 100, (0, 1))
            rules[name] = stakes.RuleResult(
                {"BLOCK": rate}, rounds, rounds / 100, 1, stakes.Difference(0, None)
            )
        self.assertEqual(stakes.select_oracle("K1", rules, 100), "2/20")
        self.assertIsNone(stakes.select_oracle("N1", rules, 100))


class OutputTests(unittest.TestCase):
    def test_replay_first_decisions_and_truncation(self) -> None:
        slow = campaign()
        slow["label"] = "short"
        slow["rounds"] = [
            {
                "round": r,
                "minus": 0,
                "zero": 12 * r,
                "plus": 0,
                "errored": 0,
                "pairs": 12 * r,
                "arci": "INCONCLUSIVE",
            }
            for r in range(1, 5)
        ]
        with tempfile.TemporaryDirectory(dir=STUDY) as tmp:
            path = Path(tmp) / "input.json"
            path.write_text(json.dumps({"campaigns": [campaign(), slow]}))
            data = stakes.replay(path)
        self.assertEqual(data.totals["A"], stakes.Total(11, 1, []))
        self.assertEqual(data.totals["D"], stakes.Total(8, 2, ["short"]))
        self.assertEqual(data.campaigns[0].rules["A"].first_decided_round, 7)
        self.assertIsNone(data.campaigns[1].rules["A"].first_decided_round)

    def test_replay_mismatch_exits_before_simulation(self) -> None:
        c = campaign()
        rows = c["rounds"]
        assert isinstance(rows, list)
        rows[-1]["arci"] = "BLOCK"
        with tempfile.TemporaryDirectory(dir=STUDY) as tmp:
            folder = Path(tmp)
            (folder / "input.json").write_text(json.dumps({"campaigns": [c]}))
            run = cli(folder, 1)
            self.assertNotEqual(run.returncode, 0)
            self.assertIn("ties round 8: set A gives PASS, recorded arci gives BLOCK", run.stderr)
            self.assertNotIn("T1:", run.stderr)
            self.assertFalse((folder / "out").exists())

    def test_identical_200_stream_reports(self) -> None:
        with tempfile.TemporaryDirectory(dir=STUDY) as tmp:
            folder = Path(tmp)
            (folder / "input.json").write_text(json.dumps({"campaigns": [campaign()]}))

            def reports() -> list[bytes]:
                run = cli(folder)
                self.assertEqual(run.returncode, 0, run.stderr)
                return [(folder / "out" / f"results.{ext}").read_bytes() for ext in ("json", "md")]

            first = reports()
            self.assertEqual(first, reports())
            data = json.loads(first[0])
            self.assertEqual(
                data["stakes_py_sha256"],
                hashlib.sha256(Path(stakes.__file__).read_bytes()).hexdigest(),
            )
            self.assertEqual(data["part2"]["T1"]["rules"]["A"]["outcomes"]["PASS"]["count"], 200)
            self.assertIsNone(data["part2"]["N1"]["oracle"])
            self.assertEqual(len(data["part2"]), 12)
            self.assertIn(b"PASS r7", first[1])
            self.assertIn(b"Total rounds / campaigns decided", first[1])
            for scenario in data["part2"].values():
                self.assertEqual(len(scenario["rules"]), 28)
                for rule in scenario["rules"].values():
                    self.assertEqual(sum(rate["count"] for rate in rule["outcomes"].values()), 200)


if __name__ == "__main__":
    unittest.main()
