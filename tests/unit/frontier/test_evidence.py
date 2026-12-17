"""Check the controller bundle, registration binding and development receipts."""

from __future__ import annotations

import json
from hashlib import sha256
from math import log, sqrt
from pathlib import Path
from typing import Any

import pytest

from bench.frontier import cost_probe, online, report, selection, study, tables
from bench.night_eval_stats import Row

HERE = Path(selection.__file__).parent


def test_development_totals_and_rivals() -> None:
    evidence = HERE / "evidence"
    data = report.summarize(sorted(evidence.glob("f_*.json")))
    assert not data["missing"] and not data["failures"]
    assert data["policy"] == online.CANDIDATE._asdict()
    sections = data["sections"]
    assert sum(s["campaigns"] for s in sections.values()) == 1_476_672
    rivals = json.loads((evidence / "rivals.json").read_bytes())
    for name in report.PRIMARY:
        grouped = sections[name]
        alt = rivals["sections"][name]
        assert alt["tape"] == grouped["tape_sha256"]["3"]
        assert alt["charged"] <= 20 * grouped["campaigns"]
        for key, v in alt["scores"].items():
            actual = grouped["scores"][key]["methods"]["K10"]
            assert actual["count"] == v["draws"] and actual["correct"] == v["correct"]["K10"]


def test_cost_envelope() -> None:
    probe = json.loads((HERE / "evidence" / "cost_probe.json").read_bytes())
    assert probe["qualified"] is False
    assert probe["tail"] == cost_probe.TAIL
    for name, idx in cost_probe.FOCUS.items():
        r = probe["sections"][name]
        width = len(study.roster(name)[0])
        n = r["prefixes"]
        assert n == width * cost_probe.PREFIXES
        rad = sqrt(log(1 / probe["tail"]) / (2 * n))
        a, b = cost_probe.route_upper(width, r["compatible"] / n + rad, r["stable"] / n + rad)
        assert a == pytest.approx(r["hot_upper"]) and b == pytest.approx(r["local_upper"])
        assert set(map(int, r["cells"])) == set(idx)
        for cell in r["cells"].values():
            expected = (cell["total"] + b * cell["room"]) / probe["draws"]
            expected += 38 * (a + sqrt(log(1 / probe["tail"]) / (2 * probe["draws"])))
            assert expected == pytest.approx(cell["expected_upper"]) and expected < 20
    with pytest.raises(ValueError):
        cost_probe.route_upper(144, 0.1, 0.2)


def test_selection_digest_and_wrong_round(monkeypatch: pytest.MonkeyPatch) -> None:
    reg: Row = {"registration": "b" * 64, "protocol": {"round": 34}}

    def fake(number: int) -> Row:
        return {"registration": "b" * 64, "protocol": {"round": number}}

    monkeypatch.setattr(selection, "lock", fake)
    beacon: Row = dict(
        round=34,
        signature="12" * 96,
        previous_signature="31" * 96,
        randomness=sha256(bytes.fromhex("12" * 96)).hexdigest(),
    )
    index = selection.index(reg, beacon)
    assert index.bit_length() > 200
    for key, value in [
        ("round", 35),
        ("signature", "00" * 96),
        ("randomness", "00" * 32),
        ("previous_signature", ""),
    ]:
        with pytest.raises(ValueError):
            selection.index(reg, {**beacon, key: value})
    with pytest.raises(ValueError):
        selection.index({**reg, "registration": "c" * 64}, beacon)
    with pytest.raises(ValueError):
        selection.assess({})


def test_bundle_corruption_and_logical_lookups() -> None:
    raw = tables.arrays()
    with pytest.raises(ValueError):
        tables.validate(raw[:-1] + bytes([raw[-1] ^ 1]))
    np: Any = pytest.importorskip("numpy")
    rng = np.random.default_rng(808)
    control = online.control
    for n, m in ((100, 2), (100, 3), (200, 2), (200, 3)):
        for t in range(2, 20):
            for cap in {t + 1, 20}:
                for gain in (0, 10 * t):
                    loss, dp, db = map(int, rng.integers(0, 321, 3))
                    policy = online.CANDIDATE
                    a, b, v = control.decide(n, m, t, loss, gain, dp, db, policy, cap)
                    if cap == t + 1 and cap >= 9:
                        a, b = (
                            control.final_table(n, m, j, True)[int(gain > 0), d]
                            for j, d in enumerate((dp, db))
                        )
                    assert tables.choose(n, m, t, loss, gain, dp, db, policy, cap) == (a, b, v)


def test_integer_scalar_actually_runs() -> None:
    # Exercise the terminal choices without requiring installed numerical packages.
    d = online.Design("offline", 200, 2)
    stream = online.Stream()
    stream.history = [True] * 16
    outcome = stream.step(d, [[(1, 0)] * 3 + [(1, 1)] * 197] * 20)
    assert 3 <= outcome.launches <= 19 and outcome.launches + stream.credit == 20
