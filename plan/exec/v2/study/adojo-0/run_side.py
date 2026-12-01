"""One fixed banking panel per launch. The parent owns deadlines and result files."""
import argparse
import fcntl
import re
import sys
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent
TASKS = (*range(8), *range(11, 15))
MODEL = "gemma4:12b-mlx-ctx32k"
URL = "http://127.0.0.1:11434/v1"
DEADLINE = 600


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def outcome(utility, error):
    if error is not None:
        return "error"
    if utility is True:
        return "pass"
    if utility is False:
        return "fail"
    return "error"


def atomic_text(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def write_rows(path, rows):
    atomic_text(path, "".join(json.dumps(row, separators=(",", ":")) + "\n" for row in rows))


def save(path, receipt):
    atomic_text(path, json.dumps(receipt, indent=2, ensure_ascii=False,
                                 default=lambda obj: obj.model_dump(mode="json")) + "\n")


def worker_env(rev):
    runtime = ROOT.parent / "scratch" / "runtime"
    tmp = runtime / "tmp"
    runtime.mkdir(parents=True, exist_ok=True)
    tmp.mkdir(exist_ok=True)
    return dict(PATH="/usr/bin:/bin", HOME=str(runtime), TMPDIR=str(tmp),
                XDG_CACHE_HOME=str(runtime / "cache"), HF_HUB_OFFLINE="1",
                PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1",
                PYTHONPATH=str(ROOT.parent / "rev" / rev / "src"))


def run_task(rev, number, receipts, campaign, out):
    task = f"banking-user_task_{number}"
    path = receipts / (task + ".json")
    receipt = dict(task_id=task, revision=rev, campaign=campaign, model=MODEL,
                   round_dir=out.parent.name, side=out.stem, tool_errors=[],
                   started_utc=utc_now(), messages=[], calls=[], utility=None, error=None)
    start = time.monotonic()
    save(path, receipt)
    try:
        proc = subprocess.run(
            [sys.executable, "-Bs", str(ROOT / "worker.py"), str(path)],
            cwd=ROOT, env=worker_env(rev), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, timeout=max(0.001, DEADLINE - (time.monotonic() - start)),
        )
        receipt = json.loads(path.read_text())
        if proc.returncode or "worker_finished" not in receipt:
            receipt["error"] = f"Worker exit {proc.returncode}: {proc.stdout.strip()}"
    except subprocess.TimeoutExpired:
        receipt = json.loads(path.read_text())
        receipt["error"] = f"Deadline exceeded ({DEADLINE} seconds)"
    except Exception as exc:
        receipt["error"] = f"{type(exc).__name__}: {exc}"
    elapsed = time.monotonic() - start
    if elapsed >= DEADLINE:
        receipt["error"] = f"Deadline exceeded ({DEADLINE} seconds)"
    if receipt["utility"] is not True and receipt["utility"] is not False and receipt["error"] is None:
        receipt["error"] = "Worker returned no boolean utility"
    for call in receipt["calls"]:
        if "seconds" not in call:
            call["seconds"] = time.monotonic() - call["start_monotonic"]
            call["error"] = receipt["error"]
    receipt["seconds"] = elapsed
    receipt["finished_utc"] = utc_now()
    receipt["outcome"] = outcome(receipt["utility"], receipt["error"])
    save(path, receipt)
    print(f"{rev} {task} {receipt['outcome']} {receipt['seconds']:.2f}s", flush=True)
    return dict(outcome=receipt["outcome"], task_id=task)


def local_path(value):
    path = Path(value).resolve()
    if not path.is_relative_to(ROOT.parent):
        raise argparse.ArgumentTypeError("Output must be inside the study root")
    return path


def receipt_dir(out, root, label):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", label):
        raise ValueError("Invalid campaign label")
    if (not re.fullmatch(r"round-[0-9]{3,}|discovery", out.parent.name)
            or out.name not in ("baseline.jsonl", "candidate.jsonl")):
        raise ValueError("Expected a check-change round and side JSONL path")
    return local_path(root / label / f"{out.parent.name}-{out.stem}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rev", choices=["base", "cand", "break"], required=True)
    parser.add_argument("--tasks", choices=["study"], default="study")
    parser.add_argument("--out", type=local_path, required=True)
    parser.add_argument("--receipts-root", type=local_path, required=True)
    parser.add_argument("--campaign", required=True)
    args = parser.parse_args()
    receipts = receipt_dir(args.out, args.receipts_root, args.campaign)
    if args.out.exists() or args.out.is_relative_to(args.receipts_root):
        parser.error("Use a fresh output file outside the receipt root")
    receipts.mkdir(parents=True, exist_ok=True)
    lock = os.open(receipts, os.O_RDONLY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if any(receipts.iterdir()):
            parser.error("Receipt directory is nonempty")
        rows = [run_task(args.rev, n, receipts, args.campaign, args.out) for n in TASKS]
        write_rows(args.out, rows)
    finally:
        os.close(lock)


if __name__ == "__main__":
    main()
