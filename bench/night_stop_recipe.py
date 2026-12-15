"""Record the development search, score summaries and reproducible commands.

Use the validator environment with the repository root on the import path
and BLAS threads pinned to one. Each command writes a new file. To compare
a reproduction, direct its --out argument to an unused path and compare the
canonical JSON hash. Screens used for choices are part of development.
"""

from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path
from statistics import mean
from typing import Any

from bench.night_stop_lock import HERE, PICKS, build
from bench.tuned.archive import dump, read, write


def recipe(path: Path) -> dict[str, Any]:
    raw = read(path)
    n, m = raw["n"], raw["m"]
    params: dict[str, Any] = {"n": n, "m": m}
    if "domains" in raw:
        mod = "night_stop_seek"
        params.update(reps=raw["reps"], steps=raw["steps"])
        count = sum(int(x["tried"]) for x in raw["domains"].values())
    else:
        extra = "extra_reps" in raw
        mod = "night_stop_extend" if extra else "night_stop_fit"
        params.update(
            domain=raw["domain"],
            reps=raw["fit_reps"],
            synthetic=raw["synthetic_reps"],
            screen=raw["screen_reps"],
            budget=raw["tune"]["budget"],
            stress_budget=raw["tune"]["stress_budget"],
        )
        if extra:
            params.update(
                steps=raw["tune"]["steps"], additional=raw["stress_reps"], extra=raw["extra_reps"]
            )
        else:
            params.update(extra=raw["stress_reps"])
            # Historical CLI default was the integer 19, while an explicit
            # --budget parses as a float and changes the canonical receipt.
            if type(params["budget"]) is int and params["budget"] == 19:
                del params["budget"]
        params.update(variants=" ".join(sorted(raw["variants"])))
        count = len(raw["variants"])
    args = " ".join(f"--{k.replace('_', '-')} {v}" for k, v in params.items())
    return dict(
        file=path.name,
        canonical_sha256=sha256(dump(raw)).hexdigest(),
        trials=count,
        command=f"python -m bench.{mod} {args} --out bench/{path.name}",
    )


def report() -> dict[str, Any]:
    configs = [
        recipe(p)
        for glob in ("night_stop_stakes*.json", "night_stop_dev_*.json", "night_stop_ext_*.json")
        for p in sorted(HERE.glob(glob))
    ]
    chosen: dict[str, Any] = {}
    for (n, m), (file, variant) in PICKS.items():
        item = read(HERE / file)["variants"][variant]
        chosen[f"{n}:{m}"] = dict(
            variant=variant,
            file=file,
            screen=item["screen"],
            intermediate=item["intermediate"],
            stress=item["stress"],
        )
    rows = list(chosen.values())

    def average(stage: str, metric: str) -> float:
        return mean(float(r["screen"]["groups"][stage][metric]) for r in rows)

    # n=100 has five transfer designs. n=200 has three.
    transfer = [r for r in rows for _ in r["screen"]["unchanged"]]
    totals = dict(
        primary=average("primary", "accuracy"),
        primary_launches=average("primary", "cost"),
        challenge=average("challenge", "accuracy"),
        synthetic_off_boundary=average("synthetic", "accuracy"),
        transfer=mean(float(r["screen"]["groups"]["transfer"]["accuracy"]) for r in transfer),
        transfer_unchanged=mean(float(r["screen"]["transfer_unchanged"]) for r in transfer),
        max_504=max(float(r["screen"]["worst"]) for r in rows),
        max_432_extra_coupling=max(float(r["intermediate"]["peak"]) for r in rows),
        max_576_plus_four_boundary=max(float(r["stress"]["peak"]) for r in rows),
    )
    review = read(HERE / "night_stop_budget.json")
    totals["max_11_rechecked_100_2"] = review["maxima"][PICKS[100, 2][1]]
    return dict(
        eligible_for_ci=False,
        version="night-stop-recipe/1",
        lock=sha256(dump(build())).hexdigest(),
        scope=(
            "Old panels including transfer, parameter searches and screen seeds are development. "
            "Related task draws need not satisfy task independence. The directional capital "
            "guarantee needs the original product-law assumptions. Empirical mean launches "
            "are diagnostics, with a hard path maximum of 41. No live or production claim."
        ),
        selection=(
            "Manual after inspecting power, unchanged transfer and high-cost cells. "
            "Stake screens used a hindsight proxy at 19.05 mean launches. The 200 by 3 design "
            "retains the default stake profile. Recorded trials exclude exploratory tree "
            "fits and smoke tests. The scoring policy uses only completed prefixes."
        ),
        selected=chosen,
        screen_totals=totals,
        experiments=configs,
        steps=[
            "Use the isolated numerical validator and one BLAS thread. Run each command "
            "in experiments from the repository root with an unused output path. "
            "Compare each canonical_sha256 before learning from that receipt.",
            "python -m bench.night_stop_budget --out bench/night_stop_budget.json",
            "python -m bench.night_stop_lock --out bench/night_stop_lock.json",
            "Check the printed fingerprint against the lock field in this report.",
            "python -m bench.night_stop_verify --out bench/night_stop_verify.json",
            "python -m bench.night_stop_recipe --out bench/night_stop_recipe.json",
        ],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    result = report()
    write(parser.parse_args().out, result)
    print(result["screen_totals"])
