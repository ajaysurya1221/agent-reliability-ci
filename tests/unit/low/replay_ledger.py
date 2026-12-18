"""Post-registration cross-check on private confirmation tapes.

Read the raw chronological rows one campaign at a time with a 16-bit register
and integer debits. No scorer, packed-table projector or fitted model imports.
Run with python -B -m tests.unit.low.replay_ledger if tests is a package,
or use the file path with PYTHONPATH including the repository root.
"""

from __future__ import annotations

import gzip
import json
from hashlib import sha256
from importlib import import_module
from pathlib import Path

from bench import low_study


def require(ok: bool) -> None:
    if not ok:
        raise ValueError("scalar replay disagrees with the registered summary")


def key(value: object) -> str:
    return sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")
    ).hexdigest()


def replay(root: Path) -> None:
    np = import_module("numpy")
    summary = json.loads(gzip.decompress((low_study.HERE / "low_results.json.gz").read_bytes()))
    doc, seed = low_study.identity("confirmation")
    require(summary["registration"] == doc["registration"] and summary["seed"] == seed)
    checksum = sha256()
    for section, cells in low_study.roster().items():
        ref = summary["results"][section]
        count = ref["streams"]
        width = len(cells)
        targets = [-1 if x["target"] is None else x["target"] + 1 for x in cells]
        hist = [[0] * 42 for _ in cells]
        outcomes = [[0] * 4 for _ in cells]
        active = worst = total = squares = 0
        for offset in range(0, count, 10000):
            size = min(10000, count - offset)
            paths = []
            for i in range(width):
                fn = root / seed / section / f"{i:04}-{offset:06}.bin"
                data = fn.read_bytes()
                salt = bytes.fromhex(
                    key(["low-disagreement/1/confirmation", seed, section, i, offset])
                )
                b = data[64:]
                require(
                    data[:32] == salt
                    and sha256(salt + b).digest() == data[32:64]
                    and len(b) == size * 21
                )
                checksum.update(salt)
                checksum.update(b)
                paths.append(b)
            for start in range(0, size, 2000):
                entropy = key(["low-order/1", seed, section, offset + start])
                rng = np.random.Generator(np.random.PCG64(int(entropy, 16)))
                rows = min(size - start, 2000)
                order = rng.permuted(np.broadcast_to(np.arange(width), (rows, width)), axis=1)
                for row, permutation in enumerate(order.tolist(), start):
                    base = 21 * row
                    balance = recent = prefix = trough = gap = 0
                    for pos, i in enumerate(permutation):
                        tape = paths[i]
                        cap = min(20, (balance + 19) // 2)
                        enabled = pos >= 16 and recent.bit_count() >= 12
                        if enabled:
                            active += 1
                            pairs, verdict = divmod(tape[base + cap] & 127, 5)
                            if verdict == 4:
                                require(pairs == cap < 20)
                                verdict = 1
                        else:
                            pairs = tape[base] // 2
                            verdict = tape[base + 1]
                            if pairs > cap:
                                pairs, verdict = cap, 1
                        recent = ((recent << 1) | (tape[base + 9] >> 7)) & 65535
                        require(1 <= pairs <= cap and verdict < 4)
                        charge = 2 * pairs + 1
                        outcomes[i][verdict] += 1
                        hist[i][charge] += 1
                        gap += int(verdict == targets[i]) - int(tape[base + 2] == targets[i])
                        balance = min(balance if verdict == 3 else 60, balance + 20 - charge)
                        prefix += charge - 20
                        require(balance >= 0 and prefix <= 0 and prefix - trough <= 60)
                        trough = min(prefix, trough)
                        worst = max(worst, prefix - trough)
                    total += gap
                    squares += gap * gap
        require(worst == ref["max_excess"] and active == ref["active"])
        for i, c in enumerate(ref["cells"]):
            require(c["counts"]["candidate"] == outcomes[i] and c["hist"] == hist[i])
        if section in ("low", "stress"):
            pair = ref["limits"]["vs_K10"]
            require((total, squares) == (pair["sum"], pair["squares"]))
        print(section, count * width, active, worst, flush=True)
    require(checksum.hexdigest() == summary["tapes"])
    print("Exact agreement on all charged windows, activation counts, histograms, outcomes,")
    print("raw low and stress differences, second moments and tape hash", checksum.hexdigest())


if __name__ == "__main__":
    replay(low_study.ROOT / "runs" / "low" / "confirmation")
