"""Verify the fractional paths and paired comparison for the 100/2 diagnostic."""

from __future__ import annotations

import argparse
from collections import Counter
from fractions import Fraction
from pathlib import Path
from random import Random
from typing import Any

from arci.schema import Verdict
from bench import edge_eval as engine
from bench.next_summary import unpack
from bench.night_eval import digest
from bench.night_eval_stats import Row
from bench.night_oracle import products, trial
from bench.night_summary import cell, pack
from bench.tuned.archive import read, write


def oracle(name: str, count: int = 512) -> Row:
    """Reconstruct wealth from reported pre-round actions on seeded masked paths."""
    rng = Random(9105731)
    module = engine.model(name)
    rounds = partial = 0
    decisions: Counter[str] = Counter()
    minimum = Fraction(1)
    for i in range(count):
        state = module.state(100, 2)
        floor = Fraction(state.rule.config.floor, 64) if name == "edge_predict" else Fraction(1, 2)
        if not Fraction(1, 64) <= floor <= 1 or state.wealths() != (1, 1) or state.round:
            raise ArithmeticError("invalid support or directional budget")
        capital = [Fraction(1), Fraction(1)]
        old = []
        errors = 0
        veto = False
        while not state.held and state.verdict == Verdict.INCONCLUSIVE:
            if state.round >= 20:
                raise ArithmeticError("failed to stop")
            before = state.forecast(0), state.forecast(1)
            masked, complete = trial(rng, 100, 2, i)
            if i % 31 == 30 and state.round == 0:
                masked[:10] = [(None, None)] * 10
            if i % 31 == 29 and state.round < 2:
                masked = complete = [(0, 0)] * 100
            if before != (state.forecast(0), state.forecast(1)):
                raise ArithmeticError("changed forecasts")
            for side, bet in enumerate(before):
                realized, latent, low = products(bet, masked, complete, 2, side, floor)
                if not 0 < realized <= latent:
                    raise ArithmeticError("optimistic imputation")
                minimum = min(minimum, low)
                capital[side] *= realized
            missing = sum(x is None for pair in masked for x in pair)
            partial += missing > 0
            errors += missing
            veto |= missing > 10
            old.append(sum(a == 1 for a, _ in masked))
            t = len(old)
            if t >= 4:
                k = t // 2
                veto |= abs(Fraction(sum(old[:k]), k) - Fraction(sum(old[k:]), t - k)) >= 20
            passed, blocked = (w >= 40 for w in capital)
            expected = Verdict.INCONCLUSIVE
            if not (passed and blocked):
                if blocked:
                    expected = Verdict.BLOCK
                elif errors > 10 * t:
                    expected = Verdict.ERROR
                elif passed and not veto:
                    expected = Verdict.PASS
            returned = state.step_pairs(masked)
            if (
                state.round != t
                or returned != expected
                or state.verdict != expected
                or state.wealths() != tuple(capital)
                or bool(state.flags) != veto
                or state.crossings != (passed, blocked)
                or (
                    expected == Verdict.INCONCLUSIVE
                    and (t == 20 or passed or blocked)
                    and not state.held
                )
            ):
                raise ArithmeticError("incorrect wealth or terminal state")
            rounds += 1
        decisions[state.verdict.name] += 1
    return dict(
        policy=module.policy(100, 2).digest,
        paths=count,
        updates=rounds,
        partial=partial,
        minimum_factor=str(minimum),
        verdicts=dict(decisions),
    )


def diagnostic(dev: Row, scored: Row) -> Row:
    chosen = engine.selection(dev)
    p = scored["protocol"]
    if (
        p["mode"] != "scored"
        or digest(p["choice"]) != digest(chosen)
        or dev["protocol"]["sources"] != p["sources"]
        or dev["protocol"]["panels"] != p["panels"]
        or dev["seed"] == scored["seed"]
    ):
        raise ValueError("broken choice or stream identity")
    engine.verify_report(scored)
    name = chosen["pick"]
    panels = [r for r in scored["rows"] if r["layout"] == "whole_round_bootstrap"]
    guards = {}
    for m in ("K10", "v7", "v7_20"):
        paired = {cell(r): r["paired"][name][m] for r in panels}
        guards[m] = dict(
            passed=sum(v["noninferior"] for v in paired.values()),
            observed_below_guard=sum(v["delta"] < -0.01 for v in paired.values()),
            misses=[
                dict(cell=k, gap=v["delta"], lower=v["lower"])
                for k, v in paired.items()
                if not v["noninferior"]
            ],
        )
    result: dict[str, Any] = {}
    for k in (
        "primary",
        "transfer",
        "challenge",
        "transfer/endpoint/identical",
        "challenge/intermittent",
        "challenge/endpoint/swap50",
        "challenge/endpoint/swap95",
        "synthetic",
    ):
        g = scored["breakdown"][k]
        result[k] = dict(
            accuracy={m: x["accuracy"] for m, x in g["metrics"].items()},
            mean=g["metrics"][name]["mean"],
            gap=g["paired"][name]["K10"]["delta"],
            lower=g["paired"][name]["K10"]["lower"],
        )
    return dict(
        scope=p["scope"],
        eligible_for_ci=False,
        registration=scored["registration"],
        report=scored["report_sha256"],
        selection=chosen,
        draws=scored["draws"],
        overview=scored["overview"][name],
        panel_guards=guards,
        groups=result,
    )


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--pack", type=Path, nargs=2)
    cli.add_argument("--oracle", type=Path)
    cli.add_argument("--replay", type=Path)
    cli.add_argument("--jobs", type=int, choices=range(1, 9), default=1)
    args = cli.parse_args()
    if args.oracle:
        checks = {name: oracle(name) for name in engine.NEW}
        write(args.oracle, checks)
        print("Checked", sum(v["updates"] for v in checks.values()), "exact updates")
        return
    pair = tuple(engine.HERE / f"edge_{phase}.json.gz" for phase in ("dev", "scored"))
    target = engine.HERE / "edge_results.json"
    dev, scored = (unpack(path) for path in args.pack or pair)
    card = diagnostic(dev, scored)
    if args.replay:
        for phase, doc in (("dev", dev), ("scored", scored)):
            pin = {k: doc[k] for k in ("protocol", "registration")}
            rebuilt = engine.execute(
                pin, doc["seed"], args.replay / phase, args.jobs, dev if phase == "scored" else None
            )
            if digest(rebuilt) != digest(doc):
                raise ValueError("full replay differs")
    if args.pack:
        if any(p.exists() for p in (*pair, target)):
            raise ValueError("refusing to replace evidence")
        for path, doc in zip(pair, (dev, scored), strict=True):
            pack(path, doc)
        write(target, card)
    if digest(card) != digest(read(target)):
        raise ValueError("different summary")
    print("Verified", card["report"])


if __name__ == "__main__":
    main()
