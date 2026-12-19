"""Offline numerical challenge to §§1.3, 2.2 and 2.3. No fitting or draws."""

from __future__ import annotations

import hashlib
import json
import math
from fractions import Fraction as F
from itertools import product
from statistics import mean
from typing import Any

from arci.suite_stats import SuiteRule, check_rule_plan, operating_characteristics

from .records import HERE, K, N, load

Row = dict[str, Any]
REVIEW = "research/independent-review-2026-12/results/"
FILES = {
    "bench/low_limits.json": "7ad3f8a30a2d7c7fccdfd9d070e6d4e723f1edcfefa9db195a0059b1ef96941e",
    "bench/v4/k10-dev.json": "6601a2f8c0c75dc84df14d9959e1088c8c3934a1b06e3c7bc383e5608a7ad220",
    "bench/v4/evidence/result.json": (
        "7031f9e51d77b027de592ec4a5290ab2dae1c2dcb23a2bc1d4abd324355bb087"
    ),
    "bench/v4/evidence/registration.json": (
        "0eb2227c0fd855441998e0391baa52e99a11fef9da1c8ae124328748c14f817b"
    ),
    "bench/v4/dev/rehearsal-result.json": (
        "17a27710cc54ae3d8cb1ea60b85224cc0a74acfbd55398c2ee068325053e109a"
    ),
    REVIEW + "oc_levers.json": "6d653fdb3efc1d89e245cf7c298b9b421f25178a898372ed5aaab603a1af7789",
    REVIEW
    + "fixed_z_boundary.json": "70ef99e7a037c2674d5cee605829334d2dfcd89a31814522fbb347ad729dd634",
    REVIEW
    + "ceiling_check.txt": "492508e19bee6fcd6c75df676c2ed422aaa65c4da06c2bc29b2e3b11a7d288fa",
}
PPM = 1_000_000


def pinned(name: str) -> bytes:
    data = (HERE.parents[1] / name).read_bytes().replace(b"\r\n", b"\n").rstrip()
    if hashlib.sha256(data).hexdigest() != FILES[name]:
        raise ValueError(f"unexpected input {name}")
    return data


def table(name: str) -> Row:
    return json.loads(pinned(name))


def oracle(n: int, null: F, alt: F, level: F) -> F:
    """Binomial failure probabilities. Spend remaining size at the crossing."""
    if not (n > 0 and 0 < alt < null < 1 and 0 < level < 1):
        raise ValueError("invalid lower-tail problem")
    a, b = null.as_integer_ratio()
    c, d = alt.as_integer_ratio()
    # Keep the integer masses over fixed denominators b**n and d**n.
    budget = b**n * level
    q, p = (b - a) ** n, (d - c) ** n
    accepted = 0
    for i in range(n + 1):
        if budget <= q:
            return (accepted + budget * p / q) / d**n
        budget -= q
        accepted += p
        q = q * (n - i) * a // ((i + 1) * (b - a))
        p = p * (n - i) * c // ((i + 1) * (d - c))
    raise AssertionError("exhausted normalized distribution")


def ceilings(c: Row) -> Row:
    cells: dict[str, Row] = c["results"]
    assert len(cells) == 24 and c["units_per_one"] == PPM
    fixed: dict[str, list[int]] = {}
    for h in ("9", "10", "20"):
        lo, hi = (F(sum(x["fixed"][h][i] for x in cells.values()), 24) for i in range(2))
        fixed[h] = [math.floor(lo), math.ceil(hi)]
    assert fixed == c["mean_fixed"]
    price = F(c["inputs"]["common_price"])
    rounds = F(c["mean_rounds_at_most"])
    assert rounds == F(19, 2) and c["max_rounds"] == 20
    upper = math.ceil(
        F(sum(x["stopping_term_upper"] for x in cells.values()), 24) + PPM * price * rounds
    )
    assert upper == c["mean_stopping_upper"]
    archive = pinned(REVIEW + "ceiling_check.txt").decode().splitlines()
    checks: Row = {}
    for tasks, m, q, horizon in product((100, 200), (2, 3), (2, 3), (10, 20)):
        key = f"D/{tasks}/{m}/{q}"
        null = F(31, 10000) + F(m, 80)
        alt = F(31, 10000) + F(m * q, 320)
        power = oracle(4 * tasks * horizon // 5, null, alt, F(1, 40 if tasks == 100 else 72))
        bound = F(cells[key]["fixed"][str(horizon)][1], PPM)
        label = f"{key} rounds={horizon}"
        expected = (
            f"{label}: independent-Q oracle {float(power):.4f}, "
            f"certificate upper {float(bound):.4f}, consistent={power >= bound}"
        )
        assert archive[len(checks)] == expected
        checks[label] = {
            "power": float(power),
            "bound": float(bound),
            "relative_gap": float(1 - bound / power),
        }
    assert len(archive) == len(checks) + 1 and archive[-1] == "all consistent: True"
    return {"fixed_ppm": fixed, "stopping_upper_ppm": upper, "independent_q": checks}


def selection(result: Row, dev: Row, registration: Row, upper: int) -> Row:
    assert result["registration"] == registration["registration"] and result["stage"] == "selection"
    assert not result["live_authorized"] and not result["qualified"]
    protocol = registration["protocol"]
    rows: dict[str, Row] = {}
    for name, study in result["studies"].items():
        panels: list[Row] = study["panels"]
        assert study["streams"] == protocol["sizes"][name]
        accounts = [p["accounts"]["hybrid"] for p in panels]
        admitted = sum(p["campaigns"] for p in panels)
        scores = [p["scores"]["all"] for p in panels]
        scored = sum(v["hybrid"]["count"] for v in scores)
        assert scored == sum(v["K10"]["count"] for v in scores)
        assert all(
            sum(x["exposures"] for x in p["positions"]) == p["campaigns"]
            and sum(x["counts"]["hybrid"][0] for x in p["positions"]) == a["launches"]
            and sum(x["counts"]["K10"][0] for x in p["positions"]) == p["campaigns"] * 20
            for p, a in zip(panels, accounts, strict=True)
        )
        rows[name] = {
            "in_development": name in dev["studies"],
            "streams_per_panel": study["streams"],
            "panels": len(panels),
            "admissions": admitted,
            "scored": scored,
            "hybrid": sum(s["hybrid"]["correct"] for s in scores),
            "K10": sum(s["K10"]["correct"] for s in scores),
            "launches": sum(a["launches"] for a in accounts),
            **{key: max(a[key] for a in accounts) for key in ("prefix", "window", "maximum")},
        }
    assert sum(s["admissions"] for s in rows.values()) == protocol["campaigns"]
    mix = rows["mixed"]
    assert (
        mix["panels"] == 1 and mix["scored"] == mix["admissions"] == 432 * mix["streams_per_panel"]
    )
    # Illustrative, single-comparison hurdle for independent stream means in [0,1].
    radius = math.sqrt(math.log(20) / (2 * mix["streams_per_panel"]))
    score = mix["hybrid"] / mix["scored"]
    return {"studies": rows, "hoeffding_lower": score - radius, "hurdle": upper / PPM + radius}


def compare(panel: Row, c: Row, k: Row) -> Row:
    """Rebuild the selection score without confusing 'matched' and fitted K10."""
    draws = k["draws_per_split"]
    assert k["launches"] == 20 and k["units_per_one"] == PPM
    out: Row = {}
    for pos in panel["positions"]:
        key = pos["key"].removeprefix("loss_curve/")
        _, tasks, _, q = key.split("/")
        side = "BLOCK" if q == "5" else "PASS"
        i = 2 if q == "5" else 1
        cell = k["cells"][key]
        limits = c["results"][key]
        den = cell["target_denominators"]
        assert den == ({"PASS": 40, "BLOCK": 40} if tasks == "100" else {"PASS": 72, "BLOCK": 50})
        assert side == cell["correct"] and F(limits["alpha"]) == F(1, den[side])
        upper = limits["fixed"]["10"][1]
        validation = cell["validation"][side]
        alt = cell["alternative"][side]
        counts = pos["counts"]
        assert pos["exposures"] == 14400 and key not in out
        out[key] = {
            "side": side,
            "upper_ppm": upper,
            "target_denominator": den[side],
            "hybrid_correct": counts["hybrid"][i],
            "hybrid_launches": counts["hybrid"][0],
            "raw_correct": counts["K10"][i],
            "raw_minus_upper": counts["K10"][i] / pos["exposures"] - upper / PPM,
            "dev_raw_lower_minus_upper_ppm": alt["raw_interval"][0] - upper,
            "dev_raw_boundary_ratio": validation["raw"] * den[side] / draws,
            "dev_raw_boundary_lower_ratio": validation["raw_interval"][0] * den[side] / PPM,
            "dev_fitted_correct": alt["matched"] / draws,
        }
    assert out.keys() == k["cells"].keys() == c["results"].keys()
    for name, field in (("hybrid", "hybrid_correct"), ("K10", "raw_correct")):
        assert sum(x[field] for x in out.values()) == panel["scores"]["all"][name]["correct"]
    quarters: Row = {}
    for q in (2, 3, 5):
        group = [row for key, row in out.items() if key.endswith(f"/{q}")]
        assert len(group) == 8
        quarters[str(q)] = {
            "hybrid": mean(x["hybrid_correct"] for x in group) / 14400,
            "raw": mean(x["raw_correct"] for x in group) / 14400,
            "launches": mean(x["hybrid_launches"] for x in group) / 14400,
            "dev_fitted": mean(x["dev_fitted_correct"] for x in group),
            "fixed_upper_ppm": math.ceil(mean(x["upper_ppm"] for x in group)),
        }
    fitted = {
        side: sum(
            x["validation"][side]["matched"] * x["target_denominators"][side] > draws
            for x in k["cells"].values()
        )
        for side in ("PASS", "BLOCK")
    }
    return {
        "mixed_14400_per_cell": out,
        "by_quarter": quarters,
        "dev_draws_per_split": draws,
        "dev_fitted_above_target_24": fitted,
    }


def levers(oc: Row, z: Row) -> Row:
    groups: Row = {}
    for label, side in (("unchanged", "pass"), ("regression", "block")):
        for delta, rounds in product(("1/10", "1/20"), (5, 10)):
            rows: list[Row] = [r[f"R{rounds}"] for r in oc[label] if r["delta"] == delta]
            assert len(rows) == 9
            summary: Row = {}
            for model in ("independent", "coupled", "stakes8", "fixed_z_independent"):
                summary[model] = {
                    "power": mean(r[model][side] for r in rows),
                    "mean_pairs": mean(r[model].get("expected_pairs", N * rounds) for r in rows),
                }
            summary["lower_when_coupled"] = sum(
                r["coupled"][side] < r["independent"][side] for r in rows
            )
            groups[f"{label} {delta} R{rounds}"] = summary
    rates: list[float] = [row["z_false_pass"] for row in z["rows"]]
    assert len(rates) == 36 and math.isclose(mean(rates), z["mean_z_false_pass"])
    assert max(rates) == z["max_z_false_pass"]
    return {"groups": groups, "z_boundary_mean": mean(rates), "z_boundary_max": max(rates)}


def z_counterexample() -> F:
    """Four sure losses, one Bernoulli loss, 84 ties on the five-point boundary."""
    threshold = F(89, 20)
    loss = threshold - 4
    chance = F(0)
    for count in range(6):
        # Multiply suite-wide estimate and standard error by the suite size.
        diff = threshold - 4 - F(count, 5)
        variance = F(count * (5 - count), 5**2 * 4)
        if diff > 0 and diff**2 > F(196, 100) ** 2 * variance:
            chance += math.comb(5, count) * loss**count * (1 - loss) ** (5 - count)
    return chance


def examples(oc: Row) -> Row:
    default = (F(1, 4), F(1, 2))
    grid = tuple(F(x) for x in ("1/32", "1/16", "1/8", "1/4", "1/2", "3/4", "7/8", "15/16"))
    times: dict[str, int] = {}
    for name, stakes in (("default", default), ("grid", grid)):
        plan = SuiteRule(F(1, 20), F(1, 10), stakes, 10, 9, 1)
        check_rule_plan(plan)
        result = operating_characteristics([(F(1), F(0), F(0))] * 10, plan)
        assert result.p_block == 1
        times[name] = int(result.expected_pairs)
    baseline, candidate = "Ante__Gemini-3.1-Pro-Preview", "clnkr__GPT-5.5"
    record = next(
        x for x in oc["regression"] if x["baseline"] == baseline and x["candidate"] == candidate
    )
    assert record["delta"] == "1/20"
    counts = {s.name: s.n_pass for s in load()[1]}
    blocks: dict[str, float] = {}
    for model in ("independent", "coupled"):
        laws: list[tuple[F, F, F]] = []
        for a, b in zip(counts[baseline], counts[candidate], strict=True):
            both = F(min(a, b), K) if model == "coupled" else F(a * b, K * K)
            laws.append((F(a, K) - both, 1 - F(a + b, K) + 2 * both, F(b, K) - both))
        rule = SuiteRule(F(1, 20), F(1, 20), default, N, K)
        result = operating_characteristics(laws, rule)
        blocks[model] = float(result.p_block)
        assert blocks[model] == record["R5"][model]["block"]
    return {
        "sure_loss_pairs": times,
        "block": blocks,
        "z_boundary_false_pass": str(z_counterexample()),
    }


def challenge() -> Row:
    if not __debug__:
        raise RuntimeError("run without -O to keep all consistency checks enabled")
    c = table("bench/low_limits.json")
    s = table("bench/v4/evidence/result.json")
    d = table("bench/v4/dev/rehearsal-result.json")
    g = table("bench/v4/evidence/registration.json")
    k = table("bench/v4/k10-dev.json")
    oc = table(REVIEW + "oc_levers.json")
    z = table(REVIEW + "fixed_z_boundary.json")
    limits = ceilings(c)
    return {
        "inputs": FILES,
        "limits": limits,
        "selection": selection(s, d, g, limits["fixed_ppm"]["10"][1]),
        "k10": compare(s["studies"]["mixed"]["panels"][0], c, k),
        "levers": levers(oc, z),
        "counterexamples": examples(oc),
    }


if __name__ == "__main__":
    print(json.dumps(challenge(), indent=2, sort_keys=True, allow_nan=False))
