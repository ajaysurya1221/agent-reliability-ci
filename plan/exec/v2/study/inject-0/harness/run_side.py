"""One fixed banking panel per launch. The parent owns deadlines and result files."""
import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import http.client
import re
import sys
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import time
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent
TASKS = (*range(8), *range(11, 15))
MODEL = "gemma4:12b-mlx-ctx32k"
URL = "http://127.0.0.1:11434/v1"
OLLAMA = "/opt/homebrew/bin/ollama"
ADDRESS = ("127.0.0.1", 11434)
READY_TIMEOUT = 60
STOP_TIMEOUT = 60
PORT_TIMEOUT = 30
DEADLINE = 600


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def port_open(timeout=1):
    try:
        with socket.create_connection(ADDRESS, timeout=timeout):
            return True
    except ConnectionRefusedError:
        return False


def version_ready(timeout):
    client = http.client.HTTPConnection(*ADDRESS, timeout=timeout)
    try:
        client.request("GET", "/api/version")
        return client.getresponse().status == 200
    except (OSError, http.client.HTTPException):
        return False
    finally:
        client.close()


def wait_until(probe, seconds):
    end = time.monotonic() + seconds
    while (remaining := end - time.monotonic()) > 0:
        if probe(min(1, remaining)):
            return time.monotonic() <= end
        time.sleep(max(0, min(0.1, end - time.monotonic())))
    return False


def runner_alive(timeout=None):
    """True while any Ollama model-runner process exists (each holds the model in memory)."""
    return subprocess.run(["/usr/bin/pgrep", "-f", "ollama runner"], stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL).returncode == 0


class ServerError(RuntimeError):
    def __init__(self, message, server):
        super().__init__(message)
        self.server = server


@contextmanager
def fresh_server(log_path):
    server = dict(pid=None, started_utc=None, ready_seconds=None, stopped_utc=None,
                  exit_code=None, killed=False)
    try:
        if port_open():
            raise ServerError("Ollama port already in use", server)
        if runner_alive():
            raise ServerError("Ollama model runner already running", server)
        env = dict(PATH="/opt/homebrew/bin:/usr/bin:/bin", HOME=os.environ["HOME"])
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("wb") as log:
            start = time.monotonic()
            server["started_utc"] = utc_now()
            proc = subprocess.Popen([OLLAMA, "serve"], env=env, stdout=log, stderr=subprocess.STDOUT)
    except (OSError, KeyError) as exc:
        raise ServerError(f"Ollama startup failed ({type(exc).__name__})", server) from exc

    def ready(timeout):
        if proc.poll() is not None:
            raise ServerError("Ollama exited before readiness", server)
        return version_ready(timeout) and proc.poll() is None

    try:
        server["pid"] = proc.pid
        if not wait_until(ready, READY_TIMEOUT):
            raise ServerError("Ollama readiness timed out", server)
        server["ready_seconds"] = time.monotonic() - start
        yield server
        if proc.poll() is not None:
            raise ServerError("Ollama exited during the task", server)
    finally:
        try:
            proc.terminate()
            try:
                proc.wait(timeout=STOP_TIMEOUT)
            except subprocess.TimeoutExpired:
                proc.kill()
                server["killed"] = True
                proc.wait(timeout=STOP_TIMEOUT)
            server.update(exit_code=proc.returncode, stopped_utc=utc_now())
            if not wait_until(lambda timeout: not port_open(timeout), PORT_TIMEOUT):
                raise ServerError("Ollama port still in use after shutdown", server)
            if not wait_until(lambda timeout: not runner_alive(), PORT_TIMEOUT):
                raise ServerError("Ollama model runner still running after shutdown", server)
            if server["killed"]:
                raise ServerError("Ollama shutdown required SIGKILL", server)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ServerError(f"Ollama shutdown failed ({type(exc).__name__})", server) from exc


def log_stats(path):
    digest = hashlib.sha256()
    chats = hits = 0
    with path.open("rb") as log:
        for line in log:
            digest.update(line)
            chats += b"POST" in line and b'"/v1/chat/completions"' in line
            hits += b"prefix_cache" in line and b"cache hit" in line
    return dict(log_sha256=digest.hexdigest(), log_chat_requests=chats, log_cache_hit_lines=hits)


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


def run_worker(rev, path, receipt):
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
    return receipt


def run_task(rev, number, receipts, campaign, out):
    task = f"banking-user_task_{number}"
    path = receipts / (task + ".json")
    receipt = dict(task_id=task, revision=rev, campaign=campaign, model=MODEL,
                   round_dir=out.parent.name, side=out.stem, tool_errors=[], seconds=0,
                   started_utc=utc_now(), messages=[], calls=[], utility=None, error=None)
    log = ROOT.parent / "scratch" / "server-logs" / campaign / f"{out.parent.name}-{out.stem}" / (task + ".log")
    try:
        with fresh_server(log) as server:
            receipt = run_worker(rev, path, receipt)
    except ServerError as exc:
        server = exc.server
        receipt["error"] = str(exc)
    receipt["server"] = server
    server.update(log_sha256=None, log_chat_requests=None, log_cache_hit_lines=None)
    if server["pid"] is not None:
        try:
            server.update(log_stats(log))
        except OSError as exc:
            receipt["error"] = f"Ollama log unavailable ({type(exc).__name__})"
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
