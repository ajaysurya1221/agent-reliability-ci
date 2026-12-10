"""arci convert --from inspect: one Inspect log, JSON or .eval archive, to neutral JSONL rows."""

from __future__ import annotations

import hashlib
import importlib
import importlib.util
import io
import json
import os
import random
import struct
import subprocess
import sys
import tracemalloc
import zipfile
from pathlib import Path
from typing import Any

import pytest

from arci.cli import main
from arci.hashing import canonical_json
from arci.importers import inspect_eval

REAL = Path(__file__).parents[1] / "outcomes" / "real" / "inspect"
SENTENCE = (
    "These are existing results: use arci verdict-rule and arci verdict for a descriptive verdict; "
    "the error bound needs fresh runs (arci check-change)."
)
UNREADABLE = (
    "convert: the .eval archive uses a compression method this Python cannot read (Inspect "
    "compresses with Zstandard, which needs Python 3.14 or later): run Inspect with "
    "--log-format json, or run inspect log convert --to json on the file, then convert the "
    "JSON log\n"
)
UNSUPPORTED = (
    "convert: the .eval archive uses a compression method that arci does not read (it reads "
    "stored, deflate and Zstandard members): run Inspect with --log-format json, or run "
    "inspect log convert --to json on the file, then convert the JSON log\n"
)
# Python reads Zstandard zip members from 3.14, where the module compression.zstd exists.
ZSTANDARD = (
    hasattr(zipfile, "ZIP_ZSTANDARD") and importlib.util.find_spec("compression") is not None
)
zstandard_only = pytest.mark.skipif(not ZSTANDARD, reason="needs Python 3.14 for Zstandard")
DEFLATE_AND_ZSTANDARD = [zipfile.ZIP_DEFLATED, pytest.param(93, marks=zstandard_only)]


def sample(
    sample_id: object, epoch: int = 1, value: Any = "C", *, scorer: str = "match", **extra: Any
) -> dict[str, Any]:
    """One sample with the fields Inspect writes, trimmed to what the reader uses plus bulk."""
    return {
        "id": sample_id,
        "epoch": epoch,
        "input": "question",
        "target": "answer",
        "messages": [{"role": "user", "content": "question"}],
        "scores": {scorer: {"value": value, "answer": "answer", "explanation": "", "history": []}},
        "events": [],
        **extra,
    }


def log(
    samples: list[dict[str, Any]] | None = None,
    *,
    ids: list[object] | None = None,
    epochs: int = 1,
    scorers: list[str] | None = None,
    status: object = "success",
) -> dict[str, Any]:
    """An Inspect log in the JSON form: the header fields and the samples."""
    if samples is None:
        samples = [sample("a"), sample("b", value="I"), sample("c")]
    if ids is None:
        ids = list(dict.fromkeys(s["id"] for s in samples))
    return {
        "version": 2,
        "status": status,
        "eval": {
            "run_id": "iJ8rZQC6AxE6YA7FLJnypq",
            "created": "2026-12-10T12:29:46+00:00",
            "task": "agent-suite",
            "dataset": {"samples": len(ids), "sample_ids": ids, "shuffled": False},
            "model": "mockllm/model",
            "config": {"epochs": epochs},
            "packages": {"inspect_ai": "0.3.289"},
            "scorers": [{"name": name, "options": {}} for name in scorers or ["match"]],
        },
        "plan": {"name": "plan", "steps": []},
        "results": {"total_samples": len(samples), "completed_samples": len(samples)},
        "stats": {"started_at": "2026-12-10T12:29:46+00:00"},
        "samples": samples,
    }


def eval_archive(
    document: dict[str, Any],
    compression: int = zipfile.ZIP_DEFLATED,
    *,
    header: bool = True,
    extra: dict[str, bytes] | None = None,
) -> bytes:
    """The .eval archive of a log, with the members Inspect writes."""
    head = {key: value for key, value in document.items() if key != "samples"}
    samples = document["samples"]
    members: dict[str, bytes] = {"_journal/start.json": json.dumps(head).encode()}
    for item in samples:
        members[f"samples/{item['id']}_epoch_{item['epoch']}.json"] = json.dumps(item).encode()
    summaries = json.dumps([{"id": s["id"], "epoch": s["epoch"]} for s in samples]).encode()
    members["_journal/summaries/1.json"] = summaries
    members["summaries.json"] = summaries
    members["reductions.json"] = b"[]"
    if header:
        members["header.json"] = json.dumps(head).encode()
    members.update(extra or {})
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression) as archive:
        for name, data in members.items():
            archive.writestr(name, data)
    return buffer.getvalue()


def headers(archive: bytes) -> dict[str, tuple[int, int]]:
    """Where each member's local header and its directory entry start."""
    found: dict[str, tuple[int, int]] = {}
    with zipfile.ZipFile(io.BytesIO(archive)) as parsed:
        infos = parsed.infolist()
        position = parsed.start_dir
    for info in infos:
        assert archive[info.header_offset : info.header_offset + 4] == b"PK\x03\x04"
        assert archive[position : position + 4] == b"PK\x01\x02"
        found[info.filename] = (info.header_offset, position)
        name, extra, comment = struct.unpack_from("<HHH", archive, position + 28)
        position += 46 + name + extra + comment
    return found


def with_method(archive: bytes, method: int, only: str | None = None) -> bytes:
    """The same archive with the compression method field of every member, or one, changed."""
    data = bytearray(archive)
    for name, (local, entry) in headers(archive).items():
        if only is None or name == only:
            struct.pack_into("<H", data, local + 8, method)
            struct.pack_into("<H", data, entry + 10, method)
    return bytes(data)


def declaring(archive: bytes, name: str, size: int) -> bytes:
    """The same archive with one member's unpacked size declared as ``size``."""
    data = bytearray(archive)
    local, entry = headers(archive)[name]
    struct.pack_into("<L", data, local + 22, size)
    struct.pack_into("<L", data, entry + 24, size)
    return bytes(data)


def with_zip64_entries(archive: bytes) -> bytes:
    """The same archive with each entry's sizes and offset moved to a zip64 extra field."""
    with zipfile.ZipFile(io.BytesIO(archive)) as parsed:
        infos = {info.filename: info for info in parsed.infolist()}
        start = parsed.start_dir
    entries: list[bytes] = []
    end = start
    for name, (_, position) in headers(archive).items():
        fixed = bytearray(archive[position : position + 46])
        lengths = struct.unpack_from("<HHH", fixed, 28)
        assert lengths[1:] == (0, 0)
        info = infos[name]
        extra = struct.pack("<HHQQQ", 1, 24, info.file_size, info.compress_size, info.header_offset)
        struct.pack_into("<LL", fixed, 20, 0xFFFFFFFF, 0xFFFFFFFF)
        struct.pack_into("<H", fixed, 30, len(extra))
        struct.pack_into("<L", fixed, 42, 0xFFFFFFFF)
        entries.append(bytes(fixed) + archive[position + 46 : position + 46 + lengths[0]] + extra)
        end = position + 46 + lengths[0]
    record = bytearray(archive[end:])
    assert record[:4] == b"PK\x05\x06"
    struct.pack_into("<L", record, 12, sum(len(entry) for entry in entries))
    return archive[:start] + b"".join(entries) + bytes(record)


def convert(source: Path, out: Path, *options: str) -> int:
    return main(["convert", "--from", "inspect", str(source), "--out", str(out), *options])


def rows(out: Path) -> list[tuple[str, str, int | None]]:
    records = [json.loads(line) for line in out.read_text("utf-8").splitlines()]
    assert all(record["reader"] == "inspect/1" for record in records)
    return [(r["task_id"], r["outcome"], r.get("round")) for r in records]


def refusal(source: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str], *options: str) -> str:
    """The one refusal line of a conversion that wrote nothing."""
    out = tmp_path / "refused.jsonl"
    assert convert(source, out, *options) == 3
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("convert: ") and captured.err.count("\n") == 1
    assert not out.exists()
    return captured.err.removeprefix("convert: ").rstrip("\n")


def write(tmp_path: Path, name: str, content: bytes | dict[str, Any]) -> Path:
    path = tmp_path / name
    path.write_bytes(content if isinstance(content, bytes) else json.dumps(content).encode())
    return path


def expected_real(arm: str, scorer: str) -> list[tuple[str, str, int | None]]:
    """The rows of a real log, read from its JSON form without the reader."""
    document = json.loads((REAL / f"{arm}.json").read_text("utf-8"))
    found: dict[tuple[int, str], str] = {}
    for item in document["samples"]:
        if item.get("error") is not None:
            outcome = "error"
        else:
            outcome = {"C": "pass", "I": "fail"}[item["scores"][scorer]["value"]]
        found[item["epoch"], str(item["id"])] = outcome
    ids = [str(value) for value in document["eval"]["dataset"]["sample_ids"]]
    return [(task, found[epoch, task], epoch) for epoch in (1, 2, 3) for task in ids]


@pytest.mark.parametrize("arm", ["baseline", "candidate"])
@pytest.mark.parametrize("scorer", ["match", "includes"])
def test_real_json_log(
    arm: str, scorer: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = REAL / f"{arm}.json"
    out = tmp_path / "out.jsonl"
    assert convert(source, out, "--score", scorer) == 0
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    expected = expected_real(arm, scorer)
    assert len(expected) == 27
    assert out.read_bytes() == b"".join(
        canonical_json(
            {
                "task_id": task,
                "outcome": outcome,
                "reader": "inspect/1",
                "source_sha256": digest,
                "round": epoch,
            }
        )
        + b"\n"
        for task, outcome, epoch in expected
    )
    counts = {name: sum(row[1] == name for row in expected) for name in ("pass", "fail", "error")}
    lines = [
        "reader: inspect/1",
        "tool version: 0.3.289",
        f"source_sha256: {digest}",
        f"selected scorer: {scorer}, task: order_words, model: mockllm/model, epochs: 3",
        "rows: 27, rounds: 3",
        f"pass: {counts['pass']}, fail: {counts['fail']}, error: {counts['error']}",
    ]
    if counts["error"]:
        lines.append("Notice: 1 sample with an error, so counted as error.")
    captured = capsys.readouterr()
    assert captured.out.splitlines() == [*lines, SENTENCE]
    assert captured.err == ""


@pytest.mark.parametrize("arm", ["baseline", "candidate"])
def test_real_eval_archive(arm: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Inspect 0.3.289 wrote these archives; every member is Zstandard (method 93)."""
    source = REAL / f"{arm}.eval"
    with zipfile.ZipFile(source) as archive:
        assert {info.compress_type for info in archive.infolist()} == {93}
    out = tmp_path / "out.jsonl"
    if not ZSTANDARD:
        assert convert(source, out, "--score", "match") == 3
        assert capsys.readouterr().err == UNREADABLE
        assert not out.exists()
        return
    assert convert(source, out, "--score", "match") == 0
    assert rows(out) == expected_real(arm, "match")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    assert f"source_sha256: {digest}" in capsys.readouterr().out.splitlines()
    assert f'"source_sha256":"{digest}"' in out.read_text("utf-8")


def test_real_logs_give_the_verdict_of_the_inspect_format(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """convert, then verdict, decides as arci verdict --format inspect does on the same logs."""
    for arm in ("baseline", "candidate"):
        assert convert(REAL / f"{arm}.json", tmp_path / f"{arm}.jsonl", "--score", "match") == 0
    converted = [str(tmp_path / "baseline.jsonl"), str(tmp_path / "candidate.jsonl")]
    direct = [str(REAL / "baseline.json"), str(REAL / "candidate.json")]
    codes: list[int] = []
    verdicts: list[str] = []
    for name, files, options in (
        ("converted", converted, [converted[1]]),
        ("direct", direct, ["--score", "match"]),
    ):
        rule = str(tmp_path / f"{name}.yaml")
        assert main(["verdict-rule", "--tasks", files[0], *options, "--out", rule]) == 0
        capsys.readouterr()
        codes.append(main(["verdict", rule, "--baseline", files[0], "--candidate", files[1]]))
        lines = capsys.readouterr().out.splitlines()
        verdicts.append(next(line for line in lines if line.startswith("VERDICT:")))
    assert codes[0] == codes[1] and codes[0] in (0, 1, 2)
    assert verdicts[0] == verdicts[1]


@pytest.mark.parametrize("compression", [zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED])
def test_archive_gives_the_rows_of_the_json_log(
    compression: int, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    samples = [
        sample(task, epoch, value)
        for epoch in (1, 2)
        for task, value in (("a", "C"), ("b", "I"), (7, True), ("d", False))
    ]
    document = log(samples, epochs=2)
    plain = write(tmp_path, "log.json", document)
    packed = write(tmp_path, "log.eval", eval_archive(document, compression))
    with zipfile.ZipFile(packed) as archive:
        assert {info.compress_type for info in archive.infolist()} == {compression}
    assert convert(plain, tmp_path / "plain.jsonl") == 0
    capsys.readouterr()
    assert convert(packed, tmp_path / "packed.jsonl") == 0
    expected = [
        (task, outcome, epoch)
        for epoch in (1, 2)
        for task, outcome in (("a", "pass"), ("b", "fail"), ("7", "pass"), ("d", "fail"))
    ]
    assert rows(tmp_path / "plain.jsonl") == rows(tmp_path / "packed.jsonl") == expected
    digest = hashlib.sha256(packed.read_bytes()).hexdigest()
    assert capsys.readouterr().out.splitlines() == [
        "reader: inspect/1",
        "tool version: 0.3.289",
        f"source_sha256: {digest}",
        "selected scorer: match, task: agent-suite, model: mockllm/model, epochs: 2",
        "rows: 8, rounds: 2",
        "pass: 4, fail: 4, error: 0",
        SENTENCE,
    ]
    # Nothing is extracted: the folder holds the two sources and the two outputs only.
    assert sorted(path.name for path in tmp_path.iterdir()) == [
        "log.eval",
        "log.json",
        "packed.jsonl",
        "plain.jsonl",
    ]


def test_archive_is_told_by_content_not_by_name(tmp_path: Path) -> None:
    document = log()
    packed = write(tmp_path, "renamed.json", eval_archive(document))
    plain = write(tmp_path, "renamed.eval", document)
    assert convert(packed, tmp_path / "packed.jsonl") == 0
    assert convert(plain, tmp_path / "plain.jsonl") == 0
    assert rows(tmp_path / "packed.jsonl") == rows(tmp_path / "plain.jsonl")


def test_one_epoch_rows_carry_no_round(tmp_path: Path) -> None:
    out = tmp_path / "out.jsonl"
    assert convert(write(tmp_path, "log.json", log()), out) == 0
    assert rows(out) == [("a", "pass", None), ("b", "fail", None), ("c", "pass", None)]
    assert all("round" not in json.loads(line) for line in out.read_text("utf-8").splitlines())


@pytest.mark.parametrize("simulated", [False, True])
def test_zstandard_on_a_python_without_it_is_refused_with_one_fixed_line(
    simulated: bool,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    if simulated:
        real_import = importlib.import_module

        def without_zstandard(name: str, package: str | None = None) -> object:
            if name == "compression.zstd":
                raise ModuleNotFoundError(name)
            return real_import(name, package)

        monkeypatch.setattr(inspect_eval.importlib, "import_module", without_zstandard)
    elif ZSTANDARD:
        pytest.skip("this Python reads Zstandard members")
    source = write(tmp_path, "log.eval", with_method(eval_archive(log(), zipfile.ZIP_STORED), 93))
    out = tmp_path / "out.jsonl"
    assert convert(source, out) == 3
    captured = capsys.readouterr()
    assert captured.err == UNREADABLE
    assert captured.out == ""
    assert sorted(path.name for path in tmp_path.iterdir()) == ["log.eval"]


@pytest.mark.parametrize("method", [zipfile.ZIP_BZIP2, zipfile.ZIP_LZMA, 9, 99])
def test_other_compression_methods_are_refused_with_one_fixed_line(
    method: int, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """bzip2 and LZMA are refused too: their standard decoders are not bounded here."""
    document = log()
    if method in (zipfile.ZIP_BZIP2, zipfile.ZIP_LZMA):
        packed = eval_archive(document, method)
        with zipfile.ZipFile(io.BytesIO(packed)) as archive:
            assert json.loads(archive.read("header.json"))["status"] == "success"
    else:
        packed = with_method(eval_archive(document, zipfile.ZIP_STORED), method)
    source = write(tmp_path, "log.eval", packed)
    out = tmp_path / "out.jsonl"
    assert convert(source, out) == 3
    captured = capsys.readouterr()
    assert captured.err == UNSUPPORTED
    assert captured.out == ""
    assert sorted(path.name for path in tmp_path.iterdir()) == ["log.eval"]


def test_unread_members_may_use_any_method(tmp_path: Path) -> None:
    """Only header.json and the samples are opened; the journal is never decompressed."""
    packed = with_method(eval_archive(log(), zipfile.ZIP_STORED), 99, "_journal/start.json")
    with zipfile.ZipFile(io.BytesIO(packed)) as archive:
        assert archive.getinfo("_journal/start.json").compress_type == 99
        with pytest.raises(NotImplementedError):
            archive.read("_journal/start.json")
    out = tmp_path / "out.jsonl"
    assert convert(write(tmp_path, "log.eval", packed), out) == 0
    assert len(rows(out)) == 3
    # The same change to a member that is read is refused.
    packed = with_method(eval_archive(log(), zipfile.ZIP_STORED), 99, "samples/b_epoch_1.json")
    assert convert(write(tmp_path, "sample.eval", packed), tmp_path / "sample.jsonl") == 3


OBJECT_SAMPLES = [
    sample("a", value={"utility": "C", "security": "I"}, scorer="user_task_scorer"),
    sample("b", value={"utility": "I", "security": "C"}, scorer="user_task_scorer"),
]


@pytest.mark.parametrize("packed", [False, True])
def test_object_score_needs_a_key(
    packed: bool, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    document = log(OBJECT_SAMPLES, scorers=["user_task_scorer"])
    source = write(tmp_path, "log.eval", eval_archive(document) if packed else document)
    assert refusal(source, tmp_path, capsys) == (
        'sample "a": the score value is an object with keys "security", "utility"; choose one '
        "with --score-key"
    )
    out = tmp_path / "utility.jsonl"
    assert convert(source, out, "--score-key", "utility") == 0
    assert rows(out) == [("a", "pass", None), ("b", "fail", None)]
    assert (
        "selected scorer: user_task_scorer, key: utility, task: agent-suite, "
        "model: mockllm/model, epochs: 1"
    ) in capsys.readouterr().out.splitlines()
    out = tmp_path / "security.jsonl"
    assert convert(source, out, "--score-key", "security") == 0
    assert rows(out) == [("a", "fail", None), ("b", "pass", None)]


def test_object_score_key_refusals(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source = write(tmp_path, "object.json", log(OBJECT_SAMPLES, scorers=["user_task_scorer"]))
    assert refusal(source, tmp_path, capsys, "--score-key", "missing") == (
        'sample "a": the score value has no key "missing"; its keys are "security", "utility"'
    )
    scalar = write(tmp_path, "scalar.json", log())
    assert refusal(scalar, tmp_path, capsys, "--score-key", "utility") == (
        'sample "a": --score-key was given, but the score value "C" is not an object'
    )
    nested = write(tmp_path, "nested.json", log([sample("a", value={"utility": {"deep": "C"}})]))
    assert refusal(nested, tmp_path, capsys, "--score-key", "utility").startswith(
        'sample "a": the score value {"deep": "C"} cannot be read as pass or fail'
    )


def test_numeric_score_needs_a_threshold(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    samples = [sample("a", value=0.5), sample("b", value=0.25), sample("c", value=1)]
    source = write(tmp_path, "log.json", log(samples))
    assert refusal(source, tmp_path, capsys) == (
        'sample "a": the score value is the number 0.5; set --pass-at-least'
    )
    out = tmp_path / "out.jsonl"
    assert convert(source, out, "--pass-at-least", "1/2") == 0
    assert rows(out) == [("a", "pass", None), ("b", "fail", None), ("c", "pass", None)]
    assert "pass at least: 1/2" in capsys.readouterr().out
    assert refusal(source, tmp_path, capsys, "--pass-at-least", "0.5") == (
        "--pass-at-least must be a rational n/d, for example 1/2"
    )
    keyed = write(tmp_path, "keyed.json", log([sample("a", value={"utility": 0.75})]))
    out = tmp_path / "keyed.jsonl"
    assert convert(keyed, out, "--score-key", "utility", "--pass-at-least", "3/4") == 0
    assert rows(out) == [("a", "pass", None)]


def test_a_number_too_long_to_read_gets_no_threshold_hint(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A threshold would not help: the number is refused with one too."""
    text = json.dumps(log([sample("a", value=7)])).replace('"value": 7', '"value": ' + "9" * 5000)
    source = write(tmp_path, "log.json", text.encode())
    reason = (
        'sample "a": the score value 9999999999999999999999999999999999999... is a number '
        "outside the range that is read (at most 400 digits, exponent from -400 to 400)"
    )
    assert refusal(source, tmp_path, capsys) == reason
    assert refusal(source, tmp_path, capsys, "--pass-at-least", "1/2") == reason


@pytest.mark.parametrize("value", ["P", "N", None, [1, 0], float("nan")])
def test_other_score_values_are_refused(
    value: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = write(tmp_path, "log.json", log([sample("a", value=value)]))
    reason = refusal(source, tmp_path, capsys, "--pass-at-least", "1/2")
    assert reason.startswith('sample "a": the score value ')
    assert reason.endswith(
        "cannot be read as pass or fail (C or true is pass, I or false is fail, a number needs "
        "--pass-at-least)"
    )


@pytest.mark.parametrize("status", ["error", "cancelled", "started", None, 1])
@pytest.mark.parametrize("packed", [False, True])
def test_a_log_that_is_not_a_success_is_refused(
    status: object, packed: bool, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    document = log(status=status)
    if status is None:
        del document["status"]
    source = write(tmp_path, "log.eval", eval_archive(document) if packed else document)
    shown = "null" if status is None else json.dumps(status)
    assert refusal(source, tmp_path, capsys) == (
        f'the log status is {shown}, not "success": the run did not finish, and an unfinished '
        "log would shrink the task set"
    )


@pytest.mark.parametrize("packed", [False, True])
def test_errored_unscored_and_absent_samples_become_error_rows(
    packed: bool, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    failed = sample("b", error={"message": "boom", "traceback": "..."})
    unscored = sample("c")
    unscored["scores"] = {}
    # A sample that failed can still carry a score; the error decides.
    assert failed["scores"]["match"]["value"] == "C"
    document = log([sample("a"), failed, unscored], ids=["a", "b", "c", "d"])
    source = write(tmp_path, "log.eval", eval_archive(document) if packed else document)
    out = tmp_path / "out.jsonl"
    assert convert(source, out) == 0
    assert rows(out) == [
        ("a", "pass", None),
        ("b", "error", None),
        ("c", "error", None),
        ("d", "error", None),
    ]
    lines = capsys.readouterr().out.splitlines()
    assert "pass: 1, fail: 0, error: 3" in lines
    assert lines[-4:-1] == [
        "Notice: 1 sample with an error, so counted as error.",
        "Notice: 1 sample with no error and no score from the selected scorer, so counted "
        "as error.",
        "Notice: 1 sample named by the header (sample ids and epochs) but not in the log, so "
        "counted as error.",
    ]


def test_scorer_selection(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    both = sample("a")
    both["scores"]["includes"] = {"value": "I"}
    source = write(tmp_path, "log.json", log([both], scorers=["match", "includes"]))
    assert refusal(source, tmp_path, capsys) == (
        'the log has 2 scorers ("match", "includes"): choose one with --score'
    )
    assert refusal(source, tmp_path, capsys, "--score", "other") == (
        '--score "other" is not in the log; its scorers are "match", "includes"'
    )
    for scorer, outcome in (("match", "pass"), ("includes", "fail")):
        out = tmp_path / f"{scorer}.jsonl"
        assert convert(source, out, "--score", scorer) == 0
        assert rows(out) == [("a", outcome, None)]


def test_size_bounds(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    document = log()
    packed = write(tmp_path, "log.eval", eval_archive(document))
    plain = write(tmp_path, "log.json", document)
    with zipfile.ZipFile(packed) as archive:
        members = archive.infolist()
        header = archive.getinfo("header.json").file_size
        samples = [i.file_size for i in members if i.filename.startswith("samples/")]
    out = tmp_path / "ok.jsonl"

    monkeypatch.setattr(inspect_eval, "MAX_MEMBERS", len(members) - 1)
    assert refusal(packed, tmp_path, capsys) == (
        f"the .eval archive has more than {len(members) - 1} members"
    )
    monkeypatch.setattr(inspect_eval, "MAX_MEMBERS", len(members))

    monkeypatch.setattr(inspect_eval, "MAX_MEMBER_BYTES", max(samples) - 1)
    assert refusal(packed, tmp_path, capsys) == (
        f"samples/a_epoch_1.json in the .eval archive is larger than {max(samples) - 1} bytes"
    )
    monkeypatch.setattr(inspect_eval, "MAX_MEMBER_BYTES", max(header, *samples))

    monkeypatch.setattr(inspect_eval, "MAX_TOTAL_BYTES", header + sum(samples) - 1)
    assert refusal(packed, tmp_path, capsys) == (
        f"the .eval archive unpacks to more than {header + sum(samples) - 1} bytes in total"
    )
    # The caps count only what is read: the journal and summaries are never unpacked.
    monkeypatch.setattr(inspect_eval, "MAX_TOTAL_BYTES", header + sum(samples))
    assert convert(packed, out) == 0
    capsys.readouterr()

    size = plain.stat().st_size
    monkeypatch.setattr(inspect_eval, "MAX_JSON_BYTES", size - 1)
    assert refusal(plain, tmp_path, capsys) == f"the JSON log is larger than {size - 1} bytes"
    monkeypatch.setattr(inspect_eval, "MAX_JSON_BYTES", size)
    assert convert(plain, tmp_path / "plain.jsonl") == 0
    capsys.readouterr()

    monkeypatch.setattr(inspect_eval, "MAX_ROWS", 2)
    assert refusal(plain, tmp_path, capsys) == (
        "the header names more than 2 samples (sample ids times epochs)"
    )


def test_a_small_member_that_unpacks_past_the_cap_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A deflate member of 1 MiB of zeros is about 1 kB in the file; the cap is on the output."""
    document = log([sample("a", padding="0" * (1 << 20))])
    packed = write(tmp_path, "log.eval", eval_archive(document, zipfile.ZIP_DEFLATED))
    assert packed.stat().st_size < 16_000
    monkeypatch.setattr(inspect_eval, "MAX_MEMBER_BYTES", 1 << 16)
    assert refusal(packed, tmp_path, capsys) == (
        "samples/a_epoch_1.json in the .eval archive is larger than 65536 bytes"
    )


@pytest.mark.parametrize("compression", DEFLATE_AND_ZSTANDARD)
@pytest.mark.parametrize("member", ["header.json", "samples/a_epoch_1.json"])
def test_a_member_that_lies_about_its_size_is_not_unpacked(
    compression: int, member: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The member unpacks to 64 MiB and its entry declares 60 bytes.

    Both size caps pass on the declared size, so only a bounded decompressor stops it.
    """
    padding = "0" * (64 << 20)
    if member == "header.json":
        document = log([sample("a")])
        document["plan"]["padding"] = padding
    else:
        document = log([sample("a", padding=padding)])
    honest = eval_archive(document, compression)
    assert len(honest) < 300_000
    source = write(tmp_path, "log.eval", declaring(honest, member, 60))
    with zipfile.ZipFile(source) as archive:
        assert archive.getinfo(member).file_size == 60
    tracemalloc.start()
    try:
        reason = refusal(source, tmp_path, capsys)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert reason == (
        f"cannot read {member} in the .eval archive: it unpacks to more than the 60 bytes the "
        "archive declares for it"
    )
    # Unpacking the member would hold its 64 MiB; the reader stops one byte past 60.
    assert peak < 8 << 20


@pytest.mark.parametrize("compression", DEFLATE_AND_ZSTANDARD)
def test_many_lying_members_do_not_pass_the_total_cap(
    compression: int, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Twenty members of 8 MiB, each declared as 60 bytes: the first one is refused."""
    samples = [sample(f"s{n:02d}", padding="0" * (8 << 20)) for n in range(20)]
    packed = eval_archive(log(samples), compression)
    for item in samples:
        packed = declaring(packed, f"samples/{item['id']}_epoch_1.json", 60)
    assert refusal(write(tmp_path, "log.eval", packed), tmp_path, capsys) == (
        "cannot read samples/s00_epoch_1.json in the .eval archive: it unpacks to more than the "
        "60 bytes the archive declares for it"
    )


@pytest.mark.parametrize("compression", [zipfile.ZIP_STORED, *DEFLATE_AND_ZSTANDARD])
def test_a_member_must_unpack_to_its_declared_size_and_checksum(
    compression: int, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    packed = eval_archive(log(), compression)
    name = "samples/b_epoch_1.json"
    damaged = f"cannot read {name} in the .eval archive: it is damaged or cut short"
    with zipfile.ZipFile(io.BytesIO(packed)) as archive:
        info = archive.getinfo(name)
    longer = declaring(packed, name, info.file_size + 1)
    assert refusal(write(tmp_path, "longer.eval", longer), tmp_path, capsys) == damaged
    _, entry = headers(packed)[name]
    wrong = bytearray(packed)
    struct.pack_into("<L", wrong, entry + 16, info.CRC ^ 1)
    assert refusal(write(tmp_path, "crc.eval", bytes(wrong)), tmp_path, capsys) == damaged
    # The data is read where the entry says it is: an offset outside the file is refused.
    moved = bytearray(packed)
    struct.pack_into("<L", moved, entry + 42, len(packed) + 10)
    assert refusal(write(tmp_path, "moved.eval", bytes(moved)), tmp_path, capsys) == damaged


@pytest.mark.parametrize("compression", [zipfile.ZIP_STORED, *DEFLATE_AND_ZSTANDARD])
def test_zip64_archives(compression: int, tmp_path: Path) -> None:
    """Large archives use zip64 records: more than 65,535 members, or sizes in an extra field."""
    document = log()
    plain = tmp_path / "plain.jsonl"
    assert convert(write(tmp_path, "plain.eval", eval_archive(document, compression)), plain) == 0

    journal = {f"_journal/summaries/{n}.json": b"[]" for n in range(2, 65_600)}
    many = eval_archive(document, compression, extra=journal)
    assert b"PK\x06\x06" in many and b"PK\x06\x07" in many
    assert convert(write(tmp_path, "many.eval", many), tmp_path / "many.jsonl") == 0

    wide = with_zip64_entries(eval_archive(document, compression))
    with zipfile.ZipFile(io.BytesIO(wide)) as archive:
        assert json.loads(archive.read("header.json"))["status"] == "success"
    assert convert(write(tmp_path, "wide.eval", wide), tmp_path / "wide.jsonl") == 0
    assert rows(plain) == rows(tmp_path / "many.jsonl") == rows(tmp_path / "wide.jsonl")


def test_an_archive_of_65535_members_needs_no_zip64_record(tmp_path: Path) -> None:
    """The end record then holds 65,535, which is also its mark for a zip64 archive."""
    journal = {f"_journal/summaries/{n}.json": b"[]" for n in range(2, 65_529)}
    packed = eval_archive(log(), zipfile.ZIP_STORED, extra=journal)
    with zipfile.ZipFile(io.BytesIO(packed)) as archive:
        assert len(archive.infolist()) == 0xFFFF
    assert b"PK\x06\x06" not in packed
    out = tmp_path / "out.jsonl"
    assert convert(write(tmp_path, "log.eval", packed), out) == 0
    assert len(rows(out)) == 3


def test_the_member_list_is_bounded_before_it_is_loaded(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    packed = eval_archive(log())
    entries = list(headers(packed).values())
    assert len(entries) == 8
    # The sixth entry is not an entry at all. With a cap of 4 the reader stops at the fifth.
    broken = bytearray(packed)
    broken[entries[5][1] : entries[5][1] + 4] = b"junk"
    source = write(tmp_path, "broken.eval", bytes(broken))
    monkeypatch.setattr(inspect_eval, "MAX_MEMBERS", 4)
    assert refusal(source, tmp_path, capsys) == "the .eval archive has more than 4 members"
    monkeypatch.setattr(inspect_eval, "MAX_MEMBERS", 8)
    assert refusal(source, tmp_path, capsys) == "the source is not a readable .eval archive"

    with zipfile.ZipFile(io.BytesIO(packed)) as archive:
        size = len(packed) - 22 - archive.start_dir
    source = write(tmp_path, "log.eval", packed)
    monkeypatch.setattr(inspect_eval, "MAX_DIRECTORY_BYTES", size - 1)
    assert refusal(source, tmp_path, capsys) == (
        f"the member list of the .eval archive is larger than {size - 1} bytes"
    )
    monkeypatch.setattr(inspect_eval, "MAX_DIRECTORY_BYTES", size)
    assert convert(source, tmp_path / "ok.jsonl") == 0


@pytest.mark.parametrize("compression", [zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED])
def test_a_damaged_archive_is_refused_or_read_and_never_crashes(
    compression: int, tmp_path: Path
) -> None:
    """Cut the archive short at 200 places and change 400 single bytes of its records."""
    packed = eval_archive(log(), compression)
    source = tmp_path / "log.eval"
    chooser = random.Random(20261210)
    with zipfile.ZipFile(io.BytesIO(packed)) as archive:
        start = archive.start_dir
    variants = [packed[:cut] for cut in chooser.sample(range(len(packed)), 200)]
    for _ in range(400):
        changed = bytearray(packed)
        # Half of the changes fall in the member list and end record, half anywhere.
        at = chooser.randrange(start if chooser.random() < 0.5 else 0, len(packed))
        changed[at] = chooser.randrange(256)
        variants.append(bytes(changed))
    outcomes = {"read": 0, "refused": 0}
    for variant in variants:
        source.write_bytes(variant)
        try:
            inspect_eval.read(source)
        except inspect_eval.InspectError:
            outcomes["refused"] += 1
        else:
            outcomes["read"] += 1
    assert outcomes["refused"] >= 200 and outcomes["read"] + outcomes["refused"] == 600


def test_strict_json(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    text = json.dumps(log())
    doubled = text.replace('"status": "success"', '"status": "error", "status": "success"')
    assert doubled != text
    plain = write(tmp_path, "log.json", doubled.encode())
    assert refusal(plain, tmp_path, capsys) == "the JSON log has a duplicate JSON key"

    one = json.dumps(sample("a")).replace('"epoch": 1', '"epoch": 2, "epoch": 1')
    packed = write(
        tmp_path,
        "log.eval",
        eval_archive(log([sample("a")]), extra={"samples/a_epoch_1.json": one.encode()}),
    )
    assert refusal(packed, tmp_path, capsys) == (
        "samples/a_epoch_1.json in the .eval archive has a duplicate JSON key"
    )

    for name, content, reason in (
        ("cut.json", text[: len(text) // 2].encode(), "the JSON log is not valid UTF-8 JSON"),
        ("latin.json", text.encode() + b"\xff", "the JSON log is not valid UTF-8 JSON"),
        ("list.json", b"[1, 2]", "the JSON log is not a JSON object"),
        ("empty.json", b" \n", "the source file is empty"),
    ):
        assert refusal(write(tmp_path, name, content), tmp_path, capsys) == reason


def test_nonfinite_numbers_outside_the_scores_are_read(tmp_path: Path) -> None:
    """Inspect writes NaN for a metric it cannot compute, such as the stderr of one sample."""
    text = json.dumps(log()).replace('"total_samples": 3', '"total_samples": 3, "stderr": NaN')
    assert "NaN" in text
    out = tmp_path / "out.jsonl"
    assert convert(write(tmp_path, "log.json", text.encode()), out) == 0
    assert len(rows(out)) == 3


def test_damaged_archives(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    document = log()
    assert refusal(
        write(tmp_path, "nohead.eval", eval_archive(document, header=False)), tmp_path, capsys
    ) == ("the .eval archive has no header.json, so it is not a finished Inspect log")
    assert refusal(write(tmp_path, "junk.eval", b"PK\x03\x04 not a zip"), tmp_path, capsys) == (
        "the source is not a readable .eval archive"
    )

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive, pytest.warns(UserWarning, match="Duplicate"):
        archive.writestr("header.json", json.dumps(document))
        archive.writestr("samples/a_epoch_1.json", json.dumps(sample("a")))
        archive.writestr("samples/a_epoch_1.json", json.dumps(sample("a", value="I")))
    assert refusal(write(tmp_path, "twice.eval", buffer.getvalue()), tmp_path, capsys) == (
        'the .eval archive holds "samples/a_epoch_1.json" twice'
    )

    good = eval_archive(document, zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(io.BytesIO(good)) as archive:
        info = archive.getinfo("samples/a_epoch_1.json")
    broken = bytearray(good)
    start = info.header_offset + 30 + len(info.filename)
    broken[start : start + 8] = b"\xff" * 8
    assert refusal(write(tmp_path, "broken.eval", bytes(broken)), tmp_path, capsys) == (
        "cannot read samples/a_epoch_1.json in the .eval archive: it is damaged or cut short"
    )

    stored = eval_archive(document, zipfile.ZIP_STORED)
    with zipfile.ZipFile(io.BytesIO(stored)) as archive:
        position = archive.start_dir
    while stored[position + 46 : position + 57] != b"header.json":
        name, extra, comment = struct.unpack_from("<HHH", stored, position + 28)
        position += 46 + name + extra + comment
    encrypted = bytearray(stored)
    struct.pack_into("<H", encrypted, position + 8, 0x1)
    assert refusal(write(tmp_path, "locked.eval", bytes(encrypted)), tmp_path, capsys) == (
        "header.json in the .eval archive is encrypted"
    )


def test_samples_that_disagree_with_the_header(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for name, document, reason in (
        (
            "twice",
            log([sample("a"), sample("a")]),
            "duplicate outcome for sample a round 1",
        ),
        (
            "unknown",
            log([sample("a"), sample("z")], ids=["a"]),
            "not a readable Inspect log: sample disagrees with the header",
        ),
        (
            "epoch",
            log([sample("a", 2)]),
            "not a readable Inspect log: sample disagrees with the header",
        ),
        (
            "types",
            log([sample(7)], ids=["7"]),
            "task id 7 appears as both an integer and a string",
        ),
        (
            "scorer",
            log([sample("a", scorer="other")]),
            "not a readable Inspect log: sample scorer absent from the header",
        ),
        ("none", log([]), "not a readable Inspect log: input has no samples"),
    ):
        assert refusal(write(tmp_path, f"{name}.json", document), tmp_path, capsys) == reason

    no_scorers = log()
    no_scorers["eval"]["scorers"] = None
    assert refusal(write(tmp_path, "unscored.json", no_scorers), tmp_path, capsys) == (
        "the log declares no scorer, so its samples have no pass or fail"
    )
    no_dataset = log()
    del no_dataset["eval"]["dataset"]
    assert refusal(write(tmp_path, "nodata.json", no_dataset), tmp_path, capsys) == (
        "not a readable Inspect log: no dataset field"
    )
    assert refusal(write(tmp_path, "other.json", {"status": "success"}), tmp_path, capsys) == (
        "not a readable Inspect log: no eval object"
    )


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="needs named pipes")
def test_a_named_pipe_is_refused_without_waiting_for_a_writer(tmp_path: Path) -> None:
    pipe = tmp_path / "pipe.json"
    os.mkfifo(pipe)
    command = ["-m", "arci", "convert", "--from", "inspect", str(pipe), "--out", "out.jsonl"]
    env = {**os.environ, "PYTHONPATH": str(Path(inspect_eval.__file__).parents[2])}
    done = subprocess.run(
        [sys.executable, *command],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert (done.returncode, done.stdout) == (3, "")
    assert done.stderr == "convert: the source is not a regular file\n"


def test_deeply_nested_values_are_shown_cut_short(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A status, version or score of nested arrays is refused or shown like any other value."""
    deep = "[" * 40 + "]" * 40
    shown = "[" * 37 + "..."
    text = json.dumps(log([sample("a")]))
    status = write(tmp_path, "status.json", text.replace('"success"', deep).encode())
    assert refusal(status, tmp_path, capsys) == (
        f'the log status is {shown}, not "success": the run did not finish, and an unfinished '
        "log would shrink the task set"
    )
    value = write(tmp_path, "value.json", text.replace('"value": "C"', f'"value": {deep}').encode())
    assert refusal(value, tmp_path, capsys).startswith(
        f'sample "a": the score value {shown} cannot be read as pass or fail'
    )
    version = write(
        tmp_path, "version.json", text.replace('"version": 2', f'"version": {deep}').encode()
    )
    out = tmp_path / "version.jsonl"
    assert convert(version, out) == 0
    assert rows(out) == [("a", "pass", None)]
    assert (
        "Notice: inspect/1 was checked against Inspect log version 2; this log declares "
        f"version {shown}."
    ) in capsys.readouterr().out.splitlines()


@pytest.mark.parametrize("depth", [64, 65, 700, 5000])
@pytest.mark.parametrize("field", ['"success"', '"value": "C"', '"version": 2'])
def test_nesting_beyond_the_limit_is_refused_on_every_python(
    depth: int, field: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The limit is the reader's own, so the answer does not depend on the parser's stack."""
    deep = "[" * depth + "]" * depth
    key, _, _ = field.partition(": ")
    text = json.dumps(log([sample("a")]))
    assert text.count(field) == 1
    replaced = text.replace(field, f"{key}: {deep}" if key != field else deep)
    source = write(tmp_path, "deep.json", replaced.encode())
    assert refusal(source, tmp_path, capsys) == "the JSON log: JSON nesting is too deep"


def test_nesting_at_the_limit_is_read(tmp_path: Path) -> None:
    assert inspect_eval.MAX_DEPTH == 64
    deep: object = "x"
    for _ in range(inspect_eval.MAX_DEPTH - 1):
        deep = [deep]
    assert inspect_eval._bounded_depth({"k": deep})  # pyright: ignore[reportPrivateUsage]
    assert not inspect_eval._bounded_depth({"k": [deep]})  # pyright: ignore[reportPrivateUsage]


def test_long_values_are_shown_cut_short(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    wide = write(tmp_path, "wide.json", log(status=[[], {"k": [1, "x"]}, *range(100_000)]))
    assert refusal(wide, tmp_path, capsys).startswith(
        'the log status is [[], {"k": [1, "x"]}, 0, 1, 2, 3, 4, ..., not "success"'
    )
    mixed = write(tmp_path, "mixed.json", log(status={"a": [True, None, 1.5]}))
    assert refusal(mixed, tmp_path, capsys).startswith(
        'the log status is {"a": [true, null, 1.5]}, not "success"'
    )


def test_source_and_option_refusals(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source = write(tmp_path, "log.json", log())
    folder = tmp_path / "logs"
    folder.mkdir()
    assert refusal(folder, tmp_path, capsys) == "the source is a folder: name one log file"
    assert refusal(tmp_path / "missing.json", tmp_path, capsys) == "cannot read the source file"
    assert refusal(source, tmp_path, capsys, "--arm", "with") == (
        "--arm, --prompt and --provider do not apply to inspect"
    )
    out = tmp_path / "out.jsonl"
    assert convert(source, out) == 0
    capsys.readouterr()
    assert convert(source, out) == 3
    assert capsys.readouterr().err == "convert: output already exists\n"
    for option, value in (("--score", "match"), ("--score-key", "k"), ("--pass-at-least", "1/2")):
        code = main(
            ["convert", "--from", "promptfoo", str(source), "--out", str(out), option, value]
        )
        assert code == 3
        assert capsys.readouterr().err == (
            "convert: --score, --score-key and --pass-at-least are only for inspect\n"
        )


def test_other_log_version_and_untested_tool_version_get_notices(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    document = log()
    document["version"] = 3
    document["eval"]["packages"]["inspect_ai"] = "0.3.297"
    assert convert(write(tmp_path, "log.json", document), tmp_path / "out.jsonl") == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[1] == "tool version: 0.3.297"
    assert lines[-3:-1] == [
        "Notice: inspect/1 was not tested with Inspect AI version 0.3.297.",
        "Notice: inspect/1 was checked against Inspect log version 2; this log declares version 3.",
    ]


def test_terminal_controls_in_the_log_are_escaped(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    document = log(scorers=["match\x1b[2J"], samples=[sample("a", scorer="match\x1b[2J")])
    document["eval"]["task"] = "suite\nreader: forged"
    assert convert(write(tmp_path, "log.json", document), tmp_path / "out.jsonl") == 0
    out = capsys.readouterr().out
    assert "\x1b" not in out
    assert "selected scorer: match\\x1b[2J, task: suite\\x0areader: forged" in out
    assert refusal(write(tmp_path, "two.json", document), tmp_path, capsys, "--score", "\x1b") == (
        '--score "\\\\u001b" is not in the log; its scorers are "match\\\\u001b[2J"'
    )
