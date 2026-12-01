"""ARCI package selection and the allowed check-change arguments for Live-2."""

import hashlib
import json
import os
import re
import sys
from collections.abc import Sequence
from fractions import Fraction
from pathlib import Path
from typing import Any, NamedTuple

from tasks import MANIFEST

RELEASE = "agent-reliability-ci==3.0.0"


MODELS = ("gemma4:12b-mlx-ctx32k", "qwen3.5:9b-nvfp4-ctx32k", "qwen3.5:4b-mlx-ctx32k")
CANDIDATE_ARMS = {"CONTROL": "base", "MIXED": "mixed", "PLANTED": "planted"}


def rc_wheel(root: Path) -> tuple[Path, str]:
    path = Path(os.environ.get("LIVE2_RC_WHEEL", ""))
    if not path.is_absolute():
        raise ValueError("LIVE2_RC_WHEEL must be an absolute wheel path")
    path = path.resolve(strict=True)
    if (
        not path.is_relative_to(root.resolve(strict=True))
        or path.suffix != ".whl"
        or not path.is_file()
    ):
        raise ValueError("LIVE2_RC_WHEEL must be a wheel file under LIVE2_ROOT")
    with path.open("rb") as stream:
        return path, hashlib.file_digest(stream, "sha256").hexdigest()


def expected_record(harness: Path) -> dict[str, Any]:
    pin = os.environ.get("LIVE2_EXPECTED_SHA256", "")
    if not re.fullmatch("[0-9a-f]{64}", pin):
        raise ValueError("LIVE2_EXPECTED_SHA256 requires 64 lowercase hex digits")
    raw = (harness / "expected.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != pin:
        raise ValueError("expected.json SHA-256 differs from LIVE2_EXPECTED_SHA256")
    record = json.loads(raw, object_pairs_hook=unique_fields)
    if not isinstance(record, dict):
        raise ValueError("expected.json must be a mapping")
    return record


def package_spec(arci: str, root: Path, harness: Path) -> str:
    if arci == "3.0.0":
        return RELEASE
    if arci != "rc":
        raise ValueError("arci must be 3.0.0 or rc")
    expected = expected_record(harness)
    if not expected.get("rc_wheel_sha256"):
        raise ValueError("expected.json must contain rc_wheel_sha256 for RC campaigns")
    path, digest = rc_wheel(root)
    if digest != expected["rc_wheel_sha256"]:
        raise ValueError("RC wheel SHA-256 differs from expected.json")
    return str(path)


def validate_options(arci: str, tasks: str, options: Sequence[str]) -> None:
    if tasks not in ("study", "warmup"):
        raise ValueError("tasks must be study or warmup")
    if arci not in ("3.0.0", "rc") or (options and arci != "rc"):
        raise ValueError("extra check-change options require arci rc")
    task_ids = {f"live1-{t['seed']}" for t in json.loads(MANIFEST.read_bytes())[tasks]}
    critical: set[str] = set()
    has_margin = False
    for option in options:
        name, _, value = option.partition("=")
        if name == "--critical" and value in task_ids and value not in critical:
            critical.add(value)
        elif name in ("--critical-margin", "--floor"):
            if not re.fullmatch(r"[+-]?(?:[0-9]+/[0-9]+|[0-9]*\.[0-9]+|[0-9]+)", value):
                raise ValueError(f"expected a rational in {option!r}")
            try:
                rate = Fraction(value)
            except ZeroDivisionError as exc:
                raise ValueError(f"zero denominator in {option!r}") from exc
            if not 0 <= rate < 1 or (name == "--floor" and not rate) or rate.denominator > 9999999:
                raise ValueError(f"rate outside RC range in {option!r}")
            has_margin |= name == "--critical-margin"
        elif option != "--cluster=round":
            raise ValueError(f"invalid check-change option {option!r}")
    if has_margin and not critical:
        raise ValueError("--critical-margin requires a --critical task")


def unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate schedule field")
    return fields


class Campaign(NamedTuple):
    label: str
    model: str
    kind: str
    cap: int
    arci: str
    tasks: str
    options: list[str]


def registered_bytes(path: Path) -> bytes:
    raw = path.read_bytes()
    expected = expected_record(path.parent)
    hashes = expected.get("harness_sha256")
    if not isinstance(hashes, dict) or hashes.get(path.name) != hashlib.sha256(raw).hexdigest():
        raise ValueError(f"{path.name} SHA-256 differs from expected.json")
    return raw


def load_schedule(path: Path) -> list[Campaign]:
    entries = json.loads(registered_bytes(path), object_pairs_hook=unique_fields)
    if not isinstance(entries, list):
        raise ValueError("expected a list of campaigns")
    if not entries:
        raise ValueError("empty campaign schedule")
    schedule: list[Campaign] = []
    labels: set[str] = set()
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != set(Campaign._fields):
            raise ValueError(f"expected {', '.join(Campaign._fields)} for every campaign")
        label, model, kind, cap, arci, tasks, options = (entry[k] for k in Campaign._fields)
        if not isinstance(label, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", label):
            raise ValueError("invalid campaign label")
        if label.casefold() in labels:
            raise ValueError(f"duplicate campaign label {label}")
        if (
            model not in MODELS
            or kind not in CANDIDATE_ARMS
            or type(cap) is not int
            or not 5 <= cap <= 80
        ):
            raise ValueError(f"invalid model, kind or cap for {label}")
        if not isinstance(options, list) or not all(isinstance(o, str) for o in options):
            raise ValueError(f"expected an options list of strings for {label}")
        validate_options(arci, tasks, options)
        labels.add(label.casefold())
        schedule.append(Campaign(label, model, kind, cap, arci, tasks, options))
    return schedule


def registered_campaign(harness: Path, label: str) -> Campaign:
    for row in load_schedule(harness / "caps.json"):
        if row.label == label:
            return row
    raise ValueError(f"unregistered campaign label {label!r}")


if __name__ == "__main__":
    try:
        harness = Path(__file__).resolve().parent
        row = registered_campaign(harness, os.environ["LIVE2_CAMPAIGN"])
        if sys.argv[1:] != [row.model, row.kind, str(row.cap), row.arci, row.tasks, *row.options]:
            raise ValueError(f"wrapper arguments differ from registered row {row.label}")
        print(package_spec(row.arci, Path(os.environ["LIVE2_ROOT"]), harness))
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
