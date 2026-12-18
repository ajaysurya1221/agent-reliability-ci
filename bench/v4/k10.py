"""Fixed-look, law-specific development diagnostics. Never use for policy selection.

Run python -B -m bench.v4.k10 --out bench/v4/k10-dev.json --workers 2 in the
pinned numerical validator with one BLAS thread. Use --check for exact replay.
For each alternative, calibrate two thresholds on its tilted boundary witness,
then independently measure both error tails there and power on the alternative.
Clopper-Pearson intervals in millionths have simultaneous 95% coverage across
all measured tails, conditional on the calibration. A fitted target can be
missed. No composite or anytime-valid guarantee follows from these intervals.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from importlib import import_module
from importlib.metadata import version
from math import ceil, floor
from pathlib import Path
from typing import Any

from bench import apex_review_resim as bridge
from bench import low_limits as ll
from bench.frontier import bounds_k10 as witness
from bench.low_k10 import fit_critical
from bench.sparse_arrays import Design

DOMAIN = "arci-v4-development/k10-split/1"
DRAWS = 20_000
BATCH = 2_000
SPLITS = ("calibration", "validation", "alternative")
ORDER = ("BLOCK", "PASS")
# Two tails on raw, fitted and both paired discordances, both verdicts and both held-out splits.
TAIL = 0.05 / (len(ll.CELLS) * 2 * 2 * 4 * 2)
VERSIONS = {"numpy": "2.5.5", "scipy": "1.18.1", "agentstats": "0.14.0"}
PACKAGE = {
    "gate.py": "1e67ea9dfa86965ef632024a1760315b8d48f8a7b47a83c50c0a8a18815f768d",
    "comparisons.py": "3d2fdca1aa2533a18d598a3ce8338714e355b4816ce731f9a64bfd773357400a",
}
PINS = {
    "low_k10.py": "db8a7f7ab38042bfeec113e48263b1372dbeab9745bccee4c4025b33470667b5",
    "apex_review_resim.py": "c2536a95b7f4c3e635f0ee75fba2c30f7b4b0df727faa6f8daaeaaadabb8e28f",
    "night_k10.py": "f04f3f7647d576b23ab38b588fbd7af2f530e978cdb830385a59fde2bcdc32cc",
    "low_limits.py": "8f8add8b4d63fa9b957a4671d9888d651d3737f3a48ff6bda63571f7fd256742",
    "frontier/bounds_k10.py": "de9753b383c040161e0d16b23e4f30c3ee0c3a6c77ba8b37df11e31a0654bfd7",
    "low_limits.json": "c7ec7ea3e8a6638c2a3ed116c6be2d534e9f73434654fc503aa498a305c32088",
}


def check_sources() -> None:
    if {name: version(name) for name in VERSIONS} != VERSIONS:
        raise ValueError("unexpected K10 numerical environment")
    root = Path(bridge.package()[0].__file__).parent
    for folder, pins in ((root, PACKAGE), (Path(__file__).parents[1], PINS)):
        for name, expected in pins.items():
            if sha256((folder / name).read_text(encoding="utf8").encode()).hexdigest() != expected:
                raise ValueError(f"changed comparator input {name}")


def seed(cell: ll.Cell, split: str) -> str:
    if cell not in ll.CELLS or split not in SPLITS:
        raise ValueError("unknown K10 development split")
    return sha256(f"{DOMAIN}/{cell.key}/{split}".encode("ascii")).hexdigest()


def interval(hits: int, draws: int) -> list[int]:
    if not 0 <= hits <= draws or draws <= 0:
        raise ValueError("invalid binomial counts")
    q = import_module("scipy.special").betaincinv
    lo = q(hits, draws - hits + 1, TAIL) if hits else 0
    hi = q(hits + 1, draws - hits, 1 - TAIL) if hits < draws else 1
    return [floor(lo * ll.TICKS), ceil(hi * ll.TICKS)]


def parts(design: Design, old: Any, new: Any) -> bridge.Parts:
    """Use the hash-pinned comparator's constant-arm correction."""
    return import_module("bench.low_k10")._parts(design, old, new)


def score(
    design: Design, old: Any, new: Any, inputs: bridge.Parts, adjusted: bridge.Levels
) -> ll.Row:
    """The locked adapter alone accepts arbitrary asymmetric critical values."""
    z = bridge.constants()[0]
    cuts = dict(K10=(z, z), matched=adjusted)
    return import_module("bench.low_k10")._evaluate(design, old, new, inputs, cuts, audit_all=True)


def compare(raw: Any, matched: Any, code: int) -> ll.Row:
    """Bonferroni paired gap from the two discordant event probabilities."""
    a, b = raw == code, matched == code
    k, m = int(a.sum()), int(b.sum())
    plus, minus = int((b & ~a).sum()), int((a & ~b).sum())
    inc, dec = interval(plus, len(raw)), interval(minus, len(raw))
    return dict(
        raw=k,
        matched=m,
        raw_interval=interval(k, len(raw)),
        matched_interval=interval(m, len(raw)),
        matched_only=plus,
        raw_only=minus,
        matched_minus_raw_interval=[inc[0] - dec[1], inc[1] - dec[0]],
    )


def evaluate(cell: ll.Cell, draws: int = DRAWS) -> ll.Row:
    np = import_module("numpy")
    design = Design(cell.population, cell.n, cell.points)
    levels = {name: bridge.constants()[0] for name in ORDER}
    den = (40, 40) if cell.n == 100 else (50, 72)
    result: ll.Row = dict(
        correct="PASS" if cell.quarters < 4 else "BLOCK",
        target_denominators=dict(zip(ORDER, den, strict=True)),
    )
    for split in SPLITS:
        key = seed(cell, split)
        rng = np.random.Generator(np.random.PCG64(int(key, 16)))
        groups = cell.types() if split == "alternative" else witness.witness(cell)
        digest = sha256()
        batches = []
        special = constant = 0
        for offset in range(0, draws, BATCH):
            # Preserve the paired task columns through all ten rounds.
            old, new = witness.draw(groups, min(BATCH, draws - offset), rng)
            for arm in old, new:
                digest.update(np.packbits(arm).tobytes())
            inputs = parts(design, old, new)
            special += int(inputs.special.sum())
            constant += int(inputs.constant.sum())
            if split == "calibration":
                if special:
                    raise ValueError("cannot order rare or tied-pretest calibration paths")
                with np.errstate(divide="ignore"):
                    up, down = bridge.scores(design, inputs)
                batches.append((down, up))
            else:
                # Uses the installed gate on ambiguous endpoints and special paths.
                # Check both raw and adjusted package calls in every batch.
                scores = score(design, old, new, inputs, (levels["PASS"], levels["BLOCK"]))
                batches.append((scores["K10"], scores["matched"]))
        first, second = (np.concatenate(xs) for xs in zip(*batches, strict=True))
        row: ll.Row = dict(
            seed=key, tape_sha256=digest.hexdigest(), special=special, constant=constant
        )
        if split == "calibration":
            for name, denominator, x in zip(ORDER, den, (first, second), strict=True):
                block = name == "BLOCK"
                milli = fit_critical(x, denominator, block=block)
                cut = milli / 1000
                if (np.abs(x - cut) <= 1e-8).any():
                    raise ValueError("ambiguous calibration endpoint")
                hits = int((x > cut if block else x >= cut).sum())
                if hits * denominator > draws:
                    raise ValueError("calibration failed")
                row[name] = dict(critical_milli=milli, count=hits)
                levels[name] = cut
        else:
            row.update(BLOCK=compare(first, second, -1), PASS=compare(first, second, 1))
        result[split] = row
    return result


def diagnostic(workers: int) -> ll.Row:
    check_sources()
    cells: ll.Row = {}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for cell, row in zip(ll.CELLS, pool.map(evaluate, ll.CELLS), strict=True):
            cells[cell.key] = row
            power = row["alternative"][row["correct"]]
            print(cell.key, power["raw"], power["matched"], flush=True)
    return dict(
        domain=DOMAIN,
        scope="development only, law-specific fixed look, conditional simultaneous 95% intervals",
        versions=VERSIONS,
        sources=PINS,
        package=PACKAGE,
        raw_z_and_pretest=bridge.constants(),
        draws_per_split=DRAWS,
        launches=20,
        batch=BATCH,
        units_per_one=ll.TICKS,
        cells=cells,
        qualified=False,
        live_authorized=False,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--out", type=Path)
    action.add_argument("--check", type=Path)
    parser.add_argument("--workers", type=int, choices=(1, 2), default=1)
    args = parser.parse_args()
    if args.out and args.out.exists():
        raise FileExistsError("choose a fresh development destination")
    data = json.dumps(diagnostic(args.workers), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.check:
        if args.check.read_text(encoding="ascii") != data:
            raise ValueError("K10 diagnostic differs from replay")
    else:
        with args.out.open("x", encoding="ascii", newline="\n") as fh:
            fh.write(data)


if __name__ == "__main__":
    main()
