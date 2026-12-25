"""Read one Inspect AI log, a JSON file or a ``.eval`` archive, as pass, fail and error rows.

``inspect eval`` writes a ``.eval`` zip archive by default and one JSON file with
``--log-format json``. Both hold the same log: a header and one sample per sample id and epoch.
A sample with an ``error`` is ``error``. Otherwise the selected scorer's value decides: ``C`` or
true is ``pass``, ``I`` or false is ``fail``, and a number is compared with the pass threshold.
Epochs become rounds. The header and sample checks are those of ``arci verdict --format inspect``
(``arci.importers.inspect_log``).
"""

from __future__ import annotations

import hashlib
import importlib
import json
import os
import stat
import struct
import zlib
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import IO, Any, Protocol, cast

from arci.hashing import hash_bytes
from arci.importers import (
    OutcomeError,
    OutcomeValue,
    decimal_in_bounds,
    inspect_log,
    loads_json,
)
from arci.importers.promptfoo import PromptfooRow as ExportRow

READER = "inspect/1"
# Real logs of this version, JSON and .eval, are read in tests/unit/integrations/test_inspect.py.
TESTED_VERSIONS: tuple[str, ...] = ("0.3.289",)
LOG_VERSION = 2
HEADER = "header.json"
SAMPLES = "samples/"
# A JSON log is parsed in memory as one document, so its cap is lower than an archive's total.
MAX_JSON_BYTES = 1 << 30
MAX_MEMBERS = 100_000
# The archive's list of members. 100,000 entries with names of 600 bytes fit.
MAX_DIRECTORY_BYTES = 64 << 20
# One sample of a long agent run can be tens of megabytes; the caps only stop a runaway file.
MAX_MEMBER_BYTES = 256 << 20
MAX_TOTAL_BYTES = 4 << 30
MAX_ROWS = 1_000_000
# Logs of multi-step agent runs nest about 14 levels deep. The limit keeps the result the same
# on every Python: older parsers give up on deep nesting at a depth that depends on the call.
MAX_DEPTH = 64
UNREADABLE_COMPRESSION = (
    "the .eval archive uses a compression method this Python cannot read (Inspect compresses "
    "with Zstandard, which needs Python 3.14 or later): run Inspect with --log-format json, or "
    "run inspect log convert --to json on the file, then convert the JSON log"
)
UNSUPPORTED_COMPRESSION = (
    "the .eval archive uses a compression method that arci does not read (it reads stored, "
    "deflate and Zstandard members): run Inspect with --log-format json, or run inspect log "
    "convert --to json on the file, then convert the JSON log"
)
NOT_AN_ARCHIVE = "the source is not a readable .eval archive"
_STORED, _DEFLATE, _ZSTANDARD = 0, 8, 93
_ENCRYPTED = 0x1
_UTF8_NAME = 0x800
# The zip records that are read, by their fixed parts: the end record, the zip64 end locator
# and record, a directory entry and a member's local header.
_END = struct.Struct("<4s4H2LH")
_END64_LOCATOR = struct.Struct("<4sLQL")
_END64 = struct.Struct("<4sQ2H2L4Q")
_ENTRY = struct.Struct("<4s6H3L5H2L")
_LOCAL = struct.Struct("<4s5H3L2H")
_ALL_ONES_16, _ALL_ONES_32 = 0xFFFF, 0xFFFFFFFF
_CHUNK = 1 << 16
_SHOWN = 40
_LISTED = 10
# What the sample checks read; the rest of a sample (messages, events) is dropped at once.
_SAMPLE_FIELDS = ("id", "epoch", "error", "scores")


class InspectError(ValueError):
    """A fixed reason for refusing an Inspect log."""


@dataclass(frozen=True)
class InspectResult:
    rows: tuple[ExportRow, ...]
    tool_version: str | None
    source_sha256: str
    kind: str
    task: str | None
    model: str | None
    score: str
    score_key: str | None
    pass_at_least: Fraction | None
    epochs: int
    log_version: object
    errored: int
    unscored: int
    absent: int
    # Integer and string sample ids normalize to the same text in exported rows.
    id_types: tuple[tuple[str, str], ...] = field(default=(), repr=False, compare=False)
    # Why each row is an error, in row order: "crashed", "no grade", "absent", or None.
    causes: tuple[str | None, ...] = field(default=(), repr=False, compare=False)

    @property
    def selection(self) -> str:
        line = f"selected scorer: {self.score}"
        if self.score_key is not None:
            line += f", key: {self.score_key}"
        if self.pass_at_least is not None:
            line += f", pass at least: {self.pass_at_least}"
        return (
            f"{line}, task: {self.task or 'unknown'}, model: {self.model or 'unknown'}, "
            f"epochs: {self.epochs}"
        )

    @property
    def notices(self) -> tuple[str, ...]:
        notices: list[str] = []
        if type(self.log_version) is not int or self.log_version != LOG_VERSION:
            notices.append(
                f"Notice: {READER} was checked against Inspect log version {LOG_VERSION}; this "
                f"log declares version {_value(self.log_version)}."
            )
        if self.errored:
            notices.append(f"Notice: {_samples(self.errored)} with an error, so counted as error.")
        if self.unscored:
            notices.append(
                f"Notice: {_samples(self.unscored)} with no error and no score from the "
                "selected scorer, so counted as error."
            )
        if self.absent:
            notices.append(
                f"Notice: {_samples(self.absent)} named by the header (sample ids and epochs) "
                "but not in the log, so counted as error."
            )
        return tuple(notices)


def _samples(n: int) -> str:
    return f"{n} sample" if n == 1 else f"{n} samples"


def _quoted(text: str) -> str:
    return json.dumps(text, ensure_ascii=False)


def _json_text(value: object, room: int) -> str:
    """A parsed JSON value as JSON text, or at least its first ``room`` characters.

    Each level of nesting uses up room, so the depth of the value does not matter.
    """
    if isinstance(value, Decimal):
        return str(value)
    if not isinstance(value, list | dict):
        return json.dumps(value, ensure_ascii=False)
    pairs: Iterator[tuple[str, object]]
    if isinstance(value, list):
        pairs = (("", item) for item in cast("list[object]", value))
    else:
        items = cast("dict[str, object]", value).items()
        pairs = ((f"{_quoted(key)}: ", item) for key, item in items)
    text = "[" if isinstance(value, list) else "{"
    for index, (label, item) in enumerate(pairs):
        text += (", " if index else "") + label
        if len(text) >= room:
            return text
        text += _json_text(item, room - len(text))
    return text + ("]" if isinstance(value, list) else "}")


def _value(value: object) -> str:
    text = _json_text(value, _SHOWN + 1)
    return text if len(text) <= _SHOWN else text[: _SHOWN - 3] + "..."


def _listed(names: list[str]) -> str:
    shown = ", ".join(_quoted(name) for name in names[:_LISTED])
    return shown + (f" and {len(names) - _LISTED} more" if len(names) > _LISTED else "")


def _bounded_depth(document: object) -> bool:
    """Whether no array or object sits more than MAX_DEPTH levels deep."""
    pending: list[tuple[object, int]] = [(document, 1)]
    while pending:
        value, depth = pending.pop()
        if isinstance(value, dict):
            children: list[object] = list(cast("dict[str, object]", value).values())
        elif isinstance(value, list):
            children = cast("list[object]", value)
        else:
            continue
        if depth > MAX_DEPTH:
            return False
        pending.extend((child, depth + 1) for child in children if isinstance(child, (dict, list)))
    return True


def _document(raw: bytes | bytearray, shown: str) -> dict[str, Any]:
    """Parse one JSON object with the importers' strict reader; every refusal names the file."""
    try:
        document = loads_json(raw.decode("utf-8").removeprefix("﻿"), allow_nonfinite=True)
        if not _bounded_depth(document):
            raise RecursionError
    except RecursionError as exc:
        raise InspectError(f"{shown}: JSON nesting is too deep") from exc
    except (ValueError, ArithmeticError) as exc:
        if str(exc) == "duplicate JSON key":
            raise InspectError(f"{shown} has a duplicate JSON key") from exc
        raise InspectError(f"{shown} is not valid UTF-8 JSON") from exc
    if not isinstance(document, dict):
        raise InspectError(f"{shown} is not a JSON object")
    return cast("dict[str, Any]", document)


@dataclass(frozen=True)
class _Entry:
    """One member as the archive's directory declares it."""

    name: str
    raw_name: bytes
    flags: int
    method: int
    crc: int
    packed: int
    size: int
    offset: int


class _Decoder(Protocol):
    """The part of the standard library's streaming decompressors that is used."""

    @property
    def eof(self) -> bool: ...

    @property
    def needs_input(self) -> bool: ...

    def decompress(self, data: bytes, max_length: int) -> bytes: ...


class _Inflater:
    """zlib's raw deflate decompressor behind the interface of the Zstandard one."""

    def __init__(self) -> None:
        self._inner = zlib.decompressobj(-zlib.MAX_WBITS)
        self._tail = b""

    @property
    def eof(self) -> bool:
        return self._inner.eof

    @property
    def needs_input(self) -> bool:
        return not self._tail

    def decompress(self, data: bytes, max_length: int) -> bytes:
        unpacked = self._inner.decompress(self._tail + data, max_length)
        self._tail = self._inner.unconsumed_tail
        return unpacked


def _decoder(method: int) -> _Decoder | None:
    """A decompressor for the method; None for a stored member."""
    if method == _STORED:
        return None
    if method == _DEFLATE:
        return _Inflater()
    if method != _ZSTANDARD:
        raise InspectError(UNSUPPORTED_COMPRESSION)
    try:
        zstd = importlib.import_module("compression.zstd")
    except ImportError as exc:
        raise InspectError(UNREADABLE_COMPRESSION) from exc
    return cast("_Decoder", zstd.ZstdDecompressor())


def _wide(extra: bytes, narrow: tuple[int, int, int]) -> tuple[int, int, int]:
    """Size, packed size and offset of an entry, with its zip64 field applied.

    The field holds, in this order, each of the three values that is all ones in the entry.
    """
    wide: list[int] = []
    at = 0
    while at + 4 <= len(extra):
        kind, length = struct.unpack_from("<2H", extra, at)
        if kind == 1:
            count = min(length, len(extra) - at - 4) // 8
            wide = list(struct.unpack_from(f"<{count}Q", extra, at + 4))
            break
        at += 4 + length
    values: list[int] = []
    for value in narrow:
        if value != _ALL_ONES_32:
            values.append(value)
        elif wide:
            values.append(wide.pop(0))
        else:
            raise InspectError(NOT_AN_ARCHIVE)
    return values[0], values[1], values[2]


def _read_at(stream: IO[bytes], offset: int, size: int) -> bytes:
    stream.seek(offset)
    return stream.read(size)


def _directory(stream: IO[bytes], length: int) -> bytes:
    """The bytes of the archive's central directory, found from the end record."""
    tail = _read_at(stream, max(0, length - _END.size - _ALL_ONES_16), _END.size + _ALL_ONES_16)
    at = tail.rfind(b"PK\x05\x06")
    if at < 0 or at + _END.size > len(tail):
        raise InspectError(NOT_AN_ARCHIVE)
    size, offset = _END.unpack_from(tail, at)[5:7]
    end = length - len(tail) + at
    if end >= _END64_LOCATOR.size:
        locator = _read_at(stream, end - _END64_LOCATOR.size, _END64_LOCATOR.size)
        if locator[:4] == b"PK\x06\x07":
            # A zip64 archive: the locator names a record that holds the real size and offset.
            end = _END64_LOCATOR.unpack(locator)[2]
            record = _read_at(stream, end, _END64.size) if end <= length else b""
            if len(record) != _END64.size or record[:4] != b"PK\x06\x06":
                raise InspectError(NOT_AN_ARCHIVE)
            size, offset = _END64.unpack(record)[8:]
    if offset + size > end:
        raise InspectError(NOT_AN_ARCHIVE)
    # The bound is on the list as stored, so a long list is refused before it is read.
    if size > MAX_DIRECTORY_BYTES:
        raise InspectError(
            f"the member list of the .eval archive is larger than {MAX_DIRECTORY_BYTES} bytes"
        )
    directory = _read_at(stream, offset, size)
    if len(directory) != size:
        raise InspectError(NOT_AN_ARCHIVE)
    return directory


def _entries(directory: bytes) -> list[_Entry]:
    """The header and sample members; the other members are counted and not kept."""
    wanted: list[_Entry] = []
    at = members = 0
    while at < len(directory):
        if members == MAX_MEMBERS:
            raise InspectError(f"the .eval archive has more than {MAX_MEMBERS} members")
        members += 1
        if at + _ENTRY.size > len(directory) or directory[at : at + 4] != b"PK\x01\x02":
            raise InspectError(NOT_AN_ARCHIVE)
        fields = _ENTRY.unpack_from(directory, at)
        flags, method, crc, packed, size = fields[3], fields[4], *fields[7:10]
        name_length, extra_length, comment_length, offset = *fields[10:13], fields[16]
        at += _ENTRY.size
        raw_name = directory[at : at + name_length]
        extra = directory[at + name_length : at + name_length + extra_length]
        at += name_length + extra_length + comment_length
        if at > len(directory):
            raise InspectError(NOT_AN_ARCHIVE)
        if raw_name != HEADER.encode() and not (
            raw_name.startswith(SAMPLES.encode()) and raw_name.endswith(b".json")
        ):
            continue
        size, packed, offset = _wide(extra, (size, packed, offset))
        name = raw_name.decode("utf-8" if flags & _UTF8_NAME else "cp437", errors="replace")
        wanted.append(_Entry(name, raw_name, flags, method, crc, packed, size, offset))
    return wanted


def _member(stream: IO[bytes], length: int, entry: _Entry, read_so_far: int) -> bytes | bytearray:
    """One member's bytes, unpacked in memory and never past its declared size or the caps."""
    shown = f"{entry.name} in the .eval archive"
    if entry.flags & _ENCRYPTED:
        raise InspectError(f"{shown} is encrypted")
    decoder = _decoder(entry.method)
    if entry.size > MAX_MEMBER_BYTES:
        raise InspectError(f"{shown} is larger than {MAX_MEMBER_BYTES} bytes")
    if read_so_far + entry.size > MAX_TOTAL_BYTES:
        raise InspectError(
            f"the .eval archive unpacks to more than {MAX_TOTAL_BYTES} bytes in total"
        )
    damaged = InspectError(f"cannot read {shown}: it is damaged or cut short")
    # An offset past the end is refused before the seek: a zip64 offset can be any 64-bit value.
    local = _read_at(stream, entry.offset, _LOCAL.size) if entry.offset < length else b""
    if len(local) != _LOCAL.size or local[:4] != b"PK\x03\x04":
        raise damaged
    name_length, extra_length = _LOCAL.unpack(local)[9:]
    start = entry.offset + _LOCAL.size + name_length + extra_length
    if stream.read(name_length) != entry.raw_name or start + entry.packed > length:
        raise damaged
    stream.seek(start)
    data: bytes | bytearray
    if decoder is None:
        data = stream.read(entry.size) if entry.packed == entry.size else b""
    else:
        data = unpacked = bytearray()
        left = entry.packed
        while not decoder.eof:
            chunk = b""
            if decoder.needs_input:
                chunk = stream.read(min(left, _CHUNK))
                left -= len(chunk)
                if not chunk:
                    raise damaged
            try:
                # Never ask for more than one byte past the declared size: a member that
                # unpacks to more is refused without being unpacked.
                piece = decoder.decompress(chunk, entry.size + 1 - len(unpacked))
            except Exception as exc:
                # Each decompressor has its own error type for damaged data.
                raise damaged from exc
            unpacked += piece
            if len(unpacked) > entry.size:
                raise InspectError(
                    f"cannot read {shown}: it unpacks to more than the {entry.size} bytes the "
                    "archive declares for it"
                )
            if not chunk and not piece:
                raise damaged
    if len(data) != entry.size or zlib.crc32(data) != entry.crc:
        raise damaged
    return data


def _archive_log(stream: IO[bytes], length: int) -> dict[str, Any]:
    """The log of a .eval archive: header.json plus the fields read from each sample.

    The archive is read here and not with zipfile, which unpacks a whole member whatever
    size its entry declares.
    """
    try:
        wanted = _entries(_directory(stream, length))
        repeated = [name for name, n in Counter(e.raw_name for e in wanted).items() if n > 1]
        if repeated:
            name = next(e.name for e in wanted if e.raw_name == min(repeated))
            raise InspectError(f"the .eval archive holds {_quoted(name)} twice")
        if not any(entry.raw_name == HEADER.encode() for entry in wanted):
            raise InspectError(
                f"the .eval archive has no {HEADER}, so it is not a finished Inspect log"
            )
        header: dict[str, Any] = {}
        samples: list[dict[str, Any]] = []
        read_so_far = 0
        for entry in wanted:
            data = _member(stream, length, entry, read_so_far)
            read_so_far += len(data)
            document = _document(data, f"{entry.name} in the .eval archive")
            if entry.raw_name == HEADER.encode():
                header = document
            else:
                samples.append({key: document[key] for key in _SAMPLE_FIELDS if key in document})
    except (OSError, struct.error) as exc:
        raise InspectError(NOT_AN_ARCHIVE) from exc
    return {**header, "samples": samples}


def _score_reason(
    exc: inspect_log.ScoreValueError, score_key: str | None, pass_at_least: Fraction | None
) -> str:
    """Why a score value was not read, and which option would read it."""
    shown = f"sample {_quoted(exc.task_id)}"
    value: object = exc.value
    if isinstance(value, dict):
        keys = _listed(sorted(str(key) for key in cast("dict[object, object]", value)))
        if score_key is None:
            return (
                f"{shown}: the score value is an object with keys {keys}; choose one with "
                "--score-key"
            )
        if score_key not in value:
            return f"{shown}: the score value has no key {_quoted(score_key)}; its keys are {keys}"
        value = cast("dict[str, object]", value)[score_key]
    elif score_key is not None:
        return (
            f"{shown}: --score-key was given, but the score value {_value(value)} is not an object"
        )
    if isinstance(value, int | Decimal) and not isinstance(value, bool):
        number = Decimal(value)
        if number.is_finite() and not decimal_in_bounds(number):
            return (
                f"{shown}: the score value {_value(value)} is a number outside the range that "
                "is read (at most 400 digits, exponent from -400 to 400)"
            )
        if number.is_finite() and pass_at_least is None:
            return f"{shown}: the score value is the number {_value(value)}; set --pass-at-least"
    return (
        f"{shown}: the score value {_value(value)} cannot be read as pass or fail (C or true is "
        "pass, I or false is fail, a number needs --pass-at-least)"
    )


def _name(value: object) -> str | None:
    return value if isinstance(value, str) and value else None


def _result(
    log: dict[str, Any],
    kind: str,
    digest: str,
    score: str | None,
    score_key: str | None,
    pass_at_least: Fraction | None,
    unfinished: bool = False,
) -> InspectResult:
    status = log.get("status")
    if status != "success" and not (unfinished and status in ("cancelled", "error")):
        raise InspectError(
            f'the log status is {_value(status)}, not "success": the run did not finish, and an '
            "unfinished log would shrink the task set"
        )
    evaluation = log.get("eval")
    if not isinstance(evaluation, dict):
        raise InspectError("not a readable Inspect log: no eval object")
    evaluation = cast("dict[str, Any]", evaluation)
    if evaluation.get("scorers") is None:
        raise InspectError("the log declares no scorer, so its samples have no pass or fail")
    try:
        names = inspect_log.scorer_names(evaluation)
        if score is None:
            if len(names) > 1:
                raise InspectError(
                    f"the log has {len(names)} scorers ({_listed(names)}): choose one with --score"
                )
            score = names[0]
        elif score not in names:
            raise InspectError(
                f"--score {_quoted(score)} is not in the log; its scorers are {_listed(names)}"
            )
        parsed = inspect_log.read_log(
            log,
            path="the log",
            arm="sample",
            tasks=None,
            seen=set(),
            score=score,
            pass_at_least=pass_at_least,
            score_key=score_key,
        )
    except InspectError:
        raise
    except inspect_log.ScoreValueError as exc:
        raise InspectError(_score_reason(exc, score_key, pass_at_least)) from exc
    except OutcomeError as exc:
        raise InspectError(exc.reason) from exc
    except KeyError as exc:
        raise InspectError(f"not a readable Inspect log: no {exc.args[0]} field") from exc
    except ValueError as exc:
        raise InspectError(f"not a readable Inspect log: {exc}") from exc
    except (TypeError, OverflowError, RecursionError) as exc:
        raise InspectError("not a readable Inspect log") from exc

    epochs = len(parsed.rounds)
    tasks = [task for task, _ in parsed.id_types]
    if epochs * len(tasks) > MAX_ROWS:
        raise InspectError(
            f"the header names more than {MAX_ROWS} samples (sample ids times epochs)"
        )
    for task in tasks:
        try:
            task.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise InspectError("a sample id holds a lone surrogate") from exc
    outcomes: dict[tuple[int, str], OutcomeValue | None] = {
        (row.round, row.task_id): row.outcome for row in parsed.rows
    }
    rows: list[ExportRow] = []
    causes: list[str | None] = []
    counts: Counter[str] = Counter()
    # The header is the task set: a sample it names gets a row even when the log lacks it.
    for epoch in parsed.rounds:
        for task in tasks:
            outcome: OutcomeValue | None = None
            if (epoch, task) not in outcomes:
                counts["absent"] += 1
                causes.append("absent")
            else:
                outcome = outcomes[epoch, task]
                counts["unscored" if outcome is None else outcome] += 1
                causes.append(
                    "no grade" if outcome is None else "crashed" if outcome == "error" else None
                )
            rows.append(ExportRow(task, outcome or "error", epoch if epochs > 1 else None))
    packages = evaluation.get("packages")
    return InspectResult(
        rows=tuple(rows),
        tool_version=_name(cast("dict[str, Any]", packages).get("inspect_ai"))
        if isinstance(packages, dict)
        else None,
        source_sha256=digest,
        kind=kind,
        task=_name(evaluation.get("task")),
        model=_name(evaluation.get("model")),
        score=score,
        score_key=score_key,
        pass_at_least=pass_at_least,
        epochs=epochs,
        log_version=log.get("version"),
        errored=counts["error"],
        unscored=counts["unscored"],
        absent=counts["absent"],
        id_types=parsed.id_types,
        causes=tuple(causes),
    )


def read(
    source: Path,
    *,
    score: str | None = None,
    score_key: str | None = None,
    pass_at_least: Fraction | None = None,
    unfinished: bool = False,
) -> InspectResult:
    """Read a JSON log or a .eval archive; the content, not the file name, tells them apart.

    ``unfinished`` also reads a log that was cancelled or ended with an error. The header names
    every planned sample, so the ones that never ran are still rows. It is for ``arci compare``.
    """
    try:
        if source.is_dir():
            raise InspectError("the source is a folder: name one log file")
        # Without O_NONBLOCK, opening a FIFO would wait for a writer before the check below.
        flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
        with open(os.open(source, flags), "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode):
                raise InspectError("the source is not a regular file")
            # A zip archive starts with PK; a JSON log starts with a brace.
            if stream.read(2) == b"PK":
                stream.seek(0)
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
                kind, log = ".eval archive", _archive_log(stream, info.st_size)
            else:
                stream.seek(0)
                raw = stream.read(MAX_JSON_BYTES + 1)
                if len(raw) > MAX_JSON_BYTES:
                    raise InspectError(f"the JSON log is larger than {MAX_JSON_BYTES} bytes")
                if not raw.strip():
                    raise InspectError("the source file is empty")
                digest = hash_bytes(raw)
                kind, log = "JSON log", _document(raw, "the JSON log")
    except OSError as exc:
        raise InspectError("cannot read the source file") from exc
    try:
        return _result(log, kind, digest, score, score_key, pass_at_least, unfinished)
    except RecursionError as exc:
        raise InspectError("not a readable Inspect log: JSON nesting is too deep") from exc
