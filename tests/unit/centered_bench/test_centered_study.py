"""Lock, resampling and reference parity checks for the offline centered study."""

from __future__ import annotations

from hashlib import sha256
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path

import pytest

from arci.centered import DESIGNS
from arci.change_tuned import TunedState, build_rule
from bench.centered_compare import primary, stop, summarize, validate
from bench.centered_dev import SETS
from bench.centered_paths import paths
from bench.centered_worlds import POWER, Result, agentstats, draw, independent, seed
from bench.sparse_arrays import Design
from bench.tuned.archive import read
from bench.tuned.competitor import Gate

ROOT = Path(__file__).parents[3]
D = Design("test", 100, 2)
HAS_NUMPY = pytest.mark.skipif(find_spec("numpy") is None, reason="validator NumPy unavailable")


def test_registration_and_choices() -> None:
    fixture = read(ROOT / "bench" / "centered_lock.json")
    validate(fixture)
    earlier = read(ROOT / "bench" / "centered_dev_initial.json")
    for key, variants in earlier["development"].items():
        for v, data in variants.items():
            assert fixture["development"][key][v] == data
    for n, m in SETS:
        selected = fixture["policies"][f"{n}:{m}"]
        assert DESIGNS[n, m] == (selected["variant"], selected["stop_after"])
        assert fixture["development"][f"{n}:{m}"][selected["variant"]]["max_mean"] <= 19.5
    fixture["policies"]["100:2"]["stop_after"] -= 1
    with pytest.raises(ValueError):
        validate(fixture)
    with pytest.raises(ValueError):
        primary([])
    streams = {
        seed(D, s, stage) for s in POWER for stage in ("dev", "confirm", "verify", "transfer")
    }
    assert len(streams) == 4 * len(POWER)


@pytest.mark.usefixtures("archived_float_sums")
def test_receipts_account_for_every_draw() -> None:
    folder = ROOT / "bench"
    lock = (folder / "centered_lock.json").read_bytes().replace(b"\r\n", b"\n")
    fingerprints = {sha256(text).hexdigest() for text in (lock, lock.replace(b"\n", b"\r\n"))}
    draws: set[str] = set()
    for label, size in (("results", 32), ("boundary", 8), ("stress", 64), ("transfer", 64)):
        artifact = read(folder / f"centered_{label}.json")
        assert artifact["lock_sha256"] in fingerprints
        assert len(artifact["cells"]) == size
        for c in artifact["cells"]:
            assert c["draw_sha256"] not in draws
            draws.add(c["draw_sha256"])
            for r in c["results"].values():
                assert r["PASS"] + r["BLOCK"] + r["INC"] == c["reps"]
                if "correct" in r:
                    lead = c["results"]["selected"]["correct"] - r["correct"]
                    assert lead == r["only_selected"] - r["only_other"]
        if label == "results":
            assert primary(artifact["cells"]) == artifact["primary"]


@HAS_NUMPY
def test_persistent_changes_keep_task_identity() -> None:
    np = import_module("numpy")
    rng = np.random.default_rng(25)
    panel = np.ones((32, 2, 100), bool)
    panel[:, :, 80:] = False
    for s in ("swap_zero", "conc_det_2m", "conc_det_m"):
        a, b = draw(D, s, panel, rng, 80)
        assert np.all(a == panel[0, 0])
        assert np.all(b == b[:, 0:1, :])
        assert np.all((a & ~b).sum(2) == (2 if s == "conc_det_m" else 4))
        assert np.all((~a & b).sum(2) == (4 if s == "swap_zero" else 0))
    assert panel.sum() == 32 * 2 * 80
    with pytest.raises(ValueError):
        draw(D, "swap_zero", ~np.zeros_like(panel), rng, 1)
    with pytest.raises(ValueError):
        draw(D, "typo", panel, rng, 1)


@HAS_NUMPY
def test_boundary_enumeration() -> None:
    np = import_module("numpy")

    class Stub:
        @staticmethod
        def integers(low: int, high: int, size: tuple[int, ...], *, dtype: object) -> object:
            assert low == 0 and high == 200
            raw = np.arange(high, dtype=dtype).reshape(size[0], size[1], 1)
            return np.repeat(raw, size[2], axis=2)

    for n, m in SETS:
        d = Design("test", n, m)
        for noise in (1, 6):
            # Enumerating 200 atoms once uses 10x20=200, so tile in the task dimension.
            a, b = independent(d, noise, Stub(), 10)
            assert np.all((a & ~b).sum((0, 1)) == noise + 2 * m)
            assert np.all((~a & b).sum((0, 1)) == noise)
            assert np.all(a.sum((0, 1)) == 160)


@HAS_NUMPY
def test_cap_and_paired_direction() -> None:
    np = import_module("numpy")
    r = Result(np.array([1, -1, 1, 0]), np.array([3, 21, 23, 25]))
    selected = stop(r, 10)
    assert selected.verdict.tolist() == [1, -1, 0, 0]
    assert selected.launches.tolist() == [3, 21, 21, 21]
    report = summarize({"selected": selected, "other": r}, 1)
    assert report["selected"]["above20"] == 3
    assert report["other"]["only_other"] == 1
    assert report["other"]["only_selected"] == 0


@HAS_NUMPY
def test_selected_and_sparse_exact_replays() -> None:
    np = import_module("numpy")
    rng = np.random.default_rng(70)
    a, b = independent(D, 6, rng, 24)
    b[:12, :, :5] = ~a[:12, :, :5]
    for v in ("sparse", "centered", "stable"):
        _, checked = paths(D, v, a, b, checks=24)
        assert checked == 24


@HAS_NUMPY
def test_registered_kernel_stops_match_selected() -> None:
    np = import_module("numpy")
    rng = np.random.default_rng(68)
    for (n, m), (variant, cap) in DESIGNS.items():
        d = Design("example", n, m)
        a, b = independent(d, 6, rng, 16)
        a[8:, :, :12] = True
        b[8:, :, :12] = False
        raw, _ = paths(d, variant, a, b)
        selected = stop(raw, cap)
        rule = build_rule(
            "example", [f"id-{j:03d}" for j in range(n)], 20, margin=str(d.margin), centered=True
        )
        for i in range(16):
            state = TunedState(rule)
            for x, y in zip(a[i], b[i], strict=True):
                state.step_pairs(
                    list(zip(x.astype(int).tolist(), y.astype(int).tolist(), strict=True))
                )
                if state.held or state.verdict.value != "INCONCLUSIVE":
                    break
            assert selected.launches[i] == 1 + 2 * state.round
            assert (
                selected.verdict[i]
                == {"PASS": 1, "BLOCK": -1, "INCONCLUSIVE": 0}[state.verdict.value]
            )


@pytest.mark.skipif(
    any(find_spec(x) is None for x in ("numpy", "scipy", "agentstats")),
    reason="requires pinned agentstats validator",
)
def test_comparator_parity() -> None:
    np = import_module("numpy")
    rng = np.random.default_rng(98)
    a, b = independent(D, 1, rng, 12)
    a[0] = b[0] = False
    gate = Gate()
    for k in (7, 10):
        answer = agentstats(D, a, b, gate, k, checks=len(a))
        assert np.all(answer.launches == 2 * k)
