"""Independent high-precision verification of all displayed inequalities."""

from __future__ import annotations

import json
from decimal import Decimal as D
from decimal import localcontext
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
from pathlib import Path

import pytest

from bench import night_information as ni


def converted(x: F) -> D:
    return D(x.numerator) / D(x.denominator)


def binary(s: D, alpha: D) -> D:
    first = s * (s / alpha).ln() if s else D(0)
    second = (1 - s) * ((1 - s) / (1 - alpha)).ln() if s < 1 else D(0)
    return first + second


def test_every_bound_has_an_explicit_admissible_witness() -> None:
    path = Path(__file__).parents[3] / "bench" / "night_information.json"
    study = json.loads(path.read_bytes())
    code = path.with_suffix(".py").read_bytes().replace(b"\r\n", b"\n")
    assert study["source_sha256"] == sha256(code).hexdigest()
    assert ni.report() == study
    assert sum(D(r["power_upper"]) < D("0.94") for r in study["rows"]) == 13
    assert sum(D(r["power_upper_025"]) < D("0.94") for r in study["rows"]) == 12
    assert not study["eligible_for_ci"] and study["order"] == ["10", "01", "11", "00"]
    assert study["paired_rounds"] == "19/2" and study["target"] == "47/50"
    expect = set(product((100, 200), (2, 3), (10, 20, 30, 35, 40, 50, 55, 60, 70, 80), (0, 8)))
    with localcontext() as ctx:
        ctx.prec = 72
        for r in study["rows"]:
            n, m, v, j = (r[k] for k in ("n", "m", "noise", "j"))
            expect.remove((n, m, v, j))
            p, q = ([F(x) for x in row] for row in (r["p"], r["q"]))
            assert len(p) == len(q) == 4 and min(p + q) > 0
            assert sum(p) == sum(q) == 1
            # Recompute the joint law from all 2,000 generator states.
            pairs = [(x < 1600, v + 5 * j * m <= x < 1600 + v) for x in range(2000)]
            assert p == [
                F(pairs.count((bool(a), bool(b))), 2000)
                for a, b in ((1, 0), (0, 1), (1, 1), (0, 0))
            ]
            assert p[0] - p[1] == F(j * m, 400)
            assert q[0] - q[1] == F(m, 100) and p[2] * q[3] == p[3] * q[2]
            assert r["direction"] == ("PASS" if j == 0 else "BLOCK")
            alpha = F(1, 40) if n == 100 else F(1, 72 if j == 0 else 50)
            assert F(r["alpha"]) == alpha
            divergence = sum(
                (converted(a) * converted(a / b).ln() for a, b in zip(p, q, strict=True)), D(0)
            )
            task_upper = D(r["task_kl_upper"])
            assert 0 < divergence <= task_upper < divergence + D("2e-15")
            information = D(r["information_upper"])
            assert information == task_upper * n * D("9.5")
            for suffix, a in (("", converted(alpha)), ("_025", D("0.025"))):
                power = D(r["power_upper" + suffix])
                assert a <= power <= 1
                if power < 1:
                    assert binary(power, a) > information
                assert binary(power - D("1e-8"), a) <= information + D("1e-15")
                exact = 1 + 2 * binary(D("0.94"), a) / (n * divergence)
                lower = D(r["launches_lower_94" + suffix])
                assert exact - D("2e-8") < lower <= exact
            assert D(r["power_upper"]) <= D(r["power_upper_025"])
            assert D(r["launches_lower_94"]) >= D(r["launches_lower_94_025"])
        assert not expect


def test_explicit_ceiling_and_inverse_budget() -> None:
    example = ni.cell(100, 2, 80, 8)
    assert example["p"] == ["2/25", "1/25", "18/25", "4/25"]
    assert D("0.6187") < D(example["power_upper"]) < D("0.6188")
    assert D("38.84") < D(example["launches_lower_94"]) < D("38.85")
    with pytest.raises(ValueError):
        ni.cell(100, 2, 80, 4)
    with pytest.raises(ValueError):
        ni.cell(50, 2, 80, 8)


def test_rational_log_enclosures() -> None:
    with localcontext() as ctx:
        ctx.prec = 72
        for x in (F(1), F(2), F(1, 2), F(37, 5), F(1, 10**20), F(10**20), F(10**30 - 1, 10**30)):
            lo, hi = ni.log_interval(x)
            assert converted(lo) <= converted(x).ln() <= converted(hi)
            assert hi - lo < F(1, 10**15)
    with pytest.raises(ValueError):
        ni.log_interval(F(0))
