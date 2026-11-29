"""Run the registered Note-0 schedule: warm-ups and cap (phase "warmup"), then campaigns
under one cumulative 13-hour clock (phase "campaigns"). Orchestrator only; talks to the local
model server through the harness.

    python run_study.py warmup ROOT
    python run_study.py campaigns ROOT

ROOT holds `harness/` (this folder's copy) and receives `warmup/`, `cap.txt`, `campaigns/`
and `study-log.jsonl`. The interpreter is the one running this script.
"""

import json
import math
import os
import signal
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

MODELS = (("M1", "qwen3.5:4b-mlx-ctx32k"), ("M2", "gemma4:12b-mlx-ctx32k"))
ORDER = (("M1", "CONTROL"), ("M1", "NOTE"), ("M2", "NOTE"), ("M2", "CONTROL"))
BUDGET_SECONDS = 46_800
SAFETY = 1.5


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
    seconds: dict[str, float] = {}
    for slot, model in MODELS:
        folder = root / "warmup" / slot
        folder.mkdir(parents=True)
        env["NOTE0_CAMPAIGN"] = f"warmup-{slot}"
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
                str(harness / "note0_agent.py"),
                "--model",
                model,
                "--arm",
                "keep",
                "--tasks",
                "warmup",
                "--out",
                str(folder / "keep.jsonl"),
                "--receipts",
                str(folder / "receipts"),
                f"--campaign=warmup-{slot}",
            ],
            env,
        )
        elapsed = time.monotonic() - started
        launch = folder / "receipts" / f"warmup-{slot}-rwarmup-none-launch.json"
        admission = (
            json.loads(launch.read_bytes()).get("warmup_admission")
            if launch.exists()
            else "invalid"
        )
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
        if admission == "admitted":
            seconds[slot] = elapsed / 8
    lines = [
        f"warm-up seconds per task: {json.dumps({k: round(v, 3) for k, v in seconds.items()})}"
    ]
    if not seconds:
        lines.append("no model admitted: the study stops")
        cap = 0
    else:
        cap = 0
        for k in range(25, 4, -1):
            projected = sum(2 * (1 + 2 * k) * 16 * SAFETY * t for t in seconds.values())
            if projected <= BUDGET_SECONDS:
                cap = k
                lines.append(f"K={k}: projected {math.ceil(projected)} s <= {BUDGET_SECONDS} s")
                break
            lines.append(f"K={k}: projected {math.ceil(projected)} s > {BUDGET_SECONDS} s")
        if not cap:
            lines.append("no K from 5 to 25 fits: not run, too slow")
    lines.append(f"admitted: {' '.join(sorted(seconds)) or 'none'}")
    lines.append(f"cap: {cap}")
    (root / "cap.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


def campaigns(root: Path) -> int:
    text = (root / "cap.txt").read_text(encoding="utf-8").splitlines()
    cap = int(text[-1].removeprefix("cap: "))
    admitted = set(text[-2].removeprefix("admitted: ").split())
    if not cap:
        print("cap 0: nothing to run")
        return 0
    deadline = time.monotonic() + BUDGET_SECONDS
    models = dict(MODELS)
    for slot, kind in ORDER:
        if slot not in admitted:
            log(root, phase="campaigns", slot=slot, kind=kind, state="not admitted")
            continue
        label = f"{slot}-{kind}"
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            log(root, phase="campaigns", label=label, state="not started: 13 hours used")
            continue
        env = {
            **os.environ,
            "PYTHON": sys.executable,
            "NOTE0_ROOT": str(root),
            "NOTE0_CAMPAIGN": label,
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
                    models[slot],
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
                child.wait(timeout=remaining)
            except BaseException as exc:  # timeout, or the driver itself interrupted
                state = (
                    "cancelled at 13 hours"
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
    phase, root = sys.argv[1], Path(sys.argv[2])
    raise SystemExit(warmup(root) if phase == "warmup" else campaigns(root))
