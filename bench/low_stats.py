"""Streaming paired inference for the low-disagreement qualification.

Input columns retain their original law positions. Each independent row is a
complete stream. Only the ledger audit permutes the columns into time order.
No metric treats positions sharing a bank as independent replicates.
"""

from __future__ import annotations

from collections import defaultdict
from importlib import import_module
from typing import Any

from bench import night_eval_stats as stats
from bench.night_eval_stats import Row
from bench.slack_select import REQUIRED

# The two tails for low vs K10 count separately. The other power comparisons
# are 144 guards, 12 endpoints, stress vs K10, two vs natural and low vs prior.
POWER = 0.015 / 162
COST = 0.015 / 1084
# Legacy directional checks plus both routed and forced-eligible boundary arms.
DIRECTION = 0.015 / 712
# 16 raw laws plus six diagnostics on eight diffuse laws, two directions,
# both tails. The remaining two lower bounds test the attribution hypothesis.
DIAGNOSTIC = 0.005 / 258
DIAGNOSTICS = (
    "uniform_law",
    "contract_law",
    "both_law",
    "uniform_shared",
    "contract_shared",
    "both_shared",
)
BENCHMARK = ("stress", "historical", "other")
WIDTH = dict(stress=432, historical=144, other=508, outside=236, low=432, boundary=16)
ARMS = ("candidate", "K10", "apex", "prior")


def _allowed(tasks: int, code: int) -> float:
    return 1 / (40 if tasks == 100 else 72 if code == 2 else 50)


def _groups(name: str, cells: list[Row]) -> dict[str, list[int]]:
    groups: dict[str, list[int]] = defaultdict(list)
    for i, c in enumerate(cells):
        if c["target"] is None:
            continue
        groups["all"].append(i)
        groups[f"{c['n']}:{c['m']}"].append(i)
        if name == "historical":
            groups[c["stage"] + "/endpoint/" + c["shape"]].append(i)
        if name == "stress":
            label = "swap" if c["shape"].startswith("swap") else "no-swap"
            for key in (label, c["shape"], c["layout"], label + "/" + c["layout"]):
                groups[key].append(i)
        if name in ("low", "outside"):
            pop, q = c["population"], c["quarters"]
            groups[c["family"]].append(i)
            groups[pop].append(i)
            if c["family"] == "loss_curve" and q in (2, 3, 5):
                groups[f"{pop}/{q}"].append(i)
                for pair in ("DB",) if name == "low" else ("DB", "AB"):
                    if pop in pair:
                        groups[pair].append(i)
                        groups[f"{pair}/{q}"].append(i)
    return dict(groups)


def _tally(data: Any, bins: int) -> Any:
    np = import_module("numpy")
    width = data.shape[1]
    keys = data.astype(np.int64, copy=False) + bins * np.arange(width)
    return np.bincount(keys.ravel(), minlength=bins * width).reshape(width, bins)


def _audit_budget(order: Any, cost: Any, verdict: Any, cut: Any, demand: Any = None) -> int:
    """Reconstruct opening credit from reflected sums. Check every window."""
    np = import_module("numpy")
    paid = np.take_along_axis(cost, order, axis=1).astype(np.int64)
    events = np.take_along_axis(verdict, order, axis=1)
    # An error forfeits savings even if it used fewer than 20 launches.
    net = 20 - paid
    prefix = net.cumsum(axis=1)
    excess = int((np.maximum.accumulate(prefix, axis=1) - prefix).max())
    if prefix.min() < 0 or excess > 60:
        raise ValueError("prefix or window overspend")
    credit = np.where(events == 3, np.minimum(0, net), net).cumsum(axis=1)
    closing = credit - np.maximum(0, np.maximum.accumulate(credit, axis=1) - 60)
    opening = np.zeros_like(closing)
    opening[:, 1:] = closing[:, :-1]
    cap = np.minimum(41, 1 + 2 * ((19 + opening) // 2))
    clipped = np.take_along_axis(cut, order, axis=1)
    if (paid > cap).any() or (clipped & ((paid != cap) | (events != 1) | (paid == 41))).any():
        raise ValueError("invalid ledger admission or cut")
    if (
        demand is not None
        and (paid != np.minimum(cap, np.take_along_axis(demand, order, axis=1))).any()
    ):
        raise ValueError("wrong frozen Apex debit")
    return excess


def _classification(contrast: Row) -> str:
    if contrast["lower"] > 0:
        return "superiority"
    if contrast["lower"] > -0.01 and contrast["upper"] < 0.01:
        return "parity"
    return "unresolved"


class Stats:
    """Accumulate completed independent streams without retaining their paths."""

    def __init__(self, name: str, cells: list[Row]) -> None:
        np = import_module("numpy")
        if name not in WIDTH or not cells:
            raise ValueError("unknown or empty cohort")
        for c in cells:
            if c["n"] not in (100, 200) or c["m"] not in (2, 3) or c["target"] not in (1, -1, None):
                raise ValueError("invalid design")
            if (name == "boundary" and c["target"] is not None) or (
                name in ("stress", "low", "historical") and c["target"] is None
            ):
                raise ValueError("invalid target")
        self.name, self.cells = name, cells
        self._width = len(cells)
        self._targets = np.array(
            [c["target"] + 1 if c["target"] is not None else -1 for c in cells]
        )
        self._groups = _groups(name, cells)
        self._diag = DIAGNOSTICS if name in ("low", "boundary") else ()
        self._arms = (*ARMS, *self._diag)
        self._streams = 0
        self._worst = 0
        self._hist = np.zeros((self._width, 42), dtype=np.int64)
        self._counts = {a: np.zeros((self._width, 4), dtype=np.int64) for a in self._arms}
        self._cost = {a: np.zeros(self._width, dtype=np.int64) for a in ("apex", "prior")}
        self._cuts = {a: np.zeros(self._width, dtype=np.int64) for a in ("candidate", "prior")}
        self._wins = {a: np.zeros(self._width, dtype=np.int64) for a in self._arms[1:]}
        self._moments: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        self._cold = dict(cut=0, correct=0, launches=0)

    def add(
        self,
        cost: Any,
        verdict: Any,
        cut: Any,
        apex_cost: Any,
        apex: Any,
        prior_cost: Any,
        prior: Any,
        k10: Any,
        diagnostics: dict[str, Any],
        order: Any,
    ) -> None:
        np = import_module("numpy")
        if type(order) is not np.ndarray or order.ndim != 2 or order.dtype.kind not in "iu":
            raise ValueError("bad order")
        n, width = order.shape
        if not n or width != self._width or (np.sort(order, axis=1) != np.arange(width)).any():
            raise ValueError("each stream needs a permutation")
        if type(cut) is not np.ndarray or cut.shape != order.shape or cut.dtype.kind != "b":
            raise ValueError("invalid cut flags")
        if set(diagnostics) != set(self._diag):
            raise ValueError("wrong diagnostic arms")
        arms = dict(candidate=verdict, K10=k10, apex=apex, prior=prior, **diagnostics)
        for key, data in arms.items():
            if type(data) is not np.ndarray or data.dtype.kind not in "iu" or data.ndim != 2:
                raise ValueError("invalid verdict matrix")
            if self.name == "boundary" and key in diagnostics:
                data = data[:, :8]
                arms[key] = data
            w = min(width, 8) if self.name == "boundary" and key in diagnostics else width
            if data.shape != (n, w) or data.max() > 3 or data.min() < 0:
                raise ValueError("invalid verdict")
        for values in (cost, apex_cost, prior_cost):
            if (
                type(values) is not np.ndarray
                or values.dtype.kind not in "iu"
                or values.shape != order.shape
                or values.min() < 3
                or values.max() > 41
                or (values % 2 == 0).any()
            ):
                raise ValueError("invalid stop")
        prior_cut = prior_cost < apex_cost
        if (prior != np.where(prior_cut, 1, apex)).any():
            raise ValueError("frozen Apex verdict mismatch")
        worst = _audit_budget(order, cost, verdict, cut)
        _audit_budget(order, prior_cost, prior, prior_cut, apex_cost)

        self._streams += n
        self._worst = max(self._worst, worst)
        self._hist += _tally(cost, 42)
        self._cost["apex"] += apex_cost.sum(0, dtype=np.int64)
        self._cost["prior"] += prior_cost.sum(0, dtype=np.int64)
        self._cuts["candidate"] += cut.sum(0)
        self._cuts["prior"] += prior_cut.sum(0)
        ix = np.arange(n), order[:, 0]
        hit = verdict == self._targets
        self._cold["correct"] += int(hit[ix].sum())
        self._cold["cut"] += int(cut[ix].sum())
        self._cold["launches"] += int(cost[ix].sum())
        totals: dict[str, Any] = {}
        for key, data in arms.items():
            w = data.shape[1]
            self._counts[key][:w] += _tally(data, 4)
            if self.name == "boundary":
                continue
            success = data == self._targets
            if key != "candidate":
                self._wins[key] += (hit & ~success).sum(0)
            if self.name in ("low", "stress"):
                totals[key] = success.sum(1, dtype=np.int64)

        def record(key: str, values: Any) -> None:
            self._moments[key][0] += int(values.sum())
            self._moments[key][1] += int((values * values).sum())

        if self.name == "historical":
            other = k10 == self._targets
            for key in REQUIRED:
                if key in self._groups:
                    cols = self._groups[key]
                    record(key, hit[:, cols].sum(1) - other[:, cols].sum(1))
        if self.name in ("stress", "low"):
            record("vs_K10", totals["candidate"] - totals["K10"])
            # New stakes can recover or lose a correct decision. Use the full
            # [-1,1] support, even when the observed difference is one-sided.
            record("retention", totals["candidate"] - totals["apex"])
        if self.name == "low":
            record("vs_prior", totals["candidate"] - totals["prior"])
            record("prior_deficit", totals["K10"] - totals["prior"])
            # Twice the attribution contrast, preserving exact integer moments.
            record("attribution", totals["K10"] + totals["prior"] - 2 * totals["contract_law"])

    def _limits(self) -> Row:
        result: Row = {}
        n = self._streams
        for key, (total, squares) in self._moments.items():
            size = len(self._groups[key]) if key in REQUIRED else self._width
            scale = 2 if key == "attribution" else 1
            units = size * scale
            alpha = DIAGNOSTIC if key in ("attribution", "prior_deficit") else POWER
            radius = stats.bernstein(total, squares, n, 2 * units, alpha) / units
            gap = total / (n * units)
            result[key] = dict(
                sum=total,
                squares=squares,
                streams=n,
                per_stream=size,
                scale=scale,
                gap=gap,
                lower=gap - radius,
            )
            if key == "vs_K10" and self.name == "low":
                result[key]["upper"] = gap + radius
        return result

    def _cell(self, i: int, c: Row) -> Row:
        n = self._streams
        hist = self._hist[i].tolist()
        methods = ARMS if self.name == "boundary" and i >= 8 else self._arms
        counts = {arm: self._counts[arm][i].tolist() for arm in methods}
        cost = {key: int(values[i]) for key, values in self._cost.items()}
        cost["candidate"] = sum(j * v for j, v in enumerate(hist))
        cuts = {key: int(values[i]) for key, values in self._cuts.items()}
        paired: Row = {}
        if c["target"] is not None:
            code = 1 + c["target"]
            for arm in methods[1:]:
                wins = int(self._wins[arm][i])
                losses = wins + counts[arm][code] - counts["candidate"][code]
                paired[arm] = dict(wins=wins, losses=losses, ties=n - wins - losses)
        row: Row = dict(
            index=i,
            counts=counts,
            hist=hist,
            launches=cost,
            cut=cuts,
            paired=paired,
            mean=cost["candidate"] / n,
        )
        if self.name in BENCHMARK:
            row["upper"] = stats.costs(hist, "candidate", COST)["upper"]
        if self.name == "historical":
            pair = paired["K10"]
            row["guard"] = stats.paired(pair["wins"], pair["losses"], n, POWER, iid=True)
        if self.name == "boundary" or (
            self.name in BENCHMARK and c["layout"] in ("taskwise", "independent")
        ):
            row["error"] = [
                dict(
                    code=k,
                    allowed=_allowed(c["n"], k),
                    upper=stats.cp_upper(counts["candidate"][k], n, DIRECTION),
                )
                for k in (2, 0)
                if k - 1 != c["target"]
            ]
        if self.name == "boundary":
            row["intervals"] = {
                arm: [
                    dict(
                        code=k,
                        allowed=_allowed(c["n"], k),
                        rate=counts[arm][k] / n,
                        lower=1 - stats.cp_upper(n - counts[arm][k], n, DIAGNOSTIC),
                        upper=stats.cp_upper(counts[arm][k], n, DIAGNOSTIC),
                    )
                    for k in (2, 0)
                ]
                for arm in methods
                if arm == "K10" or arm in self._diag
            }
        return row

    def finish(self) -> Row:
        if self._streams < 2:
            raise ValueError("at least two independent streams required")
        rows = [self._cell(i, c) for i, c in enumerate(self.cells)]
        groups: dict[str, Row] = {}
        for key, cols in self._groups.items():
            group: Row = {}
            draws = self._streams * len(cols)
            for arm in self._arms:
                correct = wrong = errors = cost = cuts = 0
                for i in cols:
                    target = self.cells[i]["target"]
                    counts = rows[i]["counts"][arm]
                    correct += counts[1 + target]
                    wrong += counts[1 - target]
                    errors += counts[3]
                    cost += rows[i]["launches"].get(arm, 20 * self._streams)
                    cuts += rows[i]["cut"].get(arm, 0)
                group[arm] = dict(
                    correct=correct,
                    wrong=wrong,
                    errors=errors,
                    launches=cost,
                    cut=cuts,
                    draws=draws,
                    rate=correct / draws,
                    mean=cost / draws,
                )
            groups[key] = group
        limits = self._limits()
        result: Row = dict(
            streams=self._streams,
            groups=groups,
            limits=limits,
            cells=rows,
            max_excess=self._worst,
            cold=self._cold.copy(),
        )
        if self.name == "low":
            result["classification"] = _classification(limits["vs_K10"])
            result["attribution"] = (
                limits["prior_deficit"]["lower"] > 0 and limits["attribution"]["lower"] > 0
            )
        return result


def check(results: dict[str, Row]) -> dict[str, bool]:
    """Return the qualification gates. Diagnostics never decide a pass."""
    if results.keys() != WIDTH.keys() or any(
        len(results[k]["cells"]) != w for k, w in WIDTH.items()
    ):
        raise ValueError("incomplete study")
    benchmark = [c for k in BENCHMARK for c in results[k]["cells"]]
    errors = [e for c in benchmark for e in c.get("error", [])]
    boundary = [e for c in results["boundary"]["cells"] for e in c["error"]]
    enabled = [e for c in results["boundary"]["enabled"] for e in c["error"]]
    guards = [c["guard"]["lower"] for c in results["historical"]["cells"]]
    endpoints = [results["historical"]["limits"][k]["lower"] for k in REQUIRED]
    if (len(benchmark), len(errors), len(boundary), len(enabled), len(guards), len(endpoints)) != (
        1084,
        648,
        32,
        32,
        144,
        12,
    ):
        raise ValueError("incomplete comparison families")
    low = results["low"]["limits"]
    return dict(
        window=all(0 <= section["max_excess"] <= 60 for section in results.values()),
        cap=all(len(c["hist"]) == 42 for section in results.values() for c in section["cells"]),
        peak=max(c["upper"] for c in benchmark) <= 20,
        directions=all(e["upper"] <= e["allowed"] for e in errors + boundary + enabled),
        guards=min(guards) > -0.01,
        endpoints=min(endpoints) > 0,
        lead=results["stress"]["limits"]["vs_K10"]["lower"] > 0,
        retention=results["stress"]["limits"]["retention"]["lower"] > -0.01,
        low_retention=low["retention"]["lower"] > -0.01,
        low_improvement=low["vs_prior"]["lower"] > 0,
        low_parity_or_lead=_classification(low["vs_K10"]) != "unresolved",
    )
