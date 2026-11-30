import json
import re
from pathlib import Path

import pytest
from cli_support import CI, HOME_PATH, TOKEN, Campaign, digest, invoke, status


@pytest.mark.parametrize("v2", [False, True], ids=["v1", "v2"])
def test_report_round_one_and_coverage(tmp_path: Path, v2: bool) -> None:
    c = Campaign(tmp_path, ["L" * 20])
    status(c.run(*(["--cluster", "none"] if v2 else [])), 1)
    markdown = status(c.report(), 1)
    dest = tmp_path / "report.json"
    status(c.report("--json", dest), 1)
    report = json.loads(dest.read_text())
    assert report["schema"] == "arci-change-report/1"
    assert (report["verdict"], report["exit_code"], report["rounds"]) == ("BLOCK", 1, 1)
    assert (report["baseline_passes"], report["candidate_passes"], report["pairs"]) == (20, 0, 20)
    assert report["stop_reason"] == "crossing" and len(report["history"]) == 1
    assert "arci verdict" in markdown
    if not v2:
        assert re.search("launch output.*file sizes.*not covered", markdown, re.I)
        assert re.search("provenance.*unavailable", markdown, re.I)


@pytest.mark.parametrize("v2", [False, True], ids=["v1", "v2"])
def test_report_allowlist(tmp_path: Path, v2: bool) -> None:
    # Lose this task twice before a main BLOCK. The id must actually be
    # printed unredacted, so redaction cannot pass merely by omitting losses.
    ids = ["private-<b>_case"] + [f"other-{i}" for i in range(4)]
    c = Campaign(tmp_path, ["LLLLL"], ids=ids, canary_export=True)
    flags = ["--cluster", "none"] if v2 else []
    status(c.run(*flags), 1)
    for path in (
        c.path / "plan.json",
        c.path / "round-001/candidate.stdout",
        c.path / "round-001/candidate.stderr",
        c.path / "round-001/candidate.snapshot.jsonl",
    ):
        raw = path.read_text()
        assert TOKEN in raw and HOME_PATH in raw
    for redacted in (False, True):
        md = tmp_path / "review.md"
        js = tmp_path / "review.json"
        options = ["--redact-task-ids"] if redacted else []
        stdout = status(c.report(*options), 1)
        status(c.report("--markdown", md, "--json", js, *options), 1)
        assert stdout == md.read_text()
        payload = js.read_text()
        for canary in (
            TOKEN,
            HOME_PATH,
            str(tmp_path),
            str(c.config),
            CI["UNRELATED_PRIVATE_VARIABLE"],
        ):
            assert canary not in stdout + payload
        if redacted:
            assert all(task not in payload for task in ids)
            assert "private-" not in stdout + payload
            assert "task-001" in stdout and "task-001" in payload
        else:
            assert "private-" in stdout and "<b>" not in stdout


@pytest.mark.parametrize("version", [1, 2])
@pytest.mark.parametrize("flag", ["--markdown", "--json"])
def test_refuse_report_path_inside_campaign(tmp_path: Path, version: int, flag: str) -> None:
    c = Campaign(tmp_path, ["L" * 20])
    status(c.run(*(["--cluster", "none"] if version == 2 else [])), 1)
    status(c.report(), 1)
    dest = c.path / "discovery/new-report"
    status(c.report(flag, dest), 3)
    assert not dest.exists()
    status(c.report(), 1)


@pytest.mark.parametrize(
    ("file", "operation", "exit_code"),
    [
        ("round-001/candidate.snapshot.jsonl", "flip", 3),
        ("round-001/decision.json", "remove", 3),
        ("provenance.json", "flip", 3),
        ("manifest.json", "flip", 3),
        ("verdict.txt", "flip", 3),
        ("round-001/candidate.stdout", "remove", 1),
        ("round-001/candidate.stderr", "flip", 3),
        ("round-001/candidate.jsonl", "remove", 1),
    ],
)
def test_manifest_verification(tmp_path: Path, file: str, operation: str, exit_code: int) -> None:
    c = Campaign(tmp_path, ["L" * 20])
    status(c.run("--cluster", "none"), 1)
    status(c.report(), 1)
    target = c.path / file
    if operation == "remove":
        target.unlink()
    elif file.endswith(".snapshot.jsonl"):
        data = target.read_bytes()
        changed = data.replace(b": ", b":\t", 1)
        assert data != changed and len(data) == len(changed)
        target.write_bytes(changed)
    else:
        with target.open("r+b") as stream:
            first = stream.read(1)
            stream.seek(0)
            stream.write(bytes([first[0] ^ 1]))
    status(c.report(), exit_code)


def test_v1_snapshot_one_byte_change(tmp_path: Path) -> None:
    c = Campaign(tmp_path, ["L" * 20])
    status(c.run(), 1)
    status(c.report(), 1)
    snap = c.path / "round-001/baseline.snapshot.jsonl"
    data = snap.read_bytes()
    # Insignificant JSON whitespace keeps the semantic verdict identical.
    snap.write_bytes(data.replace(b": ", b":\t", 1))
    assert sum(a != b for a, b in zip(snap.read_bytes(), data, strict=True)) == 1
    status(c.report(), 3)


def test_manifest_inventory(tmp_path: Path) -> None:
    c = Campaign(tmp_path, ["L" * 20])
    status(c.run("--cluster", "none"), 1)
    manifest = c.path / "manifest.json"
    assert manifest.is_file(), "0026 section 0 requires a manifest for every v2 format option"
    raw = manifest.read_bytes()
    info = json.loads(raw)
    assert "arci-change-manifest/1" in info.values()
    lines = (c.path / "verdict.txt").read_bytes().splitlines(keepends=True)
    assert digest(raw).encode() in lines[-1]
    all_files = {p.relative_to(c.path).as_posix() for p in c.path.rglob("*") if p.is_file()}
    # The record specifies the contents of an entry without prescribing
    # key spellings. Match each relative path to its own size, hash and role.
    entries = {}
    for inventory in info.values():
        if isinstance(inventory, dict) and "rule.yaml" in inventory:
            entries = inventory
            break
        if isinstance(inventory, list) and inventory and isinstance(inventory[0], dict):
            path_keys = [
                key
                for key, value in inventory[0].items()
                if isinstance(value, str) and value in all_files
            ]
            if path_keys:
                (key,) = path_keys
                entries = {entry[key]: entry for entry in inventory}
                assert len(entries) == len(inventory)
                break
    assert entries.keys() == all_files - {"manifest.json"}
    for name, entry in entries.items():
        data = (c.path / name).read_bytes() if name != "verdict.txt" else b"".join(lines[:-1])
        assert len(data) in entry.values()
        assert digest(data) in entry.values()
        if name.endswith((".stdout", ".stderr")) or (
            name.endswith(".jsonl") and ".snapshot." not in name
        ):
            assert "launch-output" in entry.values()
        elif not name.endswith(".exit"):
            assert "evidence" in entry.values()
    assert "crossing" in json.dumps(info).lower() and "BLOCK" in json.dumps(info)


def test_report_rejects_unfinished(tmp_path: Path) -> None:
    c = Campaign(tmp_path, ["T" * 20])
    status(c.run("--cluster", "none", "--plan-only"), 0)
    status(c.report(), 3)


def test_floor_only_report_names_deciding_component(tmp_path: Path) -> None:
    c = Campaign(tmp_path, ["F" * 20])
    status(c.run("--floor", "4/5"), 1)
    dest = tmp_path / "summary.json"
    status(c.report("--json", dest), 1)
    explanation = json.loads(dest.read_text())["explanation"].lower()
    assert "floor" in explanation and "below" in explanation
    assert "worse than" not in explanation


def test_report_critical_losses_and_error_spike(tmp_path: Path) -> None:
    c = Campaign(tmp_path, ["LTTTT", "LEETT", "LTTTT"])
    status(c.run("--critical", c.ids[0]), 1)
    report = status(c.report(), 1)
    assert c.ids[0] in report and "13" in report and "veto" in report.lower()
    assert "Round 2 had 2 errored pairs, more than three times the campaign median." in report
    assert (
        "If these errors reflect dependence across rounds, "
        "the campaign's error bound does not apply." in report
    )


@pytest.mark.parametrize(
    ("same", "verdict", "rounds", "code"),
    [
        (False, "BLOCK", 1, 1),
        (True, "PASS", 4, 0),
    ],
)
def test_offline_example_twice(
    tmp_path: Path, same: bool, verdict: str, rounds: int, code: int
) -> None:
    outcomes: list[dict[tuple[int, str], dict[str, str]]] = []
    for i in range(2):
        campaign = tmp_path / str(i)
        result = invoke(
            tmp_path,
            "check-change",
            "--example",
            *(["--same"] if same else []),
            "--out-dir",
            campaign,
        )
        output = status(result, code)
        report = status(invoke(tmp_path, "change-report", campaign), code)
        assert output.rstrip().endswith(report.rstrip())
        assert f"VERDICT: {verdict}" in output and (campaign / "manifest.json").is_file()
        rounds_seen = sorted(campaign.glob("round-*/decision.json"))
        assert len(rounds_seen) == rounds
        observed: dict[tuple[int, str], dict[str, str]] = {}
        for r in range(1, rounds + 1):
            for arm in ("baseline", "candidate"):
                snap = campaign / f"round-{r:03}" / f"{arm}.snapshot.jsonl"
                rows = [json.loads(row) for row in snap.read_text().splitlines()]
                tasks = {row["task_id"]: row["outcome"] for row in rows}
                assert len(tasks) == len(rows) == 20
                observed[r, arm] = tasks
            assert list(observed[r, "baseline"].values()).count("pass") == 18
            if same:
                assert observed[r, "baseline"] == observed[r, "candidate"]
        outcomes.append(observed)
    assert outcomes[0] == outcomes[1]
