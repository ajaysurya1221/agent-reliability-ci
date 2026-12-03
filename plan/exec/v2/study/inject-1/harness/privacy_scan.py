"""Scan Live-1 evidence files, ZIP members and decoded receipt bodies before publication."""

import argparse
import base64
import io
import json
import os
import re
import zipfile
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

HOME_MARKERS = (b"/" + b"Users/", b"-" + b"Users-", b"/" + b"home/")
EMAIL = re.compile(rb"[a-zA-Z0-9_.%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")


def bodies(value: Any) -> Iterator[bytes]:
    if isinstance(value, list):
        for item in value:
            yield from bodies(item)
    elif isinstance(value, dict):
        for name, item in value.items():
            if name in ("request_b64", "response_b64"):
                yield base64.b64decode(item, validate=True)
            else:
                yield from bodies(item)


def matches(raw: bytes) -> bool:
    return any(marker in raw for marker in HOME_MARKERS) or bool(EMAIL.search(raw))


def inspect(name: str, raw: bytes) -> bool:
    hit = name.endswith(".pyc") or matches(os.fsencode(name)) or matches(raw)
    if raw.startswith(b"PK") or name.lower().endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            for member in archive.infolist():
                hit |= inspect(member.filename, archive.read(member))
    elif name.endswith(".json") or (
        raw.lstrip().startswith((b"{", b"["))
        and (b'"request_b64"' in raw or b'"response_b64"' in raw)
    ):
        hit |= any(matches(body) for body in bodies(json.loads(raw)))
    return hit


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args(argv)
    root = args.directory.resolve()
    if not root.is_dir():
        return 1
    hits = 0

    def walk_error(exc: OSError) -> None:
        raise exc

    try:
        for directory, folders, files in os.walk(root, onerror=walk_error):
            for name in folders + files:
                path = Path(directory) / name
                if (
                    path.is_symlink()
                    or matches(os.fsencode(path))
                    or (
                        name in files
                        and (not path.is_file() or inspect(str(path), path.read_bytes()))
                    )
                ):
                    hits += 1
    except (OSError, ValueError, TypeError, zipfile.BadZipFile, RuntimeError):
        print("unreadable evidence")
        return 1
    print(f"privacy hits={hits}")
    return int(bool(hits))


if __name__ == "__main__":
    raise SystemExit(main())
