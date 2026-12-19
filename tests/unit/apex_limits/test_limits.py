"""Checks of the oracle ceilings: upward error, exact small cases and the stored receipt."""

from __future__ import annotations

from collections.abc import Sequence
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
from math import comb, exp, log, prod
from pathlib import Path
from random import Random
from typing import Any

import pytest

from bench import apex_limits as limits
from bench.tuned.archive import read

Law = tuple[F, ...]
Types = list[tuple[int, Law, Law]]
RECEIPT = Path(limits.__file__).with_suffix(".json")


def stream(name: str) -> Random:
    return Random(int.from_bytes(sha256(f"apex-limits/1/{name}".encode()).digest(), "big"))


def pair(rng: Random, zeros: Sequence[bool]) -> tuple[Law, Law]:
    """Two laws with one support and likelihood ratios well inside (1/3, 3)."""
    base = [0 if z else rng.randint(5, 60) for z in zeros]
    moved = [w * rng.randint(7, 13) for w in base]
    return tuple(F(w, sum(base)) for w in base), tuple(F(w, sum(moved)) for w in moved)


def population(rng: Random, sizes: Sequence[int]) -> Types:
    out: Types = []
    for count in sizes:
        zeros = [rng.random() < 0.2 for _ in range(4)]
        zeros[rng.randrange(4)] = False
        zeros[rng.randrange(4)] = False
        out.append((count, *pair(rng, zeros)))
    return out


def exact_ratio_law(types: Types) -> list[tuple[float, float]]:
    """Every joint outcome of a few tasks: (rho, P mass)."""
    tasks = [(p, q) for count, p, q in types for _ in range(count)]
    out: list[tuple[float, float]] = []
    for labels in product(range(4), repeat=len(tasks)):
        mass = prod((p[o] for (p, _), o in zip(tasks, labels, strict=True)), start=F(1))
        if mass:
            ratio = prod((q[o] / p[o] for (p, q), o in zip(tasks, labels, strict=True)), start=F(1))
            out.append((float(ratio), float(mass)))
    return out


def test_split_keeps_the_mean_on_neighbouring_points() -> None:
    rng = stream("split")
    for _ in range(2000):
        step = exp(rng.uniform(log(1e-4), log(0.7)))
        ratio = exp(rng.uniform(-3, 3))
        atoms = limits.split(ratio, step)
        assert 1 <= len(atoms) <= 2 and all(w > 0 for _, w in atoms)
        assert atoms[-1][0] - atoms[0][0] == len(atoms) - 1
        assert exp(atoms[0][0] * step) <= ratio < exp((atoms[0][0] + 1) * step)
        assert sum(w for _, w in atoms) == pytest.approx(1, abs=1e-15)
        assert sum(w * exp(k * step) for k, w in atoms) == pytest.approx(ratio, rel=1e-13)
    assert limits.split(exp(3 * 0.01), 0.01) == ((3, 1.0),)
    assert limits.split(1.0, 0.25) == ((0, 1.0),)
    with pytest.raises(ValueError, match="positive"):
        limits.split(0.0, 0.1)


def test_task_law_needs_one_support() -> None:
    half = (F(1, 2), F(1, 2), F(0), F(0))
    atoms = limits.task(half, (F(1, 4), F(3, 4), F(0), F(0)), 0.01)
    assert sum(atoms.values()) == pytest.approx(1, abs=1e-15)
    assert sum(w * exp(k * 0.01) for k, w in atoms.items()) == pytest.approx(1, abs=1e-14)
    for other in ((F(1, 4), F(1, 4), F(1, 2), F(0)), (F(1), F(0), F(0), F(0)), half[:3]):
        with pytest.raises(ValueError, match="one support"):
            limits.task(half, other, 0.01)


def test_round_law_is_a_mean_preserving_spread() -> None:
    np: Any = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    rng = stream("spread")
    for _ in range(6):
        types = population(rng, (2, 1, 1))
        exact = exact_ratio_law(types)
        assert sum(m for _, m in exact) == pytest.approx(1, abs=1e-12)
        assert sum(r * m for r, m in exact) == pytest.approx(1, abs=1e-12)
        previous = None
        for step in (0.02, 0.04, 0.08):
            first, law = limits.one_round(types, step)
            grid = np.exp(step * (first + np.arange(len(law))))
            assert law.min() >= 0 and float(law.sum()) == pytest.approx(1, abs=1e-13)
            assert float(law @ grid) == pytest.approx(1, abs=1e-13)
            # Convex order: every call price and every square is at least the exact one,
            # and nested lattices are ordered among themselves.
            tests = [float(law @ np.maximum(0.0, 1 - lam * grid)) for lam in (0.3, 0.8, 1.0, 1.7)]
            tests.append(float(law @ grid**2))
            truth = [sum(m * max(0.0, 1 - lam * r) for r, m in exact) for lam in (0.3, 0.8, 1, 1.7)]
            truth.append(sum(m * r * r for r, m in exact))
            assert all(a >= b - 1e-13 for a, b in zip(tests, previous or truth, strict=True))
            assert tests[-1] > truth[-1]
            previous = tests


def test_exact_laws_match_the_stress_generator() -> None:
    np: Any = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    from bench import margin_information as info
    from bench import night_stress as stress

    rng = stream("generator")
    rounds, n, size, step = 8, 12, 3000, 0.005
    rates = [1.0, 1.0, 1.0, 1.0, 1.0, 0.0, 0.0, 0.9, 0.7, 0.5, 0.3, 0.8]
    data = np.array(
        [[[rng.random() < x for x in rates] for _ in range(2)] for _ in range(rounds)], dtype=bool
    )
    profile = list(
        zip(
            (data[:, 0] != data[:, 1]).sum(0).tolist(),
            data.all(1).sum(0).tolist(),
            strict=True,
        )
    )
    thin, margin = F(2, 11), F(4, 11)
    alt = [info.task_law(rounds, d, h, thin) for d, h in profile]
    null = [info.task_law(rounds, d, h, margin) for d, h in profile]
    spec = dict(n=n, layout="taskwise", swap_pairs=0, thinning=[2, 11])
    seed = int.from_bytes(sha256(b"apex-limits/1/generator/draws").digest(), "big")
    old, new = stress.draw(spec, data, np.random.Generator(np.random.PCG64(seed)), size)
    label = np.where(old & ~new, 0, np.where(~old & new, 1, np.where(old & new, 2, 3)))
    count = label.shape[0] * label.shape[1]
    for j, law in enumerate(alt):
        seen = np.bincount(label[:, :, j].ravel(), minlength=4) / count
        for got, want in zip(seen.tolist(), law, strict=True):
            x = float(want)
            assert abs(got - x) <= 5 * (x * (1 - x) / count) ** 0.5
    logs = np.array(
        [
            [log(q[i] / p[i]) if p[i] else 0.0 for i in range(4)]
            for p, q in zip(alt, null, strict=True)
        ]
    )
    total = logs[np.arange(n), label].sum(-1).ravel()
    ratio = np.exp(total)
    assert abs(float(ratio.mean()) - 1) <= 5 * float(ratio.std()) / count**0.5
    # The lattice law of one round brackets the simulated one within a lattice step.
    first, law = limits.one_round([(1, p, q) for p, q in zip(alt, null, strict=True)], step)
    grid = step * (first + np.arange(len(law)))
    below = np.concatenate(([0.0], np.cumsum(law)))
    error = 5 * 0.5 / count**0.5
    for x in np.quantile(total, [0.02, 0.1, 0.3, 0.5, 0.7, 0.9, 0.98]).tolist():
        seen = float((total <= x).mean())
        low = float(below[np.searchsorted(grid, x - step - 1e-9, side="right")])
        high = float(below[np.searchsorted(grid, x + step + 1e-9, side="right")])
        assert low - error <= seen <= high + error


def test_kernel_cuts_both_tails_upward() -> None:
    np: Any = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    types = population(stream("tails"), (9, 6, 5))
    first, law = limits.one_round(types, 0.01)
    whole = limits.kernel(first, law, 0.01, tail=0.0)
    cut = limits.kernel(first, law, 0.01, tail=1e-3)
    narrow = limits.kernel(first, law, 0.01, low=-2.0, high=1.5)
    assert whole.dropped == 0 and len(whole.weights) == len(law) and whole.offset == first
    assert 0 < cut.dropped < 1e-3 and len(cut.weights) < len(law)
    assert float(cut.weights.sum()) + cut.dropped == pytest.approx(1, abs=1e-13)
    points = np.exp(0.01 * (cut.offset + np.arange(len(cut.weights))))
    assert float(cut.weights @ points) < 1
    assert whole.r[whole.origin] == 1.0 and narrow.r[narrow.origin] == 1.0
    for lam, cp, cq in ((2.0, 0.0, 0.0), (4.0, 0.01, 0.0), (6.0, 0.004, 0.01), (0.5, 0.02, 0.0)):
        base = limits.envelope(whole, lam, cp, cq, 12)
        assert limits.envelope(cut, lam, cp, cq, 12) >= base - 1e-12
        assert limits.envelope(narrow, lam, cp, cq, 12) >= base - 1e-12
    with pytest.raises(ValueError, match="grid"):
        limits.kernel(first, law, 0.01, low=1.0)
    with pytest.raises(ValueError, match="nonnegative"):
        next(limits.backward(whole, -1.0, 0.0, 0.0))


def test_envelope_is_monotone_convex_and_consistent_with_its_rule() -> None:
    np: Any = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    types = population(stream("envelope"), (14, 9, 7))
    k = limits.kernel(*limits.one_round(types, 0.01), 0.01, low=-30.0, high=12.0)
    r = k.r
    left = (r[2:] - r[1:-1]) / (r[2:] - r[:-2])
    for lam, cp, cq in ((3.0, 0.0, 0.0), (5.0, 0.015, 0.0), (8.0, 0.004, 0.02), (0.2, 0.03, 0.0)):
        stop = np.maximum(0.0, 1 - lam * r)
        later = stop
        for v, go in limits.backward(k, lam, cp, cq, 20):
            assert v.max() <= 1 and v.min() >= 0
            assert (np.diff(v) <= 1e-11).all()
            assert (v[1:-1] <= left * v[:-2] + (1 - left) * v[2:] + 1e-10).all()
            assert (v >= later - 1e-11).all() and (v[~go] == stop[~go]).all()
            later = v
        out = limits.rule(k, lam, cp, cq, 20)
        assert out.start == limits.envelope(k, lam, cp, cq, 20)
        # The envelope is the Lagrangian of its own rule, up to the per-round guard.
        lagrangian = out.power - lam * out.level - cp * out.rounds - cq * out.null_rounds
        assert 0 <= out.start - lagrangian <= 25 * limits.GUARD
        assert 0 <= out.rounds <= 20 and 0 <= out.power <= 1 + 1e-12
        value, slope = limits.dual(k, 0.03, (lam, cp, cq), budget=7.0, horizon=20)
        assert value == pytest.approx(lam * 0.03 + 7 * (cp + cq) + out.start, abs=1e-15)
        assert slope == (0.03 - out.level, 7 - out.rounds, 7 - out.null_rounds)
    assert limits.envelope(k, 3.0, 0.0, 0.0, 0) == 0.0
    assert limits.envelope(k, 0.25, 0.0, 0.0, 0) == 0.75
    free = limits.rule(k, 3.0, 0.0, 0.0, 20)
    assert free.rounds == pytest.approx(20, abs=1e-9)
    # Mass above the grid is held at its top point, so a little null weight is lost.
    assert 19.99 <= free.null_rounds <= 20 + 1e-9


def test_subgradient_predicts_the_dual_locally() -> None:
    pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    types = population(stream("slope"), (40, 30, 30))
    k = limits.kernel(*limits.one_round(types, 0.002), 0.002)
    x = (4.0, 0.01, 0.005)
    value, slope = limits.dual(k, 0.025, x, budget=6.0, horizon=20)
    for axis, size in ((0, 1e-3), (1, 1e-5), (2, 1e-5)):
        for sign in (1, -1):
            y = list(x)
            y[axis] += sign * size
            moved, _ = limits.dual(k, 0.025, y, budget=6.0, horizon=20)
            # Convexity makes the tangent a lower bound. It is tight to second order.
            tangent = value + sign * size * slope[axis]
            assert tangent - 1e-12 <= moved <= tangent + 2e-3 * size * max(1.0, abs(slope[axis]))


def test_zero_cost_reproduces_neyman_pearson() -> None:
    pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    tasks, horizon, step = 3, 4, log(2)
    total = tasks * horizon
    types: Types = [(tasks, (F(2, 3), F(1, 3)), (F(1, 3), F(2, 3)))]
    k = limits.kernel(*limits.one_round(types, step), step)
    p = [comb(total, j) * F(2, 3) ** j * F(1, 3) ** (total - j) for j in range(total + 1)]
    q = p[::-1]
    for alpha in (F(1, 40), F(1, 72), F(1, 10), F(1, 3)):
        cut = max(j for j in range(total + 2) if sum(q[j:]) > alpha)
        power = sum(p[cut + 1 :]) + (alpha - sum(q[cut + 1 :])) * p[cut] / q[cut]
        lam = float(p[cut] / q[cut])
        best = lam * float(alpha) + limits.envelope(k, lam, 0.0, 0.0, horizon)
        assert best == pytest.approx(float(power), abs=1e-10)
        for other in (lam / 4, lam / 2, 2 * lam, 4 * lam, 1e4 * lam):
            assert other * float(alpha) + limits.envelope(k, other, 0, 0, horizon) >= best - 1e-12
        # With rounds to spare the search finds the fixed-sample optimum by itself.
        found, x = limits.descend(
            k, float(alpha), (1.0, 0.0, 0.0), null_budget=False, budget=horizon, horizon=horizon
        )
        assert float(power) - 1e-10 <= found <= float(power) + 1e-6 and x[2] == 0


def exhaustive(
    p: Law, q: Law, horizon: int, alpha: float, budget: float
) -> tuple[float, tuple[float, float, float]]:
    """Best randomized history-dependent rule, by linear programming on the outcome tree.

    For each history h, a_h is the chance of stopping there with a declaration and c_h the
    chance of going on. Both are bounded by the chance c of having continued at the parent.
    """
    np: Any = pytest.importorskip("numpy")
    optimize: Any = pytest.importorskip("scipy.optimize")
    nodes = [h for t in range(horizon + 1) for h in product(range(len(p)), repeat=t)]
    declare = {h: i for i, h in enumerate(nodes)}
    go = {h: len(nodes) + i for i, h in enumerate(h for h in nodes if len(h) < horizon)}
    size = len(nodes) + len(go)

    def mass(law: Law, h: tuple[int, ...]) -> float:
        return float(prod((law[o] for o in h), start=F(1)))

    gain = np.zeros(size)
    rows = np.zeros((3 + len(nodes), size))
    limit = np.zeros(3 + len(nodes))
    limit[:3] = alpha, budget, budget
    for i, h in enumerate(nodes):
        gain[declare[h]] = -mass(p, h)
        rows[0, declare[h]] = mass(q, h)
        rows[3 + i, declare[h]] = 1
        if h in go:
            rows[1, go[h]], rows[2, go[h]] = mass(p, h), mass(q, h)
            rows[3 + i, go[h]] = 1
        if h:
            rows[3 + i, go[h[:-1]]] = -1
        else:
            limit[3 + i] = 1
    out = optimize.linprog(gain, A_ub=rows, b_ub=limit, bounds=(0, None), method="highs")
    assert out.status == 0
    lam, cp, cq = (max(0.0, -float(v)) for v in out.ineqlin.marginals[:3])
    return -float(out.fun), (lam, cp, cq)


def test_matches_the_exhaustive_optimum_on_a_lattice_case() -> None:
    pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    p, q = (F(1, 2), F(1, 4), F(1, 4)), (F(1, 4), F(1, 4), F(1, 2))
    step, horizon = log(2), 4
    k = limits.kernel(*limits.one_round([(1, p, q)], step), step)
    rng = stream("exhaustive")
    rounds = null_rounds = 0
    cases = (
        (0.1, 1.5),
        (0.05, 2.25),
        (0.2, 0.75),
        (0.025, 3.0),
        (0.1, 4.0),
        (0.4, 2.0),
        (0.3, 2.5),
    )
    for alpha, budget in cases:
        best, x = exhaustive(p, q, horizon, alpha, budget)
        value, _ = limits.dual(k, alpha, x, budget=budget, horizon=horizon)
        assert value == pytest.approx(best, abs=1e-9)
        rounds += x[1] > 1e-6
        null_rounds += x[2] > 1e-6
        for _ in range(40):
            y = (rng.uniform(0, 12), rng.uniform(0, 0.3), rng.uniform(0, 0.3))
            assert limits.dual(k, alpha, y, budget=budget, horizon=horizon)[0] >= best - 1e-12
        found, _ = limits.descend(
            k, alpha, (1.0, 0.05, 0.05), null_budget=True, budget=budget, horizon=horizon
        )
        assert best - 1e-9 <= found <= best + 1e-3
    # The round budget binds under P in some cases and under the null in others.
    assert rounds >= 3 and null_rounds >= 2


def test_off_lattice_cases_stay_above_the_exhaustive_optimum() -> None:
    pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    rng = stream("exhaustive-spread")
    gaps: list[float] = []
    for _ in range(8):
        p, q = pair(rng, (False, False, False))
        alpha, budget, horizon = rng.choice((0.025, 0.05, 0.1)), rng.uniform(1.0, 3.5), 4
        best, x = exhaustive(p, q, horizon, alpha, budget)
        above = []
        for step in (0.0125, 0.025, 0.05):
            k = limits.kernel(*limits.one_round([(1, p, q)], step), step)
            above.append(limits.dual(k, alpha, x, budget=budget, horizon=horizon)[0])
            for _ in range(5):
                y = (rng.uniform(0, 12), rng.uniform(0, 0.2), rng.uniform(0, 0.2))
                assert limits.dual(k, alpha, y, budget=budget, horizon=horizon)[0] >= best - 1e-12
        assert best - 1e-12 <= above[0] <= above[1] + 1e-12 <= above[2] + 2e-12
        gaps.append(above[0] - best)
    assert max(gaps) < 5e-3 and max(gaps) > 0


def test_lower_limit_is_exact_clopper_pearson() -> None:
    pytest.importorskip("scipy")
    level = F(1, 20) / 72

    def tail(hits: int, reps: int, ticks: int) -> F:
        x = F(ticks, limits.TICKS)
        return sum(
            (comb(reps, j) * x**j * (1 - x) ** (reps - j) for j in range(hits, reps + 1)), F(0)
        )

    for hits, reps in ((7, 30), (1, 12), (40, 40), (25, 60)):
        ticks = limits.lower(hits, reps, level)
        assert tail(hits, reps, ticks) <= level < tail(hits, reps, ticks + 1)
    assert limits.lower(0, 50, level) == 0
    assert limits.lower(11272, 60000, level) == 182797
    with pytest.raises(ValueError, match="counts"):
        limits.lower(5, 4, level)


def test_decimal_rounding() -> None:
    assert limits.places(F(1, 3), up=True) == "0.333334"
    assert limits.places(F(1, 3), up=False) == limits.places(F(1, 3)) == "0.333333"
    assert limits.places(F(5, 10**7)) == "0.000001" and limits.places(F(1)) == "1.000000"
    assert limits.record((4.97923, 0.0151749, 0.0)) == ["4.9792", "0.015175", "0"]
    with pytest.raises(ValueError, match="nonnegative"):
        limits.places(F(-1, 2))


def test_stored_receipt_is_coherent() -> None:
    stored = read(RECEIPT)
    rows = stored["rows"]
    assert stored["version"] == limits.VERSION and stored["eligible_for_ci"] is False
    assert len(rows) == 72 and len({(r["source"], r["n"], r["m"], r["shape"]) for r in rows}) == 72
    assert stored["summary"] == limits.groups(rows)
    assert (
        stored["flagged"] == sum(r["flagged"] for r in rows) == stored["summary"]["all"]["flagged"]
    )
    assert sum("sensitivity" in r for r in rows) == sum(r["n"] == 200 for r in rows) == 30
    for r in rows:
        passed = r["shape"] != "near_above"
        assert r["direction"] == ("PASS" if passed else "BLOCK")
        assert r["alpha"] == str(F(1, 40 if r["n"] == 100 else 72 if passed else 50))
        for block in (r, r.get("sensitivity", r)):
            b = {k: F(v["bound"]) for k, v in block["bounds"].items()}
            assert set(b) == set(limits.NULLS) and all(0 < v <= 1 for v in b.values())
            assert F(block["bound"]) == min(b["thinned"], b["tilted"]) == b[block["null"]]
            assert b["thinned"] <= b["thinned_no_null_budget"]
            for name, v in block["bounds"].items():
                x = [float(t) for t in v["multipliers"]]
                assert len(x) == 3 and min(x) >= 0 and (name == "thinned" or x[2] == 0)
                assert limits.record(x) == v["multipliers"]
        if r["n"] == 200:
            assert F(r["sensitivity"]["bound"]) >= F(r["bound"])
        assert r["flagged"] == (F(r["k10_lower"]) > F(r["bound"]))
        assert F(r["k10_lower"]) <= F(r["k10_hits"], r["reps"])
        # A measured rate of a contract-valid policy cannot sit far above its ceiling.
        assert F(r["slack_hits"], r["reps"]) < F(r["bound"]) + F(1, 100)
    # The recorded outcome: no cell is ruled out, and the tilted null always binds.
    assert stored["flagged"] == 0 and stored["summary"]["all"]["tilted_is_smaller"] == 72


def test_stored_lower_limits_recompute() -> None:
    pytest.importorskip("scipy")
    level = limits.FAMILY / 72
    for r in read(RECEIPT)["rows"]:
        for block, alpha in ((r, None), (r["margin"], F(r["alpha"]))):
            ticks = limits.lower(block["k10_hits"], r["reps"], level)
            assert block["k10_lower"] == limits.places(F(ticks, limits.TICKS))
            if alpha is not None:
                assert block["k10_exceeds_alpha"] == (F(ticks, limits.TICKS) > alpha)
                assert block["k10_estimate_above_alpha"] == (
                    F(block["k10_hits"], r["reps"]) > alpha
                )


@pytest.mark.parametrize(
    "key",
    [("oa-tool", 100, 2, "near_above"), ("clinc", 200, 2, "near_below")],
    ids=["oa-tool/100/2/near_above", "clinc/200/2/near_below"],
)
def test_recorded_multipliers_reproduce_the_row(key: tuple[str, int, int, str]) -> None:
    pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    stored = {(r["source"], r["n"], r["m"], r["shape"]): r for r in read(RECEIPT)["rows"]}[key]
    profiles, scored = limits.inputs()
    by = {(r["source"], r["n"], r["m"], r["shape"]): r for r in scored}
    spec, edge, counts = by[key], by[(*key[:3], "uniform_m")], profiles[f"{key[0]}/{key[1]}"]
    kept = {stored["alpha"]: stored}
    if "sensitivity" in stored:
        kept["1/40"] = stored["sensitivity"]
    assert limits.cell(spec, edge, counts, limits.FAMILY / 72, kept) == stored
    # Other multipliers are valid too and must not undercut a converged search.
    types = limits.laws(spec, edge, counts)["tilted"]
    k = limits.kernel(*limits.one_round(types, limits.STEPS[1]), limits.STEPS[1])
    alpha = F(stored["alpha"])
    texts = stored["bounds"]["tilted"]["multipliers"]
    base = limits.certify(k, alpha, texts)
    assert base >= round(F(stored["bounds"]["tilted"]["bound"]) * limits.TICKS)
    for a, b in ((1.1, 1.0), (0.9, 1.0), (1.0, 1.1), (1.0, 0.9), (1.05, 0.95)):
        moved = limits.record((a * float(texts[0]), b * float(texts[1]), 0.0))
        assert limits.certify(k, alpha, moved) >= base - 2
    with pytest.raises(ValueError, match="registered"):
        limits.laws(spec, by[(*key[:3], "swap_plus_m")], counts)


def test_closest_cell_is_attained_by_a_mixture_of_lattice_rules() -> None:
    np: Any = pytest.importorskip("numpy")
    optimize: Any = pytest.importorskip("scipy.optimize")
    key = ("clinc", 200, 2, "near_below")
    stored = {(r["source"], r["n"], r["m"], r["shape"]): r for r in read(RECEIPT)["rows"]}[key]
    profiles, scored = limits.inputs()
    by = {(r["source"], r["n"], r["m"], r["shape"]): r for r in scored}
    types = limits.laws(by[key], by[(*key[:3], "uniform_m")], profiles["clinc/200"])["tilted"]
    k = limits.kernel(*limits.one_round(types, limits.STEPS[1]), limits.STEPS[1])
    alpha, budget = float(F(stored["alpha"])), float(limits.BUDGET)
    lam, cp, _ = (float(t) for t in stored["bounds"]["tilted"]["multipliers"])
    value, _ = limits.dual(k, alpha, (lam, cp, 0.0), budget=budget, horizon=limits.HORIZON)
    near = [
        limits.rule(k, lam * a, cp * b, 0.0) for a in (0.998, 1, 1.002) for b in (0.998, 1, 1.002)
    ]
    # Randomizing among nearby rules meets the level and the budget exactly. Its power is
    # then a lower bound for the lattice optimum, so the multipliers lose almost nothing.
    mix = optimize.linprog(
        [-r.power for r in near],
        A_ub=np.array([[r.level for r in near], [r.rounds for r in near]]),
        b_ub=[alpha, budget],
        A_eq=np.ones((1, len(near))),
        b_eq=[1.0],
        bounds=(0, 1),
        method="highs",
    )
    assert mix.status == 0 and 0 <= value + float(mix.fun) <= 1e-6
    assert value < float(stored["k10"]) + 0.01 and stored["flagged"] is False
