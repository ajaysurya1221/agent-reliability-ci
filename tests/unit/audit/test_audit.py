"""The audit reads observations and can never decide a change."""

from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path

import pytest

from arci.audit.diagnostics import CLEAR, FLAG, NA, adjust, diagnostics
from arci.audit.diagnostics import Test as SlotResult
from arci.audit.inputs import Options, Trial, read_arm
from arci.audit.summary import summarize
from arci.cli import main

ROOT = Path(__file__).resolve().parents[3]
REAL = ROOT / "tests/unit/integrations/real"
EXAMPLE = ROOT / "examples/terminal_bench"


def test_local_report(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    src, out, html = (tmp_path / f"private.{s}" for s in ("csv", "json", "html"))
    original = (
        "task_id,round,outcome,exception,task_checksum,started_at\n"
        "<script>,1,pass,AgentTimeoutError,X,2026-01-01T00:00:00Z\n"
        "<script>,2,fail,,Y,2026-01-01T01:00:00Z\n"
        "secret,2,error,AgentTimeoutError,Z,2026-01-01T02:00:00Z\n"
    )
    src.write_text(original)
    args = ["audit", str(src), "--json", str(out), "--html", str(html)]
    assert main(args) == 0
    doc = json.loads(out.read_bytes())
    assert doc["diagnostic_only"] and "verdict" not in doc
    arm = doc["arms"]["input"]
    assert arm["integrity"]["missing_slots"] == arm["integrity"]["varying_checksum_tasks"] == 1
    assert arm["timeouts"]["graded_as"] == {"error": 1, "pass": 1}
    assert arm["timeouts"]["status"] == FLAG
    assert arm["noise"]["rate"] == 1.0
    assert arm["planning"]["status"] == NA
    page = html.read_text("utf-8")
    assert "default-src 'none'" in page
    for response in [capsys.readouterr().out, page, out.read_text("utf-8")]:
        assert all(k not in response for k in ["<script>", "secret", "private.", "BLOCK", "PASS"])
    before = out.read_bytes()
    assert main(args) == 3
    assert main(["audit", str(src), "--json", str(src)]) == 3
    assert out.read_bytes() == before and src.read_text() == original


@pytest.mark.parametrize(
    "bad",
    [
        "",
        '{"task_id":"a","outcome":"missing"}',
        '{"task_id":"a","outcome":"pass","started_at":"2026-01-01"}',
        '{"task_id":"a","outcome":"pass","task_checksum":123}',
        '{"task_id":"a","outcome":"pass","round":true}',
        '{"task_id":"a","outcome":"pass","outcome":"fail"}',
        '{"task_id":"a","outcome":"pass"}\n{"task_id":"a","outcome":"pass"}',
    ],
)
def test_invalid_closed(tmp_path: Path, bad: str) -> None:
    source = tmp_path / "trial.jsonl"
    source.write_text(bad)
    out = tmp_path / "never.json"
    assert main(["audit", "--input", str(source), "--json", str(out)]) == 3
    assert not out.exists()


def test_bad_options(tmp_path: Path) -> None:
    a = str(EXAMPLE / "forge-opus-4.6.jsonl")
    path = str(tmp_path / "never")
    for args in [
        ["--baseline", a],
        ["--candidate", a, a],
        [a, "--input", a],
        [a, "--json", path, "--html", path],
        [a, "--provider", "x"],
        [a, "--margin", "1/1"],
        [a, "--margin", "0.02"],
        [a, "--margin", "1/2", "--margin", "1/3"],
    ]:
        assert main(["audit", *args]) == 3
    assert not Path(path).exists()


def test_partial_comparison(tmp_path: Path) -> None:
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    header = "task_id,round,outcome,task_checksum\n"
    a.write_text(header + "a,1,pass,x\nb,1,pass,\nc,1,error,\nd,1,fail,\ne,1,fail,\ne,2,pass,\n")
    b.write_text(header + "a,1,fail,y\nb,1,fail,\nc,1,pass,\nf,1,fail,\ne,1,pass,\n")
    record = summarize(
        {
            "baseline": read_arm(a, Options(), "baseline"),
            "candidate": read_arm(b, Options(), "candidate"),
        },
        None,
    )["comparison"]
    assert record["eligible_tasks"] == record["checksum_mismatches"] == 1
    assert record["only_baseline"] == record["only_candidate"] == 1
    assert record["excluded_common_tasks"] == record["checksum_unknown"] == 3
    assert record["noise_floor"]["p_absolute"] == 1


def test_real_forge_conditional_null() -> None:
    a = read_arm(EXAMPLE / "forge-opus-4.6.jsonl", Options(), "baseline")
    b = read_arm(EXAMPLE / "forge-gpt-5.4.jsonl", Options(), "candidate")
    from arci.audit.summary import compare

    out = compare(a, b)
    noise = out["noise_floor"]
    assert isinstance(noise, dict)
    assert noise["absolute_pass_difference"] == 48
    assert noise["observed_changed"] == 24
    assert noise["p_changed"] == pytest.approx(0.06817804487101661)
    assert noise["expected_changed"] == pytest.approx(21 + 1 / 21)
    assert noise["p_absolute"] == pytest.approx(1.5411436517146544e-6)
    assert out["alignment"] == {
        "observed": 54,
        "pairs": 445,
        "minimum": 48,
        "maximum": 56,
        "status": FLAG,
    }
    assert out == compare(b, a)


def test_drift_holm_exact_and_unavailable() -> None:
    trials = tuple(
        Trial(str(i), r, "pass" if r == 1 else "fail", Fraction(2 * i + r), r == 1)
        for i in range(9)
        for r in (1, 2)
    )
    tests = diagnostics(trials)
    adjust(tests)
    graded, error, lag, timeout = tests
    assert graded.p == 2 / 512 and graded.method == "exact"
    assert graded.status == FLAG and graded.adjusted_p == 6 / 512
    assert error.p is None and error.status == NA
    assert lag.p is not None and timeout.p == lag.p
    ties = diagnostics(tuple(Trial(t.task, t.round, t.outcome, Fraction(0)) for t in trials))
    assert ties[2].p is ties[3].p is None
    artificial = [SlotResult("a", p=0.02), SlotResult("b", p=0.001), SlotResult("c", p=0.03)]
    adjust(artificial)
    assert [t.adjusted_p for t in artificial] == [0.04, 0.003, 0.04]


def test_simulation_deterministic() -> None:
    trials = tuple(
        Trial(str(i), r, "pass" if r == 1 else "error") for i in range(15) for r in (1, 2)
    )
    tests = diagnostics(trials)
    assert tests == diagnostics(trials)
    assert tests[1].draws == 9999 and tests[1].p == 0.0001
    assert tests[0].p is None
    assert diagnostics(trials * 170)[1].p is None


def test_export_readers(tmp_path: Path) -> None:
    for fmt, path, args in [
        ("inspect", ROOT / "tests/unit/outcomes/real/inspect/baseline.json", ["--score", "match"]),
        ("harbor", REAL / "harbor/bn-fit-modify__h2LCexG", []),
        ("promptfoo", REAL / "promptfoo/words-single.json", []),
        ("waza", REAL / "waza/version-a.json", []),
    ]:
        out = tmp_path / (fmt + ".json")
        assert main(["audit", "--from", fmt, *args, str(path), "--json", str(out)]) == 0
        arm = json.loads(out.read_bytes())["arms"]["input"]
        assert arm["reader"] == fmt and arm["rows"] >= 1
        assert arm["timeouts"]["status"] in {CLEAR, NA, FLAG}


def test_a_waza_task_whose_prompt_changed_is_counted(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    document = json.loads((REAL / "waza/version-a.json").read_bytes())
    source, out = tmp_path / "source.json", tmp_path / "out.json"
    for prompt, changed in (("Where does the bird atlas stand?", 0), ("Where is it?", 1)):
        document["tasks"][0]["runs"][1]["prompt"] = prompt
        source.write_text(json.dumps(document), encoding="utf-8")
        assert main(["audit", "--from", "waza", str(source), "--json", str(out)]) == 0
        integrity = json.loads(out.read_bytes())["arms"]["input"]["integrity"]
        assert integrity["varying_checksum_tasks"] == changed
        out.unlink()
        shown = capsys.readouterr().out
        assert ("Varying checksums on 1 of 3 tasks." in shown) == bool(changed)


def test_margin_is_advisory(tmp_path: Path) -> None:
    source = tmp_path / "a.csv"
    source.write_text(
        "task_id,round,outcome\n" + "".join(f"t{i},{j},pass\n" for i in range(89) for j in (1, 2))
    )
    arm = read_arm(source, Options(), "baseline")
    for d, status in [(50, FLAG), (10, CLEAR)]:
        doc = summarize({"input": arm}, Fraction(1, d))
        assert doc["arms"]["input"]["planning"]["status"] == status
        assert doc["arms"]["input"]["noise"]["leave_one_task_out"] == [0, 0]


def test_steps_and_multiple_exceptions(tmp_path: Path) -> None:
    trial = REAL / "harbor/bn-fit-modify__h2LCexG/result.json"
    body = json.loads(trial.read_bytes())
    body["exception_info"] = {"exception_type": "DifferentError"}
    body["step_results"] = [{"exception_info": {"exception_type": "AgentTimeoutError"}}]
    body["reward_valid"] = True
    body["verifier_result"] = {"rewards": {"reward": 1}}
    (tmp_path / "result.json").write_text(json.dumps(body))
    arm = read_arm(tmp_path, Options("harbor"), "baseline")
    assert arm.trials[0].timeout is True and arm.trials[0].outcome == "pass"


def test_tiny_tail_has_a_positive_decimal() -> None:
    from decimal import Decimal

    from arci.audit.inputs import Arm
    from arci.audit.summary import compare

    def arm(success: bool) -> Arm:
        return Arm(
            "csv",
            "",
            tuple(
                Trial(str(i), r, "pass" if success else "fail")
                for i in range(40)
                for r in range(1, 51)
            ),
        )

    noise = compare(arm(True), arm(False))["noise_floor"]
    assert isinstance(noise, dict) and noise["p_absolute"] is None
    assert Decimal(noise["p_absolute_text"]) > 0


def test_first_round_missing_without_verifiable_repeats(tmp_path: Path) -> None:
    path = tmp_path / "a.csv"
    path.write_text("task_id,round,outcome,task_checksum\na,1,pass,x\nb,2,pass,y\n")
    arm = read_arm(path, Options(), "baseline")
    assert summarize({"input": arm}, None)["arms"]["input"]["integrity"]["version_check"] == NA
