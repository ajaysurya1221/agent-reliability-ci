# Centered v2 research review

This study uses **v8** for Centered v2 (`arci-change/8`) and **v7** for
the original Centered rule (`arci-change/7`). This change leaves the
ARCI package version at `3.10.0`.

## Keep Centered v2 in research

**The original preview conclusion is withdrawn.** The [historical scorecard](V8_SCORECARD.md)
measures development fit. The [review and new tests](CENTERED_REVIEW.md) govern
release readiness. All five experimental rules are confined to research.
No verification receipt can switch on the public CLI or Action.

On two familiar panels and four training shapes, the original 3.2 million
primary simulations produced **94.18% correct at 13.82 launches**, compared
with 93.60% for v7 and 90.63% for agentstats K10. In the 16 unchanged
transfer cells, v8 reached **93.69%**, v7 **96.31%** and K10 **94.96%**.
All 96 power settings were used for cost selection. Four transfer sources
share the primary observation rounds. Conditional simulation intervals
cannot measure performance on new panels.

Raw Tango led by 0.666 points on unchanged versions and 0.948 on diffuse
regressions. Mean v8 cost reached 27.68 at 1.25 times the margin. With
a random whole-arm shock at twice the clean margin, v8 passed 22.76%
and K10 passed 0.10%. See the [incident breakdown](CENTERED_REVIEW.md)
for unresolved rates and the separate digest-scheduled experiment.

The [proof](../docs/STATISTICS_CENTERED_V2.md) requires conditional independence
across latent task pairs given the complete past including missingness,
and a conditional mean on the null side at each reached round. At 100 tasks
the false-claim bound is 1/40 per direction. At 200 it is 1/72 for PASS
and 1/50 for BLOCK. Whole-round resampling and correlated incidents may
violate these assumptions.

### Where more work is justified

The 100-task two-point OA setting accounts for 86.8% of misses.
There, v8 lost 4.332 points to v7 on unchanged workloads and 3.410 on
diffuse regression. Across all primary settings, 186,292 of 186,295 misses
were unresolved. The next development objective should target the value
of continuing from weak early evidence in that design, with explicit
checks for each source and shape. Count the cost of any additional
look. Preserve the action's predictability and the product floor. Treat
the current confirmation draws as spent for future tuning. A new release
needs fresh evaluation streams and genuinely new panels for a field claim.

## What was implemented

- [Centered-v2](../src/arci/centered_v2.py) selects separate stakes and
  projected task forecasts for each direction. The [exact updater](../src/arci/change_tuned.py)
  uses integer products and conservative missing-arm bounds. Four
  [embedded tables](../src/arci/_v8_tables.py) eliminate all runtime
  training and scientific Python dependencies.
- The [repository tools](research.py) support historical planning, replay
  and reports. The experimental CLI and Action switches have been withdrawn.
- [Paired evidence v2](../docs/PAIRED_CHANGE.md) records dispatch timing,
  validation, interrupted waves and outstanding requests. Existing paired
  evidence retains its earlier contract. [The balanced pilot](PAIRED_PILOT.md)
  holds request concurrency at eight in both designs.
- The [machine-readable decision](v8_release_results.json) binds the input
  digests, individual-cell losses, costs and status. Run
  `.venv/Scripts/python.exe -m bench.v8_release` with the checkout on
  PYTHONPATH to recompute it from the saved aggregates. This verifier
  does not require the isolated agentstats environment.

## Development and lock

The [protocol](v8_protocol.json) pins the seeds, comparators and calibration.
Comparator draws were prepared independently and their scores withheld
during fitting. The [policy lock](v8_lock.json) has canonical SHA-256
`1ed02e6c72d45d5bca74dfc933b9ee565e273a124daa95f0a164a143f06b3821`.
The evaluator checked each draw hash when regenerating paths. Development
and confirmation used different streams on familiar panels. All 96 power
settings were available for cost screening. Only the two primary tool
panels supplied fitting trajectories.

[Training](v8_train.py) estimates the distribution of one-step changes
in log wealth on complete development paths. It pools sparse observations,
models the first two transitions separately, then approximates each
regime as stationary. A backward recursion trades probability of crossing
before expiry against a per-round cost. It uses discretized FFT convolution
and interpolation. It fits shifted, unshifted and delayed families at
several horizons and prices. [Selection](v8_select.py) searches prices
and retirement distances using a fixed seed. [Refinement](v8_refine.py)
adds a separate 3.5–5.5% noise band, stake adjustments and time-specific
retirement. For 100 tasks and two points the most promising single policy
averaged 19.781 at its worst over an extra 30,000 development draws per
cell, leaving too little room for the 0.244 confidence allowance. We
combined the PASS and BLOCK choices from two finalists and limited the
distance at which continuation is worth the cost. The largest mean in
three further 3,000-draw development screens was 19.323. This was the
last change before sealing. No confirmation outcomes were used to retune.

### Forecast checks

The [exact replay ablation](v8_ablation_results.json) uses 4,096 additional
campaigns with identical draws and independent wealth paths for each
variant. Each locked replay matched the native rule. These are post-lock
diagnostics with a small sample. Only the forecasting step varies. In
particular, the v7 forecast row retains the v8 controller.

| Forecast | Correct | Mean launches |
|---|---:|---:|
| Locked v8 | 93.87% | 13.76 |
| Unshifted | 85.03% | 17.25 |
| Suppress shifts for the first two rounds | 93.92% | 13.86 |
| V7 forecast and stake cap | 94.21% | 14.01 |
| Full persistent signs | 93.41% | 13.84 |
| Shrink past sums by dividing by t + 2 | 93.21% | 14.17 |
| Equal mixture of locked and unshifted round products | 92.53% | 14.86 |

The ablation found gains on the two deterministic shapes. On balanced
changes, removing centering reduced correct PASS from 94.34% to 61.62%.
It did not establish a general forecasting advantage over v7. The v7
controller also has a shorter horizon in one design.

## External validity and incident tests

- [Two real changes](v8_real_results.json) gave eight overlapping
  chronological comparisons. V8, v7 and K10 agreed on four PASS results
  for AN and four inconclusive results for OA. Mean costs were 17.5,
  14.75 and 20. OA alone averaged 24.5 for v8. Neither true loss is known.
  The five 96-task changes remain outside the supported designs.
- [Stored baselines](v8_committed_results.json) reproduced 2,000 archived
  paths and 4,000 comparator answers. On the high-disagreement reference
  grid K10 was correct on 441 of 1,200 nonboundary paths versus 220 for
  v8. These are different workloads and unequal budgets. With synthetic
  drift the stored baseline produced 293 PASS decisions in 400 current
  regressions and 295 BLOCK decisions in 400 unchanged versions. A stored
  baseline targets a historical comparison. These discrepancies use
  current truth and do not estimate error against its historical target.
- [Incident replay](v8_incidents_results.json) verified all archived K10
  aggregates for 1,696,000 paths. Clean v8 PASS and twice-margin BLOCK
  were 95.47% and 90.75%. Randomizing the second slot independently for
  each task cut unchanged BLOCK from 24.81% with a whole-arm coin to
  0.01% in the specified slot model. V8 exceeded 20 mean launches in 12
  of 48 randomized B1–B3 power cells. A candidate-only outage at the
  average-loss margin still yielded 80.95% PASS. The conditional null
  and independence assumptions matter.
- [Four-task wave experiment](paired_pilot_waves_results.json) treated
  perfectly dependent tasks in a wave as one observation, assuming
  independence across waves. At the boundary PASS ranged from 0.65%
  to 1.75% and BLOCK from 0.45% to 0.80%. Clean means reached 36.29
  launch equivalents. Keep this separate from the production rule.

## Operational decision and spend

The [offline audit](paired_pilot_audit_results.json) reconciled 32,804
synthetic tickets across 4,104 waves with no holds left. Simulated
reservations totaled $19.9744. **Actual API spend was $0.** The [mock
A/A](paired_pilot_v2_results.json) used fixture coins and a perfect grader.
It does not validate any provider, quota, deployment or service condition.

The [native test command](v8_native.py) verifies refusal of experimental
rules, historical replay, prewarmed dispatch, interruption and cleanup on
POSIX. It refuses incomplete or skipped results. Run
`.venv/bin/python -m bench.v8_native --out runs/centered-native.json`.
Review the resulting receipt alongside the independent evaluator, broker,
fixed-horizon collector, clock, capacity, public-ID and price audits.
A passing test alone never opens live collection. Connectivity remains
capped at $2 and the separate A/A study at $18. Verify the current balance
before reserving anything. Stop and ask before any top-up.

## Reproduction

Use a clean research workspace with the existing pinned validator and
the historical Git objects. Choose fresh output names and leave the
original receipts untouched. The development banks below occupy fixed
paths under ignored `runs/`. The lock includes the chosen actions and
genes even if temporary development arrays are removed.

```powershell
$env:PYTHONUTF8 = '1'
$env:PYTHONPATH = "$((Resolve-Path src).Path);$((Get-Location).Path);$((Resolve-Path .venv/Lib/site-packages).Path)"
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
$py = '.venv/validator/Scripts/python.exe'
$sha = '1ed02e6c72d45d5bca74dfc933b9ee565e273a124daa95f0a164a143f06b3821'
& $py -B -m bench.v8_train --out runs/v8-dev-a
& $py -B -m bench.v8_train --out runs/v8-dev-b --mode fine --fit 2400 --dev 900
& $py -B -m bench.v8_train --out runs/v8-dev-c --mode plain --jobs 2
& $py -B -m bench.v8_train --out runs/v8-dev-d --mode delayed --jobs 2
& $py -B -m bench.v8_select --out runs/v8-search-a --steps 1060 --reps 280 --review 2900
& $py -B -m bench.v8_select --out runs/v8-search-b --initial runs/v8-search-a --steps 1430 --reps 410 --review 4050
& $py -B -m bench.v8_refine --out runs/v8-final
& $py -B -m bench.v8_refine --assemble runs/v8-final --out runs/v8-choice
& $py -B -m bench.v8_freeze --source runs/v8-choice --lock runs/rebuilt.json --module runs/rebuilt.py
& $py -B -m bench.v8_ablation --out runs/forecasts.json
& $py -B -m bench.v8_committed --lock-sha256 $sha --out runs/stored.json --archive runs/tuned-reference --external runs/tuned-reference-as
& $py -B -m bench.v8_real --lock-sha256 $sha --out runs/real.json
& $py -B -m bench.v8_incidents --lock-sha256 $sha --out runs/incidents.json
& $py -B -m bench.registration_check --small-guard runs/tuned-guard
& $py -B -m bench.registration_check --out runs/v7-check.json
```

See the [scorecard commands](V8_SCORECARD.md#reproduce-locally) to
regenerate all 104 cells from the sealed policies. The aggregate audit
does not need the development banks or temporary per-path files.

## Historical verification at 8d418c91

The commands below describe the original selections and their omissions.
Full CI failed formatting and the selections missed two failing help tests.
For current checks, use the [review instructions](CENTERED_REVIEW.md).

The accelerated comparison matched 10,400 native v8 paths and 5,210
native v7 paths. Both Tango implementations matched 5,200 scalar
checks apiece. Each fixed-K agentstats comparator matched 520 checks.
The v7 registration rerun reproduced the earlier 2,048-path receipt
exactly. The legacy 20- and 50-task guardrail matched 20,000 archived
verdicts and stopping rounds.

The original portable suite returned **1,451 passed, 58 skipped**. The
commands below omit 16 historical tests for a private provider ledger.
The portable suite includes
the frozen imported-outcome acceptance suite. The Windows CLI now preserves
file separators in path messages and continues to escape control characters
and opaque IDs. All 99 frozen hashes matched after handling checkout line
endings. The isolated validator returned **294 passed, 17 skipped**.
Ruff formatting, lint and strict basedpyright passed for all 45 Python
files in scope. The following selections overlap. Use the environment
above and Git Bash for the portable Action argument checks.

```powershell
$env:PATH = 'C:\Program Files\Git\bin;' + $env:PATH
$new = @(
  'tests/unit/v8_bench', 'tests/unit/v8_committed', 'tests/unit/v8_incidents',
  'tests/unit/v8_real', 'tests/unit/v8_validation', 'tests/unit/action/test_v8_inputs.py'
)
$shared = @(
  'tests/unit/centered_bench', 'tests/unit/real_changes', 'tests/unit/paired_change',
  'tests/unit/tuned_bench', 'tests/unit/action/test_centered_inputs.py'
)
$portable = @(Get-ChildItem tests/unit/change/test_*.py |
  Where-Object Name -Match '^test_(v8_|average_loss|centered_|bellman_|sparse_|tuned_|interval_plan|interval_replay)' |
  ForEach-Object FullName)
$portable += @(
  'tests/unit/tuned_history', 'tests/unit/planning/test_plan_change_v2.py',
  'tests/unit/docs/test_interval_status_docs.py', 'tests/acceptance/test_suite_gate.py',
  'tests/acceptance/test_suite_schedule.py', 'tests/acceptance/test_suite_schema.py',
  'tests/acceptance/test_suite_stats.py', 'tests/acceptance/test_newcombe.py',
  'tests/acceptance/test_outcomes.py'
)
.venv/Scripts/python.exe -m pytest -q -o addopts= --tb=short @portable @shared @new
$extra = @(
  'tests/unit/change/test_centered_integration.py', 'tests/unit/change/test_centered_kernel.py',
  'tests/unit/change/test_average_loss.py', 'tests/unit/change/test_v8_integration.py',
  'tests/unit/change/test_v8_kernel.py'
)
& $py -B -m pytest -q -o addopts= --tb=short -p no:cacheprovider @shared @new @extra
.venv/Scripts/python.exe -m pytest -q -o addopts= --tb=line tests/unit/action/test_interval_inputs.py
.venv/Scripts/python.exe -m pytest -q -o addopts= --tb=short tests/unit/outcomes
```

Two additional Windows suites remain red and are excluded from the
portable totals. The existing interval Action suite returned **25 failed,
49 passed**. It relies on POSIX process supervision, mode bits, symlinks
and legal Unix filenames. The imported-outcome unit suite returned
**15 failed, 336 passed**. Nine tests need symlink privileges, three
invoke a POSIX interpreter path and three encounter Windows line endings
in CSV fixtures. Do not loosen CSV task identity checks or treat skipped
native tests as execution evidence. The native gate and paid review both
returned exit 2 on Windows and wrote no approval.
