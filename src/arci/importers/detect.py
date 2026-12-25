"""Tell from its content which tool wrote a result file or folder."""

from __future__ import annotations

from pathlib import Path
from typing import Literal, cast

from arci.importers import harbor, loads_json, skill_creator
from arci.importers.skill_creator import read_bounded

Format = Literal[
    "jsonl",
    "csv",
    "skill-creator",
    "claude-plugin-eval",
    "swebench",
    "harbor",
    "inspect",
    "promptfoo",
]
FORMATS: tuple[Format, ...] = (
    "jsonl",
    "csv",
    "skill-creator",
    "claude-plugin-eval",
    "swebench",
    "harbor",
    "inspect",
    "promptfoo",
)
MAX_BYTES = 64 * 1024 * 1024


class UnknownFormat(ValueError):
    """No reader recognises the source."""


def _folder(source: Path) -> Format:
    if skill_creator.eval_folders(source):
        return "skill-creator"
    if (source / harbor.RESULT).is_file():
        return "harbor"
    if any(
        (child / name).exists()
        for child in source.iterdir()
        if child.is_dir()
        for name in (harbor.RESULT, *harbor.TRIAL_MARKERS)
    ):
        return "harbor"
    raise UnknownFormat("the folder is neither a Harbor job nor a skill-creator iteration")


def _document(doc: object) -> Format | None:
    if not isinstance(doc, dict):
        return None
    keys = cast("dict[str, object]", doc)
    results = keys.get("results")
    if isinstance(results, dict) and "results" in results:
        return "promptfoo"
    if "schemaVersion" in keys and "suite" in keys and "cases" in keys:
        return "claude-plugin-eval"
    if "resolved_ids" in keys:
        return "swebench"
    if "eval" in keys and ("samples" in keys or "status" in keys):
        return "inspect"
    if "runs" in keys and ("run_summary" in keys or "metadata" in keys):
        return "skill-creator"
    if "task_name" in keys and "trial_name" in keys:
        return "harbor"
    return None


def detect(source: Path) -> Format:
    """Name the format. The extension decides for .csv and .jsonl, the content for the rest."""
    if source.is_dir():
        return _folder(source)
    suffix = source.suffix.lower()
    if suffix == ".csv":
        return "csv"
    if suffix in (".jsonl", ".ndjson"):
        return "jsonl"
    raw = read_bounded(source, MAX_BYTES)
    if raw.startswith(b"PK") or suffix == ".eval":
        return "inspect"
    if len(raw) > MAX_BYTES:
        raise UnknownFormat("the file is larger than 64 MiB; name its format with --from")
    try:
        text = raw.decode("utf-8-sig")
        found = _document(loads_json(text, allow_nonfinite=True))
    except RecursionError:
        found = None
    except ValueError:
        # Several JSON objects, one per line, whatever the file is called.
        lines = [line for line in raw.split(b"\n") if line.strip()][:2]
        if len(lines) == 2 and all(line.strip().startswith(b"{") for line in lines):
            return "jsonl"
        found = None
    if found is None:
        raise UnknownFormat("no reader recognises the file; name its format with --from")
    return found
