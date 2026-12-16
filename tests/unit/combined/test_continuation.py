"""The retrospective ablation must never revise an existing decision."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path

import pytest

from bench import continuation_probe as probe


@pytest.mark.parametrize(("n", "m"), [(100, 2), (100, 3), (200, 2), (200, 3)])
def test_exact_no_retirement_prefix(n: int, m: int) -> None:
    np = pytest.importorskip("numpy")
    rng = np.random.default_rng(971 + n + m)
    d = probe.Design("test", n, m)
    a = rng.random((18, 20, n)) < 0.81
    b = a ^ (rng.random(a.shape) < 0.045)
    b[0] = a[0]
    b[1] = False
    a[1] = True
    baseline, _ = probe.rule.choose(n, m).score(d, a, b, checks=2)
    result, checks = probe.vector(d, a, b)
    assert checks >= 2
    assert result.verdict[1] == -1
    for i in range(len(a)):
        assert (result.verdict[i], result.launches[i]) == probe.complete(d, a[i], b[i])
        assert baseline.launches[i] <= result.launches[i] <= 41
        if baseline.verdict[i] != 0:
            assert (result.verdict[i], result.launches[i]) == (
                baseline.verdict[i],
                baseline.launches[i],
            )


def test_same_draws_and_cost_scope() -> None:
    path = Path(probe.__file__)
    saved = probe.read(path.with_suffix(".json"))
    assert saved["eligible_for_ci"] is False
    assert saved["report"] == probe.REPORT
    assert sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == saved["code"]
    assert saved["overall"] == probe.describe(saved["rows"])
    assert saved["overall"]["draws"] == 864_000
    scored = probe.card.unpack(probe.card.INPUT)
    assert scored["report_sha256"] == probe.REPORT
    expected = {
        probe.card.label(r): r
        for r in scored["rows"]
        if r["layout"] == "taskwise"
        and r["target"] is not None
        and not r["shape"].startswith("swap_")
    }
    assert len(expected) == len(saved["rows"]) == 72
    for point in saved["rows"]:
        r = expected.pop(point["cell"])
        assert point["draws"] == r["reps"]
        assert point["k10"] == r["metrics"]["K10"]["correct"]
        assert point["full_correct"] >= point["baseline"] == r["metrics"]["combined"]["correct"]
        assert point["full_launches"] >= point["baseline_launches"]
        assert 0 <= point["extended"] <= point["draws"]
        assert point["checks"] >= 2
