"""Exercise the offline study on private fixtures. No scored draws or writes."""

from __future__ import annotations

from collections import Counter
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from bench import ledger_draw
from bench import ledger_results as results
from bench import ledger_study as study
from bench.night_eval_stats import Row
from bench.slack_select import REQUIRED

SEED = sha256(b"private-ledger-unit-tests").hexdigest()


def test_registered_layout_and_disjoint_shards(tmp_path: Path) -> None:
    doc = study.read(study.REGISTRATION)
    protocol = doc["protocol"]
    assert doc["registration"] == study.digest(protocol)
    assert not protocol["eligible_for_ci"] and not protocol["trial"]
    assert (protocol["capacity"], protocol["opening"]) == (60, 0)
    for name in study.EXTRA:
        data = (study.ROOT / name).read_bytes().replace(b"\r\n", b"\n")
        assert sha256(data).hexdigest() == protocol["inputs"][name]
    cells = study.roster(False)
    assert study.digest(cells) == protocol["roster"]
    assert {k: len(v) for k, v in cells.items()} == {
        "stress": 432,
        "historical": 144,
        "other": 508,
        "outside": 236,
        "low": 432,
    }
    original = study.read(study.HERE / "apex_scored_registration.json")["protocol"]["cells"]
    full = cells["stress"] + cells["historical"] + cells["other"]
    assert Counter(map(study.encode, full)) == Counter(map(study.encode, original))
    stress = results.groups_for("stress", cells["stress"])
    assert len(stress["swap"]) == len(stress["no-swap"]) == 216
    outside = results.groups_for("outside", cells["outside"])
    assert len(outside["AB"]) == len(outside["DB"]) == 24
    assert len(set(outside["AB"]) & set(outside["DB"])) == 12
    assert len(outside["all"]) == 212  # Boundary cells are retained for cost only.
    assert set(REQUIRED) <= results.groups_for("historical", cells["historical"]).keys()
    jobs = list(study.jobs(doc, SEED, tmp_path))
    assert len(jobs) == len({j.seed for j in jobs}) == len({j.path for j in jobs}) == 5648
    assert sum(j.count for j in jobs) == protocol["draws"] == 112_960_000
    assert {j.count for j in jobs} == {20_000}
    assert not list(tmp_path.iterdir())


def test_registration_and_beacon_bound_to_inputs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for number, trial in ((0, False), (1, True), (-1, False), (True, False)):
        with pytest.raises(ValueError, match="round"):
            study.register(number, trial)
    # Isolate registration I/O from the machine's validator and historical Git objects.
    doc = study.read(study.REGISTRATION)
    number = doc["protocol"]["round"]

    def registered(round_number: int, trial: bool) -> Row:
        assert not trial and round_number == number
        return doc

    monkeypatch.setattr(study, "register", registered)
    monkeypatch.setattr(study, "REGISTRATION", tmp_path / "registration.json")
    monkeypatch.setattr(study, "BEACON", tmp_path / "beacon.json")
    assert study.main(["register", "--round", str(number)]) == 0
    assert study.main(["register", "--round", str(number)]) == 3
    assert study.main(["verify", "--round", str(number)]) == 3
    signature = b"\xa7" * 96
    randomness = sha256(signature).hexdigest()
    beacon = dict(
        registration=doc["registration"],
        round=number,
        signature=signature.hex(),
        randomness=randomness,
    )
    study.BEACON.write_bytes(study.encode(beacon))
    seed = sha256((doc["registration"] + randomness).encode("ascii")).hexdigest()
    assert study.identity(False) == (doc, seed)
    for key, value in (
        ("round", number + 1),
        ("signature", "ff" * 96),
        ("randomness", SEED),
        ("registration", SEED),
    ):
        study.BEACON.write_bytes(study.encode(beacon | {key: value}))
        with pytest.raises(ValueError, match="beacon"):
            study.identity(False)
    # Even a self-consistent hash is insufficient if a pinned setting changed.
    forged = {**doc["protocol"], "capacity": 61}
    study.REGISTRATION.write_bytes(
        study.encode(dict(protocol=forged, registration=study.digest(forged)))
    )
    with pytest.raises(ValueError, match="local inputs"):
        study.identity(False)


def test_resume_and_no_overwrite(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    job = study.Job("unit", 0, 0, 2, SEED, {}, tmp_path / "nested" / "tape.bin")
    body = bytes([3, 2, 41, 1, 2, 21, 0, 19, 1, 3])
    calls: list[str] = []

    def generate(spec: Row, seed: str, count: int) -> bytes:
        assert spec == {} and count == 2
        calls.append(seed)
        return body

    monkeypatch.setattr(ledger_draw, "generate", generate)
    assert study.execute(job) == study.execute(job) == 2
    assert study.unpack(job) == body
    with pytest.raises(FileExistsError):
        study.write_new(job.path, b"replacement")
    assert list(job.path.parent.iterdir()) == [job.path]
    with pytest.raises(ValueError, match="corrupt"):
        study.execute(replace(job, seed="00" * 32))
    raw = job.path.read_bytes()
    for damaged in (raw[:-1], raw + b"x", raw[:32] + bytes(32) + body, raw[:-1] + b"x"):
        job.path.write_bytes(damaged)
        with pytest.raises(ValueError, match="corrupt"):
            study.execute(job)
        assert job.path.read_bytes() == damaged
    assert calls == [SEED]


def test_trial_summary_and_independent_replay(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pytest.importorskip("numpy")
    group: dict[str, list[Row]] = {
        "outside": [
            dict(family="loss_curve", n=100, m=2, population="D", quarters=q, key=str(q), target=t)
            for q, t in ((2, 1), (4, None), (5, -1))
        ]
    }
    protocol = dict(trial=True, domain="unit", counts={"outside": 4}, draws=12)
    doc = dict(registration=study.digest(protocol), protocol=protocol)
    root = tmp_path / "trial" / SEED
    replayed: list[str] = []

    def generate(spec: Row, seed: str, count: int) -> bytes:
        replayed.append(seed)
        return bytes([21, 2, 9, 1, 0]) * count

    monkeypatch.setattr(ledger_draw, "generate", generate)

    def identity(trial: bool) -> tuple[Row, str]:
        assert trial
        return doc, SEED

    def roster(trial: bool) -> dict[str, list[Row]]:
        assert trial
        return group

    monkeypatch.setattr(study, "identity", identity)
    monkeypatch.setattr(study, "roster", roster)
    monkeypatch.setattr(study, "SHARD", 2)
    jobs = list(study.jobs(doc, SEED, root))
    assert len(jobs) == 6
    for job in jobs[:-1]:
        study.execute(job)
    with pytest.raises(FileNotFoundError):
        study.audit(doc, SEED, root)
    study.execute(jobs[-1])
    args = ["--trial", "--root", str(tmp_path)]
    assert study.main(["summarize", *args]) == 0
    output = root / "results.json"
    stored = study.read(output)
    assert not stored["checks"] and not stored["simulation_pass"]
    assert not stored["eligible_for_ci"] and not stored["live_authorized"]
    persistent = stored["results"]["outside"]["persistent"]
    assert persistent["2"] == dict(cuts=2, correct=2, mean=20.0)
    assert persistent["4"]["correct"] is None and persistent["5"]["correct"] == 0
    replayed.clear()
    assert study.main(["verify", *args]) == 0
    assert replayed == [min(j.seed for j in jobs)]
    stored["simulation_pass"] = True
    output.write_bytes(study.encode(stored))
    assert study.main(["summarize", *args]) == 3
    assert study.read(output)["simulation_pass"] is True

    def altered(*args: Any) -> bytes:
        return b"altered"

    monkeypatch.setattr(ledger_draw, "generate", altered)
    with pytest.raises(ArithmeticError, match="replay failed"):
        study.audit(doc, SEED, root, replay=True)


def test_projection_odd_credit_saturation_and_law_order() -> None:
    np: Any = pytest.importorskip("numpy")
    # Columns are laws. Reversing order changes admission without relabelling them.
    tape = np.array([[[19, 2, 3, 1, 1], [21, 0, 3, 1, 1]]] * 2, dtype=np.uint8)
    order = np.array([[0, 1], [1, 0]])
    verdict, cost = results.project(tape, order)
    assert verdict.tolist() == [[2, 0], [2, 1]]
    assert cost.tolist() == [[19, 21], [19, 19]]
    for cap, old in ((60, True), (0, False)):
        v, c = results.project(tape, order, cap, old)
        assert v.tolist() == [[2, 1], [2, 1]]
        assert c.tolist() == [[19, 19], [19, 19]]
    with pytest.raises(ValueError, match="permutation"):
        results.project(tape, np.array([[1, 1], [0, 1]]))
    with pytest.raises(ValueError, match="configuration"):
        results.project(tape, order, 61)
    series = np.array([[[3, 0, 3, 0, 1]] * 4 + [[41, 2, 3, 0, 1]] * 4], dtype=np.uint8)
    v, c = results.project(series, np.arange(8)[None, :])
    assert v[0, 4:].tolist() == [2, 2, 1, 1]
    assert c[0, 4:].tolist() == [41, 41, 37, 21]


def test_stream_contrasts_and_malformed_tapes(monkeypatch: pytest.MonkeyPatch) -> None:
    np: Any = pytest.importorskip("numpy")
    cells = [dict(n=100, m=2, target=t) for t in (1, -1)]
    data = np.array(
        [
            [[3, 2, 11, 1, 0], [5, 0, 11, 1, 2]],  # two wins
            [[3, 3, 11, 1, 2], [5, 2, 11, 1, 0]],  # two losses
            [[3, 2, 11, 1, 2], [5, 1, 11, 1, 3]],  # two ties
        ],
        dtype=np.uint8,
    )
    monkeypatch.setattr(study, "BLOCK", 2)
    saved = results.summarize("low", cells, data, SEED)
    contrast = saved["limits"]["vs_K10"]
    assert (contrast["sum"], contrast["squares"], contrast["streams"]) == (0, 8, 3)
    all_arms = saved["groups"]["all"]
    assert all_arms["ledger"] == dict(
        correct=3, wrong=1, errors=1, launches=24, cut=0, draws=6, rate=0.5, mean=4.0
    )
    assert all_arms["K10"]["launches"] == 120 and all_arms["slack_stop"]["launches"] == 66
    assert saved["cells"][0]["counts"] == [0, 0, 2, 1]
    with pytest.raises(ValueError, match="grid"):
        results.summarize("low", cells, data.astype(np.int16), SEED)
    for column, value in ((0, 4), (0, 43), (2, 1), (1, 4), (3, 4), (4, 4)):
        corrupted = data.copy()
        corrupted[-1, 0, column] = value
        with pytest.raises(ValueError, match=r"stop|verdict"):
            results.summarize("low", cells, corrupted, SEED)


def test_boundary_directions_never_enter_power() -> None:
    np: Any = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    cells = [
        dict(n=n, m=2, target=t, layout=layout)
        for n, t, layout in (
            (200, None, "independent"),
            (100, 1, "taskwise"),
            (200, -1, "whole_round"),
        )
    ]
    data = np.array([[[19, 2, 5, 0, 1]] * 3] * 2, dtype=np.uint8)
    summary = results.summarize("other", cells, data, SEED)
    boundary, fixed, whole = summary["cells"]
    assert [(e["code"], e["allowed"]) for e in boundary["error"]] == [(2, 1 / 72), (0, 1 / 50)]
    assert [(e["code"], e["allowed"]) for e in fixed["error"]] == [(0, 1 / 40)]
    assert "error" not in whole and boundary["hist"][19] == 2
    ledger = summary["groups"]["all"]["ledger"]
    assert ledger["draws"] == 4 and ledger["correct"] == ledger["wrong"] == 2


def test_qualification_thresholds_and_missing_families() -> None:
    # The cost and error ceilings are inclusive. Superiority and retention are strict.
    fixture: Row = {
        "stress": dict(
            cells=[dict(upper=20.0) for _ in range(432)],
            limits=dict(vs_K10=dict(lower=0.01), retention=dict(lower=0.0)),
        ),
        "other": dict(cells=[dict(upper=19.0) for _ in range(508)]),
        "historical": dict(
            cells=[dict(upper=19.0, guard=dict(lower=-0.009)) for _ in range(144)],
            limits={name: dict(lower=0.001) for name in REQUIRED},
        ),
        "low": dict(limits=dict(retention=dict(lower=0.0))),
    }
    synthetic = fixture["stress"]["cells"] + fixture["other"]["cells"]
    for i in range(556):
        synthetic[i]["error"] = [
            dict(upper=0.025, allowed=0.025) for _ in range(2 if i < 92 else 1)
        ]
    assert all(results.checks(fixture).values())
    synthetic[0]["upper"] = 20.0001
    synthetic[0]["error"][0]["upper"] = 0.0251
    fixture["historical"]["cells"][0]["guard"]["lower"] = -0.01
    fixture["historical"]["limits"][REQUIRED[0]]["lower"] = 0.0
    fixture["stress"]["limits"]["vs_K10"]["lower"] = 0.0
    for key in ("stress", "low"):
        fixture[key]["limits"]["retention"]["lower"] = -0.01
    assert {k for k, ok in results.checks(fixture).items() if ok} == {"window", "cap"}
    synthetic[0]["error"].pop()
    with pytest.raises(ValueError, match="incomplete"):
        results.checks(fixture)


def test_only_float_values_have_a_tolerance() -> None:
    current = dict(draws=1, flags=[False], value=0.0)
    assert study.equivalent(current | {"value": 1e-12}, current)
    for change in (
        {"draws": True},
        {"flags": [0]},
        {"value": 0},
        {"value": 1.01e-12},
        {"value": float("nan")},
        {"extra": 2},
    ):
        assert not study.equivalent(current | change, current)
