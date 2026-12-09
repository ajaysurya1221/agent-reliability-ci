"""Fetch the evaluation reports Gate-0 replays, pinned to one dataset revision.

Source: Hugging Face dataset ASSERT-KTH/agentic-evals-artifacts (CC-BY-4.0),
the artifacts of "On Randomness in Agentic Evals" (arXiv 2602.07150).

The script prints structure only: file names, sizes and hashes. It never prints
or stores a pass count, so it is safe to run before the registration is pushed.

    python fetch.py download DATA_DIR      # download, then write MANIFEST.sha256
    python fetch.py verify DATA_DIR        # compare DATA_DIR with MANIFEST.sha256
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

DATASET = "ASSERT-KTH/agentic-evals-artifacts"
REVISION = "5db0c4b69382d160a313d7ceaded915398c63e13"
HOST = "https://huggingface.co"
CONFIGS = (
    "nano-agent-Qwen_Qwen3-32B",
    "nano-agent-Qwen_Qwen3-32B-temp0",
    "nano-agent-agentica-org_DeepSWE-Preview",
    "nano-agent-agentica-org_DeepSWE-Preview__temp0",
    "nano-agent-mistral_devstral-2512",
    "nano-agent-mistral_devstral-2512__temp0",
    "r2e-gym-Qwen_Qwen3-32B",
    "r2e-gym-Qwen_Qwen3-32B__temp0",
    "r2e-gym-agentica-org__DeepSWE-preview",
    "r2e-gym-agentica-org__DeepSWE-preview__temp0",
    "r2e-gym-mistral_devstral-2512",
    "r2e-gym-mistral_devstral-2512__temp0",
)
RUNS = 10
TASKS = 500
MAX_REPORT_BYTES = 1_000_000
MANIFEST = Path(__file__).with_name("MANIFEST.sha256")
RUN_INDEX = re.compile(r"(?:^|_)(\d+)$")


def get(url: str) -> tuple[bytes, str]:
    last: Exception | None = None
    for attempt in range(5):
        try:
            with urllib.request.urlopen(url, timeout=120) as response:
                return response.read(), response.headers.get("Link", "")
        except (urllib.error.URLError, TimeoutError) as error:
            last = error
            time.sleep(2**attempt)
    raise SystemExit(f"cannot fetch {url}: {last}")


def tree() -> list[tuple[str, int]]:
    """Every file path and size in the pinned revision."""
    url = f"{HOST}/api/datasets/{DATASET}/tree/{REVISION}?recursive=true&limit=1000"
    files: list[tuple[str, int]] = []
    while url:
        body, link = get(url)
        for entry in json.loads(body):
            if entry["type"] == "file":
                files.append((entry["path"], int(entry["size"])))
        match = re.search(r'<([^>]+)>;\s*rel="next"', link)
        url = match.group(1) if match else ""
    return files


def run_index(run_dir: str) -> int:
    match = RUN_INDEX.search(run_dir)
    if not match:
        raise SystemExit(f"run directory without a trailing run number: {run_dir}")
    return int(match.group(1))


def candidates(files: list[tuple[str, int]]) -> dict[tuple[str, int], list[str]]:
    """Small .json files directly inside each run directory of the twelve setups."""
    found: dict[tuple[str, int], list[str]] = {}
    for path, size in files:
        parts = path.split("/")
        if len(parts) != 3 or parts[0] not in CONFIGS:
            continue
        if not parts[2].endswith(".json") or size >= MAX_REPORT_BYTES:
            continue
        found.setdefault((parts[0], run_index(parts[1])), []).append(path)
    return found


def is_report(body: bytes) -> bool:
    try:
        value = json.loads(body)
    except ValueError:
        return False
    return isinstance(value, dict) and isinstance(value.get("resolved_ids"), list)


def local_name(config: str, run: int) -> str:
    return f"{config}/run-{run}.json"


def download(data: Path) -> None:
    found = candidates(tree())
    lines: list[str] = []
    for config in CONFIGS:
        runs = sorted(run for name, run in found if name == config)
        if runs != list(range(RUNS)):
            raise SystemExit(f"{config}: expected runs 0..{RUNS - 1}, found {runs}")
        for run in runs:
            reports: list[tuple[str, bytes]] = []
            for path in sorted(found[(config, run)]):
                quoted = urllib.parse.quote(path)
                body, _ = get(f"{HOST}/datasets/{DATASET}/resolve/{REVISION}/{quoted}")
                if is_report(body):
                    reports.append((path, body))
            if len(reports) != 1:
                raise SystemExit(f"{config} run {run}: {len(reports)} report files, expected 1")
            path, body = reports[0]
            target = data / local_name(config, run)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)
            digest = hashlib.sha256(body).hexdigest()
            lines.append(f"{digest}  {local_name(config, run)}  {len(body)}  {path}")
            print(f"{digest[:12]}  {len(body):>7}  {path}")
    MANIFEST.write_text("\n".join(lines) + "\n", encoding="utf-8")
    structure(data)
    print(f"wrote {MANIFEST.name}: {len(lines)} files")


def manifest() -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    for line in MANIFEST.read_text(encoding="utf-8").splitlines():
        digest, name, _size, _source = line.split("  ", 3)
        rows.append((digest, name))
    return rows


def verify(data: Path) -> None:
    rows = manifest()
    if len(rows) != len(CONFIGS) * RUNS:
        raise SystemExit(f"manifest lists {len(rows)} files, expected {len(CONFIGS) * RUNS}")
    for digest, name in rows:
        actual = hashlib.sha256((data / name).read_bytes()).hexdigest()
        if actual != digest:
            raise SystemExit(f"hash mismatch: {name}")
    structure(data)
    print(f"verified {len(rows)} files against {MANIFEST.name}")


def structure(data: Path) -> None:
    """Checks that do not depend on, and do not reveal, any outcome."""
    universe: set[str] = set()
    for config in CONFIGS:
        for run in range(RUNS):
            raw = (data / local_name(config, run)).read_bytes()
            if not raw.lstrip(b" \t\r\n").startswith(b"{"):
                # A byte-order mark or UTF-16 would be read differently by the two counts.
                raise SystemExit(f"{config} run {run}: file does not start with '{{'")
            raw.decode("utf-8")
            report = json.loads(raw)
            resolved = report["resolved_ids"]
            if len(resolved) != len(set(resolved)) or not all(isinstance(t, str) for t in resolved):
                raise SystemExit(f"{config} run {run}: resolved_ids is not a list of distinct ids")
            for key, value in report.items():
                if key.endswith("_ids") and isinstance(value, list):
                    universe.update(value)
    if len(universe) != TASKS:
        raise SystemExit(f"task universe has {len(universe)} ids, expected {TASKS}")
    print(f"structure ok: {len(CONFIGS)} setups x {RUNS} runs, {TASKS} task ids in the union")


def main(argv: list[str]) -> int:
    if len(argv) != 3 or argv[1] not in ("download", "verify"):
        print(__doc__)
        return 2
    (download if argv[1] == "download" else verify)(Path(argv[2]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
