"""Offline tests for release receipts, exact ablations and tamper detection."""

from __future__ import annotations

from fractions import Fraction as F
from pathlib import Path
from shutil import copyfile

import pytest

from bench.sparse_arrays import Design
from bench.tuned.archive import read, write
from bench.v8_ablation import VARIANTS, multiplier
from bench.v8_native import REQUIRED, cases
from bench.v8_release import FILES, ROOT, SEAL, decision


def test_native_report_needs_the_actual_integration_tests() -> None:
    content = "".join(f'<testcase name="{n}"/>' for n in REQUIRED)
    assert len(cases(f"<testsuite>{content}</testsuite>".encode())) == len(REQUIRED)
    with pytest.raises(ValueError, match="missing"):
        cases(b"<testsuite/>")
    for child in ("skipped", "failure", "error"):
        extra = f'<testcase name="additional"><{child}/></testcase>'
        with pytest.raises(ValueError, match="skipped or failed"):
            cases(f"<testsuite>{content}{extra}</testsuite>".encode())


@pytest.mark.parametrize("sign", (1, -1))
def test_exact_mixture(sign: int) -> None:
    d = Design("sim", 100, 2)
    prefix = [2, -2, 1, 2, -2] + 95 * [0]
    diff = [-1, 1, -1, 1, 0] + 95 * [0]

    def value(code: str) -> F:
        return F(*multiplier(code, prefix, 2, d, 82, sign, diff))

    assert value("half_plain") == (value("locked") + value("zero")) / 2
    assert all(value(v) > 0 for v in VARIANTS)
    with pytest.raises(ValueError):
        value("post_hoc")


def test_exact_replay_receipt() -> None:
    report = read(ROOT / "v8_ablation_results.json")
    assert report["lock"] == SEAL and len(report["cells"]) == 8
    for v in VARIANTS:
        rows = [shape[v] for design in report["cells"].values() for shape in design.values()]
        count = report["reps"] * 32
        assert sum(row["correct"] + row["wrong"] + row["inconclusive"] for row in rows) == count
        assert sum(row["correct"] for row in rows) / count == report["pooled"][v]["correct"]
        assert sum(row["launch_sum"] for row in rows) / count == report["pooled"][v]["mean"]


@pytest.mark.usefixtures("archived_float_sums")
def test_reproduce_release() -> None:
    receipt = decision()
    assert receipt == read(ROOT / "v8_release_results.json")
    assert sum(receipt["studies"].values()) == 10_400_000
    assert not receipt["runtime_preview"]
    assert receipt["release"] == "research only"


def test_cannot_replace_scores(tmp_path: Path) -> None:
    # Copy the narrow, non-sensitive source manifest and the reports.
    base = tmp_path / "bench"
    base.mkdir()
    for key in FILES:
        origin = ROOT / (key + ".json")
        if key == "v8_confirm":
            report = read(origin)
            report["scorecard"]["leadership"] = not report["scorecard"]["leadership"]
            write(base / origin.name, report)
        else:
            copyfile(origin, base / origin.name)
    paths = [*read(ROOT / "v8_lock.json")["sources"], "src/arci/_v8_tables.py"]
    paths.extend("bench/" + f for f in read(ROOT / "v8_protocol.json")["code_lf_sha256"])
    for path in paths:
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        copyfile(ROOT.parent / path, target)
    with pytest.raises(ValueError, match="reconstructed"):
        decision(base)
