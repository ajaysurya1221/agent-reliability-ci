"""Seal the four policies and render a portable, importable table module."""

from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path
from typing import Any

from bench.centered_dev import SETS
from bench.tuned.archive import dump, read, write
from bench.v8_select import encode


def fingerprint(path: Path) -> str:
    return sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def freeze(source: Path, lock: Path, module: Path) -> None:
    if lock.exists() or module.exists():
        raise FileExistsError("use fresh output paths")
    policies: dict[str, Any] = {}
    inputs: dict[str, Any] = {}
    emitted = [
        '"""Generated v8 action tables. Reproduce with bench.v8_freeze."""',
        "",
        "TABLES: dict[tuple[int, int], tuple[int, int, str, str]] = {",
    ]
    for n, m in SETS:
        key = f"{n}:{m}"
        data = read(source / f"{n}-{m}.json")
        top = data["rows"][0]
        entry, encoded = encode(n, m, tuple(top["gene"]))
        policies[key] = entry
        inputs[key] = dict(
            fingerprint=sha256(dump(data)).hexdigest(),
            sizes=[data["reps"], data["review"]],
            steps=data["steps"],
            review=top,
            panels=data["panels"],
        )
        emitted.extend(
            [
                f"    ({n}, {m}): (",
                f"        {entry['limit']},",
                f"        {entry['band']},",
                f'        "{entry["digest"]}",',
                "        (",
            ]
        )
        emitted.extend(
            '            "' + encoded[i : i + 80] + '"' for i in range(0, len(encoded), 80)
        )
        emitted.extend(["        ),", "    ),"])
    emitted.append("}")
    text = "\n".join(emitted) + "\n"
    sources = [
        "bench/v8_train.py",
        "bench/v8_paths.py",
        "bench/v8_select.py",
        "bench/v8_freeze.py",
        "bench/v8_refine.py",
        "src/arci/centered_v2.py",
        "src/arci/change_tuned.py",
    ]
    doc = dict(
        version="arci-v8/1",
        policies=policies,
        development=inputs,
        protocol_sha256=sha256(dump(read(Path("bench/v8_protocol.json")))).hexdigest(),
        sources={p: fingerprint(Path(p)) for p in sources},
        module_sha256=sha256(text.encode("ascii")).hexdigest(),
    )
    with module.open("xb") as out:
        out.write(text.encode("ascii"))
    write(lock, doc)
    print(sha256(dump(doc)).hexdigest())


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", type=Path, required=True)
    ap.add_argument("--lock", type=Path, required=True)
    ap.add_argument("--module", type=Path, required=True)
    args = ap.parse_args()
    freeze(args.source, args.lock, args.module)
