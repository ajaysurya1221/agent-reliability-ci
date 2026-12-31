"""arci change-report plays a campaign of the random-cases rule again and believes no record.

Each forged campaign has a new manifest that fits its files, so the replay alone has to find it.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from arci.change_manifest import write_manifest
from arci.cli import main
from arci.hashing import hash_bytes
from tests.unit.random_cases.test_campaign import arguments, same_seed


@pytest.fixture(scope="module")
def finished(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    """One campaign for each verdict, with several pairs at a time."""
    base = tmp_path_factory.mktemp("finished")
    old = base / "old.csv"
    old.write_text("task_id,outcome\ntask-00,pass\ntask-01,fail\n")
    more = ["--pairs-at-once", "3", "--max-pairs", "60", "--old-results", str(old)]
    found = {name: base / name for name in ("PASS", "BLOCK", "INCONCLUSIVE")}
    even = arguments(found["INCONCLUSIVE"], "new", *more[:3], "30", *more[4:])
    even[even.index("--margin") + 1] = "1/2"
    with pytest.MonkeyPatch.context() as patch:  # the same draws in every run of these tests
        patch.setattr("arci.change_random_cases.secrets.token_hex", same_seed)
        assert main(arguments(found["PASS"], "old", *more)) == 0
        assert main(arguments(found["BLOCK"], "new", *more)) == 1
        assert main(even) == 2
    return found


def reseal(root: Path, **conclusion: str) -> None:
    """Write the manifest and its footer again, as someone who edits a campaign could."""
    path = root / "manifest.json"
    raw = path.read_bytes()
    old = json.loads(raw) | conclusion
    transcript = root / "verdict.txt"
    text = transcript.read_text().removesuffix(hash_bytes(raw) + "\n")
    transcript.write_text(text)
    path.unlink()
    digest = write_manifest(root, verdict_line=old["verdict_line"], stop_reason=old["stop_reason"])
    with transcript.open("a") as stream:
        print(digest, file=stream)


def rewrite(path: Path, old: str, new: str, count: int = 1) -> None:
    text = path.read_text()
    assert old in text
    path.write_text(text.replace(old, new, count))


def edit_log(root: Path, change: Callable[[list[dict[str, Any]]], None]) -> None:
    """Change the log, and give the decision and nothing else the digest of the new one."""
    path = root / "pairs.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    change(rows)
    path.write_text("".join(json.dumps(row, separators=(",", ":")) + "\n" for row in rows))
    seal_decision(root, pairs_sha256=hash_bytes(path.read_bytes()))


def seal_decision(root: Path, **fields: object) -> None:
    from arci.change_random_cases import RandomCasesDecision

    path = root / "decision.json"
    stored = RandomCasesDecision.model_validate_json(path.read_text())
    values = {name: getattr(stored, name) for name in type(stored).model_fields} | fields
    del values["record_sha256"]
    path.write_text(json.dumps(RandomCasesDecision.create(**values).model_dump(mode="json")))


# --- forgeries


def a_result(root: Path) -> None:
    """A loss becomes a pass, in the result file and in the log."""

    def change(rows: list[dict[str, Any]]) -> None:
        row = next(row for row in rows if row["candidate"]["result"] == "fail")
        path = root / "pairs" / f"{row['pair']:05d}" / "candidate.csv"
        rewrite(path, "fail", "pass")
        row["candidate"] |= {"exit": 0, "result": "pass", "sha256": hash_bytes(path.read_bytes())}

    edit_log(root, change)


def a_result_file_alone(root: Path) -> None:
    rewrite(root / "pairs" / "00002" / "baseline.csv", "pass", "fail")


def a_log_line_alone(root: Path) -> None:
    edit_log(root, lambda rows: rows[3]["candidate"].update(result="pass" * 2))


def a_lost_pair(root: Path) -> None:
    """A pair is made to look lost, by its exit code."""
    edit_log(
        root,
        lambda rows: rows[4]["candidate"].update(exit=7, sha256=None, result="exit 7"),
    )


def the_order(root: Path) -> None:
    def change(rows: list[dict[str, Any]]) -> None:
        rows[1]["first"] = "candidate" if rows[1]["first"] == "baseline" else "baseline"

    edit_log(root, change)


def the_task(root: Path) -> None:
    def change(rows: list[dict[str, Any]]) -> None:
        rows[1]["task"] = "task-07" if rows[1]["task"] != "task-07" else "task-09"

    edit_log(root, change)


def two_pairs_swapped(root: Path) -> None:
    def change(rows: list[dict[str, Any]]) -> None:
        rows[1], rows[2] = rows[2] | {"pair": 2}, rows[1] | {"pair": 3}

    edit_log(root, change)


def fewer_pairs(root: Path) -> None:
    edit_log(root, lambda rows: rows.__delitem__(-1))


def a_group_too_few(root: Path) -> None:
    def change(rows: list[dict[str, Any]]) -> None:
        for _ in range(3):
            shutil.rmtree(root / "pairs" / f"{rows.pop()['pair']:05d}")

    edit_log(root, change)


def a_pair_too_many(root: Path) -> None:
    def change(rows: list[dict[str, Any]]) -> None:
        last = rows[-1]
        rows.append(last | {"pair": last["pair"] + 1, "group": last["group"] + 1})
        folder = root / "pairs"
        shutil.copytree(folder / f"{last['pair']:05d}", folder / f"{last['pair'] + 1:05d}")

    edit_log(root, change)


def a_folder_too_many(root: Path) -> None:
    pairs = root / "pairs"
    shutil.copytree(pairs / "00001", pairs / f"{len(list(pairs.iterdir())) + 1:05d}")


def a_folder_with_another_name(root: Path) -> None:
    (root / "pairs" / "notes").mkdir()
    (root / "pairs" / "notes" / "x.txt").write_text("x")


def a_missing_result_file(root: Path) -> None:
    (root / "pairs" / "00001" / "baseline.csv").unlink()


def the_verdict(root: Path) -> None:
    seal_decision(root, verdict="PASS", exit_code=0)
    rewrite(root / "verdict.txt", "VERDICT: BLOCK (exit 1)", "VERDICT: PASS (exit 0)")
    reseal(root, verdict_line="VERDICT: PASS (exit 0)")


def the_verdict_line(root: Path) -> None:
    rewrite(root / "verdict.txt", "VERDICT: BLOCK (exit 1)", "VERDICT: PASS (exit 0)")
    reseal(root, verdict_line="VERDICT: PASS (exit 0)")


def a_second_verdict_line(root: Path) -> None:
    rewrite(root / "verdict.txt", "VERDICT:", "VERDICT: PASS (exit 0)\nVERDICT:")


def the_wealth(root: Path) -> None:
    seal_decision(root, block_wealth="9.99999e+02")


def the_stop_reason(root: Path) -> None:
    reseal(root, stop_reason="cap")


def the_seed(root: Path) -> None:
    path = root / "rule.yaml"
    path.write_text(re.sub(r"draw_seed: .*", "draw_seed: " + "ab" * 32, path.read_text()))
    fit_the_digests(root)


def the_margin(root: Path) -> None:
    rewrite(root / "rule.yaml", "margin: 1/4", "margin: 1/5")
    rewrite(root / "plan.json", '"margin": "1/4"', '"margin": "1/5"')
    fit_the_digests(root)


def an_old_result(root: Path) -> None:
    rewrite(root / "rule.yaml", "old_passes:\n- 2", "old_passes:\n- 1")
    fit_the_digests(root)


def fit_the_digests(root: Path) -> None:
    from arci.case_replay import load_random_cases

    rule = load_random_cases((root / "rule.yaml").read_bytes())
    assert rule is not None
    before = (root / "rule.sha256").read_text().strip()
    for name in ("rule.sha256", "plan.json", "verdict.txt"):
        rewrite(root / name, before, rule.digest())
    seal_decision(root, rule_sha256=rule.digest())


def the_first_run(root: Path) -> None:
    rewrite(
        root / "discovery" / "baseline.snapshot.csv",
        "task-00,baseline,0,pass",
        "task-00,baseline,0,fail",
    )


def the_old_results_file(root: Path) -> None:
    rewrite(root / "old-results" / "001.csv", "task-01,fail", "task-01,pass")


def the_old_results_name(root: Path) -> None:
    (root / "old-results" / "001.csv").rename(root / "old-results" / "002.csv")


def the_plan(root: Path) -> None:
    rewrite(root / "plan.json", '"max_pairs": 60', '"max_pairs": 90')


def an_unknown_plan_field(root: Path) -> None:
    rewrite(root / "plan.json", '"format"', '"note": "x",\n  "format"')


def the_number_of_launches(root: Path) -> None:
    path = root / "verdict.txt"
    path.write_text(re.sub(r'"launches": \d+', '"launches": 5', path.read_text()))


def no_plan(root: Path) -> None:
    (root / "plan.json").unlink()


def no_decision(root: Path) -> None:
    (root / "decision.json").unlink()


def an_error_instead_of_a_verdict(root: Path) -> None:
    """A campaign that had a verdict must not become one that broke off."""
    (root / "decision.json").unlink()
    rewrite(root / "verdict.txt", "VERDICT: BLOCK (exit 1)", "VERDICT: ERROR (exit 3)")
    reseal(root, verdict_line="VERDICT: ERROR (exit 3)", stop_reason="error")


FORGERIES = [
    a_result,
    a_result_file_alone,
    a_log_line_alone,
    a_lost_pair,
    the_order,
    the_task,
    two_pairs_swapped,
    fewer_pairs,
    a_group_too_few,
    a_pair_too_many,
    a_folder_too_many,
    a_folder_with_another_name,
    a_missing_result_file,
    the_verdict,
    the_verdict_line,
    a_second_verdict_line,
    the_wealth,
    the_stop_reason,
    the_seed,
    the_margin,
    an_old_result,
    the_first_run,
    the_old_results_file,
    the_old_results_name,
    the_plan,
    an_unknown_plan_field,
    the_number_of_launches,
    no_plan,
    no_decision,
    an_error_instead_of_a_verdict,
]


@pytest.mark.parametrize("forge", FORGERIES, ids=lambda f: f.__name__)
def test_a_forged_campaign_is_refused(
    forge: Callable[[Path], None],
    finished: dict[str, Path],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = tmp_path / "copy"
    shutil.copytree(finished["BLOCK"], root)
    reseal(root)
    assert main(["change-report", str(root)]) == 1  # sealing again alone changes nothing
    capsys.readouterr()
    forge(root)
    reseal(root)
    assert main(["change-report", str(root)]) == 3
    seen = capsys.readouterr()
    assert not seen.out
    assert "verification failed" in seen.err


def test_an_undecided_campaign_cannot_be_cut_short(
    finished: dict[str, Path], tmp_path: Path
) -> None:
    """Fewer pairs than registered need a time budget that was used up."""
    root = tmp_path / "copy"
    shutil.copytree(finished["INCONCLUSIVE"], root)

    def change(rows: list[dict[str, Any]]) -> None:
        for _ in range(2):  # the last group
            shutil.rmtree(root / "pairs" / f"{rows.pop()['pair']:05d}")

    edit_log(root, change)
    reseal(root, stop_reason="stopped by budget")
    assert main(["change-report", str(root)]) == 3


# --- what the report says


@pytest.mark.parametrize(("verdict", "code"), [("PASS", 0), ("BLOCK", 1), ("INCONCLUSIVE", 2)])
def test_the_report_repeats_the_verdict(
    verdict: str,
    code: int,
    finished: dict[str, Path],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = finished[verdict]
    names = {name: tmp_path / name for name in ("report.md", "report.json")}
    args = ["change-report", str(root), "--markdown", str(names["report.md"])]
    assert main([*args, "--json", str(names["report.json"])]) == code
    assert main(["change-report", str(root)]) == code
    text = names["report.md"].read_text()
    assert capsys.readouterr().out == text
    assert text.startswith(f"## VERDICT: {verdict} (exit {code})\n")
    data = json.loads(names["report.json"].read_text())
    decision = json.loads((root / "decision.json").read_text())
    assert data["schema"] == "arci-change-report/14"
    assert (data["verdict"], data["exit_code"]) == (verdict, code)
    for name in ("pairs", "pass_wealth", "block_wealth", "rule_sha256"):
        assert data[name] == decision[name]
    assert data["rule"] == "random-cases"
    assert data["tasks_compared"] == len(data["results"])
    assert data["budget"]["launches"] == 3 + 2 * data["pairs"]
    assert "so these counts are not pass rates" in text
    assert "Conditions for the campaign bound:" in text
    # The terminal showed the same facts.
    transcript = (root / "verdict.txt").read_text()
    for line in text.split("\n\n")[1:7]:
        assert line in transcript


def test_task_names_can_be_hidden_and_cannot_break_the_report(
    finished: dict[str, Path], tmp_path: Path
) -> None:
    for name, more in (("plain", []), ("hidden", ["--redact-task-ids"])):
        args = ["change-report", str(finished["BLOCK"]), "--markdown", str(tmp_path / name), *more]
        assert main([*args, "--json", str(tmp_path / f"{name}.json")]) == 1
    assert "task-00" in (tmp_path / "plain").read_text()
    for name in ("hidden", "hidden.json"):
        text = (tmp_path / name).read_text()
        assert "task-0001" in text
        assert not re.search(r"task-\d\d\b", text)


def test_the_output_of_the_set_up_check_may_be_left_out(
    finished: dict[str, Path], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "copy"
    shutil.copytree(finished["PASS"], root)
    shutil.rmtree(root / "check")
    assert main(["change-report", str(root)]) == 0
    capsys.readouterr()
    shutil.rmtree(root / "pairs" / "00002")
    assert main(["change-report", str(root)]) == 3
    assert "verification failed" in capsys.readouterr().err


@pytest.mark.parametrize("more", [["--margin", "2"], ["--old-results", "missing.csv"]])
def test_a_campaign_that_ended_before_the_check_has_a_report(
    more: list[str],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    out = tmp_path / "campaign"
    args = arguments(out)
    if more[0] in args:
        args[args.index(more[0]) + 1] = more[1]
    else:
        args += more
    assert main(args) == 3
    capsys.readouterr()
    assert main(["change-report", str(out)]) == 3
    assert "The campaign ended before it had a verdict." in capsys.readouterr().out


@pytest.mark.parametrize(
    "name", ["rule.yaml", "rule.sha256", "provenance.json", "discovery/baseline.exit", "plan.json"]
)
def test_a_missing_file_gives_the_usual_refusal(
    name: str, finished: dict[str, Path], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "copy"
    shutil.copytree(finished["PASS"], root)
    if name == "plan.json":
        rewrite(root / name, '"timeout_seconds"', '"other"')
    else:
        (root / name).unlink()
    reseal(root)
    assert main(["change-report", str(root)]) == 3
    seen = capsys.readouterr()
    assert seen.err == "change-report: verification failed or report destination is invalid\n"
    assert not seen.out


def test_a_campaign_that_broke_off_counts_what_it_compared(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    out = tmp_path / "campaign"
    assert main(arguments(out, mode="other")) == 3
    assert main(["change-report", str(out), "--json", str(tmp_path / "report.json")]) == 3
    report = json.loads((tmp_path / "report.json").read_text())
    assert report["pairs"] == 2
    assert report["tasks_compared"] == len({row["task"] for row in _rows(out)})
    assert report["results"] == []


def _rows(root: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in (root / "pairs.jsonl").read_text().splitlines()]


def test_a_name_with_markup_stays_text(tmp_path: Path) -> None:
    """The first task has a name that would end the table and add a link."""
    fake = tmp_path / "fake.py"
    fake.write_text(
        "import os, sys\n"
        "names = ['a|b <img src=x> [x](http://y) @me', 'c']\n"
        "asked = os.environ.get('ARCI_CHANGE_CASE')\n"
        "names = [n for n in names if asked in (None, n)]\n"
        "with open(sys.argv[2], 'w') as f:\n"
        "    f.write('task_id,outcome\\n')\n"
        "    f.writelines(f'{n},{sys.argv[1]}\\n' for n in names)\n"
    )
    out = tmp_path / "campaign"
    args = arguments(out)
    for option, outcome in (("--baseline", "pass"), ("--candidate", "fail")):
        args[args.index(option) + 1] = f"{sys.executable} -S {fake} {outcome} {{out}}"
    assert main(args) == 1
    report = tmp_path / "report.md"
    assert main(["change-report", str(out), "--markdown", str(report)]) == 1
    text = report.read_text()
    for wrong in ("<img", "](http", "@me", "a|b"):
        assert wrong not in text
