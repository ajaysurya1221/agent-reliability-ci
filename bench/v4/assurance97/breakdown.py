"""Descriptive analysis for the immutable Bellman-5 confirmation archive.

This separate, simultaneous family cannot change the registered decisions.
All denominators retain inconclusive verdicts and errors. See BREAKDOWN.md.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from collections.abc import Sequence
from hashlib import sha256
from importlib import import_module
from itertools import groupby
from pathlib import Path
from typing import Any

from bench import low_k10, low_replay, low_stats
from bench.frontier import study
from bench.night_eval_stats import Row, bernstein
from bench.v4 import confirmation
from bench.v4.reports import archive
from bench.v4.reports.archive import require

DOMAIN = "arci-bellman-5/observer-breakdown/1"
TAILS = 2 * 45 + 24
PER_TAIL = 0.05 / TAILS
LOW_N = 60_000
BOUNDARY_N = 200_000
CALIBRATION = "9cccfd0e775b7fdca8c95f3357f39cb96e3104e1264fd8520c1af05114de402d"
DIAGNOSTICS = (
    "uniform_law",
    "contract_law",
    "both_law",
    "uniform_shared",
    "contract_shared",
    "both_shared",
)
NOTES = (
    "Differences are correct-decision fractions, Bellman minus raw K10. "
    "Multiply by 100 for percentage points. Intervals are descriptive only.",
    "K10 uses one fixed look and 20 launches. both_law targets both ARCI directional "
    "limits using the diffuse law identity. It has no anytime guarantee or assured "
    "equality of achieved errors. See boundary rates. No thresholds were refitted.",
    "Campaigns in a chronological stream share history and credit. "
    "A subgroup mean can exceed 20. The per-law cost gates cover the original "
    "1,084 benchmark positions separately.",
)


def check_calibration() -> None:
    """Require the exact eight diffuse fits used by the confirmation scorer."""
    require(not low_k10.PATH.is_symlink(), "redirected K10 calibration")
    doc = json.loads(low_k10.PATH.read_bytes())
    require(
        archive.digest(doc) == low_k10.PIN == CALIBRATION
        and doc["agentstats"] == "0.14.0"
        and tuple(doc["order"]) == ("BLOCK", "INCONCLUSIVE", "PASS")
        and doc["draws_per_cell"] == 200_000
        and len(doc["cells"]) == 8,
        "wrong K10 calibration",
    )


def groups(cells: list[Row]) -> dict[str, list[int]]:
    """All 24 laws, three loss multiples, two margins, four designs and 12 crosses."""
    slots: dict[str, list[int]] = defaultdict(list)
    for i, cell in enumerate(cells):
        p, n, m, q = (cell[k] for k in ("population", "n", "m", "quarters"))
        require(
            cell["family"] == "loss_curve"
            and p in ("D", "B")
            and n in (100, 200)
            and m in (2, 3)
            and q in (2, 3, 5)
            and cell["target"] == (1 if q < 4 else -1),
            "invalid low law",
        )
        x = f"{q / 4:.2f}"
        for label in (
            f"law/{p}/{n}/{m}/{x}",
            f"loss/{x}",
            f"margin/{m}",
            f"design/{n}/{m}",
            f"design-loss/{n}/{m}/{x}",
        ):
            slots[label].append(i)
    require(
        len(cells) == 432
        and len(slots) == 45
        and sum(k.startswith("law/") and len(v) == 18 for k, v in slots.items()) == 24,
        "incomplete low roster",
    )
    return dict(slots)


def order(seed: str, section: str, start: int, n: int, width: int) -> Any:
    """Rebuild the registered chronology, never generate an alternative order."""
    np = import_module("numpy")
    key = archive.digest([archive.TAPE, seed])
    salt = archive.digest(["low-order/1", key, section, start])
    rng = np.random.Generator(np.random.PCG64(int(salt, 16)))
    return rng.permuted(np.broadcast_to(np.arange(width), (n, width)), axis=1)


def _moment(pair: list[int], values: Any) -> None:
    pair[0] += int(values.sum())
    pair[1] += int(values @ values)


def _limits(moments: list[int], streams: int, size: int, *, cost: bool = False) -> Row:
    """Moments use integer sums within each stream. Normalize only at the end."""
    total, squares = moments
    span = 38 if cost else 2
    radius = bernstein(total, squares, streams, span * size, PER_TAIL) / size
    mean = total / (streams * size)
    result: Row = dict(
        sum=total, squares=squares, mean=mean, upper=min(41.0 if cost else 1.0, mean + radius)
    )
    if not cost:
        result["lower"] = max(-1.0, mean - radius)
    return result


class Panel:
    """Keep separate integer counts by position and paired moments by stream."""

    def __init__(self, section: str, cells: list[Row]):
        np = import_module("numpy")
        require(
            section in ("low", "boundary") and len(cells) == low_stats.WIDTH[section],
            "bad section or width",
        )
        require(low_stats.DIAGNOSTICS == low_k10.NAMES == DIAGNOSTICS, "K10 column order")
        self.cells = cells
        self.section = section
        self.streams = 0
        self.counts: dict[str, Any] = {}
        self.charges: dict[str, Any] = {}
        if section == "low":
            self.slots = groups(cells)
            self.targets = np.array([1 + c["target"] for c in cells])
        else:
            require(
                all(
                    c["target"] is None
                    and c["quarters"] == 4
                    and c["family"] == ("loss_curve" if i < 8 else "concentrated_boundary")
                    for i, c in enumerate(cells)
                ),
                "unexpected boundary laws",
            )
            self.slots = {c["key"]: [i] for i, c in enumerate(cells)}
            require(len(self.slots) == 16, "duplicate boundary laws")
        self.gaps = {k: [0, 0] for k in self.slots}
        self.costs = {k: [0, 0] for k in self.slots if k.startswith("law/")}

    def add(self, tape: Any, chronology: Any) -> None:
        np = import_module("numpy")
        n, width = chronology.shape
        require(
            n > 0
            and width == len(self.cells)
            and tape.shape == (n, width, 70)
            and tape.dtype == np.uint8,
            "wrong panel shape",
        )
        # The locked projector validates counterfactuals, the original deadlines,
        # gate-5 eligibility, errors, and the entire empty-start ledger chronology.
        arms, _, _ = study.replay(tape, chronology, 5)
        require(
            not (tape[:, :, 1:9] > 2).any() and not (tape[:, :, 69] & 2).any(),
            "unexpected missingness or comparator error",
        )
        if self.section == "boundary":
            require(not (tape[:, 8:, 3:9] != tape[:, 8:, 2:3]).any(), "concentrated diagnostics")
        arms["candidate"] = arms.pop("hybrid")
        arms["ledger_apex"] = arms.pop("apex")
        arms["natural_apex"] = (tape[:, :, 0], tape[:, :, 1])
        arms["direct"] = low_replay.project(tape[:, :, 21:33], chronology)[:2]
        for column, key in enumerate(DIAGNOSTICS, 3):
            arms[key] = (arms["K10"][0], tape[:, :, column])

        for arm, (paid, verdict) in arms.items():
            if arm not in self.counts:
                self.counts[arm] = np.zeros((4, width), dtype=np.int64)
                self.charges[arm] = np.zeros(width, dtype=np.int64)
            for code in range(4):
                self.counts[arm][code] += (verdict == code).sum(0, dtype=np.int64)
            self.charges[arm] += paid.sum(0, dtype=np.int64)
        if self.section == "low":
            cost, code = arms["candidate"]
            raw = arms["K10"][1]
            gap = (code == self.targets).astype(np.int64) - (raw == self.targets)
            for k, cols in self.slots.items():
                _moment(self.gaps[k], gap[:, cols].sum(1, dtype=np.int64))
                if k in self.costs:
                    _moment(self.costs[k], cost[:, cols].sum(1, dtype=np.int64))
        self.streams += n

    def finish(self) -> Row:
        require(self.streams >= 2, "insufficient independent streams")
        result: Row = {}
        for key, cols in self.slots.items():
            denominator = len(cols) * self.streams
            arms: Row = {}
            for arm, counts in self.counts.items():
                if self.section == "boundary" and cols[0] >= 8 and arm in DIAGNOSTICS:
                    continue
                tally = counts[:, cols].sum(1).tolist()
                require(sum(tally) == denominator, "lost admissions")
                charges = int(self.charges[arm][cols].sum())
                info: Row = dict(
                    block=tally[0],
                    inconclusive=tally[1],
                    passed=tally[2],
                    errors=tally[3],
                    launches=charges,
                    mean_launches=charges / denominator,
                )
                if self.section == "low":
                    correct = int(counts[self.targets[cols], cols].sum())
                    info.update(
                        correct=correct,
                        wrong=tally[0] + tally[2] - correct,
                        correct_fraction=correct / denominator,
                    )
                else:
                    info.update(
                        false_pass=tally[2] / denominator, false_block=tally[0] / denominator
                    )
                arms[arm] = info
            row: Row = dict(
                streams=self.streams, per_stream=len(cols), admissions=denominator, arms=arms
            )
            if self.section == "low":
                gap = _limits(self.gaps[key], self.streams, len(cols))
                require(
                    gap["sum"] == arms["candidate"]["correct"] - arms["K10"]["correct"],
                    "raw comparison changed",
                )
                row["candidate_minus_raw"] = gap
                if key in self.costs:
                    cost = _limits(self.costs[key], self.streams, len(cols), cost=True)
                    require(cost["sum"] == arms["candidate"]["launches"], "launch total changed")
                    row["candidate_launches"] = cost
            else:
                small = self.cells[cols[0]]["n"] == 100
                row["target_pass"] = 1 / (40 if small else 72)
                row["target_block"] = 1 / (40 if small else 50)
            result[key] = row
        return result


def audit(
    *, snapshot: Path, lock: Path, registration: str, number: int, randomness: str, tape_sha256: str
) -> Row:
    """Check the full schedule, then report only the designated descriptive panels."""
    archive.hex64(tape_sha256)
    seed = archive.reviewed_seed(lock, registration, number, randomness)
    check_calibration()
    grid = confirmation.roster()
    shards = list(archive.schedule(seed))
    require(len(shards) == archive.FILES == 13_344, "wrong shard count")
    before = archive.inventory(snapshot, shards)
    panels = {k: Panel(k, grid[k]) for k in ("low", "boundary")}
    witness, orders = sha256(), sha256()
    np = import_module("numpy")
    jobs = zip(confirmation.jobs(snapshot, seed), shards, strict=True)
    for (section, offset), batch in groupby(
        jobs, key=lambda pair: (pair[0].section, pair[0].offset)
    ):
        width = len(grid[section])
        tape = np.empty((width, 10_000, 70), np.uint8) if section in panels else None
        for i, (job, expected) in zip(range(width), batch, strict=True):
            require(
                job.index == i
                and job.count == 10_000
                and job.finalists == ("bellman-5",)
                and job.path == snapshot / expected.section / expected.name
                and job.seed == expected.salt.hex(),
                "observer schedule mismatch",
            )
            raw = archive.read_file(job.path, before[job.path])
            require(
                raw[:32] == expected.salt and raw[32:64] == sha256(raw[:32] + raw[64:]).digest(),
                f"invalid checkpoint {section}/{job.path.name}",
            )
            witness.update(raw)
            if tape is not None:
                tape[i] = np.frombuffer(raw, np.uint8, offset=64).reshape(10_000, 70)
        for start in range(0, 10_000, 2000):
            chronology = order(seed, section, offset + start, 2000, width)
            orders.update(chronology.astype("<u4").tobytes())
            if tape is not None:
                panels[section].add(tape[:, start : start + 2000].transpose(1, 0, 2), chronology)
        del tape
    require(witness.hexdigest() == tape_sha256, "external tape digest mismatch")
    require(archive.inventory(snapshot, shards) == before, "snapshot changed during inspection")
    require(
        archive.reviewed_seed(lock, registration, number, randomness) == seed,
        "changed registration",
    )
    require(
        panels["low"].streams == LOW_N and panels["boundary"].streams == BOUNDARY_N,
        "incomplete streams",
    )
    return dict(
        domain=DOMAIN,
        registration=registration,
        round=number,
        seed=seed,
        tape_sha256=tape_sha256,
        orders_sha256=orders.hexdigest(),
        streams=LOW_N,
        per_stream=432,
        tails=TAILS,
        per_tail=PER_TAIL,
        gating=False,
        groups=panels["low"].finish(),
        boundary=panels["boundary"].finish(),
        notes=list(NOTES),
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--lock", type=Path, required=True)
    parser.add_argument("--registration", required=True)
    parser.add_argument("--round", type=int, required=True)
    parser.add_argument("--randomness", required=True)
    parser.add_argument(
        "--tape-sha256", required=True, help="externally authenticated archive digest"
    )
    args = parser.parse_args(argv)
    try:
        result = audit(
            snapshot=args.snapshot,
            lock=args.lock,
            registration=args.registration,
            number=args.round,
            randomness=args.randomness,
            tape_sha256=args.tape_sha256,
        )
    except (
        ArithmeticError,
        OSError,
        ValueError,
        TypeError,
        LookupError,
        RuntimeError,
        ImportError,
    ) as exc:
        print("Breakdown evidence refused.", exc, file=sys.stderr)
        return 3
    print(archive.encode(result).decode("ascii"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
