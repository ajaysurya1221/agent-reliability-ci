"""File inventory for a completed campaign, including portable evidence artifacts."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
from collections.abc import Generator, Iterable, Iterator, Mapping
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, field
from fractions import Fraction
from io import BufferedReader
from pathlib import Path, PurePosixPath
from tempfile import NamedTemporaryFile
from typing import cast

from arci.hashing import hash_bytes
from arci.importers import loads_json
from arci.importers.claude_plugin_eval import reported_cost


@dataclass(frozen=True)
class ManifestCheck:
    verdict_line: str
    stop_reason: str
    cost_fields: dict[str, int]
    costs: dict[str, Fraction]
    evidence: dict[str, bytes]
    raw: bytes = b""
    # Every inventoried file, launch output included, as (size, sha256).
    files: dict[str, tuple[int, str]] = field(default_factory=dict[str, tuple[int, str]])
    missing: frozenset[str] = frozenset()  # launch output that was left out of the directory

    @property
    def digest(self) -> str:
        return hash_bytes(self.raw)


# Record 0046: a continued campaign keeps these files of each part before the last one.
CONTINUED = "continued.json"
EARLIER = re.compile(
    r"earlier-([0-9]{3,})/(manifest\.json|verdict\.txt|provenance\.json|continued\.json)"
)
# Record 0054: single runs of tasks. Their result files stay launch output, because evidence is kept
# in memory. The report of such a campaign refuses to go on without them.
CASES = re.compile(
    r"pairs\.jsonl|decision\.json|launch-failure\.json|old-results/[0-9]{3,}\.[a-z]+"
)
REGISTRATION = ("rule.yaml", "rule.sha256", "plan.json")


def _kind(name: str) -> str:
    if name in {*REGISTRATION, "verdict.txt", "provenance.json", CONTINUED}:
        return "evidence"
    if EARLIER.fullmatch(name) or CASES.fullmatch(name):
        return "evidence"
    if re.fullmatch(
        r"(?:round-[0-9]+|discovery)/(?:(?:baseline|candidate)\.(?:snapshot\.(?:xml|csv|jsonl)|exit)|decision\.json|launch-failure\.json)",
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


def _reports_cost(metadata: bytes) -> bool:
    record = loads_json(metadata.decode())
    return isinstance(record, dict) and record.get("format") == "claude-plugin-eval"


def _campaign_reports_cost(campaign: Path) -> bool:
    try:
        with _open_file(campaign, "plan.json") as stream:
            return _reports_cost(stream.read())
    except FileNotFoundError:
        # Discovery can fail before there is a registered plan.
        try:
            with _open_file(campaign, "provenance.json") as stream:
                return _reports_cost(stream.read())
        except FileNotFoundError:
            return False


EXPORT = re.compile(r"(?:discovery|round-[0-9]+)/(?:baseline|candidate)\.json")


def _metadata(name: str, size: int, digest: str) -> dict[str, object]:
    return {"path": name, "kind": _kind(name), "size": size, "sha256": digest}


def _entry(campaign: Path, name: str, reports_cost: bool) -> dict[str, object]:
    with _open_file(campaign, name) as stream:
        if reports_cost and EXPORT.fullmatch(name):
            raw = stream.read()
            entry = _metadata(name, len(raw), hash_bytes(raw))
            if cost := reported_cost(raw):
                entry.update(cost_field=cost[1], cost_usd=str(cost[0]))
            return entry
        if name == "verdict.txt":
            data = stream.read()
            if not data.endswith(b"\n"):
                raise ValueError("incomplete transcript")
            return _metadata(name, len(data), hash_bytes(data))
        return _metadata(
            name,
            os.fstat(stream.fileno()).st_size,
            hashlib.file_digest(stream, "sha256").hexdigest(),
        )


def write_manifest(campaign: Path, *, verdict_line: str, stop_reason: str) -> str:
    """Hash verdict.txt before its footer. Caller appends the returned digest plus LF."""
    destination = campaign / "manifest.json"
    if os.path.lexists(destination):
        raise FileExistsError("campaign manifest already exists")
    reports_cost = _campaign_reports_cost(campaign)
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


def _inventory(raw: bytes) -> tuple[dict[str, object], dict[str, dict[str, object]]]:
    """Validate a manifest by itself: its schema, conclusion, names, kinds and file metadata."""
    doc = loads_json(raw.decode())
    if (
        not isinstance(doc, dict)
        or doc.get("schema") != "arci-change-manifest/1"
        or not isinstance(files := doc.get("files"), list)
    ):
        raise ValueError("invalid campaign manifest")
    entries: dict[str, dict[str, object]] = {}
    for entry in files:
        if not isinstance(entry, dict) or not isinstance(name := entry.get("path"), str):
            raise ValueError("invalid manifest entry")
        _parts(name)
        if name in entries or name == "manifest.json" or entry.get("kind") != _kind(name):
            raise ValueError("invalid manifest inventory")
        if (
            type(size := entry.get("size")) is not int
            or size < 0
            or not re.fullmatch("[a-f0-9]{64}", str(entry.get("sha256")))
        ):
            raise ValueError("invalid manifest file metadata")
        entries[name] = entry
    if not isinstance(doc.get("verdict_line"), str) or not isinstance(doc.get("stop_reason"), str):
        raise ValueError("invalid manifest conclusion")
    return doc, entries


def _files(entries: Mapping[str, Mapping[str, object]]) -> dict[str, tuple[int, str]]:
    return {name: (cast(int, e["size"]), str(e["sha256"])) for name, e in entries.items()}


def _transcript(data: bytes, digest: str) -> bytes:
    """verdict.txt without its footer, the digest of the manifest that covers it."""
    footer = (digest + "\n").encode()
    if not data.endswith(b"\n" + footer):
        raise ValueError("missing manifest digest line")
    return data[: -len(footer)]


def _recorded_costs(
    entries: Mapping[str, Mapping[str, object]], evidence: Mapping[str, bytes]
) -> tuple[dict[str, int], dict[str, Fraction]]:
    reports_cost = _reports_cost(evidence.get("plan.json", evidence.get("provenance.json", b"{}")))
    cost_fields: dict[str, int] = {}
    costs: dict[str, Fraction] = {}
    for name, entry in entries.items():
        if _kind(name) != "launch-output":
            continue
        field = entry.get("cost_field")
        if field is not None:
            if (
                not reports_cost
                or not EXPORT.fullmatch(name)
                or not isinstance(field, str)
                or field not in ("costUsd", "runs[].costUsd")
            ):
                raise ValueError("invalid launch cost field")
            cost_fields[field] = cost_fields.get(field, 0) + 1
        amount = entry.get("cost_usd")
        if amount is not None:
            if (
                not field
                or not isinstance(amount, str)
                or not re.fullmatch(r"[0-9]+(?:/[1-9][0-9]*)?", amount)
            ):
                raise ValueError("invalid launch cost")
            costs[name] = Fraction(amount)
    return cost_fields, costs


def verify_manifest(campaign: Path, expected_sha256: str | None = None) -> ManifestCheck:
    with _open_file(campaign, "manifest.json") as stream:
        raw = stream.read()
    digest = hash_bytes(raw)
    if expected_sha256 is not None and digest != expected_sha256:
        raise ValueError("manifest digest mismatch")
    doc, entries = _inventory(raw)
    present = set(_names(campaign)) - {"manifest.json"}
    evidence: dict[str, bytes] = {}
    for name, entry in entries.items():
        if _kind(name) == "launch-output":
            continue
        with _open_file(campaign, name) as stream:
            data = stream.read()
        if name == "verdict.txt":
            data = _transcript(data, digest)
        if _metadata(name, len(data), hash_bytes(data)) != entry:
            raise ValueError("campaign file differs from manifest")
        evidence[name] = data
    if present - entries.keys() or "verdict.txt" not in evidence:
        raise ValueError("incomplete manifest inventory")
    cost_fields, costs = _recorded_costs(entries, evidence)
    reports_cost = _reports_cost(evidence.get("plan.json", evidence.get("provenance.json", b"{}")))
    for name, entry in entries.items():
        if _kind(name) != "launch-output":
            continue
        if name not in present:
            if (campaign / name).exists():
                raise ValueError("launch output replaced by a directory")
            continue
        actual = _entry(campaign, name, reports_cost)
        # Older inventories retained only the cost source. Recover the amount
        # from the verified export when the artifact includes it.
        if entry.get("cost_usd") is None and "cost_usd" in actual:
            costs[name] = Fraction(str(actual.pop("cost_usd")))
        if actual != entry:
            raise ValueError("campaign file differs from manifest")
    return ManifestCheck(
        str(doc["verdict_line"]),
        str(doc["stop_reason"]),
        cost_fields,
        costs,
        evidence,
        raw,
        _files(entries),
        frozenset(entries.keys() - present),
    )


def conclusion(campaign: Path) -> tuple[str, str]:
    """The verdict line and stop reason that a manifest gives, before anything is verified."""
    with _open_file(campaign, "manifest.json") as stream:
        doc, _ = _inventory(stream.read())
    return str(doc["verdict_line"]), str(doc["stop_reason"])


def runs_single_tasks(campaign: Path) -> bool:
    """Whether this is a campaign with the random-cases rule. No other campaign has this folder.

    Its files are launch output, which may have been left out. Then the manifest still names them.
    """
    if (campaign / "check").is_dir():
        return True
    try:
        with _open_file(campaign, "manifest.json") as stream:
            _, entries = _inventory(stream.read())
    except (OSError, ValueError):
        return False
    return any(name.startswith("check/") for name in entries)


def read_unverified(campaign: Path, name: str) -> str:
    """A text file before anything is verified, or "" when it cannot be read."""
    try:
        with _open_file(campaign, name) as stream:
            return stream.read().decode()
    except (OSError, ValueError):
        return ""


def registered_plan(campaign: Path) -> dict[str, object] | None:
    """plan.json before anything is verified, or None when it cannot be read."""
    try:
        plan = loads_json(read_unverified(campaign, "plan.json"))
    except (ValueError, RecursionError):
        return None
    return cast("dict[str, object]", plan) if isinstance(plan, dict) else None


@dataclass(frozen=True)
class Continuation:
    """What continued.json says about the part of a campaign that it belongs to."""

    manifest_sha256: str
    rounds: int
    budget: dict[str, str]

    def encode(self) -> str:
        return json.dumps({"schema": "arci-continuation/1", **vars(self)}, indent=2) + "\n"

    @staticmethod
    def decode(data: bytes) -> Continuation:
        doc = loads_json(data.decode())
        if not isinstance(doc, dict) or set(doc) != {
            "schema",
            "manifest_sha256",
            "rounds",
            "budget",
        }:
            raise ValueError("invalid continuation record")
        digest, rounds, budget = doc["manifest_sha256"], doc["rounds"], doc["budget"]
        if (
            doc["schema"] != "arci-continuation/1"
            or not isinstance(digest, str)
            or type(rounds) is not int
            or rounds < 1
            or not isinstance(budget, dict)
            or not all(isinstance(value, str) for value in budget.values())
        ):
            raise ValueError("invalid continuation record")
        return Continuation(digest, rounds, cast("dict[str, str]", budget))


_RESERVED = re.compile(r"earlier-[0-9]+(/|$)")


def carried(name: str, rounds: int) -> bool:
    """Whether a file belongs to the registration, discovery or the first rounds."""
    if name in REGISTRATION:
        return True
    folder, _, leaf = name.partition("/")
    match = re.fullmatch(r"round-([0-9]+)", folder)
    return bool(leaf) and (folder == "discovery" or bool(match and 1 <= int(match[1]) <= rounds))


def earlier_parts(names: Iterable[str]) -> int:
    """Count the earlier-NNN folders of a continued campaign and check what they hold."""
    held: dict[int, set[str]] = {}
    others: set[str] = set()
    for name in names:
        if match := EARLIER.fullmatch(name):
            held.setdefault(int(match[1]), set()).add(match[2])
            if f"earlier-{int(match[1]):03d}" != name.partition("/")[0]:
                raise ValueError("invalid earlier part")
        elif _RESERVED.match(name):
            raise ValueError(f"unexpected file in an earlier part: {name}")
        else:
            others.add(name)
    count = len(held)
    first = {"manifest.json", "verdict.txt", "provenance.json"}
    if (
        held.keys() != set(range(1, count + 1))
        or any(held[n] != first | ({CONTINUED} if n > 1 else set[str]()) for n in held)
        or (CONTINUED in others) != bool(count)
    ):
        raise ValueError("incomplete earlier parts")
    return count


def previous_part(check: ManifestCheck) -> tuple[Continuation, ManifestCheck] | None:
    """Rebuild the verified inventory of the campaign that this one continues (record 0046).

    Every byte comes from check, which has verified it. The result passes the same full report
    check as a campaign directory, and may itself be a continued campaign.
    """
    count = earlier_parts(check.files)
    if not count:
        return None
    link = Continuation.decode(check.evidence[CONTINUED])
    folder = f"earlier-{count:03d}/"
    raw = check.evidence[folder + "manifest.json"]
    if hash_bytes(raw) != link.manifest_sha256:
        raise ValueError("continued manifest digest mismatch")
    doc, entries = _inventory(raw)
    files = _files(entries)
    own = {"provenance.json"} | ({CONTINUED} if count > 1 else set[str]())
    evidence: dict[str, bytes] = {}
    for name, (size, digest) in files.items():
        if _kind(name) == "launch-output":
            continue
        if name == "verdict.txt":
            data = _transcript(check.evidence[folder + name], link.manifest_sha256)
        elif name in own:
            data = check.evidence[folder + name]
        elif carried(name, link.rounds) or EARLIER.fullmatch(name):
            data = check.evidence.get(name)
        else:
            raise ValueError("unexpected evidence in an earlier part")
        if data is None or (len(data), hash_bytes(data)) != (size, digest):
            raise ValueError(f"earlier part differs from its manifest: {name}")
        evidence[name] = data
    kept = {
        name: entry
        for name, entry in check.files.items()
        if carried(name, link.rounds) or (EARLIER.fullmatch(name) and not name.startswith(folder))
    }
    if not {"verdict.txt", *own} <= evidence.keys():
        raise ValueError("earlier part differs from its manifest")
    if changed := sorted(name for name, entry in kept.items() if files.get(name) != entry):
        raise ValueError(f"earlier part differs from its manifest: {changed[0]}")
    cost_fields, costs = _recorded_costs(entries, evidence)
    # An older inventory without amounts: the outer one has read them from the exports.
    for name, amount in check.costs.items():
        if carried(name, link.rounds):
            costs.setdefault(name, amount)
    return link, ManifestCheck(
        str(doc["verdict_line"]), str(doc["stop_reason"]), cost_fields, costs, evidence, raw, files
    )


_NEW = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)


def verify_copy(campaign: Path, rounds: int) -> None:
    """Check what an unfinished continued campaign took over against the earlier manifest."""
    evidence: dict[str, bytes] = {}
    files: dict[str, tuple[int, str]] = {}
    for name in _names(campaign):
        if name in ("verdict.txt", "provenance.json"):
            continue
        if _kind(name) == "evidence":
            with _open_file(campaign, name) as stream:
                evidence[name] = stream.read()
            files[name] = len(evidence[name]), hash_bytes(evidence[name])
        elif carried(name, rounds) or _RESERVED.match(name):
            with _open_file(campaign, name) as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
                files[name] = os.fstat(stream.fileno()).st_size, digest
    if previous_part(ManifestCheck("", "", {}, {}, evidence, files=files)) is None:
        raise ValueError("incomplete earlier parts")


def copy_campaign(source: Path, check: ManifestCheck, rounds: int, root: Path) -> None:
    """Write the part of a verified campaign that a continued one takes over.

    Evidence is written from the verified bytes. Launch output is copied when it is there and
    must match its recorded size and digest.
    """
    for name, (size, digest) in check.files.items():
        if not carried(name, rounds):
            continue
        if name in check.missing:
            continue
        target = root / name
        # A folder is as private as the one it is copied from, and so is what it holds.
        for folder in reversed(PurePosixPath(name).parents[:-1]):
            if not (root / folder).is_dir():
                mode = stat.S_IMODE((source / folder).lstat().st_mode)
                (root / folder).mkdir(mode & 0o777 | 0o700)
        if name in check.evidence:
            # A snapshot is as private as the one it is copied from.
            mode = 0o600 if ".snapshot." in name else 0o666
            with os.fdopen(os.open(target, _NEW, mode), "wb") as out:
                out.write(check.evidence[name])
            continue
        with _open_file(source, name) as stream:
            # The copy is as private as the original.
            mode = stat.S_IMODE(os.fstat(stream.fileno()).st_mode) & 0o666
            with os.fdopen(os.open(target, _NEW, mode), "wb") as out:
                shutil.copyfileobj(stream, out)
        with target.open("rb") as copy:
            if (
                os.fstat(copy.fileno()).st_size != size
                or hashlib.file_digest(copy, "sha256").hexdigest() != digest
            ):
                raise ValueError(f"campaign file changed while it was copied: {name}")


def earlier_files(check: ManifestCheck) -> dict[str, bytes]:
    """The earlier-NNN files that a campaign continuing this one holds."""
    count = earlier_parts(check.files)
    files = {name: data for name, data in check.evidence.items() if EARLIER.fullmatch(name)}
    folder = f"earlier-{count + 1:03d}/"
    files[folder + "manifest.json"] = check.raw
    files[folder + "verdict.txt"] = check.evidence["verdict.txt"] + (check.digest + "\n").encode()
    files[folder + "provenance.json"] = check.evidence["provenance.json"]
    if count:
        files[folder + CONTINUED] = check.evidence[CONTINUED]
    return files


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
