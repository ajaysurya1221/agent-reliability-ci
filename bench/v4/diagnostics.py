"""Development-only rehearsal of the 712 directions and 144 historical guards.

Run python -B -m bench.v4.diagnostics --check bench/v4/diagnostics-dev.json
with one BLAS thread per worker in the pinned validator. Use --out to create a
new receipt. No tuning, transport, selection, confirmation or qualification data.
The timing-only domain v4-diagnostics-only-timing-v1 is disjoint from this run.

Each stream is an independent replicate of the full permuted roster. Preserve
every position, including laws excluded from a directional family. The cold
boundary uses the actual empty-history router, which can switch during the
stream. Enabled uses the direct policy throughout on those same observations
and order with a separate empty bank. Count both tails in each replay.
The original alpha denominators are unchanged. A large upper bound alone
does not show excess error. A small rehearsal cannot certify a release.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any

from bench import apex_stop, low_audit, low_replay, low_stats, low_study, next_eval_paths
from bench import ledger_bounds as audit
from bench import night_eval_stats as stats
from bench.frontier import study, tables
from bench.ledger_policy import selected
from bench.night_eval_stats import Row
from bench.sparse_arrays import Design
from bench.v4 import archived, control, draw, k10
from bench.v4.independent import ROOT, encode, pinned

DOMAIN = "arci-v4-development/bellman-5-diagnostics/1"
SIZES = dict(stress=4000, historical=10000, other=4000, boundary=32000)
BATCH = 2_000
GATE = 5
VARIANT = control.OPTIONS["bellman"]
DIRECTION = 0.015 / 712
POWER = 0.015 / 162
ROSTERS = {
    "stress": "5f250d4a1849bfcf780d8dbc3993b33ed683d1589f09424c07896f2012dbffa6",
    "historical": "7b2f4e64589d93e2807306c97864dd7eb6eeab2b62ca91f0a2b94e1aa3adc1c4",
    "other": "1b913ca6a70dd17314c7a4d8b448f60b2b0d7a6231a9af97666a091176c6c93d",
    "boundary": "9cc24f04c82b227a4d5718a6fb74e38ab4ddabb78a61a4f8085457f3dc632ad3",
}
PINS = {
    "v4/control.py": "8046533cad89142a85c35b5093f7d5bb6ebc4d3403c88b75bc6153ec1d250bc6",
    "v4/paths.py": "b60322c08753f944fb3219e971934517992948059f4eade43ba8694e2d21023a",
    "v4/scalar.py": "abbac5f2559082de615944353427b7cf115f39e99cae39e60c16390fc5bea0b7",
    "v4/draw.py": "f0fdc597788e1f9a027c7a3dc2e30cae206f9ead421722175448117afc9cdc5d",
    "low_audit.py": "9deaaf21607e13494b500bf27a5b9c67d1cbe6a0fdd7ef848d4f16a4f4d7bc3d",
    "ledger_bounds.py": "7f00af6e7d81404e1e89bd24782e65ef04472990733f4beb193ac48ba07a6136",
    "frontier/study.py": "0d83d9a99d07ef06c8723bc648cdb8b166db13f38cb8a6b3f15f5ae485049158",
    "frontier/tables.py": "a707a1b6d4e6d54f172d107156a9816510a5d531c10bcedb5b2a231bb3d8226a",
    "frontier/control.py": "532c07b740d48cefb227abc33d3a161f0874323b7dcb05f8e6023f2b634ab39b",
    "low_study.py": "84a690109d75997a0595c0670291912a5f15c68088618b16c7391886bf7142c9",
    "apex_stop.py": "16eb0dd29ce9ecceb312b5872686eafcd0ba4b1e4d99f9e7d039940b58030897",
    "next_eval_paths.py": "034361f456a5077887b4ec57aa0ba2989364951c061f6eb843e1f223c83def5b",
    "low_replay.py": "0f2f0ca8059ac9cc4082df086b141f5ab39b912c21471e34b702dad3c36d3b26",
    "frontier/draw.py": "d20a80c622b79dc4d32e439ae5f6f6de43b1aa007a88b706b6be8274a09b9e80",
}


def cells(section: str) -> list[Row]:
    grid = low_study.roster()[section]
    if sha256(encode(grid)).hexdigest() != ROSTERS[section]:
        raise ValueError("changed development roster")
    return grid


def batch(job: tuple[str, Row, int, int]) -> tuple[Any, bytes]:
    section, spec, seed, size = job
    np = import_module("numpy")
    name = "oof-" + spec["population"] if "family" in spec else spec["source"]
    d = Design(name, spec["n"], spec["m"])
    old, new, masks = draw.sample(spec, d, np.random.default_rng(seed), size)
    if masks is not None:
        raise ValueError("unexpected missing observations in the original roster")
    digest = sha256(encode([seed, size]))
    for arm in (old, new):
        arm.setflags(write=False)
        digest.update(np.packbits(arm).tobytes())
    natural, checked = apex_stop.score(d, old, new, selected(d), checks=1)
    if not 1 <= checked <= size:
        raise ArithmeticError("no scalar fallback replay")
    out = np.full((size, 28), 255, np.uint8)
    out[:, 0], out[:, 1] = natural.launches, natural.verdict + 1
    if section == "historical":
        methods, _ = next_eval_paths.score(d, old, new, ("K10",), False)
        out[:, 2] = methods["K10"].verdict + 1
    direct, local, bit = draw.build(d, old, new, out[:, :2], VARIANT, seed % 12)
    stable = bit & (old[:, 0] == old[:, 1]).all(axis=1)
    out[:, 3] = bit.astype(np.uint8) + 2 * stable.astype(np.uint8)
    out[:, 4:16], out[:, 16:] = direct, local
    return out, digest.digest()


def paths(tape: Any, order: Any) -> tuple[Any, Row]:
    np = import_module("numpy")
    flags = tape[:, :, 3]
    first = (flags & 1) != 0
    stable = (flags & 2) != 0
    direct, local = tape[:, :, 4:16], tape[:, :, 16:]
    natural, code = tape[:, :, 0], tape[:, :, 1]
    if (
        (flags > 3).any()
        or (stable & ~first).any()
        or (natural < 3).any()
        or (natural > 41).any()
        or (natural % 2 == 0).any()
        or (code > 2).any()
        or (first & ((direct < 10).any(2) | (local < 10).any(2) | (natural < 5))).any()
    ):
        raise ValueError("invalid fallback or unobservable routing bit")
    warm, cold = study.routes(first, order, stable, GATE)
    caps = np.arange(9, 21, dtype=np.uint8)
    t = natural[:, :, None] // 2
    prior = np.where(t > caps, 5 * caps + 1, 5 * t + code[:, :, None])
    active = np.where(warm[:, :, None], direct, np.where(cold[:, :, None], local, prior))
    return active, dict(
        direct=int(warm.sum()), local=int(cold.sum()), prior=int((~(warm | cold)).sum())
    )


def tails(section: str, c: Row, counts: list[int], n: int) -> list[Row]:
    if section != "boundary" and c["layout"] not in ("independent", "taskwise"):
        return []
    if c["n"] not in (100, 200) or len(counts) != 4 or sum(counts) != n:
        raise ValueError("invalid directional counts")
    out = []
    for k in (2, 0):
        if k - 1 == c["target"]:
            continue
        denominator = 40 if c["n"] == 100 else (72 if k == 2 else 50)
        upper = stats.cp_upper(counts[k], n, DIRECTION)
        audit.match(upper, audit.binomial(counts[k], n, DIRECTION), "directional upper")
        out.append(
            dict(
                code=k,
                events=counts[k],
                n=n,
                denominator=denominator,
                upper=upper,
                within=upper <= 1 / denominator,
            )
        )
    return out


def guard(wins: int, losses: int, n: int) -> Row:
    r = stats.paired(wins, losses, n, POWER, iid=True)
    pair = dict(wins=wins, losses=losses, ties=n - wins - losses)
    audit.match(r, import_module("bench.low_audit")._guard(pair, n), "paired historical limit")
    return r


def endpoints(grid: list[Row], code: Any, raw: Any) -> Row:
    np = import_module("numpy")
    truth = np.array([1 + c["target"] for c in grid])
    delta = (code == truth).astype(np.int64) - (raw == truth)
    out: Row = {}
    n = len(code)
    for name in audit.ENDPOINTS:
        ids = [i for i, c in enumerate(grid) if c["stage"] + "/endpoint/" + c["shape"] == name]
        if not ids:
            raise ValueError("missing historical endpoint")
        values = delta[:, ids].sum(1)
        total, squares = int(values.sum()), int(values @ values)
        width = len(ids)
        penalty = stats.bernstein(total, squares, n, 2 * width, POWER)
        audit.match(
            penalty, audit.penalty(total, squares, n, 2 * width, POWER), "historical endpoint"
        )
        lower = (total / n - penalty) / width
        out[name] = dict(
            per_stream=width,
            sum=total,
            squares=squares,
            gap=total / (n * width),
            lower=lower,
            superior=lower > 0,
        )
    return out


def summarize(section: str, grid: list[Row], packed: Any, raw: Any, order: Any) -> Row:
    np = import_module("numpy")
    paid, code, cut = low_replay.project(packed, order)
    spend = np.take_along_axis(paid, order, axis=1).astype(np.int64)
    excess = (spend - 20).cumsum(1)
    window = excess - np.minimum(0, np.minimum.accumulate(excess, axis=1))
    if cut.any() or spend.max() > 41 or excess.max() > 0 or window.max() > 60:
        raise ArithmeticError("invalid rehearsal ledger")
    n = len(order)
    rows = []
    for i, c in enumerate(grid):
        counts = np.bincount(code[:, i], minlength=4).tolist()
        row: Row = dict(
            index=i,
            counts=counts,
            launches=int(paid[:, i].sum()),
            directions=tails(section, c, counts, n),
        )
        if section == "historical":
            target = c["target"] + 1
            ours, theirs = code[:, i] == target, raw[:, i] == target
            row["K10"] = np.bincount(raw[:, i], minlength=4).tolist()
            row["guard"] = guard(int((ours & ~theirs).sum()), int((theirs & ~ours).sum()), n)
        rows.append(row)
    return dict(
        cells=rows,
        campaigns=int(paid.size),
        launches=int(paid.sum()),
        maximum=int(paid.max()),
        prefix=int(excess.max()),
        window=int(window.max()),
        endpoints=endpoints(grid, code, raw) if section == "historical" else {},
    )


def replay(pool: ProcessPoolExecutor, section: str) -> Row:
    np = import_module("numpy")
    grid = cells(section)
    n = SIZES[section]
    key = study.seed(DOMAIN)
    jobs = [
        (section, c, study.seed(key, section, i, j), min(BATCH, n - j))
        for i, c in enumerate(grid)
        for j in range(0, n, BATCH)
    ]
    data = np.empty((len(grid), n, 28), np.uint8)
    draws, outputs = sha256(), sha256()
    for k, (part, digest) in enumerate(pool.map(batch, jobs)):
        i, j = divmod(k, (n + BATCH - 1) // BATCH)
        data[i, j * BATCH : j * BATCH + len(part)] = part
        draws.update(digest)
        outputs.update(part.tobytes())
        if (k + 1) % 250 == 0:
            print(section, k + 1, len(jobs), flush=True)
    tape = data.transpose(1, 0, 2)
    ((cols, order),) = study.chronologies(section, key, n, 1, 1, len(grid))
    if not np.array_equal(cols, np.arange(len(grid))):
        raise ValueError("changed bank structure")
    active, routes = paths(tape, order)
    result: Row = dict(
        streams=n,
        roster_sha256=ROSTERS[section],
        draws_sha256=draws.hexdigest(),
        tape_sha256=outputs.hexdigest(),
        order_sha256=sha256(order.astype("<u4").tobytes()).hexdigest(),
        routes=routes,
        routed=summarize(section, grid, active, tape[:, :, 2], order),
    )
    if section == "boundary":
        result["enabled"] = summarize(section, grid, tape[:, :, 4:16], tape[:, :, 2], order)
    return result


def overview(sections: Row) -> Row:
    counts: Row = {}
    for section in SIZES:
        for mode in ("routed", "enabled") if section == "boundary" else ("routed",):
            rows = sections[section][mode]["cells"]
            tails_ = [x for row in rows for x in row["directions"]]
            if section != "historical":
                counts[f"{section}/{mode}"] = dict(
                    n=len(tails_),
                    within=sum(x["within"] for x in tails_),
                    observed_above=sum(x["events"] * x["denominator"] > x["n"] for x in tails_),
                )
    audit.match([v["n"] for v in counts.values()], [144, 504, 32, 32], "direction families")
    hist = sections["historical"]["routed"]
    guards = [r["guard"] for r in hist["cells"]]
    limits = list(hist["endpoints"].values())
    if len(guards) != 144 or len(limits) != 12:
        raise ValueError("incomplete historical rehearsal")
    return dict(
        directions=counts,
        guards=dict(
            n=144,
            noninferior=sum(x["noninferior"] for x in guards),
            observed_at_or_below=sum(x["delta"] <= -0.01 for x in guards),
        ),
        endpoints=dict(n=12, superior=sum(x["superior"] for x in limits)),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, choices=(1, 2, 3), default=3)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--out", type=Path)
    group.add_argument("--check", type=Path)
    args = parser.parse_args()
    if args.out is not None and args.out.exists():
        parser.error("choose a new output path")
    for name, digest in PINS.items():
        if name == "v4/scalar.py":
            archived.check_scalar(ROOT / "bench" / name, digest)
        else:
            pinned(ROOT / "bench" / name, digest)
    k10.check_sources()
    control.packed()
    tables.arrays()
    if not (POWER == low_stats.POWER == low_audit.POWER and DIRECTION == low_stats.DIRECTION):
        raise ValueError("changed family allocation")
    sections: Row = {}
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for section in SIZES:
            sections[section] = replay(pool, section)
            print(section, sections[section]["tape_sha256"], flush=True)
    summary = overview(sections)
    data = (
        encode(
            dict(
                domain=DOMAIN,
                stage="development",
                qualified=False,
                live_authorized=False,
                eligible_for_ci=False,
                eligible_for_selection=False,
                variant="bellman-5",
                gate=GATE,
                settings=VARIANT._asdict(),
                sources=PINS,
                block_sha256=control.DIGEST,
                actions_sha256=tables.DIGEST,
                versions=k10.VERSIONS,
                direction_alpha=DIRECTION,
                power_alpha=POWER,
                sections=sections,
                summary=summary,
            )
        )
        + b"\n"
    )
    if args.check is not None:
        if args.check.read_bytes().replace(b"\r\n", b"\n") != data:
            raise ValueError("diagnostic replay mismatch")
    elif args.out is not None:
        with args.out.open("xb") as f:
            f.write(data)
    else:
        raise ValueError("choose --out or --check")
    print(summary, flush=True)


if __name__ == "__main__":
    main()
