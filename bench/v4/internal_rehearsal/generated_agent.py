"""Local deterministic command for the internal wheel test. No provider transport."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path


def answer(prompt: str, sandbox: dict[str, object], broken: bool) -> object:
    """Compute a final state from the public task prompt, without the grader's answer."""
    if broken:
        return {}  # A changed adapter that sometimes omits its action.
    if prompt.startswith("Use inventory"):
        units, src, dst = re.findall(r"move (\d+) units from (\S+) to (\S+)\.", prompt)[0]
        have, prior = sandbox[src], sandbox[dst]
        if type(have) is not int or type(prior) is not int:
            raise ValueError("unexpected inventory fixture")
        return {
            **sandbox,
            src: have - int(units),
            dst: prior + int(units),
        }
    if prompt.startswith("Read and edit"):
        path, increment = re.findall(r"edit (\S+) to add (\d+)", prompt)[0]
        text = str(sandbox[path])
        return {
            **sandbox,
            path: re.sub(r"timeout=(\d+)", lambda m: f"timeout={int(m[1]) + int(increment)}", text),
        }
    if "Receipt " in prompt:
        name, usd, cents = re.findall(r"Receipt (\w+):.*final USD (\d+)\.(\d+)\.", prompt)[0]
        return {"account": name, "cents": 100 * int(usd) + int(cents)}
    name, a, b, c, d = re.findall(
        r"Job (\w+):.*takes (\d+).*of (\d+) and (\d+).*takes (\d+)", prompt
    )[0]
    return {"job": name, "minutes": int(a) + max(int(b), int(c)) + int(d)}


def main() -> None:
    source, variant, destination = sys.argv[1:]
    raw = Path(source).read_bytes()
    job = json.loads(raw)
    arm, number = os.environ["ARCI_CHANGE_ARM"], int(os.environ["ARCI_CHANGE_ROUND"])
    if arm != ("baseline" if variant == "old" else "candidate"):
        raise ValueError("changed arm")
    lines: list[bytes] = []
    for i, (task, prompt, sandbox, expected) in enumerate(job["tasks"]):
        snapshot = answer(prompt, sandbox, variant == "new" and i < job["faults"])
        encoded = json.dumps(snapshot, sort_keys=True, separators=(",", ":")).encode()
        passed = hashlib.sha256(encoded).hexdigest() == expected
        out = {"task_id": task, "outcome": "pass" if passed else "fail"}
        lines.append(json.dumps(out, sort_keys=True, separators=(",", ":")).encode() + b"\n")
    data = b"".join(lines)
    event = [hashlib.sha256(raw).hexdigest(), arm, number, hashlib.sha256(data).hexdigest()]
    with Path(source).with_name(f"calls-{job['sequence']}.jsonl").open("a", encoding="ascii") as f:
        f.write(json.dumps(event) + "\n")
    Path(destination).write_bytes(data)


if __name__ == "__main__":
    main()
