"""Exercise the public CLI using only hand-made campaigns in temporary directories."""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
import unittest
from collections.abc import Sequence
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

SCRIPT = Path(__file__).resolve().parents[1] / "sidebyside.py"
TIE = ("pass", "pass")
LOSS = ("pass", "fail")
GAIN = ("fail", "pass")
NEITHER = ("fail", "fail")
ERROR = ("error", "pass")
WAIT = "INCONCLUSIVE"

Pair = tuple[str, str]
# The fixture supplies ARCI history separately from the JSONL outcomes.
Entry = tuple[int, int, int, int, str]  # cumulative minus, zero, plus, errored, verdict


class SideBySideTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.out = self.root / "output"

    def campaign(
        self,
        name: str,
        rounds: Sequence[Sequence[Pair]],
        entries: Sequence[Entry],
        margin: str = "1/10",
        verdict_text: str = "",
    ) -> Path:
        campaign = self.root / name
        campaign.mkdir()
        (campaign / "rule.yaml").write_text(f"alpha: 1/20\nmargin: {margin}\n", encoding="utf-8")
        (campaign / "verdict.txt").write_text(verdict_text, encoding="utf-8")
        history: list[dict[str, Any]] = []
        for k, (pairs, entry) in enumerate(zip(rounds, entries, strict=True), 1):
            folder = campaign / f"round-{k:03d}"
            folder.mkdir()
            for side, file in enumerate(("baseline.jsonl", "candidate.jsonl")):
                lines = [
                    json.dumps({"task_id": f"t{i}", "outcome": pair[side]})
                    for i, pair in enumerate(pairs)
                ]
                if side:
                    lines.reverse()
                (folder / file).write_text("\n".join(lines) + "\n", encoding="utf-8")
            minus, zero, plus, errored, verdict = entry
            history.append(
                {
                    "round": k,
                    "pairs": minus + zero + plus + errored,
                    "counts": {"minus": minus, "zero": zero, "plus": plus, "errored": errored},
                    "verdict": verdict,
                }
            )
            (folder / "decision.json").write_text(
                json.dumps({"history": history}), encoding="utf-8"
            )
        return campaign

    def invoke(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-B", str(SCRIPT), "--out", str(self.out), *args],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=False,
        )

    def results(self, *args: str) -> dict[str, Any]:
        proc = self.invoke(*args)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads((self.out / "results.json").read_text(encoding="utf-8"))

    def test_all_ties_break_group_cost_and_identical_reports(self) -> None:
        ties = self.campaign(
            "ties",
            [[TIE] * 12] * 3,
            [(0, 12, 0, 0, WAIT), (0, 24, 0, 0, WAIT), (0, 36, 0, 0, "PASS")],
            verdict_text="Campaign summary\nPASS with all ties: round 3. These are extremes.\n",
        )
        # Only the final completed decision contains authoritative history.
        (ties / "round-001/decision.json").write_text("not read", encoding="utf-8")
        incomplete = ties / "round-004"
        incomplete.mkdir()
        (incomplete / "candidate.jsonl").write_text("unfinished", encoding="utf-8")
        self.campaign("loss", [[LOSS] * 12], [(12, 0, 0, 0, "BLOCK")])
        args = ("study/tied=./ties/", "study/loss=loss")
        result = self.results(*args)
        tied, loss = result["campaigns"]
        self.assertEqual((tied["label"], tied["path"]), ("study/tied", "./ties/"))
        self.assertEqual(tied["arci"], {"round": 3, "verdict": "PASS"})
        self.assertEqual([r["pairs"] for r in tied["rounds"]], [12, 24, 36])
        self.assertEqual([r["tango"]["verdict"] for r in tied["rounds"]], [WAIT, WAIT, "PASS"])
        self.assertEqual(
            tied["tango"],
            {
                "first_decided_round": 3,
                "first_verdict": "PASS",
                "same_data": "PASS",
                "stable": True,
                "differing_rounds": [],
                "agrees_with_arci": True,
            },
        )
        self.assertEqual(tied["bootstrap"], {**tied["tango"], "first_decided_round": 1})
        self.assertEqual(tied["rounds"][0]["bootstrap"]["interval"], ["0", "0"])
        self.assertEqual(
            tied["confidence_sequence"],
            {"round": 3, "pairs": 36, "verdict": WAIT, "agrees_with_arci": False},
        )
        self.assertEqual(
            (
                tied["tasks"],
                tied["margin"],
                tied["all_ties_floor_pairs"],
                tied["all_ties_floor_rounds"],
                tied["arci_all_ties_round"],
            ),
            (12, "1/10", 36, 3, 3),
        )
        for method in ("tango", "bootstrap"):
            self.assertEqual(loss[method]["same_data"], "BLOCK")
            self.assertEqual(loss[method]["first_decided_round"], 1)
        self.assertIsNone(loss["arci_all_ties_round"])
        self.assertEqual(
            result["groups"]["study"],
            {
                "n_star": 3,
                "fixed_cost_rounds": 6,
                "arci_cost_rounds": 4,
                "cap_cost_rounds": None,
                "campaigns": [
                    {"label": "study/tied", "round": 3, "verdict": "PASS", "data_short": False},
                    {"label": "study/loss", "round": 1, "verdict": "BLOCK", "data_short": True},
                ],
            },
        )
        self.assertEqual(result["python_version"], platform.python_version())
        self.assertEqual(
            result["sha256"],
            {
                p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in (SCRIPT, SCRIPT.with_name("rivals_b1.py"))
            },
        )

        files = [self.out / name for name in ("results.json", "results.md")]
        first = [file.read_bytes() for file in files]
        tables = [chunk for chunk in first[1].decode().split("\n\n") if chunk.startswith("|")]
        self.assertEqual([len(t.strip().splitlines()) - 2 for t in tables], [2, 2, 3, 1])
        self.results(*args)
        self.assertEqual(first, [file.read_bytes() for file in files])

    def test_mixed_pairs_and_narrow_margin(self) -> None:
        pairs = [TIE, LOSS, ERROR, GAIN, NEITHER, ("fail", "invalid"), ("error", "error")]
        self.campaign("mixed", [pairs], [(1, 2, 1, 3, WAIT)], "1/20", "Campaign still running.\n")
        result = self.results("group/mixed=mixed")
        c = result["campaigns"][0]
        row = c["rounds"][0]
        self.assertEqual(
            [row[key] for key in ("pairs", "minus", "zero", "plus", "errored")], [4, 1, 2, 1, 3]
        )
        self.assertEqual(
            (c["tasks"], c["all_ties_floor_pairs"], c["all_ties_floor_rounds"]), (7, 72, 11)
        )
        for rule in ("tango", "bootstrap", "confidence_sequence"):
            self.assertIsNone(c[rule]["agrees_with_arci"])
        self.assertIsNone(c["tango"]["first_decided_round"])
        self.assertIsNone(c["tango"]["stable"])
        self.assertIsNone(result["groups"]["group"]["n_star"])

    def test_fixed_rule_revises_and_does_not_replace_same_data(self) -> None:
        self.campaign(
            "swing", [[GAIN] * 12, [LOSS] * 12], [(0, 0, 12, 0, WAIT), (12, 0, 12, 0, "PASS")]
        )
        c = self.results("g/swing=swing")["campaigns"][0]
        for method in ("tango", "bootstrap"):
            self.assertEqual(
                c[method],
                {
                    "same_data": WAIT,
                    "first_decided_round": 1,
                    "first_verdict": "PASS",
                    "stable": False,
                    "differing_rounds": [2],
                    "agrees_with_arci": False,
                },
            )

    def test_bootstrap_seed_uses_full_label_and_prefix(self) -> None:
        pairs = [GAIN] * 7 + [LOSS] * 3 + [TIE] * 20
        self.campaign("mixed", [pairs, pairs], [(3, 20, 7, 0, WAIT), (6, 40, 14, 0, WAIT)])
        args = ("trial/a=mixed", "two/a=mixed")
        result = self.results(*args)
        # Reference endpoints from rivals_b1 on these synthetic counts and SHA-256 seeds.
        for campaign, expected in zip(
            result["campaigns"],
            ([["-1/15", "401/1200"], ["-1/60", "17/60"]], [["-1/15", "1/3"], ["0", "4/15"]]),
            strict=True,
        ):
            self.assertEqual([r["bootstrap"]["interval"] for r in campaign["rounds"]], expected)
        reports = [self.out / "results.json", self.out / "results.md"]
        first = [p.read_bytes() for p in reports]
        self.results(*args)
        self.assertEqual(first, [p.read_bytes() for p in reports])

    def test_inconclusive_campaign_contributes_cost_but_does_not_set_size(self) -> None:
        self.campaign("loss", [[LOSS] * 12], [(12, 0, 0, 0, "BLOCK")])
        self.campaign(
            "ties",
            [[TIE] * 12] * 3,
            [(0, 12, 0, 0, WAIT), (0, 24, 0, 0, WAIT), (0, 36, 0, 0, WAIT)],
        )
        group = self.results("g/loss=loss", "g/ties=ties")["groups"]["g"]
        self.assertEqual(
            (group["n_star"], group["fixed_cost_rounds"], group["arci_cost_rounds"]), (1, 2, 4)
        )
        self.assertEqual(
            group["campaigns"][1],
            {"label": "g/ties", "round": 1, "verdict": WAIT, "data_short": False},
        )

    def test_cs_stops_at_observed_round_with_errors(self) -> None:
        self.campaign(
            "cs",
            [[ERROR] * 12, [LOSS] * 12, [LOSS] * 12, [ERROR] * 12],
            [
                (0, 0, 0, 12, WAIT),
                (12, 0, 0, 12, WAIT),
                (24, 0, 0, 12, WAIT),
                (24, 0, 0, 24, "BLOCK"),
            ],
        )
        c = self.results("g/cs=cs")["campaigns"][0]
        self.assertEqual(
            c["confidence_sequence"],
            {"verdict": "BLOCK", "pairs": 24, "round": 3, "agrees_with_arci": True},
        )
        self.assertIsNone(c["rounds"][0]["cs_interval"])
        self.assertEqual(c["rounds"][0]["tango"], {"verdict": WAIT, "interval": None})
        self.assertEqual(c["rounds"][0]["bootstrap"], {"verdict": WAIT, "interval": None})
        self.assertEqual(c["rounds"][2]["cs_interval"], c["rounds"][3]["cs_interval"])

    def test_no_fixed_size_if_any_arci_decision_has_no_tango_decision(self) -> None:
        self.campaign("loss", [[LOSS] * 12], [(12, 0, 0, 0, "BLOCK")])
        self.campaign("ties", [[TIE] * 12], [(0, 12, 0, 0, "PASS")])
        group = self.results("g/a=loss", "g/b=ties")["groups"]["g"]
        self.assertIsNone(group["n_star"])
        self.assertIsNone(group["fixed_cost_rounds"])
        self.assertEqual(group["arci_cost_rounds"], 2)
        for look in group["campaigns"]:
            self.assertIsNone(look["verdict"])
            self.assertIsNone(look["data_short"])

    def test_intermediate_count_mismatch_exits_before_writing(self) -> None:
        self.campaign("wrong", [[TIE], [TIE]], [(1, 0, 0, 0, WAIT), (0, 2, 0, 0, WAIT)])
        proc = self.invoke("g/bad=wrong")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("round-001", proc.stderr)
        self.assertIn("minus mismatch: paired data 0, history 1", proc.stderr)
        self.assertFalse(self.out.exists())

    def test_missing_or_duplicate_history_round_fails(self) -> None:
        folder = self.campaign("gap", [[TIE], [TIE]], [(0, 1, 0, 0, WAIT), (0, 2, 0, 0, WAIT)])
        decision = folder / "round-002/decision.json"
        rows = json.loads(decision.read_text(encoding="utf-8"))["history"]
        for bad in (rows[1:], [rows[0], rows[0]], rows[::-1]):
            with self.subTest(history=bad):
                decision.write_text(json.dumps({"history": bad}), encoding="utf-8")
                proc = self.invoke("g/gap=gap")
                self.assertNotEqual(proc.returncode, 0)
                self.assertIn("history rounds 1..2", proc.stderr)

    def test_snapshot_is_read_when_the_outcome_file_is_absent(self) -> None:
        campaign = self.campaign("snap", [[TIE] * 12], [(0, 12, 0, 0, WAIT)])
        for side in ("baseline", "candidate"):
            (campaign / "round-001" / f"{side}.jsonl").rename(
                campaign / "round-001" / f"{side}.snapshot.jsonl"
            )
        result = self.invoke(f"g/snap={campaign}")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads((self.out / "results.json").read_text(encoding="utf-8"))
        self.assertEqual(data["campaigns"][0]["rounds"][0]["zero"], 12)

    def test_duplicate_or_unmatched_task_fails(self) -> None:
        folder = self.campaign("bad", [[TIE, LOSS]], [(1, 1, 0, 0, WAIT)])
        candidate = folder / "round-001/candidate.jsonl"
        original = candidate.read_text(encoding="utf-8")
        for contents, message in (
            (original + original, "duplicate task_id"),
            (original.replace("t1", "unpaired"), "task sets differ"),
        ):
            with self.subTest(message=message):
                candidate.write_text(contents, encoding="utf-8")
                proc = self.invoke("g/pair=bad")
                self.assertNotEqual(proc.returncode, 0)
                self.assertIn(message, proc.stderr)
