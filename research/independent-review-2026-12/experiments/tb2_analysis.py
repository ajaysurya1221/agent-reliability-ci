"""Real-agent audit of ARCI's assumptions and decisions on Terminal-Bench 2.0 leaderboard trials.

Input: ``data/tb2_trials.csv.gz`` from ``tb2_extract.py``. Output: ``results/tb2_analysis.json``.
Requires numpy and pandas, plus ARCI's own ``src`` on ``sys.path`` (pydantic, pyyaml) so that
every verdict below is computed by ARCI's exact kernel, not a re-implementation.

Conventions, fixed before any outcome was examined:

* Task names are normalised (``terminal-bench/`` prefix dropped, ``install-windows-3-11`` read as
  ``install-windows-3.11``).
* A submission's round r for a task is its r-th trial of that task by ``started_at`` (ties by trial
  name). Only rounds 1-5 are used. This is the order harbor ran them in, not an outcome.
* Outcome: reward 1 is pass, reward present and below 1 is fail, no reward is error.
* Permutation tests use numpy PCG64 with the fixed seeds written below; 2,000 permutations each.

Nothing here is tuned: every statistic, margin and seed is written in this file once.
"""

from __future__ import annotations

import gzip
import itertools
import json
import sys
from fractions import Fraction
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src"))

from arci.suite_stats import SuiteRule, scored_wealth  # noqa: E402

N_PERM = 2000
SEED_ROUND = 20261219
SEED_TIME = 20261220
SEED_SPLIT = 20261221


def load(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["task"] = (
        df["task"]
        .str.replace("terminal-bench/", "", regex=False)
        .replace({"install-windows-3-11": "install-windows-3.11"})
    )
    df["t0"] = pd.to_datetime(df["started_at"], utc=True, format="mixed", errors="coerce")
    df["t1"] = pd.to_datetime(df["finished_at"], utc=True, format="mixed", errors="coerce")
    df = df.sort_values(["submission", "task", "t0", "trial"])
    df["round"] = df.groupby(["submission", "task"]).cumcount() + 1
    df["y"] = (df["outcome"] == "pass").astype(int)
    df["err"] = (df["outcome"] == "error").astype(int)
    df["timeout"] = (df["exception"] == "AgentTimeoutError").astype(int)
    return df


def five_trial_submissions(df: pd.DataFrame) -> list[str]:
    counts = df[df["round"] <= 5].groupby("submission").size()
    return sorted(counts[counts == 89 * 5].index)


# ---------------------------------------------------------------- protocol and data hygiene


def hygiene(df: pd.DataFrame) -> dict[str, Any]:
    by_sub = df.groupby("submission")
    versions = df.groupby("task")["task_checksum"].nunique()
    # Which submissions share the exact same checksum for every task?
    sig = by_sub.apply(lambda g: tuple(sorted(g.groupby("task")["task_checksum"].first().items())))
    groups = sig.value_counts()
    cross = pd.crosstab(df["exception"].fillna(""), df["outcome"])
    timeouts = df[df["timeout"] == 1]
    return {
        "trials": len(df),
        "submissions": int(df["submission"].nunique()),
        "jobs": int(df.groupby(["submission", "job"]).ngroups),
        "tasks_after_normalisation": int(df["task"].nunique()),
        "tasks_with_more_than_one_checksum": int((versions > 1).sum()),
        "checksum_signature_groups": [int(v) for v in groups.to_numpy()],
        "outcomes": {k: int(v) for k, v in df["outcome"].value_counts().items()},
        "agent_timeouts": len(timeouts),
        "agent_timeouts_graded": {k: int(v) for k, v in timeouts["outcome"].value_counts().items()},
        "exception_by_outcome": {
            str(i): {str(c): int(cross.loc[i, c]) for c in cross.columns} for i in cross.index
        },
        "jobs_with_retries_configured": int(
            (df.groupby(["submission", "job"])["max_retries"].first().fillna(0) > 0).sum()
        ),
        "concurrency_levels": {
            str(k): int(v)
            for k, v in df.groupby(["submission", "job"])["n_concurrent"]
            .first()
            .value_counts()
            .items()
        },
    }


# ---------------------------------------------------------------- per-task structure


def structure(df: pd.DataFrame, subs: list[str]) -> dict[str, Any]:
    d = df[df["submission"].isin(subs) & (df["round"] <= 5)]
    k = d.groupby(["submission", "task"])["y"].sum()
    hist = k.value_counts().sort_index()
    total = len(k)
    # Per-task probabilities averaged over submissions: how many tasks are near-deterministic
    # for everyone, and how many are coin flips for a typical agent?
    p = d.groupby(["submission", "task"])["y"].mean().unstack()
    mixed_share = ((k > 0) & (k < 5)).groupby("submission").mean()
    # Null discordance: the chance that two independent runs of the same agent disagree on a
    # task, 2p(1-p), estimated without bias from k of 5 as 2k(5-k)/(5*4), averaged over tasks.
    null_disc = (2 * k * (5 - k) / 20).groupby("submission").mean()
    return {
        "null_discordance_per_pair_quantiles": {
            q: float(null_disc.quantile(q)) for q in (0.0, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0)
        },
        "cells": total,
        "pass_count_histogram": {int(i): int(v) for i, v in hist.items()},
        "share_all_fail": float(hist.get(0, 0) / total),
        "share_all_pass": float(hist.get(5, 0) / total),
        "share_mixed": float(1 - (hist.get(0, 0) + hist.get(5, 0)) / total),
        "mixed_share_per_submission_quantiles": {
            q: float(mixed_share.quantile(q)) for q in (0.0, 0.25, 0.5, 0.75, 1.0)
        },
        "tasks_never_solved_by_any_trial": int((p.max(axis=0) == 0).sum()),
        "tasks_always_solved_by_every_trial": int((p.min(axis=0) == 1).sum()),
    }


# ---------------------------------------------------------------- assumption audit


def _round_stat(y: np.ndarray) -> float:
    # y: tasks x rounds. Variance across rounds of the round means.
    return float(np.var(y.mean(axis=0)))


def round_effects(df: pd.DataFrame, subs: list[str]) -> dict[str, Any]:
    """Within each task, are the five rounds exchangeable? (ARCI's 'same law every round')."""
    rng = np.random.Generator(np.random.PCG64(SEED_ROUND))
    rows = []
    for s in subs:
        g = df[(df["submission"] == s) & (df["round"] <= 5)]
        y = g.pivot(index="task", columns="round", values="y").to_numpy(dtype=float)
        obs = _round_stat(y)
        null = np.empty(N_PERM)
        for i in range(N_PERM):
            perm = rng.permuted(y, axis=1)
            null[i] = _round_stat(perm)
        pval = (1 + (null >= obs).sum()) / (N_PERM + 1)
        means = y.mean(axis=0)
        rows.append(
            {
                "submission": s,
                "jobs": int(g["job"].nunique()),
                "round_pass_rates": [float(m) for m in means],
                "spread_points": float(100 * (means.max() - means.min())),
                "p_value": float(pval),
            }
        )
    pv = np.array([r["p_value"] for r in rows])
    multi = np.array([r["jobs"] > 1 for r in rows])
    return {
        "submissions": len(rows),
        "share_p_below_0_05": float((pv < 0.05).mean()),
        "share_p_below_0_01": float((pv < 0.01).mean()),
        "expected_share_under_exchangeability": 0.05,
        "multi_job_submissions": int(multi.sum()),
        "multi_job_share_p_below_0_05": float((pv[multi] < 0.05).mean()) if multi.any() else None,
        "single_job_share_p_below_0_05": float((pv[~multi] < 0.05).mean())
        if (~multi).any()
        else None,
        "rows": rows,
    }


def time_clustering(df: pd.DataFrame, subs: list[str], column: str) -> dict[str, Any]:
    """Do outcomes of trials that ran close together in time move together beyond task effects?

    Residual = indicator minus the leave-one-out mean of the same task in the same submission.
    Statistic = lag-1 autocorrelation of residuals in start-time order. Null = random time order.
    """
    rng = np.random.Generator(np.random.PCG64(SEED_TIME))
    rows = []
    for s in subs:
        g = df[(df["submission"] == s) & (df["round"] <= 5)].sort_values(["t0", "trial"])
        x = g[column].to_numpy(dtype=float)
        tot = g.groupby("task")[column].transform("sum").to_numpy(dtype=float)
        n = g.groupby("task")[column].transform("size").to_numpy(dtype=float)
        r = x - (tot - x) / (n - 1)
        if np.allclose(r, 0):
            continue

        def ac(v: np.ndarray) -> float:
            v = v - v.mean()
            den = float((v * v).sum())
            return float((v[1:] * v[:-1]).sum() / den) if den > 0 else 0.0

        obs = ac(r)
        null = np.array([ac(rng.permutation(r)) for _ in range(N_PERM)])
        pval = (1 + (null >= obs).sum()) / (N_PERM + 1)
        rows.append({"submission": s, "lag1": obs, "null_mean": float(null.mean()), "p": pval})
    pv = np.array([r["p"] for r in rows])
    return {
        "column": column,
        "submissions_tested": len(rows),
        "share_p_below_0_05": float((pv < 0.05).mean()) if len(pv) else None,
        "share_p_below_0_01": float((pv < 0.01).mean()) if len(pv) else None,
        "median_lag1": float(np.median([r["lag1"] for r in rows])) if rows else None,
        "rows": rows,
    }


def drift_and_dilution(df: pd.DataFrame, subs: list[str]) -> dict[str, Any]:
    """Where do round effects come from, and how many tasks never pass on either arm?

    * Round effects again, on graded outcomes only (errored trials removed, same permutation).
    * Mean error, timeout and graded pass rates by round, averaged over submissions.
    * Broken-task dilution: share of tasks failing all ten trials of a submission pair.
    """
    rng = np.random.Generator(np.random.PCG64(SEED_ROUND + 1))
    d = df[df["submission"].isin(subs) & (df["round"] <= 5)].copy()
    d["yg"] = np.where(d["outcome"] == "error", np.nan, d["y"])
    pv = []
    for s in subs:
        y = d[d["submission"] == s].pivot(index="task", columns="round", values="yg")
        a = y.to_numpy(dtype=float)

        def stat(v: np.ndarray) -> float:
            return float(np.nanvar(np.nanmean(v, axis=0)))

        obs = stat(a)
        null = np.array([stat(rng.permuted(a, axis=1)) for _ in range(N_PERM)])
        pv.append((1 + (null >= obs).sum()) / (N_PERM + 1))
    p = np.array(pv)
    by_round = d.groupby(["submission", "round"])
    graded = d[d["outcome"] != "error"].groupby(["submission", "round"])
    tasks = sorted(df["task"].unique())
    k = {s: matrices(df, s, tasks)[0].sum(axis=1) for s in subs}
    rate = {s: float(k[s].mean() / 5) for s in subs}
    top = sorted(subs, key=lambda s: -rate[s])[:20]

    def dead(group: list[str]) -> list[float]:
        return [
            float(np.mean((k[a] == 0) & (k[b] == 0))) for a, b in itertools.combinations(group, 2)
        ]

    err = df[df["round"] <= 5].groupby("submission")["err"].mean()
    return {
        "graded_round_effect_share_p_below_0_05": float((p < 0.05).mean()),
        "graded_round_effect_share_p_below_0_01": float((p < 0.01).mean()),
        "mean_error_rate_by_round": {
            int(r): float(v) for r, v in by_round["err"].mean().unstack().mean().items()
        },
        "mean_timeout_rate_by_round": {
            int(r): float(v) for r, v in by_round["timeout"].mean().unstack().mean().items()
        },
        "mean_graded_pass_rate_by_round": {
            int(r): float(v) for r, v in graded["y"].mean().unstack().mean().items()
        },
        "dead_task_share_all_pairs_median": float(np.median(dead(subs))),
        "dead_task_share_top20_pairs_median": float(np.median(dead(top))),
        "submissions_error_rate_above_half_percent": int((err > 0.005).sum()),
        "submissions_error_rate_above_one_percent": int((err > 0.01).sum()),
        "submissions": len(err),
    }


# ---------------------------------------------------------------- pairwise decisions


def _counts(a: np.ndarray, b: np.ndarray, ea: np.ndarray, eb: np.ndarray) -> list[tuple[int, ...]]:
    """Per-round cumulative (minus, zero, plus, errored); a,b,ea,eb are tasks x rounds."""
    out = []
    m = z = p = e = 0
    for r in range(a.shape[1]):
        er = (ea[:, r] == 1) | (eb[:, r] == 1)
        d = b[:, r] - a[:, r]
        e += int(er.sum())
        m += int(((d == -1) & ~er).sum())
        z += int(((d == 0) & ~er).sum())
        p += int(((d == 1) & ~er).sum())
        out.append((m, z, p, e))
    return out


def arci_replay(
    counts: list[tuple[int, ...]], delta: Fraction, n: int, default_tolerance: bool = True
) -> tuple[str, int]:
    """ARCI's default rule on cumulative counts, stopping at the first decisive round end.

    With ``default_tolerance`` the errored-pair limit is ARCI's default ceil(N * rounds / 100) and
    exceeding it is ERROR. Without it every errored pair is scored adversarially (-1 for PASS,
    +1 for BLOCK), which keeps both error bounds and never returns ERROR.
    """
    rounds = len(counts)
    tolerance = -(-n * rounds // 100) if default_tolerance else n * rounds
    rule = SuiteRule(Fraction(1, 20), delta, (Fraction(1, 4), Fraction(1, 2)), n, rounds, tolerance)
    thr = rule.threshold
    for r, (m, z, p, e) in enumerate(counts, start=1):
        if e > tolerance:
            return "ERROR", r
        w_pass, w_block = scored_wealth(m, z, p, e, rule)
        if w_pass >= thr:
            return "PASS", r
        if w_block >= thr:
            return "BLOCK", r
    return "INCONCLUSIVE", len(counts)


def matrices(df: pd.DataFrame, s: str, tasks: list[str]) -> tuple[np.ndarray, np.ndarray]:
    g = df[(df["submission"] == s) & (df["round"] <= 5)]
    y = g.pivot(index="task", columns="round", values="y").reindex(tasks).to_numpy(dtype=int)
    e = g.pivot(index="task", columns="round", values="err").reindex(tasks).to_numpy(dtype=int)
    return y, e


def pairwise(df: pd.DataFrame, subs: list[str]) -> dict[str, Any]:
    tasks = sorted(df["task"].unique())
    mats = {s: matrices(df, s, tasks) for s in subs}
    rate = {s: float(mats[s][0].mean()) for s in subs}
    rows = []
    for a, b in itertools.combinations(subs, 2):
        if rate[b] > rate[a]:
            a, b = b, a  # a is the higher-scoring submission
        ya, ea = mats[a]
        yb, eb = mats[b]
        pa, pb = ya.mean(axis=1), yb.mean(axis=1)
        diff = float((pb - pa).mean())
        # Fixed-suite variance: trial noise only, unbiased binomial variance per task.
        va = (pa * (1 - pa)) * 5 / 4 / 5
        vb = (pb * (1 - pb)) * 5 / 4 / 5
        se_fixed = float(np.sqrt((va + vb).sum()) / len(tasks))
        # Task-population variance: tasks as a sample of tasks.
        se_tasks = float(np.std(pb - pa, ddof=1) / np.sqrt(len(tasks)))
        cnt = _counts(ya, yb, ea, eb)
        v_diff, r_diff = arci_replay(cnt, Fraction(1, 1000), len(tasks), False)
        cnt_rev = _counts(yb, ya, eb, ea)
        v_rev, _r_rev = arci_replay(cnt_rev, Fraction(1, 1000), len(tasks), False)
        decisions = {}
        for name, delta in (
            ("10pt", Fraction(1, 10)),
            ("5pt", Fraction(1, 20)),
            ("2pt", Fraction(1, 50)),
        ):
            decisions[name] = arci_replay(cnt, delta, len(tasks))
            decisions[name + "_adversarial_errors"] = arci_replay(cnt, delta, len(tasks), False)
        rows.append(
            {
                "higher": a,
                "lower": b,
                "gap_points": -100 * diff,
                "z_fixed_suite": -diff / se_fixed if se_fixed > 0 else None,
                "z_task_population": -diff / se_tasks if se_tasks > 0 else None,
                "arci_lower_worse_established": v_diff == "BLOCK",
                "arci_lower_worse_round": r_diff if v_diff == "BLOCK" else None,
                "arci_higher_worse_established": v_rev == "BLOCK",
                "arci_decisions_lower_as_candidate": {
                    k: {"verdict": v[0], "round": v[1]} for k, v in decisions.items()
                },
            }
        )
    return {"rates": rate, "rows": rows}


def summarise_pairs(pw: dict[str, Any]) -> dict[str, Any]:
    rows = pw["rows"]
    rate = pw["rates"]
    ranked = sorted(rate, key=lambda s: -rate[s])
    adj = {(ranked[i], ranked[i + 1]) for i in range(len(ranked) - 1)}
    adj_rows = [r for r in rows if (r["higher"], r["lower"]) in adj]

    def share(rs: list[dict[str, Any]], key: str) -> float:
        return float(np.mean([bool(r[key]) for r in rs])) if rs else float("nan")

    def zshare(rs: list[dict[str, Any]], key: str) -> float:
        return float(np.mean([(r[key] or 0) > 1.96 for r in rs])) if rs else float("nan")

    out: dict[str, Any] = {
        "pairs": len(rows),
        "adjacent_pairs": len(adj_rows),
        "share_separated_arci_anytime": share(rows, "arci_lower_worse_established"),
        "share_separated_fixed_suite_z": zshare(rows, "z_fixed_suite"),
        "share_separated_task_population_z": zshare(rows, "z_task_population"),
        "adjacent_separated_arci_anytime": share(adj_rows, "arci_lower_worse_established"),
        "adjacent_separated_fixed_suite_z": zshare(adj_rows, "z_fixed_suite"),
        "adjacent_separated_task_population_z": zshare(adj_rows, "z_task_population"),
        "reverse_direction_blocks": int(sum(r["arci_higher_worse_established"] for r in rows)),
        "adjacent_gap_points_median": float(np.median([r["gap_points"] for r in adj_rows])),
    }
    # Smallest gap ARCI's anytime rule separated, and largest it could not.
    sep = [r["gap_points"] for r in rows if r["arci_lower_worse_established"]]
    non = [r["gap_points"] for r in rows if not r["arci_lower_worse_established"]]
    out["smallest_gap_separated_points"] = float(min(sep)) if sep else None
    out["largest_gap_not_separated_points"] = float(max(non)) if non else None
    # Gap bands.
    bands = [(0, 2), (2, 5), (5, 10), (10, 100)]
    out["separated_by_gap_band"] = {
        f"{lo}-{hi}": {
            "pairs": len(b),
            "arci_anytime": share(b, "arci_lower_worse_established"),
            "fixed_suite_z": zshare(b, "z_fixed_suite"),
            "task_population_z": zshare(b, "z_task_population"),
        }
        for lo, hi in bands
        for b in [[r for r in rows if lo <= r["gap_points"] < hi]]
    }
    # Statistical tiers: greedy groups of leaderboard neighbours not separated by ARCI.
    sep_set = {(r["higher"], r["lower"]) for r in rows if r["arci_lower_worse_established"]}
    tiers: list[list[str]] = []
    for s in ranked:
        if tiers and all((t, s) not in sep_set for t in tiers[-1]):
            tiers[-1].append(s)
        else:
            tiers.append([s])
    out["greedy_tiers"] = [[f"{t} ({100 * rate[t]:.1f}%)" for t in tier] for tier in tiers]
    # Default-margin replay: how many rounds did ARCI need, out of five?
    for name in (
        "10pt",
        "5pt",
        "2pt",
        "10pt_adversarial_errors",
        "5pt_adversarial_errors",
        "2pt_adversarial_errors",
    ):
        vs = [r["arci_decisions_lower_as_candidate"][name] for r in rows]
        out[f"replay_{name}"] = {
            "verdicts": {
                v: int(sum(x["verdict"] == v for x in vs))
                for v in ("PASS", "BLOCK", "INCONCLUSIVE", "ERROR")
            },
            "mean_rounds_used": float(np.mean([x["round"] for x in vs])),
            "decided_by_round": {
                k: float(
                    np.mean([x["verdict"] in ("PASS", "BLOCK") and x["round"] <= k for x in vs])
                )
                for k in range(1, 6)
            },
        }
    return out


def trials_to_separate(df: pd.DataFrame, subs: list[str]) -> dict[str, Any]:
    """Trials per task a one-look test would need to separate adjacent leaderboard entries.

    Fixed-suite estimand, independent trials, per-task variance p(1-p) for each arm taken from the
    observed k/5 (a plug-in planning estimate, not a test). Required n per task for a one-sided
    2.5% test with 80% power: n = ((1.96 + 0.84) * sqrt(sum_c(vA_c + vB_c)) / (N * gap))^2.
    Pairs with a zero observed gap are left out (they would need infinitely many).
    """
    tasks = sorted(df["task"].unique())
    rate = {s: matrices(df, s, tasks)[0].mean(axis=1) for s in subs}
    ranked = sorted(subs, key=lambda s: -float(rate[s].mean()))
    need = []
    for a, b in itertools.pairwise(ranked):
        gap = float(rate[a].mean() - rate[b].mean())
        if gap <= 0:
            continue
        var = float((rate[a] * (1 - rate[a]) + rate[b] * (1 - rate[b])).sum())
        need.append(((1.96 + 0.84) * np.sqrt(var) / (len(tasks) * gap)) ** 2)
    arr = np.array(need)
    return {
        "adjacent_pairs_with_positive_gap": len(arr),
        "trials_per_task_quantiles": {
            q: float(np.quantile(arr, q)) for q in (0.1, 0.25, 0.5, 0.75, 0.9)
        },
        "share_needing_more_than_5": float((arr > 5).mean()),
        "share_needing_more_than_50": float((arr > 50).mean()),
    }


# ---------------------------------------------------------------- the README's tied pair


def tied_pair(df: pd.DataFrame, a: str, b: str) -> dict[str, Any]:
    """How many of 89 tasks would differ if both runs had identical per-task pass probabilities?

    Null: within each task, the ten trials are exchangeable between the two submissions.
    """
    rng = np.random.Generator(np.random.PCG64(SEED_SPLIT))
    tasks = sorted(df["task"].unique())
    ya, _ = matrices(df, a, tasks)
    yb, _ = matrices(df, b, tasks)
    ka, kb = ya.sum(axis=1), yb.sum(axis=1)
    obs_differ = int((ka != kb).sum())
    obs_l1 = int(np.abs(ka - kb).sum())
    pooled = np.concatenate([ya, yb], axis=1)
    differ = np.empty(N_PERM, dtype=int)
    l1 = np.empty(N_PERM, dtype=int)
    for i in range(N_PERM):
        perm = rng.permuted(pooled, axis=1)
        k1, k2 = perm[:, :5].sum(axis=1), perm[:, 5:].sum(axis=1)
        differ[i] = int((k1 != k2).sum())
        l1[i] = int(np.abs(k1 - k2).sum())
    return {
        "a": a,
        "b": b,
        "passes": [int(ka.sum()), int(kb.sum())],
        "tasks_differing_observed": obs_differ,
        "tasks_differing_null_mean": float(differ.mean()),
        "tasks_differing_null_95pct_range": [
            int(np.quantile(differ, 0.025)),
            int(np.quantile(differ, 0.975)),
        ],
        "p_value_differ_at_least_observed": float(
            (1 + (differ >= obs_differ).sum()) / (N_PERM + 1)
        ),
        "l1_observed": obs_l1,
        "l1_null_mean": float(l1.mean()),
        "p_value_l1": float((1 + (l1 >= obs_l1).sum()) / (N_PERM + 1)),
    }


def main() -> int:
    df = load(HERE.parent / "data" / "tb2_trials.csv.gz")
    subs = five_trial_submissions(df)
    out: dict[str, Any] = {"five_trial_submissions": len(subs)}
    out["hygiene"] = hygiene(df)
    out["structure"] = structure(df, subs)
    out["round_effects"] = round_effects(df, subs)
    out["time_clustering_outcome"] = time_clustering(df, subs, "y")
    out["time_clustering_timeouts"] = time_clustering(df, subs, "timeout")
    out["drift_and_dilution"] = drift_and_dilution(df, subs)
    out["trials_to_separate_adjacent"] = trials_to_separate(df, subs)
    out["tied_pair"] = tied_pair(df, "Forge__Opus-4.6", "Forge__GPT-5.4")
    pw = pairwise(df, subs)
    out["pairs_summary"] = summarise_pairs(pw)
    res = HERE.parent / "results"
    res.mkdir(exist_ok=True)
    (res / "tb2_analysis.json").write_text(json.dumps(out, indent=1, default=str) + "\n")
    with gzip.open(res / "tb2_pairs.json.gz", "wt", encoding="utf-8") as fh:
        fh.write(json.dumps(pw, indent=0, default=str) + "\n")
    brief = {
        k: v
        for k, v in out.items()
        if k not in ("round_effects", "time_clustering_outcome", "time_clustering_timeouts")
    }
    brief["round_effects"] = {k: v for k, v in out["round_effects"].items() if k != "rows"}
    for k in ("time_clustering_outcome", "time_clustering_timeouts"):
        brief[k] = {kk: vv for kk, vv in out[k].items() if kk != "rows"}
    print(json.dumps(brief, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
