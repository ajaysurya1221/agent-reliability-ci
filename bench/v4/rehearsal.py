"""Single fixed-candidate development rehearsal. No selection or confirmation draws."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from importlib import import_module
from pathlib import Path

from bench import ledger_study
from bench.frontier import report, selection, study
from bench.night_eval_stats import Row
from bench.v4 import archived, draw
from bench.v4.control import OPTIONS

HERE = Path(__file__).parent
POLICY = "bellman"
GATE = 5
DOMAIN = "arci-v4-rehearsal/1"
INDEX = 78004
SIZES = {k: v for k, v in selection.SIZES.items() if k != "transport"}
INPUTS = (
    "control.py",
    "block.bin",
    "paths.py",
    "draw.py",
    "scalar.py",
    "rehearsal.py",
    "wager.py",
    "reserve.py",
    "cone.py",
    "cone_lp.py",
    "cone_edge.py",
    "study.py",
    "assurance.py",
    "cost-dev.json",
    "cost-followup.json",
    "dev/assurance-78002.json",
)


def hash_input(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise ValueError("invalid development input")
    data = path.read_bytes()
    if path.suffix != ".bin":
        data = data.replace(b"\r\n", b"\n")
    return sha256(data).hexdigest()


def save(path: Path, item: Row) -> None:
    with path.open("xb") as out:
        out.write(ledger_study.encode(item) + b"\n")


def plan() -> Row:
    """Replay only. Registration and seeds stay bound to the original driver."""
    frozen = selection.read(HERE / "dev/rehearsal-plan.json")
    if (
        ledger_study.digest(frozen)
        != "c98fe62ae83c4cd8387097630ff7156d00b7add6c9cbaba486b63cc17f25ba12"
    ):
        raise ValueError("changed archived rehearsal")
    inputs = frozen["inputs"]
    if set(inputs) != set(INPUTS):
        raise ValueError("wrong development inputs")
    archived.check_scalar(HERE / "scalar.py", inputs["scalar.py"])
    # The current archive reader replaces the pre-run lock writer in cbf0c701.
    for key, digest in inputs.items():
        if key not in ("scalar.py", "rehearsal.py") and hash_input(HERE / key) != digest:
            raise ValueError(f"changed simulation input {key}")
    grid = {k: study.roster(k) for k in SIZES}
    if (
        frozen["domain"] != DOMAIN
        or frozen["index"] != INDEX
        or frozen["gate"] != GATE
        or frozen["variant"] != POLICY
        or frozen["settings"] != OPTIONS[POLICY]._asdict()
        or frozen["sizes"] != SIZES
        or frozen["roster"] != ledger_study.digest(grid)
    ):
        raise ValueError("rehearsal settings drifted")
    return frozen


def experiment(pool: ProcessPoolExecutor, section: str, count: int, key: int) -> Row:
    """The archived report uses 'hybrid' as the candidate column for every comparison."""
    np = import_module("numpy")
    grid, reps, banks = study.roster(section)
    width = count * reps
    queue = [
        (spec, study.seed(key, section, i, j), min(2000, width - j), OPTIONS[POLICY])
        for i, spec in enumerate(grid)
        for j in range(0, width, 2000)
    ]
    tape = np.empty((len(grid), width, draw.WIDTH), np.uint8)
    h = sha256()
    for j, (job, data) in enumerate(zip(queue, pool.map(draw.generate, queue), strict=True)):
        if (
            not isinstance(data, np.ndarray)
            or data.dtype != np.uint8
            or data.shape != (job[2], draw.WIDTH)
        ):
            raise ValueError("malformed worker batch")
        i, r = divmod(j, (width + 1999) // 2000)
        tape[i, r * 2000 : r * 2000 + len(data)] = data
        h.update(data.tobytes())
    records = tape.transpose(1, 0, 2).reshape(count, -1, draw.WIDTH)
    panels = []
    for cols, order in study.chronologies(section, key, count, reps, banks, len(grid)):
        actual = [grid[int(c) % len(grid)] for c in cols]
        panels.append(study.block(section, actual, records[:, cols, :], order, GATE))
    return dict(streams=count, banks=banks, tape_sha256=h.hexdigest(), panels=panels)


def assess(studies: Row) -> Row:
    if studies.keys() != SIZES.keys():
        raise ValueError("incomplete development panels")
    sections: Row = {}
    seen: set[str] = set()
    for name, count in SIZES.items():
        item = studies[name]
        digest = item["tape_sha256"]
        if (
            item.keys() != {"streams", "banks", "tape_sha256", "panels"}
            or item["streams"] != count
            or digest in seen
            or len(digest) != 64
            or bytes.fromhex(digest).hex() != digest
        ):
            raise ValueError("changed development scope")
        seen.add(digest)
        sections[name] = report.audit_section(name, {0: item})
    failures = report.point_failures(sections)
    for name in ("homogeneous", "stress", "historical"):
        r = sections[name]["scores"]["all"]["methods"]["pr95"]
        if r["paired_sum"] * 100 < -r["count"]:
            failures.append(f"{name}/all vs pr95 requires >= -1 pp")
    return dict(
        plan=plan(),
        studies=studies,
        selected=None,
        failures=failures,
        qualified=False,
        live_authorized=False,
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action", choices=("run", "audit"))
    ap.add_argument("--root", type=Path, default=HERE / "dev")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    if not 1 <= args.workers <= 12:
        ap.error("use 1 to 12 workers")
    lock = args.root / "rehearsal-plan.json"
    receipt = args.root / "rehearsal-result.json"
    frozen = plan()
    if ledger_study.encode(selection.read(lock)) != ledger_study.encode(frozen):
        raise ValueError("changed development lock")
    if args.action == "run":
        if receipt.exists():
            raise FileExistsError(receipt)
        key = study.seed(DOMAIN, INDEX, ledger_study.digest(frozen))
        studies: Row = {}
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            for name, count in SIZES.items():
                studies[name] = experiment(pool, name, count, key)
                print(name, studies[name]["tape_sha256"], flush=True)
        doc = assess(studies)
        save(receipt, doc)
    else:
        doc = selection.read(receipt)
        if ledger_study.encode(assess(doc["studies"])) != ledger_study.encode(doc):
            raise ValueError("altered development result")
    print("Development only", doc["failures"], ledger_study.digest(doc))


if __name__ == "__main__":
    main()
