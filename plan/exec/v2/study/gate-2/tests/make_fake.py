"""Made-up Gate-2 records with known properties, for testing the count. Never reads real data.

    make_fake.py OUT_DIR [--rounds 48] [--shift POINTS] [--round-shift POINTS] [--void SHARE]
                 [--seed S] [--loss name=points ...] [--late-loss name=points ...]

Each task has a fixed pass probability. `--shift` adds, to every task of one run, a shift drawn
once per run. `--round-shift` adds one drawn once per provider and round. `--loss` lowers the
pass probabilities of a configuration by about that many points, and `--late-loss` does so
from round 25 on only. Names are the short names of configurations, such as `effort` or `base-2`.
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

STUDY = Path(__file__).resolve().parents[1]
CONFIG = json.loads((STUDY / "configs.json").read_text(encoding="utf-8"))
CELLS = ("an-agent", "an-tool", "oa-agent", "oa-tool")


def make(
    out: Path,
    rounds: int = 48,
    shift: float = 0.0,
    round_shift: float = 0.0,
    void: float = 0.0,
    seed: int = 1,
    losses: dict[str, float] | None = None,
    late_losses: dict[str, float] | None = None,
) -> None:
    rng = random.Random(seed)
    loss_of = {"bare": 0.0, "effort": 1.0, "old": 4.0, "swap": 7.0, **(losses or {})}
    ids = {
        "agent": (STUDY / "agent_suite_ids.txt").read_text(encoding="utf-8").split(),
        "tool": (STUDY / "tool_suite_ids.txt").read_text(encoding="utf-8").split(),
    }
    base: dict[str, dict[str, float]] = {}
    for cell in CELLS:
        probs = {}
        for task in ids[cell.split("-")[1]]:
            u = rng.random()
            steady = 1.0 if u < 0.62 else 0.0
            probs[task] = steady if u < 0.78 else rng.choice([0.1, 0.3, 0.5, 0.7, 0.9])
        base[cell] = probs
    done = []
    for r in range(1, rounds + 1):
        label = f"round-{r:02d}"
        done.append(label)
        folder = out / label
        folder.mkdir(parents=True)
        shared = {p: rng.gauss(0, round_shift / 100) for p in ("an", "oa")}
        for config in CONFIG["configs"]:
            cell = config["id"][:2] + "-" + config["suite"]
            kind = config["id"].split("-", 2)[2]
            loss = loss_of.get(kind, 0.0) / 100
            if r > 24:
                loss += (late_losses or {}).get(kind, 0.0) / 100
            run_shift = rng.gauss(0, shift / 100) + shared[config["id"][:2]]
            rows = []
            for task in ids[config["suite"]]:
                q = base[cell][task]
                q = max(0.0, min(1.0, q * (1 - loss / 0.75) + run_shift))
                failed = rng.random() < void
                outcome = "error" if failed else ("pass" if rng.random() < q else "fail")
                rows.append({"task_id": task, "outcome": outcome, "limit": None})
            (folder / f"{config['id']}.jsonl").write_text(
                "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8"
            )
            meta = {
                "returned_models": [config["model"].split("/", 1)[1]],
                "inspect_status": "success",
                "cost_usd": 0.0831,
                "seconds": 61.4,
            }
            (folder / f"{config['id']}.meta.json").write_text(json.dumps(meta), encoding="utf-8")
    (out / "state.json").write_text(json.dumps({"done": done}), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--rounds", type=int, default=48)
    parser.add_argument("--shift", type=float, default=0.0)
    parser.add_argument("--round-shift", type=float, default=0.0)
    parser.add_argument("--void", type=float, default=0.0)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--loss", action="append", default=[])
    parser.add_argument("--late-loss", action="append", default=[])
    o = parser.parse_args()
    make(
        o.out,
        o.rounds,
        o.shift,
        o.round_shift,
        o.void,
        o.seed,
        {k: float(v) for k, v in (x.split("=") for x in o.loss)},
        {k: float(v) for k, v in (x.split("=") for x in o.late_loss)},
    )
    print("wrote", o.rounds, "rounds to", o.out)
