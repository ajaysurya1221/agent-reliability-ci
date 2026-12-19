"""Reproduce the selected 100-task fit or replay its development screen.

Use the repository's isolated validator with BLAS and OMP restricted to
one numerical thread. Run with --out NEW_LOCK.json to train. To review a
lock, pass --screen LOCK.json --out NEW_DIAGNOSTIC.json. Neither invocation
queries live systems or reads evaluation results. These archived panels and
both stream families were available for design and selection.
"""

from __future__ import annotations

import argparse
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from statistics import mean
from typing import Any

from bench import edge_stop, next_stop
from bench.centered_worlds import seed
from bench.edge_stop_draw import Sample, candidate, plan, sample
from bench.edge_stop_fit import Tuning, adjust, start
from bench.edge_stop_model import LABEL, Policy, build
from bench.edge_stop_paths import score_with
from bench.next_stop_train import draw
from bench.night_k10 import score
from bench.night_stop_train import Batch
from bench.tuned.archive import dump, write
from bench.v21_compare import Job, gate

FIT = Sample("expanded-fit-v1", 9300, 760, 980, 600)
SCREEN = Sample("expanded-screen-v1", 12500, 1660, 1900, 1220)
CHOICE = Tuning(0.35, 18.99, 18.17, 4.0, 0.000009, 0.028, 88.0, 76)


def train(b: Batch, k10: Any, q: Tuning) -> Policy:
    cuts, margin = start(b, k10)
    params = adjust(b, k10, margin, q)
    return build(candidate(), tuple(tuple(row) for row in cuts.tolist()), tuple(params.tolist()))


def lock(p: Policy, q: Tuning) -> dict[str, Any]:
    return dict(
        version=LABEL,
        eligible_for_ci=False,
        design="100:2",
        fit=FIT._asdict(),
        tuning=q._asdict(),
        digest=p.digest,
        stakes=p.exposure.profile._asdict(),
        tilt=p.exposure[1:],
        cuts=p.cuts,
        effects=p.effects,
    )


def row(j: Job, p: Policy) -> dict[str, Any]:
    np = import_module("numpy")
    empirical = j.stage in ("primary", "challenge", "transfer")
    rng = np.random.default_rng(seed(j.d, j.shape, "edge-stop/1/" + SCREEN.domain))
    correct = launches = audits = blocked = passed = 0
    k10 = prior = only_k10 = only_edge = prior_cost = 0
    for k in range(0, j.reps, 2500):
        x, y = draw(j._replace(reps=min(j.reps - k, 2500)), rng)
        x.setflags(write=False)
        y.setflags(write=False)
        outcome, checked = score_with(j.d, x, y, p, checks=1)
        audits += checked
        launches += int(outcome.launches.sum())
        passed += int((outcome.verdict == 1).sum())
        blocked += int((outcome.verdict == -1).sum())
        if j.target is not None:
            success = outcome.verdict == j.target
            correct += int(success.sum())
            if empirical:
                competitor = score(j.d, x, y, gate()).verdict == j.target
                baseline, _ = next_stop.score(j.d, x, y, checks=1)
                prior += int((baseline.verdict == j.target).sum())
                prior_cost += int(baseline.launches.sum())
                k10 += int(competitor.sum())
                only_k10 += int(np.sum(competitor & ~success))
                only_edge += int(np.sum(success & ~competitor))

    result = dict(
        stage=j.stage,
        source=j.d.cell,
        shape=j.shape,
        reps=j.reps,
        target=j.target,
        correct=correct if j.target is not None else None,
        launches=launches,
        passed=passed,
        blocked=blocked,
        audited=audits,
    )
    if empirical:
        result.update(
            k10=k10, prior=prior, prior_launches=prior_cost, only_k10=only_k10, only_edge=only_edge
        )
    return result


def summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    core = [r for r in rows if r["stage"] != "intermediate"]
    stress = [r for r in rows if r["stage"] == "stress" and r["target"] is not None]
    extra = [r for r in rows if r["stage"] == "intermediate"]
    empirical = [r for r in rows if "k10" in r]
    if (len(empirical), len(core), len(extra)) != (40, 299, 108):
        raise ArithmeticError("unexpected development grid")
    groups = {}
    for k, subset in (
        ("historical", empirical),
        ("primary", [r for r in empirical if r["stage"] == "primary"]),
        ("challenge", [r for r in empirical if r["stage"] == "challenge"]),
        ("transfer", [r for r in empirical if r["stage"] == "transfer"]),
        (
            "unchanged_transfer",
            [r for r in empirical if r["stage"] == "transfer" and r["shape"] == "identical"],
        ),
        (
            "intermittent",
            [r for r in empirical if r["shape"] in ("swap50", "swap75", "swap90", "swap95")],
        ),
    ):
        groups[k] = dict(
            cells=len(subset),
            power=mean(r["correct"] / r["reps"] for r in subset),
            k10=mean(r["k10"] / r["reps"] for r in subset),
            next_stop=mean(r["prior"] / r["reps"] for r in subset),
            cost=mean(r["launches"] / r["reps"] for r in subset),
        )
    differences = [r["correct"] - r["k10"] for r in empirical]
    return dict(
        groups=groups,
        lower_than_k10=sum(x < 0 for x in differences),
        equal_to_k10=sum(x == 0 for x in differences),
        higher_than_k10=sum(x > 0 for x in differences),
        worst_empirical_gap=min((r["correct"] - r["k10"]) / r["reps"] for r in empirical),
        peak_299=max(r["launches"] / r["reps"] for r in core),
        peak_108_extra=max(r["launches"] / r["reps"] for r in extra),
        stress_away_from_margin=mean(r["correct"] / r["reps"] for r in stress),
    )


def screen(p: Policy) -> dict[str, Any]:
    jobs = plan(SCREEN)
    rows = [row(j, p) for j in jobs]
    return dict(
        version=LABEL,
        eligible_for_ci=False,
        design="100:2",
        purpose=(
            "Paired development screen of a selected fit on reused empirical panels. "
            "No independent, simultaneous, live or deployment claim. Product-law guarantees "
            "may not hold in shared-round layouts. A mean launch budget is an empirical goal."
        ),
        development=(
            "The stable-baseline profile was adapted using paired development draws. "
            "Earlier looks, baseline-volatility shifts and multiple continuation bins, cost "
            "weights and utility weights were screened on those panels. The expanded screen "
            "also informed selection. Use the training command to reproduce the selected fit."
        ),
        fit=FIT._asdict(),
        screen=SCREEN._asdict(),
        policy=p.digest,
        prior=next_stop.policy(100, 2).digest,
        k10="night_k10.score with the installed gate, 10 pairs, historical cells only",
        summary=summary(rows),
        cells=rows,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--screen", type=Path)
    args = cli.parse_args()
    if args.screen:
        report = screen(edge_stop.load(args.screen))
        print(report["summary"])
        write(args.out, report)
    else:
        batch, reference = sample(FIT, candidate())
        model = train(batch, reference, CHOICE)
        payload = dump(lock(model, CHOICE))
        with args.out.open("xb") as file:
            file.write(payload + b"\n")
        print(sha256(payload).hexdigest())
