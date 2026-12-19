"""Verify the upstream Git snapshot offline. No checkout, agent or network access."""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import os
import subprocess
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from arci.importers import harbor

from .records import HERE, REVISION, SOURCE, load

ROOT = "submissions/terminal-bench/2.0/"
INVENTORY = {"metadata.yaml": 73, "config.json": 245, "result.json": 32803}
DEPTH = {"metadata.yaml": 2, "config.json": 3, "result.json": 4}
RECEIPT = HERE / "upstream.json"
Key = tuple[str, str, str]
Entry = tuple[bytes, list[str]]


def git(repo: Path, *args: str, data: bytes = b"") -> bytes:
    return subprocess.check_output(
        ["git", "-C", str(repo.resolve()), *args],
        input=data,
        env={
            **os.environ,
            "GIT_NO_LAZY_FETCH": "1",
            "GIT_ALLOW_PROTOCOL": "",
            "GIT_NO_REPLACE_OBJECTS": "1",
            "GIT_TERMINAL_PROMPT": "0",
        },
    )


def inventory(tree: bytes) -> list[Entry]:
    files: list[Entry] = []
    for item in tree.rstrip(b"\x00").split(b"\x00"):
        header, raw = item.split(b"\t", 1)
        mode, kind, oid = header.split()
        path = raw.decode("utf8")
        parts = path.removeprefix(ROOT).split("/")
        if DEPTH.get(parts[-1]) != len(parts):
            continue
        if not path.startswith(ROOT) or mode not in (b"100644", b"100755") or kind != b"blob":
            raise ValueError("unexpected upstream file type or path")
        files.append((oid, parts))
    if Counter(p[-1] for _, p in files) != INVENTORY:
        raise ValueError("incomplete upstream object inventory")
    return files


def unpack(batch: list[Entry], data: bytes) -> Iterator[tuple[list[str], bytes]]:
    stream = io.BytesIO(data)
    for expected, parts in batch:
        header = stream.readline().split()
        if len(header) != 3 or header[:2] != [expected, b"blob"]:
            raise ValueError("missing or unexpected Git blob")
        size = header[-1]
        payload = stream.read(int(size))
        digest = hashlib.sha1(b"blob " + size + b"\0" + payload, usedforsecurity=False)
        if stream.read(1) != b"\n" or digest.hexdigest().encode() != expected:
            raise ValueError("Git object bytes disagree with pinned tree")
        yield parts, payload
    if stream.read():
        raise ValueError("trailing Git object data")


def blobs(repo: Path, files: list[Entry]) -> Iterator[tuple[list[str], bytes]]:
    for start in range(0, len(files), 256):
        batch = files[start : start + 256]
        oids = b"".join(k + b"\n" for k, _ in batch)
        yield from unpack(batch, git(repo, "cat-file", "--batch", data=oids))


def _text(x: object) -> str:
    return "" if x is None else str(x)


def _trial(sub: str, job: str, folder: str, payload: bytes) -> tuple[list[str], bool]:
    doc: dict[str, Any] = json.loads(payload)
    grade = ((doc.get("verifier_result") or {}).get("rewards") or {}).get("reward")
    outcome = {None: "error", 0: "fail", 1: "pass"}[grade]
    run = doc.get("agent_execution") or {}
    task = doc.get("task_name") or folder.rsplit("__", 1)[0]
    trial = doc.get("trial_name") or folder
    exception = (doc.get("exception_info") or {}).get("exception_type") or ""
    cost = (doc.get("agent_result") or {}).get("cost_usd")
    # Compare the actual byte reader without writing 32,803 trial folders or invoking agents.
    imported = harbor._trial(payload, "input")  # pyright: ignore[reportPrivateUsage]
    if imported.outcome != outcome or imported.has_agent_timeout != (
        exception == "AgentTimeoutError"
    ):
        raise ValueError("Harbor grade or timeout divergence")
    return [
        sub,
        job,
        task,
        trial,
        _text(grade),
        outcome,
        exception,
        _text(doc.get("started_at")),
        _text(doc.get("finished_at")),
        _text(run.get("started_at")),
        _text(run.get("finished_at")),
        _text(doc.get("task_checksum")),
        _text((doc.get("task_id") or {}).get("git_commit_id")),
        # Preserve the original blank convention but audit zero separately.
        str(cost or ""),
    ], cost == 0


def verify(repo: Path) -> dict[str, object]:
    _, subs, source = load()
    selected = {(s.name, t.job, t.trial) for s in subs for t in s.trials}
    tree = git(repo, "ls-tree", "-r", "-z", REVISION, "--", ROOT)
    files = inventory(tree)
    models: dict[str, str] = {}
    config: dict[tuple[str, str], tuple[str, str, str]] = {}
    rows: list[list[str]] = []
    zeros: set[Key] = set()
    for parts, payload in blobs(repo, files):
        sub = parts[0]
        if parts[-1] == "metadata.yaml":
            models[sub] = "|".join(
                line.partition(":")[2].strip().strip('"')
                for line in payload.decode("utf8").splitlines()
                if line.strip().removeprefix("- ").startswith("model_name:")
            )
        elif parts[-1] == "config.json":
            cfg = json.loads(payload)
            o = cfg.get("orchestrator") or {}
            config[sub, parts[1]] = (
                _text(cfg.get("n_attempts")),
                _text(o.get("n_concurrent_trials")),
                _text((o.get("retry") or {}).get("max_retries")),
            )
        else:
            record, zero = _trial(sub, parts[1], parts[2], payload)
            rows.append(record)
            if zero:
                zeros.add((sub, parts[1], record[3]))
    raw = gzip.decompress(SOURCE.read_bytes())
    table = io.StringIO(newline="")
    writer = csv.writer(table)
    header = next(csv.reader([raw.splitlines()[0].decode("utf8")]))
    writer.writerow(header)
    for row in sorted(rows, key=lambda x: (x[0], x[1], x[3])):
        writer.writerow([*row, *config[row[0], row[1]], models.get(row[0], "")])
    if table.getvalue().encode("utf8") != raw:
        raise ValueError("regenerated trial CSV differs from the pinned extraction")
    return {
        "revision": REVISION,
        "inventory": INVENTORY,
        "csv_fields": len(header),
        "uncompressed_sha256": hashlib.sha256(raw).hexdigest(),
        "grade_and_timeout_matches": len(rows),
        "cost_fields": {
            key: {
                "nonzero": source[key + "_cost"]["reported"],
                "zero_exported_as_blank": missing_zero,
                "absent": n - missing_zero - source[key + "_cost"]["reported"],
            }
            for key, n, missing_zero in [
                ("raw", len(rows), len(zeros)),
                ("selected", len(selected), len(zeros & selected)),
            ]
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path, help="trusted local leaderboard Git repository")
    report = verify(parser.parse_args().repo)
    if report != json.loads(RECEIPT.read_bytes()):
        raise ValueError("upstream verification differs from receipt")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
