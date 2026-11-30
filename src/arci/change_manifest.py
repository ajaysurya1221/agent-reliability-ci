"""File inventory for a completed campaign, including portable evidence artifacts."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
from collections.abc import Generator, Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from io import BufferedReader
from pathlib import Path, PurePosixPath
from tempfile import NamedTemporaryFile

from arci.hashing import hash_bytes
from arci.importers import loads_json
from arci.importers.claude_plugin_eval import reported_cost


@dataclass(frozen=True)
class ManifestCheck:
    verdict_line: str
    stop_reason: str
    cost_fields: dict[str, int]


def _kind(name: str) -> str:
    if name in {"rule.yaml", "rule.sha256", "plan.json", "verdict.txt", "provenance.json"}:
        return "evidence"
    if re.fullmatch(
        r"(?:round-[0-9]+|discovery)/(?:(?:baseline|candidate)\.(?:snapshot\.(?:xml|csv|jsonl)|exit)|decision\.json)",
        name,
    ):
        return "evidence"
    return "launch-output"


def _parts(name: str) -> tuple[str, ...]:
    path = PurePosixPath(name)
    if (
        not path.parts
        or path.is_absolute()
        or ".." in path.parts
        or str(path) != name
        or "\x00" in name
        or "\\" in name
    ):
        raise ValueError("invalid campaign-relative name")
    return path.parts


@contextmanager
def _open_file(root: Path, name: str) -> Generator[BufferedReader, None, None]:
    *folders, leaf = _parts(name)
    with ExitStack() as stack:
        flags = os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW
        fd = os.open(root, flags)
        stack.callback(os.close, fd)
        for folder in folders:
            fd = os.open(folder, flags, dir_fd=fd)
            stack.callback(os.close, fd)
        fd = os.open(leaf, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=fd)
        with open(fd, "rb") as stream:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise ValueError("expected a regular campaign file")
            yield stream


def _names(root: Path) -> Iterator[str]:
    def fail(exc: OSError) -> None:
        raise exc

    if root.is_symlink() or not root.is_dir():
        raise ValueError("expected a campaign directory")
    for folder, dirs, files in os.walk(root, onerror=fail):
        if any((Path(folder) / name).is_symlink() for name in dirs):
            raise ValueError("symlink in campaign")
        for name in files:
            yield (Path(folder) / name).relative_to(root).as_posix()


def _reports_cost(campaign: Path) -> bool:
    try:
        with _open_file(campaign, "plan.json") as stream:
            plan = loads_json(stream.read().decode())
    except FileNotFoundError:
        # A launch can fail before discovery creates the registration.
        return False
    return isinstance(plan, dict) and plan.get("format") == "claude-plugin-eval"


def _entry(
    campaign: Path, name: str, reports_cost: bool, trailer: bytes = b""
) -> dict[str, object]:
    entry: dict[str, object] = {"path": name, "kind": _kind(name)}
    with _open_file(campaign, name) as stream:
        if name == "verdict.txt":
            data = stream.read()
            if trailer and not data.endswith(trailer):
                raise ValueError("missing manifest digest line")
            payload = data.removesuffix(trailer)
            if not payload.endswith(b"\n"):
                raise ValueError("incomplete transcript")
            size, digest = len(payload), hash_bytes(payload)
        elif reports_cost and re.fullmatch(
            r"(?:discovery|round-[0-9]+)/(?:baseline|candidate)\.json", name
        ):
            raw = stream.read()
            size, digest = len(raw), hash_bytes(raw)
            if cost := reported_cost(raw):
                entry["cost_field"] = cost[1]
        else:
            size = os.fstat(stream.fileno()).st_size
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return entry | {"size": size, "sha256": digest}


def write_manifest(campaign: Path, *, verdict_line: str, stop_reason: str) -> str:
    """Hash verdict.txt before its footer. Caller appends the returned digest plus LF."""
    destination = campaign / "manifest.json"
    if os.path.lexists(destination):
        raise FileExistsError("campaign manifest already exists")
    reports_cost = _reports_cost(campaign)
    entries = [_entry(campaign, name, reports_cost) for name in sorted(_names(campaign))]
    manifest = {
        "schema": "arci-change-manifest/1",
        "verdict_line": verdict_line,
        "stop_reason": stop_reason,
        "files": entries,
    }
    raw = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
    with NamedTemporaryFile(dir=campaign, delete=False) as stream:
        tmp = Path(stream.name)
        try:
            stream.write(raw)
            stream.close()
            os.replace(tmp, destination)
        finally:
            tmp.unlink(missing_ok=True)
    return hash_bytes(raw)


def verify_manifest(campaign: Path, expected_sha256: str) -> ManifestCheck:
    with _open_file(campaign, "manifest.json") as stream:
        raw = stream.read()
    if hash_bytes(raw) != expected_sha256:
        raise ValueError("manifest digest mismatch")
    doc = loads_json(raw.decode())
    if (
        not isinstance(doc, dict)
        or doc.get("schema") != "arci-change-manifest/1"
        or not isinstance(doc.get("files"), list)
    ):
        raise ValueError("invalid campaign manifest")
    seen: set[str] = set()
    reports_cost = _reports_cost(campaign)
    cost_fields: dict[str, int] = {}
    present = set(_names(campaign)) - {"manifest.json"}
    for entry in doc["files"]:
        if not isinstance(entry, dict) or not isinstance(name := entry.get("path"), str):
            raise ValueError("invalid manifest entry")
        _parts(name)
        if name in seen or name == "manifest.json" or entry.get("kind") != _kind(name):
            raise ValueError("invalid manifest inventory")
        seen.add(name)
        if (
            type(entry.get("size")) is not int
            or entry["size"] < 0
            or not re.fullmatch("[a-f0-9]{64}", str(entry.get("sha256")))
        ):
            raise ValueError("invalid manifest file metadata")
        if "cost_field" in entry:
            field = entry["cost_field"]
            if not reports_cost or field not in ("costUsd", "runs[].costUsd"):
                raise ValueError("invalid launch cost field")
            cost_fields[field] = cost_fields.get(field, 0) + 1
        if name not in present and _kind(name) == "launch-output":
            if (campaign / name).exists():
                raise ValueError("launch output replaced by a directory")
            continue
        if _entry(campaign, name, reports_cost, (expected_sha256 + "\n").encode()) != entry:
            raise ValueError("campaign file differs from manifest")
    if present - seen or "verdict.txt" not in seen:
        raise ValueError("incomplete manifest inventory")
    if not isinstance(doc.get("verdict_line"), str) or not isinstance(doc.get("stop_reason"), str):
        raise ValueError("invalid manifest conclusion")
    return ManifestCheck(doc["verdict_line"], doc["stop_reason"], cost_fields)


def stage_evidence(campaign: Path, destination: Path, *, include_launch_output: bool) -> None:
    """Copy regular campaign files to a fresh artifact staging directory outside the campaign."""
    if destination.resolve().is_relative_to(campaign.resolve()):
        raise ValueError("artifact staging must be outside the campaign")
    destination.mkdir()
    for name in _names(campaign):
        if not include_launch_output and name != "manifest.json" and _kind(name) != "evidence":
            continue
        target = destination / name
        with _open_file(campaign, name) as stream:
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as out:
                shutil.copyfileobj(stream, out)
