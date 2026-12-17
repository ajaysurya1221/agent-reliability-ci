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

## Checkpoint, 16 December 2026, 19:00 UTC

- Second prototype round done: `reports/work-robust2.md`, `verify-robust2.md`,
  `work-family2.md`, `verify-family2.md`; code in `scratch-src-2.tar.gz`.
- Protocol amended (Amendment 1) with finalists: `slack_stop`, `shift(e, l)`, `plus(e, l)`.
- Running: build workflow `wf_34554672-774` (script saved as
  `workflow-finalists-build.js.txt`). It writes `bench/apex_stop*.py`, the lock, the
  oracle, the shortlist, `bench/apex_eval*.py`, `apex_select.py`, `apex_summary.py`,
  `apex_supplements.py`, `apex_oof.py` and tests under `tests/unit/apex_stop/` and
  `tests/unit/apex_eval/`.
- Next: check the build, commit, register the development run (drand round at least 20
  ahead), run selection, register and run the scored run, the precision run, the
  out-of-family suite, then write `bench/APEX_RESULTS.md`.

## Checkpoint, 16 December 2026, 21:45 UTC

- Build checked and committed (`8ab9f640`): lock `7a568ab6…`, harness, Amendment 2.
- Development registered (`a70a04dddd6a`, drand round 6734240) and pushed (`b4c5e568`)
  at 21:42:35 UTC, when the latest round was 6734211.
- To resume any phase after a restart: `bench/apex_notes/run_phase.sh eval MODE ROUND DIR`.
  The seed follows from the registration and the round, so a rerun gives the same pack.
- Order: development, development2 (if the registration lists settings), `bench.apex_select`,
  scored, deep, `bench.apex_oof`, `bench.apex_summary --spot-check`. Commit and push every
  registration before its round exists, and every pack when it is written.
- From here on every `bench/apex_*.py`, the lock and `APEX_PROTOCOL.md` are pinned. Do not
  edit or reformat them.

## Checkpoint, 16 December 2026, 22:35 UTC

- Development pack `164ee62a4ec4` (21,680,000 campaigns) and second-stage pack
  `dc7fe68d66b9` (19 settings, 12,920,000 campaigns) are committed.
- Selection (`bench/apex_choice.json`): `plus(3,5)`, `plus(6,-12)`, `plus(2,-3)`,
  `plus(8,-6)`. It passes every criterion: peak 19.582, +4.32 on the 432, worst guard bound
  −0.438, weakest endpoint +0.95, −2.08 without swaps. The previous policy's map fails
  criterion 3 by 0.58 points and ranks last of 7,200.
- Registered and pushed at 22:31:35 UTC (latest round 6734309): scored `37176f1fe73d` on
  round 6734337, precision `e933838c134d` on 6734338 (3 settings), out-of-family
  `d5281a02d388` on 6734339.
- Running: scored. Then, in order:
  `bench/apex_notes/run_phase.sh eval deep 6734338 DIR`,
  `bench/apex_notes/run_phase.sh oof - 6734339 DIR`,
  `python -B -m bench.apex_oof report`, `python -B -m bench.apex_summary --spot-check`,
  `python -B -m bench.apex_summary --verify`,
  `python3 bench/apex_notes/render_results.py bench/apex_results.json bench/apex_choice.json`.
- After a restart, rerun the same command: finished settings are restored from the
  checkpoint directory if it survived, and the seed is the same either way.

## Checkpoint, 17 December 2026, 00:10 UTC

- Scored pack `2f5bf179f116` (99,600,000 campaigns, round 6734337) is committed (`8ee6f58e`).
- Early read with `bench.apex_summary --dir SCRATCH --allow-missing` (not the final summary):
  both requirements pass. Selected map against K10: +4.31 on the 432 (lower +4.27), −2.10
  without swaps, +10.71 with swaps; 144 of 144 historical settings clear the guard; peak
  mean 19.56 launches, largest upper bound 19.76; 648 directional checks, 0 misses. The
  previous policy on the same draws: +3.48, −2.99, +9.94, one historical miss.
- Running: precision run (round 6734338), then out-of-family (round 6734339) and its report.
- Then: `bench.apex_summary --spot-check`, `--verify`, the renderer, `bench/APEX_RESULTS.md`,
  a fact-check of that file against the packs, TODO and LTM, PR description.

## Checkpoint, 17 December 2026, 01:30 UTC

- Every registered run is finished, checked and committed. `bench/apex_results.json` is the
  final summary; `run-spot-check.log` holds the spot check (14 settings, 1,320,000 matched).
- `bench/APEX_RESULTS.md` was fact-checked by three checkers
  (`reports/verify-results.md`), revised (`877f558f`) and is under a second check
  (`reports/verify-results-2.md` when it lands).
- `matched_per_direction.py` is the one unregistered recomputation the scorecard quotes.
- Left to do after the second check: apply its corrections, update the PR description,
  final lint, type, frozen-hash and test run, push, deliver.
- Nothing here is released. `main` is untouched, and merging this branch there would also
  carry the handoff branch's Centered v2 changes under `src/`.

## Checkpoint, 17 December 2026, 02:00 UTC — final

- `bench/APEX_RESULTS.md` is final. Two rounds of independent checks
  (`reports/verify-results.md`, `reports/verify-results-2.md`) found no wrong table cell;
  every correction they asked for is applied.
- Scripts of both rounds are in `scratch-src-4.tar.gz` and `scratch-src-5.tar.gz`.
- Open items are the owner decisions listed in section 9 of the results and in the TODO.
