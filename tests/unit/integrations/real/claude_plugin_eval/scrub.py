"""Scrub one Claude plugin eval export into a new JSON file."""

import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")


def _scrub_trace(obj: dict[str, Any]) -> dict[str, Any]:
    if "tracePath" in obj:
        original = obj["tracePath"]
        if not isinstance(original, str):
            raise ValueError("tracePath must be a string")
        digest = hashlib.sha256(original.encode("utf-8")).hexdigest()
        obj["tracePath"] = "trace://" + digest[:16]
    return obj


def scrub(source: Path, destination: Path) -> None:
    doc = json.loads(source.read_bytes(), object_hook=_scrub_trace)
    suite = doc["suite"]
    suite["root"] = Path(suite["root"]).name
    for plugin in suite["plugins"]:
        plugin["path"] = Path(plugin["path"]).name
    output = json.dumps(doc, ensure_ascii=False, indent=2) + "\n"
    assert all(
        fragment not in output
        for fragment in (
            "/Users/",
            "-Users-",
            "/home/",
            "/private/",
            "/tmp/",
            "/var/",
            "scratchpad",
        )
    )
    assert not EMAIL.search(output)
    with destination.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(output)


if __name__ == "__main__":
    scrub(Path(sys.argv[1]), Path(sys.argv[2]))
