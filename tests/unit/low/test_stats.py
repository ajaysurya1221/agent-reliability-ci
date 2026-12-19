"""Synthetic tapes only. No selection or evaluation draws are used."""

from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from arci.launch_ledger import advance, check_windows, limit
from bench import ledger_study, low_audit, low_replay, low_stats, low_study, night_eval_stats
from bench.night_eval_stats import Row


def _toy(name: str, cells: list[Row], repeats: int = 1) -> Row:
    np: Any = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    summary = low_stats.Stats(name, cells)
    width = len(cells)
    order = np.tile(np.arange(width), (2, 1))
    order[1] = order[1, ::-1]
    hit = np.tile([1 + (c["target"] or 0) for c in cells], (2, 1))
    inc = np.ones_like(hit)
    cost = inc * 19
    cut = inc == 0
    diagnostics = {}
    if name in ("low", "boundary"):
        diagnostics = {k: inc for k in low_stats.DIAGNOSTICS}
    # The differences cancel within each pair of streams but are perfectly
    # correlated across columns. Using individual campaigns would understate SE.
    k10 = hit.copy()
    k10[0] = inc[0]
    for _ in range(repeats):
        summary.add(cost, hit, cut, cost, inc, cost, inc, k10, diagnostics, order)
    result = summary.finish()
    result["active"] = width * 2 * repeats
    if name in ("stress", "historical", "other", "low"):
        count = 2 * repeats * width
        draws = result["groups"]["all"]["candidate"]["draws"]
        result["unconditional"] = dict(
            correct=draws,
            wrong=0,
            errors=0,
            draws=draws,
            rate=1.0,
            campaigns=count,
            launches=19 * count,
            mean=19.0,
            peak=19.0,
        )
    if name == "boundary":
        result["enabled"] = deepcopy(result["cells"])
    return result


def test_stream_units_and_attribution() -> None:
    cells = low_study.roster()["low"][:8]
    s = _toy("low", cells, 20)
    gap = s["limits"]["vs_K10"]
    assert gap["sum"] == 160 and gap["squares"] == 1280 and gap["streams"] == 40
    assert gap["gap"] == 0.5
    radius = night_eval_stats.bernstein(160, 1280, 40, 16, 0.015 / 162) / 8
    assert gap["lower"] == pytest.approx(0.5 - radius)
    assert gap["upper"] == pytest.approx(0.5 + radius)
    assert s["limits"]["attribution"]["gap"] == 0.25
    assert s["limits"]["prior_deficit"]["gap"] == 0.5
    assert s["cells"][0]["paired"]["K10"] == dict(wins=20, losses=0, ties=20)
    assert s["groups"]["all"]["candidate"]["rate"] == 1
    assert s["classification"] == "unresolved"
    assert not s["attribution"]


@pytest.mark.parametrize("level", ["parity", "superiority", "unresolved"])
def test_equivalence_and_diagnostic_separation(level: str) -> None:
    np: Any = pytest.importorskip("numpy")
    cell = low_study.roster()["low"][0]
    summary = low_stats.Stats("low", [cell])
    order = np.zeros((2_000, 1), dtype=np.int16)
    paid = order + 19
    inc = order + 1
    correct = inc + cell["target"]
    k10 = correct.copy()
    candidate = correct.copy()
    if level == "superiority":
        k10[:200] = 1
    if level == "unresolved":
        candidate[:200] = 1
    diagnostics = {k: inc for k in low_stats.DIAGNOSTICS}
    for _ in range(30):
        summary.add(paid, candidate, order > 0, paid, inc, paid, inc, k10, diagnostics, order)
    result = summary.finish()
    assert result["classification"] == level
    assert result["attribution"]
    assert result["limits"]["vs_prior"]["lower"] > 0
    assert result["limits"]["vs_K10"]["streams"] == 60_000


def test_projection_follows_opening_credit_only() -> None:
    np: Any = pytest.importorskip("numpy")
    order = np.array([[0, 1, 2, 3, 4, 5, 6, 7], [7, 6, 5, 4, 3, 2, 1, 0]])
    packed = np.empty((2, 8, 12), dtype=np.uint8)
    packed[:] = [5 * k + 4 for k in range(9, 20)] + [102]
    packed[:, 0] = 8  # ERROR at three charges, no savings
    packed[:, 2:6] = 7
    cost, codes, cut = low_replay.project(packed, order)
    assert list(cost[0, :2]) == [3, 19]
    assert list(codes[0, :2]) == [3, 1]
    for i, path in enumerate(order):
        credit = 0
        for j in path:
            deadline = (limit(credit) - 1) // 2
            r, v = divmod(int(packed[i, j, deadline - 9]), 5)
            assert cost[i, j] == 1 + 2 * r and codes[i, j] == (1 if v == 4 else v)
            assert cut[i, j] == (v == 4)
            credit = advance(credit, int(cost[i, j]), earn=v != 3)
        assert check_windows(cost[i, path].tolist()) <= 60
    packed[0, 0, -1] = 104
    with pytest.raises(ValueError, match="deadline"):
        low_replay.project(packed, order)


def test_inadmissible_streams_are_rejected() -> None:
    np: Any = pytest.importorskip("numpy")
    summary = low_stats.Stats("other", [dict(n=100, m=2, target=1, layout="taskwise")] * 8)
    order = np.arange(8)[None, :]
    inc = np.ones_like(order)
    paid = inc * 19
    cut = inc == 0

    def feed(candidate: Any, codes: Any) -> None:
        summary.add(candidate, codes, cut, paid, inc, paid, inc, inc, {}, order)

    with pytest.raises(ValueError, match="prefix"):
        feed(inc * 21, inc)
    with pytest.raises(ValueError, match="window"):
        feed(np.array([[3, 3, 3, 3, 41, 41, 41, 3]]), inc)
    with pytest.raises(ValueError, match="admission"):
        feed(np.array([[3, 21, 3, 3, 3, 3, 3, 3]]), inc * 3)
    with pytest.raises(ValueError, match="stop"):
        feed(inc * 20, inc)
    order[0, 0] = 1
    with pytest.raises(ValueError, match="permutation"):
        feed(paid, inc)


def test_history_uses_previous_sixteen_and_own_bank() -> None:
    np: Any = pytest.importorskip("numpy")
    order = np.arange(20)[None, ::-1]
    path = order[0]
    compatible = np.zeros_like(order, dtype=np.uint8)
    compatible[0, path[:12]] = 1
    base = np.full((1, 20, 2), 1, dtype=np.uint8)
    base[:, :, 0] = 19
    base[0, path[17]] = (41, 2)
    packed = np.empty((1, 20, 12), dtype=np.uint8)
    packed[:] = [5 * k + 4 for k in range(9, 20)] + [102]
    chosen = low_replay.eligible(compatible, order)
    assert chosen[0, path].tolist() == [False] * 16 + [True] + [False] * 3
    cost, code, cut = low_replay.project(packed, order, compatible, base)
    assert cost[0, path[:18]].tolist() == [19] * 16 + [35, 21]
    assert cut[0, path[16]] and cut[0, path[17]] and code[0, path[17]] == 1
    # Change the current and all subsequent bits. The current ceiling and
    # policy are frozen, while the following decision can now change.
    compatible[0, path[16:]] = 1
    packed[0, path[17:]] = 12
    changed = low_replay.project(packed, order, compatible, base)
    for before, after in zip((cost, code, cut), changed, strict=True):
        assert np.array_equal(before[0, path[:17]], after[0, path[:17]])
    assert changed[0][0, path[17]] == 5
    base[0, path[1], 0] = 3
    with pytest.raises(ValueError, match="prefix"):
        low_replay.project(packed, order, compatible, base)


def test_full_grid_and_independent_audit(monkeypatch: pytest.MonkeyPatch) -> None:
    grid = low_study.roster()

    def registered(_report: Row) -> dict[str, list[Row]]:
        return grid

    monkeypatch.setattr(low_audit, "registered", registered)
    monkeypatch.setattr(low_audit, "COUNTS", dict.fromkeys(grid, 2))
    results = {k: _toy(k, cells) for k, cells in grid.items()}
    checks = low_stats.check(results)
    report = dict(
        trial=False,
        live_authorized=False,
        eligible_for_ci=False,
        tapes="b" * 64,
        policy="a" * 64,
        results=results,
        checks=checks,
        simulation_pass=all(checks.values()),
    )
    assert low_audit.audit(report) == checks and not report["simulation_pass"]
    boundary = results["boundary"]["cells"]
    enabled = results["boundary"]["enabled"]
    assert enabled[0]["error"][0]["upper"] == pytest.approx(
        night_eval_stats.cp_upper(0, 2, 0.015 / 712)
    )
    with monkeypatch.context() as m:
        for section in results.values():
            for row in section["cells"] + section.get("enabled", []):
                for event in row.get("error", []):
                    m.setitem(event, "upper", 0.0)
        assert low_stats.check(results)["directions"]
        m.setitem(enabled[-1]["error"][1], "upper", 0.9)
        assert not low_stats.check(results)["directions"]
    assert [len(r["intervals"]) for r in boundary] == [7] * 8 + [1] * 8
    assert boundary[0]["intervals"]["K10"][0]["upper"] == pytest.approx(
        night_eval_stats.cp_upper(0, 2, 0.005 / 258)
    )
    with monkeypatch.context() as m:
        m.setitem(results["other"]["unconditional"], "peak", 2.0)
        with pytest.raises(ValueError, match="unconditional"):
            low_audit.audit(report)
    with monkeypatch.context() as m:
        m.setitem(results["low"]["limits"]["retention"], "squares", 0)
        with pytest.raises(ValueError, match="moment"):
            low_audit.audit(report)
    with monkeypatch.context() as m:
        m.setitem(boundary[0]["intervals"]["K10"][0], "upper", 0.0)
        with pytest.raises(ValueError, match="intervals"):
            low_audit.audit(report)
    results["low"]["attribution"] = True
    assert low_stats.check(results) == checks
    with pytest.raises(ValueError, match="attribution"):
        low_audit.audit(report)
    limits = results["low"]["limits"]["vs_K10"]
    for lo, hi, expected in (
        (-0.01, 0.0, False),
        (-0.009, 0.01, False),
        (-0.009, 0.009, True),
        (0.001, 0.03, True),
    ):
        limits.update(lower=lo, upper=hi)
        assert low_stats.check(results)["low_parity_or_lead"] is expected


def test_record_layout_hash_and_counterfactual_policies(monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    cell = dict(n=100, m=2, target=1, layout="taskwise")
    seed = "cd" * 32
    job = ledger_study.Job("other", 0, 0, 2, seed, cell, Path("unused"))
    doc = dict(protocol=dict(finalists=["A", "B"], counts=dict(other=2)))
    from bench import low_policy

    monkeypatch.setattr(
        low_policy,
        "RULES",
        dict(A=SimpleNamespace(history=False), B=SimpleNamespace(history=False)),
    )
    body = bytes([41, 2] + [1] * 7 + [49] + [7] * 11 + [7] * 12) * 2
    digest = sha256(bytes.fromhex(seed) + body).hexdigest()
    monkeypatch.setattr(low_study, "roster", lambda: {"other": [cell]})

    def jobs(*_args: object) -> list[ledger_study.Job]:
        return [job]

    def unpack(_job: ledger_study.Job) -> bytes:
        return body

    monkeypatch.setattr(low_study, "jobs", jobs, raising=False)
    monkeypatch.setattr(low_study, "unpack", unpack, raising=False)
    result = low_replay.report(doc, seed, Path("unused"), digest)
    a = result["A"]["other"]["groups"]["all"]
    assert a["candidate"]["cut"] == 2 and a["prior"]["cut"] == 2
    assert result["B"]["other"]["groups"]["all"]["candidate"]["correct"] == 2
    assert result["B"]["other"]["unconditional"] == dict(
        correct=2, wrong=0, errors=0, draws=2, rate=1.0, campaigns=2, launches=6, mean=3.0, peak=3.0
    )
    with pytest.raises(ValueError, match="changed tapes"):
        low_replay.report(doc, seed, Path("unused"), "00" * 32)


def test_routed_boundary_checks_both_policies(monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    from bench import low_policy

    monkeypatch.setattr(low_policy, "RULES", dict(routed=SimpleNamespace(history=True)))
    cells = low_study.roster()["boundary"]
    records = [
        ledger_study.Job("boundary", i, 0, 2, ledger_study.digest(i), cell, Path("unused"))
        for i, cell in enumerate(cells)
    ]
    body = bytes([19, 1] + [1] * 7 + [128 + 12] + [12] * 11) * 2
    digest = sha256(b"".join(bytes.fromhex(job.seed) + body for job in records)).hexdigest()

    def jobs(*_args: object) -> list[ledger_study.Job]:
        return records

    def unpack(_job: ledger_study.Job) -> bytes:
        return body

    monkeypatch.setattr(low_study, "roster", lambda: {"boundary": cells})
    monkeypatch.setattr(low_study, "jobs", jobs)
    monkeypatch.setattr(low_study, "unpack", unpack)
    doc = dict(protocol=dict(finalists=["routed"], counts=dict(boundary=2)))
    result = low_replay.report(doc, "ab" * 32, Path("unused"), digest)["routed"]["boundary"]
    assert result["active"] == 0
    assert all(c["counts"]["candidate"] == [0, 2, 0, 0] for c in result["cells"])
    assert all(c["counts"]["candidate"] == [0, 0, 2, 0] for c in result["enabled"])
