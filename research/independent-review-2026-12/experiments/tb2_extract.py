"""Extract one row per trial from the public Terminal-Bench 2.0 leaderboard dataset.

Source: Hugging Face dataset ``harborframework/terminal-bench-2-leaderboard`` (Apache-2.0),
git revision 572b2614be2c0cb2527e14f5b1e4026f1072e6c1. Fetch only the small JSON files:

    git clone --filter=blob:none --no-checkout --depth 1 \
        https://huggingface.co/datasets/harborframework/terminal-bench-2-leaderboard repo
    cd repo && git sparse-checkout init --no-cone
    printf '%s\n' '/submissions/**/result.json' \
        '/submissions/terminal-bench/2.0/*/metadata.yaml' \
        '/submissions/terminal-bench/2.0/*/*/config.json' > .git/info/sparse-checkout
    git checkout HEAD

Then: ``python tb2_extract.py path/to/repo out/trials.csv.gz``.

Nothing here runs an agent. A trial's ``outcome`` is ``pass`` when its verifier reward is 1,
``fail`` when the reward is present and below 1, and ``error`` when there is no reward. The raw
exception type is kept so that analyses can choose their own error convention.
"""

from __future__ import annotations

import csv
import gzip
import json
import sys
from pathlib import Path
from typing import Any

REVISION = "572b2614be2c0cb2527e14f5b1e4026f1072e6c1"
FIELDS = [
    "submission",
    "job",
    "task",
    "trial",
    "reward",
    "outcome",
    "exception",
    "started_at",
    "finished_at",
    "agent_started_at",
    "agent_finished_at",
    "task_checksum",
    "task_commit",
    "cost_usd",
    "n_attempts",
    "n_concurrent",
    "max_retries",
    "model_names",
]


def _get(obj: Any, *path: str) -> Any:
    for key in path:
        if not isinstance(obj, dict):
            return None
        obj = obj.get(key)  # pyright: ignore[reportUnknownMemberType]
    return obj


def _models(meta_path: Path) -> str:
    if not meta_path.exists():
        return ""
    names = [
        line.split(":", 1)[1].strip().strip('"')
        for line in meta_path.read_text(encoding="utf-8").splitlines()
        if line.strip().startswith("- model_name:") or line.strip().startswith("model_name:")
    ]
    return "|".join(names)


def extract(repo: Path) -> list[dict[str, Any]]:
    base = repo / "submissions" / "terminal-bench" / "2.0"
    rows: list[dict[str, Any]] = []
    for sub in sorted(p for p in base.iterdir() if p.is_dir()):
        models = _models(sub / "metadata.yaml")
        for job in sorted(p for p in sub.iterdir() if p.is_dir()):
            cfg_path = job / "config.json"
            cfg: dict[str, Any] = (
                json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}
            )
            n_attempts = cfg.get("n_attempts")
            n_conc = _get(cfg, "orchestrator", "n_concurrent_trials")
            retries = _get(cfg, "orchestrator", "retry", "max_retries")
            for trial_dir in sorted(p for p in job.iterdir() if p.is_dir()):
                res_path = trial_dir / "result.json"
                if not res_path.exists():
                    continue
                res = json.loads(res_path.read_text(encoding="utf-8"))
                reward = _get(res, "verifier_result", "rewards", "reward")
                exc = _get(res, "exception_info", "exception_type")
                if reward is None:
                    outcome = "error"
                elif float(reward) >= 1.0:
                    outcome = "pass"
                else:
                    outcome = "fail"
                rows.append(
                    {
                        "submission": sub.name,
                        "job": job.name,
                        "task": res.get("task_name") or trial_dir.name.rsplit("__", 1)[0],
                        "trial": res.get("trial_name") or trial_dir.name,
                        "reward": "" if reward is None else reward,
                        "outcome": outcome,
                        "exception": exc or "",
                        "started_at": res.get("started_at") or "",
                        "finished_at": res.get("finished_at") or "",
                        "agent_started_at": _get(res, "agent_execution", "started_at") or "",
                        "agent_finished_at": _get(res, "agent_execution", "finished_at") or "",
                        "task_checksum": res.get("task_checksum") or "",
                        "task_commit": _get(res, "task_id", "git_commit_id") or "",
                        "cost_usd": _get(res, "agent_result", "cost_usd") or "",
                        "n_attempts": "" if n_attempts is None else n_attempts,
                        "n_concurrent": "" if n_conc is None else n_conc,
                        "max_retries": "" if retries is None else retries,
                        "model_names": models,
                    }
                )
    return rows


def main(argv: list[str]) -> int:
    repo, out = Path(argv[1]), Path(argv[2])
    rows = extract(repo)
    out.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(out, "wt", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    subs = {r["submission"] for r in rows}
    jobs = {(r["submission"], r["job"]) for r in rows}
    print(f"revision {REVISION}: {len(rows)} trials, {len(jobs)} jobs, {len(subs)} submissions")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
