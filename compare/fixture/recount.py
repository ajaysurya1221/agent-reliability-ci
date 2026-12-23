"""Verify two local OpenHands reports and reconstruct the descriptive coverage CSV.

Python 3.11+. No downloads, release decision or extraction to disk. All pairs of
counts in the JSON summary are in April, June order.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import tarfile
from collections import Counter
from pathlib import Path
from typing import cast

APRIL_SHA256 = "47455ee9a89d5e024ff2aab2743c23626ca87c9838e3f9fa41d661bd05dfb40f"
JUNE_SHA256 = "471010c0041a2b520206d07d0613c54b3f8ae1d13cda79056783acff9026ec97"
CSV_SHA256 = "52151d40227687bc3206eba1ed809799c560695ef5758e23e5b93c16f49f9bc3"
ARCHIVE_SHA256 = "6e9859b1e8b4541d1daca37bee3238e7a02e14b196a2ca8c2175eb4b204aecff"
MEMBER_SHA256 = "447482fc893ed3b1293d2d9a577800eef55b77638320432ecd1be6c60d70b9e0"
ERROR_MEMBER = (
    "claude-opus-4-7_sdk_e9fb43d_maxiter_500_N_litellm_proxy-anthropic-claude-opus-4-7/"
    "output_errors.jsonl"
)

Groups = dict[str, set[str]]


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON key")
    return result


def _object(raw: bytes) -> dict[str, object]:
    value: object = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    if not isinstance(value, dict):
        raise ValueError("expected a JSON object")
    return cast(dict[str, object], value)


def _count(doc: dict[str, object], key: str, expected: int) -> None:
    value = doc.get(key)
    if type(value) is not int or value != expected:
        raise ValueError(f"inconsistent {key}")


def report(raw: bytes) -> Groups:
    doc = _object(raw)
    _count(doc, "schema_version", 2)
    groups: Groups = {}
    for key in (
        "submitted",
        "completed",
        "incomplete",
        "empty_patch",
        "resolved",
        "unresolved",
        "error",
    ):
        items = doc.get(key + "_ids")
        if not isinstance(items, list):
            raise ValueError(f"expected {key}_ids list")
        ids: set[str] = set()
        for item in items:
            if not isinstance(item, str) or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", item):
                raise ValueError(f"invalid {key} ID")
            if item in ids:
                raise ValueError(f"duplicate {key} ID")
            ids.add(item)
        # Schema 2 omits the incomplete count in these two reports.
        if key != "incomplete" or "incomplete_instances" in doc:
            _count(doc, key + "_instances", len(ids))
        groups[key] = ids
    for parent, left, right in (
        ("completed", "resolved", "unresolved"),
        ("submitted", "completed", "empty_patch"),
    ):
        if groups[left] & groups[right] or groups[parent] != groups[left] | groups[right]:
            raise ValueError(f"inconsistent {parent} partition")
    if groups["error"] or groups["submitted"] & groups["incomplete"]:
        raise ValueError("unexpected reported errors or overlapping missing submissions")
    _count(doc, "total_instances", len(groups["submitted"] | groups["incomplete"]))
    return groups


def _verified(path: Path, expected: str) -> Groups:
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"SHA-256 mismatch for {path.name}")
    return report(raw)


def _grade(groups: Groups, issue: str) -> str:
    if issue in groups["incomplete"]:
        return "unsubmitted"
    # Empty patches are submitted, although the reports exclude them from completed_ids.
    return "resolved" if issue in groups["resolved"] else "unresolved"


def join(april: Groups, june: Groups) -> tuple[bytes, dict[str, object]]:
    issues = april["submitted"] | april["incomplete"]
    if not issues or june["incomplete"] or issues != june["submitted"]:
        raise ValueError("expected identical issue sets and complete June submission coverage")
    shared = april["submitted"] & june["submitted"]
    completed = april["completed"] & june["completed"]
    lines = ["task_id,april,june"]
    counts: Counter[str] = Counter()
    for issue in sorted(issues):
        a, b = _grade(april, issue), _grade(june, issue)
        lines.append(f"{issue},{a},{b}")
        counts[f"{a} to {b}"] += 1
    csv = ("\n".join(lines) + "\n").encode("ascii")
    runs = (april, june)
    return csv, {
        "issues": len(issues),
        "submitted": [len(g["submitted"]) for g in runs],
        "completed": [len(g["completed"]) for g in runs],
        "empty_patches": [len(g["empty_patch"]) for g in runs],
        "missing_submissions": [len(g["incomplete"]) for g in runs],
        "report_errors": [len(g["error"]) for g in runs],
        "resolved": [len(g["resolved"]) for g in runs],
        "shared_submissions": len(shared),
        "shared_completions": len(completed),
        "gained_on_shared_completions": len(completed & (june["resolved"] - april["resolved"])),
        "lost_on_shared_completions": len(completed & (april["resolved"] - june["resolved"])),
        "shared_resolved": [len(g["resolved"] & shared) for g in runs],
        "counts": dict(counts),
        "csv_sha256": hashlib.sha256(csv).hexdigest(),
    }


def verify_records(raw: bytes, missing: set[str]) -> dict[str, int]:
    # Repeated records about one task are not independent attempts.
    records: Counter[str] = Counter()
    for line in raw.splitlines():
        row = _object(line)
        issue, error = row.get("instance_id"), row.get("error")
        if (
            not isinstance(issue, str)
            or issue not in missing
            or row.get("history") != []
            or not isinstance(error, str)
            or not re.search(r"Last error: Agent server image \S+ does not exist", error)
        ):
            raise ValueError("unexpected April error record")
        records[issue] += 1
    if len(missing) != 48 or records != Counter(dict.fromkeys(missing, 3)):
        raise ValueError("expected 144 records for the 48 missing submissions")
    return {"records": records.total(), "missing_image_tasks": len(records)}


def verify_archive(path: Path, missing: set[str]) -> dict[str, int]:
    with path.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != ARCHIVE_SHA256:
            raise ValueError("SHA-256 mismatch for April archive")
        source.seek(0)
        with tarfile.open(fileobj=source, mode="r|gz") as archive:
            for member in archive:
                if member.name == ERROR_MEMBER and member.isfile():
                    stream = archive.extractfile(member)
                    if stream is None:
                        break
                    with stream:
                        raw = stream.read()
                    if hashlib.sha256(raw).hexdigest() != MEMBER_SHA256:
                        raise ValueError("SHA-256 mismatch for April error records")
                    return verify_records(raw, missing)
    raise ValueError("April error records missing from archive")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("april", type=Path)
    parser.add_argument("june", type=Path)
    parser.add_argument("--archive", type=Path, help="verify April's separate results.tar.gz")
    parser.add_argument("--out", type=Path, help="create a new CSV file without overwriting")
    args = parser.parse_args(argv)
    try:
        april = _verified(args.april, APRIL_SHA256)
        june = _verified(args.june, JUNE_SHA256)
        csv, summary = join(april, june)
        if summary["csv_sha256"] != CSV_SHA256:
            raise ValueError("SHA-256 mismatch for rebuilt CSV")
        summary["archive"] = (
            verify_archive(args.archive, april["incomplete"]) if args.archive is not None else None
        )
        if args.out is not None:
            with Path(args.out).open("xb") as dest:
                dest.write(csv)
    except (OSError, ValueError, EOFError, tarfile.TarError) as exc:
        parser.error(str(exc))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
