"""Replay paired campaign tapes under independently maintained empty ledgers.

Deadline index 0 means 9 rounds (19 charges), index 11 means 20 rounds.
Each arm gets the same chronological permutation and stochastic campaign
paths. The opening credit alone selects which potential deadline is visible.
"""

from __future__ import annotations

from hashlib import sha256
from importlib import import_module
from itertools import groupby
from pathlib import Path
from typing import Any

from arci.launch_ledger import CAPACITY, advance, limit
from bench import ledger_results, ledger_study
from bench.low_stats import DIAGNOSTICS, Stats
from bench.night_eval_stats import Row


def eligible(compatible: Any, order: Any) -> Any:
    """Route at t from exactly [t-16,t), never from the present campaign."""
    np = import_module("numpy")
    if (
        compatible.shape != order.shape
        or compatible.dtype.kind not in "biu"
        or not ((compatible == 0) | (compatible == 1)).all()
    ):
        raise ValueError("invalid compatibility bits")
    observed = np.take_along_axis(compatible, order, axis=1)
    prefix = np.zeros((len(order), order.shape[1] + 1), dtype=np.int64)
    prefix[:, 1:] = observed.cumsum(1)
    by_time = np.zeros_like(observed, dtype=bool)
    by_time[:, 16:] = (prefix[:, 16:-1] - prefix[:, :-17]) >= 12
    result = np.empty_like(by_time)
    np.put_along_axis(result, order, by_time, axis=1)
    return result


def project(
    packed: Any, order: Any, compatible: Any = None, base: Any = None
) -> tuple[Any, Any, Any]:
    """Replay one policy. The independent reflected-sum check lives in Stats."""
    np = import_module("numpy")
    n, width = order.shape
    if packed.shape != (n, width, 12) or packed.dtype != np.uint8 or not n or not width:
        raise ValueError("invalid deadline matrix")
    if order.dtype.kind not in "iu" or (np.sort(order, axis=1) != np.arange(width)).any():
        raise ValueError("invalid chronology")
    if (compatible is None) != (base is None):
        raise ValueError("routing requires compatibility and base")
    route = None
    if base is not None:
        if base.shape != (n, width, 2) or base.dtype.kind not in "iu":
            raise ValueError("invalid base")
        paid = base[:, :, 0]
        if (
            (paid < 3).any()
            or (paid > 41).any()
            or (paid % 2 == 0).any()
            or (base[:, :, 1] > 3).any()
            or (base[:, :, 1] < 0).any()
        ):
            raise ValueError("invalid base outcomes")
        route = eligible(compatible, order)
        # A compatibility bit must be observable whichever policy was
        # assigned, including every possible opening deadline.
        if (((paid == 3) | (packed < 10).any(axis=2)) & (compatible != 0)).any():
            raise ValueError("unavailable second prefix")
    # Check even the counterfactual entries. An invalid entry must not become
    # invisible merely because the realized path visited a different balance.
    legal = np.zeros((12, 256), dtype=bool)
    for j in range(12):
        k = j + 9
        for r in range(1, k + 1):
            legal[j, 5 * r : 5 * r + 4] = True
        if k < 20:
            legal[j, 5 * k + 4] = True
    if not legal[np.arange(12), packed].all():
        raise ValueError("invalid packed deadline")
    deadlines = np.array([(limit(a) - 19) // 2 for a in range(CAPACITY + 1)], dtype=np.int16)
    next_credit = np.full((CAPACITY + 1, 105), -1, dtype=np.int16)
    for a in range(CAPACITY + 1):
        for value in range(5, 5 * ((limit(a) - 1) // 2 + 1)):
            next_credit[a, value] = advance(a, 1 + 2 * (value // 5), earn=(value % 5 != 3))
    codes = np.empty((n, width), dtype=np.uint8)
    bank = np.zeros(n, dtype=np.int16)
    rows = np.arange(n)
    for col in order.T:
        ceiling = deadlines[bank]
        outcome = packed[rows, col, ceiling]
        if base is not None and route is not None:
            # A fallback must use this arm's opening bank. Its previously
            # computed counterfactual on the prior arm has a different bank.
            full = base[rows, col, 0] // 2
            fallback = np.where(
                full > ceiling + 9, 5 * (ceiling + 9) + 4, 5 * full + base[rows, col, 1]
            )
            outcome = np.where(route[rows, col], outcome, fallback).astype(np.uint8)
        codes[rows, col] = outcome
        bank = next_credit[bank, outcome]
        if (bank < 0).any():
            raise ArithmeticError("invalid ledger transition")
    cost = 1 + 2 * (codes // 5)
    verdict = codes % 5
    cut = verdict == 4
    verdict[cut] = 1
    return cost, verdict, cut


class _Unconditional:
    """Descriptive risk of assigning the policy to every campaign."""

    def __init__(self, cells: list[Row]) -> None:
        np = import_module("numpy")
        self._target = np.array([1 + c["target"] if c["target"] is not None else -1 for c in cells])
        self._totals = np.zeros(len(cells), dtype=np.int64)
        self._correct = self._wrong = self._errors = self._n = 0

    def add(self, paid: Any, code: Any, _cut: Any) -> None:
        np = import_module("numpy")
        self._n += len(code)
        self._totals += paid.sum(axis=0, dtype=np.int64)
        self._correct += int((code == self._target).sum())
        self._wrong += int(((self._target >= 0) & (code == 2 - self._target)).sum())
        self._errors += int((code == 3).sum())

    def finish(self) -> Row:
        draws = self._n * int((self._target >= 0).sum())
        campaigns = self._n * len(self._target)
        launches = int(self._totals.sum())
        return dict(
            correct=self._correct,
            wrong=self._wrong,
            errors=self._errors,
            draws=draws,
            rate=self._correct / draws if draws else None,
            campaigns=campaigns,
            launches=launches,
            mean=launches / campaigns,
            peak=int(self._totals.max()) / self._n,
        )


def _block(
    name: str,
    seed: str,
    start: int,
    tape: Any,
    arms: dict[str, Stats],
    active: dict[str, int],
    enabled: dict[str, Stats],
    unconditional: dict[str, _Unconditional],
) -> None:
    np = import_module("numpy")
    n, width, _ = tape.shape
    if (tape[:, :, 1:9] > 3).any():
        raise ValueError("invalid base verdict")
    natural = tape[:, :, 0]
    if (natural < 3).any() or (natural > 41).any() or (natural % 2 == 0).any():
        raise ValueError("invalid Apex charge")
    key = ledger_study.digest(["low-order/1", seed, name, start])
    rng = np.random.Generator(np.random.PCG64(int(key, 16)))
    order = rng.permuted(np.broadcast_to(np.arange(width), (n, width)), axis=1)
    prior, prior_cost = ledger_results.project(tape, order)
    diagnostics = {}
    if name in ("low", "boundary"):
        diagnostics = {k: tape[:, :, j] for j, k in enumerate(DIAGNOSTICS, 3)}
    rules = import_module("bench.low_policy").RULES
    inputs = (natural, tape[:, :, 1], prior_cost, prior, tape[:, :, 2], diagnostics, order)
    for j, (key, stats) in enumerate(arms.items()):
        left = 9 + 12 * j
        packed = tape[:, :, left : left + 12]
        # The high bit is metadata on the first deadline, never a verdict.
        bit = (packed[:, :, 0] & 128) != 0
        packed[:, :, 0] &= 127
        if rules[key].history:
            active[key] += int(eligible(bit, order).sum())
            observed = project(packed, order, bit, tape[:, :, :2])
        else:
            if bit.any():
                raise ValueError("unexpected compatibility bits")
            active[key] += n * width
            observed = project(packed, order)
        stats.add(*observed, *inputs)
        if key in unconditional:
            # Reopen from an empty bank. A counterfactual policy changes
            # later admission limits, even where the routes coincide.
            unconditional[key].add(*(project(packed, order) if rules[key].history else observed))
        if name == "boundary":
            # Width 16 means a routed arm is cold throughout this stream.
            # Qualify the conditional policy on its own 16 independent-bank
            # counterfactuals as well, using the same stochastic inputs.
            enabled[key].add(*project(packed, order), *inputs)


def report(doc: Row, seed: str, root: Path, tape_hash: str) -> dict[str, dict[str, Row]]:
    """Stream one shard at a time and bind the report to exactly the bytes read."""
    np = import_module("numpy")
    study = import_module("bench.low_study")
    grid: dict[str, list[Row]] = study.roster()
    protocol = doc["protocol"]
    names: list[str] = protocol["finalists"]
    if (
        not names
        or len(set(names)) != len(names)
        or any(type(k) is not str or not k for k in names)
    ):
        raise ValueError("missing or duplicate finalist")
    counts = protocol["counts"]
    if counts.keys() != grid.keys() or any(type(n) is not int or n < 2 for n in counts.values()):
        raise ValueError("unexpected stream counts")
    size = 9 + 12 * len(names)
    result: dict[str, dict[str, Row]] = {k: {} for k in names}
    h = sha256()
    done: set[str] = set()
    seeds: set[str] = set()
    jobs = study.jobs(doc, seed, root)
    for name, shards in groupby(jobs, key=lambda j: j.section):
        if name in done or name not in grid:
            raise ValueError("unexpected section")
        cells = grid[name]
        arms = {k: Stats(name, cells) for k in names}
        enabled = {k: Stats(name, cells) for k in names} if name == "boundary" else {}
        unconditional = (
            {k: _Unconditional(cells) for k in names}
            if name in ("stress", "historical", "other", "low")
            else {}
        )
        active = dict.fromkeys(names, 0)
        count = 0
        for offset, batch in groupby(shards, key=lambda j: j.offset):
            if offset != count or offset % ledger_study.BLOCK:
                raise ValueError("noncontiguous or misaligned shards")
            data = None
            for i, (job, cell) in enumerate(zip(batch, cells, strict=True)):
                if (
                    job.index != i
                    or job.spec != cell
                    or job.seed in seeds
                    or job.count < 1
                    or job.count + offset > counts[name]
                ):
                    raise ValueError("bad tape coordinates")
                seeds.add(job.seed)
                if data is None:
                    data = np.empty((len(cells), job.count, size), dtype=np.uint8)
                body = study.unpack(job)
                if len(body) != size * job.count or data.shape[1] != job.count:
                    raise ValueError("wrong record length")
                h.update(bytes.fromhex(job.seed))
                h.update(body)
                data[i] = np.frombuffer(body, dtype=np.uint8).reshape(job.count, size)
            if data is None:
                raise ValueError("empty shard")
            count += data.shape[1]
            for i in range(0, data.shape[1], ledger_study.BLOCK):
                tape = data[:, i : i + ledger_study.BLOCK].transpose(1, 0, 2).copy()
                _block(name, seed, offset + i, tape, arms, active, enabled, unconditional)
        if count != counts[name]:
            raise ValueError("incomplete section")
        for k, stats in arms.items():
            result[k][name] = stats.finish()
            result[k][name]["active"] = active[k]
            if k in unconditional:
                result[k][name]["unconditional"] = unconditional[k].finish()
            if name == "boundary":
                result[k][name]["enabled"] = enabled[k].finish()["cells"]
        done.add(name)
    if done != grid.keys() or h.hexdigest() != tape_hash:
        raise ValueError("incomplete or changed tapes")
    return result
