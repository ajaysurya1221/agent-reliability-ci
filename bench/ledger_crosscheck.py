"""Independent checks for the ledger study. Read-only, no qualification draws.

Run python -B -m bench.ledger_crosscheck [--trial] after summarize. Use
--precision-only for the historical trigger and population audit before the run.
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys
from collections import Counter
from collections.abc import Sequence
from hashlib import sha256
from importlib import import_module
from itertools import product
from math import fsum, isclose
from pathlib import Path
from typing import Any

from bench import apex_oof, ledger_results, ledger_study
from bench.night_eval_stats import Row

HERE = Path(__file__).resolve().parent


def _hash(obj: object) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(raw.encode("ascii")).hexdigest()


def _development(stage: str, lock: Row) -> Row:
    with gzip.open(HERE / f"apex_{stage}.json.gz") as stream:
        pack: Row = json.load(stream)
    if (
        pack.pop("pack_sha256") != lock["pack"]
        or _hash(pack) != lock["pack"]
        or pack["seed"] != lock["seed"]
        or _hash(pack["protocol"]) != pack["registration"]
        or pack["registration"] != lock["registration"]
    ):
        raise ValueError("unrecognized development archive")
    for cell, row in zip(pack["protocol"]["cells"], pack["rows"], strict=True):
        if any(row[key] != value for key, value in cell.items()):
            raise ValueError("development cell mismatch")
    return pack


def _paired_gap(row: Row, name: str) -> int:
    """Count wins minus losses from the paired 3 by 3 table, checking both margins."""
    joint = row["joint"][name]["K10"]
    if (
        len(joint) != 9
        or any(type(n) is not int or n < 0 for n in joint)
        or sum(joint) != row["reps"]
    ):
        raise ValueError("bad historical counts")
    for i, verdict in enumerate(("BLOCK", "INC", "PASS")):
        if (
            sum(joint[3 * i : 3 * i + 3]) != row["methods"][name][verdict]
            or sum(joint[i::3]) != row["methods"]["K10"][verdict]
        ):
            raise ValueError("inconsistent historical margins")
    t = {-1: 0, 1: 2}[row["target"]]
    return sum(joint[3 * t : 3 * t + 3]) - sum(joint[t::3])


def historical_precision() -> list[int]:
    """Pool every available draw, including follow-ups requested by another method."""
    choice = json.loads((HERE / "apex_choice.json").read_bytes())
    first = _development("development", choice["development"])["rows"]
    second = _development("development2", choice["development2"])
    plan = second["protocol"]["arguments"]["schedule"]["settings"]
    follow: dict[int, Row] = {}
    keys = ("n", "m", "layout", "study", "shape", "source", "stage", "target")
    for item, extra in zip(plan, second["rows"], strict=True):
        i = item["index"]
        if (
            i in follow
            or i not in range(len(first))
            or any(first[i][key] != extra[key] for key in keys)
        ):
            raise ValueError("wrong follow-up cell")
        follow[i] = extra
    found: list[tuple[int, int, float]] = []
    for i, cell in enumerate(first):
        if cell["layout"] != "whole_round_bootstrap":
            continue
        name = choice["selected"][f"{cell['n']}:{cell['m']}"]
        pool = [cell, follow[i]] if i in follow else [cell]
        draws = sum(x["reps"] for x in pool)
        diff = sum(_paired_gap(x, name) for x in pool)
        if 2000 * diff < -3 * draws:  # strictly worse by over 0.15 percentage points
            found.append((i, draws, diff / draws))
    if found != [(d["index"], d["draws"], d["estimate"]) for d in choice["deep"]]:
        raise ArithmeticError("pooled historical precision trigger changed")
    return [i for i, _, _ in found]


def disagreement() -> dict[str, float]:
    """Expected disagreement of two independent baseline runs on the same task."""
    low = ledger_study.roster(False)["low"]
    mix = Counter((r["population"], r["n"], r["m"], r["quarters"]) for r in low)
    laws = product("DB", (100, 200), (2, 3), (2, 3, 5))
    if mix != dict.fromkeys(laws, 18) or any(r["family"] != "loss_curve" for r in low):
        raise ValueError("wrong low-disagreement population")
    values: dict[str, float] = {}
    for name, target in (("D", 0.004944624), ("B", 0.02), ("A", 1 / 15)):
        for n in (100, 200):
            rates = apex_oof.population(name, n)
            value = fsum(2 * p * (1 - p) for p in rates) / n
            if len(rates) != n or not isclose(value, target, rel_tol=0, abs_tol=1e-12):
                raise ArithmeticError("unexpected disagreement")
            values[name] = value
    return values


def windows(charged: Sequence[int], capacity: int) -> None:
    """Enumerate every nonempty window without using the production prefix-min trick."""
    for left in range(len(charged)):
        excess = 0
        for debit in charged[left:]:
            excess += debit - 20
            if excess > (capacity if left else 0):
                raise ArithmeticError("window or empty-start bound exceeded")


def scalar(
    rows: list[list[int]], order: list[int], capacity: int = 60, legacy: bool = False
) -> tuple[list[int], list[int]]:
    """External integer oracle. Each deadline is chosen before the next outcome."""
    if sorted(order) != list(range(len(rows))):
        raise ValueError("not a permutation")
    bank = 0
    verdicts = [0] * len(rows)
    costs = [0] * len(rows)
    for i in order:
        room = 20 + bank - int(legacy)
        deadline = max(x for x in range(3, 42, 2) if x <= room)
        natural, code, other, slack, fixed = rows[i]
        if natural not in range(3, 42, 2) or other not in range(3, 42, 2):
            raise ValueError("bad natural cost")
        if any(v not in range(4) for v in (code, slack, fixed)):
            raise ValueError("bad observed verdict")
        if natural > deadline:
            natural, code = deadline, 1
        verdicts[i], costs[i] = code, natural
        delta = 20 - natural
        if code != 3 or delta < 0:
            bank = min(capacity, bank + delta)
        if bank < 0:
            raise ArithmeticError("overdraft")
    windows([costs[i] for i in order], capacity)
    return verdicts, costs


def check_streams(rows: Any, order: Any) -> tuple[list[list[int]], list[list[int]]]:
    """Check every ledger variant in original law order on the same sample."""
    np = import_module("numpy")
    if (
        type(rows) is not np.ndarray
        or type(order) is not np.ndarray
        or rows.ndim != 3
        or rows.shape[2] != 5
        or rows.dtype != np.uint8
        or order.dtype.kind not in "iu"
        or order.shape != rows.shape[:2]
    ):
        raise ValueError("expected plain tape and order arrays")
    tapes = rows.tolist()
    orders = order.tolist()
    for capacity, legacy in ((0, False), (60, True), (22, False), (200, False), (60, False)):
        expected = [scalar(r, o, capacity, legacy) for r, o in zip(tapes, orders, strict=True)]
        verdict, cost = ledger_results.project(rows, order, capacity, legacy)
        if (
            type(verdict) is not np.ndarray
            or type(cost) is not np.ndarray
            or list(zip(verdict.tolist(), cost.tolist(), strict=True)) != expected
        ):
            raise ArithmeticError(f"scalar projection disagrees for {capacity=} {legacy=}")
    return [v for v, _ in expected], [c for _, c in expected]


def _masked(job: ledger_study.Job, tape: bytes) -> None:
    """Replay one natural sample of each missing law from its two explicit masks."""
    from bench import apex_stop
    from bench.sparse_arrays import Design

    np = import_module("numpy")
    spec = job.spec
    rng = np.random.Generator(np.random.PCG64(int(job.seed, 16)))
    old, new, lost_old, lost_new = apex_oof.draw(spec, rng, min(job.count, 2000))
    n, m = spec["n"], spec["m"]
    expected = (len(old), 20, n)
    for a in (old, new, lost_old, lost_new):
        if type(a) is not np.ndarray or a.shape != expected or a.dtype.kind != "b":
            raise ValueError("invalid explicit missing masks")
    d = Design("oof-" + spec["population"], n, m)
    lock = json.loads((HERE / "apex_choice.json").read_bytes())
    methods = (lock["selected"][f"{n}:{m}"], "slack_stop")
    for column, name in zip((0, 2), methods, strict=True):
        state = apex_stop.state(n, m, name)
        for t in range(20):
            row = [
                (
                    None if lost_old[0, t, k] else int(old[0, t, k]),
                    None if lost_new[0, t, k] else int(new[0, t, k]),
                )
                for k in range(n)
            ]
            decision = state.step_pairs(row)
            if state.held or decision.value != "INCONCLUSIVE":
                break
        code = ("BLOCK", "INCONCLUSIVE", "PASS", "ERROR").index(state.verdict.value)
        if bytes([1 + 2 * state.round, code]) != tape[column : column + 2]:
            raise ArithmeticError("masked Apex or slack_stop tape differs")
    verdict, error = apex_oof.comparator(d, old[0], new[0], lost_old[0], lost_new[0])
    if tape[4] != (3 if error else verdict + 1):
        raise ArithmeticError("masked K10 tape differs")


def _orders(seed: str, name: str, width: int, size: int, picks: list[int]) -> Any:
    np = import_module("numpy")
    key = int(_hash(["order", seed, name]), 16)
    rng = np.random.Generator(np.random.PCG64(key))
    result: list[Any] = []
    for start in range(0, size, 2000):
        count = min(size - start, 2000)
        block = rng.permuted(np.tile(np.arange(width), (count, 1)), axis=1)
        result.extend(block[i - start].copy() for i in picks if start <= i < start + count)
    return np.stack(result)


def _audit_summary(name: str, cells: list[Row], sample: Any, order: Any, summary: Row) -> Row:
    verdicts, costs = check_streams(sample, order)
    draws = summary["streams"]
    if len(verdicts) > draws or len(summary["cells"]) != len(cells):
        raise ValueError("wrong summary dimensions")
    pairs = Counter[str]()
    for i, cell in enumerate(cells):
        counts = Counter(v[i] for v in verdicts)
        hist = Counter(c[i] for c in costs)
        record = summary["cells"][i]
        for key, sample_counts, width in (("counts", counts, 4), ("hist", hist, 42)):
            stored = record[key]
            if (
                len(stored) != width
                or sum(stored) != draws
                or any(stored[j] < sample_counts[j] for j in range(width))
            ):
                raise ArithmeticError("sample incompatible with stored report")
        if cell["target"] is None:
            continue
        target = cell["target"] + 1
        wins, losses = 0, 0
        for r, result in enumerate(verdicts):
            ours = result[i] == target
            theirs = int(sample[r, i, 4]) == target
            wins += int(ours and not theirs)
            losses += int(theirs and not ours)
        pairs.update(wins=wins, losses=losses, ties=len(verdicts) - wins - losses)
        if name == "historical":
            guard = record["guard"]
            if (
                guard["wins"] < wins
                or guard["losses"] < losses
                or guard["ties"] < len(verdicts) - wins - losses
                or guard["ties"] + guard["wins"] + guard["losses"] != draws
            ):
                raise ArithmeticError("historical disagreement counts differ")
    return dict(streams=len(verdicts), positions=len(cells), paired_K10=dict(pairs))


def audit_samples(doc: Row, seed: str, root: Path) -> Row:
    """Verify all shard seals. Audit full trial or eight starts plus each shard end."""
    np = import_module("numpy")
    protocol = doc["protocol"]
    report = json.loads((root / "results.json").read_bytes())
    if report["registration"] != doc["registration"] or report["seed"] != seed:
        raise ValueError("study identity mismatch")
    digest = sha256()
    groups = ledger_study.roster(protocol["trial"])
    picks: dict[str, list[int]] = {}
    sample: dict[str, Any] = {}
    for name, cells in groups.items():
        count = protocol["counts"][name]
        if report["results"][name]["streams"] != count:
            raise ValueError("incorrect replicate count")
        picks[name] = (
            list(range(count)) if protocol["trial"] else [*range(8), *range(19999, count, 20000)]
        )
        sample[name] = np.zeros((len(picks[name]), len(cells), 5), dtype=np.uint8)
    for job in ledger_study.jobs(doc, seed, root):
        key = _hash([protocol["domain"], seed, job.section, job.index, job.offset])
        if key != job.seed or job.path.is_symlink():
            raise ValueError("incorrect shard key or redirected file")
        raw = job.path.read_bytes()
        sealed, body = raw[:32] + raw[64:], raw[64:]
        if (
            len(body) != job.count * 5
            or raw[:32].hex() != key
            or raw[32:64] != sha256(sealed).digest()
        ):
            raise ValueError("shard seal mismatch")
        digest.update(sealed)
        if job.spec.get("family") == "missing" and job.offset == 0:
            _masked(job, body)
        for row, idx in enumerate(picks[job.section]):
            if job.offset <= idx < job.offset + job.count:
                j = 5 * (idx - job.offset)
                sample[job.section][row, job.index] = list(body[j : j + 5])
    if digest.hexdigest() != report["tapes"]:
        raise ValueError("full tape digest mismatch")
    result: Row = {}
    for name, cells in groups.items():
        summaries = report["results"][name]
        order = _orders(seed, name, len(cells), summaries["streams"], picks[name])
        result[name] = _audit_summary(name, cells, sample[name], order, summaries)
    return result


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trial", action="store_true")
    parser.add_argument("--precision-only", action="store_true")
    parser.add_argument("--root", type=Path, default=HERE.parent / "runs" / "ledger")
    args = parser.parse_args(argv)
    try:
        result: Row = dict(historical=historical_precision(), disagreement=disagreement())
        if not args.precision_only:
            doc, seed = ledger_study.identity(args.trial)
            root = args.root / ("trial" if args.trial else "scored") / seed
            result["registration"] = doc["registration"]
            result["sample"] = audit_samples(doc, seed, root)
        print(json.dumps(result, sort_keys=True))
    except (
        ArithmeticError,
        IndexError,
        KeyError,
        OSError,
        TypeError,
        ValueError,
        ImportError,
    ) as exc:
        print("Cross-check failed.", exc, file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
