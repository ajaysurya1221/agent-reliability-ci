"""Reproduce the public tables from pinned data. Defaults to a read-only comparison."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from collections import Counter
from math import comb
from statistics import mean, median
from typing import Any

from .permutations import DRAWS, FAMILIES, SEED, adjust, diagnostics
from .records import HERE, K, N, Submission, cost_summary, load
from .replay import (
    MARGINS,
    POLICIES,
    SCREEN,
    aa_record,
    aa_summary,
    counts,
    eligibility,
    exact_tail,
    frequencies,
    pair_rows,
    pair_summary,
    replay,
)


def describe(s: Submission, tests: dict[str, Any]) -> dict[str, Any]:
    cols = list(zip(*s.rows, strict=True))
    k, e = s.n_pass, s.n_error
    available = sum(comb(K - error, 2) for error in e)
    return {
        "id": s.id,
        "name": s.name,
        "passes": sum(k),
        "errors": sum(e),
        "timeouts": sum(t.timeout for t in s.trials),
        "jobs": len({t.job for t in s.trials}),
        "extra_trials": s.extra_trials,
        "round_passes": [sum(t.passed for t in col) for col in cols],
        "round_errors": [sum(t.error for t in col) for col in cols],
        "round_timeouts": [sum(t.timeout for t in col) for col in cols],
        "n_pass": k,
        "n_error": e,
        "discordance": sum(p * (K - p) for p in k) / (N * comb(K, 2)),
        "graded_discordance": sum(p * (K - err - p) for p, err in zip(k, e, strict=True))
        / available,
        "graded_pair_count": available,
        "checksum_signature": s.signature,
        "cost": cost_summary(s.trials),
        "tests": tests,
        "aa": aa_record(s),
    }


def summarize_tests(items: list[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for family in FAMILIES:
        tests = [s["tests"][family] for s in items if s["tests"][family] is not None]
        out[family] = {
            "n": len(tests),
            "nominal": sum(t["p"] < 0.05 for t in tests),
            "holm": sum(t["holm"] <= 0.05 for t in tests),
            "global_holm": sum(t["global_holm"] <= 0.05 for t in tests),
        }
    return out


def structure(items: list[dict[str, Any]]) -> dict[str, Any]:
    hist = Counter(k for s in items for k in s["n_pass"])
    return {
        "n": len(items),
        "pass_count_histogram": [hist[i] for i in range(K + 1)],
        "mixed_raw": sum(hist[i] for i in range(1, K)),
        "mixed_graded": sum(
            0 < k < K - e for s in items for k, e in zip(s["n_pass"], s["n_error"], strict=True)
        ),
        "median_discordance": median(s["discordance"] for s in items),
        "median_graded_discordance": median(s["graded_discordance"] for s in items),
        "errors_by_round": [sum(s["round_errors"][j] for s in items) for j in range(K)],
        "mean_graded_rates": [
            mean(s["round_passes"][j] / (N - s["round_errors"][j]) for s in items) for j in range(K)
        ],
    }


def forge(tasks: list[str], subs: list[Submission]) -> dict[str, Any]:
    old, new = [
        next(s for s in subs if s.name == "Forge__" + label) for label in ("Opus-4.6", "GPT-5.4")
    ]
    for s, filename in ((old, "forge-opus-4.6"), (new, "forge-gpt-5.4")):
        path = HERE.parents[1] / "examples/terminal_bench" / (filename + ".jsonl")
        lines = [json.loads(x) for x in path.read_text("utf8").splitlines()]
        reference = {(r["task_id"], r["round"]): r["outcome"] for r in lines}
        trial_map = {
            (tasks[j], i + 1): trial.outcome
            for j, row in enumerate(s.rows)
            for i, trial in enumerate(row)
        }
        if len(lines) != K * N or reference != trial_map:
            raise ValueError("Forge example outcomes differ from extraction")
    return {
        "baseline_id": old.id,
        "candidate_id": new.id,
        "fixture_trials_checked": 2 * N * K,
        "fixture": replay(counts(old, new), "10pt")["default_tolerance"]._asdict(),
        "differ": exact_tail(old.n_pass, new.n_pass, True),
        "l1": exact_tail(old.n_pass, new.n_pass, False),
    }


def sensitivities(items: list[dict[str, Any]], pairs: list[dict[str, Any]]) -> dict[str, Any]:
    signatures = Counter(s["checksum_signature"] for s in items)
    common = signatures.most_common(1)[0][0]
    out: dict[str, Any] = {}
    for name, group in [
        ("exactly_five", [s for s in items if not s["extra_trials"]]),
        ("common_checksum", [s for s in items if s["checksum_signature"] == common]),
        ("complete_cost", [s for s in items if s["cost"]["reported"] == N * K]),
        ("single_job", [s for s in items if s["jobs"] == 1]),
    ]:
        ids = {s["id"] for s in group}
        subset = [r for r in pairs if r["baseline_id"] in ids and r["candidate_id"] in ids]
        out[name] = {
            "n": len(ids),
            "structure": structure(group),
            "pairs": len(subset),
            "default_10pt": frequencies(r["10pt_default_tolerance"] for r in subset),
            "adversarial_10pt": frequencies(r["10pt_adversarial"] for r in subset),
            "aa": aa_summary(group),
            "tests_primary_adjustments": summarize_tests(group),
        }
    for label, same in (("same_checksum", True), ("different_checksum", False)):
        subset = [r for r in pairs if bool(r["same_checksum"]) == same]
        out[label] = {
            "pairs": len(subset),
            "default_10pt": frequencies(r["10pt_default_tolerance"] for r in subset),
        }
    return out


def as_json(value: object) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("utf8")


def build() -> dict[str, bytes]:
    tasks, subs, source = load()
    draws = {s.id: diagnostics(s) for s in subs}
    tests = adjust(draws)
    items = [describe(s, tests[s.id]) for s in subs]
    pairs = pair_rows(subs)
    file = io.StringIO()
    writer = csv.DictWriter(file, fieldnames=list(pairs[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(pairs)
    files = {"pairs.csv": file.getvalue().encode("utf8"), "draws.json": as_json(draws)}
    results = {
        "schema": 1,
        "source": source,
        "tasks": tasks,
        "submissions": items,
        "structure": structure(items),
        "pairs": pair_summary(pairs),
        "aa": aa_summary(items),
        "tests": summarize_tests(items),
        "permutations": DRAWS,
        "seed": SEED,
        "forge": forge(tasks, subs),
        "sensitivity": sensitivities(items, pairs),
        "eligibility": {
            str(cap): {
                label: {p: eligibility(label, cap, p == "adversarial") for p in POLICIES}
                for label in (*MARGINS, SCREEN)
            }
            for cap in (2, K)
        },
        "aa_iid_zero_upper95": 1 - 0.05 ** (1 / len(subs)),
        "qualified": False,
        "live_authorized": False,
        "eligible_for_ci": False,
        "scope": "Exploratory, post-hoc replay of recorded trials. No prospective error guarantee.",
        "sha256": {k: hashlib.sha256(v).hexdigest() for k, v in files.items()},
    }
    return {**files, "results.json": as_json(results)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write", action="store_true", help="replace only the three generated audit files"
    )
    args = parser.parse_args()
    for name, data in build().items():
        target = HERE / name
        if args.write:
            target.write_bytes(data)
        elif data != target.read_bytes().replace(b"\r\n", b"\n"):
            raise SystemExit(f"Recount differs for {name}")
        print("Wrote" if args.write else "Verified", name, hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    main()
