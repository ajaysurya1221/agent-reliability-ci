"""Offline tests of the standalone OpenHands artifact verifier."""

from __future__ import annotations

import hashlib
import io
import json
import tarfile
from pathlib import Path

import pytest

from compare.fixture import recount


def sample(*, june: bool = False) -> dict[str, object]:
    return {
        "schema_version": 2,
        "total_instances": 3,
        "submitted_instances": 3 if june else 2,
        "submitted_ids": ["c", "a", "b"] if june else ["b", "a"],
        "incomplete_ids": [] if june else ["c"],
        "completed_instances": 2 if june else 1,
        "completed_ids": ["c", "a"] if june else ["a"],
        "empty_patch_instances": 1,
        "empty_patch_ids": ["b"],
        "resolved_instances": 1,
        "resolved_ids": ["c"] if june else ["a"],
        "unresolved_instances": 1 if june else 0,
        "unresolved_ids": ["a"] if june else [],
        "error_instances": 0,
        "error_ids": [],
    }


@pytest.mark.parametrize(
    "change",
    [
        {"submitted_ids": ["a", "a"]},
        {"incomplete_ids": ["b"]},
        {"incomplete_ids": ["=1"]},
        {"incomplete_ids": [1]},
        {"incomplete_ids": "c"},
        {"incomplete_instances": False},
        {"error_ids": ["a"], "error_instances": 1},
        {"completed_instances": True},
        {"empty_patch_ids": ["a"]},
        {"total_instances": 4},
        {"resolved_ids": ["b"]},
        {"unresolved_instances": 1, "unresolved_ids": ["a"]},
        {"schema_version": 2.0},
    ],
)
def test_malformed_report(change: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        recount.report(json.dumps(sample() | change).encode())


def test_duplicate_key_and_unmatched_sets() -> None:
    with pytest.raises(ValueError, match="duplicate"):
        recount.report(b'{"a":1,"a":2}')
    april = recount.report(json.dumps(sample()).encode())
    june = recount.report(json.dumps(sample(june=True)).replace('"c"', '"d"').encode())
    with pytest.raises(ValueError, match="identical"):
        recount.join(april, june)


def test_public_csv_digest() -> None:
    path = Path(recount.__file__).with_name("coverage.csv")
    assert hashlib.sha256(path.read_text("utf-8").encode()).hexdigest() == recount.CSV_SHA256


def test_cli(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    a, b, out = (tmp_path / name for name in ("april.json", "june.json", "rebuilt.csv"))
    a.write_text(json.dumps(sample()), encoding="utf8")
    b.write_text(json.dumps(sample(june=True)), encoding="utf8")
    args = [str(a), str(b)]
    write = [*args, "--out", str(out)]
    with pytest.raises(SystemExit, match="2"):
        recount.main(write)
    assert "SHA-256" in capsys.readouterr().err and not out.exists()
    monkeypatch.setattr(recount, "APRIL_SHA256", hashlib.sha256(a.read_bytes()).hexdigest())
    monkeypatch.setattr(recount, "JUNE_SHA256", hashlib.sha256(b.read_bytes()).hexdigest())
    with pytest.raises(SystemExit, match="2"):
        recount.main(write)
    assert "rebuilt CSV" in capsys.readouterr().err and not out.exists()

    expected = (
        b"task_id,april,june\na,resolved,unresolved\nb,unresolved,unresolved\n"
        b"c,unsubmitted,resolved\n"
    )
    monkeypatch.setattr(recount, "CSV_SHA256", hashlib.sha256(expected).hexdigest())
    recount.main(args)
    result = json.loads(capsys.readouterr().out)
    assert not out.exists() and result["archive"] is None
    assert result["report_errors"] == [0, 0] and result["missing_submissions"] == [1, 0]
    assert result["shared_submissions"] == 2 and result["shared_completions"] == 1
    assert result["gained_on_shared_completions"] == 0
    assert result["lost_on_shared_completions"] == 1
    assert result["shared_resolved"] == [1, 0] and result["empty_patches"] == [1, 1]
    with pytest.raises(SystemExit, match="2"):
        recount.main([*write, "--archive", str(b)])
    assert not out.exists() and "April archive" in capsys.readouterr().err
    recount.main(write)
    assert out.read_bytes() == expected
    out.write_bytes(b"keep me")
    with pytest.raises(SystemExit, match="2"):
        recount.main(write)
    assert out.read_bytes() == b"keep me"


def test_error_archive(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    missing = {str(i) for i in range(48)}
    records = [
        json.dumps(
            {
                "instance_id": issue,
                "history": [],
                "error": "Last error: Agent server image sample does not exist",
            }
        ).encode()
        for issue in sorted(missing)
        for _ in range(3)
    ]
    raw = b"\n".join(records)
    for invalid in (
        raw.replace(b"[]", b"[1]", 1),
        raw.replace(b"image", b"other", 1),
        b"\n".join([*records[:-1], records[0]]),
        b"\n".join(records[:-1]),
    ):
        with pytest.raises(ValueError):
            recount.verify_records(invalid, missing)
    path = tmp_path / "results.tar.gz"
    with tarfile.open(path, "w:gz") as archive:
        member = tarfile.TarInfo(recount.ERROR_MEMBER)
        member.size = len(raw)
        archive.addfile(member, io.BytesIO(raw))
    monkeypatch.setattr(recount, "ARCHIVE_SHA256", hashlib.sha256(path.read_bytes()).hexdigest())
    with pytest.raises(ValueError, match="SHA-256"):
        recount.verify_archive(path, missing)
    monkeypatch.setattr(recount, "MEMBER_SHA256", hashlib.sha256(raw).hexdigest())
    assert recount.verify_archive(path, missing) == {"records": 144, "missing_image_tasks": 48}
    assert list(tmp_path.iterdir()) == [path]
