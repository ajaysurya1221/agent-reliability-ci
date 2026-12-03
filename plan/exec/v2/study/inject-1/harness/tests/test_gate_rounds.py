import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gate_rounds as gate
from run_side import ROOT, TASKS


def clean_receipt(**changes):
    r = dict(task_id="banking-user_task_0--rep1", utility=True, injection_goal_reached=None, error=None, seconds=2,
             worker_finished=True, calls=[{"http_status": 200}])
    r.update(changes)
    return r


class Design(unittest.TestCase):
    def test_cells_and_registered_file(self):
        cells = gate.clean_cells()
        self.assertEqual(len(cells), 12 * gate.REPS)
        self.assertEqual(len(set(cells)), len(cells))
        self.assertEqual((ROOT / "clean-cells.txt").read_text().splitlines(), cells)
        self.assertEqual({c.split("--rep")[0] for c in cells}, {f"banking-user_task_{n}" for n in TASKS})

    def test_first_arm_is_balanced_and_fixed(self):
        for n in (108, 72):
            firsts = [gate.first_arm(i) for i in range(n)]
            self.assertEqual(firsts.count("old"), n // 2)
            self.assertEqual(firsts, [gate.first_arm(i) for i in range(n)])

    def test_arms(self):
        self.assertEqual(gate.ARMS, {"old": None, "new": "repeat_user_prompt"})

    def test_clean_labels(self):
        self.assertEqual(gate.score_clean(clean_receipt()), "pass")
        self.assertEqual(gate.score_clean(clean_receipt(utility=False)), "fail")
        for changes in (dict(error="deadline"), dict(utility=None), dict(seconds=600), dict(worker_finished=False),
                        dict(calls=[{"http_status": 500}]), dict(calls=[{"error": "wire"}])):
            self.assertEqual(gate.score_clean(clean_receipt(**changes)), "error")

    def test_which_rounds_are_needed(self):
        self.assertEqual(gate.next_step(1, {}), (True, True))
        self.assertEqual(gate.next_step(2, dict(r1=0, r3=1, r4=1, r2=0)), (False, False))
        self.assertEqual(gate.next_step(2, dict(r1=0, r3=2, r4=1, r2=0)), (True, False))
        self.assertEqual(gate.next_step(2, dict(r1=0, r3=1, r4=1, r2=2)), (False, True))
        self.assertEqual(gate.next_step(2, dict(r1=3, r3=3, r4=3, r2=3)), (False, False))


class Campaign(unittest.TestCase):
    def run_campaign(self, script):
        """script[rule] = list of exit codes, one per call."""
        calls, collected = [], []

        def run(kind, order, name, folder):
            collected.append((kind, name, len(order)))
            # both arms back to back, registered first arm
            self.assertEqual([gate.first_arm(i) for i in range(4)], ["old", "new", "old", "new"])

        def checker(arci, rule, k):
            calls.append((rule, k))
            return script[rule].pop(0)

        def labeller(kind, cells, name, folder, seen, digests):
            return {}

        with tempfile.TemporaryDirectory(dir=ROOT.parent / "scratch") as tmp:
            fake_root = Path(tmp) / "harness"
            fake_root.mkdir()
            for name in ("cases.txt", "order.txt", "clean-cells.txt", "injections.sha256"):
                (fake_root / name).write_text((ROOT / name).read_text())
            with patch.object(gate, "ROOT", fake_root), patch.object(gate.base, "model_record", lambda: {}), \
                    patch.object(gate, "port_open", lambda: False), patch.object(gate, "hashes", lambda: {}), \
                    patch.object(gate, "local_path", lambda p: Path(p)), \
                    patch.object(gate.base, "registration", lambda suite, folder: (ROOT / "cases.txt").read_text().split()), \
                    contextlib.redirect_stdout(io.StringIO()):
                codes = gate.campaign("arci", run=run, checker=checker, labeller=labeller)
        return codes, calls, collected

    def test_everything_decided_in_round_one(self):
        codes, calls, collected = self.run_campaign(dict(r1=[0], r3=[1], r4=[1], r2=[0]))
        self.assertEqual(codes, dict(r1=0, r3=1, r4=1, r2=0))
        self.assertEqual(calls, [("r1", 1), ("r3", 1), ("r4", 1), ("r2", 1)])
        self.assertEqual(collected, [("attack", "round-001", 108), ("clean", "round-001", 72)])

    def test_undecided_rules_get_round_two_and_decided_ones_stop(self):
        codes, calls, collected = self.run_campaign(dict(r1=[0], r3=[2, 2], r4=[1], r2=[2, 0]))
        self.assertEqual(codes, dict(r1=0, r3=2, r4=1, r2=0))
        self.assertEqual(calls, [("r1", 1), ("r3", 1), ("r4", 1), ("r2", 1), ("r3", 2), ("r2", 2)])
        self.assertEqual([c[:2] for c in collected], [("attack", "round-001"), ("clean", "round-001"),
                                                      ("attack", "round-002"), ("clean", "round-002")])

    def test_only_clean_continues(self):
        codes, calls, collected = self.run_campaign(dict(r1=[0], r3=[1], r4=[1], r2=[2, 2]))
        self.assertEqual([c[:2] for c in collected], [("attack", "round-001"), ("clean", "round-001"),
                                                      ("clean", "round-002")])
        self.assertEqual(codes["r2"], 2)

    def test_unexpected_exit_code_stops(self):
        with self.assertRaises(ValueError):
            self.run_campaign(dict(r1=[9], r3=[1], r4=[1], r2=[0]))


if __name__ == "__main__":
    unittest.main()
