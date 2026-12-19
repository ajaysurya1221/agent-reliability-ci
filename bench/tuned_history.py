"""Offline descriptive replay of Gate 2's identical-model pairs.

Run with python -m bench.tuned_history in a clone containing the pinned git
objects. Only the aggregate receipt is written. No study code is executed.
"""

from __future__ import annotations

import io
import json
import os
import subprocess
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
from hashlib import sha1, sha256
from pathlib import Path
from random import Random

from arci.change_interval import build_rule
from arci.plan_change_interval import RoundEnds
from arci.schema import Verdict
from bench.tuned.policies import policy
from bench.tuned.worlds import Round, Sample, counts

COMMIT = "9b4f9a02660aadc02500aa3897efb6c45c7c1663"
DIR = "plan/exec/v2/study/gate-2"
DIGEST = "f0a5187a3328f9362ec8fb8bb16afd7054a121c4628e547761ccb0fc2044bd2b"
CELLS = ("an-agent", "oa-agent", "an-tool", "oa-tool")
LABELS = [f"round-{i:02d}" for i in (*range(1, 17), *range(24, 29), *range(38, 49))]
DESIGNS = {
    "agent": [(20, 10, 20), (50, 10, 8), (96, 5, 5)],
    "tool": [(100, 2, 10), (100, 3, 10), (200, 2, 10), (200, 3, 10), (500, 5, 5)],
}
SEED = 25
REPLICATES = 500


def read_blobs(names: list[str], data: bytes) -> dict[str, bytes]:
    stream = io.BytesIO(data)
    blobs: dict[str, bytes] = {}
    for name in names:
        header = stream.readline().split()
        if len(header) != 3 or header[1] != b"blob":
            raise ValueError(f"missing Gate 2 blob {name} at {COMMIT}")
        oid, _, size = header
        body = stream.read(int(size))
        actual = sha1(b"blob " + size + b"\x00" + body, usedforsecurity=False).hexdigest()
        if actual.encode() != oid or stream.read(1) != b"\n":
            raise ValueError(f"corrupt Gate 2 blob {name}")
        blobs[name] = body
    if stream.read() or len(blobs) != len(names):
        raise ValueError("unexpected Gate 2 blobs")
    return blobs


def load() -> dict[str, bytes]:
    names = [
        "HASHES.sha256",
        "agent_suite_ids.txt",
        "tool_suite_ids.txt",
        "configs.json",
        "out/a/rounds.jsonl",
        "out/b/rounds.jsonl",
        "data/state.json",
    ] + [
        f"data/{label}/{cell}-base-{i}.{suffix}"
        for label in LABELS
        for cell in CELLS
        for i in (1, 2)
        for suffix in ("jsonl", "meta.json")
    ]
    names.sort()
    data = subprocess.check_output(
        ["git", "cat-file", "--batch"],
        cwd=Path(__file__).resolve().parents[1],
        input="".join(f"{COMMIT}:{DIR}/{name}\n" for name in names).encode(),
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1"},
    )
    blobs = read_blobs(names, data)
    checksums = {k: sha256(v).hexdigest() for k, v in blobs.items()}
    manifest = "".join(f"{v}  {k}\n" for k, v in checksums.items())
    if sha256(manifest.encode()).hexdigest() != DIGEST:
        raise ValueError("Gate 2 data digest changed")
    prereg = blobs["HASHES.sha256"].decode().splitlines()
    for name in ("agent_suite_ids.txt", "tool_suite_ids.txt", "configs.json"):
        if f"{checksums[name]}  gate-2/{name}" not in prereg:
            raise ValueError(f"preregistration mismatch for {name}")
    rounds = blobs["out/a/rounds.jsonl"]
    if (
        rounds != blobs["out/b/rounds.jsonl"]
        or json.loads(blobs["data/state.json"])["done"] != LABELS
    ):
        raise ValueError("inconsistent Gate 2 complete rounds")
    records = [json.loads(line) for line in rounds.splitlines()]
    if sorted(r["cell"] for r in records) != sorted(CELLS):
        raise ValueError("incomplete Gate 2 cells")
    for r in records:
        n = 96 if r["cell"].endswith("agent") else 500
        if (r["n"], r["M"], r["complete"], r["evaluated"]) != (n, len(LABELS), LABELS, True):
            raise ValueError("invalid Gate 2 complete rounds")
    return blobs


def outcomes(data: bytes, tasks: list[str]) -> str:
    values: dict[str, str] = {}
    for line in data.splitlines():
        row = json.loads(line)
        task, value = row["task_id"], row["outcome"]
        if task in values or value not in ("pass", "fail"):
            raise ValueError(f"invalid or duplicate outcome for {task}")
        values[task] = "1" if value == "pass" else "0"
    if len(tasks) != len(values) or set(tasks) != values.keys():
        raise ValueError("outcome tasks differ from registered suite")
    return "".join(values[task] for task in tasks)


@dataclass(frozen=True)
class History:
    tasks: list[str]
    rounds: list[Round]

    def subset(self, n: int) -> History:
        if not 0 < n <= len(self.tasks):
            raise ValueError("invalid subset size")
        return History(self.tasks[:n], [Round(a[:n], b[:n]) for a, b in self.rounds])

    @property
    def pass_rate(self) -> F:
        return F(
            sum(a.count("1") + b.count("1") for a, b in self.rounds),
            2 * len(self.tasks) * len(self.rounds),
        )

    @property
    def differ(self) -> F:
        differences = sum(x != y for a, b in self.rounds for x, y in zip(a, b, strict=True))
        return F(differences, len(self.tasks) * len(self.rounds))


def history(blobs: dict[str, bytes], cell: str) -> History:
    suite = cell.split("-")[1]
    tasks = blobs[f"{suite}_suite_ids.txt"].decode().splitlines()
    tasks.sort(key=lambda t: sha256(t.encode()).digest())
    n = 96 if suite == "agent" else 500
    configs = {c["id"]: c for c in json.loads(blobs["configs.json"])["configs"]}
    first, second = f"{cell}-base-1", f"{cell}-base-2"
    model = configs[first]["model"]
    if len(tasks) != n or configs[second]["model"] != model:
        raise ValueError(f"inconsistent suite or models for {cell}")

    def arm(label: str, config: str) -> str:
        prefix = f"data/{label}/{config}"
        meta = json.loads(blobs[f"{prefix}.meta.json"])
        expected = {
            "config": config,
            "round": label,
            "task": f"{suite}_suite",
            "inspect_status": "success",
            "errors": 0,
            "void_tasks": 0,
            "rows": n,
            "returned_models": [model.split("/", 1)[1]],
        }
        if any(meta.get(k) != v for k, v in expected.items()):
            raise ValueError(f"invalid metadata for {prefix}")
        return outcomes(blobs[f"{prefix}.jsonl"], tasks)

    return History(tasks, [Round(arm(label, first), arm(label, second)) for label in LABELS])


def _thin(bits: str, uniforms: list[float], rate: float) -> str:
    return "".join("0" if p < rate else x for x, p in zip(bits, uniforms, strict=True))


def draw(source: History, cap: int, flip: float, rng: Random) -> dict[str, Sample]:
    """Common round draws for all policies and stressors. Only candidate passes can flip."""
    if not 0 <= flip <= 1:
        raise ValueError("synthetic loss is infeasible")
    clean: list[Round] = []
    planted: list[Round] = []
    incident: list[Round] = []
    for _ in range(cap):
        a, b = rng.choice(source.rounds)
        if rng.random() < 0.5:
            a, b = b, a
        clean.append(Round(a, b))
        shock = rng.random() < 0.2
        u = [rng.random() for _ in b]

        planted.append(Round(a, _thin(b, u, flip)))
        incident.append(Round(a, _thin(b, u, 0.4) if shock else b))
    return {
        "unchanged": Sample(tuple(clean), ()),
        "loss_2m": Sample(tuple(planted), ()),
        "incident": Sample(tuple(incident), ()),
    }


def replay(source: History, cell: str, points: int, cap: int, draws: int) -> dict[str, object]:
    margin = F(points, 100)
    n, rate = len(source.tasks), source.pass_rate
    flip = float(2 * margin / rate)
    rng = Random(f"gate-2:{SEED}:{cell}:{n}:{cap}")
    default = policy("v1", n, margin, cap)
    tuned = policy("A", n, margin, cap)
    rule = build_rule(
        "history", source.tasks, cap, pass_below=str(margin), block_above=str(margin - F(1, 200))
    )
    rule.check_plan()
    interval = RoundEnds(rule)
    events: dict[tuple[str, str], Counter[str]] = {}
    launches: Counter[tuple[str, str]] = Counter()
    for _ in range(draws):
        for scenario, sample in draw(source, cap, flip, rng).items():
            data = [counts(row) for row in sample.rounds]
            for name, (verdict, stop) in (
                ("v1", default(data, sample)),
                ("v3", interval.campaign((x.losses, x.gains) for x in data)),
                ("v4", tuned(data, sample)),
            ):
                key = scenario, name
                events.setdefault(key, Counter())[verdict] += 1
                launches[key] += 1 + 2 * stop
    result: dict[str, object] = {
        "cell": cell,
        "tasks": n,
        "tasks_sha256": sha256("".join(f"{t}\n" for t in source.tasks).encode()).hexdigest(),
        "cap": cap,
        "margin": float(margin),
        "base_rate": float(rate),
        "base_disagreement": float(source.differ),
    }
    for scenario, loss in (
        ("unchanged", F(0)),
        ("loss_2m", 2 * margin),
        ("incident", F(2, 25) * rate),
    ):
        result[scenario] = {
            "expected_loss": float(loss),
            **{
                name: {
                    **{v.value: events[scenario, name][v] for v in Verdict},
                    "mean_launches": launches[scenario, name] / draws,
                }
                for name in ("v1", "v3", "v4")
            },
        }
    return result


def run() -> dict[str, object]:
    blobs = load()
    rows: list[dict[str, object]] = []
    for cell in CELLS:
        source = history(blobs, cell)
        for n, points, cap in DESIGNS[cell.split("-")[1]]:
            rows.append(replay(source.subset(n), cell, points, cap, REPLICATES))
    return {
        "scope": "Descriptive only. Within-round dependence can invalidate pair-level guarantees. "
        "Resampling discards time ordering and reuses just 32 historical rounds per cell.",
        "source": {
            "commit": COMMIT,
            "path": DIR,
            "blobs": len(blobs),
            "sorted_sha256_manifest_digest": DIGEST,
            "rounds": LABELS,
            "arms": ["base-1", "base-2"],
        },
        "seed": SEED,
        "replicates_per_scenario": REPLICATES,
        "sampling": "Nested task subsets by ascending SHA-256 of UTF-8 ID. Sample paired whole "
        "rounds with replacement and swap arms independently per round with probability 1/2. "
        "Each method sees the same draws. No new API calls.",
        "loss_2m": "Flip each candidate pass to failure with probability 2*margin/base_rate. "
        "Base rate is pooled across both arms and all complete rounds in this subset.",
        "incident": "Separately, on 20% of rounds, independently flip 40% of candidate passes. "
        "Expected loss is 0.08 times the pooled base rate.",
        "methods": {
            "v1": "Default at margin",
            "v3": "Interval PASS below margin, BLOCK above margin minus 0.005",
            "v4": "Tuned pair at margin with baseline monitor",
        },
        "units": "Verdict counts out of the stated replicates. Launches include discovery and "
        "both arms of every round up to stop. Losses are expected proportions, old minus new.",
        "designs": rows,
    }


if __name__ == "__main__":
    output = Path(__file__).with_name("tuned_history_result.json")
    output.write_bytes((json.dumps(run(), indent=2) + "\n").encode())
