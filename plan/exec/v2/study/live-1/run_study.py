"""Run Live-1 warm-ups or the registered campaigns under one ten-hour clock."""

import argparse
import json
import os
import re
import signal
import subprocess
import sys
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from env_record import MODELS
from live1_agent import atomic_write

SLOTS = ("G", "Q9", "Q4")
BUDGET_SECONDS = 36_000
KINDS = ("CONTROL", "SUBTLE", "MIXED")


def now() -> str:
    return datetime.now(UTC).isoformat()


def log(root: Path, **event: object) -> None:
    with (root / "study-log.jsonl").open("a", encoding="utf-8") as stream:
        stream.write(json.dumps({"utc": now(), **event}, sort_keys=True) + "\n")


def run(argv: list[str], env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(argv, env=env, capture_output=True, text=True, check=False)


def warmup(root: Path) -> int:
    harness = root / "harness"
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    env.pop("ARCI_CHANGE_ROUND", None)
    env.pop("ARCI_CHANGE_ARM", None)
    summary: dict[str, object] = {}
    for slot, model in zip(SLOTS, MODELS, strict=True):
        folder = root / "warmup" / slot
        folder.mkdir(parents=True)
        env["LIVE1_CAMPAIGN"] = f"warmup-{slot}"
        record = run(
            [sys.executable, str(harness / "env_record.py"), str(folder / "environment.json")], env
        )
        log(
            root,
            phase="warmup",
            slot=slot,
            step="environment",
            status=record.returncode,
            stdout=record.stdout[-500:],
        )
        if record.returncode:
            print(f"{slot}: environment differs from the registration; stop")
            return 3
        started = time.monotonic()
        done = run(
            [
                sys.executable,
                str(harness / "live1_agent.py"),
                "--model",
                model,
                "--arm",
                "base",
                "--tasks",
                "warmup",
                "--out",
                str(folder / "base.jsonl"),
                "--receipts",
                str(folder / "receipts"),
                f"--campaign=warmup-{slot}",
            ],
            env,
        )
        elapsed = time.monotonic() - started
        launch = folder / "receipts" / f"warmup-{slot}-rwarmup-none-launch.json"
        rows = folder / "base.jsonl"
        counts: Counter[str] = Counter()
        admission = "invalid"
        if rows.is_file():
            counts.update(json.loads(line)["outcome"] for line in rows.read_bytes().splitlines())
        else:
            # An interrupted agent may have published receipts before writing the JSONL.
            for receipt in launch.parent.glob(f"warmup-{slot}-rwarmup-none-base-live1-*.json"):
                outcome = json.loads(receipt.read_bytes()).get("grade")
                if outcome is not None:
                    counts[outcome] += 1
        if done.returncode == 0 and rows.is_file() and launch.is_file():
            manifest = json.loads(launch.read_bytes())
            if manifest["terminal_state"] == "complete":
                admission = manifest.get("warmup_admission", "invalid")
        summary[slot] = {
            "model": model,
            "pass": counts["pass"],
            "fail": counts["fail"],
            "error": counts["error"],
            "admission": admission,
            "seconds": round(elapsed, 3),
            "seconds_per_task": round(elapsed / counts.total(), 3) if counts.total() else None,
        }
        atomic_write(root / "warmup.json", (json.dumps(summary, indent=2) + "\n").encode())
        log(
            root,
            phase="warmup",
            slot=slot,
            model=model,
            status=done.returncode,
            stdout=done.stdout.strip(),
            seconds=round(elapsed, 3),
            admission=admission,
        )
        print(f"{slot} {model}: {done.stdout.strip()} admission={admission}")
        if slot == "Q9" and admission == "admitted":
            break
    return 0


def unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate schedule field")
    return fields


def load_schedule(path: Path) -> list[tuple[str, str, str, int]]:
    entries = json.loads(path.read_bytes(), object_pairs_hook=unique_fields)
    if not isinstance(entries, list):
        raise ValueError("expected a list of campaigns")
    schedule: list[tuple[str, str, str, int]] = []
    labels: set[str] = set()
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"label", "model", "kind", "cap"}:
            raise ValueError("expected label, model, kind and cap for every campaign")
        label, model, kind, cap = (entry[k] for k in ("label", "model", "kind", "cap"))
        if not isinstance(label, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", label):
            raise ValueError("invalid campaign label")
        if label.casefold() in labels:
            raise ValueError(f"duplicate campaign label {label}")
        if model not in MODELS or kind not in KINDS or type(cap) is not int or not 5 <= cap <= 60:
            raise ValueError(f"invalid model, kind or cap for {label}")
        labels.add(label.casefold())
        schedule.append((label, model, kind, cap))
    return schedule


def campaigns(root: Path) -> int:
    try:
        schedule = load_schedule(root / "harness" / "caps.json")
        for label, _, _, _ in schedule:
            if os.path.lexists(root / "campaigns" / label):
                raise ValueError(f"output already exists for {label}")
    except (ValueError, OSError) as exc:
        print(f"invalid campaign schedule: {exc}", file=sys.stderr)
        return 3
    deadline = time.monotonic() + BUDGET_SECONDS
    for label, model, kind, cap in schedule:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            log(root, phase="campaigns", label=label, state="not started: 10 hours used")
            continue
        env = {
            **os.environ,
            "PYTHON": sys.executable,
            "LIVE1_ROOT": str(root),
            "LIVE1_CAMPAIGN": label,
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        out = root / "campaigns" / label
        out.mkdir(parents=True)
        log(root, phase="campaigns", label=label, state="start", cap=cap)
        state = "finished"
        with (
            (out / "wrapper.stdout").open("w") as stdout,
            (out / "wrapper.stderr").open("w") as stderr,
        ):
            child = subprocess.Popen(
                [
                    "sh",
                    str(root / "harness" / "run-campaign.sh"),
                    model,
                    kind,
                    str(out),
                    str(cap),
                ],
                env=env,
                stdout=stdout,
                stderr=stderr,
                start_new_session=True,
            )
            try:
                child.wait(timeout=max(0.0, deadline - time.monotonic()))
            except BaseException as exc:  # timeout, or the driver itself interrupted
                state = (
                    "cancelled at 10 hours"
                    if isinstance(exc, subprocess.TimeoutExpired)
                    else f"cancelled: driver interrupted ({type(exc).__name__})"
                )
                interrupted = not isinstance(exc, subprocess.TimeoutExpired)
                os.killpg(child.pid, signal.SIGINT)
                try:
                    child.wait(timeout=300)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGTERM)
                    child.wait()
                if interrupted:
                    log(
                        root,
                        phase="campaigns",
                        label=label,
                        state=state,
                        wrapper_status=child.returncode,
                    )
                    raise
        lines = (out / "wrapper.stdout").read_text(encoding="utf-8").splitlines()
        log(
            root,
            phase="campaigns",
            label=label,
            state=state,
            wrapper_status=child.returncode,
            check_change_status=lines[-1] if lines else None,
        )
        print(f"{label}: {state}, check-change status {lines[-1] if lines else 'none'}", flush=True)
    return 0


def _terminate(signum: int, _frame: object) -> None:
    raise KeyboardInterrupt(f"signal {signum}")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, _terminate)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("warmup", "campaigns"))
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    raise SystemExit(warmup(args.root) if args.phase == "warmup" else campaigns(args.root))
