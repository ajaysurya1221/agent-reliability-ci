"""Read the results of Anthropic's skill-creator: ``benchmark.json`` or an iteration folder.

``aggregate_benchmark.py`` writes one entry in ``runs`` per graded run, with the share of checks
that passed. It leaves runs without a readable ``grading.json`` out and always states three runs
per configuration, so the file cannot say what is missing. The folder can: a run folder without a
grade is a run without a grade.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import Any, cast

from arci.hashing import canonical_json, hash_bytes
from arci.importers import decimal_in_bounds, loads_json

READER = "skill-creator/1"
BENCHMARK = "benchmark.json"
GRADING = "grading.json"
CONFIGURATIONS = ("without_skill", "with_skill", "old_skill", "new_skill")
MAX_FILE_BYTES = 64 * 1024 * 1024
MAX_RUNS = 100_000
MAX_NAME = 200
_BAD_ID = "eval_id must be a number or a text of at most 200 letters without a slash"


class SkillCreatorError(ValueError):
    """A fixed reason for refusing a benchmark."""


@dataclass(frozen=True)
class SkillRun:
    test: str
    configuration: str
    number: int
    pass_rate: Fraction | None
    # The texts of the checks that graded the run, as a digest.
    checks: str | None


@dataclass(frozen=True)
class Benchmark:
    runs: tuple[SkillRun, ...]
    source_sha256: str
    # The tests of a folder. A benchmark.json lists only what was graded.
    tests: frozenset[str] | None

    @property
    def configurations(self) -> tuple[str, ...]:
        return tuple(sorted({run.configuration for run in self.runs}))


def _object(value: object, where: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise SkillCreatorError(f"{where} must be an object")
    return cast("dict[str, Any]", value)


def _load(raw: bytes, where: str) -> object:
    try:
        return loads_json(raw.decode("utf-8-sig"), allow_nonfinite=True)
    except RecursionError as exc:
        raise SkillCreatorError(f"{where}: JSON nesting is too deep") from exc
    except ValueError as exc:
        raise SkillCreatorError(f"{where} is not valid UTF-8 JSON") from exc


def _rate(result: dict[str, Any], where: str) -> Fraction | None:
    """The run's share of passed checks, or None when nothing was graded."""
    value = result.get("pass_rate")
    if value is None or (type(result.get("total")) is int and result["total"] == 0):
        return None
    if isinstance(value, bool) or not isinstance(value, int | Decimal):
        raise SkillCreatorError(f"{where}: pass_rate must be a number from 0 to 1")
    number = Decimal(value)
    if number.is_nan():
        return None
    if not decimal_in_bounds(number) or not 0 <= number <= 1:
        raise SkillCreatorError(f"{where}: pass_rate must be a number from 0 to 1")
    return Fraction(number)


def _checks(value: object) -> str | None:
    if not isinstance(value, list) or not value:
        return None
    texts: list[str] = []
    for entry in cast("list[object]", value):
        text = cast("dict[str, Any]", entry).get("text") if isinstance(entry, dict) else None
        if not isinstance(text, str):
            return None
        texts.append(text)
    return hash_bytes(canonical_json(sorted(texts)))


def _known(value: object) -> str | None:
    """An eval_id as text: a number, or a text of a sensible length.

    A slash stands between a skill and its eval_id, so neither may hold one.
    """
    if type(value) is int:
        return str(value) if abs(value) < 10**MAX_NAME else None
    usable = isinstance(value, str) and 0 < len(value) <= MAX_NAME and "/" not in value
    return cast(str, value) if usable else None


def _test(entry: dict[str, Any], where: str) -> str:
    value = _known(entry.get("eval_id"))
    if value is None:
        raise SkillCreatorError(f"{where}: {_BAD_ID}")
    skill = entry.get("skill")
    if skill is None or skill == "":
        return value
    if not isinstance(skill, str) or len(skill) > MAX_NAME or "/" in skill:
        raise SkillCreatorError(f"{where}: skill must be a short text without a slash")
    return f"{skill}/{value}"


def _file(raw: bytes) -> Benchmark:
    doc = _object(_load(raw, "the benchmark"), "the benchmark")
    entries = doc.get("runs")
    if not isinstance(entries, list):
        raise SkillCreatorError("the benchmark has no list of runs")
    if not entries:
        raise SkillCreatorError(
            "the benchmark holds no graded run. Its iteration folder may still hold the grades: "
            "give the folder instead"
        )
    if len(cast("list[object]", entries)) > MAX_RUNS:
        raise SkillCreatorError(f"the benchmark holds more than {MAX_RUNS} runs")
    runs: list[SkillRun] = []
    for index, value in enumerate(cast("list[object]", entries)):
        where = f"runs[{index}]"
        entry = _object(value, where)
        configuration = entry.get("configuration")
        if not isinstance(configuration, str) or not configuration:
            raise SkillCreatorError(f"{where}: configuration must be a text")
        number = entry.get("run_number", 1)
        if type(number) is not int or not 1 <= number <= 999_999_999:
            raise SkillCreatorError(f"{where}: run_number must be a whole number from 1")
        runs.append(
            SkillRun(
                _test(entry, where),
                configuration,
                number,
                _rate(_object(entry.get("result"), f"{where}.result"), where),
                _checks(entry.get("expectations")),
            )
        )
    return Benchmark(tuple(runs), hash_bytes(raw), None)


def read_bounded(path: Path, limit: int) -> bytes:
    """At most one byte more than the limit, without reserving memory for all of it."""
    parts: list[bytes] = []
    left = limit + 1
    with path.open("rb") as stream:
        while left > 0 and (part := stream.read(min(left, 1 << 20))):
            parts.append(part)
            left -= len(part)
    return b"".join(parts)


def _bytes(path: Path) -> bytes:
    try:
        raw = read_bounded(path, MAX_FILE_BYTES)
    except OSError as exc:
        raise SkillCreatorError(f"cannot read {path.name}") from exc
    if len(raw) > MAX_FILE_BYTES:
        raise SkillCreatorError(f"{path.name} is larger than 64 MiB")
    return raw


def eval_folders(source: Path) -> list[Path]:
    """The eval folders of an iteration, in the two layouts that skill-creator reads."""
    base = source / "runs" if (source / "runs").is_dir() else source
    return sorted(path for path in base.glob("eval-*") if path.is_dir())


def _eval_id(folder: Path) -> str:
    """The eval_id that the folder states, else its number, else its name.

    skill-creator itself falls back to the position in the listing. A position changes when a
    folder is added, so it cannot tell which test is which in another folder.
    """
    metadata = folder / "eval_metadata.json"
    if metadata.is_file():
        doc = _load(_bytes(metadata), f"{folder.name}/{metadata.name}")
        stated = cast("dict[str, Any]", doc).get("eval_id") if isinstance(doc, dict) else None
        if stated is not None:
            known = _known(stated)
            if known is None:
                raise SkillCreatorError(f"{folder.name}: {_BAD_ID}")
            return known
    match = re.match(r"eval-(\d{1,9})(?:-|$)", folder.name)
    return str(int(match[1])) if match else folder.name


def _graded(path: Path) -> tuple[Fraction | None, str | None, bytes]:
    if not path.is_file():
        return None, None, b""
    raw = _bytes(path)
    try:
        doc = _load(raw, path.name)
    except SkillCreatorError:
        return None, None, raw
    if not isinstance(doc, dict):
        return None, None, raw
    grading = cast("dict[str, Any]", doc)
    summary = grading.get("summary")
    rate = _rate(cast("dict[str, Any]", summary), path.name) if isinstance(summary, dict) else None
    return rate, _checks(grading.get("expectations") or grading.get("assertion_results")), raw


def _folder(source: Path) -> Benchmark:
    runs: list[SkillRun] = []
    tests: set[str] = set()
    manifest: list[list[str]] = []
    for folder in eval_folders(source):
        test = _eval_id(folder)
        if test in tests:
            raise SkillCreatorError(f"two eval folders have the eval_id {test}")
        tests.add(test)
        for side in sorted(path for path in folder.iterdir() if path.is_dir()):
            numbered = sorted(path for path in side.glob("run-*") if path.is_dir())
            if not numbered and side.name not in CONFIGURATIONS and not (side / GRADING).is_file():
                continue
            places: list[tuple[int, Path]] = []
            for run in numbered:
                match = re.fullmatch(r"run-(\d{1,9})", run.name)
                if match is None or int(match[1]) < 1:
                    raise SkillCreatorError(f"{run.name} is not a numbered run folder")
                places.append((int(match[1]), run / GRADING))
            for number, path in places or [(1, side / GRADING)]:
                rate, checks, raw = _graded(path)
                runs.append(SkillRun(test, side.name, number, rate, checks))
                manifest.append([test, side.name, str(number), hash_bytes(raw)])
                if len(runs) > MAX_RUNS:
                    raise SkillCreatorError(f"the folder holds more than {MAX_RUNS} runs")
    if not runs:
        raise SkillCreatorError("no eval folder with runs found in the folder")
    return Benchmark(tuple(runs), hash_bytes(canonical_json(manifest)), frozenset(tests))


def read(source: Path) -> Benchmark:
    """Read a benchmark.json, or the iteration folder it was made from."""
    result = _folder(source) if source.is_dir() else _file(_bytes(source))
    seen = {(run.test, run.configuration, run.number) for run in result.runs}
    if len(seen) != len(result.runs):
        raise SkillCreatorError("the same eval, configuration and run number appears twice")
    return result
