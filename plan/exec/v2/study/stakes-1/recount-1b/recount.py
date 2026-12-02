"""Independent Stakes 1b recount. Run with /opt/homebrew/bin/python3.14 -I -B."""

import hashlib
import json
import math
import random
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
from time import monotonic

HERE = Path(__file__).resolve().parent
REPLAY = HERE.parent.parent / "sidebyside-0/output/results.json"
RULES = ("A", "G", "S")
OUTCOMES = ("INCONCLUSIVE", "PASS", "BLOCK", "ERROR")
THRESHOLD = math.log(40)
TOL = 1e-9
CAP = 30
BOUNDARY = {"N1", "N2", "N3", "HN1", "HN2"}

# Per-thousand minus and plus probabilities, in task order.
SCENARIOS = {
    name: [(minus, plus)] * 12
    for name, minus, plus in [
        ("T1", 0, 0), ("T2", 20, 10), ("T3", 70, 70), ("T4", 100, 180),
        ("T5", 150, 150), ("T6", 80, 30), ("N1", 100, 0), ("N2", 200, 100),
        ("N3", 300, 200), ("K1", 125, 0), ("K2", 250, 50), ("K3", 625, 0),
    ]
}
SCENARIOS.update({
    "H1": [(0, 0)] * 10 + [(150, 50), (200, 250)],
    "H2": [(0, 0)] * 8 + [(300, 300)] * 4,
    "H3": [(0, 0)] * 11 + [(600, 0)],
    "HN1": [(0, 0)] * 10 + [(600, 0)] * 2,
    "HN2": [(0, 0)] * 10 + [(1000, 0), (200, 0)],
    "HK": [(0, 0)] * 10 + [(1000, 0)] * 2,
})


class Evidence:
    def __init__(self, margin):
        self.factors = {}
        for direction in (1, -1):
            stakes = (Fraction(1, 4), Fraction(1, 2), Fraction(3, 4))
            self.factors[direction] = [
                tuple(1 + direction * q * (x + margin) / (1 - direction * margin)
                      for x in (-1, 0, 1))
                for q in stakes
            ]
        self.logs = {
            side: [tuple(map(math.log, factors)) for factors in rows]
            for side, rows in self.factors.items()
        }
        # Many streams share cumulative counts. Cache only fixed-mixture queries.
        self.mixtures = lru_cache(maxsize=65536)(self._mixtures)

    def _mixtures(self, side, m, z, p):
        products = [math.exp(m * a + z * b + p * c) for a, b, c in self.logs[side]]
        a_log = math.log(math.fsum(products[:2]) / 2)
        g_log = math.log(math.fsum(products) / 3)
        decisions = []
        for size, value in ((2, a_log), (3, g_log)):
            if abs(value - THRESHOLD) <= TOL:
                wealth = sum(a**m * b**z * c**p for a, b, c in self.factors[side][:size])
                decisions.append(wealth >= 40 * size)
            else:
                decisions.append(value >= THRESHOLD)
        return a_log, g_log, decisions[0], decisions[1]


class PathState:
    def __init__(self, evidence):
        self.evidence = evidence
        self.anchor = None
        self.first = [None, None, None]
        self.near = 0

    def look(self, r, m, z, p, errors=0):
        mix = self.evidence.mixtures
        pos = mix(1, m + errors, z, p)
        neg = mix(-1, m, z, p + errors)
        s_pos, s_neg = pos[1], neg[1]
        if self.first[2] is None:
            if self.anchor is None:
                if m + p + errors:
                    self.anchor = m, z, p, errors, s_pos, s_neg
            else:
                am, az, ap, ae, base_pos, base_neg = self.anchor
                s_pos = base_pos + mix(1, m - am + errors - ae, z - az, p - ap)[0]
                s_neg = base_neg + mix(-1, m - am, z - az, p - ap + errors - ae)[0]
            self.near += min(abs(s_pos - THRESHOLD), abs(s_neg - THRESHOLD)) <= TOL
        decisions = (
            pos[2] + 2 * neg[2],
            pos[3] + 2 * neg[3],
            (s_pos >= THRESHOLD) + 2 * (s_neg >= THRESHOLD),
        )
        for i, code in enumerate(decisions):
            if code and self.first[i] is None:
                self.first[i] = (r, OUTCOMES[code])
        return OUTCOMES[decisions[0]]


def arithmetic():
    rows = {}
    for tasks, margin in ((12, "1/10"), (16, "1/10"), (16, "1/20"), (6, "1/10"), (1, "1/10")):
        evidence = Evidence(Fraction(margin))
        paths = ["all ties"]
        if tasks == 12:
            paths.extend(["one loss", "all losses"])
        for path in paths:
            state = PathState(evidence)
            for r in range(1, 1001):
                m = {"all ties": 0, "one loss": 1, "all losses": tasks * r}[path]
                state.look(r, m, tasks * r - m, 0)
                if all(state.first):
                    break
            expected = "BLOCK" if path == "all losses" else "PASS"
            assert all(item and item[1] == expected for item in state.first)
            rows[f"{tasks} x {margin}, {path}"] = {
                rule: item[0] for rule, item in zip(RULES, state.first, strict=True)
            }
    return rows


def simulation(name):
    count = 100_000 if name in BOUNDARY else 20_000
    tasks = [(m, 1000 - p) for m, p in SCENARIOS[name]]
    evidence = Evidence(Fraction(1, 10))
    totals = {rule: dict.fromkeys((*OUTCOMES, "sum_rounds"), 0) for rule in RULES}
    near = 0
    for i in range(count):
        digest = hashlib.sha256(f"stakes-1b|{name}|{i}".encode()).digest()
        draw = random.Random(int.from_bytes(digest, "big")).randrange
        state = PathState(evidence)
        m = p = 0
        for r in range(1, CAP + 1):
            for lower, upper in tasks:
                u = draw(1000)
                if u < lower:
                    m += 1
                elif u >= upper:
                    p += 1
            state.look(r, m, 12 * r - m - p, p)
            if all(state.first):
                break
        near += state.near
        for rule, decision in zip(RULES, state.first, strict=True):
            stop, verdict = decision or (CAP, "INCONCLUSIVE")
            totals[rule][verdict] += 1
            totals[rule]["sum_rounds"] += stop
    for row in totals.values():
        assert sum(row[v] for v in OUTCOMES) == count
        assert count <= row["sum_rounds"] <= CAP * count
    return totals, near


def replay():
    rows = {}
    looks = near = 0
    campaigns = json.loads(REPLAY.read_bytes())["campaigns"]
    for campaign in campaigns:
        label = campaign["label"]
        state = PathState(Evidence(Fraction(campaign["margin"])))
        prev = (0, 0, 0, 0)
        for r, row in enumerate(campaign["rounds"], 1):
            counts = tuple(row[key] for key in ("minus", "zero", "plus", "errored"))
            assert r == row["round"] and sum(counts) == campaign["tasks"] * r
            assert all(a >= b for a, b in zip(counts, prev, strict=True))
            prev = counts
            verdict = state.look(r, *counts)
            if verdict != row["arci"]:
                raise ValueError(f"{label} round {r}: {verdict} vs recorded {row['arci']}")
            looks += 1
        near += state.near
        assert label not in rows
        rows[label] = {}
        for rule, item in zip(RULES, state.first, strict=True):
            stop, verdict = item or (None, "INCONCLUSIVE")
            rows[label][rule] = {"round": stop, "verdict": verdict}
    assert len(rows) == 14 and looks == 205
    return rows, looks, near


def run_worker(name):
    output = subprocess.check_output([sys.executable, "-I", "-B", __file__, name])
    return json.loads(output)


def main():
    started = monotonic()
    part1 = arithmetic()
    part3, checked, replay_near = replay()
    part2, near = {}, {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for name, result in zip(SCENARIOS, pool.map(run_worker, SCENARIOS), strict=True):
            part2[name], near[name] = result
    payload = {
        "part1": part1, "part2": part2, "part3": part3, "replay_A_looks_checked": checked,
        "S_near_threshold_looks": {"simulation": near, "replay": replay_near},
        "python": sys.version.split()[0], "wall_seconds": monotonic() - started,
    }
    temporary = HERE / "recount.json.tmp"
    temporary.write_text(json.dumps(payload, indent=2) + "\n")
    temporary.replace(HERE / "recount.json")
    print(f"Saved recount.json in {payload['wall_seconds']:.2f} seconds", flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 2:
        print(json.dumps(simulation(sys.argv[1])))
    else:
        main()
