"""Second development study, fixed before its draws. Gate 5 only.

Recheck exactly the three unresolved positions from the pinned first run.
Use separate fresh pilot and focal draws. The taskwise and mixture50 stress
positions share the three-point handoff, so bound the positive local excess
on each draw by maximizing across all 12 deadlines, just as in cost.local.
Historical 4 uses the universal 41-launch local envelope. The upper bounds
still average over the original uniformly permuted chronology, with no
assumption that ledger credit and routing are independent.

Conditional on all first-run information, spend 0.001 on four new pilot
limits and 0.004 on the three positions across all test rates and looks.
The first study spent 0.005 on its pilots and 0.045 / 3 on gate 5. Thus
the combined gate-5-only family has coverage at least 97.5% by union bound.
This argument requires keeping the initial unresolved positions visible.
It gives no new assurance for gates 3 or 4, and no independent qualification.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path

from bench import low_study
from bench.night_eval_stats import Row
from bench.v4 import cost

DOMAIN = "arci-v4-cost-followup/1"
PREVIOUS = Path(__file__).with_name("cost-dev.json")
PIN = "2843e4f75f007f46270906f9877f900f900d9484df83345ddc2b430f8e5f2f0d"
GATE = 5
POSITIONS = {"stress": (420, 421), "historical": (4,)}
PILOT = 1024
LOOKS = (16384, 49152, 147456, 294912)
PILOT_TAIL = 0.001 / (2 * len(POSITIONS))
FOCAL_TAIL = 0.004 / (sum(map(len, POSITIONS.values())) * len(cost.RATES))


def protocol() -> Row:
    return dict(
        domain=DOMAIN,
        previous_sha256=PIN,
        gate=GATE,
        positions=POSITIONS,
        pilot=PILOT,
        looks=LOOKS,
        rates=cost.RATES,
        pilot_tail=PILOT_TAIL,
        focal_tail=FOCAL_TAIL,
        local_caps=tuple(range(9, 21)),
        local_envelope="stress",
        combined_gate5_confidence=0.975,
        qualified=False,
        live_authorized=False,
    )


def pin_previous(path: Path = PREVIOUS) -> dict[str, list[Row]]:
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    if sha256(raw).hexdigest() != PIN:
        raise ValueError("unrecognized first study")
    doc = json.loads(raw)
    groups = low_study.roster()
    j = cost.GATES.index(GATE)
    if (
        doc["domain"] != cost.DOMAIN
        or doc["gates"] != list(cost.GATES)
        or doc["rates"] != list(cost.RATES)
    ):
        raise ValueError("incompatible first study")
    for section, width in cost.SIZES.items():
        data = doc["sections"][section]
        if len(groups[section]) != width or data["roster_sha256"] != cost.digest(groups[section]):
            raise ValueError("changed roster")
        misses = [i for i, r in enumerate(data["cells"]) if r["upper"][j] > 20]
        if misses != data["unresolved"][j] or tuple(misses) != POSITIONS.get(section, ()):
            raise ValueError("changed unresolved positions")
    return groups


def pilot(job: tuple[str, int, Row]) -> tuple[int, int]:
    _, _, _, quiet, stable = cost.sample(*job, -1, PILOT, domain=DOMAIN)
    return int(quiet.sum()), int(stable.sum())


def focal(job: tuple[str, int, Row, float, tuple[float, ...]]) -> Row:
    section, i, spec, _, js = job
    if i not in POSITIONS[section] or len(js) != 1:
        raise ValueError("unexpected target")
    if section == "stress" and (spec["n"], spec["m"]) != (200, 3):
        raise ValueError("expected common three-point handoff")
    return cost.focal(
        job, domain=DOMAIN, looks=LOOKS, tail=FOCAL_TAIL, envelope_positions=POSITIONS["stress"]
    )


def experiment(pool: ProcessPoolExecutor) -> Row:
    groups = pin_previous()
    sections: Row = {}
    j = cost.GATES.index(GATE)
    for section, targets in POSITIONS.items():
        group = groups[section]
        jobs = [(section, i, r) for i, r in enumerate(group)]
        prefixes = list(pool.map(pilot, jobs, chunksize=4))
        quiet, stable = (sum(x) for x in zip(*prefixes, strict=True))
        n = PILOT * len(group)
        h, js = cost.routes(
            len(group), cost.upper(quiet, n, PILOT_TAIL), cost.upper(stable, n, PILOT_TAIL)
        )
        rows = list(pool.map(focal, [(*jobs[i], h, (js[j],)) for i in targets]))
        cells = {str(i): r for i, r in zip(targets, rows, strict=True)}
        sections[section] = dict(
            roster_sha256=cost.digest(group),
            prefix_sha256=cost.digest(prefixes),
            quiet=quiet,
            stable=stable,
            direct_upper=h,
            local_upper=js[j],
            cells=cells,
            unresolved=[int(i) for i, row in cells.items() if row["upper"][0] > 20],
        )
        print(section, [(i, r["n"], r["upper"][0]) for i, r in cells.items()], flush=True)
    return dict(**protocol(), protocol_sha256=cost.digest(protocol()), sections=sections)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, choices=(1, 2), default=2)
    files = parser.add_mutually_exclusive_group(required=True)
    files.add_argument("--out", type=Path)
    files.add_argument("--check", type=Path)
    args = parser.parse_args()
    if args.out is not None and args.out.exists():
        parser.error("choose a fresh path")
    if args.check is not None and not args.check.is_file():
        parser.error("missing archive")
    print("gate-5 development follow-up", cost.digest(protocol()), flush=True)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        doc = experiment(pool)
    cost.save_or_check(doc, args.out, args.check)


if __name__ == "__main__":
    main()
