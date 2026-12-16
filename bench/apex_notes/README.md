# Apex working notes

Checkpoint of work that otherwise lives only in a temporary cloud container. Nothing here
is evidence. The reviewed reports are `bench/APEX_REVIEW.md`, `bench/APEX_LIMITS.md` and
`bench/APEX_RESULTS.md` once they exist.

| Path | What it is |
|---|---|
| `reports/work-*.md` | Each work item's own report, unedited |
| `reports/verify-*.md` | The report of the second agent that tried to refute it |
| `scratch-src.tar.gz` | Scratch scripts, logs and small results: the float prototype (`proto/`), each verifier's scripts (`verify-*/`), `run_pinned.py`, `verify_slack.py` |
| `workflow-review-limits-prototype.js.txt` | The briefs the agents were given |

The prototype's large float tables (about 180 MB) are not saved. `proto/` rebuilds them;
the commands are at the end of `reports/work-prototype.md`.

## Rebuild the environments

```bash
uv sync --frozen --python 3.12.16            # project environment, uv 0.13.16 or later
uv venv .venv/validator --python 3.12.16
uv pip install --python .venv/validator/bin/python \
  numpy==2.5.5 scipy==1.18.1 agentstats==0.14.0 pydantic pyyaml pytest
git fetch origin study/gate-2                # panels load from its Git objects
```

Run numerical code with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
PYTHONPATH=src:.` and `.venv/validator/bin/python -B`.
