"""Stage and tape integrity on private fixtures. No scored simulation."""

from __future__ import annotations

import gzip
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from bench import ledger_study as ls
from bench import low_study as study
from bench.night_eval_stats import Row


class _Choice:
    FINALISTS = ("first", "second")

    @staticmethod
    def select(results: Row) -> str:
        return max(results, key=lambda k: results[k]["score"])

    @staticmethod
    def policy(winner: str) -> str:
        return ls.digest(["policy", winner])


@pytest.fixture
def local(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    # Isolate validator dependencies, registrations and beacons from this checkout.
    def parent(trial: bool) -> tuple[Row, str]:
        assert not trial
        return ls.read(ls.REGISTRATION), "unused"

    def chooser(name: str) -> type[_Choice]:
        assert name == "bench.low_select"
        return _Choice

    monkeypatch.setattr(ls, "identity", parent)
    monkeypatch.setattr(study, "import_module", chooser)
    monkeypatch.setattr(study, "HERE", tmp_path)
    for name in (*study.EXTRA, "low_probe.py", "low_dev.py"):
        (tmp_path / name).write_bytes(b"x\r\ny")
    return tmp_path


def _beacon(path: Path, doc: Row) -> Row:
    number = doc["protocol"]["round"]
    signature = number.to_bytes(96, "big")
    item = dict(
        round=number,
        registration=doc["registration"],
        signature=signature.hex(),
        randomness=sha256(signature).hexdigest(),
    )
    path.write_bytes(ls.encode(item))
    return item


def test_stages_have_complete_disjoint_jobs(local: Path) -> None:
    grid = study.roster()
    assert len(grid["boundary"]) == 16 and all(c["target"] is None for c in grid["boundary"])
    assert {c["family"] for c in grid["boundary"][:8]} == {"loss_curve"}
    assert {c["family"] for c in grid["boundary"][8:]} == {"concentrated_boundary"}
    assert sum(len(v) * study.COUNTS[k] for k, v in grid.items()) == 133_440_000
    salts: set[str] = set()
    for number, stage, draws in ((0, "trial", 5304), (8_000_000, "selection", 2_384_032)):
        doc = study.register(number, stage)
        p = doc["protocol"]
        assert p["inputs"]["bench/low_tables.bin"] == sha256(b"x\r\ny").hexdigest()
        assert p["inputs"]["bench/low_probe.py"] == sha256(b"x\ny").hexdigest()
        assert "bench/low_dev.py" not in p["inputs"]
        assert p["finalists"] == list(_Choice.FINALISTS)
        assert p["draws"] == draws and p["trial"] == (stage == "trial")
        jobs = list(study.jobs(doc, "a" * 64, local))
        assert sum(j.count for j in jobs) == draws
        assert len(jobs) == len({j.path for j in jobs}) == len({j.seed for j in jobs})
        assert all(j.seed not in salts for j in jobs)
        salts.update(j.seed for j in jobs)


def test_preregistration_is_immutable(local: Path) -> None:
    for number, stage in (
        (1, "trial"),
        (0, "selection"),
        (True, "selection"),
        (1, "selection"),
        (-1, "confirmation"),
    ):
        with pytest.raises(ValueError, match=r"round|randomness"):
            study.register(number, stage)
    assert study.main(["register", "--stage", "trial", "--round", "2"]) == 3
    args = ["register", "--stage", "selection", "--round", "8000000"]
    assert study.main(args) == 0
    assert study.main(args) == 3
    doc = ls.read(local / "low_selection_registration.json")
    with pytest.raises(FileNotFoundError):
        study.identity("selection")
    path = local / "low_selection_beacon.json"
    b = _beacon(path, doc)
    assert study.identity("selection") == (
        doc,
        sha256((doc["registration"] + b["randomness"]).encode("ascii")).hexdigest(),
    )
    (local / "low_dev.py").write_text("not scored")
    assert study.identity("selection")[0] == doc
    path.write_bytes(ls.encode(dict(b, randomness="0" * 64)))
    with pytest.raises(ValueError, match="beacon"):
        study.identity("selection")
    _beacon(path, doc)
    (local / "low_probe.py").write_text("changed")
    with pytest.raises(ValueError, match="inputs"):
        study.identity("selection")


def test_confirm_only_recomputed_winner(local: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def checks(*_args: Any) -> dict[str, bool]:
        return {}

    monkeypatch.setattr(study.low_audit, "validate_results", checks)
    monkeypatch.setattr(study.low_stats, "check", checks)
    assert study.main(["register", "--stage", "selection", "--round", "8000000"]) == 0
    doc = ls.read(local / "low_selection_registration.json")
    _beacon(local / "low_selection_beacon.json", doc)
    _, seed = study.identity("selection")
    item = dict(
        registration=doc["registration"],
        trial=False,
        eligible_for_ci=False,
        live_authorized=False,
        tapes="a" * 64,
        seed=seed,
        policy=doc["protocol"]["policy"],
        selected="second",
        results={"first": {"score": 0}, "second": {"score": 1}},
    )
    path = local / "low_selection.json.gz"
    path.write_bytes(gzip.compress(ls.encode(item)))
    with pytest.raises(ValueError, match="later round"):
        study.register(8_000_000, "confirmation")
    confirm = study.register(8_000_001, "confirmation")
    p = confirm["protocol"]
    assert p["finalists"] == ["second"] and p["selection"] == ls.digest(item)
    assert p["policy"] == _Choice.policy("second")
    assert p["draws"] == 133_440_000 and len(list(study.jobs(confirm, "b" * 64, local))) == 13_344
    for field, value in (
        ("seed", "f" * 64),
        ("selected", "first"),
        ("trial", True),
        ("results", {}),
    ):
        path.write_bytes(gzip.compress(ls.encode(dict(item, **{field: value}))))
        with pytest.raises(ValueError, match="selection"):
            study.register(8_000_001, "confirmation")


def test_checkpoint_refuses_replacement(local: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    doc, seed = study.identity("trial")
    job = next(study.jobs(doc, seed, local))
    issued: list[str] = []

    def generate(_spec: Row, salt: str, count: int, names: tuple[str, ...]) -> bytes:
        issued.append(salt)
        return bytes(count * (9 + 12 * len(names)))

    monkeypatch.setattr(study.low_draw, "generate", generate)
    assert study.execute(job) == study.execute(job) == 3
    assert issued == [job.seed]
    for other in (replace(job, seed="e" * 64), replace(job, finalists=("first",))):
        with pytest.raises(ValueError, match="corrupt"):
            study.unpack(other)
    job.path.write_bytes(job.path.read_bytes()[:-1])
    with pytest.raises(ValueError, match="corrupt"):
        study.execute(job)
    assert issued == [job.seed]
