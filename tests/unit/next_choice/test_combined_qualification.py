"""Tiny offline checks for the optional four-design qualification study."""

from __future__ import annotations

import json
import sys
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from bench import combined_qualification as q
from bench import edge_predict, next_best, night_stress
from bench.centered_confirmation import Panel, Study
from bench.night_eval_stats import Row
from bench.sparse_arrays import Design
from bench.tuned.archive import dump


def key(i: int) -> str:
    return sha256(str(i).encode()).hexdigest()


def fixture() -> tuple[Study, bytes, str]:
    form = Study(
        custodian=key(-1),
        exclusions=(key(-2),),
        panels=tuple(
            Panel(
                agent=key(i),
                labels=key(i + 1),
                tasks=tuple(key(j) for j in range(i + 2, i + 202)),
                rounds=tuple(key(j) for j in range(i + 202, i + 234)),
            )
            for i in (0, 300, 600)
        ),
    )
    inv = dump(dict(reviewer=key(-3), exclusions=form.exclusions))
    return form, inv, sha256(inv).hexdigest()


@pytest.fixture(scope="module")
def sources() -> dict[str, str]:
    pins = q.rule.sources()
    assert q.digest(pins) == q.SOURCES
    assert "bench/combined_qualification.py" not in pins
    return pins


@pytest.fixture
def registered(sources: dict[str, str], monkeypatch: pytest.MonkeyPatch) -> Row:
    monkeypatch.setattr(q.rule, "sources", sources.copy)
    monkeypatch.setattr(q, "runtime", lambda: {"environment": "fixture"})
    monkeypatch.setattr(q.prior, "local_exclusions", lambda: {key(-2)})
    return q.registration(*fixture())


def test_separate_protocol_preserves_design(
    registered: Row, monkeypatch: pytest.MonkeyPatch
) -> None:
    protocol = registered["protocol"]
    assert q.digest(protocol) == registered["registration"]
    assert protocol["version"] != q.prior.VERSION
    assert protocol["cells"] == q.prior.specs() and len(protocol["cells"]) == 484
    assert protocol["methods"] == ["combined", "v7", "v7_20", "K10", "Tango", "Tango10"]
    assert protocol["alpha"] == [0.015, 0.015, 0.02]
    assert protocol["families"] == [608, 484, 88]
    assert protocol["maximum"] == 41 and protocol["mean_limit"] == 20
    assert protocol["noninferiority"] == 0.01
    assert protocol["policies"] == {q.FINAL: q.rule.decision()}
    assert q.digest(protocol["policies"][q.FINAL]) == q.SELECTION
    assert protocol["research_only"] and not protocol["eligible_for_ci"]
    assert {
        "bench/combined_qualification.py",
        "bench/next_qualification.py",
        "bench/paired_pilot.py",
        "bench/edge_predict_lock.json",
    } <= set(protocol["sources"])
    with pytest.raises(ValueError, match="changed"):
        q.guard(protocol | dict(mean_limit=21))
    with monkeypatch.context() as m:
        m.setattr(q.rule, "decision", lambda: {"100:2": key(1)})
        with pytest.raises(ValueError, match="dispatcher"):
            q.registration(*fixture())
    monkeypatch.setattr(q.rule, "sources", lambda: dict[str, str]())
    with pytest.raises(ValueError, match="dispatcher"):
        q.registration(*fixture())


def test_cli_checks_publication_before_opening_grades(
    registered: Row,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    study, inv, expected = fixture()
    form = tmp_path / "study.json"
    inventory = tmp_path / "inventory.json"
    pin = tmp_path / "pin.json"
    anchor = tmp_path / "anchor.json"
    report = tmp_path / "report.json"
    form.write_bytes(dump(study.model_dump()))
    inventory.write_bytes(inv)
    base = ["qualify", str(form), "--inventory", str(inventory), "--inventory-sha256", expected]
    monkeypatch.setattr(sys, "argv", [*base, "--out", str(pin)])
    assert q.main() == 0
    assert q.digest(json.loads(pin.read_bytes())) == q.digest(registered)
    anchor.write_bytes(
        dump(
            dict(
                registration=key(-8),
                registered_at="2026-01-01T00:00:00Z",
                seed_published="2026-01-02T00:00:00Z",
                timestamp_receipt=key(-9),
                seed=key(-10),
            )
        )
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            *base,
            "--registration",
            str(pin),
            "--anchor",
            str(anchor),
            "--labels",
            str(tmp_path),
            "--out",
            str(report),
        ],
    )

    def refuse_read(*args: Any) -> None:
        pytest.fail("grades read before checking the registration and published seed")

    monkeypatch.setattr(q.design, "load_labels", refuse_read)
    assert q.main() == 3 and not report.exists()
    pin.write_bytes(dump(registered | dict(registration=key(-8))))
    assert q.main() == 3 and not report.exists()
    pin.write_text('{"secret":1,"secret":2}', encoding="utf8")
    assert q.main() == 3 and "secret" not in capsys.readouterr().err


def counts(cell: Row, i: int, v: int = 0, cost: int = 3) -> Row:
    n = cell["reps"]
    batch = n // q.paths.BATCH
    methods = {}
    for method in q.METHODS:
        h = [0] * q.stats.HIST_SIZE
        index = (
            cost
            if method == q.FINAL
            else 20
            if method == "K10"
            else 4
            if method.startswith("Tango")
            else 3
        )
        h[index] = n
        decision = v if method == q.FINAL else 0
        methods[method] = dict(
            PASS=n * int(decision == 1),
            BLOCK=n * int(decision == -1),
            INC=n * int(decision == 0),
            launch_hist=h,
        )
    pair = [0] * 9
    pair[3 * (v + 1) + 1] = n
    return dict(
        **cell,
        methods=methods,
        draw_sha256=key(i),
        joint={q.FINAL: {k: pair.copy() for k in q.design.METHODS}},
        scalar_checks={**dict.fromkeys(q.METHODS, batch), "K10_full": 1, "combined_replay": batch},
    )


def test_all_holds_and_audits_are_preserved(registered: Row) -> None:
    p = registered["protocol"]
    rows = [counts(cell, i) for i, cell in enumerate(p["cells"])]
    report = q.summarize(rows, p)
    assert not report["pooled_endpoint_lead"]["K10"] and report["statistics_clear"]
    assert report["external_review_required"] and not report["live_authorized"]
    assert set(report["rows"][0]["costs"]) == set(q.METHODS)
    assert set(report["rows"][0]["correct"]) == set(q.METHODS)
    boundary = next(i for i, s in enumerate(p["cells"]) if s["target"] is None)
    rows[boundary] = counts(p["cells"][boundary], boundary, 1)
    rows[0] = counts(p["cells"][0], 0, cost=41)
    failed = q.summarize(rows, p)
    assert failed["failed_cells"] == [0, boundary]
    assert failed["rows"][0]["failed"] == ["cost"]
    assert failed["rows"][boundary]["failed"] == ["PASS"]
    first = rows[0]
    for name in q.design.METHODS:
        first["methods"][name].update(INC=0)
        first["methods"][name][q.stats.ORDER[first["target"] + 1]] = first["reps"]
        first["joint"][q.FINAL][name][4] = 0
        first["joint"][q.FINAL][name][4 + first["target"]] = first["reps"]
    noninferior = q.summarize(rows, p)
    assert set(noninferior["rows"][0]["failed"]) == {"cost", "K10", "v7", "v7_20"}
    rows[0] = counts(p["cells"][0], 0)
    rows[0]["joint"][q.FINAL]["Tango"][4] -= 1
    with pytest.raises(ValueError, match="unmatched"):
        q.summarize(rows, p)
    rows[0] = counts(p["cells"][0], 0)
    rows[0]["scalar_checks"]["combined_replay"] -= 1
    with pytest.raises(ValueError, match="audits"):
        q.summarize(rows, p)


@pytest.mark.parametrize(("n", "m"), [(100, 2), (100, 3), (200, 2), (200, 3)])
def test_only_committed_grades_reach_each_scorer(
    n: int, m: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    np: Any = pytest.importorskip("numpy")
    pytest.importorskip("agentstats")

    def historical(*args: Any) -> None:
        pytest.fail("external panel was replaced by historical grades")

    monkeypatch.setattr(night_stress, "panel", historical)
    spec = next(
        x
        for x in q.specs()
        if x["n"] == n and x["m"] == m and x["index"] == 1 and x["shape"] == "identical"
    )
    spec.update(reps=4, full_agentstats=False)
    seed = key(9)
    data = [np.random.default_rng(71 + i).random((32, 2, 200)) < 0.72 for i in range(3)]
    panel = data[1][:, :, :n]
    rng = np.random.default_rng(q.paths.stream(spec, q.VERSION, seed))
    d = Design("external1", n, m)
    a, b = q.v21_worlds.generate(d, "identical", panel, rng, 4)
    expected = edge_predict if (n, m) == (100, 2) else next_best
    original = expected.score
    calls: list[str] = []

    def capture(d: Design, x: Any, y: Any, checks: int) -> Any:
        assert np.array_equal(x, a) and np.array_equal(y, b)
        assert not x.flags.writeable and not y.flags.writeable
        calls.append(d.name)
        return original(d, x, y, checks=checks)

    monkeypatch.setattr(expected, "score", capture)
    raw = q.work(spec, data=data, seed=seed)
    assert calls == [d.name]
    assert (
        raw["draw_sha256"]
        == sha256(np.ascontiguousarray(a | (b.astype(np.uint8) << 1))).hexdigest()
    )
    assert q.paths.stream(spec, q.VERSION, seed) != q.paths.stream(spec, q.prior.VERSION, seed)
    assert raw["scalar_checks"]["combined_replay"] == 1
    q.stats.validate(raw, q.METHODS, (q.FINAL,))
    if (n, m) == (100, 2):

        def wrong_cost(d: Design, x: Any, y: Any, checks: int) -> Any:
            result, count = capture(d, x, y, checks)
            result.launches[-1] = 3 if result.launches[-1] != 3 else 5
            return result, count

        monkeypatch.setattr(expected, "score", wrong_cost)
        with pytest.raises(ArithmeticError, match="cost"):
            q.work(spec, data=data, seed=seed)
