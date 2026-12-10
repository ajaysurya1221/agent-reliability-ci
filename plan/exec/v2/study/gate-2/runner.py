"""Gate-2 collection runner.

One round runs every configuration in `configs.json` once. The two providers run side by side;
inside a provider the configurations run one after another, in an order fixed by a hash of the
seed, the round number and the configuration id.

After each run the Inspect log is reduced to one row per task (`<config>.jsonl`) and one
`<config>.meta.json`. The meta file holds timings, error counts, token use and cost, and no
pass or fail count. The runner itself prints no outcome.

Usage (with the study environment's Python, keys file given by GATE2_KEYS_FILE):
    runner.py pilot --label NAME
    runner.py collect [--rounds N]
    runner.py resume [--restart PROVIDER --cause TEXT]

If the collecting machine is replaced, `setup.sh` rebuilds the environment and `resume` goes on
from the pushed copy of the state. A round whose due time has passed at a restart is never run.
"""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import hashlib
import json
import os
import signal
import subprocess
import sys
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import keys  # noqa: E402

CONFIG = json.loads((HERE / "configs.json").read_text(encoding="utf-8"))
REPO = HERE.parents[3]
DATA = HERE / "data"
WORK = Path(os.environ.get("GATE2_WORK", "/home/user/gate2"))
RAW = WORK / "raw"
INSPECT = WORK / "env" / "bin" / "inspect"
STATE = WORK / "state.json"
BRANCH = "study/gate-2"
PROVIDERS = ("anthropic", "openai")
SECRETS: list[bytes] = []
ACTIVE: set[subprocess.Popen[bytes]] = set()


def now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def log(message: str) -> None:
    print(f"{now()} {message}", flush=True)


def order(round_label: str, provider: str) -> list[dict[str, Any]]:
    """The provider's configurations in this round's order.

    An odd round uses the order of the hash. The even round after it uses the same order
    reversed, so that over the two rounds every configuration is as often early as late.
    """
    own = [c for c in CONFIG["configs"] if c["provider"] == provider]
    number = int(round_label[6:]) if round_label.startswith("round-") else 1
    hashed = f"round-{number - 1:02d}" if number % 2 == 0 else round_label
    ranked = sorted(
        own,
        key=lambda c: hashlib.sha256(f"{CONFIG['seed']}|{hashed}|{c['id']}".encode()).hexdigest(),
    )
    return ranked[::-1] if number % 2 == 0 else ranked


def command(config: dict[str, Any], log_dir: Path) -> list[str]:
    suite = CONFIG["suites"][config["suite"]]
    return [
        str(INSPECT),
        "eval",
        f"{HERE / 'tasks.py'}@{suite['task']}",
        "--model",
        config["model"],
        "--log-dir",
        str(log_dir),
        *CONFIG["common_args"],
        *CONFIG["provider_args"][config["provider"]],
        *suite["args"],
        *config["args"],
    ]


def cost(usage: dict[str, dict[str, int]], fallback_model: str) -> float:
    """Cost at list prices. A model name with no price line is priced as the config's model."""
    prices = CONFIG["prices_usd_per_million_tokens"]
    total = 0.0
    for model, u in usage.items():
        price = prices.get(model, prices[fallback_model])
        total += (
            u.get("input_tokens", 0) * price["input"]
            + u.get("input_tokens_cache_write", 0) * price["cache_write"]
            + u.get("input_tokens_cache_read", 0) * price["cache_read"]
            + u.get("output_tokens", 0) * price["output"]
        ) / 1_000_000
    return total


def outcome(sample: Any) -> str:
    """pass, fail or error for one sample. An error or a missing or unreadable score is an error."""
    if sample.error is not None or not sample.scores:
        return "error"
    if len(sample.scores) != 1:
        return "error"
    value = next(iter(sample.scores.values())).value
    if isinstance(value, dict):
        if set(value) != {"utility"}:
            return "error"
        value = value["utility"]
    if value == "C" or value is True or value == 1:
        return "pass"
    if value == "I" or value is False or value == 0:
        return "fail"
    return "error"


def extract(log_file: Path, config: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    from inspect_ai.log import read_eval_log

    record = read_eval_log(str(log_file))
    rows: list[dict[str, Any]] = []
    models: set[str] = set()
    for sample in record.samples or []:
        used = sample.model_usage or {}
        totals = {
            k: sum(getattr(u, k, None) or 0 for u in used.values())
            for k in (
                "input_tokens",
                "output_tokens",
                "input_tokens_cache_write",
                "input_tokens_cache_read",
                "reasoning_tokens",
            )
        }
        if sample.output is not None and sample.output.model:
            models.add(sample.output.model)
        rows.append(
            {
                "task_id": str(sample.id),
                "outcome": outcome(sample),
                "limit": None if sample.limit is None else sample.limit.type,
                "seconds": None if sample.total_time is None else round(sample.total_time, 1),
                "messages": len(sample.messages),
                **totals,
            }
        )
    rows.sort(key=lambda r: r["task_id"])
    usage = {
        m: {k: v for k, v in u.model_dump(exclude_none=True).items() if isinstance(v, int)}
        for m, u in (record.stats.model_usage or {}).items()
    }
    if not usage:  # a stopped run has no totals; its finished tasks were still billed
        keys_ = (
            "input_tokens",
            "output_tokens",
            "input_tokens_cache_write",
            "input_tokens_cache_read",
        )
        usage = {config["model"]: {k: sum(r[k] for r in rows) for k in keys_}}
    meta = {
        "inspect_status": record.status,
        "task": record.eval.task,
        "task_version": record.eval.task_version,
        "packages": record.eval.packages,
        "dataset_samples": record.eval.dataset.samples,
        "rows": len(rows),
        "errors": sum(r["outcome"] == "error" for r in rows),
        "limits": sum(r["limit"] is not None for r in rows),
        "returned_models": sorted(models),
        "eval_config": record.eval.config.model_dump(exclude_none=True),
        "generate_config": record.plan.config.model_dump(exclude_none=True),
        "usage": usage,
        "cost_usd": round(cost(usage, config["model"]), 6),
    }
    return rows, meta


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def stop(child: subprocess.Popen[bytes]) -> int:
    """Interrupt the run so that Inspect can close its log, then kill what is left of it."""
    with contextlib.suppress(ProcessLookupError):
        os.killpg(child.pid, signal.SIGINT)
    try:
        return child.wait(timeout=20)
    except subprocess.TimeoutExpired:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(child.pid, signal.SIGKILL)
        return child.wait()


def void_meta(config: dict[str, Any], round_label: str, reason: str) -> dict[str, Any]:
    expected = CONFIG["suites"][config["suite"]]["tasks"]
    return {
        "config": config["id"],
        "round": round_label,
        "runner_error": reason,
        "returncode": None,
        "seconds": 0.0,
        "expected_tasks": expected,
        "rows": 0,
        "errors": 0,
        "void_tasks": expected,
        "cost_usd": 0.0,
    }


def run_one(config: dict[str, Any], round_label: str, out_dir: Path) -> dict[str, Any]:
    log_dir = RAW / round_label / config["id"]
    log_dir.mkdir(parents=True, exist_ok=False)
    args = command(config, log_dir)
    started = now()
    clock = time.monotonic()
    timed_out = False
    with (log_dir / "stdout.txt").open("wb") as sink:
        child = subprocess.Popen(
            args,
            env=keys.child_env(config["provider"]),
            cwd=str(WORK),
            stdout=sink,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        ACTIVE.add(child)
        try:
            code = child.wait(timeout=CONFIG["run_timeout_seconds"])
        except subprocess.TimeoutExpired:
            timed_out = True
            code = stop(child)
        finally:
            ACTIVE.discard(child)
    meta: dict[str, Any] = {
        "config": config["id"],
        "round": round_label,
        "command": [
            a.replace(str(log_dir), "<log-dir>")
            .replace(str(HERE), "<study>")
            .replace(str(INSPECT), "inspect")
            for a in args
        ],
        "started": started,
        "ended": now(),
        "seconds": round(time.monotonic() - clock, 1),
        "returncode": code,
        "timed_out": timed_out,
        "expected_tasks": CONFIG["suites"][config["suite"]]["tasks"],
    }
    logs = sorted(log_dir.glob("*.eval"))
    rows: list[dict[str, Any]] = []
    if len(logs) == 1:
        meta["log_sha256"] = sha256(logs[0])
        meta["log_bytes"] = logs[0].stat().st_size
        try:
            rows, extracted = extract(logs[0], config)
            meta.update(extracted)
        except Exception as error:  # the run is void; the reason is kept
            meta["extract_error"] = type(error).__name__
    else:
        meta["extract_error"] = f"{len(logs)} log files"
    meta.setdefault("cost_usd", 0.0)
    meta.setdefault("rows", 0)
    meta.setdefault("errors", 0)
    meta["void_tasks"] = meta["expected_tasks"] - (meta["rows"] - meta["errors"])
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / f"{config['id']}.jsonl").open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, sort_keys=True) + "\n")
    (out_dir / f"{config['id']}.meta.json").write_text(
        json.dumps(meta, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    return meta


def run_round(round_label: str, active: list[str], due: float) -> dict[str, Any]:
    """Run one round. `due` is the round's due time; no run starts after the lane deadline."""
    out_dir = DATA / round_label
    if out_dir.exists() or (RAW / round_label).exists():
        raise FileExistsError(f"{round_label} has files already")
    out_dir.mkdir(parents=True)
    summary: dict[str, Any] = {"round": round_label, "started": now(), "providers": {}}
    deadline = due + CONFIG["lane_deadline_minutes"] * 60

    def lane(provider: str) -> None:
        metas = []
        for config in order(round_label, provider):
            meta_file = out_dir / f"{config['id']}.meta.json"
            if time.time() > deadline:
                # A provider that is slow must not delay the next round of the other one.
                meta = void_meta(config, round_label, "not started: lane deadline")
            else:
                log(f"{round_label} {config['id']} start")
                try:
                    meta = run_one(config, round_label, out_dir)
                except BaseException as error:
                    # A run that cannot even start is void, and it is recorded.
                    meta = void_meta(config, round_label, type(error).__name__)
            if not meta_file.exists():
                meta_file.write_text(
                    json.dumps(meta, indent=1, sort_keys=True) + "\n", encoding="utf-8"
                )
            log(
                f"{round_label} {config['id']} done rc={meta['returncode']} {meta['seconds']}s "
                f"void={meta['void_tasks']} cost=${meta['cost_usd']:.3f}"
            )
            metas.append(meta)
        expected = sum(m["expected_tasks"] for m in metas)
        summary["providers"][provider] = {
            "order": [m["config"] for m in metas],
            "cost_usd": round(sum(m["cost_usd"] for m in metas), 6),
            "void_share": round(sum(m["void_tasks"] for m in metas) / expected, 6),
        }

    threads = [threading.Thread(target=lane, args=(p,)) for p in active]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    summary["ended"] = now()
    (out_dir / "round.json").write_text(
        json.dumps(summary, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    return summary


def git(*args: str, limit: float = 120.0) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            ["git", "-C", str(REPO), *args],
            capture_output=True,
            text=True,
            timeout=max(5.0, limit),
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
        )
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(list(args), 124, "", "timed out")


def short(text: str) -> str:
    """Git's message on one line, for the runner's log."""
    return " ".join(text.split())[:300]


def clean() -> bool:
    """True when no file under the data folder holds a key value."""
    for path in DATA.rglob("*"):
        if path.is_file():
            content = path.read_bytes()
            if any(v in content for v in SECRETS):
                log(f"key value found in {path.relative_to(REPO)}: nothing is pushed")
                return False
    return True


def publish(label: str, until: float) -> bool:
    """Commit the data folder and push it, giving up at `until`. Never raises.

    The files are program output; nobody reads them first. The whole folder is added, so the
    files of a round that was cut short go out with the next push.
    """
    try:
        return _publish(label, until)
    except Exception as error:
        log(f"{label} publish error: {type(error).__name__}")
        return False


def _publish(label: str, until: float) -> bool:
    if not clean():
        return False
    if git("symbolic-ref", "--short", "HEAD").stdout.strip() != BRANCH:
        log(f"the checkout is not on {BRANCH}: nothing is committed or pushed")
        return False
    path = str(DATA.relative_to(REPO))
    attempt = 0
    while time.time() < until:
        attempt += 1

        def left() -> float:
            return min(120.0, until - time.time())

        git("add", "--", path, limit=left())
        done = git(
            "commit", "-q", "-m", f"Gate-2: {label} (program output, not read)", "--", path,
            limit=left(),
        )  # fmt: skip
        said = done.stdout + done.stderr
        if done.returncode == 0 or "nothing to commit" in said or "no changes added" in said:
            pushed = git("push", "-q", "origin", BRANCH, limit=left())
            if pushed.returncode != 0:
                # The remote moved ahead. Only this runner writes the data folder.
                pulled = git("pull", "--rebase", "--autostash", "origin", BRANCH, limit=left())
                if pulled.returncode != 0:
                    git("rebase", "--abort")  # leave the checkout as it was; the files stay local
                pushed = git("push", "-q", "origin", BRANCH, limit=left())
            on_remote = git("merge-base", "--is-ancestor", "HEAD", f"origin/{BRANCH}")
            if pushed.returncode == 0 and on_remote.returncode == 0:
                return True
            log(f"{label} push attempt {attempt} failed: {short(pushed.stderr)}")
        else:
            log(f"{label} commit attempt {attempt} failed: {short(said)}")
        time.sleep(max(0.0, min(15.0 * attempt, until - time.time())))
    return False


def save(state: dict[str, Any]) -> None:
    """Keep the runner's state on this machine and, as a copy, beside the data that is pushed."""
    text = json.dumps(state, indent=1, sort_keys=True) + "\n"
    STATE.write_text(text, encoding="utf-8")
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "state.json").write_text(text, encoding="utf-8")


def environment() -> dict[str, Any]:
    """Whether the installed packages are the registered ones."""
    listed = subprocess.run(
        ["uv", "pip", "freeze", "--python", str(WORK / "env" / "bin" / "python")],
        capture_output=True,
        text=True,
    ).stdout
    registered = (HERE / "environment.txt").read_text(encoding="utf-8")
    return {
        "at": now(),
        "sha256": hashlib.sha256(listed.encode()).hexdigest(),
        "as_registered": sorted(listed.split()) == sorted(registered.split()),
    }


def preflight() -> None:
    """Stop before anything is written when a key is absent or a `.env` could reach a child process.

    Inspect loads a `.env` from its working folder or any folder above it, which would hand a child
    process settings and keys this runner did not give it.
    """
    for provider in PROVIDERS:
        keys.child_env(provider)
    SECRETS[:] = [v.encode() for v in keys.secrets()]  # read once; the file may go away later
    for folder in (WORK, *WORK.resolve().parents):
        if (folder / ".env").exists():
            raise SystemExit(f"a .env file exists in {folder}: remove it before a run")


def terminate(signum: int, frame: Any) -> None:
    """On a stop signal, take the running Inspect processes down with the runner."""
    for child in list(ACTIVE):
        with contextlib.suppress(ProcessLookupError):
            os.killpg(child.pid, signal.SIGKILL)
    os._exit(1)


def label_of(k: int) -> str:
    return f"round-{k + 1:02d}"


def collect(state: dict[str, Any]) -> None:
    state.setdefault("environment", []).append(environment())
    save(state)
    interval = CONFIG["interval_minutes"] * 60
    budget = CONFIG["collection_budget_usd"]
    while state["next"] < state["rounds"]:
        k = state["next"]
        label = label_of(k)
        due = state["t0"] + k * interval
        wait = due - time.time()
        if wait > 0:
            time.sleep(wait)
        late = time.time() - due
        state["next"] = k + 1
        if late > CONFIG["late_start_minutes"] * 60:
            state["missed"].append(label)
            save(state)
            log(f"{label} missed: {late:.0f}s late")
            publish(f"{label} missed", due + interval)
            continue
        if (DATA / label).exists() or (RAW / label).exists():
            save(state)
            log(f"{label} has files already: not run")
            continue
        active = []
        for provider in PROVIDERS:
            if provider in state["stopped"]:
                continue
            need = CONFIG["budget_safety_factor"] * max(state["round_cost"][provider], default=0.0)
            if state["spent"][provider] + need > budget[provider]:
                state["stopped"][provider] = f"budget before {label}"
                log(f"{provider} stopped: budget")
                continue
            active.append(provider)
        save(state)
        if not active:
            break
        summary = run_round(label, active, due)
        for provider, part in summary["providers"].items():
            state["spent"][provider] = round(state["spent"][provider] + part["cost_usd"], 6)
            state["round_cost"][provider].append(part["cost_usd"])
            state["void"][provider].append(part["void_share"])
            window = state["void"][provider][state.get("void_from", {}).get(provider, 0) :]
            if len(window) >= 2 and min(window[-2:]) > CONFIG["error_share_pause"]:
                state["stopped"][provider] = f"errors after {label}"
                log(f"{provider} paused: errors above the limit in two rounds running")
        state["done"].append(label)
        save(state)
        log(f"{label} complete spent={state['spent']}")
        if not publish(label, due + interval - 30):
            log(f"{label} push failed; files stay local until the next push")
    state["finished"] = now()
    save(state)
    log(f"collection finished; last push ok={publish('end of collection', time.time() + 900)}")


def resume(state: dict[str, Any], restart: str | None, cause: str | None) -> None:
    """Bring a loaded state up to date after a stop of the runner or a new machine."""
    subprocess.run(["pkill", "-KILL", "-f", f"{INSPECT} eval"], capture_output=True)
    interval = CONFIG["interval_minutes"] * 60
    # No round whose due time has passed is run: it may have started before the stop.
    passed = int((time.time() - state["t0"]) // interval) + 1
    first = min(state["rounds"], max(state["next"], passed))
    skipped = [label_of(k) for k in range(state["next"], first)]
    state["missed"].extend(x for x in skipped if not (DATA / x).exists())
    state["next"] = first
    # A cut-short round was billed for what it ran. Its meta files say how much.
    counted = state.setdefault("cut_short_counted", [])
    for folder in sorted(DATA.glob("round-*")):
        if folder.name in state["done"] or folder.name in counted:
            continue
        for meta_file in folder.glob("*.meta.json"):
            meta = json.loads(meta_file.read_text(encoding="utf-8"))
            provider = "anthropic" if meta["config"].startswith("an-") else "openai"
            state["spent"][provider] = round(state["spent"][provider] + meta["cost_usd"], 6)
        counted.append(folder.name)
    note: dict[str, Any] = {"at": now(), "skipped": skipped}
    if restart is not None:
        reason = state["stopped"].get(restart, "")
        if not reason.startswith("errors") or not cause:
            raise SystemExit("--restart needs a provider paused for errors and a --cause")
        if any(r.get("restarted") == restart for r in state.get("restarts", [])):
            raise SystemExit(f"{restart} was restarted once already")
        del state["stopped"][restart]
        state.setdefault("void_from", {})[restart] = len(state["void"][restart])
        note.update({"restarted": restart, "cause": cause, "was": reason})
    state.setdefault("restarts", []).append(note)
    log(f"resume at round index {state['next']}; skipped {skipped}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("pilot", "collect", "resume"))
    parser.add_argument("--rounds", type=int, default=CONFIG["max_rounds"])
    parser.add_argument("--label")
    parser.add_argument("--restart", choices=PROVIDERS)
    parser.add_argument("--cause")
    options = parser.parse_args()
    preflight()
    WORK.mkdir(parents=True, exist_ok=True)
    lock = (WORK / "runner.lock").open("w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        raise SystemExit("another runner holds runner.lock") from None
    signal.signal(signal.SIGTERM, terminate)
    signal.signal(signal.SIGINT, terminate)
    if options.mode == "pilot":
        if not options.label or options.label.startswith("round-"):
            raise SystemExit("a pilot needs --label, and not a round label")
        summary = run_round(options.label, list(PROVIDERS), time.time())
        log(f"pilot complete {json.dumps(summary['providers'])}")
        return
    if options.mode == "collect":
        if STATE.exists() or (DATA / "state.json").exists() or any(DATA.glob("round-*")):
            raise SystemExit("a collection exists already: use resume")
        if not 1 <= options.rounds <= CONFIG["max_rounds"]:
            raise SystemExit("rounds out of range")
        state: dict[str, Any] = {
            "t0": time.time(),
            "t0_utc": now(),
            "rounds": options.rounds,
            "next": 0,
            "done": [],
            "missed": [],
            "stopped": {},
            "spent": {"anthropic": 0.0, "openai": 0.0},
            "round_cost": {"anthropic": [], "openai": []},
            "void": {"anthropic": [], "openai": []},
        }
        save(state)
    else:
        # On a replaced machine the local state is gone; the pushed copy is the record.
        source = STATE if STATE.exists() else DATA / "state.json"
        state = json.loads(source.read_text(encoding="utf-8"))
        resume(state, options.restart, options.cause)
    collect(state)


if __name__ == "__main__":
    main()
