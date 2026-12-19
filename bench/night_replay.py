"""Verify the packed receipts and optionally replay their original paired streams.

Use exactly the isolated environment in centered_environment.json. A complete
replay rescores every campaign. With no output directory this verifies locks,
recomputes all statistics from decision tables and reruns the selection only.
"""

from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path
from typing import Any

from bench import night_eval, night_stress
from bench.night_best import SELECTION
from bench.night_select import select
from bench.night_summary import comparison
from bench.tuned.archive import read, write

Row = dict[str, Any]


def load_pair(stage: str) -> tuple[Row, Row]:
    if stage not in ("dev", "scored"):
        raise ValueError("unknown comparison stage")

    def unpack(suffix: str) -> Row:
        path = SELECTION.parent / f"night_{stage}{suffix}.json.gz"
        result: Row = json.loads(gzip.decompress(path.read_bytes()))
        doc = dict(protocol=result["protocol"], registration=result["registration"])
        if suffix:
            p = doc["protocol"]
            expected = night_stress.registration(p["main"], p["reps"], development=p["development"])
            if expected != doc:
                raise ValueError("stress lock does not reproduce")
        else:
            night_eval.verify_registration(doc)
        return result

    return unpack(""), unpack("_stress")


def replay(folder: Path, stage: str, doc: Row, stress: Row, jobs: int) -> None:
    folder.mkdir(exist_ok=True, parents=True)
    for label, expected in (("core", doc), ("stress", stress)):
        target = folder / f"{stage}-{label}.json"
        if target.exists():
            received = read(target)
        else:
            reg = dict(protocol=expected["protocol"], registration=expected["registration"])
            seed = expected["seed"]
            cache = folder / f"{stage}-{label}-batches"
            received = (
                night_eval.evaluate(reg, seed, cache, jobs)
                if label == "core"
                else night_stress.evaluate(reg, seed, jobs, cache)
            )
            write(target, received)
        if night_eval.digest(received) != night_eval.digest(expected):
            raise ArithmeticError(f"replay mismatch in {stage} {label}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--jobs", type=int, choices=range(1, 9), default=1)
    args = parser.parse_args()
    for stage in ("dev", "scored"):
        doc, stress = load_pair(stage)
        selection = read(SELECTION)
        if stage == "dev":
            actual = select(doc, stress)
            expected = selection
        else:
            actual = comparison(doc, stress, selection)
            expected = read(SELECTION.with_name("night_summary.json"))
        if night_eval.digest(actual) != night_eval.digest(expected):
            raise ArithmeticError(f"summary mismatch in {stage}")
        if args.out is not None:
            replay(args.out, stage, doc, stress, args.jobs)
        print(stage, "locks and summaries verified", doc["report_sha256"], stress["report_sha256"])


if __name__ == "__main__":
    main()
