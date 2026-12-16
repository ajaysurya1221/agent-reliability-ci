## Outcome

Defects 1–4 are real, reproduced and fixed, each with a test that fails on the original code. Defect 5 is real and **not fixed**: its fix is an amendment to `bench/APEX_PROTOCOL.md`, which I do not own. It must be added before the development registration (draft below).

**No change to `bench/apex_stop_lock.json`, to any fitted integer, or to any candidate digest.** `LOCK_SHA256` is still `7a568ab6…482d6`; `apex_stop.py`, `apex_stop_state.py` and `apex_stop_paths.py` are byte-identical to the start. Changed hashes: `bench/apex_oracle.py` (now `637d4826…e432`) and the regenerated receipt `bench/apex_oracle.json`.

All draws were on `apex-tuning/3` only. Nothing measured here is evidence.

## Files changed

- `bench/apex_oracle.py` — receipt now records `inputs_sha256` for every `apex_stop.INPUTS` file; the audit refuses if an input changes while it runs.
- `bench/apex_oracle.json` — regenerated (`--exact 12 --batch 2000`).
- `bench/apex_summary.py` — boundary tables per layout and task count, missing-supplement check, out-of-family choice check, `--allow-missing`.
- `bench/apex_eval.py` — `bench/apex_summary.py` added to `ROOTS`.
- `tests/unit/apex_stop/edges.py` (new), `test_policy.py`, `test_paths.py`, `test_records.py`.
- `tests/unit/apex_eval/test_apex_selection.py`, `test_apex_study.py`.

## Tests and checks

```
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=src:.
.venv/validator/bin/python -B -m pytest tests/unit/apex_stop tests/unit/apex_eval -p no:cacheprovider
........................................................................ [ 75%]
........................                                                 [100%]
96 passed in 199.58s (0:03:19)
```

- `.venv/bin/pytest` on the same paths (with `PYTHONPATH=src:.`): 53 passed, 43 skipped.
- `ruff format --check`, `ruff check`, `basedpyright` on all owned files: clean, no ignores.
- `sha256sum -c FROZEN.sha256`: 99 OK, no mismatch.
- `git status`: only the same 17 untracked entries as at the start.
- Oracle rerun with the final code: 6,216 campaigns, 56,217 rounds, 37 candidates, 0 mismatches, 597 s. The receipt equals the old one except for `oracle_sha256` and the new `inputs_sha256`.
- The original code with the new tests (scratch copy): 7 tests fail.

## Defects

**1. Policy tests and receipt — real, fixed.**
- Reproduced: with `>` changed to `>=` or to `min + 4 > row` in both functions, the 58 old tests still pass.
- (a) Eight campaigns from a stdlib generator land exactly on a locked `plus(0,0)` threshold or one above it, one of each per design. A scalar test and a float-pass test (no scalar replay) require "continue" at the threshold and "retire" one above.
- The `>=`, `+4` and `−1` mutations are now all caught, whether applied to the scalar state, the vectorized pass or both.
- (b) `test_oracle_receipt_covers_the_lock` compares every `INPUTS` hash with the files on disk, so it also fails under any of those mutations.

**2. Coin boundary table — real, fixed.**
- Reproduced on the verifier's pack with the same numbers: `whole_round` PASS shown at ratio 0.57 while a 200-task setting sits at 0.97; `mixture50` 0.75 against 0.89.
- `boundary_maximum_rates` is now `[layout][tasks][side]` with rate, bound, ratio and a count of settings above the bound. A flat `boundary_settings_above_bound` lists every such setting and whether its layout carries the guarantee.
- The same table is used for the unit-capital supplement (bound 1/40) and added as a descriptive `boundary_rates` for the selected and previous deterministic legs.
- Not changed: `requirements.boundary_maximum_observed_rates` is the previous study's own pooled table, which shows no bound.

**3. Optional supplements — real, fixed.**
- `supplements.missing` and `supplements.deep_settings` are always recorded.
- For an evidence pack the summary exits 3 and writes nothing when the choice's deep list is non-empty and the deep pack is absent, or when the out-of-family pack is absent.
- `--allow-missing` is an explicit opt-out that writes the list into the results. I added it because the summary is now pinned and could not be edited to get unstuck.
- The out-of-family pack must carry the scored choice's digest, selection and digests, the same evidence flag and a different seed. The deep pack's evidence flag is checked too.
- The evidence path is tested by patching the evidence flag on trial packs. A real evidence pack cannot exist before the study draws.

**4. Summary not pinned — real, fixed.**
- Reproduced in a scratch tree: after changing `apex_summary.py`, `check` said "Verified" and a run started. After the fix both say "Refused. changed registration or inputs".
- The pin also brings in `bench/apex_oof.py`, which the summary imports. Those are the only two new entries (128 to 130 pinned files).

**5. Unstated readings — real, not fixed.** All four are confirmed in the code:
- (a) `apex_eval_paths.domain` gives `apex/1/development2`, with its own registration, round and seed.
- (b) `STAGE2["basis"] = "estimate"`.
- (c) `apex_select.contention` limits second-stage draws to candidates with first-stage peak at most 19.75.
- (d) `apex_select.guards` applies one bound at 0.015/1186 to the pooled draws, with no split between the two looks.

Draft amendment, to be appended to `bench/APEX_PROTOCOL.md` before the development registration:

> ## Amendment 2: readings of the selection rule, registered before any selection draw
> Nothing above is edited.
> 1. **Second-stage stream.** The second stage of criterion 3 draws on its own domain `apex/1/development2`, with its own registration, drand round and seed. It is registered after the first-stage pack exists and before the choice, and opened once.
> 2. **Settings drawn again.** After the first stage a historical setting of a candidate is *clear* when its first-stage lower bound is above −0.45 points, *failed* when its first-stage estimate is below −1.05 points (more than 0.60 below the limit), and *open* otherwise. "Within 0.60 points of that limit" is a condition on the first-stage estimate. A condition on the bound would exclude every setting whose bound at 20,000 draws is wider than 0.60 points, including the setting the stage exists for.
> 3. **Candidates.** Only candidates in contention trigger second-stage draws: those whose first-stage peak mean cost is at most 19.75. If some design has no such candidate, every candidate is in contention. An open setting gets 680,000 more campaigns (700,000 in total), once, for all candidates in contention of its design on the same draws. A candidate out of contention keeps its first-stage bound.
> 4. **Bound.** The bound is the previous study's bound for one historical guard, the better of Hoeffding and empirical Bernstein at 0.015/1186. A clear setting is not looked at again. An open setting is judged by the same bound on its pooled draws. The level is not split between the two looks, so criterion 3 is a selection rule and carries no confidence statement. Inference is on the scored draws only.

The code also fixes these readings, which you may want in the same amendment:
- Criteria 1, 2, 4 and 5 use first-stage draws only.
- Ties go to the first map in lock order, so the previous policy wins a tie.
- The precision run uses the selected map's estimate on all selection draws of a setting.
- The error-matched K10 value is set on first-stage draws.
- The open points listed in the header of `bench/apex_oof.py`.

## Commands for the orchestrator

Before step 1: add Amendment 2 and commit everything. From the development registration on, `APEX_PROTOCOL.md` and every harness file including `apex_summary.py` and `apex_oof.py` are frozen; any edit blocks the later phases.

```
cd /home/user/agent-reliability-ci
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=src:.
PY=".venv/validator/bin/python -B -m"; CK=<directory outside bench/>
```

Each `R` is a drand round at least 20 ahead when the registration is written. Commit and push each registration (and `bench/apex_choice.json` with the scored one) before its round exists. `HEX` is that round's randomness in lowercase hex.

| # | Step | Command | Wall time, 4 workers |
|---|---|---|---|
| 1 | Development registration | `$PY bench.apex_eval register development --round R1` | 10 s |
| 2 | Development run | `$PY bench.apex_eval run development --randomness HEX1 --checkpoints $CK/dev --jobs 4`, then `$PY bench.apex_eval check development` | 15–20 min |
| 3a | Second-stage registration | `$PY bench.apex_eval register development2 --round R2` | 15 s |
| 3b | Second-stage run | `$PY bench.apex_eval run development2 --randomness HEX2 --checkpoints $CK/dev2 --jobs 4` | 5–10 min (see below) |
| 3c | Selection | `$PY bench.apex_select`, then `$PY bench.apex_select --verify` | under 1 min |
| 4 | Scored registration | `$PY bench.apex_eval register scored --round R3` | 30 s |
| 5 | Scored run | `$PY bench.apex_eval run scored --randomness HEX3 --checkpoints $CK/scored --jobs 4`, then `$PY bench.apex_eval check scored` | 80–95 min |
| 6 | Deep run | `$PY bench.apex_eval register deep --round R4`; `$PY bench.apex_eval run deep --randomness HEX4 --checkpoints $CK/deep --jobs 4` | 6–10 min |
| 7 | Out-of-family run | `$PY bench.apex_oof register --round R5`; `$PY bench.apex_oof run --randomness HEX5 --checkpoints $CK/oof --jobs 4`; `$PY bench.apex_oof check`; `$PY bench.apex_oof report` | 25–35 min |
| 8 | Summary with spot check | `$PY bench.apex_summary --spot-check`, then `$PY bench.apex_summary --verify` | 6–10 min |

- **Step 3:** skip 3a and 3b only if the registration reports 0 settings. Tuning measurements suggest about 16 open settings (10.9M campaigns); the worst case of all 144 would take about 50 min.
- **Step 5:** resumable; add `--minutes N` to pause with exit 75 and rerun the same command.
- **Step 6:** can be registered together with step 4. Tuning suggests 4–7 settings; the slowest single setting takes about 6 min.
- **Step 7:** 16 missing-outcome cells run scalar at 70–100 campaigns/s and dominate.
- **Step 8:** exits 0 on pass, 4 when a requirement fails, 3 on a failed check or missing supplement. Run it only after steps 6 and 7; every output file is create-only, so an early summary must be deleted before the final one can be written.

Wall times come from 8,000-campaign timings per kind and design with four concurrent processes; treat them as ±30%.

## Key numbers (tuning only, not evidence)

- **Stratified smokes** (60 and 120 settings): every phase, check, spot check and `--verify` passed. Both had an empty deep list.
- **Full-grid trial** (1,084 settings × 1,000 draws, 5 deep settings, 5 min 51 s): every pack verified, 14 spot-check settings matched, and the early summary printed "Missing supplements: deep, out_of_family".
- **Unfavourable, stated plainly:** that trial exits 4. Both requirement flags are False for the selected map and for the previous policy alike:

| | Selected map | Previous policy |
|---|---:|---:|
| Cost upper bounds over 20 | 363 | 316 |
| Directional misses | 177 | 175 |
| Historical misses | 130 | 131 |

  This is the width of intervals at 1,000 draws. Selection at that size also failed criterion 3, and the selected map's largest observed mean was 20.07.
- In the same trial 34 exact-margin settings had a coin rate above their bound, 13 of them in guaranteed layouts; 13 deterministic rates were above. At 1,000 draws that is within noise, but the new table will show such rows on the scored run.

## Risks

- Registering before Amendment 2 is added leaves defect 5 unfixable without blocking `development2`, scored and deep.
- Trial registrations made before this change no longer verify, because `ROOTS` is part of the registered protocol. No study registration exists yet.
- `--allow-missing` is a deliberate bypass. A results file with a non-empty `supplements.missing` must not be reported as complete.

Scratch logs are in `/tmp/claude-0/s/647859284058/scratchpad/apex/build-fix/`: `oracle.log`, `mutate_old_tests.log`, `mutate_all_tests.log`, `before.log`, `tamper.log`, `s1.log`, `s2.log`, `full1.log`, `rate_*.json`.
