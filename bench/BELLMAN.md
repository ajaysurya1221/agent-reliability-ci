# ARCI vs agentstats at a 20-launch average budget

The later [low-disagreement study](SPARSE.md) targets the historical
tool workloads where this rule exceeded the budget.

**ARCI won all eight power comparisons in the held-out simulation.**
Across four task-count and margin settings, it passed unchanged versions
7.35 percentage points more often and blocked regressions 5.59 points
more often. The mean launch cost stayed below 20 in every power setting.
Individual campaigns used up to 41 launches. Results apply to the
independent, shock-free simulation described below.

Use the [opt-in rule and statistical contract](../docs/STATISTICS_BELLMAN.md)
for setup and assumptions. The default stays unchanged. The
[full results](bellman_results.json) include verdict counts, paired wins,
stopping reasons, launch histograms and calibration bounds.

## What changed

In the [original pilot](TUNED.md), policy C trailed agentstats by 8.60 points
on unchanged versions and 8.65 on regressions. A fixed cap spent rounds on
campaigns with little chance of reaching a decision. The new
[solver](../src/arci/bellman.py) works backward from a 20-round horizon
to estimate the value of another round for PASS and BLOCK separately.
Each table chooses a stake using only completed rounds. If a direction
has no positive estimated continuation value it retires. When both retire,
ARCI returns INCONCLUSIVE. This leaves room in the average budget for
longer campaigns where further evidence can still change the answer.

Neither direction borrows from the other. Both start at one and still
need to reach 40. The table approximation only selects the next stake.
Exact products decide crossings. This preserves the **2.5% anytime bound
per direction** under the [stated assumptions](../docs/STATISTICS_BELLMAN.md#statistical-contract),
including conditional independence across task pairs and the conditional
suite mean staying on the null side. Dependence within one pair is allowed.
The bound covers repeated looks at completed rounds of one registered
campaign. It does not cover restarting campaigns or switching rules after
seeing results.

## Development and held-out design

On the original 6,000 paired draws, Bellman achieved 56.10% PASS and
51.15% BLOCK against 49.95% and 45.75%. On 120,000 additional development
draws these became 58.11% and 51.67% against 50.56% and 45.80%. We fixed
the [four table digests](bellman_lock.json) before generating independent
confirmation draws. The task count and margin determine the policy.
It sees neither the truth nor the comparator's verdict.

The [generator](tuned/worlds.py) uses heterogeneous task difficulties.
40% have a 97% baseline pass rate, 15% have 3%, and the remainder range
from 20% to 90%. A regression scales the rates down proportionally.
The two arms are independent. Rounds are fresh with no shared shocks,
drift or missing labels. We used three true mean losses for each design.

- **Unchanged** means zero loss. A PASS is a success.
- **Regression** means twice the margin, a loss of 4 or 6 percentage
  points. A BLOCK is a success.
- **Boundary** means exactly the margin. Both claims are wrong.
  Boundary cost and errors are reported separately as specified in the
  [original criteria](TUNED.md#what-counted-as-a-win).

Each power scenario used 20,000 paired campaigns. Each boundary scenario
used 100,000. Both gates saw the same initial pairs. The comparator was
agentstats 0.14.0 curated `no_regression` with one look at ten fresh
runs per arm, 20 launches in every campaign. FAIL maps to BLOCK.
ARCI paid for an unscored discovery launch plus two launches per evaluated
round. We counted every campaign, including unresolved ones.

## Power and cost

The averages weight the four designs equally. Gains and simultaneous
one-sided 95% lower bounds are in percentage points.

| Correct decision | ARCI | agentstats | Gain | Lower bound |
|---|---:|---:|---:|---:|
| PASS unchanged | 57.895% | 50.546% | +7.349 | +6.388 |
| BLOCK regression | 51.065% | 45.476% | +5.589 | +4.628 |

For PASS, 9,670 pairs succeeded only with ARCI and 3,791 only with
agentstats. For BLOCK the corresponding counts were 8,865 and 4,394.
Each paired difference lies in [−1, 1]. The [analysis](bellman_compare.py)
subtracts √(2 ln(40) / 80,000) from each mean difference using Hoeffding's
inequality and a Bonferroni correction for the two endpoints. Both gains
exceeded the required 2 points, both lower bounds exceeded zero and
the weakest observed gain was +4.175 points, above the −3 point floor.
The bounds apply to the averages.

Each pair of values in the last two columns gives the unchanged result
first and the regression result second.

| Tasks | Margin | PASS ARCI | PASS agentstats | BLOCK ARCI | BLOCK agentstats | ARCI mean launches | ARCI 95th percentile |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 100 | 2 pts | 29.785% | 25.610% | 27.815% | 23.395% | 19.63 / 19.37 | 39 / 39 |
| 100 | 3 pts | 57.300% | 50.705% | 49.500% | 43.800% | 19.59 / 19.08 | 37 / 37 |
| 200 | 2 pts | 52.290% | 46.005% | 47.750% | 41.890% | 19.61 / 19.42 | 37 / 37 |
| 200 | 3 pts | 92.205% | 79.865% | 79.195% | 72.820% | 19.40 / 19.39 | 37 / 35 |

The overall ARCI mean was **19.44 launches** across the eight power
scenarios. Between 40.88% and 49.86% of campaigns per scenario used
more than 20 launches. The 41-launch cap held throughout. A hard
20-launch limit would answer a different question. At 100 tasks and
two points, both methods still left most comparisons unresolved.

## At the margin

| Tasks | Margin | ARCI wrong PASS | ARCI wrong BLOCK | agentstats wrong PASS | agentstats wrong BLOCK | ARCI mean launches |
|---:|---:|---:|---:|---:|---:|---:|
| 100 | 2 pts | 1.722% | 1.911% | 2.260% | 2.410% | 15.82 |
| 100 | 3 pts | 1.860% | 1.765% | 2.470% | 2.320% | 15.10 |
| 200 | 2 pts | 1.827% | 1.754% | 2.311% | 2.249% | 15.16 |
| 200 | 3 pts | 1.711% | 1.735% | 2.297% | 2.230% | **22.70** |

ARCI's raw crossings matched its issued claims in all four settings.
The largest of the eight Bonferroni-adjusted one-sided 95% Wilson upper
bounds was 2.023% rounded up. These are simulation diagnostics. The
anytime guarantee comes from the supermartingale argument. Two comparator
upper bounds exceeded 2.5% while all observed rates were below it.
This does not establish excess error for the fixed-look comparator.
The prior repeated-look figures do not apply to this experiment.

## Limits and guardrails

- **20 and 50 tasks.** The Bellman design rejects these sizes. Replaying
  20,000 archived synthetic campaigns across 40 ten-point core scenarios
  reproduced the default v1 verdict and stopping round every time.
  This checks compatibility only.
- **Archived tool evaluations.** The [exploratory replay](bellman_history_results.json)
  used 32 historical paired rounds per setup, two setups, two sizes,
  two margins and 500 resamples per condition. We resampled whole rounds
  with replacement and randomly swapped arms. Disagreement ranged from
  0.78% to 6.50%. With no planted change, PASS was 97.425% vs 94.300%.
  With a planted loss of twice the margin, BLOCK was 92.675% vs 86.025%.
  ARCI averaged **23.13 and 24.60 launches**, respectively. These results
  fail the matched-budget criterion.
- **Shared incidents.** In a third replay condition, a candidate-only
  incident on 20% of rounds flipped 40% of candidate passes in expectation.
  Wrong PASS reached **15.50% for ARCI and 9.975% for agentstats**.
  The shared disturbance violates independence across task pairs.
  For that risk, evaluate the [round-level option](../docs/STATISTICS_TUNED.md)
  under its own assumptions. A monitor cannot establish independence.

The historical checks comprise 12,000 resamples. This study made no live
model calls and spent no API credits. No default, package or published
Action release changed.

## Reproduction

The [manifest](bellman_manifest.json) records seeds, input digests and
versions. Each confirmation stream uses PCG64 seeded by the SHA-256 of
`arci-bellman-1|confirm|SCENARIO_NAME`. We ran the production ARCI state
machine on all 560,000 draws. The [batched comparator](tuned/FAST_VALIDATOR.md)
reproduces the installed gate and delegates numerical edge cases to it.
It agreed with the original 6,000 saved decisions. Generation also checked
the first three draws per scenario against the unmodified installed gate.
A separate [audit](bellman_audit.py) regenerated the midpoint of each
of 1,000 equal blocks per scenario and compared the installed decisions
with the stored verdicts, skipping an unused reliability bootstrap.
**All 12,000 audit decisions matched.** Full package equivalence on
every possible input remains unproven.

From the repository root in PowerShell, use the isolated validator with
agentstats 0.14.0, NumPy 2.5.5 and SciPy 1.18.1. Use fresh output paths.
The large array archives stay under `runs/`.

```powershell
$validator = ".venv/validator/Scripts/python.exe"
& $validator -m bench.tuned.confirm_arrays generate --stage confirm --out runs/confirm-copy --jobs 6
& $validator -m bench.tuned.confirm_arrays verify --stage confirm --out runs/confirm-copy
& $validator -m bench.bellman_audit runs/confirm-copy --jobs 6
$env:PYTHONPATH = "src;.;.venv/Lib/site-packages"
& $validator -m bench.bellman_compare --input runs/confirm-copy --stage confirm --jobs 8 --lock bench/bellman_lock.json --out runs/confirm-copy.json
& $validator -m pytest -q -o addopts= --tb=short tests/unit/tuned_bench
```

Compare the resulting scenario counts with [the saved counts](bellman_results.json).
File digests can depend on line endings. The original manifest SHA-256 is
`783c10aa1c2b5ea67d8d85c0bd90f3aaea410576f7f1e1634069c6e008965055`.
The [history script](bellman_history.py) additionally needs the pinned Git
objects in [the historical loader](tuned_history.py). Running
`& $validator -m bench.bellman_history --out runs/history-copy.json`
in the same shell writes a fresh copy of the historical results.

## Verification

The following Windows selection omits 16 private provider-ledger tests
from the original run.

```powershell
$env:PYTHONUTF8 = "1"
$paths = @(
    "tests/unit/change/test_bellman_campaign.py"
    "tests/unit/change/test_bellman_kernel.py"
    "tests/unit/change/test_bellman_replay.py"
    "tests/unit/change/test_tuned_campaign.py"
    "tests/unit/change/test_tuned_kernel.py"
    "tests/unit/change/test_tuned_replay.py"
    "tests/unit/change/test_tuned_plan.py"
    "tests/unit/change/test_tuned_policy.py"
    "tests/unit/tuned_bench"
    "tests/unit/tuned_history"
    "tests/unit/change/test_interval_plan.py"
    "tests/unit/change/test_interval_replay.py"
    "tests/unit/planning/test_plan_change_v2.py"
    "tests/unit/docs/test_interval_status_docs.py"
    "tests/acceptance/test_suite_gate.py"
    "tests/acceptance/test_suite_schedule.py"
    "tests/acceptance/test_suite_schema.py"
    "tests/acceptance/test_suite_stats.py"
    "tests/acceptance/test_newcombe.py"
)
.venv/Scripts/python.exe -m pytest -q -o addopts= --tb=short @paths
```

Result was `1061 passed, 15 skipped`. Ten cases require a POSIX launch
observer and five require the validator packages. The separate validator
test command above finished with `22 passed`. Ruff format and lint checks
passed for 21 Python files. Basedpyright reported zero errors, warnings or
notes. All 99 frozen files matched after normalizing CRLF to LF.
