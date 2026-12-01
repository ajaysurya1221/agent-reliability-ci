"""Operations executed by recount inside the selected offline ARCI package."""

import hashlib
import json
import re
import sys
from importlib import import_module
from pathlib import Path
from typing import Any


def canonical_design(tasks: list[str], cap: int, rc: bool, options: list[str]) -> dict[str, Any]:
    from arci.hashing import hash_record
    from arci.outcomes import rule_from_inventory
    from arci.suite_schedule import arm_order

    if rc:
        from arci.change_rule import extend_rule, rule_fields

        # The RC adds a validator argument to the released inventory API.
        outcomes = import_module("arci.outcomes")

        base = outcomes.rule_from_inventory(
            tasks, outcomes.outcome_rule_fields, margin="1/10", max_rounds=cap
        )
        base = base.model_copy(update={"fixed_before_runs": True})
        pairs = [option.split("=", 1) for option in options]
        flags = dict(pairs)
        fields = rule_fields(
            extend_rule(
                base,
                "round" if flags.get("--cluster") == "round" else "none",
                flags.get("--floor"),
                [v for k, v in pairs if k == "--critical"],
                flags.get("--critical-margin"),
            )
        )
    else:
        base = rule_from_inventory(tasks, margin="1/10", max_rounds=cap)
        fields = base.model_copy(update={"fixed_before_runs": True}).model_dump(
            mode="json", exclude_none=True
        )
    digest = hash_record(fields)
    return dict(rule=fields, arm_order=[list(arm_order(digest, 0, n)) for n in range(1, cap + 1)])


def verify_cancelled(root: Path, completed: int) -> None:
    from arci.change import CANCELLATION_LINE
    from arci.change_manifest import verify_manifest

    # The pinned RC exposes prefix replay only inside its report implementation.
    from arci.change_report import _replay  # pyright: ignore[reportPrivateUsage]

    root = root.resolve(strict=True)
    manifest_bytes = (root / "manifest.json").read_bytes()
    manifest = verify_manifest(root, expected_sha256=hashlib.sha256(manifest_bytes).hexdigest())
    evidence = manifest.evidence
    lines = evidence["verdict.txt"].decode().splitlines()
    if (
        manifest.stop_reason != "cancelled"
        or manifest.verdict_line != CANCELLATION_LINE
        or CANCELLATION_LINE not in lines
        or any(line.startswith("VERDICT:") for line in lines)
    ):
        raise ValueError("inconsistent cancellation manifest")
    decisions = {name for name in evidence if name.endswith("/decision.json")}
    if decisions != {f"round-{n:03d}/decision.json" for n in range(1, completed + 1)}:
        raise ValueError("cancelled decision inventory differs from completed prefix")
    if "plan.json" in evidence:

        def read(path: Path) -> bytes:
            return evidence[path.relative_to(root).as_posix()]

        _, last, _, _ = _replay(
            root, json.loads(evidence["plan.json"]), completed, read, redact_task_ids=False
        )
        if last is not None and last.verdict != "INCONCLUSIVE":
            # The manifest can retain launch-output entries even after those files are removed.
            names = [entry["path"] for entry in json.loads(manifest_bytes)["files"]]
            names.extend(path.name for path in root.glob("round-*"))
            names.extend(line[2:] for line in lines if line.startswith("  round-"))
            if any(
                (match := re.match(r"round-(\d+)(?:/|$)", name)) and int(match[1]) > completed
                for name in names
            ):
                raise ValueError("launch after terminal decision")
    elif completed or any(name.startswith("round-") for name in evidence):
        raise ValueError("cancelled rounds without a plan")


if __name__ == "__main__":
    from importlib.metadata import version

    operation, package = sys.argv[1:]
    # A missing distribution / interpreter is distinguishable from a rule or replay failure.
    installed = version("agent-reliability-ci")
    required = "3.0.0" if package == "release" else "3.5.0"
    if installed != required:
        sys.exit(f"ARCI {required} unavailable")
    print("ARCI " + installed, flush=True)
    args = json.load(sys.stdin)
    if operation == "rule":
        print(json.dumps(canonical_design(**args)))
    elif operation == "cancelled":
        verify_cancelled(Path(args["root"]), args["completed"])
        print("null")
    else:
        sys.exit("unknown operation")
