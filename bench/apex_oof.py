"""The frozen out-of-family suite apex-oof/1 of bench/APEX_PROTOCOL.md. Research only.

    python -B -m bench.apex_oof register --round R
    python -B -m bench.apex_oof run --randomness HEX --checkpoints DIR --jobs 4
    python -B -m bench.apex_oof check
    python -B -m bench.apex_oof report

Synthetic task populations only. The selected map, the previous policy and K10 score the
same draws. The suite is secondary evidence and never enters selection. The seed comes
from a registration exactly as in bench.apex_eval, and nothing runs without one. With
--smoke the same code draws from apex-tuning/3/oof-smoke with small counts.

The protocol fixes the populations, the seven families and 20,000 campaigns per cell.
It leaves these points open, and they are fixed here before any draw.

- Tasks are ordered as the protocol lists them: always-pass, never-pass, then the rest.
  "The first" tasks of a kind are the first in that order.
- The population mean used for the loss curve is the mean of the listed probabilities.
- One PCG64 stream per cell, seeded by SHA-256 of [domain, seed, cell key]. A batch draws
  the baseline arm, the candidate arm, the intermittent choice and flips, the loss curve,
  the shared rounds and the missing outcomes, in that order.
- A missing outcome reaches the policies as None, which they complete in the way least
  favourable to each bet. It reaches K10 as an attempt with an infrastructure error, the
  comparator's own category, through the adapter of the earlier comparisons with its 5%
  health requirement. An unhealthy comparator result counts as no decision. These cells
  run the exact scalar states campaign by campaign.
- In a shared round both arms are thinned after the loss curve, so the mean loss of that
  family is slightly below the nominal loss. Correctness follows the nominal loss.
- At a mean loss equal to the margin neither direction is correct. Both are errors.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from functools import cache, partial
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from statistics import fmean
from typing import Any

from arci.schema import Verdict
from bench import apex_eval as ev
from bench import apex_eval_paths as paths
from bench import next_eval, next_eval_paths
from bench import night_eval as run
from bench import night_eval_cells as core
from bench import night_eval_stats as stats
from bench.centered_worlds import Result
from bench.night_eval_stats import Row
from bench.sparse_arrays import Design
from bench.tuned.archive import dump, read, write
from bench.tuned.worlds import Round, Sample, Scenario
from bench.v21_compare import gate

VERSION = "apex-oof/1"
ROOTS = (*ev.ROOTS, "bench/apex_oof.py")
DOMAIN = "apex-oof/1"
SMOKE = "apex-tuning/3/oof-smoke"
REPS = 20_000
ROUNDS = 20
BATCH = 1000
FAMILIES = (
    "loss_curve",
    "concentrated",
    "swap_size",
    "unbalanced",
    "intermittent",
    "missing",
    "shared",
)
THINNED = ("loss_curve", "swap_size", "intermittent", "missing", "shared")
LEGS = (paths.K10, paths.BASE, paths.FINAL)
PAIRS = ((paths.BASE, paths.K10), (paths.FINAL, paths.K10), (paths.FINAL, paths.BASE))
FLIP = 0.75
MISSING = Fraction(1, 50)
SHOCK = (0.2, 0.1)
CODES = {Verdict.PASS: 1, Verdict.BLOCK: -1, Verdict.INCONCLUSIVE: 0}
SHARES = {
    "D": ((Fraction(4, 5), 0.9969), (Fraction(1, 5), 0.0)),
    "B": ((Fraction(4, 5), 1.0), (Fraction(4, 25), 0.0), (Fraction(1, 25), 1 / 2)),
    "A": ((Fraction(7, 10), 1.0), (Fraction(3, 20), 0.0), (Fraction(3, 20), 2 / 3)),
}


@cache
def population(name: str, n: int) -> tuple[float, ...]:
    """Baseline pass probabilities in task order."""
    if n not in (100, 200):
        raise ValueError("requires 100 or 200 tasks")
    if name == "C":
        beta = import_module("scipy.stats").beta
        return tuple(float(beta.ppf((i - 0.5) / n, 0.4, 0.1)) for i in range(1, n + 1))
    out: list[float] = []
    for share, rate in SHARES[name]:
        count = share * n
        if count.denominator != 1:
            raise ValueError("population does not divide the tasks")
        out.extend([rate] * int(count))
    return tuple(out)


def cells(reps: int = REPS) -> list[Row]:
    """Every cell of the suite in a fixed order. Loss is in quarters of the margin."""
    if type(reps) is not int or reps < 2:
        raise ValueError("at least two campaigns per cell")
    out: list[Row] = []

    def add(family: str, pop: str, n: int, m: int, quarters: int, **detail: int) -> None:
        tail = "/".join(f"{k}{v}" for k, v in sorted(detail.items()))
        out.append(
            dict(
                family=family,
                population=pop,
                n=n,
                m=m,
                quarters=quarters,
                **detail,
                target=1 if quarters < 4 else -1 if quarters > 4 else None,
                reps=reps,
                key="/".join(str(v) for v in (family, pop, n, m, quarters, tail) if v != ""),
            )
        )

    for n, m in next_eval.DESIGNS:
        unit = Fraction(m * n, 100)
        swap = int(2 * unit)
        for pop in ("D", "B", "A", "C"):
            for quarters in (0, 1, 2, 3, 4, 5, 6, 8):
                add("loss_curve", pop, n, m, quarters)
        for pop in ("A", "B"):
            for quarters in (2, 6, 8):
                lost = unit * quarters / 4
                if lost.denominator == 1:
                    add("concentrated", pop, n, m, quarters, lose=int(lost))
            for pairs in (swap // 2, 2 * swap):
                for quarters in (2, 5):
                    add("swap_size", pop, n, m, quarters, swap=pairs)
            for factor in (2, 3):
                add(
                    "unbalanced",
                    pop,
                    n,
                    m,
                    4 * (factor - 1),
                    gain=int(unit),
                    lose=factor * int(unit),
                )
            add("intermittent", pop, n, m, 2, swap=swap)
            for family in ("missing", "shared"):
                for quarters in (2, 6):
                    add(family, pop, n, m, quarters)
    if len({r["key"] for r in out}) != len(out) or Counter(r["family"] for r in out) != {
        "loss_curve": 128,
        "concentrated": 20,
        "swap_size": 32,
        "unbalanced": 16,
        "intermittent": 8,
        "missing": 16,
        "shared": 16,
    }:
        raise ValueError("unexpected suite")
    return out


def stream(spec: Row, domain: str, seed: str) -> int:
    if domain not in (DOMAIN, SMOKE):
        raise ValueError("unknown stream domain")
    return int.from_bytes(sha256(dump([domain, seed, spec["key"]])).digest(), "big")


def draw(spec: Row, rng: Any, size: int) -> tuple[Any, Any, Any, Any]:
    """Both arms [campaign, round, task] and, for the missing family, both masks."""
    np = import_module("numpy")
    n, family = spec["n"], spec["family"]
    base = np.asarray(population(spec["population"], n), dtype=np.float64)
    theta = Fraction(spec["quarters"] * spec["m"], 400)
    rate = base.copy()
    always, never = np.flatnonzero(base == 1.0), np.flatnonzero(base == 0.0)
    lose, gain = spec.get("lose", 0), spec.get("gain", 0)
    if family == "swap_size":
        lose = gain = spec["swap"]
    if lose > len(always) or gain > len(never):
        raise ValueError("too few stable tasks")
    rate[always[:lose]] = 0.0
    rate[never[:gain]] = 1.0
    shape = (size, ROUNDS, n)
    old = rng.random(shape) < base
    new = rng.random(shape) < rate
    if family == "intermittent":
        k = spec["swap"]
        if k > min(len(always), len(never)):
            raise ValueError("too few stable tasks")
        row = np.arange(size)[:, None, None]
        step = np.arange(ROUNDS)[None, :, None]
        for group, value in ((always, False), (never, True)):
            chosen = group[np.argsort(rng.random((size, len(group))), axis=1)[:, :k]]
            flips = rng.random((size, ROUNDS, k)) < FLIP
            index = (row, step, chosen[:, None, :])
            new[index] = np.where(flips, value, new[index])
    if family in THINNED and theta:
        new &= rng.random(shape) >= float(theta) / float(base.mean())
    if family == "shared":
        shock = rng.random((size, ROUNDS, 1)) < SHOCK[0]
        old &= ~(shock & (rng.random(shape) < SHOCK[1]))
        new &= ~(shock & (rng.random(shape) < SHOCK[1]))
    if family != "missing":
        return old, new, None, None
    return old, new, rng.random(shape) < float(MISSING), rng.random(shape) < float(MISSING)


def walk(
    name: str, d: Design, old: Any, new: Any, lost_old: Any, lost_new: Any
) -> tuple[int, int, bool]:
    """One campaign with missing outcomes through a candidate's exact scalar state.

    The state reports an error when more than 5% of all arm outcomes so far are missing.
    That is no decision. It is counted, and the launches spent until then are charged.
    """
    state = paths.stop().state(d.tasks, d.points, name)
    for a, b, x, y in zip(
        old.tolist(), new.tolist(), lost_old.tolist(), lost_new.tolist(), strict=True
    ):
        state.step_pairs(
            [
                (None if p else int(u), None if q else int(v))
                for u, v, p, q in zip(a, b, x, y, strict=True)
            ]
        )
        if state.held or state.verdict != Verdict.INCONCLUSIVE:
            return CODES.get(state.verdict, 0), 1 + 2 * state.round, state.verdict not in CODES
    raise ArithmeticError("scalar path exceeded horizon")


def comparator(d: Design, old: Any, new: Any, lost_old: Any, lost_new: Any) -> tuple[int, bool]:
    """K10 on ten rounds with missing outcomes as infrastructure errors."""

    def bits(values: Any, lost: Any) -> str:
        return "".join(
            "?" if x else "1" if v else "0"
            for v, x in zip(values.tolist(), lost.tolist(), strict=True)
        )

    rounds = tuple(
        Round(bits(a, x), bits(b, y))
        for a, b, x, y in zip(old[:10], new[:10], lost_old[:10], lost_new[:10], strict=True)
    )
    scenario = Scenario("primary", d.tasks, d.margin, Fraction(0), errors=MISSING)
    verdict = _gate().evaluate(scenario, Sample(rounds, ()))["fresh"][0]
    return {"PASS": 1, "BLOCK": -1}.get(verdict, 0), verdict == "ERROR"


@cache
def _gate() -> Any:
    return gate()


def score(
    spec: Row, d: Design, names: tuple[str, ...], arms: tuple[Any, Any, Any, Any]
) -> tuple[dict[str, Result], Counter[str]]:
    """K10 and every named candidate on one batch, with the usual audits."""
    np = import_module("numpy")
    old, new, lost_old, lost_new = arms
    size = len(old)
    checks: Counter[str] = Counter()
    if lost_old is None:
        answers, found = next_eval_paths.score(d, old, new, (paths.K10,), False)
        checks.update(found)
        for name, (answer, count) in paths.stop().score_many(d, old, new, names, checks=1).items():
            core.check_result(name, answer, size)
            if not 1 <= count <= size or paths.replay(name, d, old[-1], new[-1]) != (
                answer.verdict[-1],
                answer.launches[-1],
            ):
                raise ArithmeticError(f"{name} scalar audit failed")
            answers[name] = answer
            checks[name] += int(count)
        return answers, checks
    verdicts = {k: np.zeros(size, dtype=np.int8) for k in (paths.K10, *names)}
    launches = {k: np.full(size, 20, dtype=np.int16) for k in (paths.K10, *names)}
    for i in range(size):
        one = (old[i], new[i], lost_old[i], lost_new[i])
        verdicts[paths.K10][i], unhealthy = comparator(d, *one)
        checks["K10_unhealthy"] += int(unhealthy)
        for name in names:
            verdicts[name][i], launches[name][i], errored = walk(name, d, *one)
            checks["policy_errors"] += int(errored)
    checks.update({paths.K10: 1, "K10_full": 0, **dict.fromkeys(names, size)})
    return {k: Result(verdicts[k], launches[k]) for k in verdicts}, checks


def cell(spec: Row, *, domain: str, seed: str, selected: dict[str, str]) -> Row:
    np = import_module("numpy")
    d = Design("oof-" + spec["population"], spec["n"], spec["m"])
    chosen = selected[f"{d.tasks}:{d.points}"]
    names = (paths.BASE,) if chosen == paths.BASE else (paths.BASE, chosen)
    rng = np.random.Generator(np.random.PCG64(stream(spec, domain, seed)))
    totals = {k: np.zeros(3, dtype=np.int64) for k in LEGS}
    costs = {k: np.zeros(stats.HIST_SIZE, dtype=np.int64) for k in LEGS}
    joint = {p: np.zeros(9, dtype=np.int64) for p in PAIRS}
    draws = sha256()
    checks: Counter[str] = Counter()
    losses = 0
    for offset in range(0, spec["reps"], BATCH):
        size = min(BATCH, spec["reps"] - offset)
        arms = draw(spec, rng, size)
        packed = arms[0] | (arms[1].astype(np.uint8) << 1)
        if arms[2] is not None:
            packed |= (arms[2].astype(np.uint8) << 2) | (arms[3].astype(np.uint8) << 3)
        draws.update(np.ascontiguousarray(packed))
        losses += int(arms[0].sum()) - int(arms[1].sum())
        answers, found = score(spec, d, names, arms)
        checks.update({k: v for k, v in found.items() if k not in names or k == paths.BASE})
        answers[paths.FINAL] = answers[chosen]
        checks[paths.FINAL] += found[chosen]
        for k in LEGS:
            verdict, launches = answers[k]
            totals[k] += np.bincount(verdict + 1, minlength=3)
            costs[k] += np.bincount(launches.astype(np.int64), minlength=stats.HIST_SIZE)
        for c, k in PAIRS:
            code = 3 * (answers[c].verdict + 1) + answers[k].verdict + 1
            joint[c, k] += np.bincount(code, minlength=9)
    tables: Row = {}
    for (c, k), table in joint.items():
        tables.setdefault(c, {})[k] = table.tolist()
    return dict(
        **spec,
        draw_sha256=draws.hexdigest(),
        observed_loss=losses / (spec["reps"] * ROUNDS * spec["n"]),
        scalar_checks=dict(checks),
        methods={
            k: dict(zip(stats.ORDER, t.tolist(), strict=True), launch_hist=costs[k].tolist())
            for k, t in totals.items()
        },
        joint=tables,
    )


def validate(row: Row, spec: Row, p: Row) -> None:
    keys = {*spec, "draw_sha256", "observed_loss", "scalar_checks", "methods", "joint"}
    if set(row) != keys or any(row[k] != v for k, v in spec.items()):
        raise ValueError("cell mismatch")
    if set(row["methods"]) != set(LEGS) or {
        (c, k) for c, table in row["joint"].items() for k in table
    } != set(PAIRS):
        raise ValueError("missing or unexpected leg or contrast")
    lossy = {"K10_unhealthy", "policy_errors"} if spec["family"] == "missing" else set()
    expected = {*LEGS, "K10_full"} | lossy
    audits = row["scalar_checks"]
    if (
        not run.valid_seed(row["draw_sha256"])
        or type(row["observed_loss"]) is not float
        or set(audits) != expected
        or any(type(v) is not int or v < 0 for v in audits.values())
        or min(audits[k] for k in LEGS) < 1
        or any(audits[k] > 2 * row["reps"] for k in lossy)
    ):
        raise ValueError("missing or invalid audits")
    one: Row = dict(row, layout="independent", scalar_checks=audits | {"K10_full": 0})
    for c, k in PAIRS:
        seen = paths.view(one, c, k)
        stats.validate(seen, tuple(seen["methods"]), (ev.PRIOR,))


def arguments(round_: int, choice: Row, *, smoke: bool, reps: int, source: str = ev.SOURCE) -> Row:
    if type(round_) is not int or round_ < 0 or (not smoke and reps != REPS):
        raise ValueError("the suite has 20,000 campaigns per cell and a named round")
    return dict(
        smoke=smoke,
        round=round_,
        source=source,
        reps=reps,
        choice=dict(
            sha256=ev.digest(choice), selected=choice["selected"], digests=choice["digests"]
        ),
    )


def protocol(args: Row) -> Row:
    locked = ev.candidates()
    selected = args["choice"]["selected"]
    if set(selected) != set(ev.DESIGN_KEYS) or any(
        v not in locked[k]["names"] or args["choice"]["digests"][k] != locked[k]["digests"][v]
        for k, v in selected.items()
    ):
        raise ValueError("unrecognized design or unregistered candidate")
    return dict(
        version=VERSION,
        domain=SMOKE if args["smoke"] else DOMAIN,
        evidence=not args["smoke"],
        arguments=args,
        cells=cells(args["reps"]),
        batch=BATCH,
        rounds=ROUNDS,
        legs=list(LEGS),
        selected=selected,
        populations={k: ev.digest([population(k, n) for n in (100, 200)]) for k in "DBAC"},
        lock=paths.stop().LOCK_SHA256,
        candidates=locked,
        runtime=ev.runtime(),
        roots=list(ROOTS),
        sources=ev.inputs(ROOTS),
        eligible_for_ci=False,
        scope=(
            "Synthetic populations outside the benchmark family. Secondary evidence that "
            "never enters selection. No pooled headline across families."
        ),
        randomness=dict(source=args["source"], round=args["round"], rule=ev.SEED_RULE),
        streams="PCG64 seeded by SHA-256 of [domain, seed, cell key]",
    )


def verify(doc: Row) -> Row:
    if set(doc) != {"protocol", "registration"} or doc["registration"] != ev.digest(
        doc["protocol"]
    ):
        raise ValueError("registration digest does not verify")
    if ev.digest(protocol(doc["protocol"]["arguments"])) != doc["registration"]:
        raise ValueError("changed registration or inputs")
    return doc["protocol"]


def finish(doc: Row, randomness: str, rows: list[Row]) -> Row:
    p = doc["protocol"]
    if len(rows) != len(p["cells"]) or len({r["draw_sha256"] for r in rows}) != len(rows):
        raise ValueError("incomplete or duplicate suite")
    for row, spec in zip(rows, p["cells"], strict=True):
        validate(row, spec, p)
    out = dict(
        **doc,
        round=p["randomness"]["round"],
        randomness=randomness,
        seed=ev.derive(doc["registration"], randomness),
        eligible_for_ci=False,
        evidence=p["evidence"],
        draws=sum(r["reps"] for r in rows),
        rows=rows,
    )
    return dict(**out, pack_sha256=ev.digest(out))


def check(report: Row) -> Row:
    doc = {k: report[k] for k in ("protocol", "registration")}
    p = verify(doc)
    if ev.digest(finish(doc, report["randomness"], report["rows"])) != ev.digest(report):
        raise ValueError("pack differs from its digest or its registration")
    return p


def execute(
    doc: Row, randomness: str, directory: Path, jobs: int = 4, minutes: int | None = None
) -> Row:
    p = verify(doc)
    seed = ev.derive(doc["registration"], randomness)
    # Workers import this module by name, also when it was started as a script.
    worker: Any = import_module("bench.apex_oof").cell
    work = partial(worker, domain=p["domain"], seed=seed, selected=p["selected"])
    rows = ev.drive(doc, seed, directory, work, jobs, minutes, validate)
    verify(doc)
    return finish(doc, randomness, rows)


def rates(r: Row, leg: str) -> Row:
    n = r["reps"]
    raw = r["methods"][leg]
    out: Row = dict(
        mean_launches=sum(i * c for i, c in enumerate(raw["launch_hist"])) / n,
        above20=sum(raw["launch_hist"][21:]) / n,
    )
    if r["target"] is None:
        return out | dict(false_pass=raw["PASS"] / n, false_block=raw["BLOCK"] / n)
    right = stats.ORDER[r["target"] + 1]
    wrong = stats.ORDER[1 - r["target"]]
    return out | dict(correct=raw[right] / n, wrong=raw[wrong] / n)


def report(doc: Row) -> Row:
    """Per family and leg, every cell with equal weight. No pooled headline."""
    check(doc)
    families: Row = {}
    for family in FAMILIES:
        rows = [r for r in doc["rows"] if r["family"] == family]
        power = [r for r in rows if r["target"] is not None]
        edge = [r for r in rows if r["target"] is None]
        entry: Row = dict(cells=len(rows), alternatives=len(power), boundaries=len(edge), legs={})
        for leg in LEGS:
            found = [rates(r, leg) for r in rows]
            line: Row = dict(
                mean_launches=fmean(v["mean_launches"] for v in found),
                peak_mean_launches=max(v["mean_launches"] for v in found),
                above20=fmean(v["above20"] for v in found),
            )
            if power:
                line.update(
                    correct=fmean(rates(r, leg)["correct"] for r in power),
                    wrong=fmean(rates(r, leg)["wrong"] for r in power),
                    worst_wrong=max(rates(r, leg)["wrong"] for r in power),
                )
            if edge:
                line.update(
                    false_pass=fmean(rates(r, leg)["false_pass"] for r in edge),
                    false_block=fmean(rates(r, leg)["false_block"] for r in edge),
                    worst_false_pass=max(rates(r, leg)["false_pass"] for r in edge),
                    worst_false_block=max(rates(r, leg)["false_block"] for r in edge),
                )
            entry["legs"][leg] = line
        if power:
            for a, b in PAIRS:
                entry[f"{a}_minus_{b}"] = entry["legs"][a]["correct"] - entry["legs"][b]["correct"]
        if family == "missing":
            entry["no_decision"] = dict(
                K10_unhealthy=sum(r["scalar_checks"]["K10_unhealthy"] for r in rows),
                policy_errors=sum(r["scalar_checks"]["policy_errors"] for r in rows),
            )
        families[family] = entry
    known = [v for v in families.values() if v["alternatives"]]
    return dict(
        eligible_for_ci=False,
        evidence=doc["evidence"],
        pack=doc["pack_sha256"],
        registration=doc["registration"],
        domain=doc["protocol"]["domain"],
        selected=doc["protocol"]["selected"],
        draws=doc["draws"],
        families=families,
        equal_family_weight={
            leg: dict(
                correct=fmean(v["legs"][leg]["correct"] for v in known),
                mean_launches=fmean(v["legs"][leg]["mean_launches"] for v in families.values()),
            )
            for leg in LEGS
        },
        cells=[
            dict(key=r["key"], target=r["target"], observed_loss=r["observed_loss"])
            | {leg: rates(r, leg) for leg in LEGS}
            for r in doc["rows"]
        ],
    )


def main(argv: Sequence[str] | None = None) -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("register", "run", "check", "report"))
    cli.add_argument("--dir", type=Path, default=ev.HERE)
    cli.add_argument("--smoke", action="store_true")
    cli.add_argument("--trial", choices=paths.TRIALS)
    cli.add_argument("--reps", type=int)
    cli.add_argument("--round", type=int)
    cli.add_argument("--randomness")
    cli.add_argument("--checkpoints", type=Path)
    cli.add_argument("--jobs", type=int, choices=range(1, 9))
    cli.add_argument("--minutes", type=int)
    a = cli.parse_args(argv)
    name = "apex_oof_smoke" if a.smoke else "apex_oof"
    lock, out = a.dir / (name + "_registration.json"), a.dir / (name + ".json.gz")
    try:
        if a.action == "register":
            if (
                a.round is None
                or a.smoke != (a.trial is not None)
                or a.smoke != (a.reps is not None)
            ):
                cli.error("register with --round, and with --trial and --reps exactly for --smoke")
            _, choice = ev.gather(a.trial or "scored", "scored", a.dir)
            if choice is None or (not a.smoke and not choice["evidence"]):
                raise ValueError("expected the registered choice")
            args = arguments(a.round, choice, smoke=a.smoke, reps=a.reps or REPS)
            p = protocol(args)
            write(lock, dict(protocol=p, registration=ev.digest(p)))
            print("Registered", ev.digest(p), "with", len(p["cells"]), "cells")
        elif a.action == "run":
            if not a.randomness or a.checkpoints is None or out.exists():
                cli.error("supply --randomness and --checkpoints for a pack that does not exist")
            try:
                pack = execute(read(lock), a.randomness, a.checkpoints, a.jobs or 4, a.minutes)
            except TimeoutError:
                print("Paused. Resume with identical inputs.")
                return ev.EXIT_PAUSED
            ev.pack(out, pack)
            print("Packed", pack["pack_sha256"], "with", pack["draws"], "campaigns")
        elif a.action == "check":
            stored = ev.unpack(out)
            check(stored)
            print("Verified", stored["pack_sha256"])
        else:
            write(a.dir / (name + "_results.json"), report(ev.unpack(out)))
    except (KeyError, ValueError, TypeError, ArithmeticError, ImportError, OSError) as exc:
        print(f"Refused. {exc}", file=sys.stderr)
        return ev.EXIT_REFUSED
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
