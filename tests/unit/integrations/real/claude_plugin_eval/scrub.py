"""Scrub one Claude plugin eval export into a new JSON file."""

import json
import re
import sys
from pathlib import Path

TRACE = re.compile(r"/private/tmp/e-[A-Za-z0-9]{6}/out/trace\.jsonl")
EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")


def scrub(source: Path, destination: Path) -> None:
    doc = json.loads(source.read_bytes())
    suite = doc["suite"]
    suite["root"] = Path(suite["root"]).name
    for plugin in suite["plugins"]:
        plugin["path"] = Path(plugin["path"]).name
    for case in doc["cases"]:
        for runs in case["arms"].values():
            for run in runs:
                assert TRACE.fullmatch(run["tracePath"])
    output = json.dumps(doc, ensure_ascii=False, indent=2) + "\n"
    assert all(
        fragment not in output for fragment in ("/Users/", "-Users-", "/home/", "scratchpad")
    )
    assert not EMAIL.search(output)
    with destination.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(output)


if __name__ == "__main__":
    scrub(Path(sys.argv[1]), Path(sys.argv[2]))
