## Apex harness: built, tested and smoke-run end to end against the real `bench.apex_stop`

Everything measured below is on domain `apex-tuning/3` and is not evidence.

### Files changed (all new, all mine)
- `/home/user/agent-reliability-ci/bench/apex_eval.py` (register / run / check, pins, checkpoints, packs)
- `/home/user/agent-reliability-ci/bench/apex_eval_paths.py` (`cell`, `VERSION = "apex/1"`)
- `/home/user/agent-reliability-ci/bench/apex_select.py` (selection rule, second-stage schedule, K10 calibration, deep list)
- `/home/user/agent-reliability-ci/bench/apex_summary.py` (results, spot check, exit codes)
- `/home/user/agent-reliability-ci/bench/apex_supplements.py` (matched K10 statistic, coin sums)
- `/home/user/agent-reliability-ci/bench/apex_oof.py` (suite `apex-oof/1`)
- `/home/user/agent-reliability-ci/tests/unit/apex_eval/test_apex_selection.py`, `test_apex_study.py`

No existing file was edited. `sha256sum -c FROZEN.sha256` has no mismatch. `git status` shows only untracked new files: mine plus the policy engineer's (`bench/apex_stop*`, `bench/apex_shortlist*`, `bench/apex_oracle*`, `tests/unit/apex_stop/`). `ruff format`, `ruff check` and `basedpyright` are clean on my eight files.

### Tests
```
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=src:.
.venv/validator/bin/python -B -m pytest tests/unit/apex_eval -p no:cacheprovider
.....................                                                    [100%]
21 passed in 92.36s (0:01:32)
```
`PYTHONPATH=src:. .venv/bin/pytest tests/unit/apex_eval` gives `13 passed, 8 skipped`. Like the existing bench tests, they need `PYTHONPATH=src:.`.

The tests cover every item in the brief:
- **Plan:** equals `next_eval.grid("post_lock", (300000, 60000, 60000), ...)` exactly, with allocation 1186 / 4336 / 2544 and 35 pooled groups.
- **Same draws:** K10 and `slack_stop` counts, joint tables and draw hash equal `bench.slack_eval_paths.cell` on a fresh `apex-tuning/3` seed. The old cell's `VERSION` is monkeypatched to the tuning domain; no old seed is used.
- **Selection rule:** each criterion binding in turn, ties, failing maps ranked by first violation, second stage, deep list.
- **Refusals:** tampered registration, changed pinned input, tampered checkpoint and tampered pack.
- **Resume:** 20 of 60 checkpoints kept, 40 redrawn, identical pack.
- **Seed vector:** `derive("ab"*32, "cd"*32) = dcd7d37b…c9977`.
- **Summary:** numbers recomputed from a small pack; the requirement flags on a fabricated 1,084-row pack.
- **OOF:** smoke run on `apex-tuning/3/oof-smoke`.

### End-to-end smoke with the real lock (7,200 maps)
Scratch directory `/tmp/claude-0/s/647859284058/scratchpad/apex/build-harness/g3`, 60 stratified settings covering all designs and layouts, 20,000 campaigns each.
- Every step ran: register, development, development2 (1 setting), select, scored with all supplements, deep, OOF smoke, `check` on every pack, summary.
- The spot check re-simulated 11 settings: 220,000 replications matched exactly.
- The final code was re-run at 500 per setting (`g4`) and passed, including a deep run with one setting.
- A full 1,084-setting trial (`f1`, 1,000 per setting, a scratch lock of 12 trial candidates) reproduced the known picture for `slack_stop`: +3.52 on the 432 and −3.00 without swaps, against +3.44 and −2.99 in the previous scored study. On that complete grid the cross-check against `slack_select.evaluate` passed and the pass flags were evaluated.

### Throughput and predicted wall time
I kept to 2 processes, so the 4-worker figures are linear extrapolations, not measurements. The machine was shared.

| Pass | Measured, 2 workers | Campaigns | Predicted, 2 workers | Predicted, 4 free workers |
|---|---:|---:|---:|---:|
| Development, full candidate list (8 to 10 per design) | 13,200 /s | 21.68 M | about 27 min | about 14 min (≈26,000 /s) |
| Scored, all supplements | 9,850 /s | 99.6 M | about 2.8 h | about 1.4 h (≈19,700 /s) |

Rough estimates for the other runs:
- **Second stage:** 680,000 added draws per open setting at about the development rate. My guess is 30 to 50 open settings, so 25 to 45 min on 2 workers.
- **Deep:** about 8 min per 3,000,000-campaign setting per worker.
- **OOF:** about 35 min on 2 workers. The missing-arm family runs scalar states and dominates.

### Decisions you should confirm before registering
1. **Second-stage trigger.** Read literally on the first-stage bound, "within 0.60 points of that limit" excludes the guard setting: its simultaneous bound at 20,000 draws is about 1.6 points wide. I registered `basis="estimate"`:
   - clear if the first-stage bound is above −0.45;
   - failed if the first-stage estimate is below −1.05;
   - otherwise open and drawn to 700,000 in total.

   The literal reading is implemented as `basis="bound"`, one constant in `apex_eval.STAGE2`. The choice file lists settings drawn only under my reading (`second_stage.only_by_estimate`).
2. **Pooled bound.** An open setting is judged by the previous study's bound (0.015/1186) on first plus second stage pooled, with no extra split for the two looks.
3. **Contention.** A candidate stays in contention if its first-stage peak cost is at most 19.75; if some design has none, all stay. Criteria 1, 2, 4 and 5 use first-stage draws only.
4. **Runtime gate.** This container has zlib 1.4 and `centered_environment.json` has 1.3.2, so `night_eval.runtime()` refuses here. `apex_eval.runtime()` allows only that key to differ and records it.
5. **Matched K10.**
   - Statistic and decisions come from `bench.apex_review_resim` (`parts`, `scores`, `decide`), and every batch checks its copy against the K10 leg.
   - No floor at 1.96 is applied.
   - Calibration covers all exact-margin settings with layout independent or taskwise.
   - On smoke draws the calibrated line's realized false PASS was slightly over its bound in some designs (2.69% against 2.5%); the summary reports this per design.
6. **Coin.** Stored both as supplied and after the both-fire hold. `apex_stop.credit` already zeroes PASS credit under a veto.
7. **Pins.** `apex_summary.py` is not pinned, as in the previous study. `apex_oof.py` is pinned only by the OOF registration.
8. **Trial seeds.** Trial modes use the registration-derived seed inside `apex-tuning/3/<mode>/<phase>`, not the literal per-setting SHA-256 form in the brief.

### Not done
- No 4-worker run and no full-count run.
- drand randomness is recorded, not verified (no network).
- Settings are not split, so a killed deep or second-stage run loses at most one setting per worker.
- `bench/apex_results.json` and the real registrations are not created.

### Risks
- **Any edit to a pinned file blocks later phases.** The policy engineer reformatted `apex_stop.py` and `apex_stop_paths.py` during my runs and the harness refused three times, correctly. Freeze every `apex_*` module and the lock before registering development; even a formatting change afterwards blocks development2, scored and deep.
- **OOF missing-arm family.** With 2% missing outcomes both policies decide almost nothing (about 0% correct, 7 launches) while K10 holds 45%. This follows from adverse imputation. I gave K10 missing outcomes as infrastructure errors through the existing `Gate` adapter; the protocol is silent on this.
- **1/40 sensitivity at 200 tasks.** It exceeded a mean of 20 launches on tuning draws (peak 20.4 on the smoke, 21.5 on the scratch-lock trial), so expect its own cost check to fail.

### Commands for the real run
```
PY=".venv/validator/bin/python -B -m"
$PY bench.apex_eval register development --round R
$PY bench.apex_eval run development --randomness HEX --checkpoints DIR --jobs 4
# the same two for development2, then:
$PY bench.apex_select
# the same two for scored and for deep, then:
$PY bench.apex_oof register --round R
$PY bench.apex_oof run --randomness HEX --checkpoints DIR
$PY bench.apex_oof report
$PY bench.apex_summary --spot-check
```
Files land in `bench/` by default. The summary exits 0 on pass, 4 when the primary or historical requirement fails, and 3 on a failed check.
